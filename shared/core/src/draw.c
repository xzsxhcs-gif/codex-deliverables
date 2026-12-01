// RGB565 renderer shared byte-for-byte by the MCU and browser (WebAssembly).
#include "internal.h"
#include "labels.h"
#include "font.inc"
static uint16_t pixels[WIDTH * HEIGHT];
static int width, height, face_top, eye_spacing;
typedef struct {
    int left, right, tilt, bend, gaze, mouth, opening, skew;
} Pose;
static const Pose poses[FACE_COUNT] = {
    {46, 46, 0, 0, 0, 7, 0, 0},   {9, 9, 0, 15, 0, 10, 9, 0},    {31, 39, -3, 1, 13, 0, 0, 4},
    {27, 27, -5, 0, 0, 1, 0, 0},  {20, 20, -12, 0, 0, -8, 0, 0}, {24, 46, 3, 1, 3, 0, 0, 6},
    {52, 52, 0, 0, 0, 0, 12, 0},  {15, 15, 0, -3, 0, -2, 0, 0},  {5, 5, 0, -8, 0, 2, 0, 0},
    {25, 25, 9, -3, 0, -7, 0, 0}, {19, 27, 2, 1, 6, 6, 0, -7},   {8, 8, 0, 17, 0, 10, 10, 0},
    {31, 31, 7, 3, 0, -3, 3, 0},  {23, 23, -8, 0, 0, -6, 0, 0},  {22, 22, 0, 0, 0, 1, 0, 0},
    {7, 7, 0, -8, 0, 6, 0, 0}};
