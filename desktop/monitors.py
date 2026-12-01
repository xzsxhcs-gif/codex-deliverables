import os
import psutil

try:
    import pynvml
except ImportError:
    pynvml = None


class Metrics:
    def __init__(self):
        self.nv = None
        if pynvml:
            try:
                pynvml.nvmlInit()
                self.nv = pynvml.nvmlDeviceGetHandleByIndex(0)
            except pynvml.NVMLError:
                pass
        psutil.cpu_percent()

    def close(self):
        if self.nv is not None:
            try:
                pynvml.nvmlShutdown()
            except pynvml.NVMLError:
                pass

    def sample(self):
        e = dict(
            version=1,
            type="system",
            cpu=round(psutil.cpu_percent()),
            memory=round(psutil.virtual_memory().percent),
            gpu=None,
            vram=None,
        )
        if self.nv is not None:
            try:
                e["gpu"] = int(pynvml.nvmlDeviceGetUtilizationRates(self.nv).gpu)
            except pynvml.NVMLError:
                pass
            try:
                m = pynvml.nvmlDeviceGetMemoryInfo(self.nv)
                if m.total:
                    e["vram"] = round(m.used / m.total * 100)
            except pynvml.NVMLError:
                pass
            try:
                e["gpu_temp"] = pynvml.nvmlDeviceGetTemperature(
                    self.nv, pynvml.NVML_TEMPERATURE_GPU
                )
            except pynvml.NVMLError:
                pass
        return e


def running_apps(csv):
    wanted = {s.strip().casefold() for s in csv.split(",") if s.strip()}
    if not wanted:
        return []
    found = set()
    for proc in psutil.process_iter(["name"], ad_value=""):
        name = (proc.info["name"] or "").casefold()
        if name in wanted:
            found.add(name)
    return sorted(found)


def session_events(notify, stop):
    if os.name != "nt":
        return
    import ctypes
    import win32api, win32gui, win32ts

    # A real, invisible top-level window receives both power and WTS session broadcasts.
    def handler(hwnd, msg, wparam, lparam):
        if msg == 0x2B1 and wparam in (7, 8):
            notify("locked", wparam == 7)
        elif msg == 0x218 and wparam in (4, 7, 18):
            notify("suspended", wparam == 4)
        return win32gui.DefWindowProc(hwnd, msg, wparam, lparam)

    wc = win32gui.WNDCLASS()
    wc.hInstance = win32api.GetModuleHandle(None)
    wc.lpszClassName = "ClawdMiniSession" + str(id(stop))
    wc.lpfnWndProc = handler
    atom = win32gui.RegisterClass(wc)
    hwnd = win32gui.CreateWindow(atom, "", 0, 0, 0, 0, 0, 0, 0, wc.hInstance, None)
    try:
        win32ts.WTSRegisterSessionNotification(hwnd, 0)
        # Query whether the current interactive input desktop is accessible.
        u = ctypes.windll.user32
        u.OpenInputDesktop.restype = ctypes.c_void_p
        desk = u.OpenInputDesktop(0, False, 0x0001)
        try:
            if not desk:
                notify("locked", True)
            else:
                name = ctypes.create_unicode_buffer(256)
                length = ctypes.c_ulong()
                if u.GetUserObjectInformationW(
                    ctypes.c_void_p(desk),
                    2,
                    name,
                    ctypes.sizeof(name),
                    ctypes.byref(length),
                ):
                    notify("locked", name.value.casefold() == "winlogon")
        finally:
            if desk:
                u.CloseDesktop(ctypes.c_void_p(desk))
        while not stop.is_set():
            win32gui.PumpWaitingMessages()
            stop.wait(0.15)
    finally:
        win32ts.WTSUnRegisterSessionNotification(hwnd)
        win32gui.DestroyWindow(hwnd)
        win32gui.UnregisterClass(wc.lpszClassName, wc.hInstance)
