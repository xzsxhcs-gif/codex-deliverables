import {achievements, clock, relics, stamps, weapons} from '../core/data.ts';
import type {Saved} from '../core/save.ts';
import type {Game} from '../core/game.ts';
import type {Bank} from '../assets/bank.ts';
export class Panels {
  b: Bank;
  constructor(bank: Bank) {
    this.b = bank;
  }
  icon(key: string) {
    const v = this.b.path(key);
    return v ? '<img alt="" src="'+v+'">': '';
  }
  head(icon: string, title: string, back = true) {
    return '<div class="panel-head"><div>'+this.icon('ui.'+icon)+'<h2 id="panelTitle">'+title+'</h2></div>'+(back ? '<button class="closebtn" data-act="back" title="返回" aria-label="返回">×</button>': '')+'</div>';
  }
  action(id: string, label: string, primary = false) {
    return '<button data-act="'+id+'" class="action '+(primary ? 'primary': '')+'">'+label+'</button>';
  }
  row(id: string, icon: string, name: string, desc: string, label: string, disabled = false) {
    return '<div class="listrow">'+this.icon(icon)+'<div class="desc"><b>'+name+'</b><small>'+desc+'</small></div><button class="row-action" data-buy="'+id+'" '+(disabled ? 'disabled': '')+'>'+label+'</button></div>';
  }
  armory(s: Saved) {
    let html = this.head('forge', '军械与强化')+'<div class="sectionname">随身武器</div>';
    for (const [id, w] of Object.entries(weapons)) {
      const own = s.weapons.some(q => q === id), eq = s.weapon === id;
      html += this.row(id, id, w.name, w.style+' · '+w.special, eq ? '已装备': own ? '装备': w.cost+' 币解锁', eq || (!own && s.coins<w.cost));
    }
    html += '<div class="sectionname">港口工坊</div>';
    html += this.row('vital', 'ui.health', '船医给养', '每阶增加 5 点初始生命，上限三阶。', s.vital >= 3 ? '已满阶': (s.vital+2)+' 币 · '+s.vital+'/3', s.vital >= 3 || s.coins<s.vital+2);
    html += this.row('cloak', 'ui.feather', '青铜守夜披风', '改变法棍铠甲与披风的色调。', s.cloak ? (s.wearCloak ? '换回暗红': '穿戴'): '2 币解锁', !s.cloak && s.coins<2);
    html += this.row('vow', 'ui.anchor', '黑潮誓约', '增派水手、强化守卫；通关另得 2 枚海盗币。', s.vow ? (s.challenge ? '解除誓约': '立下誓约'): '3 币解锁', !s.vow && s.coins<3);
    return html;
  }
  journal(s: Saved, tab: string) {
    let h = this.head('book', '航海日志')+'<div class="tabs">'+[['records', '远征记录'], ['badges', '成就'], ['coins', '海盗币图鉴']].map(([id, t]) => '<button class="tab '+(tab === id ? 'on': '')+'" data-tab="'+id+'">'+t+'</button>').join('')+'</div>';
    if (tab === 'records') {
      h += stats([['远征次数', s.runs], ['阵亡', s.deaths], ['通关', s.wins], ['最快通关', s.best ? clock(s.best): '—'], ['可用海盗币', s.coins], ['历史累计', s.total]]);
      h += '<h3 class="sectionname">第一枚海盗币</h3><p class="prose">'+(s.first ? '盐风里终于响起了第一声清脆的钱币声。': '无论推开多少扇宝库之门，法棍的口袋始终空空如也。最后一枚线索指向铸币王座。')+'</p>';
      if (s.first) h += this.action('memorial', '查看拾币纪念', true);
    } else if (tab === 'badges') {
      for (const [id, name, desc, icon] of achievements) h += this.log('ui.'+icon, name, desc, s.badges.includes(id));
    }
    else {
      for (const [id, name, desc] of stamps) h += this.log(id === 'salt' ? 'firstCoin': 'ui.coin', name, desc, s.book.includes(id));
    }
    return h;
  }
  log(icon: string, name: string, desc: string, done: boolean) {
    return '<div class="logrow '+(done ? '': 'locked')+'">'+this.icon(icon)+'<div class="desc"><b>'+name+'</b><small>'+desc+'</small></div><span class="end">'+(done ? '已记载': '未发现')+'</span></div>';
  }
  settings(s: Saved, active: boolean) {
    const v = s.settings;
    let h = this.head('gear', '设置');
    for (const [id, label, n] of [['music', '音乐音量', v.music], ['effects', '音效音量', v.effects]] as const) {
      h += '<label class="settingrow">'+label+' <output id="out-'+id+'">'+Math.round(n*100)+'%</output><input type="range" min="0" max="100" value="'+Math.round(n*100)+'" data-setting="'+id+'"></label>';
    }
    for (const [id, label] of [['muted', '静音'], ['shake', '屏幕震动'], ['numbers', '伤害数字']] as const) h += '<label class="settingrow">'+label+'<input type="checkbox" data-setting="'+id+'" '+(v[id] ? 'checked': '')+'></label>';
    h += '<label class="settingrow">特效画质<select data-setting="quality"><option value="high" '+(v.quality === 'high' ? 'selected': '')+'>精细</option><option value="low" '+(v.quality === 'low' ? 'selected': '')+'>节能</option></select></label>';
    h += '<h3 class="sectionname">本地存档</h3><div class="actions">'+this.action('export', '导出备份')+(active ? '': this.action('import', '导入备份')+this.action('reset', '重置存档'))+'</div>';
    if (active) h += '<p class="muted">回到营地可导入或重置存档。</p>';
    return h+'<div class="feedback" role="status" id="settingsMessage"></div>';
  }
  controls() {
    return '<p class="prose"><b>键鼠</b>　WASD 移动，鼠标瞄准。按住左键普攻，右键使用绝技，空格翻滚，E 交互，Esc 暂停。</p><p class="prose"><b>触屏</b>　左摇杆移动，右侧按住攻击会瞄准最近的敌人。翻滚期间可以穿过攻击。靠近北门、宝箱或海盗币时点「交互」。</p>';
  }
  pause(g: Game) {
    return this.head('anchor', '远征暂停', false)+'<div class="hero-item">'+this.icon(g.weapon)+'<div class="desc"><b>'+weapons[g.weapon].name+'</b><small>'+weapons[g.weapon].style+' · '+weapons[g.weapon].special+'</small></div></div>'+this.controls()+'<div class="actions">'+this.action('resume', '继续远征', true)+this.action('build', '本局强化')+this.action('settings', '设置')+this.action('quit', '撤回营地')+'</div>';
  }
  loadout(g: Game) {
    let h = this.head('book', '本局强化');
    const items = relics.filter(r => g.rank(r.id));
    if (!items.length) h += '<p class="prose">击败水手可获得经验。升级时从三件遗物中取一件。</p>';
    for (const r of items) h += this.log('ui.'+r.icon, r.name+' '+g.rank(r.id)+'/'+r.max, r.desc, true);
    return h;
  }
  upgrades(g: Game) {
    return this.head('star', '选择一件遗物', false)+'<p class="prose">达到 '+g.level+' 级。带走一件遗物，继续远征。</p><div class="upgrade-list">'+g.offer.map((id, i) => {
      const r = relics.find(x => x.id === id)!;
      return '<button class="relic" data-up="'+id+'">'+this.icon('ui.'+r.icon)+'<b>'+r.name+'</b><small>'+r.desc+'</small><kbd>'+(i+1)+'</kbd></button>';
    }).join('')+'</div>';
  }
  confirm(name: string, msg: string, action: string, label: string) {
    return this.head('skull', name, false)+'<p class="prose">'+msg+'</p><div class="actions">'+this.action('cancel', '返回', true)+this.action(action, label)+'</div>';
  }
  result(g: Game, win: boolean, first: boolean) {
    let h = this.head(win ? 'coin': 'skull', win ? (first ? '零掉落的终结': '远征凯旋'): '远征失利', false);
    if (win) h += '<div class="hero-item">'+this.icon('firstCoin')+'<p class="prose">'+(first ? '历经无数次失败，法棍终于拥有了属于自己的第一枚海盗币。': '守护者的印记已拓入日志，锈门后仍有新的航路。')+'</p></div>';
    else h += '<p class="prose">潮水收回了甲板上的脚印。营地的火还亮着。</p>';
    h += stats([['抵达房间', (g.roomIndex+1)+' / '+g.rooms.length], ['击败敌人', g.kills], ['远征用时', clock(g.time)], ['所得海盗币', win?g.reward?.amount??0: 0]]);
    return h+'<div class="actions">'+(first && win ? this.action('memorial', '查看拾币纪念', true): '')+this.action('again', '再次远征', !first || !win)+this.action('camp', '返回营地')+'</div>';
  }
}
export function stats(rows: (string|number)[][]) {
  return '<div class="statline">'+rows.map(([k, v]) => '<span><b>'+v+'</b>'+k+'</span>').join('')+'</div>';
}
