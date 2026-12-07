import {weapons} from './data.ts';
import type {Move} from './data.ts';
import {difference, dist, move, towards} from './space.ts';
import type {Game} from './game.ts';
export type Input = {mx: number, my: number, ax: number, ay: number, auto: boolean, attack: boolean, special: boolean, dodge: boolean, use: boolean};
export const neutral = (): Input => ({mx: 0, my: 0, ax: 240, ay: 80, auto: false, attack: false, special: false, dodge: false, use: false});
export type Swing = {move: Move, t: number, angle: number, index: number, strong: boolean, boost: boolean, sign: number, rate: number};
export function handlePlayer(g: Game, input: Input, dt: number) {
  const p = g.p;
  p.inv = Math.max(0, p.inv-dt);
  p.flash = Math.max(0, p.flash-dt);
  p.dashCd = Math.max(0, p.dashCd-dt);
  p.specialCd = Math.max(0, p.specialCd-dt);
  p.afterDash = Math.max(0, p.afterDash-dt);
  const il = Math.hypot(input.mx, input.my), mx = input.mx/Math.max(1, il), my = input.my/Math.max(1, il);
  if (input.auto) {
    const target = g.enemies.filter(e => e.hp>0 && e.state !== 'appearing').sort((a, b) => dist(p, a)-dist(p, b))[0];
    if (target) p.angle = towards(p, target);
    else if (il>.08) p.angle = Math.atan2(my, mx);
  } else if (Math.hypot(input.ax-p.x, input.ay-p.y)>1) p.angle = Math.atan2(input.ay-p.y, input.ax-p.x);
  if (input.attack) p.atkBuf = .15;
  if (input.special) p.spBuf = .19;
  if (input.dodge) p.dodgeBuf = .17;
  if (p.dodgeBuf>0 && p.dashCd <= 0 && p.dash <= 0) {
    p.dodgeBuf = 0;
    p.dash = .215;
    p.dashCd = Math.max(.63, 1.12-.12*g.rank('dash'));
    p.inv = Math.max(p.inv, .235);
    p.dashAngle = il>.08 ? Math.atan2(my, mx): p.angle;
    p.afterDash = 2;
    p.swing = null;
    g.emit('dodge', p.x, p.y, 0);
  }
  if (p.dash>0) {
    p.dash -= dt;
    move(p, Math.cos(p.dashAngle)*195*dt, Math.sin(p.dashAngle)*195*dt, g.obstacles);
  } else {
    if (!p.swing) {
      const strong = p.spBuf>0 && p.specialCd <= 0;
      if (strong || p.atkBuf>0) {
        const weapon = weapons[g.weapon];
        if (strong) {
          p.spBuf = 0;
          p.specialCd = weapon.cd;
        } else p.atkBuf = 0;
        p.combo++;
        p.swing = {move: strong?weapon.skill: weapon.attack, t: 0, angle: p.angle, index: 0, strong, boost: p.afterDash>0 && g.rank('riposte')>0, sign: p.combo%2 ? 1: -1, rate: strong?1: 1+.12*g.rank('haste')};
        if (p.swing.boost) p.afterDash = 0;
        g.emit(g.weapon+(strong ? 'Special': ''), p.x, p.y, 0);
      }
    }
    const s = p.swing, pace = 77*(1+.09*g.rank('speed'))*(s ? (g.weapon === 'club'?.66: .86): 1);
    const lerp = 1-Math.exp(-dt*(il>.05?21: 27));
    p.vx += (mx*pace-p.vx)*lerp;
    p.vy += (my*pace-p.vy)*lerp;
    move(p, p.vx*dt, p.vy*dt, g.obstacles);
    if (s) {
      s.t += dt*s.rate;
      if (s.move.action === 'rush' && s.t<.27) move(p, Math.cos(s.angle)*178*dt, Math.sin(s.angle)*178*dt, g.obstacles);
      while (s.index<s.move.beats.length && s.t >= s.move.beats[s.index]) {
        s.index++;
        if (s.strong && s.index>1) g.emit(g.weapon+'Beat', p.x, p.y);
        hit(g, s);
      }
      if (s.t >= s.move.total) p.swing = null;
    }
  }
  p.atkBuf -= dt;
  p.dodgeBuf -= dt;
  p.spBuf -= dt;
}
function hit(g: Game, s: Swing) {
  const p = g.p, m = s.move, reach = m.reach+g.rank('reach')*5;
  for (const e of g.enemies) {
    if (e.hp <= 0 || e.state === 'appearing') continue;
    const d = dist(p, e), a = towards(p, e), pad = Math.asin(Math.min(.98, e.r/Math.max(e.r+.1, d)));
    if (d>reach+e.r || Math.abs(difference(a, s.angle))>m.arc*.5+pad) continue;
    const critical = g.random()<.12+.08*g.rank('crit')+(g.weapon === 'twins'?.085: 0);
    let amount = m.power*(1+.14*g.rank('power'))*(s.boost ? 1+.45*g.rank('riposte'): 1);
    if (p.hp<p.maxHP*.35) amount *= 1+.30*g.rank('last');
    if (e.fire>0) amount *= 1+.18*g.rank('salt');
    if (e.kind === 'guard' && e.state !== 'recover' && Math.abs(difference(towards(e, p), e.angle))<1.05) amount *= .52;
    if (critical) amount *= 1.65+.35*g.rank('edge');
    g.damage(e, amount, m.push*(1+.22*g.rank('push')), critical, true);
    if (e.hp>0 && g.rank('fire')) {
      e.fire = 2;
      e.burnTick = Math.min(.5, Math.max(.06, e.burnTick));
    }
    if (e.hp>0 && g.rank('bleed') && ++e.marks >= 3) {
      e.marks = 0;
      g.damage(e, 7*g.rank('bleed'), 0, false, false);
    }
    if (e.hp>0 && critical && g.rank('echo')) g.damage(e, Math.ceil(amount*.20*g.rank('echo')), 0, false, false);
  }
}
