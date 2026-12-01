import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from desktop.adapters import codex
from desktop.adapters.comfy import Observer
from desktop.config import Config
from desktop.events import Mailbox, encode, task
from desktop.serial_link import Link, candidates


class Adapter(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.obs = Observer(self.events.append)
        self.row = [
            0,
            "job-1",
            {
                "3": {
                    "class_type": "KSampler",
                    "inputs": {"unrelated": "private text"},
                },
                "1": {"class_type": "CheckpointLoaderSimple"},
            },
        ]

    def event(self, kind, **more):
        self.obs.event({"type": kind, "data": dict(prompt_id="job-1", **more)})

    def poll(self, rows, history=None, pending=None):
        self.obs.poll(
            {"queue_running": rows, "queue_pending": pending or []},
            lambda _: history or {},
        )

    def test_queue_nodes_and_history(self):
        self.poll([], pending=[[]])
        self.assertEqual(self.events[-1]["status"], "waiting")
        self.poll([self.row])
        self.event("executing", node="1")
        self.assertEqual(self.events[-1]["status"], "loading")
        self.event("progress", node="3", value=3, max=8)
        self.assertEqual(self.events[-1]["progress"], 37)
        before = len(self.events)
        self.poll([self.row])
        self.assertEqual(len(self.events), before)
        self.poll(
            [], {"job-1": {"status": {"completed": True, "status_str": "success"}}}
        )
        self.assertEqual(self.events[-1]["status"], "completed")
        self.assertNotIn("private", str(self.events))
        self.assertNotIn("job-1", str(self.events))

    def test_interruption_and_unknown(self):
        self.poll([self.row])
        self.event("execution_interrupted", traceback=["private"])
        self.assertEqual(self.events[-1]["status"], "failed")
        self.event("progress", node="3", value=8, max=8)
        self.assertEqual(self.events[-1]["status"], "failed")
        self.setUp()
        self.poll([self.row])
        self.poll([])
        self.assertEqual(self.events[-1]["status"], "idle")

    def test_skipped_jobs_and_cached_nodes(self):
        self.poll([self.row])
        self.event("executed", node="3", output=["secret"])
        self.assertEqual(self.events[-1]["status"], "running")
        self.event("executing", node=None)
        self.assertEqual(self.events[-1]["status"], "running")
        self.event("progress", node="3", value=1, max=0)
        self.assertIsNone(self.events[-1]["progress"])
        self.obs.event(
            {
                "type": "progress",
                "data": {"prompt_id": "job-1", "node": "3", "value": 4, "max": 8},
            }
        )
        self.assertEqual(self.events[-1]["progress"], 50)

    def test_manual_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            box = Mailbox(Path(d) / "events")
            self.assertEqual(codex.run(["testing"], box), 0)
            for code in (0, 3):
                self.assertEqual(
                    codex.run(
                        [
                            "test",
                            "--",
                            sys.executable,
                            "-c",
                            f"raise SystemExit({code})",
                        ],
                        box,
                    ),
                    code,
                )
            rows = box.after(0, 0)
            self.assertEqual(
                [r[2] for r in rows],
                ["testing", "testing", "completed", "testing", "failed"],
            )
            self.assertNotIn("SystemExit", str(rows))

    def test_local_config(self):
        for bad in [
            "https://example.com",
            "http://x@127.0.0.1:81",
            "http://192.168.0.1:8188",
            "file:///etc/cache",
            "http://localhost:65536",
        ]:
            with self.assertRaises(ValueError):
                Config(comfy=bad).checked()
        Config(comfy="http://127.0.0.1:8188").checked()
        Config(comfy="").checked()


class FakeSerial:
    def __init__(self):
        self.rx = bytearray()
        self.tx = bytearray()
        self.closed = False

    @property
    def in_waiting(self):
        return len(self.rx)

    def read(self, n):
        data = self.rx[:n]
        del self.rx[:n]
        return data

    def write(self, data):
        self.tx.extend(data)
        return len(data)

    def close(self):
        self.closed = True


HELLO = b'{"version":1,"type":"hello","device":"clawd-mini"}\n'


class SerialTests(unittest.TestCase):
    def test_identity_timeout_reconnect(self):
        devs = [FakeSerial(), FakeSerial()]
        link = Link("COM9", opener=lambda _: devs.pop(0), enumerate_ports=lambda: [])
        self.assertFalse(link.poll(0))
        dev = link.dev
        dev.rx.extend(
            b"x" * 513
            + b"\n"
            + b'{"type":"hello","version":true,"device":"clawd-mini"}\n'
            + HELLO[:10]
        )
        self.assertFalse(link.poll(1))
        self.assertFalse(link.send(task("codex", "running")))
        dev.rx.extend(HELLO[10:])
        self.assertTrue(link.poll(2))
        self.assertTrue(link.send(task("codex", "running")))
        self.assertEqual(json.loads(dev.tx)["status"], "running")
        self.assertFalse(link.poll(10))
        self.assertTrue(dev.closed)
        link.poll(13)
        link.dev.rx.extend(HELLO)
        self.assertTrue(link.poll(14))
        link.close()

    def test_allowlist(self):
        devices = [
            SimpleNamespace(vid=0x303A, device="COM8"),
            SimpleNamespace(vid=1, device="COM7"),
        ]
        self.assertEqual(candidates("", devices), ["COM8"])
        self.assertEqual(candidates("COM7", devices), ["COM7"])

    def test_pty(self):
        if os.name != "posix":
            self.skipTest("Linux pseudo terminal")
        import pty

        master, slave = pty.openpty()
        link = Link(os.ttyname(slave), enumerate_ports=lambda: [])
        try:
            link.poll(0)
            os.write(master, HELLO)
            for _ in range(20):
                if link.poll(1):
                    break
                time.sleep(0.01)
            self.assertTrue(link.send(task("comfyui", "sampling", 67)))
            import select

            self.assertTrue(select.select([master], [], [], 1)[0])
            self.assertEqual(
                json.loads(os.read(master, 512)), task("comfyui", "sampling", 67)
            )
        finally:
            link.close()
            os.close(master)
            os.close(slave)

    def test_strict_output(self):
        self.assertIsNone(json.loads(encode(task("codex", "running")))["progress"])
        for v in [False, -1, 101, 4.1]:
            with self.assertRaises(ValueError):
                task("comfyui", "sampling", v)
        with self.assertRaises(ValueError):
            encode({"data": "中" * 180})


if __name__ == "__main__":
    unittest.main()
