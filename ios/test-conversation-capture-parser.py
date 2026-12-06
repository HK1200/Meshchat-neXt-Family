"""Synthetic parser fixtures only; these are never listing screenshots."""

import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location(
    "conversation_export", HERE / "export-qualified-next-conversations.py"
)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
TEMP = HERE.parent / "temp-tests/conversation-capture-parser"


def png(width=1206, height=2622):
    def chunk(kind, data):
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress((b"\0" + b"\xff" * width) * height))
        + chunk(b"IEND", b"")
    )


class CaptureParserTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=TEMP)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.manifest = []
        for i, name in enumerate(m.LABELS):
            image = self.root / (str(i) + ".png")
            image.write_bytes(png())
            self.manifest.append(
                {
                    "suggestedHumanReadableName": name + ".png",
                    "exportedFileName": image.name,
                }
            )
        self.write_manifest()

    def write_manifest(self):
        (self.root / "manifest.json").write_text(json.dumps(self.manifest))

    def test_only_complete_original_named_captures_are_selected(self):
        found = m.actual_captures(self.root)
        self.assertEqual([x[0] for x in found], list(m.LABELS))
        self.assertTrue(all(x[2:] == (1206, 2622) for x in found))

    def test_missing_capture_fails_instead_of_substituting_another_screenshot(self):
        self.manifest.pop()
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "exactly one"):
            m.actual_captures(self.root)

    def test_duplicate_capture_does_not_choose_an_arbitrary_attachment(self):
        self.manifest.append(self.manifest[0])
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "exactly one"):
            m.actual_captures(self.root)

    def test_exported_path_cannot_escape_the_attachment_directory(self):
        self.manifest[0]["exportedFileName"] = "../outside.png"
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "Unsafe"):
            m.actual_captures(self.root)

    def test_symlink_is_not_accepted_as_an_original_attachment(self):
        source = self.root / "0.png"
        other = self.root / "other.png"
        source.rename(other)
        source.symlink_to(other.name)
        with self.assertRaisesRegex(ValueError, "Missing original"):
            m.actual_captures(self.root)

    def test_failed_sibling_does_not_relabel_the_passed_device_job(self):
        qualification = dict(source="a" * 40, run=10, job=11, family="iPhone")
        run = dict(id=10, head_sha="a" * 40, status="completed", conclusion="failure")
        job = dict(
            id=11,
            run_id=10,
            head_sha="a" * 40,
            name="iPhone neXt native and Messages",
            status="completed",
            conclusion="success",
        )
        m.check_job(run, job, qualification)
        self.assertEqual(run["conclusion"], "failure")
        for bad in [
            dict(job, conclusion="failure"),
            dict(job, head_sha="b" * 40),
            dict(job, run_id=12),
            dict(job, name="iPad neXt native and Messages"),
        ]:
            with self.assertRaisesRegex(ValueError, "exact selected device"):
                m.check_job(run, bad, qualification)

    def test_small_element_snapshot_is_not_a_full_display(self):
        (self.root / "0.png").write_bytes(png(32, 32))
        with self.assertRaisesRegex(ValueError, "dimensions"):
            m.actual_captures(self.root)


if __name__ == "__main__":
    TEMP.mkdir(parents=True, exist_ok=True)
    unittest.main()
