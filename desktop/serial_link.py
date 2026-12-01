"""Listen for a Clawd identity frame before sending any computer data."""

import json
import logging
import time
import serial
from serial.tools import list_ports
from .events import encode


def ports():
    return list(list_ports.comports())


def candidates(manual, devices):
    if manual:
        return [manual]
    return sorted(p.device for p in devices if p.vid == 0x303A)


class Link:
    def __init__(self, manual="", opener=None, enumerate_ports=ports):
        self.manual = manual
        self.open = opener or self._open
        self.enumerate = enumerate_ports
        self.dev = None
        self.ready = False
        self.port = ""
        self.last_seen = 0.0
        self.retry = 0.0
        self.index = 0
        self.buf = bytearray()
        self.drop = False

    @staticmethod
    def _open(name):
        dev = serial.Serial(port=None, baudrate=115200, timeout=0, write_timeout=0.25)
        dev.dtr = False
        dev.rts = False
        dev.port = name
        dev.open()
        return dev

    def close(self):
        if self.dev:
            try:
                self.dev.close()
            except OSError:
                pass
        self.dev = None
        self.ready = False
        self.buf.clear()
        self.drop = False

    def _read(self, chunk, now):
        for b in chunk:
            if b != 10:
                if len(self.buf) < 512:
                    self.buf.append(b)
                else:
                    self.drop = True
                continue
            try:
                msg = None if self.drop else json.loads(self.buf.decode("utf8"))
                if (
                    isinstance(msg, dict)
                    and type(msg.get("version")) is int
                    and msg["version"] == 1
                    and msg.get("type") == "hello"
                    and msg.get("device") == "clawd-mini"
                ):
                    if not self.ready:
                        logging.info("已识别设备 %s", self.port)
                    self.ready = True
                    self.last_seen = now
            except (ValueError, RecursionError):
                pass
            self.buf.clear()
            self.drop = False

    def poll(self, now=None):
        now = time.monotonic() if now is None else now
        try:
            if self.dev is None and now >= self.retry:
                self.retry = now + 2
                names = candidates(self.manual, self.enumerate())
                if names:
                    self.port = names[self.index % len(names)]
                    self.index += 1
                    self.dev = self.open(self.port)
                    self.last_seen = now
            if self.dev:
                self._read(self.dev.read(min(2048, self.dev.in_waiting)), now)
                if now - self.last_seen > (7 if self.ready else 3.5):
                    self.close()
        except (OSError, serial.SerialException):
            self.close()
            self.retry = now + 2
        return self.ready

    def send(self, event):
        if not self.ready:
            return False
        try:
            data = encode(event)
            if self.dev.write(data) != len(data):
                raise OSError("partial write")
            return True
        except (OSError, serial.SerialException):
            self.close()
            return False
