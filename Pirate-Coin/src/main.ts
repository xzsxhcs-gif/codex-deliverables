import {fitArena} from './ui/viewport.ts';
import {Bank} from './assets/bank.ts';
import {Sound} from './audio/sound.ts';
import {Game} from './core/game.ts';
import {Ledger, parseSave, SAVE_KEY} from './core/save.ts';
import {achievements, clock, weapons, clamp} from './core/data.ts';
import {World} from './render/world.ts';
import {Controls} from './ui/input.ts';
import {Panels} from './ui/panels.ts';
import {download, memento} from './ui/memento.ts';
const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
let storage: Storage|undefined;
try {
  storage = window.localStorage;
} catch{}
const ledger = new Ledger(storage), bank = new Bank(), audio = new Sound(), panels = new Panels(bank);
const shell = $('shell'), menu = $('menu'), play = $('play'), layer = $('layer'), panel = $('panel'), canvas = $<HTMLCanvasElement>('arena');
const world = new World(canvas, bank);
let game: Game|null = null;
let screen: 'menu'|'game' = 'menu', dialog = '', tab = 'records', fromSettings = '', fromMemorial = '', lastResultFirst = false, ready = false, frame = 0, acc = 0, previous = 0;
let nextHud = 0;
let interacted = false;
let pendingImport = '', awardTimer = 0, stampCanvas: HTMLCanvasElement|null = null, introUntil = 0, lastFocus: HTMLElement|null = null;
const visible = (el: HTMLElement, on: boolean) => {
  el.hidden = !on;
};
const controls = new Controls(canvas, () => screen === 'game' && !dialog);
const interactionLabels: Record<string, string >= {chest: '开启宝箱', rest: '在余烬旁休息', door: '进入下一间', bell: '敲潮钟 · 召来援军', coin: '拾取海盗币'};
function applySound() {
  const s = ledger.s.settings;
  audio.config(s.music, s.effects, s.muted);
  const id = s.muted ? 'muted': 'sound', btn = $('soundButton');
  (btn.firstElementChild as HTMLImageElement).src = bank.path('ui.'+id) || './assets/ui/glyphs/'+id+'.png';
  btn.setAttribute('aria-label', s.muted ? '开启声音': '静音');
  btn.title = s.muted ? '开启声音': '静音';
}
function currentTheme() {
  if (screen === 'menu') return 'menu';
  if (game?.mode === 'coin') return game.cine>.7 ? 'coin': 'silent';
  if (game?.mode === 'won') return 'coin';
  if (game?.mode === 'dead') return 'silent';
  return game?.kind === 'boss' ? 'boss': 'dungeon';
}
function soundOn() {
  audio.unlock();
  audio.theme(currentTheme());
}
function header() {
  const s = ledger.s;
  $('balance').textContent = String(s.coins);
  $('startLabel').textContent = s.pending ? '继续拾币': '开始远征';
  $('curseText').textContent = s.first ? '零掉落的终结': '诅咒尚未解除';
  $('saveLabel').textContent = ledger.error ? '存档需备份': '本地存档';
  $('saveLabel').title = ledger.error;
  $('where').textContent = screen === 'game' ? '地牢远征': dialog === 'armory' ? '港口工坊': dialog === 'journal' ? '航海日志': '远征营地';
  $('place').textContent = screen === 'game' ? '遗忘地牢': '盐蚀港';
  applySound();
}
function showPanel(id: string, html: string, wide = false) {
  if (!dialog) lastFocus = document.activeElement as HTMLElement;
  dialog = id;
  controls.reset();
  acc = 0;
  layer.hidden = false;
  panel.className = wide ? 'wide': '';
  panel.innerHTML = html;
  panel.scrollTop = 0;
  const first = panel.querySelector<HTMLElement>('button:not(.closebtn):not(:disabled),input,select') ?? panel.querySelector<HTMLElement>('button');
  first?.focus({preventScroll: true});
  header();
}
function closePanel() {
  dialog = '';
  layer.hidden = true;
  panel.innerHTML = '';
  stampCanvas = null;
  acc = 0;
  previous = 0;
  controls.reset();
  header();
  if (screen === 'menu' && lastFocus?.isConnected) lastFocus.focus({preventScroll: true});
}
function camp() {
  game = null;
  screen = 'menu';
  shell.dataset.screen = 'menu';
  menu.hidden = false;
  play.hidden = true;
  lastResultFirst = false;
  introUntil = 0;
  nextHud = 0;
  closePanel();
  audio.theme('menu');
  soundOn();
  $('foot-controls').innerHTML = '<kbd>↑</kbd><kbd>↓</kbd> 选择 <em></em><kbd>Enter</kbd> 确认';
  $('award').hidden = true;
}
function newGame() {
  if (!ready) return;
  const s = ledger.s, seed = crypto.getRandomValues(new Uint32Array(1))[0], pending = s.pending;
  game = new Game(seed, pending?.weapon ?? s.weapon, s.vital, pending?.challenge ?? s.challenge, s.wearCloak, !s.first);
  world.fx = [];
  world.cache = '';
  if (pending) game.restore(pending);
  else ledger.begin();
  screen = 'game';
  shell.dataset.screen = 'game';
  menu.hidden = true;
  play.hidden = false;
  closePanel();
  controls.touchMode = matchMedia('(pointer:coarse)').matches;
  lastResultFirst = false;
  nextHud = 0;
  fitArena();
  soundOn();
  $('foot-controls').innerHTML = '<kbd>WASD</kbd> 移动 <em></em><kbd>空格</kbd> 翻滚 <em></em><kbd>E</kbd> 交互 <em></em><kbd>Esc</kbd> 暂停';
  consume();
  hud();
  world.draw(game, 0, ledger.s.settings);
}
function award(name: string, icon = 'star', label = '成就解锁') {
  const a = $('award');
  a.innerHTML = panels.icon('ui.'+icon)+'<span><small>'+label+'</small>'+name+'</span>';
  a.hidden = false;
  window.clearTimeout(awardTimer);
  awardTimer = window.setTimeout(() => a.hidden = true, 3000);
}
function showResult() {
  if (game) showPanel('result', panels.result(game, game.mode === 'won', lastResultFirst));
}
function consume() {
  if (!game) return;
  const g = game;
  for (const e of g.events.splice(0)) {
    world.event(e);
    if (!['room', 'guardian', 'claim', 'anger', 'tick'].includes(e.type)) audio.play(e.type);
    if (e.type === 'room') {
      audio.theme(g.kind === 'boss' ? 'boss': 'dungeon');
      introUntil = g.time+1.5;
      $('roomIntro').textContent = g.title;
    }
    if (e.type === 'level') showPanel('upgrade', panels.upgrades(g), true);
    if (e.type === 'anger' && ledger.badge('anger')) {
      ledger.write();
      award('面包之怒', 'flame');
    }
    if (e.type === 'guardian' && g.reward) {
      ledger.reserve(g.reward);
      audio.theme('silent');
      header();
    }
    if (e.type === 'phase') award('守护者 · 蚀金之相', 'skull', '第二阶段');
    if (e.type === 'fall') {
      const was = [...ledger.s.badges];
      ledger.loss(g.time, g.kills);
      audio.theme('silent');
      const a = achievements.find(b => ledger.s.badges.includes(b[0]) && !was.includes(b[0]));
      if (a) award(a[1], a[3]);
    }
    if (e.type === 'claim') {
      const result = ledger.claim(g.reward?.id);
      lastResultFirst = !!result?.first;
      audio.theme('coin');
      audio.play(lastResultFirst ? 'first': 'coin');
      showResult();
      const a = lastResultFirst ? achievements[2]: achievements.find(b => result?.fresh.includes(b[0]));
      if (a) award(a[1], a[3]);
    }
  }
}
function hud() {
  const g = game;
  if (!g) return;
  const p = g.p;
  $('hpText').textContent = Math.ceil(p.hp)+' / '+p.maxHP;
  $('levelText').textContent = 'Lv. '+g.level;
  $('hpFill').style.width = (p.hp/p.maxHP*100)+'%';
  $('xpFill').style.width = clamp(g.xp/g.need*100, 0, 100)+'%';
  $('roomName').textContent = g.title;
  $('roomDepth').textContent = '第 '+(g.roomIndex+1)+' / '+g.rooms.length+' 室';
  $('kills').textContent = String(g.kills);
  $('runTime').textContent = clock(g.time);
  const boss = g.enemies.find(e => e.kind === 'boss');
  visible($('bossHud'), !!boss);
  if (boss) {
    $('bossName').textContent = '海盗币守护者 · '+(boss.phase === 1 ? '守印': '蚀金');
    $('bossFill').style.width = (Math.max(0, boss.hp)/boss.maxHP*100)+'%';
  }
  $('roomIntro').style.opacity = g.time<introUntil && g.mode === 'fight' ? '1': '0';
  const touch = controls.touchMode || matchMedia('(pointer:coarse)').matches;
  const text = g.interaction ? (touch ? '交互 · ': 'E · ')+interactionLabels[g.interaction]:
  g.mode === 'coin' ? (g.cine >= (g.firstRun?3.1: .7) ? '走近金光，拾取海盗币。': '王座沉寂了。'):
  g.clear ? '北门已开启 · 走近石门交互': g.kind === 'treasure' ? '走到宝箱旁，开启遗物匣。': g.kind === 'rest' ? '靠近余烬休息，恢复生命。': g.roomIndex === 0 && g.roomTime<7 ? (touch ? '左摇杆移动，按住攻击自动瞄准。': 'WASD 移动 · 指向敌人并按住左键攻击。'): '击退守卫　'+Math.max(1, g.wave)+' / '+g.waves+' 波';
  $('objective').textContent = text;
  $('use').classList.toggle('ready', !!g.interaction);
  $('cooldowns').textContent = weapons[g.weapon].special+' '+(p.specialCd>0 ? p.specialCd.toFixed(1)+'s': '就绪')+'　·　翻滚 '+(p.dashCd>0 ? p.dashCd.toFixed(1)+'s': '就绪');
}
function pause() {
  if (!game || dialog) return;
  audio.suspend();
  showPanel('pause', panels.pause(game));
}
function resume() {
  if (!game) return;
  closePanel();
  soundOn();
}
function journal() {
  showPanel('journal', panels.journal(ledger.s, tab), true);
}
function settings() {
  fromSettings = screen === 'game' ? 'pause': 'menu';
  showPanel('settings', panels.settings(ledger.s, screen === 'game'));
  if (ledger.error) $('settingsMessage').textContent = ledger.error;
}
function memorial() {
  if (!ledger.s.first) return;
  fromMemorial = dialog;
  showPanel('memorial', panels.head('coin', '拾币纪念')+'<div id="stamp"></div><div class="actions">'+panels.action('png', '保存纪念图', true)+panels.action('back', '返回')+'</div>', true);
  stampCanvas = memento(ledger.s.first, bank);
  const img = new Image();
  img.alt = '零掉落的终结 · 首次拾币纪念凭证';
  img.className = 'memento-img';
  img.src = stampCanvas.toDataURL('image/png');
  $('stamp').append(img);
}
function back() {
  if (dialog === 'upgrade') return;
  if (dialog === 'result') {
    camp();
    return;
  }
  if (dialog === 'pause') return resume();
  if (dialog === 'settings' && fromSettings === 'pause' || dialog === 'build' || dialog === 'quit') {
    showPanel('pause', panels.pause(game!));
    return;
  }
  if (dialog === 'confirmReset' || dialog === 'confirmImport') {
    pendingImport = '';
    settings();
    return;
  }
  if (dialog === 'memorial') {
    if (fromMemorial === 'result') showResult();
    else journal();
    return;
  }
  if (dialog) closePanel();
  else if (screen === 'game') pause();
}
async function action(id: string) {
  if (id === 'mute') {
    ledger.sync();
    ledger.s.settings.muted = !ledger.s.settings.muted;
    ledger.write();
    applySound();
    if (!ledger.s.settings.muted && dialog !== 'pause') soundOn();
    if (dialog === 'settings') settings();
    return;
  }
  if (id === 'full') {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else if (shell.requestFullscreen) await shell.requestFullscreen();
      else award('此浏览器使用系统全屏控制', 'gear', '显示');
    } catch {
      award('当前窗口未开放全屏', 'gear', '显示');
    }
    return;
  }
  if (!ready) return;
  if (screen === 'menu' || id === 'resume' || id === 'again' || id === 'camp') soundOn();
  if (id !== 'start' && id !== 'again') audio.play('menu');
  if (id === 'start' || id === 'again') newGame();
  else if (id === 'armory') showPanel('armory', panels.armory(ledger.s), true);
  else if (id === 'journal') {
    tab = 'records';
    journal();
  }
  else if (id === 'settings') settings();
  else if (id === 'memorial') memorial();
  else if (id === 'back' || id === 'cancel') back();
  else if (id === 'camp') camp();
  else if (id === 'pause') pause();
  else if (id === 'resume') resume();
  else if (id === 'build' && game) showPanel('build', panels.loadout(game));
  else if (id === 'quit') showPanel('quit', panels.confirm('撤回营地', '撤退将结束本次远征并记为一次失败。已取得的永久物品会保留。', 'abandon', '确认撤退'));
  else if (id === 'abandon' && game) {
    if (!ledger.s.pending) {
      game.mode = 'dead';
      ledger.loss(game.time, game.kills);
    }
    camp();
  }
  else if (id === 'reset') showPanel('confirmReset', panels.confirm('重置存档', '这会清除本浏览器的余额、武器、成就和首次纪念。导出的备份可以恢复。', 'erase', '确认清除'));
  else if (id === 'erase') {
    ledger.reset();
    settings();
    header();
    $('settingsMessage').textContent = '存档已重置。';
  }
  else if (id === 'export') {
    download(new Blob([JSON.stringify(ledger.s, null, 2)], {type: 'application/json'}), 'pirate-coin-save.json');
    $('settingsMessage').textContent = '已生成 JSON 备份。';
  }
  else if (id === 'import') $('loadFile').click();
  else if (id === 'replace') {
    try {
      ledger.replace(pendingImport);
      pendingImport = '';
      settings();
      $('settingsMessage').textContent = '备份已恢复。';
    } catch {
      settings();
      $('settingsMessage').textContent = '文件内容无效，现有存档已保留。';
    }
  }
  else if (id === 'png' && stampCanvas) {
    stampCanvas.toBlob(blob => {
      if (blob) download(blob, 'pirate-coin-first.png');
    }, 'image/png');
  }
}
document.addEventListener('click', (event) => {
  const target = (event.target as HTMLElement).closest<HTMLElement>('button');
  if (!target || target.hasAttribute('disabled')) return;
  if (dialog && !layer.contains(target) && !['mute', 'full'].includes(target.dataset.act ?? '')) return;
  if (target.dataset.act) {
    void action(target.dataset.act);
    return;
  }
  if (target.dataset.tab) {
    tab = target.dataset.tab;
    journal();
  }
  if (target.dataset.buy && dialog === 'armory' && ledger.buy(target.dataset.buy)) {
    audio.play('coin');
    showPanel('armory', panels.armory(ledger.s), true);
  }
  if (target.dataset.up && game?.choose(target.dataset.up)) {
    audio.play('menu');
    if (game.mode === 'upgrade') {
      consume();
    } else {
      closePanel();
      soundOn();
    }
  }
});
$('loadFile').addEventListener('change', async e => {
  const el = e.target as HTMLInputElement, f = el.files?.[0];
  el.value = '';
  if (!f || screen !== 'menu' || dialog !== 'settings') return;
  try {
    if (f.size>2e6) throw Error();
    const raw = await f.text();
    const s = parseSave(raw);
    pendingImport = raw;
    showPanel('confirmImport', panels.confirm('恢复备份', '将以备份中的 '+s.runs+' 次远征和 '+s.coins+' 枚可用海盗币覆盖当前存档。', 'replace', '确认恢复'));
  }
  catch {
    $('settingsMessage').textContent = '无法读取这个存档。请检查 JSON 文件和版本。';
  }
});
panel.addEventListener('input', e => {
  const el = e.target as HTMLInputElement, id = el.dataset.setting;
  if (!id) return;
  ledger.sync();
  const s = ledger.s.settings;
  if (id === 'music' || id === 'effects') {
    s[id] = clamp(Number(el.value)/100, 0, 1);
    $('out-'+id).textContent = el.value+'%';
  }
  else if (id === 'quality') s.quality = el.value === 'low' ? 'low': 'high';
  else if (id === 'muted' || id === 'shake' || id === 'numbers') s[id] = el.checked;
  ledger.write();
  header();
});
document.addEventListener('keydown', e => {
  if (e.repeat && e.key === 'Escape') return;
  if (e.key === 'Escape') {
    e.preventDefault();
    back();
    return;
  }
  if (dialog === 'upgrade' && ['1', '2', '3'].includes(e.key)) {
    (panel.querySelectorAll<HTMLButtonElement>('[data-up]')[Number(e.key)-1])?.click();
    return;
  }
  if (!dialog && screen === 'game') return;
  if ((e.target as HTMLElement).matches('select,input')) return;
  const items = Array.from((dialog?panel: menu).querySelectorAll<HTMLButtonElement>('button:not(:disabled)'));
  if (!items.length) return;
  if (['ArrowDown', 'ArrowUp', 'ArrowRight', 'ArrowLeft', 'Tab'].includes(e.key)) {
    const delta = ['ArrowUp', 'ArrowLeft'].includes(e.key) || (e.key === 'Tab' && e.shiftKey) ? -1: 1;
    e.preventDefault();
    const at = items.indexOf(document.activeElement as HTMLButtonElement);
    items[(at+delta+items.length)%items.length].focus();
  } else if (e.key === 'Enter' && !items.includes(document.activeElement as HTMLButtonElement)) {
    e.preventDefault();
    items[0].click();
  }
});
window.addEventListener('storage', e => {
  if (e.key === SAVE_KEY) {
    ledger.sync();
    header();
    if (dialog === 'armory') showPanel('armory', panels.armory(ledger.s), true);
    if (dialog === 'journal') journal();
  }
});
window.addEventListener('resize', fitArena);
document.addEventListener('fullscreenchange', fitArena);
function inactive() {
  controls.reset();
  previous = 0;
  acc = 0;
  audio.suspend();
  if (screen === 'game' && !dialog) {
    if (game?.mode === 'dead') showResult();
    else pause();
  }
}
window.addEventListener('blur', inactive);
document.addEventListener('visibilitychange', () => {
  if (document.hidden) inactive();
  else if (screen === 'menu' && interacted) audio.unlock();
});
document.addEventListener('keydown', () => {interacted = true;}, {capture: true, once: true});
document.addEventListener('pointerdown', () => {
  interacted = true;
  if (screen === 'menu' || !dialog) audio.unlock();
}, {capture: true});
function loop(now: number) {
  frame = requestAnimationFrame(loop);
  const delta = previous ? Math.min(.1, (now-previous)/1000): 0;
  previous = now;
  if (screen !== 'game' || !game) return;
  if (!dialog && !document.hidden) {
    acc += delta;
    while (acc >= 1/60 && game && !dialog) {
      const before = game.cine;
      game.step(1/60, controls.sample());
      if (game.mode === 'coin' && before <= .7 && game.cine>.7) audio.theme('coin');
      acc -= 1/60;
      consume();
    }
    if (!dialog) world.draw(game, delta, ledger.s.settings);
    else world.draw(game, 0, ledger.s.settings);
    if (game.mode === 'dead' && !dialog && world.fallAge >= .65) showResult();
    if (now >= nextHud || dialog) {
      hud();
      nextHud = now+85;
    }
  }
}
window.addEventListener('pagehide', (e) => {
  inactive();
  if (!(e as PageTransitionEvent).persisted) {
    cancelAnimationFrame(frame);
    controls.dispose();
    audio.dispose();
  }
});
async function init() {
  const start = menu.querySelector<HTMLButtonElement>('[data-act=start]')!;
  start.disabled = true;
  try {
    await bank.load();
    audio.setTracks(bank.music, document.baseURI);
    for (const img of document.querySelectorAll<HTMLImageElement>('img[data-icon]')) {
      const p = bank.path('ui.'+img.dataset.icon);
      if (p) img.src = p;
    }
    const cover = bank.path('ui.cover');
    if (cover) $('harbor').style.backgroundImage = 'url("'+cover+'")';
    ready = true;
    start.disabled = false;
    header();
    frame = requestAnimationFrame(loop);
  } catch {
    start.disabled = true;
    $('startLabel').textContent = '资源加载失败';
    $('curseText').textContent = '请刷新后重新靠港';
  }
}
void init();
