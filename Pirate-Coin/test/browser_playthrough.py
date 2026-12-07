#!/usr/bin/env python3
"""Play the production build with actual desktop or browser touch input.

Usage: python -m pip install playwright && python -m playwright install chromium
       python test/browser_playthrough.py --url http://localhost:8000/ --mode both

Serve the contents of dist at the supplied root or subdirectory. One test-only
reader is appended to the entry module in transit; it returns plain copies of
the same world rendered on the canvas. The pilot only writes keyboard, mouse
and touchscreen events. Each acceptance run starts in a fresh browser context.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Page, sync_playwright


OBSERVATION = """
// Browser test only; this extra source is never in the shipped entry module.
globalThis.__readTitleAudioForTest = () => ({
  created: Boolean(audio.ctx),
  state: audio.ctx?.state ?? null,
  activated: navigator.userActivation?.hasBeenActive ?? null
});
globalThis.__readExpeditionForTest = () => {
  if (!game) return null;
  const p = game.p;
  return JSON.parse(JSON.stringify({
    mode:game.mode, kind:game.kind, room:game.roomIndex, clear:game.clear,
    interaction:game.interaction, coin:game.coinPos, cine:game.cine,
    time:game.time, kills:game.kills, bossDamage:game.bossDamage, offer:game.offer,
    roomCount:game.rooms.length, audioState:audio.ctx?.state || 'locked',
    p, enemies:game.enemies, shots:game.shots, blocks:game.obstacles
  }));
};
"""
START = '[data-act="start"]'
UPGRADES = '[data-up]'
ARENA = '#arena'


def length(x: float, y: float) -> float:
    return math.hypot(x, y)


def unit(x: float, y: float) -> tuple[float, float]:
    d = length(x, y)
    return (x / d, y / d) if d > 0.001 else (0.0, 0.0)


@dataclass(frozen=True)
class Move:
    x: float = 0
    y: float = 0
    aim: tuple[float, float] | None = None
    action: str | None = None


class Controls:
    """Held WASD + mouse or a true CDP multi-contact touch gesture."""
    def __init__(self, page: Page, mobile: bool):
        self.page = page
        self.mobile = mobile
        self.cdp = page.context.new_cdp_session(page) if mobile else None
        self.keys: set[str] = set()
        self.mouse_down = False
        self.fingers: tuple[str, ...] = ()
        self.boxes: dict[str, dict] = {}

    def layout(self) -> None:
        selectors = [ARENA, '#stick', '#atk', '#spec', '#dodge', '#use']
        boxes = self.page.evaluate("""sels => Object.fromEntries(sels.map(k => {
          const e=document.querySelector(k);
          if (!e) return [k,null];
          const r=e.getBoundingClientRect();
          return [k,{x:r.x,y:r.y,w:r.width,h:r.height}];
        }))""", selectors)
        self.boxes = {s: r for s, r in boxes.items() if r and r['w'] and r['h']}
        for s in (selectors if self.mobile else [ARENA]):
            if s not in self.boxes:
                raise AssertionError(f'Visible gameplay control missing: {s}. Got {self.boxes}')

    def center(self, selector: str) -> tuple[float, float]:
        b = self.boxes[selector]
        return b['x'] + b['w']/2, b['y'] + b['h']/2

    def touch(self, event: str, points: list[tuple[int, float, float]]) -> None:
        self.cdp.send('Input.dispatchTouchEvent', {'type': event, 'touchPoints': [
            {'id': i, 'x': x, 'y': y, 'radiusX': 4, 'radiusY': 4, 'force': .8}
            for i, x, y in points
        ]})

    def release(self) -> None:
        for key in sorted(self.keys):
            self.page.keyboard.up(key)
        self.keys.clear()
        if self.mouse_down:
            self.page.mouse.up()
            self.mouse_down = False
        if self.fingers:
            self.touch('touchEnd', [])
            self.fingers = ()

    def tap(self, selector: str) -> None:
        self.release()
        loc = self.page.locator(selector).first
        if self.mobile:
            loc.tap(force=True, timeout=1200)
        else:
            loc.click(force=True, timeout=1200)

    def step(self, move: Move) -> None:
        if not self.boxes:
            self.layout()
        moving = length(move.x, move.y) > .15
        if self.mobile:
            fingers = (('#stick',) if moving else ()) + (('#atk',) if move.aim else ())
            extra = {'special':'#spec', 'dodge':'#dodge', 'use':'#use'}.get(move.action)
            if extra:
                fingers += (extra,)
            if fingers != self.fingers:
                if self.fingers:
                    self.touch('touchEnd', [])
                self.fingers = fingers
                if fingers:
                    self.touch('touchStart', [(i+1, *self.center(sel)) for i, sel in enumerate(fingers)])
            if moving:
                cx, cy = self.center('#stick')
                radius = self.boxes['#stick']['w'] * .41
                vx, vy = unit(move.x, move.y)
                self.touch('touchMove', [(1,cx+vx*radius,cy+vy*radius)] + [
                    (i+1, *self.center(sel)) for i,sel in list(enumerate(fingers))[1:]
                ])
            return

        desired = set()
        if moving:
            # Eight-direction keyboard discretization.
            if move.x > .36: desired.add('d')
            if move.x < -.36: desired.add('a')
            if move.y > .36: desired.add('s')
            if move.y < -.36: desired.add('w')
        for key in sorted(self.keys - desired): self.page.keyboard.up(key)
        for key in sorted(desired - self.keys): self.page.keyboard.down(key)
        self.keys = desired
        if move.aim:
            box = self.boxes[ARENA]
            ax, ay = move.aim
            self.page.mouse.move(box['x']+box['w']*ax/480, box['y']+box['h']*ay/270)
        if bool(move.aim) != self.mouse_down:
            if move.aim: self.page.mouse.down()
            else: self.page.mouse.up()
            self.mouse_down = bool(move.aim)
        if move.action == 'special':
            self.page.mouse.down(button='right')
            self.page.mouse.up(button='right')
        elif move.action == 'dodge':
            self.page.keyboard.press('Space')
        elif move.action == 'use':
            self.page.keyboard.press('e')


def navigate(s: dict, target: tuple[float, float], desired: float = 3) -> tuple[float, float]:
    """A direct steering command, detouring if a solid object blocks the line."""
    p = s['p']; tx, ty = target
    vx, vy = unit(tx-p['x'], ty-p['y'])
    if length(tx-p['x'], ty-p['y']) < desired:
        return 0, 0
    for b in s.get('blocks', []):
        bx, by = b['x']-p['x'], b['y']-p['y']
        along, side = bx*vx + by*vy, bx*vy - by*vx
        radius = b['r']+10
        if -1 < along < radius+13 and abs(side) < radius:
            # A fixed choice at exact center keeps approach deterministic.
            sign = 1 if side >= 0 else -1
            return unit(vx*.25 - vy*sign, vy*.25 + vx*sign)
    return vx, vy


class Pilot:
    """Use spacing, sidesteps and enemy tells to pilot the starting weapon."""
    def __init__(self):
        self.next_use = 0.0
        self.next_special = 0.0
        self.next_dodge = 0.0
        self.next_coin_use = 0.0

    def direct(self, s: dict) -> Move:
        p = s['p']; x,y = p['x'], p['y']; now = s['time']
        if s['mode'] == 'coin':
            coin = s.get('coin') or {'x':240,'y':135}
            vx,vy = navigate(s,(coin['x'],coin['y']))
            # The time for the victory tableau is counted separately by the game.
            cine=s.get('cine',0)
            use = length(coin['x']-x, coin['y']-y)<22 and cine>=max(2.8,self.next_coin_use)
            if use: self.next_coin_use=cine+.35
            return Move(vx,vy,None,'use' if use else None)
        if s['clear'] or (not s.get('enemies') and s['kind'] in ('treasure','rest')):
            tx,ty = (240,48) if s['clear'] else (240,139)
            dist = length(tx-x,ty-y)
            vx,vy = navigate(s,(tx,ty),8)
            use = dist<29 and now>=self.next_use
            if use: self.next_use = now+.25
            return Move(vx,vy,None,'use' if use else None)
        es = [e for e in s.get('enemies', []) if e.get('hp',0)>0]
        if not es:
            return Move()
        target = min(es, key=lambda e:length(e['x']-x,e['y']-y) - (2 if e['kind']=='gunner' else 0))
        ex,ey = target['x'],target['y']; r=target.get('r',9)
        dist=length(ex-x,ey-y); aim=(ex,ey)
        vx,vy=unit(ex-x,ey-y); orbit = 1 if int(now//9)%2==0 else -1
        attack_range = 36+r
        if dist > attack_range+6:
            mx,my = navigate(s,aim)
        elif dist < attack_range-8:
            mx,my=unit(-vx*.8 - vy*orbit, -vy*.8+vx*orbit)
        else:
            mx,my=-vy*orbit,vx*orbit

        # Read current, visible telegraphs. Score alternative short steps against
        # walls, solid props, nearby threats, and the projected projectile path.
        danger = 0.0
        for e in es:
            state,pattern=e.get('state'),e.get('pattern')
            near=length(e['x']-x,e['y']-y)
            if state=='wind' and e.get('timer',1)<.58 and pattern=='slam':
                if near<(80 if e['kind']=='boss' else 42):
                    mx,my=unit(x-e['x'],y-e['y'])
            if state=='wind' and e.get('timer',1)<.31:
                if near<(75 if e['kind']=='boss' else 37):
                    danger=max(danger,.8 if pattern in ('slam','swing') else .56)
            if state=='charge' and near<50:
                danger=max(danger,.74)
        shots=s.get('shots') or []
        for sh in shots:
            vx_sh,vy_sh=sh.get('vx',0),sh.get('vy',0)
            sep_x,sep_y=x-sh['x'],y-sh['y']
            v2=vx_sh*vx_sh+vy_sh*vy_sh
            t=(sep_x*vx_sh+sep_y*vy_sh)/max(1,v2)
            if -.02<t<.42 and length(sep_x-t*vx_sh,sep_y-t*vy_sh)<11:
                danger=max(danger,.86)
        def score(a: float) -> float:
            ux,uy = math.cos(a),math.sin(a)
            fx,fy=x+ux*17,y+uy*17
            sc=mx*ux+my*uy
            sc-=max(0,33-fx,fx-447,48-fy,fy-233)*.13
            for b in s.get('blocks',[]):
                sc-=max(0,b['r']+10-length(fx-b['x'],fy-b['y']))*.16
            for e in es:
                gap=length(fx-e['x'],fy-e['y'])-e.get('r',8)
                sc-=max(0,16-gap)*.18
            for sh in shots:
                # Never run into a crossing projectile in the next three tenths.
                near=min(length(fx-sh['x']-sh['vx']*t,fy-sh['y']-sh['vy']*t) for t in (0,.1,.2,.3))
                sc-=max(0,13-near)*.28
            return sc
        angle=max([math.pi*i/8 for i in range(16)],key=score)
        action=None
        if danger>.40 and p.get('dashCd',1)<=.02 and now>=self.next_dodge:
            action='dodge'; self.next_dodge=now+.45
        elif dist < 52+r and p.get('specialCd',0)<=.02 and now>=self.next_special:
            action='special'; self.next_special=now+.40
        return Move(math.cos(angle),math.sin(angle),aim,action)


def observe(page: Page) -> dict | None:
    return page.evaluate('() => globalThis.__readExpeditionForTest?.() ?? null')


def fixture(page: Page) -> None:
    page.add_init_script("""
      const pointers = new Set();
      const counts = {touchDown:0,mouseDown:0,keyDown:0,maxTouches:0};
      globalThis.__readInputEvidence = () => ({...counts});
      addEventListener('pointerdown',e=>{
        if (!e.isTrusted) return;
        if (e.pointerType === 'touch') {
          counts.touchDown++; pointers.add(e.pointerId);
          counts.maxTouches=Math.max(counts.maxTouches,pointers.size);
        } else if (e.pointerType === 'mouse') { counts.mouseDown++; }
      },true);
      for (const name of ['pointerup','pointercancel']) {
        addEventListener(name,e=>pointers.delete(e.pointerId),true);
      }
      addEventListener('keydown',e=>{if (e.isTrusted) counts.keyDown++;},true);
    """)
    def append_observer(route):
        response=route.fetch()
        if not response.ok:
            raise RuntimeError(f'Entry module returned {response.status}')
        route.fulfill(response=response, body=response.text()+'\n'+OBSERVATION)
    page.route('**/js/main.js*',append_observer)


def browser_options(executable: str | None) -> dict[str,Any]:
    options: dict[str,Any]={'headless':True,'args':['--disable-dev-shm-usage']}
    if executable:
        options['executable_path']=executable
    return options


def advance(page: Page, millis: int, realtime: bool):
    if realtime: page.wait_for_timeout(millis)
    else: page.clock.run_for(millis)


def choose_upgrade(page: Page) -> str:
    options=page.locator(UPGRADES)
    ids=options.evaluate_all("""els=>els.map(e=>e.dataset.up)""")
    if not ids: raise AssertionError('Upgrade state has no visible choices')
    priority = ['leech','power','heart','fire','haste','bleed','reach','crit','salt','speed','push']
    return min(ids,key=lambda k:priority.index(k) if k in priority else 100)


def run_mode(browser: Browser, url: str, mobile: bool, args) -> dict:
    started=time.monotonic()
    context=browser.new_context(viewport={'width':844 if mobile else 1280,'height':390 if mobile else 760},
                               device_scale_factor=2 if mobile else 1, is_mobile=mobile,
                               has_touch=mobile, locale='zh-CN',
                               user_agent=('Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 '
                                           '(KHTML, like Gecko) Chrome/132.0.0.0 Mobile Safari/537.36') if mobile else None)
    report={'mode':'touch' if mobile else 'desktop','attempts':[], 'console_errors':[], 'failed_requests':[]}
    page=context.new_page()
    page.on('pageerror',lambda error: report['console_errors'].append(str(error)))
    page.on('console',lambda message: report['console_errors'].append(message.text) if message.type=='error' else None)
    page.on('requestfailed',lambda req: report['failed_requests'].append({'url':req.url,'error':req.failure}))
    try:
        page.set_default_timeout(2800)
        fixture(page)
        if not args.realtime:
            initial=datetime.now(timezone.utc)
            page.clock.install(time=initial)
            page.clock.pause_at(initial+timedelta(seconds=2))
        page.goto(url,wait_until='load')
        controls=Controls(page,mobile)
        for attempt in range(1,args.attempts+1):
            controls.boxes.clear()
            advance(page,320,args.realtime)
            page.locator(START).wait_for(state='visible',timeout=7000)
            controls.tap(START)
            pilot=Pilot()
            run={'rooms':[],'upgrades':[],'outcome':'running'}
            report['attempts'].append(run)
            last_room=None; prev_mode=None
            idle_seconds=0
            ticks=0
            while ticks < args.limit:
                advance(page,args.step,args.realtime);ticks+=1
                s=observe(page)
                if not s:
                    idle_seconds+=args.step
                    if idle_seconds>4000:
                        raise AssertionError('No observable expedition after using the start button')
                    continue
                mode=s['mode']
                if (s['room'],s['kind']) != last_room:
                    last_room=(s['room'],s['kind'])
                    run['rooms'].append({'index':s['room'],'type':s['kind'],'time':round(s['time'],1),'hp':s['p']['hp']})
                    if args.verbose:
                        print(report['mode'],attempt,'enter',run['rooms'][-1],flush=True)
                if mode in ('dead','won'):
                    controls.release()
                    run.update(outcome=mode,time=round(s['time'],1),hp=round(s['p']['hp'],1),kills=s['kills'],boss_damage=s.get('bossDamage'))
                    break
                if mode == 'upgrade':
                    # The overlay presents three current IDs and pauses the simulation.
                    controls.release()
                    current=observe(page)
                    if current['mode']!='upgrade':
                        continue
                    selected=choose_upgrade(page)
                    controls.tap(f'[data-up="{selected}"]')
                    for _ in range(20):
                        after = observe(page)
                        if after['mode'] != 'upgrade' or after['offer'] != current['offer']:
                            break
                        advance(page, 16, args.realtime)
                    else:
                        raise AssertionError('Relic selection did not advance the game')
                    run['upgrades'].append(selected)
                elif mode in ('fight','coin'):
                    if mode == 'coin' and prev_mode != 'coin':
                        run['saw_coin_ceremony']=True
                    controls.step(pilot.direct(s))
                else:
                    raise AssertionError(f'Unhandled game state {mode}')
                prev_mode=mode
            else:
                raise AssertionError(f'Expedition did not finish within {args.limit*args.step/1000:.1f} presented seconds')
            if run['outcome']=='won':
                break
            page.reload(wait_until='load')
        if run['outcome']!='won':
            raise AssertionError('No victory during the configured attempts')
        advance(page,500,args.realtime)
        report['result_text']=page.locator('body').inner_text()
        report['input_evidence']=page.evaluate('()=>__readInputEvidence()')
        if mobile and report['input_evidence']['maxTouches']<2:
            raise AssertionError('No simultaneous trusted touch contacts reached the game window')
        if not mobile and min(report['input_evidence']['keyDown'],report['input_evidence']['mouseDown'])<1:
            raise AssertionError('Desktop run did not deliver trusted keyboard and mouse input')
        report['viewport']=page.evaluate('()=>({width:innerWidth,height:innerHeight,dpr:devicePixelRatio})')
        report['browser']=browser.version
        controls.tap('[data-act="memorial"]')
        receipt_image=page.locator('#stamp img')
        receipt_image.wait_for(state='visible')
        report['memorial_png']=receipt_image.evaluate('''async img=>{
            await img.decode();
            return {width:img.naturalWidth,height:img.naturalHeight,png:img.src.startsWith("data:image/png;base64,")};
        }''')
        if not report['memorial_png']['png'] or not report['memorial_png']['width']:
            raise AssertionError('First-coin memorial did not generate a decodable PNG')
        save_key='baguette-expedition.save'
        save_before=page.evaluate('key=>JSON.parse(localStorage.getItem(key))', save_key)
        report['save_before_reload']=save_before
        if not save_before or not save_before.get('first') or 'first' not in save_before.get('badges',[]):
            raise AssertionError('Victory did not persist the first-coin receipt and achievement')
        if save_before['coins']<1 or save_before['total']<1 or save_before['wins']!=1:
            raise AssertionError('Unexpected first-victory balance, historical total or number of victories')
        if not run.get('saw_coin_ceremony'):
            raise AssertionError('First-coin scene was not observed')
        page.reload(wait_until='load')
        advance(page,360,args.realtime)
        page.locator(START).wait_for(state='visible')
        report['save_after_reload']=page.evaluate('key=>JSON.parse(localStorage.getItem(key))',save_key)
        if report['save_before_reload']!=report['save_after_reload']:
            raise AssertionError('Local save changed after reloading the completed expedition')
        if report['console_errors'] or report['failed_requests']:
            raise AssertionError('Browser reported asset/console failures')
        report['ok']=True
    except Exception as exc:
        report['ok']=False
        report['failure']=str(exc)
        try:
            report['last_observation']=observe(page)
            report['last_text']=page.locator('body').inner_text(timeout=1000)
        except Exception:
            pass
    finally:
        report['wall_seconds']=round(time.monotonic()-started,1)
        context.close()
    return report


def main() -> int:
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--url',required=True,help='URL serving production dist, including trailing slash')
    cli.add_argument('--mode',choices=['both','desktop','touch'],default='both')
    cli.add_argument('--chromium',help='Chromium executable (defaults to Playwright-managed Chromium)')
    cli.add_argument('--cdp',help='Connect to an explicitly supplied isolated Chromium CDP endpoint')
    cli.add_argument('--step',type=int,default=128,help='Presented time between pilot decisions, milliseconds')
    cli.add_argument('--limit',type=int,default=6500,help='Maximum decisions per run')
    cli.add_argument('--attempts',type=int,default=2)
    cli.add_argument('--realtime',action='store_true',help='Use the actual browser clock')
    cli.add_argument('--report',type=Path,help='Save full JSON observations')
    cli.add_argument('--verbose',action='store_true')
    args=cli.parse_args()
    with sync_playwright() as p:
        executable=args.chromium
        if not executable and not Path(p.chromium.executable_path).exists():
            executable=shutil.which('chromium') or shutil.which('google-chrome')
        browser=p.chromium.connect_over_cdp(args.cdp) if args.cdp else p.chromium.launch(**browser_options(executable))
        try:
            modes=([False,True] if args.mode=='both' else [args.mode=='touch'])
            results=[run_mode(browser,args.url,mobile,args) for mobile in modes]
        finally:
            browser.close()
    full=json.dumps(results,ensure_ascii=False,indent=2)
    if args.report:
        args.report.write_text(full+'\n',encoding='utf-8')
    print(full if not args.report else json.dumps([
        {k:v for k,v in result.items() if k in ('mode','attempts','ok','failure','wall_seconds','console_errors','failed_requests')}
        for result in results],ensure_ascii=False,indent=2))
    return 0 if all(result['ok'] for result in results) else 1


if __name__=='__main__':
    sys.exit(main())