static Pose current, origin;
static int selected, red, old_red;
static uint32_t changed, next_blink, blink_start, rng;
static int min_i(int a, int b) { return a < b ? a : b; }
static int max_i(int a, int b) { return a > b ? a : b; }
static int mix(int a, int b, int w) { return (a * (256 - w) + b * w) / 256; }
static uint16_t rgb(int r, int g, int b) { return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3); }
static uint16_t light(int level) {
    return rgb(mix(95, 255, red) * level / 255, mix(255, 87, red) * level / 255,
               mix(211, 107, red) * level / 255);
}
static void span(int x, int y, int w, uint16_t c) {
    if (y < 0 || y >= height)
        return;
    int end = min_i(width, x + w);
    for (int i = max_i(0, x); i < end; i++)
        pixels[y * width + i] = c;
}
static void rect(int x, int y, int w, int h, uint16_t c) {
    for (int j = 0; j < h; j++)
        span(x, y + j, w, c);
}
static void dot(int x, int y, int r, uint16_t c) {
    for (int dy = -r; dy <= r; dy++) {
        int dx = r;
        while (dx * dx + dy * dy > r * r)
            dx--;
        span(x - dx, y + dy, dx * 2 + 1, c);
    }
}
static void stroke(int x, int y, int ex, int ey, int r, uint16_t c) {
    int dx = ex - x, dy = ey - y;
    int n = max_i(1, max_i(max_i(dx, -dx), max_i(dy, -dy)));
    for (int i = 0; i <= n; i++)
        dot(x + dx * i / n, y + dy * i / n, r, c);
}
static int text_at(int x, int y, const char *s, int level) {
    while (*s) {
        unsigned c = (unsigned char)*s++;
        if (c >= 224) {
            c = (c & 15) << 12;
            c |= (*s++ & 63) << 6;
            c |= *s++ & 63;
        }
        int lo = 0, hi = (int)(sizeof(glyphs) / sizeof(glyphs[0]));
        while (lo < hi) {
            int m = (lo + hi) / 2;
            if (glyphs[m].code < c)
                lo = m + 1;
            else
                hi = m;
        }
        if (lo == (int)(sizeof(glyphs) / sizeof(glyphs[0])) || glyphs[lo].code != c)
            continue;
        for (int i = 0; i < 256; i++) {
            int a = (glyphs[lo].pixels[i / 4] >> (2 * (i % 4))) & 3;
            if (a)
                span(x + i % 16, y + i / 16, 1, light(a * level / 3));
        }
        x += glyphs[lo].width;
    }
    return x;
}
static int numeric(int x, int y, int n, int level) {
    if (n < 0)
        return text_at(x, y, "--", level);
    char buf[8];
    int p = 7;
    buf[p] = 0;
    do {
        buf[--p] = (char)('0' + n % 10);
        n /= 10;
    } while (n);
    return text_at(x, y, buf + p, level);
}
// Smooth periodic motion without a floating point or math-library dependency.
static int wave(uint32_t t, int period, int amplitude) {
    int p = t % (unsigned)period;
    int u = (p < period / 2 ? p : period - p) * 512 / period;
    int ease = u * u * (768 - 2 * u) / 65536;
    return amplitude * (ease * 2 - 256) / 256;
}
void reset_drawing(uint32_t now) {
    current = origin = poses[IDLE];
    selected = IDLE;
    red = old_red = 0;
    changed = now;
    rng = 0x923dd3u ^ now;
    next_blink = now + BLINK_MIN_MS;
    blink_start = now - SLOW_BLINK_MS;
}
static void animate(uint32_t now) {
    int f = pet_face();
    if (f != selected) {
        selected = f;
        origin = current;
        changed = now;
        old_red = red;
    }
    uint32_t dt = now - changed;
    int w = dt >= TRANSITION_MS ? 256 : (int)(dt * 256 / TRANSITION_MS);
    w = w * w * (768 - 2 * w) / 65536;
#define BLEND(field) current.field = mix(origin.field, poses[f].field, w)
    BLEND(left);
    BLEND(right);
    BLEND(bend);
    BLEND(tilt);
    BLEND(gaze);
    BLEND(mouth);
    BLEND(opening);
    BLEND(skew);
#undef BLEND
    red = mix(old_red, f == ERROR_FACE ? 256 : 0, w);
    if ((int32_t)(now - next_blink) >= 0) {
        rng = rng * 1664525u + 1013904223u;
        blink_start = now;
        next_blink = now + BLINK_MIN_MS + rng % BLINK_JITTER_MS;
    }
}
static void eye(int cx, int cy, int height, int sign, int blink) {
    height = max_i(4, height * blink / 256);
    for (int layer = 2; layer >= 0; layer--) {
        int half = 23 + layer * 2, h = height / 2 + layer * 2, rad = min_i(12, min_i(h, half));
        for (int x = -half; x <= half; x++) {
            int edge = max_i(0, (x < 0 ? -x : x) - (half - rad)), dy = rad;
            while (dy * dy + edge * edge > rad * rad)
                dy--;
            int shape = h - rad + dy;
            int y = cy + sign * current.tilt * x / half +
                    current.bend * (x * x - half * half) / (half * half);
            for (int j = -shape; j <= shape; j++)
                span(cx + x, y + j, 1,
                     light(layer == 2 ? 18 : (layer == 1 ? 53 : 235 - (j * 16 / max_i(1, h)))));
        }
    }
}
static void mouth(int cy) {
    int opening = current.opening, half = 15 - opening / 2;
    for (int x = -half; x <= half; x++) {
        int curve = (half * half - x * x) * current.mouth / (half * half);
        int y = cy + curve + current.skew * x / half;
        int thick = 2 + opening * (half * half - x * x) / (half * half);
        rect(width / 2 + x, y - thick, 1, 2 * thick + 1, light(222));
    }
}
static void effects(int f, uint32_t now) {
    int phase = now % FX_MS;
    if (f == SAD || f == HOT) {
        int x = width / 2 + (f == SAD ? -eye_spacing - 11 : eye_spacing + 25);
        int y = face_top + 67 + phase * 34 / FX_MS;
        stroke(x, y - 5, x - 2, y, 1, light(125));
        dot(x - 2, y + 1, 3, light(185));
    } else if (f == SLEEP) {
        int y = face_top + 40 - phase * 13 / FX_MS;
        text_at(width / 2 + eye_spacing + 14, y, "z", 118);
        text_at(width / 2 + eye_spacing + 24, y - 10, "Z", 85);
    } else if (f == PARTY) {
        const uint16_t colors[] = {0x6ff5, 0xff28, 0x9c1f, 0xfc58};
        for (int i = 0; i < 20; i++) {
            int y = (now / (6 + i % 4) + i * 37) % (height - 64);
            int x = (i * 83 + wave(now + i * 213, 1500, 6)) % width;
            stroke(x, y, x + ((i % 3) - 1) * 2, y + 3, 1, colors[i % 4]);
        }
    } else if (f == CONNECT) {
        for (int i = 0; i < 3; i++)
            dot(width / 2 - 12 + i * 12, face_top + 109, phase * 3 / FX_MS == i ? 3 : 2,
                light(150));
    }
}
static void footer(void) {
    int src = pet_source(), pg = pet_page();
    const int portrait = width < height, margin = portrait ? 10 : 17;
    const int top = height - (portrait ? 69 : 42), y = top + 10;
    rect(margin, top, width - 2 * margin, 1, light(41));
    if (pg == 2) {
        const char *names[] = {"CPU", "GPU", "RAM", "VRAM"};
        int columns = portrait ? 2 : 4;
        for (int i = 0; i < 4; i++) {
            int x = margin + (i % columns) * (width - 2 * margin) / columns;
            int row = y + (i / columns) * 23;
            x = text_at(x, row, names[i], 145);
            numeric(x + 3, row, pet_metric(i), 220);
        }
    } else {
        int x = margin;
        if (src >= 0)
            x = text_at(x, y, src == CODEX ? "Codex" : "ComfyUI", 165) + 7;
        x = text_at(x, y,
                    src >= 0 ? states[pet_status()] : (pg == 1 ? QUEUE_LABEL : faces[pet_face()]),
                    240);
        int next_y = y + (portrait ? 23 : 0);
        if (pg == 1) {
            if (src >= 0)
                x = text_at(portrait ? margin : x + 8, next_y, QUEUE_LABEL, 135);
            numeric(x + 4, src < 0 ? y : next_y, pet_queue(), 200);
        } else if (src < 0)
            text_at(portrait ? margin : x + 10, next_y, pet_online() ? LINKED : STANDALONE, 138);
        else if (pet_progress() >= 0) {
            int end = numeric(portrait ? margin : width - 76, next_y, pet_progress(), 232);
            text_at(end, next_y, "%", 190);
            int bar = width - 2 * margin;
            rect(margin, height - 8, bar, 2, light(38));
            rect(margin, height - 8, bar * pet_progress() / 100, 2, light(200));
        }
    }
    for (int i = 0; i < 3; i++)
        rect(width - 43 + i * 9, top - 12, i == pg ? 7 : 3, 2, light(i == pg ? 182 : 54));
}
uint16_t *pet_draw(uint32_t now) {
    width = pet_width();
    height = pet_height();
    face_top = (height - HEIGHT) / 2;
    eye_spacing = width < height ? 38 : 50;
    pet_tick(now);
    animate(now);
    for (int i = 0; i < WIDTH * HEIGHT; i++)
        pixels[i] = 0;
    int f = pet_face(), b = 256;
    uint32_t elapsed = now - blink_start;
    int duration = f == TIRED ? SLOW_BLINK_MS : BLINK_MS;
    if (elapsed < (unsigned)duration && f != SLEEP)
        b = max_i(16, 256 - (int)(256 * 2 * min_i(elapsed, duration - elapsed) / duration));
    int cy = face_top + 57 + wave(now, BREATH_MS, f == WORK ? 3 : 2);
    int gaze = current.gaze + (f == THINK ? wave(now, 2 * BREATH_MS, 6) : 0);
    eye(width / 2 - eye_spacing + gaze, cy, current.left, -1, b);
    eye(width / 2 + eye_spacing + gaze, cy, current.right, 1, b);
    if (f != CONNECT)
        mouth(face_top + 96 + wave(now, BREATH_MS, 1));
    effects(f, now);
    footer();
    return pixels;
}
