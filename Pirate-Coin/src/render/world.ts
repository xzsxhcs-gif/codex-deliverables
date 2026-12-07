import {makeFloor} from './terrain.ts';
import {Bank} from '../assets/bank.ts';
import type {Game, Event} from '../core/game.ts';
import type {Enemy} from '../core/ai.ts';
import {clamp} from '../core/data.ts';
type FX = Event & {age: number, life: number, seed: number};
const TAU = Math.PI*2;
export class World {
  canvas: HTMLCanvasElement;
  ctx: CanvasRenderingContext2D;
  bank: Bank;
  floor: CanvasImageSource|null = null;
  cache = '';
  fx: FX[] = [];
  shake = 0;
  age = 0;
  fallAge = 0;
  constructor(canvas: HTMLCanvasElement, bank: Bank) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d', {alpha: false})!;
    this.ctx.imageSmoothingEnabled = false;
    this.bank = bank;
  }
  event(e: Event) {
    const lives: Record<string, number >= {hit: .24, crit: .36, tick: .21, hurt: .34, death: .46, enemySlash: .24, pulse: .42, dodge: .30, gun: .18, guardian: 1.15, phase: .85, clear: .65, rest: .65, chest: .64};
    if (e.type === 'fall') this.fallAge = 0;
    if (e.type === 'room') {
      this.fx = [];
      this.cache = '';
      this.shake = 0;
    }
    if (lives[e.type]) {
      this.fx.push({...e, age: 0, life: lives[e.type], seed: Math.random()*TAU});
      if (this.fx.length>55) this.fx.shift();
    }
    if (['crit', 'hurt', 'guardian', 'phase'].includes(e.type)) this.shake = e.type === 'guardian'?.32: .15;
    else if (e.type === 'hit') this.shake = Math.max(this.shake, .065);
  }
  shadow(x: number, y: number, r: number) {
    const c = this.ctx;
    c.fillStyle = '#11151699';
    c.beginPath();
    c.ellipse(Math.round(x), Math.round(y), r, r*.36, 0, 0, TAU);
    c.fill();
  }
  ring(x: number, y: number, r: number, color: string, fill?: string) {
    const c = this.ctx;
    c.beginPath();
    c.arc(Math.round(x), Math.round(y), Math.max(.1, r), 0, TAU);
    if (fill) {
      c.fillStyle = fill;
      c.fill();
    }
    c.strokeStyle = color;
    c.lineWidth = 1;
    c.stroke();
  }
  tell(e: Enemy) {
    const c = this.ctx, wind = e.state === 'wind' || e.state === 'phase', progress = clamp(1-e.timer/e.span, 0, 1);
    if (e.state === 'appearing') {
      this.ring(e.x, e.y, e.r+4+3*Math.sin(this.age*7), '#d49b65', '#702d211c');
      for (let i = 0;i<4;i++) {
        const a = i*TAU/4+this.age;
        const x = e.x+Math.cos(a)*(e.r+5), y = e.y+Math.sin(a)*(e.r+5);
        c.fillStyle = '#edbe7b';
        c.fillRect(Math.round(x), Math.round(y), 2, 1);
      }
      return;
    }
    if (!wind) return;
    const color = progress>.72 ? '#ffe3a4': '#dd8657';
    c.save();
    c.translate(Math.round(e.x), Math.round(e.y));
    c.rotate(e.angle);
    if (['shot', 'charge', 'bite'].includes(e.pattern)) {
      const length = e.pattern === 'shot'?165: e.pattern === 'charge' ? (e.kind === 'boss'?123: 85): 49;
      c.fillStyle = '#b4462f38';
      c.fillRect(0, -(e.pattern === 'shot'?2: 6), length, e.pattern === 'shot'?4: 12);
      c.strokeStyle = color;
      c.setLineDash([4, 3]);
      c.beginPath();
      c.moveTo(3, 0);
      c.lineTo(length, 0);
      c.stroke();
    } else if (e.pattern === 'swing') {
      const r = e.kind === 'boss'?55: 22;
      c.fillStyle = '#bf543536';
      c.strokeStyle = color;
      c.beginPath();
      c.moveTo(0, 0);
      c.arc(0, 0, r, -1.28, 1.28);
      c.closePath();
      c.fill();
      c.stroke();
    } else if (e.pattern === 'slam') {
      const r = e.kind === 'boss' ? (e.phase === 2?67: 56): 31;
      this.ring(0, 0, r, color, '#ae472c24');
      this.ring(0, 0, r*progress, '#c76b48');
    } else {
      this.ring(0, 0, 18+4*progress, color);
      for (let i = 0;i<(e.phase === 2?12: 9);i++) {
        const a = i*TAU/(e.phase === 2?12: 9)+.18;
        c.fillStyle = color;
        c.fillRect(Math.round(Math.cos(a)*25), Math.round(Math.sin(a)*25), 2, 2);
      }
    }
    c.restore();
  }
  enemy(e: Enemy) {
    const c = this.ctx, k = e.kind === 'boss' && e.phase === 2 ? 'boss2': e.kind, bank = this.bank;
    if (e.state === 'appearing') c.globalAlpha = clamp(1-e.timer/e.span, .16, 1);
    this.shadow(e.x, e.y, e.r*1.45);
    const flip = Math.cos(e.angle)<0, anim = e.flash>.035 ? 'hurt': e.state === 'wind' || e.state === 'charge' ? 'attack': e.state === 'hunt' ? 'walk': 'idle';
    bank.draw(c, k, e.x, e.y, anim, this.age+e.id*.09, flip, 1, e.flash>.045, e.state === 'wind' ? clamp((1-e.timer/e.span)*.63, 0, 1): undefined);
    c.globalAlpha = 1;
    if (e.fire>0) {
      c.fillStyle = '#e88a3e';
      c.fillRect(e.x-4|0, e.y-17-Math.sin(this.age*15)*3|0, 2, 3);
    }
    if (e.kind !== 'boss' && e.hp<e.maxHP) {
      const w = 16, x = e.x-8|0, y = e.y-(e.kind === 'boar'?23: 36)|0;
      c.fillStyle = '#1b1511';
      c.fillRect(x-1, y-1, w+2, 3);
      c.fillStyle = '#c59059';
      c.fillRect(x, y, w*e.hp/e.maxHP, 1);
    }
  }
  hero(g: Game) {
    const c = this.ctx, p = g.p, s = p.swing, moving = Math.hypot(p.vx, p.vy)>8;
    const flip = Math.cos(s?.angle ?? p.angle)<-.05;
    this.shadow(p.x, p.y, 10);
    if (g.cloak) c.filter = 'hue-rotate(152deg) saturate(.72)';
    const anim = g.mode === 'dead' ? 'death': p.dash>0 ? 'roll': p.flash>.12 ? 'hurt': s ? 'attack': moving ? 'walk': 'idle';
    this.bank.draw(c, 'hero', p.x, p.y, anim, this.age, flip, 1, p.flash>.13, g.mode === 'dead' ? Math.min(.99, this.fallAge/.57): p.dash>0 ? 1-p.dash/.215: s?s.t/s.move.total: undefined);
    c.filter = 'none';
    if (p.dash>0 || g.mode === 'dead') return;
    const v = this.bank.def.hero, hand = v?.mount ?? [30, 30], x = p.x+(flip ? -1: 1)*(hand[0]-(v?.anchor[0] ?? 24)), y = p.y+hand[1]-(v?.anchor[1] ?? 43);
    const pct = s ? clamp(s.t/s.move.total, 0, 1): 0;
    let a = flip?2.1: 1.03;
    if (s) {
      a = s.angle;
      if (s.move.action === 'wheel') a += (-2.6+pct*6.9)*s.sign;
      else if (s.move.action === 'jab' || s.move.action === 'rush') a += Math.sin(pct*Math.PI)*.13;
      else a += s.sign*(-1.24+Math.min(1, pct*2.4)*2.63);
    }
    const def = this.bank.def[g.weapon], img = this.bank.images[g.weapon];
    if (img && def) {
      const grip = def.grip ?? [6, 25], tip = def.tip ?? [28, 3], off = Math.atan2(tip[1]-grip[1], tip[0]-grip[0]);
      c.save();
      c.translate(x|0, y|0);
      c.rotate(a-off);
      const scale = s ? (g.weapon === 'club'?.91: .78): .59;
      c.scale(scale, scale);
      c.drawImage(img, -grip[0], -grip[1]);
      c.restore();
    }
    if (s && s.t>s.move.beats[0]*.58 && s.t<Math.min(s.move.total*.83, s.move.beats[s.move.beats.length-1]+.21)) {
      const reach = s.move.reach+5*g.rank('reach'), alpha = Math.min(.95, .95*(1-pct)+.15);
      c.save();
      c.globalAlpha = alpha;
      c.translate(Math.round(p.x), Math.round(p.y-5));
      c.rotate(s.angle);
      if (s.move.action === 'jab' || s.move.action === 'rush') {
        c.fillStyle = '#f4dfab';
        c.beginPath();
        c.moveTo(11, -2);
        c.lineTo(reach, 0);
        c.lineTo(13, 3);
        c.closePath();
        c.fill();
      } else {
        const side = s.sign, start = s.move.action === 'wheel' ? -Math.PI: -1.25, end = s.move.action === 'wheel' ? TAU*.49: 1.17;
        c.scale(1, side);
        c.beginPath();
        c.arc(0, 0, reach, start, end);
        c.arc(0, 0, reach-3, end, start, true);
        c.closePath();
        c.fillStyle = s.boost ? '#ef9250': '#ecd59f';
        c.fill();
        if (this.bank.images.slash) {
          c.globalAlpha = alpha*.77;
          this.bank.draw(c, 'slash', Math.round(reach*.72), 0, 'idle', s.t, false, .66);
        }
      }
      c.restore();
    }
  }
  gate(g: Game) {
    const c = this.ctx, x = 240;
    if (g.clear && g.kind !== 'boss') {
      c.fillStyle = '#151818';
      c.fillRect(x-10, 20, 20, 18);
      c.fillStyle = '#cda667';
      for (let i = 0;i<3;i++) {
        const y = 43+i*3;
        c.fillRect(x-1-i, y, 3+2*i, 1);
      }
      if (g.bells<2 && g.waves>0) {
        c.fillStyle = '#201c16';
        c.fillRect(426, 125, 13, 15);
        c.fillStyle = '#91724f';
        c.fillRect(425, 124, 14, 2);
        this.bank.draw(c, 'ui.anchor', 432, 132, 'idle', 0, false, .34);
      }
    }
  }
  draw(g: Game, dt: number, options: {shake: boolean, numbers: boolean, quality: string}) {
    const c = this.ctx, b = this.bank;
    this.age += dt;
    if (g.mode === 'dead') this.fallAge += dt;
    this.shake = Math.max(0, this.shake-dt);
    for (const f of this.fx) f.age += dt;
    this.fx = this.fx.filter(f => f.age<f.life);
    const id = g.seed+':'+g.roomIndex;
    if (id !== this.cache) {
      this.cache = id;
      this.floor = b.images['terrain.'+g.kind] ?? makeFloor(g.kind, g.seed, g.roomIndex, b.images['terrain.floor']);
    }
    c.save();
    c.fillStyle = '#171a1b';
    c.fillRect(0, 0, 480, 270);
    if (options.shake && this.shake>0) {
      const amp = this.shake>.1?2: 1;
      c.translate(Math.round(Math.sin(this.age*157)*amp), Math.round(Math.cos(this.age*139)*amp));
    }
    if (this.floor) c.drawImage(this.floor, 0, 0, 480, 270);
    this.gate(g);
    for (const e of g.enemies) this.tell(e);
    const sortable: {y: number, paint: () => void}[] = g.obstacles.map(o => ({y: o.y, paint: () => {
      this.shadow(o.x, o.y, o.r*1.3);
      b.draw(c, o.kind, o.x, o.y, 'idle', this.age, false, .78);
    }}));
    if (g.kind === 'treasure' || g.kind === 'rest') sortable.push({y: 139, paint: () => {
      this.shadow(240, 139, 13);
      b.draw(c, g.kind === 'rest' ? 'shrine': 'chest', 240, 139, g.used ? 'open': 'idle', this.age);
    }});
    for (const e of g.enemies) sortable.push({y: e.y, paint: () => this.enemy(e)});
    sortable.push({y: g.p.y, paint: () => this.hero(g)});
    sortable.sort((a, b) => a.y-b.y);
    for (const o of sortable) o.paint();
    for (const q of g.shots) {
      c.fillStyle = q.bright ? '#8c482c': '#8a6953';
      c.fillRect(q.x-q.vx*.065-1|0, q.y-q.vy*.065-1|0, 3, 3);
      c.fillStyle = '#33241d';
      c.fillRect(q.x-3|0, q.y-3|0, 6, 6);
      c.fillStyle = q.bright ? '#e7a64c': '#e0ba85';
      c.fillRect(q.x-2|0, q.y-2|0, 4, 4);
      c.fillStyle = '#ffecae';
      c.fillRect(q.x-1|0, q.y-1|0, 2, 2);
    }
    for (const f of this.fx) this.effect(f, options);
    if (g.mode === 'coin') {
      const t = g.cine*(g.firstRun?1: 3.6), x = g.coinPos.x, y = g.coinPos.y;
      c.fillStyle = 'rgba(10,10,10,'+(Math.min(.44, t*.23))+')';
      c.fillRect(0, 0, 480, 270);
      if (t>.65) {
        const v = clamp((t-.65)/1.3, 0, 1);
        c.save();
        c.globalAlpha = v*.6;
        for (let i = 0;i<4;i++) {
          c.fillStyle = ['#a1723924', '#bc8b4a38', '#debd7745', '#f0cb805d'][i];
          c.fillRect(x-10+i*2, y-91, 20-i*4, 91);
        }
        this.ring(x, y, 6+2*Math.sin(t*2), '#edcb83');
        c.restore();
        b.draw(c, 'coin', x, y-45*(1-clamp((t-1.35)/1.65, 0, 1)), 'idle', this.age);
      }
    }
    c.restore();
  }
  effect(f: FX, options: {numbers: boolean, quality: string}) {
    const c = this.ctx, t = f.age/f.life, x = f.x, y = f.y;
    c.save();
    c.globalAlpha = Math.max(0, 1-t*.85);
    if (['hit', 'crit', 'hurt', 'tick', 'gun'].includes(f.type)) {
      const num = f.type === 'crit'?8: 4;
      if (options.quality === 'high') for (let i = 0;i<num;i++) {
        const a = f.seed+i*TAU/num, rad = 2+16*t;
        c.fillStyle = i%2 ? '#ffd991': f.type === 'hurt' ? '#c66049': '#e0985e';
        c.fillRect(Math.round(x+Math.cos(a)*rad), Math.round(y+Math.sin(a)*rad), i%2?1: 2, 2);
      }
      this.bank.draw(c, 'spark', x, y, 'idle', 0, false, f.type === 'crit'?.85: .55, false, t);
      if (options.numbers && f.n) {
        c.font = 'bold 7px monospace';
        c.textAlign = 'center';
        c.fillStyle = '#211613';
        c.fillText(String(f.n), x+1, y-5-13*t);
        c.fillStyle = f.type === 'crit' ? '#ffe498': '#f4e8d1';
        c.fillText(String(f.n), x, y-6-13*t);
      }
    } else if (f.type === 'death') {
      this.bank.draw(c, f.label, x, y, 'death', 0, false, 1, false, t);
    }
    else if (f.type === 'dodge') {
      this.bank.draw(c, 'dust', x, y, 'idle', 0, false, .75, false, t);
    }
    else if (f.type === 'pulse' || f.type === 'phase') {
      this.ring(x, y, 4+(f.n || 32)*t, '#e9b775');
    }
    else if (f.type === 'enemySlash') {
      c.strokeStyle = '#ecb47b';
      c.lineWidth = 2;
      c.beginPath();
      c.arc(x, y-3, f.n, Number(f.label)-1.2+t*.5, Number(f.label)+1.1);
      c.stroke();
    }
    c.restore();
  }
}
