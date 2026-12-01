#include <Arduino.h>
#include <SPI.h>
#include <Wire.h>
#include "board.h"
#include "panel_init.h"
#include "pet.h"
#include "settings.h"

static void command(uint8_t reg, const uint8_t *data = nullptr, int length = 0) {
    digitalWrite(Board::dc, LOW);
    SPI.transfer(reg);
    digitalWrite(Board::dc, HIGH);
    if (length)
        SPI.writeBytes(data, length);
}
static void beginBus() {
    SPI.beginTransaction(SPISettings(Board::spi_hz, MSBFIRST, SPI_MODE0));
    digitalWrite(Board::cs, LOW);
}
static void endBus() {
    digitalWrite(Board::cs, HIGH);
    SPI.endTransaction();
}
static void initPanel() {
    pinMode(Board::cs, OUTPUT);
    digitalWrite(Board::cs, HIGH);
    pinMode(Board::dc, OUTPUT);
    pinMode(Board::backlight, OUTPUT);
    digitalWrite(Board::backlight, LOW);
    pinMode(Board::lcd_reset, OUTPUT);
    digitalWrite(Board::lcd_reset, LOW);
    delay(20);
    digitalWrite(Board::lcd_reset, HIGH);
    delay(120); // power-on settling only
    SPI.begin(Board::clk, -1, Board::mosi, -1);
    for (auto &op : panel_init) {
        beginBus();
        command(op.reg, op.data, op.count);
        endBus();
        if (op.wait_ms)
            delay(op.wait_ms);
    }
    const uint8_t rot = Board::rotation_registers[pet_rotation()];
    beginBus();
    command(0x36, &rot, 1);
    endBus();
}
static void drawFrame(uint32_t now) {
    auto pixels = pet_draw(now);
    const bool landscape = pet_width() > pet_height();
    const int x = landscape ? 0 : Board::panel_offset, y = landscape ? Board::panel_offset : 0;
    const int last_x = x + pet_width() - 1, last_y = y + pet_height() - 1;
    const uint8_t col[] = {0, (uint8_t)x, (uint8_t)(last_x >> 8), (uint8_t)last_x};
    const uint8_t row[] = {0, (uint8_t)y, (uint8_t)(last_y >> 8), (uint8_t)last_y};
    beginBus();
    command(0x2a, col, 4);
    command(0x2b, row, 4);
    command(0x2c);
    // SPI.writePixels swaps native RGB565 words into panel byte order.
    SPI.writePixels(pixels, WIDTH * HEIGHT * 2);
    endBus();
}
static void readTouch(uint32_t now) {
    static int x = 0, y = 0;
    Wire.beginTransmission(Board::touch_address);
    Wire.write(Board::touch_report);
    if (Wire.endTransmission() != 0 || Wire.requestFrom(Board::touch_address, 6) != 6) {
        pet_cancel_touch();
        return;
    }
    uint8_t b[6];
    for (auto &v : b)
        v = Wire.read();
    if (b[1]) {
        const int mapped = pet_map_touch(((b[2] & 15) << 8) | b[3], ((b[4] & 15) << 8) | b[5]);
        if (mapped < 0)
            return;
        x = mapped & 0xffff;
        y = mapped >> 16;
    }
    pet_contact(b[1] != 0, x, y, now);
}
void setup() {
    Serial.setRxBufferSize(2048);
    Serial.begin(115200); // hardware USB Serial/JTAG CDC, independent of a host
    initPanel();
    Wire.begin(Board::sda, Board::scl);
    Wire.setTimeOut(15);
    pinMode(Board::touch_irq, INPUT);
    pinMode(Board::touch_reset, OUTPUT);
    digitalWrite(Board::touch_reset, LOW);
    delay(200);
    digitalWrite(Board::touch_reset, HIGH);
    delay(300);
    pet_reset(millis());
    drawFrame(millis());
    digitalWrite(Board::backlight, HIGH);
}
void loop() {
    static uint32_t frame = 0, touch = 0, beacon = 0;
    uint32_t now = millis();
    for (int budget = 256; budget && Serial.available(); --budget)
        pet_send_byte(Serial.read(), now);
    if (now - touch >= 18) {
        touch = now;
        readTouch(now);
    }
    if (now - frame >= FRAME_MS) {
        frame = now;
        drawFrame(now);
    }
    // Passive identity beacon: desktop authenticates device type before writing telemetry.
    static const char hello[] = "{\"version\":1,\"type\":\"hello\",\"device\":\"clawd-mini\","
                                "\"board\":\"ESP32-S3-Touch-LCD-1.47-M\",\"firmware\":\"1.0.0\"}\n";
    if (now - beacon >= 1500 && Serial && Serial.availableForWrite() >= (int)sizeof(hello)) {
        Serial.write((const uint8_t *)hello, sizeof(hello) - 1);
        beacon = now;
    }
    yield();
}
