"""Package verified, matching Clawd Mini sources and binaries into one ZIP."""
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "releases/clawd-mini.json").read_text(encoding="utf8"))
VERSION, SOURCE = SPEC["version"], SPEC["source"]
NAME = f"Clawd-Mini-{VERSION}-Full"


def verify(condition, message):
    if not condition:
        raise ValueError(message)


def main(windows_zip, output_dir):
    verify(re.fullmatch(r"\d+\.\d+\.\d+", VERSION), "Invalid release version")
    verify(re.fullmatch(r"[0-9a-f]{40}", SOURCE), "Invalid source commit")
    raw = windows_zip.read_bytes()
    verify(hashlib.sha256(raw).hexdigest() == SPEC["windows_archive_sha256"], "Windows artifact SHA-256 mismatch")
    with ZipFile(io.BytesIO(raw)) as artifact:
        exe = artifact.read("Clawd-Mini.exe")
    verify(exe[:2] == b"MZ", "Missing Windows executable")
    tree = subprocess.check_output(["git", "archive", "--format=zip", SOURCE], cwd=ROOT)
    assets = {"Windows/Clawd-Mini.exe": exe}
    executable_paths = set()
    with ZipFile(io.BytesIO(tree)) as source:
        for entry in source.infolist():
            if not entry.is_dir():
                dest = "Source/" + entry.filename
                assets[dest] = source.read(entry)
                if (entry.external_attr >> 16) & 0o111:
                    executable_paths.add(dest)
        assets["Simulator/Clawd-Mini.html"] = source.read("downloads/Clawd-Mini.html")
        firmware = source.read(f"downloads/Clawd-Mini-{VERSION}-firmware.zip")
    with ZipFile(io.BytesIO(firmware)) as archive:
        meta = json.loads(archive.read("manifest.json"))
        verify(meta["board"] == "ESP32-S3-Touch-LCD-1.47-M" and meta["version"] == VERSION, "Firmware identity mismatch")
        for item in meta["images"]:
            data = archive.read(item["name"])
            verify(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"], item["name"])
        for name in archive.namelist():
            assets["Firmware/" + name] = archive.read(name)
    assets["先读我.txt"] = f"""Clawd Mini {VERSION} 完整交付包
目标板为微雪 ESP32-S3-Touch-LCD-1.47-M 带排针版。固件默认横屏 320×172。

1. 解压整个 ZIP；手机或电脑上用浏览器打开 Simulator/Clawd-Mini.html 即可试玩。
2. Windows x64 电脑双击 Windows/Clawd-Mini.exe。首次使用见 Source/docs/windows.md。
3. 烧录前阅读 Firmware/README.md。预览和写入都需要明确串口、型号和版本。
4. 完整工程、固定版本依赖清单、测试、截图、许可证及可选 ComfyUI 扩展都在 Source/。
5. 云端与实物验收范围见 Source/docs/verification.md。首版只需 USB 供电。

源码提交 {SOURCE}
包内 SHA256SUMS.txt 按相对路径列出每个交付文件的 SHA-256。
""".encode("utf-8-sig")
    assets["SHA256SUMS.txt"] = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(assets.items())).encode()
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{NAME}.zip"
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as bundle:
        for name, data in sorted(assets.items()):
            entry = ZipInfo(f"{NAME}/{name}")
            entry.create_system = 3
            entry.external_attr = (0o100755 if name in executable_paths else 0o100644) << 16
            bundle.writestr(entry, data, compress_type=ZIP_DEFLATED)
    with ZipFile(path) as bundle:
        verify(bundle.testzip() is None, "ZIP CRC check failed")
    print(f"{path} | {len(assets)} files | {path.stat().st_size} bytes | SHA-256 {hashlib.sha256(path.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
