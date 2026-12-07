import assert from 'node:assert/strict';
import {test} from 'node:test';
import {Game} from '../src/core/game.ts';
import {neutral, handlePlayer} from '../src/core/combat.ts';
import {createEnemy, tickEnemy, tickShots} from '../src/core/ai.ts';
import {weapons, relics, rng, route} from '../src/core/data.ts';
import type {Weapon, Kind} from '../src/core/data.ts';
import {dist, layout, move, spawnPoint} from '../src/core/space.ts';
import {Ledger, fresh, parseSave, SAVE_KEY} from '../src/core/save.ts';
const dt = 1/60;
const storage = () => {
  const m = new Map<string, string>();
  return {getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => m.set(k, v)} as Storage;
};
function room(weapon: Weapon = 'club') {
  const g = new Game(42, weapon);
  g.waves = 0;
  g.obstacles = [];
  g.p.inv = 0;
  g.p.x = 200;
  g.p.y = 150;
  g.events = [];
  return g;
}
function foe(g: Game, kind: Kind, x: number, y: number) {
  const e = createEnemy(kind, x, y, 1, 1, 0);
  e.state = 'hunt';
  g.enemies = [e];
  return e;
}
const reward = {id: 'one', seconds: 300, kills: 80, bossDamage: 0, amount: 1, weapon: 'club' as Weapon, challenge: false, risk: false, date: '2026-12-07T01:02:03.000Z'};
test('fixed seeds reproduce the route, room order varies, all five room types occur', () => {
  const seen = new Set<string>();
  for (let seed = 1;seed<2000;seed += 73) {
    const a = route(rng(seed));
    assert.deepEqual(a, route(rng(seed)));
    assert.equal(a.length, 10);
    assert.equal(a[9], 'boss');
    assert.equal(new Set(a).size, 5);
    seen.add(a.join('/'));
  }
  assert.ok(seen.size >= 4);
});
test('spawn points and boundaries stay safe over 160 seeded layouts', () => {
  for (let seed = 1;seed <= 160;seed++) {
    const random = rng(seed);
    const rocks = layout('battle', random);
    const p = {x: 240, y: 150, r: 6};
    const spots: typeof p[] = [];
    for (let i = 0;i<5;i++) {
      const q = spawnPoint(p, rocks, spots, random);
      assert.ok(dist(p, q)>90);
      spots.push({...q, r: 7});
    }
    const o = rocks[0];
    p.x = o.x;
    p.y = o.y;
    move(p, 0, 0, rocks);
    assert.ok(dist(o, p) >= o.r+p.r-.001);
    move(p, 2000, -2000, rocks);
    assert.equal(p.x, 452);
    assert.equal(p.y, 49);
  }
});
test('three weapons wait for contact frames and have different sequences and movement', () => {
  const hits: number[] = [], displacement: number[] = [];
  for (const name of Object.keys(weapons) as Weapon[]) {
    const g = room(name), e = foe(g, 'boss', 226, 150);
    const start = e.hp;
    const input = {...neutral(), ax: 225, ay: 150, special: true};
    handlePlayer(g, input, dt);
    assert.equal(e.hp, start);
    const startX = g.p.x;
    let count = 0;
    for (let i = 0;i<70;i++) {
      if (name === 'saber') e.x = g.p.x+21;
      const hp = e.hp;
      handlePlayer(g, {...input, special: false}, dt);
      if (e.hp<hp) count++;
    }
    hits.push(count);
    displacement.push(g.p.x-startX);
  }
  assert.deepEqual(hits, [1, 4, 2]);
  assert.ok(displacement[2]>30);
  assert.equal(displacement[0], 0);
});
test('roll invulnerability, dash cooldown, input buffer and max health limits', () => {
  const g = room();
  handlePlayer(g, {...neutral(), mx: 1, dodge: true}, dt);
  const hp = g.p.hp;
  g.hurt(11, 0);
  assert.equal(g.p.hp, hp);
  assert.ok(g.p.inv>.2 && g.p.dashCd>1);
  for (let i = 0;i<20;i++) handlePlayer(g, neutral(), dt);
  g.hurt(11, 0);
  assert.equal(g.p.hp, hp-11);
  g.hitStop = .04;
  g.step(dt, {...neutral(), attack: true});
  assert.ok(g.p.atkBuf>0);
  for (let i = 0;i<4;i++) g.step(dt, neutral());
  assert.ok(g.p.swing);
  for (const id of ['risk', 'heart']) {
    g.mode = 'upgrade';
    g.offer = [id];
    assert.ok(g.choose(id));
  }assert.ok(g.p.hp <= g.p.maxHP);
});
test('each enemy telegraphs then deals damage through its distinct attack', () => {
  for (const kind of ['skeleton', 'gunner', 'boar', 'guard', 'mimic'] as Kind[]) {
    const g = room();
    const e = foe(g, kind, kind === 'gunner'?245: 211, 150);
    if (kind === 'mimic') e.state = 'sleep';
    let warning = false;
    for (let i = 0;i<270 && g.p.hp === 100;i++) {
      tickEnemy(g, e, dt);
      if (e.state === 'wind') warning = true;
      tickShots(g, dt);
    }
    assert.ok(warning, kind+' wind-up');
    assert.ok(g.p.hp<100, kind+' dealt damage');
  }
});
test('Boss has four patterns, phase two and legal recovery windows', () => {
  const g = room(), e = foe(g, 'boss', 215, 150), patterns = new Set<string>();
  let recovering = false, phase = false;
  g.kind = 'boss';
  for (let i = 0;i<900;i++) {
    g.p.inv = 8;
    if (i === 350) e.hp = e.maxHP*.48;
    tickEnemy(g, e, dt);
    if (e.state === 'wind') patterns.add(e.pattern);
    if (e.state === 'recover') recovering = true;
    if (e.state === 'phase') phase = true;
  }
  assert.equal(e.phase, 2);
  assert.ok(phase && recovering);
  for (const key of ['swing', 'ring', 'charge', 'slam']) assert.ok(patterns.has(key), key);
});
test('all 17 relics can be acquired, options have no duplicates and caps exclude maxed relics', () => {
  const g = room();
  for (const r of relics) {
    g.mode = 'upgrade';
    g.offer = [r.id];
    assert.ok(g.choose(r.id));
    assert.equal(g.rank(r.id), 1);
    g.ranks[r.id] = r.max;
  }
  for (const id of ['fire', 'crit', 'reach']) g.ranks[id] = 0;
  g.xp = g.need;
  g.maybeUpgrade();
  assert.equal(g.mode, 'upgrade');
  assert.equal(new Set(g.offer).size, 3);
  assert.ok(!g.choose('power'));
});
test('first boss kill reserves one base coin, falling scene requires proximity and interaction', () => {
  const g = room();
  g.enter(g.rooms.length-1);
  g.enemies = [];
  const e = foe(g, 'boss', 300, 100);
  g.damage(e, 9999, 0, false, true);
  assert.equal(g.mode, 'coin');
  assert.equal(g.reward?.amount, 1);
  assert.ok(g.events.some(x => x.type === 'guardian'));
  g.p.x = 300;
  g.p.y = 100;
  for (let i = 0;i<100;i++) g.step(dt, {...neutral(), use: true});
  assert.equal(g.mode, 'coin');
  for (let i = 0;i<130;i++) g.step(dt, neutral());
  assert.equal(g.interaction, 'coin');
  g.step(dt, {...neutral(), use: true});
  assert.equal(g.mode, 'won');
});
test('evolution and corrupted saves fail safely, invalid receipt keys cannot access object prototypes', () => {
  assert.equal(parseSave(JSON.stringify({version: 0, coins: 3})).total, 3);
  const s = fresh();
  assert.equal(parseSave(JSON.stringify({...s, pending: {...reward, weapon: 'toString'}})).pending, null);
  assert.throws(() => parseSave('no'));
  assert.throws(() => parseSave('{"version":17,"coins":2}'));
  assert.throws(() => parseSave('{"version":1}'));
  assert.equal(parseSave(JSON.stringify({...s, coins: 80, total: 5})).coins, 5);
});
test('pending reward survives reload, repeated claim is idempotent, spending retains historical achievements', () => {
  const db = storage(), a = new Ledger(db);
  a.begin();
  a.reserve(reward);
  const b = new Ledger(db);
  assert.deepEqual(b.s.pending, reward);
  assert.equal(b.claim()?.first, true);
  assert.equal(b.claim(), null);
  assert.equal(b.s.total, 1);
  assert.equal(b.s.wins, 1);
  assert.ok(b.s.badges.includes('untouched'));
  assert.ok(b.buy('twins'));
  assert.equal(b.s.coins, 0);
  assert.equal(b.s.total, 1);
  assert.ok(b.s.first);
  assert.ok(!b.buy('saber'));
  const c = new Ledger(db);
  assert.equal(c.s.weapon, 'twins');
  assert.deepEqual(c.s.badges, b.s.badges);
  c.reserve({...reward, id: 'two', amount: 2, bossDamage: 10, seconds: 274});
  assert.equal(c.claim()?.first, false);
  assert.equal(c.s.first?.id, 'one');
  assert.equal(c.s.best, 274);
  const raw = db.getItem(SAVE_KEY)!;
  c.reset();
  c.replace(raw);
  assert.equal(c.s.total, 3);
});
test('failure streak, kill 100 and lifetime 100 achievements are reachable', () => {
  const a = new Ledger(storage());
  for (let i = 0;i<10;i++) {
    a.begin();
    a.loss(12, i === 0?100: 2);
  }
  for (const id of ['loss', 'insulator', 'anger']) assert.ok(a.s.badges.includes(id));
  for (let i = 0;i<50;i++) {
    a.reserve({...reward, id: String(i), amount: 2});
    a.claim();
  }
  assert.ok(a.s.badges.includes('rich'));
  assert.equal(a.s.book.includes('pure'), true);
});
test('treasure and rest are single-use; optional bell adds a bounded seven-enemy wave', () => {
  const g = room();
  g.enter(g.rooms.indexOf('treasure'));
  Object.assign(g.p, {x: 240, y: 139});
  g.use(true);
  const xp = g.xp;
  g.use(true);
  assert.equal(g.xp, xp);
  assert.ok(g.clear);
  g.enter(g.rooms.indexOf('rest'));
  g.p.hp = 10;
  Object.assign(g.p, {x: 240, y: 139});
  g.use(true);
  g.use(true);
  assert.equal(g.p.hp, 54);
  g.enter(0);
  g.clear = true;
  Object.assign(g.p, {x: 432, y: 137});
  g.use(true);
  assert.equal(g.bells, 1);
  assert.equal(g.enemies.length, 7);
});
test('two pending receipts survive an out-of-order pickup and a stale ledger cannot redeem twice', () => {
  const db = storage();
  const left = new Ledger(db);
  const right = new Ledger(db);
  left.reserve(reward);
  right.reserve({...reward, id:'two', amount:2});
  assert.equal(right.claim('two')?.first, true);
  assert.equal(left.claim('two'), null);
  assert.equal(left.s.pending?.id, 'one');
  assert.equal(left.claim('one')?.first, false);
  const saved = new Ledger(db).s;
  assert.equal(saved.wins, 2);
  assert.equal(saved.total, 3);
  assert.equal(saved.first?.id, 'two');
});
