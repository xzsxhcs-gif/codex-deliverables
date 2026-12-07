import {achievements, clamp, defaults, stamps, weapons} from './data.ts';
import type {Weapon} from './data.ts';
export const SAVE_KEY = 'baguette-expedition.save';
export type Receipt = {id: string, seconds: number, kills: number, bossDamage: number, amount: number, weapon: Weapon, challenge: boolean, risk: boolean, date: string};
export type Memento = Receipt & {deaths: number, totalSeconds: number};
export type Saved = {
version: 1, coins: number, total: number, runs: number, deaths: number, wins: number, best: number, seconds: number,
weapons: Weapon[], weapon: Weapon, vital: number, cloak: boolean, wearCloak: boolean, vow: boolean, challenge: boolean,
badges: string[], book: string[], first: Memento|null, pending: Receipt|null, queue: Receipt[], settled: string[], last: string, settings: typeof defaults
};
export const fresh = (): Saved => ({version: 1, coins: 0, total: 0, runs: 0, deaths: 0, wins: 0, best: 0, seconds: 0, weapons: ['club'], weapon: 'club', vital: 0, cloak: false, wearCloak: false, vow: false, challenge: false, badges: [], book: [], first: null, pending: null, queue: [], settled: [], last: '', settings: {...defaults}});
const count = (x: unknown, limit = 999999999) => typeof x === 'number' && Number.isFinite(x) ? Math.floor(clamp(x, 0, limit)): 0;
const yes = (x: unknown) => x === true;
function list<T extends string>(v: unknown, valid: readonly T[]): T[]{return Array.isArray(v) ? valid.filter(x => v.includes(x)): [];
}
function receipt(v: any): Receipt|null{
if (!v || typeof v.id !== 'string' || !v.id.length || v.id.length>100 || typeof v.date !== 'string' || !Number.isFinite(Date.parse(v.date)) || (typeof v.weapon !== 'string' || !Object.prototype.hasOwnProperty.call(weapons, v.weapon))) return null;
return {id: v.id, date: new Date(v.date).toISOString(), seconds: count(v.seconds), kills: count(v.kills), bossDamage: count(v.bossDamage), amount: Math.max(1, count(v.amount, 12)), weapon: v.weapon, challenge: yes(v.challenge), risk: yes(v.risk)};
}
export function parseSave(raw: string): Saved{
const obj = JSON.parse(raw);
if (!obj || typeof obj !== 'object' || Array.isArray(obj)) throw Error('存档必须是一个 JSON 对象。');
if (obj.version !== 0 && obj.version !== 1) throw Error('无法识别这个存档版本。');
if (typeof obj.coins !== 'number' || !Number.isFinite(obj.coins)) throw Error('缺少有效的海盗币记录。');
const s = fresh();
s.total = count(obj.total ?? obj.totalCoins ?? obj.coins);
s.coins = Math.min(s.total, count(obj.coins));
for (const k of ['runs', 'deaths', 'wins', 'best', 'seconds'] as const) s[k] = count(obj[k]);
s.runs = Math.max(s.runs, s.deaths+s.wins);
s.weapons = [...new Set<Weapon>(['club', ...list(obj.weapons, Object.keys(weapons) as Weapon[])])];
s.weapon = s.weapons.includes(obj.weapon) ? obj.weapon: 'club';
s.vital = count(obj.vital, 3);
s.cloak = yes(obj.cloak);
s.wearCloak = s.cloak && yes(obj.wearCloak);
s.vow = yes(obj.vow);
s.challenge = s.vow && yes(obj.challenge);
s.badges = list(obj.badges, achievements.map(a => a[0]));
s.book = list(obj.book, stamps.map(a => a[0]));
const f = receipt(obj.first);
if (f) s.first = {...f, deaths: count(obj.first.deaths), totalSeconds: count(obj.first.totalSeconds ?? f.seconds)};
s.last = typeof obj.last === 'string' ? obj.last.slice(0, 100): '';
s.pending = receipt(obj.pending);
s.settled = Array.isArray(obj.settled) ? obj.settled.filter((id: unknown) => typeof id === 'string' && id.length <= 100).slice(-128): [];
if (s.last && !s.settled.includes(s.last)) s.settled.push(s.last);
const queue: Receipt[] = [];
for (const raw of [s.pending, ...(Array.isArray(obj.queue) ? obj.queue.slice(0, 32): [])]) {
  const v = receipt(raw);
  if (v && !s.settled.includes(v.id) && !queue.some(q => q.id === v.id)) queue.push(v);
}
s.pending = queue.shift() ?? null;
s.queue = queue;
const st = obj.settings ?? {};
for (const k of ['music', 'effects'] as const) if (typeof st[k] === 'number' && Number.isFinite(st[k])) s.settings[k] = clamp(st[k], 0, 1);
for (const k of ['shake', 'muted', 'numbers'] as const) if (typeof st[k] === 'boolean') s.settings[k] = st[k];
s.settings.quality = st.quality === 'low' ? 'low': 'high';
return s;
}
export class Ledger {
  s: Saved;
  error = '';
  storage: Storage|undefined;
  constructor(storage?: Storage) {
    this.storage = storage;
    this.s = fresh();
    try {
      const raw = storage?.getItem(SAVE_KEY);
      if (raw) this.s = parseSave(raw);
    } catch {
      this.error = '存档读取失败；可在设置中导入备份。';
    }
  }
  sync() {
    try {
      const raw = this.storage?.getItem(SAVE_KEY);
      if (raw) this.s = parseSave(raw);
    } catch {
      /* Keep the last usable snapshot. */
    }
  }
  write() {
    try {
      if (!this.storage) throw Error();
      this.storage.setItem(SAVE_KEY, JSON.stringify(this.s));
      this.error = '';
    } catch {
      this.error = '浏览器未能保存本次进度，可在设置中导出备份。';
    }
  }
  badge(id: string) {
    if (this.s.badges.includes(id)) return false;
    this.s.badges.push(id);
    return true;
  }
  begin() {
    this.sync();
    this.s.runs++;
    this.write();
  }
  loss(seconds: number, kills: number) {
    this.sync();
    this.s.deaths++;
    this.s.seconds += Math.floor(seconds);
    this.badge('loss');
    if (!this.s.total && this.s.deaths >= 10) this.badge('insulator');
    if (kills >= 100) this.badge('anger');
    this.write();
  }
  reserve(v: Receipt) {
    this.sync();
    const s = this.s;
    if (s.settled.includes(v.id) || s.pending?.id === v.id || s.queue.some(q => q.id === v.id)) return;
    if (s.pending) s.queue.push({...v});
    else s.pending = {...v};
    this.write();
  }
  claim(id?: string): {first: boolean, fresh: string[]}|null{
  this.sync();
  const s = this.s;
  const v = !id || s.pending?.id === id?s.pending: s.queue.find(q => q.id === id);
  if (!v || s.settled.includes(v.id)) return null;
  const old = new Set(s.badges), first = s.first === null;
  s.last = v.id;
  s.settled = [...s.settled.slice(-127), v.id];
  if (s.pending?.id === v.id) s.pending = s.queue.shift() ?? null;
  else s.queue = s.queue.filter(q => q.id !== v.id);
  s.total += v.amount;
  s.coins += v.amount;
  s.seconds += v.seconds;
  s.wins++;
  if (!s.best || v.seconds<s.best) s.best = v.seconds;
  if (first) s.first = {...v, deaths: s.deaths, totalSeconds: s.seconds};
  this.badge('first');
  if (!v.bossDamage) this.badge('untouched');
  if (v.kills >= 100) this.badge('anger');
  if (s.total >= 100) this.badge('rich');
  for (const [id, eligible] of [['salt', true], ['pure', !v.bossDamage], ['blood', v.risk], ['tide', v.challenge]] as const) if (eligible && !s.book.includes(id)) s.book.push(id);
  this.write();
  return {first, fresh: s.badges.filter(x => !old.has(x))};
  }
  buy(id: string): boolean{
  this.sync();
  const s = this.s;
  if (Object.prototype.hasOwnProperty.call(weapons, id)) {
    const weapon = id as Weapon;
    if (!s.weapons.includes(weapon)) {
      const price = weapons[weapon].cost;
      if (s.coins<price) return false;
      s.coins -= price;
      s.weapons.push(weapon);
    }
    s.weapon = weapon;
  } else if (id === 'vital') {
    const price = 2+s.vital;
    if (s.vital >= 3 || s.coins<price) return false;
    s.coins -= price;
    s.vital++;
  }
  else if (id === 'cloak') {
    if (!s.cloak) {
      if (s.coins<2) return false;
      s.coins -= 2;
      s.cloak = true;
    }
    s.wearCloak = !s.wearCloak;
  }
  else if (id === 'vow') {
    if (!s.vow) {
      if (s.coins<3) return false;
      s.coins -= 3;
      s.vow = true;
    }
    s.challenge = !s.challenge;
  }
  else return false;
  this.write();
  return true;
  }
  replace(raw: string) {
    const incoming = parseSave(raw);
    this.s = incoming;
    this.write();
  }
  reset() {
    this.s = fresh();
    this.write();
  }
}
