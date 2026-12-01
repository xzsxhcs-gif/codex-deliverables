import logging
from logging.handlers import RotatingFileHandler
import os
import sys
from .config import HOME


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["event"]:
        from .adapters.codex import run

        return run(args[1:])
    if args == ["--self-test"]:
        from .events import task, encode
        from .serial_link import candidates

        assert encode(task("codex", "testing")).endswith(b"\n")
        assert candidates("", []) == []
        if os.name == "nt":
            import tkinter as tk
            from threading import Event
            import pystray
            from .monitors import session_events
            from .adapters.comfy import Observer

            root = tk.Tk()
            root.withdraw()
            root.update_idletasks()
            root.destroy()
            assert callable(pystray.Icon) and callable(Observer)
            stop = Event()
            stop.set()
            session_events(lambda *_: None, stop)
        return 0
    HOME.mkdir(exist_ok=True, parents=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            RotatingFileHandler(
                HOME / "clawd.log", maxBytes=200000, backupCount=2, encoding="utf8"
            )
        ],
    )
    if os.name == "nt":
        import win32event, win32api, winerror

        mutex = win32event.CreateMutex(None, False, "Local\\ClawdMini-Desktop")
        if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
            return 0
    from .ui import run

    run("--tray" in args)
    return 0
