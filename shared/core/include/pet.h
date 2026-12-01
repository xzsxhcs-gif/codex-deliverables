#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
enum Face {
    IDLE,
    HAPPY,
    THINK,
    WORK,
    ANGRY,
    PUZZLED,
    SHOCK,
    TIRED,
    SLEEP,
    SAD,
    PROUD,
    PARTY,
    HOT,
    ERROR_FACE,
    CONNECT,
    RELAX,
    FACE_COUNT
};
enum Source { CODEX, COMFY, SOURCE_COUNT };
enum Status { CLEAR, WAITING, LOADING, RUNNING, TESTING, SAMPLING, DONE, FAILED };
enum { WIDTH = 320, HEIGHT = 172, LINE_LIMIT = 512 };
// The clock is monotonic in milliseconds, supplied by the USB board or browser.
int pet_rotation(void);
int pet_width(void);
int pet_height(void);
void pet_set_rotation(int value);
int pet_map_touch(int raw_x, int raw_y);
void pet_reset(uint32_t now);
void pet_tick(uint32_t now);
void pet_contact(int down, int x, int y, uint32_t now);
void pet_cancel_touch(void);
void pet_offline(uint32_t now);
void pet_preview(int face, uint32_t now); // simulator expression gallery
int pet_face(void);
int pet_online(void);
int pet_page(void);
int pet_source(void);
int pet_progress(void);
int pet_status(void);
int pet_metric(int index);
int pet_queue(void);
int pet_send_byte(int byte, uint32_t now); // 1 accepted, 0 partial, -1 invalid
uint16_t *pet_draw(uint32_t now);
#ifdef __cplusplus
}
#endif
