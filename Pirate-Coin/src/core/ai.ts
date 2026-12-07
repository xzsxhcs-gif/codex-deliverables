import {foes} from './data.ts';
import type {Kind} from './data.ts';
import {dist, towards, difference, move} from './space.ts';
import type {Game} from './game.ts';
export type Enemy = {
id: number, kind: Kind, x: number, y: number, r: number, hp: number, maxHP: number, angle: number,
state: 'appearing'|'hunt'|'sleep'|'wind'|'charge'|'recover'|'phase', timer: number, span: number, pattern: string,
speed: number, dmg: number, flash: number, stun: number, kx: number, ky: number, step: number, phase: number, hit: boolean, fire: number, burnTick: number, marks: number
};
export type Shot = {x: number, y: number, vx: number, vy: number, life: number, r: number, damage: number, bright: boolean};
export function createEnemy(kind: Kind, x: number, y: number, difficulty: number, id: number, delay: number): Enemy{
const f = foes[kind], hp = Math.round(f.hp*difficulty);
return {id, kind, x, y, r: f.r, hp, maxHP: hp, angle: 1.57, state: 'appearing', timer: delay, span: delay, pattern: '', speed: f.speed, dmg: f.dmg, flash: 0, stun: 0, kx: 0, ky: 0, step: 0, phase: 1, hit: false, fire: 0, burnTick: .35, marks: 0};
}
function set(e: Enemy, state: Enemy['state'], time: number, pattern = e.pattern) {
  e.state = state;
  e.span = e.timer = time;
  e.pattern = pattern;
  e.hit = false;
}
function walk(g: Game, e: Enemy, angle: number, speed: number, dt: number) {
  move(e, Math.cos(angle)*speed*dt, Math.sin(angle)*speed*dt, g.obstacles);
}
function shot(g: Game, e: Enemy, angle: number, speed: number, big = false) {
  if (g.shots.length >= 70) return;
  g.shots.push({x: e.x+Math.cos(angle)*(e.r+3), y: e.y+Math.sin(angle)*(e.r+3), vx: Math.cos(angle)*speed, vy: Math.sin(angle)*speed, life: 5.5, r: big?3.1: 2.5, damage: e.dmg, bright: big});
}
function ring(g: Game, e: Enemy, count: number) {
  const a = e.angle+.18;
  for (let i = 0;i<count;i++) shot(g, e, a+i*Math.PI*2/count, e.phase === 2?66: 55, true);
  g.emit('pulse', e.x, e.y, 15, 'ring');
}
function strike(g: Game, e: Enemy) {
  const d = dist(e, g.p), a = towards(e, g.p);
  if (e.pattern === 'shot') {
    shot(g, e, e.angle, 106);
    g.emit('gun', e.x, e.y, 0);
    set(e, 'recover', 1.12);
  } else if (e.pattern === 'charge' || e.pattern === 'bite') {
    set(e, 'charge', e.pattern === 'bite'?.29: e.kind === 'boss'?.56: .46);
  } else if (e.pattern === 'ring') {
    ring(g, e, e.phase === 2?12: 9);
    set(e, 'recover', 1.5);
  } else if (e.pattern === 'slam') {
    const reach = e.kind === 'boss' ? (e.phase === 2?67: 56): 31;
    if (d<reach+g.p.r) g.hurt(e.dmg, e.angle);
    g.emit('pulse', e.x, e.y, reach, 'slam');
    set(e, 'recover', e.kind === 'boss'?1.42: 1.22);
  } else {
    const boss = e.kind === 'boss', reach = boss?53: 20;
    if (d<reach+g.p.r && Math.abs(difference(a, e.angle))<(boss?1.48: 1.12)) g.hurt(e.dmg, e.angle);
    g.emit('enemySlash', e.x, e.y, reach, String(e.angle));
    set(e, 'recover', boss?1.03: .8);
  }
}
function decide(g: Game, e: Enemy, dt: number) {
  const d = dist(e, g.p), a = towards(e, g.p), kind = e.kind;
  e.angle = a;
  if (kind === 'boss') {
    const patterns = e.phase === 1 ? ['swing', 'ring', 'charge', 'slam']: ['ring', 'charge', 'swing', 'slam', 'charge'];
    const pick = patterns[e.step%patterns.length], range = pick === 'swing'?52: pick === 'slam'?68: 200;
    if (d>range && e.timer>-.95) {
      walk(g, e, a, e.speed*(e.phase === 2?1.3: 1), dt);
      return;
    }
    e.step++;
    set(e, 'wind', pick === 'charge'?.88: pick === 'ring'?.94: pick === 'slam'?1.08: .69, pick);
    g.emit('warning', e.x, e.y, 0);
    return;
  }
  if (kind === 'gunner') {
    if (d<68 && e.timer>-.9) {
      walk(g, e, a+Math.PI, e.speed, dt);
      return;
    }
    if (d>139) {
      walk(g, e, a, e.speed, dt);
      return;
    }
    set(e, 'wind', .94, 'shot');
    return;
  }
  if (kind === 'boar') {
    if (d>122) {
      walk(g, e, a, e.speed, dt);
      return;
    }
    set(e, 'wind', .8, 'charge');
    return;
  }
  if (kind === 'mimic') {
    if (d>66) {
      walk(g, e, a, e.speed, dt);
      return;
    }
    set(e, 'wind', .61, 'bite');
    return;
  }
  if (d>(kind === 'guard'?27: 17)) {
    walk(g, e, a, e.speed, dt);
    return;
  }
  set(e, 'wind', kind === 'guard'?.92: .53, kind === 'guard' ? 'slam': 'swing');
}
export function tickEnemy(g: Game, e: Enemy, dt: number) {
  if (e.hp <= 0) return;
  e.flash = Math.max(0, e.flash-dt);
  if (e.fire>0) {
    e.fire -= dt;
    e.burnTick -= dt;
    if (e.burnTick <= 0) {
      e.burnTick += .5;
      g.damage(e, 2+2*g.rank('fire'), 0, false, false);
      if (e.hp <= 0) return;
    }
  }
  if (Math.abs(e.kx)+Math.abs(e.ky)>1) {
    move(e, e.kx*dt, e.ky*dt, g.obstacles);
    e.kx *= Math.exp(-12*dt);
    e.ky *= Math.exp(-12*dt);
  }
  if (e.stun>0) {
    e.stun -= dt;
    return;
  }
  e.timer -= dt;
  if (e.state === 'appearing') {
    if (e.timer <= 0) set(e, e.kind === 'mimic' ? 'sleep': 'hunt', .18);
    return;
  }
  if (e.kind === 'boss' && e.phase === 1 && e.hp <= e.maxHP*.5) {
    e.phase = 2;
    set(e, 'phase', 1.35, 'ring');
    g.emit('phase', e.x, e.y, 0);
    return;
  }
  if (e.state === 'phase') {
    if (e.timer <= 0) {
      ring(g, e, 10);
      set(e, 'recover', 1.5);
    }
    return;
  }
  if (e.state === 'sleep') {
    if (dist(e, g.p)<72 || e.hp<e.maxHP || e.timer<-3.5) set(e, 'wind', .8, 'bite');
    e.angle = towards(e, g.p);
    return;
  }
  if (e.state === 'wind') {
    if (e.timer <= 0) strike(g, e);
    return;
  }
  if (e.state === 'charge') {
    const speed = e.kind === 'boss'?224: e.kind === 'boar'?184: 142;
    const ox = e.x, oy = e.y;
    walk(g, e, e.angle, speed, dt);
    if (!e.hit && dist(e, g.p)<e.r+g.p.r+4) {
      e.hit = true;
      g.hurt(e.dmg, e.angle);
    }
    if (e.timer <= 0 || Math.hypot(e.x-ox, e.y-oy)<speed*dt*.3) set(e, 'recover', e.kind === 'boss'?1.48: 1.08);
    return;
  }
  if (e.state === 'recover') {
    if (e.timer <= 0) set(e, 'hunt', .2);
    return;
  }
  decide(g, e, dt);
}
export function tickShots(g: Game, dt: number) {
  for (const b of g.shots) {
    b.x += b.vx*dt;
    b.y += b.vy*dt;
    b.life -= dt;
    if (b.x<22 || b.y<43 || b.x>458 || b.y>245 || g.obstacles.some(o => dist(o, b)<o.r+b.r*.5)) {
      b.life = 0;
      continue;
    }
    if (dist(g.p, b)<g.p.r+b.r) {
      if (g.p.inv <= 0) g.hurt(b.damage, Math.atan2(b.vy, b.vx));
      b.life = 0;
    }
  }
  g.shots = g.shots.filter(b => b.life>0);
}
