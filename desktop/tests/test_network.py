"""Use an in-process ComfyUI stand-in over real loopback TCP and websocket."""

import asyncio
import importlib.util
from pathlib import Path
import threading
import unittest
from types import SimpleNamespace
from aiohttp import web
from desktop.adapters.comfy import monitor


class Network(unittest.IsolatedAsyncioTestCase):
    async def test_http_ws_and_filtered_data(self):
        calls, events = [], []
        row = [1, "job-x", {"8": {"class_type": "KSampler", "inputs": {"seed": 12345}}}]
        ready = asyncio.Event()

        async def queue(req):
            calls.append(req.method + " " + req.path)
            return web.json_response({"queue_running": [row], "queue_pending": []})

        async def snap(req):
            calls.append(req.method + " " + req.path)
            return web.json_response(
                {
                    "type": "progress",
                    "data": {"prompt_id": "job-x", "node": "8", "value": 6, "max": 20},
                }
            )

        async def ws(req):
            calls.append(req.method + " " + req.path)
            sock = web.WebSocketResponse()
            await sock.prepare(req)
            await sock.send_bytes(b"preview ignored")
            await sock.send_json(
                {
                    "type": "progress",
                    "data": {"prompt_id": "job-x", "node": "8", "value": 15, "max": 20},
                }
            )
            await sock.send_json(
                {"type": "execution_success", "data": {"prompt_id": "job-x"}}
            )
            async for _ in sock:
                pass
            return sock

        app = web.Application()
        app.router.add_get("/ws", ws)
        app.router.add_get("/queue", queue)
        app.router.add_get("/clawd-mini/progress", snap)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        port = runner.addresses[0][1]
        loop = asyncio.get_running_loop()
        stop = threading.Event()

        def emit(e):
            events.append(e)
            if e["status"] == "completed":
                loop.call_soon_threadsafe(ready.set)

        job = asyncio.create_task(
            asyncio.to_thread(monitor, f"http://127.0.0.1:{port}", emit, stop)
        )
        try:
            await asyncio.wait_for(ready.wait(), 8)
            self.assertEqual(
                [e["progress"] for e in events if e["status"] == "sampling"], [30, 75]
            )
            self.assertEqual(
                set(calls), {"GET /queue", "GET /clawd-mini/progress", "GET /ws"}
            )
            self.assertNotIn("seed", str(events))
        finally:
            stop.set()
            await asyncio.wait_for(job, 4)
            await runner.cleanup()

    def test_optional_comfy_snapshot(self):
        path = (
            Path(__file__).resolve().parents[2] / "integrations/clawd_comfy/snapshot.py"
        )
        spec = importlib.util.spec_from_file_location("snapshot", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        item = dict(state=SimpleNamespace(value="running"), value=0.0, max=1.0)
        graph = SimpleNamespace(
            get_node=lambda _: {
                "class_type": "KSampler",
                "inputs": {"private": "hidden"},
            }
        )
        reg = SimpleNamespace(prompt_id="job-1", nodes={"3": item}, dynprompt=graph)
        self.assertEqual(mod.snapshot(reg)["type"], "executing")
        item.update(value=3.0, max=10.0)
        s = mod.snapshot(reg)
        self.assertEqual(s["type"], "progress")
        self.assertEqual(s["data"]["value"], 3)
        self.assertNotIn("private", str(s))
