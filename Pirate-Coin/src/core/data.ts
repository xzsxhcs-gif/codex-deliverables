export type Weapon = 'club'|'twins'|'saber';
export type Kind = 'skeleton'|'gunner'|'boar'|'guard'|'mimic'|'boss';
export type Room = 'battle'|'elite'|'treasure'|'rest'|'boss';
export type Action = 'sweep'|'jab'|'cross'|'wheel'|'cleave'|'rush';
export type Move = {action: Action, total: number, beats: number[], reach: number, arc: number, power: number, push: number};
export const weapons: Record<Weapon, {name: string, lore: string, style: string, cost: number, special: string, cd: number, attack: Move, skill: Move}> = {
club: {name: '硬质法棍', lore: '盐风吹硬的旧面包。第一道裂痕，来自一面海盗圆盾。', style: '重击 · 大弧横扫', cost: 0, special: '碎锚回旋', cd: 3.4,
attack: {action: 'sweep', total: .66, beats: [.145], reach: 43, arc: 2.54, power: 27, push: 118},
skill: {action: 'wheel', total: .82, beats: [.24], reach: 54, arc: 6.29, power: 46, push: 175}},
twins: {name: '双持蒜香面包', lore: '旧港厨师的两把快刃。蒜香早已散尽，刀口还在。', style: '快攻 · 交错连刺', cost: 1, special: '双牙乱舞', cd: 3,
attack: {action: 'jab', total: .275, beats: [.07], reach: 33, arc: 1.62, power: 13, push: 37},
skill: {action: 'cross', total: .64, beats: [.08, .23, .38, .52], reach: 39, arc: 2.55, power: 13, push: 22}},
saber: {name: '海盗弯刀', lore: '刃背刻着海关没收的编号，刃尖已把最后一位磨去。', style: '均衡 · 破浪突进', cost: 2, special: '破浪突袭', cd: 2.9,
attack: {action: 'cleave', total: .46, beats: [.105], reach: 39, arc: 2.05, power: 21, push: 68},
skill: {action: 'rush', total: .46, beats: [.09, .235], reach: 38, arc: 1.65, power: 23, push: 62}}
};
export const foes: Record<Kind, {name: string, hp: number, r: number, speed: number, dmg: number, xp: number}> = {
skeleton: {name: '骸骨水手', hp: 37, r: 7, speed: 32, dmg: 10, xp: 4},
gunner: {name: '燧发海盗', hp: 33, r: 7, speed: 28, dmg: 9, xp: 5},
boar: {name: '冲锋海兽', hp: 51, r: 9, speed: 37, dmg: 13, xp: 7},
guard: {name: '重甲守卫', hp: 70, r: 10, speed: 22, dmg: 15, xp: 9},
mimic: {name: '伪装宝箱', hp: 52, r: 9, speed: 30, dmg: 12, xp: 7},
boss: {name: '海盗币守护者', hp: 720, r: 15, speed: 32, dmg: 16, xp: 0}
};
export const roomNames: Record<Room, string[]> = {
battle: ['盐蚀码头', '沉帆回廊', '海关遗厅', '铁锚地窖'], elite: ['沉钟刑场', '锈冠瞭台'],
treasure: ['走私者密库', '失船货舱'], rest: ['守夜人余烬', '无风礼拜堂'], boss: ['铸币王座']
};
export type Relic = {id: string, name: string, icon: string, desc: string, max: number};
export const relics: Relic[] = [
{id: 'power', name: '旧锚铁', icon: 'forge', desc: '每层提高 14% 武器伤害。', max: 4},
{id: 'haste', name: '急潮发条', icon: 'hourglass', desc: '每层提高 12% 普攻速度。', max: 4},
{id: 'reach', name: '长柄铆钉', icon: 'blades', desc: '每层增加 5 像素攻击距离。', max: 3},
{id: 'crit', name: '裂齿银币', icon: 'target', desc: '每层增加 8 个百分点暴击率。', max: 4},
{id: 'edge', name: '剔骨尖钉', icon: 'claw', desc: '每层提高 35 个百分点暴击倍率。', max: 3},
{id: 'speed', name: '走私者短靴', icon: 'boots', desc: '每层提高 9% 移动速度。', max: 3},
{id: 'push', name: '压舱石', icon: 'anchor', desc: '每层提高 22% 击退力度。', max: 3},
{id: 'dash', name: '回潮沙漏', icon: 'roll', desc: '每层缩短 0.12 秒翻滚冷却。', max: 3},
{id: 'fire', name: '不熄灯芯', icon: 'flame', desc: '命中点燃敌人 2 秒。重复命中刷新持续时间。', max: 3},
{id: 'bleed', name: '锯纹刃', icon: 'blood', desc: '每三次武器命中同一目标，追加一次流血伤害。', max: 3},
{id: 'echo', name: '亡者回响', icon: 'skull', desc: '暴击追加一次回响伤害，不会再次触发回响。', max: 2},
{id: 'leech', name: '鲜红圣餐', icon: 'heart', desc: '击杀时回复生命，每层 2 点。', max: 3},
{id: 'riposte', name: '燕尾披肩', icon: 'feather', desc: '翻滚后 2 秒内的下一次攻击，每层增伤 45%。', max: 2},
{id: 'last', name: '绝境誓印', icon: 'guard', desc: '生命低于 35% 时，每层增伤 30%。', max: 2},
{id: 'risk', name: '血铸契约', icon: 'coin', desc: '失去 12 点生命上限，守护者额外掉 2 币的概率增加 30 个百分点。', max: 2},
{id: 'heart', name: '船医护符', icon: 'health', desc: '增加 12 点生命上限，同时回复 18 点生命。', max: 3},
{id: 'salt', name: '猎火盐晶', icon: 'star', desc: '命中燃烧目标时，每层额外提高 18% 伤害。', max: 2}
];
export const achievements = [
['loss', '一贫如洗', '完成首次失败的远征。', 'skull'],
['insulator', '海盗币绝缘体', '初次获得海盗币前累计失败十次。', 'anchor'],
['first', '零掉落的终结', '拾起属于法棍的第一枚海盗币。', 'coin'],
['anger', '面包之怒', '单局击败 100 名敌人。战后的潮钟能引来援军。', 'flame'],
['untouched', '法棍不灭', '无伤击败最终守护者。', 'guard'],
['rich', '海盗币大亨', '历史累计获得 100 枚海盗币。', 'chest']
] as const;
export const stamps = [
['salt', '盐蚀古币', '在王座前拾取海盗币。'], ['pure', '无瑕印币', '无伤击败守护者。'],
['blood', '血纹海币', '携带血铸契约通关。'], ['tide', '黑潮王币', '在黑潮誓约下通关。']
] as const;
export const defaults = { music: .55, effects: .7, muted: false, shake: true, numbers: false, quality: 'high' };
export const clamp = (x: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, x));
export function rng(seed: number) {
  let n = seed>>>0;
  return () => {
    n = (Math.imul(1664525, n)+1013904223)>>>0;
    return n/4294967296;
  };
}
export function shuffle<T>(list: T[], random: () => number): T[] {
const a = [...list];
for (let i = a.length-1;i>0;i--) {
  const j = Math.floor(random()*(i+1));
  [a[i], a[j]] = [a[j], a[i]];
}
return a;
}
export function route(random: () => number): Room[] {
const pair = shuffle<Room>(['treasure', 'rest'], random);
const middle = shuffle<Room>(['battle', 'elite'], random);
const deep = shuffle<Room>(['battle', 'battle', 'elite'], random);
return ['battle', 'battle', pair[0], ...middle, pair[1], ...deep, 'boss'];
}
export function clock(seconds: number) {
  const s = Math.max(0, Math.floor(seconds));
  return String(Math.floor(s/60)).padStart(2, '0')+':'+String(s%60).padStart(2, '0');
}
