"""Preview by default. Write only enumerated ranges following a typed confirmation."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

MODEL = "ESP32-S3-Touch-LCD-1.47-M"
VERSION = "1.0.0"
SEGMENTS = [
    ("bootloader.bin", 0x0000, 0x8000),
    ("partitions.bin", 0x8000, 0x1000),
    ("boot_app0.bin", 0xE000, 0x2000),
    ("firmware.bin", 0x10000, 0x640000),
]


def plan(folder, model, version, port):
    if model != MODEL or version != VERSION or not port.strip():
        raise ValueError("请核对目标板、版本和明确的串口名称")
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    if (manifest.get("board"), manifest.get("version"), manifest.get("chip")) != (
        model,
        version,
        "esp32s3",
    ):
        raise ValueError("固件清单与目标不符")
    rows = manifest.get("images", [])
    if len(rows) != len(SEGMENTS):
        raise ValueError("固件清单不完整")
    cmd = [
        sys.executable,
        "-m",
        "esptool",
        "--chip",
        "esp32s3",
        "--port",
        port,
        "--baud",
        "460800",
        "write_flash",
    ]
    for (name, address, limit), row in zip(SEGMENTS, rows):
        if (row.get("name"), row.get("address")) != (name, address):
            raise ValueError("烧录地址或文件名不符")
        path = folder / name
        size = path.stat().st_size
        if (
            not 0 < size <= limit
            or size != row.get("bytes")
            or hashlib.sha256(path.read_bytes()).hexdigest() != row.get("sha256")
        ):
            raise ValueError("文件校验失败 " + name)
        cmd.extend([hex(address), str(path)])
    return cmd


def main():
    p = argparse.ArgumentParser(description="Clawd Mini 分段烧录；默认预览")
    p.add_argument("--port", required=True)
    p.add_argument("--board", required=True)
    p.add_argument("--version", required=True)
    p.add_argument("--folder", type=Path, default=Path(__file__).resolve().parent)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    cmd = plan(args.folder, args.board, args.version, args.port)
    print(f"目标 {args.board}  |  固件 {args.version}  |  串口 {args.port}")
    for name, offset, _ in SEGMENTS:
        print(f"  {offset:#08x}  {name}")
    print("写入会替换原启动程序、分区表、OTA 选择和应用。默认保留其他扇区。")
    if not args.write:
        print("预览结束。核对板上型号后，显式追加 --write 才进入写入确认。")
        return 0
    if input(f"输入 FLASH {args.port} 以写入：").strip() != f"FLASH {args.port}":
        print("已取消。")
        return 2
    return subprocess.run(cmd, check=False).returncode


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(str(exc))
