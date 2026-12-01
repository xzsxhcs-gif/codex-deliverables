#pragma once
#include "pet.h"
#include "settings.h"
void accept_heartbeat(uint32_t now);
void accept_task(int source, int status, int progress, int queue, uint32_t now);
void accept_system(int cpu, int gpu, int ram, int vram, int locked, int suspended, uint32_t now);
void reset_line(void);
void reset_drawing(uint32_t now);
