#pragma once
// SKU 31199. Schematic + official 03_lvgl_arduino_v8, landscape rotation 1.
namespace Board {
constexpr char model[] = "ESP32-S3-Touch-LCD-1.47-M";
constexpr int dc = 45, cs = 21, clk = 38, mosi = 39, lcd_reset = 40, backlight = 46;
constexpr int sda = 42, scl = 41, touch_reset = 47, touch_irq = 48;
constexpr int touch_address = 0x63, touch_report = 0x01;
constexpr int panel_offset = 34;
// RGB, MX|MV, MX|MY, MY|MV: same MADCTL bits as the vendor demo's GFX driver.
constexpr unsigned char rotation_registers[] = {0x00, 0x60, 0xc0, 0xa0};
constexpr int spi_hz = 40000000;
} // namespace Board
