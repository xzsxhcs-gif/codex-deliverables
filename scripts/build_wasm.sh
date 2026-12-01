#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
exports=()
for name in rotation width height set_rotation map_touch reset tick contact cancel_touch offline preview face online page source progress status metric queue send_byte draw; do
  exports+=("-Wl,--export=pet_$name")
done
"${ZIG:-zig}" cc -target wasm32-freestanding -Oz -fno-builtin -nostdlib -Ishared/core/include \
  shared/core/src/*.c -Wl,--no-entry "${exports[@]}" -Wl,--strip-all -o simulator/pet.wasm
