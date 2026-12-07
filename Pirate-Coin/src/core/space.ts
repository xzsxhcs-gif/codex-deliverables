import {clamp, shuffle} from './data.ts';
import type {Room} from './data.ts';
export type Body = {x: number, y: number, r: number};
export type Obstacle = Body & {kind: string};
export const towards = (a: Body|{x: number, y: number}, b: {x: number, y: number}) => Math.atan2(b.y-a.y, b.x-a.x);
export const dist = (a: {x: number, y: number}, b: {x: number, y: number}) => Math.hypot(a.x-b.x, a.y-b.y);
export const difference = (a: number, b: number) => Math.atan2(Math.sin(a-b), Math.cos(a-b));
export function move(body: Body, dx: number, dy: number, rocks: Obstacle[]) {
  body.x += dx;
  body.y += dy;
  for (const o of rocks) {
    const x = body.x-o.x, y = body.y-o.y, d = Math.hypot(x, y), n = o.r+body.r;
    if (d<n) {
      const k = (n-d)/(d || 1);
      body.x += d ? x*k: n;
      body.y += y*k;
    }
  }
  body.x = clamp(body.x, 22+body.r, 458-body.r);
  body.y = clamp(body.y, 43+body.r, 245-body.r);
}
export function layout(kind: Room, r: () => number): Obstacle[]{
const placements = [[[118, 99], [356, 177]], [[110, 189], [355, 100]], [[115, 137], [365, 136]], [[135, 87], [338, 193]]];
const pair = placements[Math.floor(r()*placements.length)];
return pair.map(([x, y], i) => ({x, y, r: kind === 'boss'?8: 10, kind: kind === 'boss' ? 'pillar': shuffle(['crate', 'barrel', 'pillar'], r)[i]}));
}
export function spawnPoint(p: Body, rocks: Obstacle[], others: Body[], r: () => number): {x: number, y: number}{
const spots = [[53, 76], [137, 69], [237, 71], [344, 72], [429, 79], [431, 151], [418, 220], [332, 225], [160, 222], [52, 215], [53, 147], [235, 211]];
const ordered = shuffle(spots, r).map(([x, y]) => ({x: x+(r()-.5)*12, y: y+(r()-.5)*10}));
return ordered.find(q => dist(q, p)>95 && rocks.every(o => dist(q, o)>o.r+15) && others.every(o => dist(q, o)>24)) ?? ordered.sort((a, b) => dist(b, p)-dist(a, p))[0];
}
