// Bounded, allocation-free JSON reader. Validate the whole object before mutation.
#include "internal.h"
#include <stddef.h>
typedef struct {
    const unsigned char *p, *end;
} Reader;
typedef struct {
    const unsigned char *p;
    int n;
} Span;
static unsigned char line[LINE_LIMIT];
static int used, dropping;
static const char *const keys[] = {"version", "type", "source", "status", "progress", "queue",
                                   "cpu",     "gpu",  "memory", "vram",   "locked",   "suspended"};
enum { VER, TYPE, SRC, STATUS, PROG, QUEUE, CPU, GPU, MEM, VRAM, LOCK, SUSP, NKEY };
static void spaces(Reader *r) {
    while (r->p < r->end && (*r->p == ' ' || *r->p == '\r' || *r->p == '\t' || *r->p == '\n'))
        r->p++;
}
static int take(Reader *r, unsigned char c) {
    if (r->p < r->end && *r->p == c) {
        r->p++;
        return 1;
    }
    return 0;
}
static int digit(int c) { return c >= '0' && c <= '9'; }
static int hex(int c) {
    return digit(c)
               ? c - '0'
               : (c >= 'a' && c <= 'f' ? c - 'a' + 10 : (c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1));
}
static int hex4(Reader *r) {
    int v = 0;
    for (int i = 0; i < 4; i++) {
        if (r->p == r->end)
            return -1;
        int n = hex(*r->p++);
        if (n < 0)
            return -1;
        v = v * 16 + n;
    }
    return v;
}
static int character(Reader *r) {
    int c = *r->p++;
    if (c < 32)
        return -1;
    if (c == '\\') {
        if (r->p == r->end)
            return -1;
        c = *r->p++;
        if (c == 'u') {
            c = hex4(r);
            if (c >= 0xd800 && c <= 0xdbff) {
                if (!take(r, '\\') || !take(r, 'u'))
                    return -1;
                int low = hex4(r);
                return low >= 0xdc00 && low <= 0xdfff ? 0x10000 + (c - 0xd800) * 1024 + low - 0xdc00
                                                      : -1;
            }
            return c >= 0xdc00 && c <= 0xdfff ? -1 : c;
        }
        switch (c) {
        case '"':
        case '/':
        case '\\':
            return c;
        case 'b':
            return 8;
        case 'f':
            return 12;
        case 'n':
            return 10;
        case 'r':
            return 13;
        case 't':
            return 9;
        default:
            return -1;
        }
    }
    if (c < 128)
        return c;
    int count = c >= 0xc2 && c <= 0xdf
                    ? 1
                    : (c >= 0xe0 && c <= 0xef ? 2 : (c >= 0xf0 && c <= 0xf4 ? 3 : 0));
    if (!count)
        return -1;
    int v = c & ((1 << (6 - count)) - 1);
    for (int i = 0; i < count; i++) {
        if (r->p == r->end || (*r->p & 0xc0) != 0x80)
            return -1;
        v = (v << 6) | (*r->p++ & 63);
    }
    return (count == 2 && v < 2048) || (count == 3 && v < 65536) || v > 0x10ffff ||
                   (v >= 0xd800 && v <= 0xdfff)
               ? -1
               : v;
}
static int string(Reader *r) {
    if (!take(r, '"'))
        return 0;
    while (r->p < r->end) {
        if (take(r, '"'))
            return 1;
        if (character(r) < 0)
            return 0;
    }
    return 0;
}
static int same(Span s, const char *word) {
    if (s.n < 2 || s.p[0] != '"')
        return 0;
    Reader r = {s.p + 1, s.p + s.n - 1};
    while (r.p < r.end && *word) {
        if (character(&r) != *word++)
            return 0;
    }
    return r.p == r.end && !*word;
}
static int literal(Reader *r, const char *s) {
    while (*s)
        if (!take(r, *s++))
            return 0;
    return 1;
}
static int digits(Reader *r) {
    const unsigned char *start = r->p;
    while (r->p < r->end && digit(*r->p))
        r->p++;
    return r->p > start;
}
static int number(Reader *r) {
    take(r, '-');
    if (!take(r, '0') && !digits(r))
        return 0;
    if (take(r, '.') && !digits(r))
        return 0;
    if (take(r, 'e') || take(r, 'E')) {
        if (!take(r, '-'))
            take(r, '+');
        return digits(r);
    }
    return 1;
}
static int value(Reader *r, int depth, Span *fields) {
    if (depth > 12 || r->p == r->end)
        return 0;
    int c = *r->p;
    if (c == '"')
        return string(r);
    if (c == 't')
        return literal(r, "true");
    if (c == 'f')
        return literal(r, "false");
    if (c == 'n')
        return literal(r, "null");
    if (c != '{' && c != '[')
        return number(r);
    r->p++;
    spaces(r);
    int end = c == '{' ? '}' : ']';
    if (take(r, end))
        return 1;
    for (;;) {
        int key = -1;
        if (c == '{') {
            const unsigned char *p = r->p;
            if (!string(r))
                return 0;
            if (fields)
                for (int i = 0; i < NKEY; i++)
                    if (same((Span){p, (int)(r->p - p)}, keys[i])) {
                        key = i;
                        break;
                    }
            spaces(r);
            if (!take(r, ':'))
                return 0;
            spaces(r);
        }
        const unsigned char *p = r->p;
        if (!value(r, depth + 1, NULL))
            return 0;
        if (key >= 0) {
            if (fields[key].n)
                return 0;
            fields[key] = (Span){p, (int)(r->p - p)};
        }
        spaces(r);
        if (take(r, end))
            return 1;
        if (!take(r, ','))
            return 0;
        spaces(r);
    }
}
// Known numeric fields use integer units. -2 missing, -1 null, -3 malformed.
static int integer(Span s, int max) {
    if (!s.n)
        return -2;
    if (s.p[0] == 'n')
        return -1;
    int v = 0;
    for (int i = 0; i < s.n; i++) {
        if (!digit(s.p[i]))
            return -3;
        v = v * 10 + s.p[i] - '0';
        if (v > max)
            return -3;
    }
    return v;
}
static int boolean(Span s) { return !s.n ? -1 : (s.p[0] == 't' ? 1 : (s.p[0] == 'f' ? 0 : -2)); }
static int dispatch(int n, uint32_t now) {
    Reader r = {line, line + n};
    Span f[NKEY] = {0};
    spaces(&r);
    if (r.p == r.end || *r.p != '{' || !value(&r, 0, f))
        return 0;
    spaces(&r);
    if (r.p != r.end || integer(f[VER], 1) != 1)
        return 0;
    if (same(f[TYPE], "heartbeat")) {
        accept_heartbeat(now);
        return 1;
    }
    if (same(f[TYPE], "system")) {
        int v[4];
        for (int i = 0; i < 4; i++) {
            v[i] = integer(f[CPU + i], 100);
            if (v[i] == -3)
                return 0;
        }
        int lock = boolean(f[LOCK]), susp = boolean(f[SUSP]);
        if (lock == -2 || susp == -2)
            return 0;
        accept_system(v[0], v[1], v[2], v[3], lock, susp, now);
        return 1;
    }
    if (!same(f[TYPE], "task"))
        return 0;
    int src = same(f[SRC], "codex") ? CODEX : (same(f[SRC], "comfyui") ? COMFY : -1);
    static const char *const names[] = {"idle",    "waiting",  "loading",   "running",
                                        "testing", "sampling", "completed", "failed"};
    int status = -1, pct = integer(f[PROG], 100), q = integer(f[QUEUE], 65535);
    for (int i = 0; i < 8; i++)
        if (same(f[STATUS], names[i]))
            status = i;
    if (src < 0 || status < 0 || pct == -3 || q == -3)
        return 0;
    accept_task(src, status, pct < 0 ? -1 : pct, q, now);
    return 1;
}
void reset_line(void) { used = dropping = 0; }
int pet_send_byte(int b, uint32_t now) {
    if (b == '\n') {
        int ok = !dropping && dispatch(used, now);
        reset_line();
        return ok ? 1 : -1;
    }
    if (used == LINE_LIMIT)
        dropping = 1;
    if (!dropping)
        line[used++] = (unsigned char)b;
    return 0;
}
