import type {Memento} from '../core/save.ts';
import {clock, weapons} from '../core/data.ts';
import type {Bank} from '../assets/bank.ts';
export function memento(m: Memento, b: Bank) {
  const c = document.createElement('canvas');
  c.width = 900;
  c.height = 470;
  const x = c.getContext('2d')!;
  x.imageSmoothingEnabled = false;
  x.fillStyle = '#20231e';
  x.fillRect(0, 0, 900, 470);
  const cover = b.images['ui.cover'];
  if (cover) {
    x.globalAlpha = .19;
    x.drawImage(cover, 0, 0, 900, 505);
    x.globalAlpha = 1;
  }
  x.fillStyle = '#171a16ab';
  x.fillRect(12, 12, 876, 446);
  x.strokeStyle = '#a78a58';
  x.strokeRect(16.5, 16.5, 867, 437);
  x.strokeStyle = '#665940';
  x.strokeRect(22.5, 22.5, 855, 425);
  for (const [cx, cy] of [[24, 24], [876, 24], [24, 446], [876, 446]]) {
    x.save();
    x.translate(cx, cy);
    x.rotate(Math.PI/4);
    x.fillStyle = '#c5a570';
    x.fillRect(-3, -3, 6, 6);
    x.restore();
  }
  x.textAlign = 'center';
  x.fillStyle = '#c4a777';
  x.font = '16px TideSerif,serif';
  x.fillText('海 盗 币   ·   法 棍 的 远 征', 450, 64);
  b.draw(x, 'firstCoin', 450, 133, 'idle', 0, false, 1.1);
  x.font = '700 42px TideSerif,serif';
  x.fillStyle = '#ead4a5';
  x.fillText('零掉落的终结', 450, 235);
  x.font = '19px TideSerif,serif';
  x.fillStyle = '#d9caad';
  x.fillText('历经无数次失败，法棍终于拥有了属于自己的第一枚海盗币。', 450, 280);
  x.strokeStyle = '#786747';
  x.beginPath();
  x.moveTo(90, 305);
  x.lineTo(810, 305);
  x.stroke();
  const when = new Date(m.date).toLocaleDateString('zh-CN', {year: 'numeric', month: '2-digit', day: '2-digit'});
  const entries = [['获得日期', when], ['本次用时', clock(m.seconds)], ['此前阵亡', String(m.deaths)+' 次'], ['随身武器', weapons[m.weapon].name]];
  entries.forEach(([k, v], i) => {
    const px = 154+i*198;
    x.font = '15px TideSans,sans-serif';
    x.fillStyle = '#b5a78e';
    x.fillText(k, px, 347);
    x.font = 'bold 22px TideSerif,serif';
    x.fillStyle = '#e2c99b';
    x.fillText(v, px, 383);
  });
  x.font = '13px Georgia,serif';
  x.fillStyle = '#b69d74';
  x.fillText('PIRATE COIN  ·  THE BAGUETTE EXPEDITION', 450, 425);
  return c;
}
export function download(blob: Blob, name: string) {
  const href = URL.createObjectURL(blob), a = document.createElement('a');
  a.href = href;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(href), 10000);
}
