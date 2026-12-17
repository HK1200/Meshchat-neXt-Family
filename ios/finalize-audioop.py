# SPDX-License-Identifier: 0BSD
"""Align the generated audioop wrapper with its device deployment target."""
from pathlib import Path
import plistlib
import runpy
import struct
import sys

NAME = 'audioop._audioop'


def check_device_target(binary):
    # build-voice-codecs.sh emits one thin arm64 library for iphoneos.
    magic, cpu, _, _, count, size, _, _ = struct.unpack_from('<8I', binary)
    if (magic, cpu) != (0xfeedfacf, 0x0100000c) or 32 + size > len(binary):
        raise ValueError('Expected an arm64 device audioop framework')
    offset = 32
    targets = []
    for _ in range(count):
        cmd, length = struct.unpack_from('<II', binary, offset)
        if length < 8 or offset + length > 32 + size:
            raise ValueError('Invalid audioop load command')
        if cmd == 0x32:  # LC_BUILD_VERSION
            if length < 24:
                raise ValueError('Truncated audioop deployment target')
            targets.append(struct.unpack_from('<II', binary, offset + 8))
        offset += length
    if targets != [(2, 17 << 16)] or offset != 32 + size:
        raise ValueError('Review audioop deployment target, expected iOS 17.0')


def finalize(app, signer):
    folder = app / 'Frameworks' / (NAME + '.framework')
    plist = folder / 'Info.plist'
    binary = folder / NAME
    if any(path.is_symlink() for path in (folder.parent, folder, plist, binary)):
        raise ValueError('Refusing to edit linked framework contents')
    info = plistlib.loads(plist.read_bytes())
    if info.get('CFBundleExecutable') != NAME or info.get('MinimumOSVersion') not in ('13.0', '17.0'):
        raise ValueError('Review generated audioop metadata')
    check_device_target(binary.read_bytes())
    if info['MinimumOSVersion'] != '17.0':
        # Python supplies its own 13.0 template even for our app-built extension.
        info['MinimumOSVersion'] = '17.0'
        plist.write_bytes(plistlib.dumps(info))
        signer(folder)
    print('Verified audioop device binary and framework minimum iOS 17.0')


if __name__ == '__main__':
    sign = runpy.run_path(str(Path(__file__).with_name('install-framework-privacy.py')))['sign_framework']
    finalize(Path(sys.argv[1]), sign)
