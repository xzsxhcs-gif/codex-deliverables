import {clamp, foes, relics, rng, roomNames, route, shuffle} from './data.ts';
import type {Room, Weapon, Kind} from './data.ts';
import {createEnemy, tickEnemy, tickShots} from './ai.ts';
import type {Enemy, Shot} from './ai.ts';
import {handlePlayer} from './combat.ts';
import type {Input, Swing} from './combat.ts';
import {dist, layout, move, spawnPoint, towards} from './space.ts';
import type {Obstacle} from './space.ts';
import type {Receipt} from './save.ts';
export type Event = {type: string, x: number, y: number, n: number, label: string};
export type Mode = 'fight'|'upgrade'|'coin'|'won'|'dead';
export class Game {
  seed: number;
  random: () => number;
  rooms: Room[];
  roomIndex = 0;
  kind: Room = 'battle';
  title = '';
  weapon: Weapon;
  challenge: boolean;
  cloak: boolean;
  firstRun: boolean;
  p = {x: 240, y: 214, r: 6, hp: 100, maxHP: 100, angle: -Math.PI/2, vx: 0, vy: 0, inv: 0, flash: 0, dash: 0, dashCd: 0, specialCd: 0, dashAngle: 0, dodgeBuf: 0, atkBuf: 0, spBuf: 0, combo: 0, swing: null as Swing|null, afterDash: 0};
  mode: Mode = 'fight';
  enemies: Enemy[] = [];
  shots: Shot[] = [];
  obstacles: Obstacle[] = [];
  events: Event[] = [];
  ranks: Record<string, number >= {};
  offer: string[] = [];
  time = 0;
  roomTime = 0;
  kills = 0;
  xp = 0;
  level = 1;
  need = 15;
  hitStop = 0;
  wave = 0;
  waves = 0;
  waveDelay = 0;
  id = 0;
  clear = false;
  used = false;
  bells = 0;
  interaction = '';
  bossDamage = 0;
  cine = 0;
  coinPos = {x: 240, y: 133};
  reward: Receipt|null = null;
  constructor(seed: number, weapon: Weapon = 'club', vital = 0, challenge = false, cloak = false, firstRun = true) {
    this.seed = seed>>>0;
    this.random = rng(seed);
    this.rooms = route(this.random);
    this.weapon = weapon;
    this.challenge = challenge;
    this.cloak = cloak;
    this.firstRun = firstRun;
    this.p.maxHP = this.p.hp = 100+clamp(vital, 0, 3)*5;
    this.enter(0);
  }
  emit(type: string, x = this.p.x, y = this.p.y, n = 0, label = '') {
    if (this.events.length<130) this.events.push({type, x, y, n, label});
  }
  rank(id: string) {
    return this.ranks[id] ?? 0;
  }
  enter(index: number) {
    this.roomIndex = index;
    this.kind = this.rooms[index];
    const names = roomNames[this.kind];
    this.title = names[Math.floor(this.random()*names.length)];
    this.enemies = [];
    this.shots = [];
    this.obstacles = layout(this.kind, this.random);
    this.clear = false;
    this.used = false;
    this.bells = 0;
    this.interaction = '';
    this.roomTime = 0;
    Object.assign(this.p, {x: 240, y: 217, vx: 0, vy: 0, inv: .65, dash: 0, atkBuf: 0, spBuf: 0, dodgeBuf: 0, swing: null});
    this.wave = 0;
    this.waves = this.kind === 'boss'?1: this.kind === 'elite'?4: index === 0?2: index >= 7?4: 3;
    if (this.kind === 'rest' || this.kind === 'treasure') this.waves = 0;
    this.waveDelay = .65;
    this.emit('room', 0, 0, index, this.kind);
  }
  summon(extra = false) {
    this.wave++;
    let pack: Kind[] = [];
    if (this.kind === 'boss') pack = ['boss'];
    else {
      const idx = this.roomIndex;
      const pool: Kind[] = idx<1 ? ['skeleton', 'skeleton', 'gunner']: idx<3 ? ['skeleton', 'gunner', 'boar']: ['skeleton', 'gunner', 'boar', 'guard', 'mimic'];
      const count = extra ? 7: (this.kind === 'elite'?4: idx === 0?2: 4)+(this.challenge?2: 0)+(idx >= 6?1: 0);
      for (let i = 0;i<count;i++) pack.push(pool[Math.floor(this.random()*pool.length)]);
      if (!extra && this.wave === 1) {
        if (idx === 0) pack = ['skeleton', 'skeleton'];
        else if (idx === 1) pack[0] = 'boar';
        else if (this.kind === 'elite') {
          pack[0] = 'guard';
          pack[1] = 'mimic';
        }
      }
    }
    for (const k of pack) {
      const q = k === 'boss' ? {x: 240, y: 100}: spawnPoint(this.p, this.obstacles, this.enemies, this.random);
      const factor = (k === 'boss'?1: 1+this.roomIndex*.052)*(this.challenge?1.18: 1);
      this.enemies.push(createEnemy(k, q.x, q.y, factor, ++this.id, k === 'boss'?1.52: .73+this.random()*.38));
    }
  }
  damage(e: Enemy, value: number, push: number, crit: boolean, weaponHit: boolean) {
    if (e.hp <= 0 || e.state === 'appearing') return;
    const n = Math.max(1, Math.round(value));
    e.hp -= n;
    e.flash = .10;
    if (weaponHit) {
      const force = push*(e.kind === 'boss'?.12: e.kind === 'guard'?.42: 1), a = towards(this.p, e);
      e.kx += Math.cos(a)*force;
      e.ky += Math.sin(a)*force;
      if (e.state === 'hunt' && e.kind !== 'boss') e.stun = Math.max(e.stun, .09);
      this.hitStop = Math.max(this.hitStop, crit?.065: this.weapon === 'club'?.047: .028);
    }
    this.emit(crit ? 'crit': weaponHit ? 'hit': 'tick', e.x, e.y-9, n);
    if (e.hp>0) return;
    this.kills++;
    this.xp += foes[e.kind].xp;
    this.p.hp = Math.min(this.p.maxHP, this.p.hp+this.rank('leech')*2);
    this.emit('death', e.x, e.y, 0, e.kind);
    if (this.kills === 100) this.emit('anger');
    if (e.kind === 'boss') {
      this.coinPos = {x: clamp(e.x, 48, 432), y: clamp(e.y, 66, 221)};
      this.mode = 'coin';
      this.cine = 0;
      this.clear = true;
      this.shots = [];
      this.p.swing = null;
      this.p.atkBuf = this.p.spBuf = this.p.dodgeBuf = 0;
      this.p.dash = 0;
      this.p.vx = this.p.vy = 0;
      const amount = 1+(this.challenge?2: 0)+(this.random()<(this.firstRun?0: .15)+.30*this.rank('risk')?2: 0);
      this.reward = {id: this.seed.toString(36)+'-'+Date.now().toString(36), seconds: Math.max(1, Math.floor(this.time)), kills: this.kills, bossDamage: this.bossDamage, amount, weapon: this.weapon, challenge: this.challenge, risk: this.rank('risk')>0, date: new Date().toISOString()};
      this.emit('guardian', e.x, e.y);
    }
  }
  hurt(value: number, angle: number) {
    if (this.mode !== 'fight' || this.p.inv>0) return;
    const n = Math.round(value*(this.challenge?1.15: 1));
    this.p.hp = Math.max(0, this.p.hp-n);
    this.p.inv = .72;
    this.p.flash = .23;
    if (this.kind === 'boss') this.bossDamage += n;
    move(this.p, Math.cos(angle)*4, Math.sin(angle)*4, this.obstacles);
    this.hitStop = .047;
    this.emit('hurt', this.p.x, this.p.y, n);
    if (this.p.hp <= 0) {
      this.mode = 'dead';
      this.p.swing = null;
      this.emit('fall');
    }
  }
  finishRoom() {
    this.clear = true;
    this.p.hp = Math.min(this.p.maxHP, this.p.hp+3);
    this.emit('clear', 240, 48);
  }
  maybeUpgrade() {
    if (this.mode !== 'fight' || this.xp<this.need) return;
    this.offer = shuffle(relics.filter(r => this.rank(r.id)<r.max), this.random).slice(0, 3).map(r => r.id);
    if (!this.offer.length) return;
    this.xp -= this.need;
    this.level++;
    this.need = Math.floor(12+this.level*5);
    this.mode = 'upgrade';
    this.p.atkBuf = this.p.spBuf = this.p.dodgeBuf = 0;
    this.emit('level');
  }
  choose(id: string) {
    if (this.mode !== 'upgrade' || !this.offer.includes(id)) return false;
    const relic = relics.find(r => r.id === id);
    if (!relic || this.rank(id) >= relic.max) return false;
    this.ranks[id] = this.rank(id)+1;
    if (id === 'risk') {
      this.p.maxHP = Math.max(45, this.p.maxHP-12);
      this.p.hp = Math.min(this.p.hp, this.p.maxHP);
    }
    if (id === 'heart') {
      this.p.maxHP += 12;
      this.p.hp = Math.min(this.p.maxHP, this.p.hp+18);
    }
    this.p.inv = Math.max(this.p.inv, .36);
    this.offer = [];
    this.mode = 'fight';
    this.maybeUpgrade();
    return true;
  }
  use(input: boolean) {
    const p = this.p;
    this.interaction = '';
    if (!this.used && (this.kind === 'rest' || this.kind === 'treasure') && dist(p, {x: 240, y: 139}) <= 32) {
      this.interaction = this.kind === 'treasure' ? 'chest': 'rest';
      if (input) {
        this.used = true;
        this.clear = true;
        if (this.kind === 'rest') {
          p.hp = Math.min(p.maxHP, p.hp+44);
          this.emit('rest');
        } else {
          this.xp += this.need;
          this.emit('chest');
        }
      }
    } else if (this.clear && dist(p, {x: 240, y: 49})<31) {
      this.interaction = 'door';
      if (input && this.roomIndex<this.rooms.length-1) this.enter(this.roomIndex+1);
    } else if (this.clear && this.waves>0 && this.kind !== 'boss' && this.bells<2 && dist(p, {x: 432, y: 137})<26) {
      this.interaction = 'bell';
      if (input) {
        this.bells++;
        this.clear = false;
        this.summon(true);
        this.emit('bell');
      }
    }
  }
  step(dt: number, input: Input) {
    if (this.mode === 'upgrade' || this.mode === 'dead' || this.mode === 'won') return;
    if (this.mode === 'coin') {
      this.cine += dt;
      if (!this.firstRun && input.use) this.cine = Math.max(.7, this.cine);
      this.interaction = '';
      const ready = this.cine >= (this.firstRun?3.1: .7);
      if (ready) {
        const n = Math.max(1, Math.hypot(input.mx, input.my));
        move(this.p, input.mx/n*80*dt, input.my/n*80*dt, this.obstacles);
        this.p.vx = input.mx*80;
        this.p.vy = input.my*80;
        if (dist(this.p, this.coinPos)<23) {
          this.interaction = 'coin';
          if (input.use) {
            this.mode = 'won';
            this.emit('claim');
          }
        }
      }
      return;
    }
    this.time += dt;
    this.roomTime += dt;
    if (this.hitStop>0) {
      this.hitStop -= dt;
      if (input.dodge) this.p.dodgeBuf = .17;
      if (input.special) this.p.spBuf = .19;
      if (input.attack) this.p.atkBuf = .15;
      return;
    }
    this.use(input.use);
    if (this.mode !== 'fight') return;
    handlePlayer(this, input, dt);
    if (this.mode !== 'fight') {
      this.enemies = this.enemies.filter(e => e.hp>0);
      return;
    }
    for (const e of this.enemies) {
      tickEnemy(this, e, dt);
      if (this.mode !== 'fight') break;
    }
    this.enemies = this.enemies.filter(e => e.hp>0);
    if (this.mode !== 'fight') return;
    for (let i = 0;i<this.enemies.length;i++) {
      const a = this.enemies[i];
      if (a.state === 'appearing') continue;
      for (let j = i+1;j<this.enemies.length;j++) {
        const b = this.enemies[j], d = dist(a, b), gap = a.r+b.r+1-d;
        if (gap <= 0 || d<.01 || b.state === 'appearing') continue;
        const k = Math.min(1.2, gap*.45)/d, dx = (a.x-b.x)*k, dy = (a.y-b.y)*k;
        move(a, dx, dy, this.obstacles);
        move(b, -dx, -dy, this.obstacles);
      }
    }
    tickShots(this, dt);
    if (this.mode !== 'fight') return;
    if (!this.clear && !this.enemies.length && this.waves) {
      if (this.wave >= this.waves) this.finishRoom();
      else {
        this.waveDelay -= dt;
        if (this.waveDelay <= 0) {
          this.summon();
          this.waveDelay = .82;
        }
      }
    }
    this.maybeUpgrade();
  }
  restore(r: Receipt) {
    this.enter(this.rooms.length-1);
    this.reward = r;
    this.time = r.seconds;
    this.kills = r.kills;
    this.bossDamage = r.bossDamage;
    this.mode = 'coin';
    this.clear = true;
    this.cine = 0;
    this.coinPos = {x: 240, y: 135};
    this.events = [];
  }
}
