"""Small local event mailbox. Store only a source, an enum, a number and a timestamp."""

import json
import sqlite3
import time
from contextlib import closing
from .config import HOME

STATES = {
    "idle",
    "waiting",
    "running",
    "testing",
    "loading",
    "sampling",
    "completed",
    "failed",
}


def task(source, status, progress=None, queue=None):
    if source not in ("codex", "comfyui") or status not in STATES:
        raise ValueError("无效的任务事件")
    if progress is not None and (type(progress) is not int or not 0 <= progress <= 100):
        raise ValueError("无效的进度")
    event = dict(
        version=1, type="task", source=source, status=status, progress=progress
    )
    if queue is not None and type(queue) is int and 0 <= queue <= 65535:
        event["queue"] = queue
    return event


def encode(event):
    data = json.dumps(
        event, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode()
    if len(data) > 512:
        raise ValueError("协议消息超过 512 字节")
    return data + b"\n"


class Mailbox:
    def __init__(self, path=None):
        self.path = path or HOME / "events.sqlite"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, source TEXT, status TEXT, pct INTEGER)"
            )

    def connect(self):
        return sqlite3.connect(self.path, timeout=3)

    def put(self, source, status, pct=None):
        task(source, status, pct)
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM events WHERE ts < ?", (time.time() - 86400,))
            db.execute(
                "INSERT INTO events(ts,source,status,pct) VALUES(?,?,?,?)",
                (time.time(), source, status, pct),
            )

    def after(self, cursor, started):
        with closing(self.connect()) as db:
            return db.execute(
                "SELECT id,source,status,pct FROM events WHERE id>? AND ts>=? ORDER BY id LIMIT 256",
                (cursor, started),
            ).fetchall()
