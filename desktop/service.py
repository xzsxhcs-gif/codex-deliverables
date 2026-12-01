"""One owner for the serial port. Workers publish sanitized events into a local queue."""

from queue import Queue, Empty
from threading import Event, Thread
import logging
import time
from . import monitors
from .adapters.comfy import monitor
from .events import Mailbox, task
from .serial_link import Link


class Service:
    def __init__(self, config, updates):
        self.config = config
        self.updates = updates
        self.stop = Event()
        self.inbox = Queue()
        self.thread = Thread(target=self.run, daemon=True, name="clawd-link")
        self.thread.start()

    def run(self):
        link = Link(self.config.port)
        box = Mailbox()
        samples = monitors.Metrics()
        threads = []

        def start(fn, *args):
            def guarded():
                try:
                    fn(*args)
                except Exception:
                    logging.exception("状态监视线程停止")

            t = Thread(target=guarded, daemon=True)
            threads.append(t)
            t.start()

        start(monitor, self.config.comfy, self.inbox.put, self.stop)
        start(monitors.session_events, lambda k, v: self.inbox.put({k: v}), self.stop)
        flags = {"locked": False, "suspended": False}
        last_tasks = {}
        last_system = None
        started = time.time() - 2
        cursor = 0
        ready = False
        next_sample = next_apps = next_mail = 0.0
        apps = []
        try:
            while not self.stop.is_set():
                now = time.monotonic()
                before = ready
                ready = link.poll(now)
                if ready and not before:
                    link.send({"version": 1, "type": "heartbeat"})
                    if last_system:
                        link.send(last_system)
                    for event, received in last_tasks.values():
                        if (
                            event["status"] not in ("completed", "failed")
                            or now - received < 10
                        ):
                            link.send(event)
                if now >= next_mail:
                    for cursor, src, status, pct in box.after(cursor, started):
                        self.inbox.put(task(src, status, pct))
                    next_mail = now + 0.45
                for _ in range(256):
                    try:
                        event = self.inbox.get_nowait()
                    except Empty:
                        break
                    if event.get("type") == "task":
                        last_tasks[event["source"]] = (event, now)
                        link.send(event)
                    else:
                        flags.update(event)
                        link.send(dict(version=1, type="system", **flags))
                if now >= next_apps:
                    apps = monitors.running_apps(self.config.apps)
                    next_apps = now + 5
                if now >= next_sample or before != ready:
                    last_system = samples.sample() | flags | {"apps_running": len(apps)}
                    link.send({"version": 1, "type": "heartbeat"})
                    link.send(last_system)
                    self.updates.put((link.port if ready else "", apps, last_system))
                    next_sample = now + 2
                self.stop.wait(0.10)
        except Exception:
            logging.exception("监视服务意外停止")
            self.updates.put(("", [], {}))
        finally:
            self.stop.set()
            link.close()
            samples.close()
            for t in threads:
                t.join(timeout=4)
