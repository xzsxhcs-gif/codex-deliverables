"""Compare board settings and every JD9853 command with Waveshare's touch demo ZIP."""

import argparse
import hashlib
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = "82510e02ac1fd8e4d14f42dacf552130f96b7536a45f49f90800b3f93b6c379c"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def instructions(source):
    body = source.split("static const uint8_t init_operations[] = {", 1)[1].split(
        "};", 1
    )[0]
    tokens = iter(
        t.strip() for t in re.sub(r"//[^\n]*", "", body).split(",") if t.strip()
    )
    result = []
    for op in tokens:
        if op in ("BEGIN_WRITE", "END_WRITE"):
            continue
        if op == "DELAY":
            result[-1][2] = int(next(tokens))
            continue
        if op == "WRITE_BYTES":
            result[-1][1] = [int(next(tokens), 0) for _ in range(int(next(tokens)))]
            continue
        cmd = int(next(tokens), 0)
        n = {"WRITE_C8_D16": 2, "WRITE_C8_D8": 1, "WRITE_COMMAND_8": 0}[op]
        result.append([cmd, [int(next(tokens), 0) for _ in range(n)], 0])
    return result


def main(path):
    require(
        hashlib.sha256(path.read_bytes()).hexdigest() == EXPECTED,
        "示例 ZIP 校验失败，请使用文档中的同一版本",
    )
    with zipfile.ZipFile(path) as z:

        def read(suffix):
            return z.read(next(n for n in z.namelist() if n.endswith(suffix))).decode(
                "utf8"
            )

        src = read("03_lvgl_arduino_v8.ino")
        touch = read(
            "Arduino/libraries/esp_lcd_touch_axs5106l/esp_lcd_touch_axs5106l.h"
        )
    board = (ROOT / "firmware/include/board.h").read_text()
    pins = {
        k: int(v, 0) for k, v in re.findall(r"(\w+)\s*=\s*(0x[0-9a-fA-F]+|\d+)", board)
    }
    defs = dict(
        re.findall(r"#define\s+(\w+)\s+(0[xX][0-9a-fA-F]+|\d+)", src + "\n" + touch)
    )
    for own, up in {
        "sda": "Touch_I2C_SDA",
        "scl": "Touch_I2C_SCL",
        "touch_reset": "Touch_RST",
        "touch_irq": "Touch_INT",
        "backlight": "GFX_BL",
        "touch_address": "AXS5106L_ADDR",
        "touch_report": "AXS5106L_TOUCH_DATA_REG",
    }.items():
        require(pins[own] == int(defs[up], 0), own)
    spi = re.search(r"new Arduino_ESP32SPI\(([^)]*)", src)[1]
    require(
        [int(v) for v in re.findall(r"\d+", spi)]
        == [pins[k] for k in ("dc", "cs", "clk", "mosi")],
        "SPI",
    )
    require(
        re.search(r"bus,\s*" + str(pins["lcd_reset"]) + r"\s*/\* RST", src), "LCD RST"
    )
    require(
        re.search(r"172\s*/\* width \*/,\s*320\s*/\* height", src), "panel geometry"
    )
    table = (ROOT / "firmware/include/panel_init.h").read_text()
    records = []
    for cmd, n, delay, raw in re.findall(r"\{(0x\w+),(\d+),(\d+),\{([^}]*)\}\}", table):
        values = [int(v, 0) for v in raw.split(",")][: int(n)]
        require(len(values) == int(n), "register length")
        records.append([int(cmd, 0), values, int(delay)])
    require(records == instructions(src), "JD9853 寄存器序列不一致")
    print(
        f"Matched SPI, reset, backlight, touch, geometry and {len(records)} JD9853 commands."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("zip", type=Path)
    main(p.parse_args().zip)
