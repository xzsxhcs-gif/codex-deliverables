"""Read-only observer. HTTP reconciles queue/history, websocket provides node events."""

import json
import socket
import time
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler
import websocket
from ..events import task

LOADERS = {
    "CheckpointLoaderSimple",
    "CheckpointLoader",
    "UNETLoader",
    "VAELoader",
    "CLIPLoader",
    "DualCLIPLoader",
    "LoraLoader",
    "CheckpointLoaderNF4",
}
SAMPLERS = {"KSampler", "KSamplerAdvanced", "SamplerCustom", "SamplerCustomAdvanced"}


def job_id(s):
    return (
        isinstance(s, str)
        and 0 < len(s) <= 100
        and all(c.isascii() and (c.isalnum() or c in "-_") for c in s)
    )


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Observer:
    def __init__(self, publish):
        self.publish = publish
        self.current = None
        self.nodes = {}
        self.count = 0
        self.seen = None
        self.phase = "idle"
        self.pct = None
        self.ended = None

    def emit(self, status, progress=None):
        self.phase, self.pct = status, progress
        e = task("comfyui", status, progress, self.count)
        if e != self.seen:
            self.publish(e)
            self.seen = e

    def finish(self, status):
        self.ended = self.current
        self.current = None
        self.nodes = {}
        self.emit(status)

    def poll(self, q, history):
        running = q.get("queue_running", [])
        waiting = q.get("queue_pending", [])
        self.count = min(65535, len(waiting) + len(running))
        row = running[0] if running else []
        new = row[1] if len(row) > 2 and job_id(row[1]) else None
        if self.current and new != self.current:
            record = history(self.current).get(self.current, {})
            info = record.get("status", {})
            if info.get("status_str") == "error":
                self.finish("failed")
            elif info.get("completed") and info.get("status_str") == "success":
                self.finish("completed")
            else:
                self.current = None
                self.emit("idle")  # vanished / cleared is unknown
        if new:
            if new == self.ended:
                return
            # Keep only class names, never retain workflow inputs or outputs.
            self.nodes = (
                {
                    str(k): v.get("class_type")
                    for k, v in row[2].items()
                    if isinstance(v, dict)
                }
                if isinstance(row[2], dict)
                else {}
            )
            if new != self.current:
                self.current = new
                self.emit("running")
            else:
                self.emit(self.phase, self.pct)
        elif waiting:
            self.emit("waiting")
        elif self.phase not in ("completed", "failed"):
            self.emit("idle")

    def event(self, msg):
        kind = msg.get("type")
        d = msg.get("data")
        if not isinstance(d, dict):
            return
        pid = d.get("prompt_id")
        if not job_id(pid) or pid == self.ended:
            return
        if self.current and pid != self.current:
            return
        if kind not in (
            "execution_start",
            "executing",
            "execution_success",
            "execution_error",
            "execution_interrupted",
            "progress",
        ):
            return
        self.current = pid
        if kind == "execution_start":
            self.emit("running")
        elif kind in ("execution_error", "execution_interrupted"):
            self.finish("failed")
        elif kind == "execution_success":
            self.finish("completed")
        elif kind == "executing" and d.get("node") is not None:
            name = self.nodes.get(str(d["node"])) or d.get("class_type")
            self.emit("loading" if name in LOADERS else "running")
        elif kind == "progress":
            v, m = d.get("value"), d.get("max")
            if type(v) is int and type(m) is int and 0 <= v <= m and m > 0:
                # Unknown/custom progress nodes cannot be identified as a sampler.
                name = self.nodes.get(str(d.get("node"))) or d.get("class_type")
                self.emit("sampling" if name in SAMPLERS else "running", v * 100 // m)


def monitor(base, publish, stop):
    if not base:
        return
    base = base.rstrip("/")
    http = build_opener(ProxyHandler({}), NoRedirect())

    def get(path):
        with http.open(base + path, timeout=2) as response:
            payload = response.read(12 * 1024 * 1024 + 1)
            if len(payload) > 12 * 1024 * 1024:
                raise ValueError("response size")
            return json.loads(payload)

    ws = None
    observer = Observer(publish)
    poll_at = socket_at = snapshot_at = 0.0
    failures = 0
    try:
        while not stop.is_set():
            now = time.monotonic()
            if now >= poll_at:
                poll_at = now + 3
                try:
                    observer.poll(
                        get("/queue"),
                        lambda pid: get("/history/" + quote(pid, safe="")),
                    )
                    failures = 0
                except (
                    OSError,
                    ValueError,
                    KeyError,
                    TypeError,
                    IndexError,
                    AttributeError,
                ):
                    failures += 1
                    if failures == 2:
                        observer = Observer(publish)
                        observer.emit("idle")
            if observer.current and now >= snapshot_at:
                snapshot_at = now + 1
                try:
                    msg = get("/clawd-mini/progress")
                    if msg.get("data", {}).get("prompt_id") == observer.current:
                        observer.event(msg)
                except HTTPError as exc:
                    if exc.code in (403, 404, 501):
                        snapshot_at = now + 60
                except (OSError, ValueError, AttributeError):
                    pass
            if ws is None and now >= socket_at:
                socket_at = now + 6
                try:
                    ws = websocket.create_connection(
                        "ws" + base[4:] + "/ws",
                        timeout=1,
                        suppress_origin=True,
                        http_no_proxy=["localhost", "127.0.0.1", "::1"],
                    )
                    ws.settimeout(0.5)
                except (OSError, websocket.WebSocketException):
                    ws = None
            if ws is None:
                stop.wait(0.5)
                continue
            try:
                msg = ws.recv()
                if msg == "":
                    raise ConnectionError()
                if isinstance(msg, str) and len(msg) < 256000:
                    observer.event(json.loads(msg))
            except (socket.timeout, websocket.WebSocketTimeoutException):
                pass
            except (OSError, websocket.WebSocketException, ValueError, AttributeError):
                ws.close()
                ws = None
    finally:
        if ws:
            ws.close()
