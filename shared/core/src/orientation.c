#include "internal.h"

static int rotation = CLAWD_ROTATION;
int pet_rotation(void) { return rotation; }
int pet_width(void) { return rotation % 2 ? WIDTH : HEIGHT; }
int pet_height(void) { return rotation % 2 ? HEIGHT : WIDTH; }
void pet_set_rotation(int value) {
    if (value < 0 || value > 3 || value == rotation)
        return;
    pet_cancel_touch();
    rotation = value;
}
// AXS5106L native coordinates are 172 x 320. Match all four vendor transforms.
// Packed return value: x in low 16 bits, y in high 16 bits; -1 means invalid.
int pet_map_touch(int raw_x, int raw_y) {
    if (raw_x < 0 || raw_x >= HEIGHT || raw_y < 0 || raw_y >= WIDTH)
        return -1;
    switch (rotation) {
    case 0:
        return (raw_y << 16) | (HEIGHT - 1 - raw_x);
    case 1:
        return (raw_x << 16) | raw_y;
    case 2:
        return ((WIDTH - 1 - raw_y) << 16) | raw_x;
    default:
        return ((HEIGHT - 1 - raw_x) << 16) | (WIDTH - 1 - raw_y);
    }
}
