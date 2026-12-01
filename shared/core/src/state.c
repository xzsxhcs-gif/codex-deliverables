#include "internal.h"

typedef struct {
    int status, progress;
    uint32_t since;
} Task;
typedef struct {
    int value, high, pending;
    uint32_t since;
} Load;
static Task tasks[SOURCE_COUNT], notices[SOURCE_COUNT];
static Task *visible;
static Load loads[2];
static int metrics[4], queue_count, online, locked, suspended, page, face, source;
static int pressed, start_x, start_y, taps, action, preview, held, dragged, wake_touch;
static uint32_t last_packet, linked_at, last_touch, pressed_at, last_tap, action_at, lock_at;

static int abs_i(int x) { return x < 0 ? -x : x; }
static int terminal(int s) { return s == DONE || s == FAILED; }
static int task_face(int source_id, int s) {
    switch (s) {
    case WAITING:
    case LOADING:
    case TESTING:
        return THINK;
    case RUNNING:
    case SAMPLING:
        return WORK;
    case DONE:
        return PARTY;
    case FAILED:
        return source_id == CODEX ? SAD : ERROR_FACE;
    default:
        return IDLE;
    }
}
void pet_offline(uint32_t now) {
    online = locked = suspended = 0;
    queue_count = -1;
    for (int i = 0; i < SOURCE_COUNT; i++)
        notices[i] = tasks[i] = (Task){CLEAR, -1, now};
    visible = 0;
    for (int i = 0; i < 2; i++)
        loads[i] = (Load){-1, 0, 0, now};
    for (int i = 0; i < 4; i++)
        metrics[i] = -1;
    last_touch = now;
    source = -1;
    preview = -1;
    face = IDLE;
    action = -1;
    reset_line();
}
void pet_reset(uint32_t now) {
    pet_offline(now);
    page = pressed = taps = held = dragged = wake_touch = 0;
    last_tap = now;
    reset_drawing(now);
}
void accept_heartbeat(uint32_t now) {
    if (!online) {
        linked_at = now;
        last_touch = now;
    }
    online = 1;
    last_packet = now;
}
void accept_task(int id, int s, int pct, int q, uint32_t now) {
    accept_heartbeat(now);
    if (terminal(s)) {
        if (notices[id].status != s || tasks[id].status != CLEAR)
            notices[id] = (Task){s, pct, now};
        tasks[id] = (Task){CLEAR, -1, now};
    } else {
        tasks[id] = (Task){s, pct, now};
        if (s == CLEAR)
            notices[id].status = CLEAR;
    }
    if (id == COMFY && q >= 0)
        queue_count = q;
    last_touch = now;
}
static void update_load(Load *l, int sample, uint32_t now) {
    if (sample < 0) {
        *l = (Load){-1, 0, 0, now};
        return;
    }
    l->value = l->value < 0 ? sample : (l->value * 2 + sample + 1) / 3;
    int change = l->high ? l->value <= LOAD_EXIT : l->value >= LOAD_ENTER;
    if (!change) {
        l->pending = 0;
        return;
    }
    if (!l->pending) {
        l->since = now;
        l->pending = 1;
    }
    if (now - l->since >= LOAD_HOLD_MS) {
        l->high = !l->high;
        l->pending = 0;
    }
}
void accept_system(int cpu, int gpu, int ram, int vram, int lock, int suspend, uint32_t now) {
    accept_heartbeat(now);
    int vals[] = {cpu, gpu, ram, vram};
    for (int i = 0; i < 4; i++)
        if (vals[i] != -2) {
            metrics[i] = vals[i];
            if (i < 2)
                update_load(&loads[i], vals[i], now);
        }
    int was = locked || suspended;
    if (lock >= 0)
        locked = lock;
    if (suspend >= 0)
        suspended = suspend;
    if (was != (locked || suspended)) {
        lock_at = now;
        last_touch = now;
        action = -1;
    }
}
static void nominate(int candidate, int priority, int id, Task *task, int *best) {
    if (priority > *best) {
        *best = priority;
        face = candidate;
        source = id;
        visible = task;
    }
}
void pet_tick(uint32_t now) {
    if (online && now - last_packet >= HEARTBEAT_TIMEOUT)
        pet_offline(now);
    if (pressed && !held && !dragged && !wake_touch && now - pressed_at >= LONG_PRESS) {
        held = 1;
        action = RELAX;
        action_at = last_touch = now;
        taps = 0;
    }
    if (action >= 0 && now - action_at >= ACTION_MS && !(pressed && held))
        action = -1;
    source = -1;
    visible = 0;
    uint32_t idle = now - last_touch;
    face = idle >= SLEEP_MS ? SLEEP : (idle >= DROWSY_MS ? TIRED : IDLE);
    int best = PRIORITY_IDLE;
    if (online && now - linked_at < LINK_ANIMATION)
        nominate(CONNECT, PRIORITY_LINK, -1, 0, &best);
    if (action >= 0)
        nominate(action, PRIORITY_TOUCH, -1, 0, &best);
    if (loads[0].high)
        nominate(WORK, PRIORITY_CPU, -1, 0, &best);
    if (loads[1].high)
        nominate(HOT, PRIORITY_GPU, -1, 0, &best);
    for (int i = 0; i < SOURCE_COUNT; i++) {
        Task *t = &tasks[i];
        Task *notice = &notices[i];
        if (notice->status && now - notice->since >= NOTICE_MS)
            notice->status = CLEAR;
        if (notice->status)
            nominate(task_face(i, notice->status), PRIORITY_NOTICE, i, notice, &best);
        if (t->status)
            nominate(task_face(i, t->status), PRIORITY_TASK - (t->status == WAITING), i, t, &best);
    }
    if (locked || suspended)
        nominate(now - lock_at < LOCK_SETTLE ? TIRED : SLEEP, PRIORITY_LOCK, -1, 0, &best);
    if (preview >= 0) {
        face = preview;
        source = -1;
        visible = 0;
    }
}
void pet_preview(int f, uint32_t now) {
    preview = (f >= 0 && f < FACE_COUNT) ? f : -1;
    pet_tick(now);
}
void pet_contact(int down, int x, int y, uint32_t now) {
    pet_tick(now);
    if (down && !pressed) {
        wake_touch = face == SLEEP;
        preview = -1;
        pressed = 1;
        held = dragged = 0;
        pressed_at = last_touch = now;
        start_x = x;
        start_y = y;
        return;
    }
    if (!pressed)
        return;
    int dx = x - start_x, dy = y - start_y;
    if (abs_i(dx) > MOVE_SLOP || abs_i(dy) > MOVE_SLOP)
        dragged = 1;
    if (down)
        return;
    pressed = 0;
    last_touch = now;
    if (held) {
        action_at = now;
    } else if (abs_i(dx) >= SWIPE_PX && abs_i(dx) > abs_i(dy)) {
        page = (page + (dx < 0 ? 1 : 2)) % 3;
        taps = 0;
    } else if (!dragged) {
        if (wake_touch) {
            action = -1;
            taps = 0;
        } else if (visible && terminal(visible->status)) {
            visible->status = CLEAR;
            taps = 0;
            action = -1;
        } else {
            taps = (now - last_tap <= TAP_SERIES_MS) ? taps + 1 : 1;
            last_tap = now;
            action_at = now;
            action = taps >= ANGRY_TAPS ? ANGRY : (taps == ANGRY_TAPS - 1 ? PUZZLED : HAPPY);
        }
    }
    pet_tick(now);
}
void pet_cancel_touch(void) { pressed = held = dragged = 0; }
int pet_face(void) { return face; }
int pet_online(void) { return online; }
int pet_page(void) { return page; }
int pet_source(void) { return source; }
int pet_status(void) { return visible ? visible->status : CLEAR; }
int pet_progress(void) { return visible ? visible->progress : -1; }
int pet_metric(int i) { return i >= 0 && i < 4 ? metrics[i] : -1; }
int pet_queue(void) { return queue_count; }
