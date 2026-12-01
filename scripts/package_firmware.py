import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
from zipfile import ZipFile, ZIP_DEFLATED
from flash import MODEL, VERSION, SEGMENTS, plan

root = Path(__file__).resolve().parents[1]
build = root / "firmware/.pio/build/waveshare_s3_touch_147_m"
packages = (
    Path(os.environ.get("PLATFORMIO_CORE_DIR", Path.home() / ".platformio"))
    / "packages"
)
out = Path(sys.argv[1] if len(sys.argv) > 1 else root / "dist")
folder = out / ("Clawd-Mini-" + VERSION + "-firmware")
folder.mkdir(parents=True, exist_ok=True)
images = []
for name, offset, _ in SEGMENTS:
    path = (
        packages / "framework-arduinoespressif32/tools/partitions"
        if name == "boot_app0.bin"
        else build
    ) / name
    target = folder / name
    shutil.copyfile(path, target)
    images.append(
        dict(
            name=name,
            address=offset,
            bytes=target.stat().st_size,
            sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        )
    )
(folder / "manifest.json").write_text(
    json.dumps(
        dict(board=MODEL, version=VERSION, chip="esp32s3", images=images), indent=2
    )
    + "\n",
    encoding="utf8",
)
shutil.copyfile(root / "scripts/flash.py", folder / "flash.py")
shutil.copyfile(root / "docs/flashing.md", folder / "README.md")
plan(folder, MODEL, VERSION, "PREVIEW")
with ZipFile(out / (folder.name + ".zip"), "w", compression=ZIP_DEFLATED) as z:
    for p in sorted(folder.iterdir()):
        z.write(p, p.name)
print(folder)
