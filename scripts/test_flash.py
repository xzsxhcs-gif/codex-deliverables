"""Validate packaged ranges and check rejection paths without opening any serial port."""

import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from flash import MODEL, VERSION, plan

src = Path(sys.argv.pop(1))


class Flash(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name) / "firmware"
        shutil.copytree(src, self.folder)

    def tearDown(self):
        self.tmp.cleanup()

    def test_default_plan(self):
        cmd = plan(self.folder, MODEL, VERSION, "COM7")
        self.assertEqual(cmd.count("write_flash"), 1)
        self.assertNotIn("erase_flash", cmd)
        self.assertEqual(cmd[cmd.index("--port") + 1], "COM7")

    def test_identity(self):
        for model, ver, port in [
            ("other", VERSION, "COM7"),
            (MODEL, "9.9", "COM7"),
            (MODEL, VERSION, ""),
        ]:
            with self.assertRaises(ValueError):
                plan(self.folder, model, ver, port)

    def test_bad_digest(self):
        p = self.folder / "firmware.bin"
        data = p.read_bytes()
        p.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
        with self.assertRaises(ValueError):
            plan(self.folder, MODEL, VERSION, "COM7")

    def test_offset(self):
        p = self.folder / "manifest.json"
        data = json.loads(p.read_text())
        data["images"][1]["address"] = 0
        p.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            plan(self.folder, MODEL, VERSION, "COM7")


if __name__ == "__main__":
    unittest.main(verbosity=2)
