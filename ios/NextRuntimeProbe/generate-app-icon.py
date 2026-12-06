# SPDX-License-Identifier: 0BSD
"""Render the existing released vector into an opaque iOS asset catalog icon.

Uses installed native Cairo/librsvg; no dependency download or image synthesis.
"""
import ctypes as C
from ctypes.util import find_library
import hashlib
import json
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
SOURCE_SHA = "9b8347764893ea228af05b7916c77669c2c4717bcd773f9260c736bdc4202bdd"
source = (HERE / "Brand/logo.svg").read_bytes()
assert hashlib.sha256(source).hexdigest() == SOURCE_SHA

def library(name):
    path = find_library(name)
    if path is None:
        raise RuntimeError("Use the committed icon or install the native SVG rendering libraries")
    return C.CDLL(path)

def function(lib, name, result, *arguments):
    value = getattr(lib, name)
    value.restype = result
    value.argtypes = list(arguments)
    return value

class Rectangle(C.Structure):
    _fields_ = [(key, C.c_double) for key in ["x", "y", "width", "height"]]

cairo, rsvg, objects = library("cairo"), library("rsvg-2"), library("gobject-2.0")
create_surface = function(cairo, "cairo_image_surface_create", C.c_void_p, C.c_int, C.c_int, C.c_int)
create = function(cairo, "cairo_create", C.c_void_p, C.c_void_p)
color = function(cairo, "cairo_set_source_rgb", None, C.c_void_p, C.c_double, C.c_double, C.c_double)
paint = function(cairo, "cairo_paint", None, C.c_void_p)
status = function(cairo, "cairo_surface_status", C.c_int, C.c_void_p)
write_png = function(cairo, "cairo_surface_write_to_png", C.c_int, C.c_void_p, C.c_char_p)
destroy = function(cairo, "cairo_destroy", None, C.c_void_p)
destroy_surface = function(cairo, "cairo_surface_destroy", None, C.c_void_p)
load = function(rsvg, "rsvg_handle_new_from_data", C.c_void_p, C.c_void_p, C.c_size_t, C.c_void_p)
render = function(rsvg, "rsvg_handle_render_document", C.c_int, C.c_void_p, C.c_void_p, C.POINTER(Rectangle), C.c_void_p)
unref = function(objects, "g_object_unref", None, C.c_void_p)
version = function(cairo, "cairo_version_string", C.c_char_p)
# CAIRO_FORMAT_RGB24 has no alpha channel. The full brand-colored backing
# fills the vector's transparent rounded corners before iOS applies its mask.
surface = create_surface(1, 1024, 1024)
assert surface and status(surface) == 0
context = create(surface)
handle = None
try:
    assert context
    color(context, 17 / 255, 17 / 255, 17 / 255)
    paint(context)
    data = C.create_string_buffer(source)
    handle = load(data, len(source), None)
    assert handle and render(handle, context, C.byref(Rectangle(0, 0, 1024, 1024)), None)
    folder = HERE / "App/Assets.xcassets/AppIcon.appiconset"
    folder.mkdir(parents=True, exist_ok=True)
    output = folder / "AppIcon.png"
    assert write_png(surface, str(output).encode()) == 0
finally:
    if handle:
        unref(handle)
    if context:
        destroy(context)
    destroy_surface(surface)
raw = output.read_bytes()
assert raw[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", raw[16:24]) == (1024, 1024)
assert raw[24:26] == bytes([8, 2]), "Require 8-bit RGB without an alpha channel"
metadata = {"images": [{"filename": "AppIcon.png", "idiom": "universal", "platform": "ios", "size": "1024x1024"}], "info": {"author": "xcode", "version": 1}}
(folder / "Contents.json").write_text(json.dumps(metadata, indent=2) + "\n")
(folder.parent / "Contents.json").write_text(json.dumps({"info": {"author": "xcode", "version": 1}}, indent=2) + "\n")
(HERE / "Brand/icon-provenance.json").write_text(json.dumps(dict(source_repository="HK1200/Meshchat-neXt", source_commit="e009accb38bd4308fac27d4927a4b3d9d5a09cff", source_path="logo/logo.svg", source_sha256=SOURCE_SHA, generated_png_sha256=hashlib.sha256(raw).hexdigest(), width=1024, height=1024, color_format="RGB, no alpha", opaque_background="#111111", renderer="native librsvg and Cairo", cairo_version=version().decode(), original_vector_unchanged=True), indent=2) + "\n")
print("Rendered the unchanged released neXt vector as an opaque 1024-pixel iOS icon")
