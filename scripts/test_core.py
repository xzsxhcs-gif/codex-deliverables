"""Compile the real embedded engine natively and exercise its public API."""

import ctypes as C
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TMP = tempfile.TemporaryDirectory()
library = Path(TMP.name) / "pet.so"
subprocess.run(
    [
        "cc",
        "-shared",
        "-fPIC",
        "-std=c11",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-O2",
        "-I" + str(ROOT / "shared/core/include"),
        *sorted((ROOT / "shared/core/src").glob("*.c")),
        "-o",
        library,
    ],
    check=True,
)
p = C.CDLL(str(library))
p.pet_draw.restype = C.POINTER(C.c_uint16)


def send(raw, t=1):
    if isinstance(raw, dict):
        raw = json.dumps(dict(version=1, **raw))
    if isinstance(raw, str):
        raw = raw.encode()
    for b in raw:
        assert p.pet_send_byte(b, t) == 0
    result = p.pet_send_byte(10, t)
    p.pet_tick(t)
    return result


def event(source, status, t):
    return send(dict(type="task", source=source, status=status, progress=None), t)


def tap(t, x=80, end=None):
    p.pet_contact(1, x, 80, t)
    p.pet_contact(0, x if end is None else end, 80, t + 50)


class Engine(unittest.TestCase):
    def setUp(self):
        p.pet_set_rotation(1)
        p.pet_reset(0)

    def test_protocol_fixture(self):
        for ok, s in json.loads(
            (ROOT / "shared/protocol/cases.json").read_text(encoding="utf8")
        ):
            with self.subTest(s=s):
                self.assertEqual(send(s), 1 if ok else -1)

    def test_bad_frame_resync(self):
        valid = b'{"version":1,"type":"heartbeat"}'
        self.assertEqual(send(valid + b" " * (512 - len(valid))), 1)
        for raw in [
            b" " * 513 + valid,
            b'{"x":"\xff","version":1,"type":"heartbeat"}',
            b"\x00" + valid,
            valid + b" junk",
            b"[" * 25 + b"]" * 25,
        ]:
            self.assertEqual(send(raw), -1)
            self.assertEqual(send(valid), 1)

    def test_priority_and_ack(self):
        event("codex", "running", 20)
        tap(100)
        self.assertEqual(p.pet_face(), 3)
        event("comfyui", "failed", 170)
        self.assertEqual(p.pet_face(), 13)
        tap(220)
        self.assertEqual(p.pet_source(), 0)
        event("codex", "completed", 400)
        self.assertEqual(p.pet_face(), 11)
        tap(450)
        p.pet_tick(3000)
        self.assertEqual(p.pet_face(), 0)

    def test_queue_completion_remains_visible(self):
        event("comfyui", "completed", 950)
        event("comfyui", "running", 1000)
        self.assertEqual(p.pet_face(), 11)
        tap(1300)
        self.assertEqual(p.pet_face(), 3)

    def test_touch(self):
        for t, f in [(100, 1), (250, 5), (400, 4)]:
            tap(t)
            self.assertEqual(p.pet_face(), f)
        p.pet_contact(1, 40, 40, 900)
        p.pet_tick(1600)
        self.assertEqual(p.pet_face(), 15)
        p.pet_contact(0, 40, 40, 1620)
        tap(1900, 150, 50)
        self.assertEqual(p.pet_page(), 1)
        tap(2200, 60, 150)
        self.assertEqual(p.pet_page(), 0)

    def test_sleep_wake(self):
        p.pet_tick(61000)
        self.assertEqual(p.pet_face(), 7)
        p.pet_tick(121000)
        self.assertEqual(p.pet_face(), 8)
        tap(122000)
        self.assertEqual(p.pet_face(), 0)

    def test_session_and_timeout(self):
        event("comfyui", "running", 20)
        send(dict(type="system", locked=True), 50)
        self.assertEqual(p.pet_face(), 7)
        p.pet_tick(2000)
        self.assertEqual(p.pet_face(), 8)
        send(dict(type="system", locked=False), 2100)
        self.assertEqual(p.pet_face(), 3)
        p.pet_tick(11000)
        self.assertFalse(p.pet_online())
        self.assertEqual(p.pet_face(), 0)

    def test_load_hysteresis(self):
        for t in (0, 2000, 4100):
            send(dict(type="system", gpu=95), t)
        self.assertEqual(p.pet_face(), 12)
        send(dict(type="system", gpu=0), 4200)
        self.assertEqual(p.pet_face(), 12)
        for t in (6500, 8500, 10600):
            send(dict(type="system", gpu=0), t)
        self.assertEqual(p.pet_face(), 0)

    def test_clock_wrap(self):
        start = 0xFFFFFF00
        p.pet_reset(start)
        event("codex", "testing", start + 1)
        p.pet_tick(800)
        self.assertEqual(p.pet_face(), 2)
        p.pet_tick(9000)
        self.assertFalse(p.pet_online())

    def test_all_rotation_corners_and_progress(self):
        origins = [(171, 0), (0, 0), (0, 319), (319, 171)]
        points = [(0, 0), (171, 0), (0, 319), (171, 319)]
        for r in range(4):
            p.pet_set_rotation(r)
            w, h = p.pet_width(), p.pet_height()
            self.assertEqual((w, h), (320, 172) if r % 2 else (172, 320))
            out = [p.pet_map_touch(x, y) for x, y in points]
            corners = [(v & 65535, v >> 16) for v in out]
            self.assertEqual(corners[0], origins[r])
            self.assertEqual(
                set(corners), {(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)}
            )
            self.assertEqual(p.pet_map_touch(-1, 10), -1)
            self.assertEqual(p.pet_map_touch(0, 320), -1)
            send(
                dict(type="task", source="comfyui", status="sampling", progress=67),
                1000,
            )
            fb = p.pet_draw(1100)
            margin = 17 if r % 2 else 10
            y = (h - 8) * w
            bar = w - 2 * margin
            filled = bar * 67 // 100
            self.assertEqual(fb[y + margin], fb[y + margin + filled - 1])
            self.assertGreater(fb[y + margin], fb[y + margin + filled])
            self.assertEqual(fb[y + margin - 1], 0)
            self.assertEqual(fb[y + w - margin], 0)

    def test_all_poses(self):
        import hashlib

        frames = set()
        for i in range(16):
            p.pet_reset(0)
            p.pet_preview(i, 1)
            p.pet_draw(1)
            a = C.string_at(p.pet_draw(800), 320 * 172 * 2)
            b = C.string_at(p.pet_draw(1700), 320 * 172 * 2)
            self.assertNotEqual(a, b, i)
            frames.add(hashlib.sha256(a).digest())
        self.assertEqual(len(frames), 16)


if __name__ == "__main__":
    unittest.main(verbosity=2)
