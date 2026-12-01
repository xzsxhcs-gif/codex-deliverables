#pragma once
// Vendor rotation IDs: 1 = landscape (default), 3 = opposite landscape, 0/2 = portrait.
#ifndef CLAWD_ROTATION
#define CLAWD_ROTATION 1
#endif
#if CLAWD_ROTATION < 0 || CLAWD_ROTATION > 3
#error "CLAWD_ROTATION must be 0, 1, 2 or 3"
#endif
// Edit here, rebuild firmware and the WebAssembly viewer together. All times in ms.
enum {
    FRAME_MS = 40,
    TRANSITION_MS = 270,
    BREATH_MS = 2800,
    FX_MS = 1100,
    BLINK_MIN_MS = 2400,
    BLINK_JITTER_MS = 2800,
    BLINK_MS = 200,
    SLOW_BLINK_MS = 650,
    HEARTBEAT_TIMEOUT = 8500,
    LINK_ANIMATION = 780,
    ACTION_MS = 2000,
    NOTICE_MS = 12000,
    LONG_PRESS = 680,
    TAP_SERIES_MS = 630,
    ANGRY_TAPS = 3,
    SWIPE_PX = 30,
    MOVE_SLOP = 13,
    DROWSY_MS = 60000,
    SLEEP_MS = 120000,
    LOCK_SETTLE = 1800,
    LOAD_ENTER = 86,
    LOAD_EXIT = 74,
    LOAD_HOLD_MS = 4000,
    PRIORITY_LOCK = 100,
    PRIORITY_NOTICE = 90,
    PRIORITY_TASK = 70,
    PRIORITY_GPU = 60,
    PRIORITY_CPU = 55,
    PRIORITY_TOUCH = 50,
    PRIORITY_LINK = 40,
    PRIORITY_IDLE = 0
};
