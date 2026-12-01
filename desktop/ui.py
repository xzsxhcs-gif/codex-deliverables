import os
import subprocess
import sys
from pathlib import Path
from queue import Queue, Empty
from threading import Thread
import tkinter as tk
from tkinter import ttk, messagebox
from . import config
from .events import Mailbox
from .serial_link import ports
from .service import Service

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart(enabled=None):
    if os.name != "nt":
        return False
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
        if enabled is None:
            try:
                winreg.QueryValueEx(k, "ClawdMini")
                return True
            except FileNotFoundError:
                return False
        if enabled:
            if getattr(sys, "frozen", False):
                cmd = [sys.executable, "--tray"]
            else:
                cmd = [
                    str(Path(sys.executable).with_name("pythonw.exe")),
                    str(Path(__file__).resolve().parents[1] / "launcher.py"),
                    "--tray",
                ]
            winreg.SetValueEx(
                k, "ClawdMini", 0, winreg.REG_SZ, subprocess.list2cmdline(cmd)
            )
        else:
            try:
                winreg.DeleteValue(k, "ClawdMini")
            except FileNotFoundError:
                pass


def run(hidden=False):
    from PIL import Image, ImageDraw
    import pystray

    root = tk.Tk()
    root.title("Clawd Mini · 连接设置")
    root.geometry("485x425")
    root.minsize(420, 400)
    outer = ttk.Frame(root, padding=20)
    outer.pack(fill="both", expand=True)
    current = config.load()
    updates, actions = Queue(), Queue()
    service = Service(current, updates)
    box = Mailbox()
    port, comfy, apps = (
        tk.StringVar(value=v)
        for v in (current.port or "自动识别", current.comfy, current.apps)
    )
    auto = tk.BooleanVar(value=autostart())
    info, stats = tk.StringVar(value="正在寻找 Clawd Mini…"), tk.StringVar()
    ttk.Label(outer, text="Clawd Mini", font=("Segoe UI", 22, "bold")).pack(anchor="w")
    ttk.Label(outer, textvariable=info).pack(anchor="w", pady=(0, 8))
    form = ttk.Frame(outer)
    form.pack(fill="x")
    form.columnconfigure(1, weight=1)

    def row(i, label, widget):
        ttk.Label(form, text=label).grid(
            row=i, column=0, sticky="w", pady=5, padx=(0, 8)
        )
        widget.grid(row=i, column=1, sticky="ew")

    combo = ttk.Combobox(
        form,
        textvariable=port,
        postcommand=lambda: combo.configure(
            values=["自动识别"] + [p.device for p in ports()]
        ),
    )
    row(0, "USB 串口", combo)
    row(1, "ComfyUI 地址", ttk.Entry(form, textvariable=comfy))
    row(2, "关注的 .exe（逗号分隔）", ttk.Entry(form, textvariable=apps))
    ttk.Checkbutton(outer, text="登录 Windows 后启动到托盘", variable=auto).pack(
        anchor="w", pady=5
    )
    pending = None

    def apply():
        nonlocal pending
        try:
            new = config.Config(
                "" if port.get().strip() == "自动识别" else port.get().strip(),
                comfy.get().strip(),
                apps.get().strip(),
            ).checked()
            config.save(new)
            autostart(auto.get())
        except (OSError, ValueError) as e:
            messagebox.showerror("无法保存", str(e))
            return
        pending = new
        service.stop.set()
        info.set("正在应用连接设置…")

    ttk.Button(outer, text="保存并重新连接", command=apply).pack(anchor="w")
    ttk.Separator(outer).pack(fill="x", pady=10)
    ttk.Label(outer, textvariable=stats, wraplength=420).pack(anchor="w")
    ttk.Label(outer, text="手动 Codex 事件").pack(anchor="w", pady=(8, 3))
    bar = ttk.Frame(outer)
    bar.pack(anchor="w")
    for label, key in [
        ("执行", "running"),
        ("测试", "testing"),
        ("完成", "completed"),
        ("失败", "failed"),
        ("清除", "idle"),
    ]:
        ttk.Button(
            bar, text=label, width=6, command=lambda s=key: box.put("codex", s)
        ).pack(side="left", padx=(0, 3))
    img = Image.new("RGB", (64, 64), "#1d2822")
    d = ImageDraw.Draw(img)
    for x in (13, 39):
        d.rounded_rectangle((x, 17, x + 12, 39), 5, fill="#7ff3cb")
    d.arc((24, 38, 41, 48), 0, 180, fill="#7ff3cb", width=3)
    tray = pystray.Icon(
        "ClawdMini",
        img,
        "Clawd Mini",
        pystray.Menu(
            pystray.MenuItem("连接设置", lambda *_: actions.put("show"), default=True),
            pystray.MenuItem("退出", lambda *_: actions.put("exit")),
        ),
    )

    def close():
        service.stop.set()
        tray.stop()
        root.destroy()

    def refresh():
        nonlocal service, pending
        try:
            while True:
                action = actions.get_nowait()
                if action == "exit":
                    close()
                    return
                root.deiconify()
                root.lift()
        except Empty:
            pass
        if pending and not service.thread.is_alive():
            service = Service(pending, updates)
            pending = None
        try:
            while True:
                dev, names, m = updates.get_nowait()
                info.set(
                    "USB 已连接 · " + dev
                    if dev
                    else "等待 USB 设备 · 请确认数据线和串口"
                )

                def val(k):
                    return "—" if m.get(k) is None else str(m[k]) + "%"

                stats.set(
                    f"CPU {val('cpu')}   GPU {val('gpu')}   内存 {val('memory')}   显存 {val('vram')}\n关注应用 · "
                    + ("、".join(names) or "无运行项")
                )
        except Empty:
            pass
        root.after(350, refresh)

    root.protocol("WM_DELETE_WINDOW", root.withdraw)
    if hidden:
        root.withdraw()
    Thread(target=tray.run, daemon=True).start()
    refresh()
    root.mainloop()
