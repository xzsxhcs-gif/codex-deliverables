import fs from "node:fs";
import assert from "node:assert/strict";
const root = new URL("../", import.meta.url),
  read = (p) => fs.readFileSync(new URL(p, root));
const {
  instance: { exports: p },
} = await WebAssembly.instantiate(read("simulator/pet.wasm"));
const cases = JSON.parse(read("shared/protocol/cases.json"));
for (const [ok, line] of cases) {
  p.pet_reset(0);
  let code;
  for (const b of new TextEncoder().encode(line + "\n"))
    code = p.pet_send_byte(b, 1);
  assert.equal(code, ok ? 1 : -1, line);
}
p.pet_reset(0);
p.pet_contact(1, 30, 20, 100);
p.pet_contact(0, 30, 20, 200);
assert.equal(p.pet_face(), 1);
console.log(
  cases.length + " shared protocol cases and touch passed in WebAssembly",
);
