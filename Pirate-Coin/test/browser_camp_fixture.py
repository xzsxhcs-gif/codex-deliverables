#!/usr/bin/env python3
"""Exercise the camp UI with an explicitly artificial three-coin save.
Run against dist in an isolated browser context:
  python test/browser_camp_fixture.py --url http://localhost:8000/
Install Python Playwright and its Chromium first. --capture-dir is optional.
Combat uses ordinary mouse input. The test reads combat state for assertions;
only the browser's confirmed backup-import UI ever writes the fixture.
"""
from __future__ import annotations

import argparse
import base64
import json
import tempfile
import time
from pathlib import Path

from browser_playthrough import OBSERVATION, browser_options
from playwright.sync_api import sync_playwright

KEY = 'baguette-expedition.save'
FIXTURE = {
    'fixture': 'QA ONLY — camp regression, artificial first victory',
    'version': 1, 'coins': 3, 'total': 3, 'runs': 3, 'deaths': 2, 'wins': 1,
    'best': 321, 'seconds': 646, 'weapons': ['club'], 'weapon': 'club',
    'badges': ['loss', 'first'], 'book': ['salt'], 'last': 'fixture-first',
    'first': {'id': 'fixture-first', 'date': '2026-12-01T04:22:31Z', 'seconds': 321,
              'kills': 48, 'bossDamage': 12, 'amount': 3, 'weapon': 'club',
              'challenge': False, 'risk': False, 'deaths': 2, 'totalSeconds': 646},
}
EXPECTED = {'club': ('sweep', 'wheel', 1), 'twins': ('jab', 'cross', 4), 'saber': ('cleave', 'rush', 2)}
NAMES = {'club': '硬质法棍', 'twins': '双持蒜香面包', 'saber': '海盗弯刀'}

# Capture the Blob at the same anchor used by the browser's download handoff.
# Headless execution does not exercise an OS download or permissions dialog.
CAPTURE_DOWNLOAD = """() => {
  window.__campDownload = null;
  if (window.__campCaptureInstalled) return;
  window.__campCaptureInstalled = true;
  document.addEventListener('click', event => {
    const a = event.target.closest && event.target.closest('a[download]');
    if (!a) return;
    event.preventDefault();
    fetch(a.href).then(r => r.blob()).then(async blob => {
      const result = { name: a.download, type: blob.type, bytes: blob.size };
      if (blob.type === 'image/png') {
        const binary = new Uint8Array(await blob.arrayBuffer());
        result.signature = Array.from(binary.slice(0, 8));
        const art = new Image();
        art.src = URL.createObjectURL(blob);
        await art.decode();
        result.size = [art.naturalWidth, art.naturalHeight];
        URL.revokeObjectURL(art.src);
      } else result.data = JSON.parse(await blob.text());
      window.__campDownload = result;
    }).catch(e => window.__campDownload = {error:String(e)});
  }, true);
}"""


def until(read, timeout=8):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = read()
        if value:
            return value
        time.sleep(.025)
    raise AssertionError(f'timed out waiting for {read}')


def run_fixture(page, choose_file, reload_page, screenshot, output=None):
    report = {'fixture': FIXTURE['fixture'], 'weapons': {}, 'checks': []}
    def js(expression, arg=None):
        return page.evaluate(expression) if arg is None else page.evaluate(expression, arg)
    def field(selector):
        return js('s=>document.querySelector(s)?.textContent?.trim()', selector)
    def saved():
        return js('k=>JSON.parse(localStorage.getItem(k))', KEY)
    def panel(name):
        return until(lambda: field('#panelTitle') == name)
    def act(name, inside=True):
        click(('#panel ' if inside else '') + f'[data-act="{name}"]')
    def click(selector):
        js("s=>document.querySelector(s)?.scrollIntoView({block:'nearest'})", selector)
        page.locator(selector).first.click()
    def ready():
        until(lambda: js("()=>!!document.querySelector('[data-act=start]') && !document.querySelector('[data-act=start]').disabled && typeof __readExpeditionForTest==='function'"))
    def advance(n):
        if not js("n=>typeof __qaFrames==='function' && (__qaFrames(n),true)", n):
            time.sleep(n/60)
    def check(name):
        report['checks'].append(name)
    def capture(name):
        if output:
            output.mkdir(parents=True, exist_ok=True)
            screenshot(output / (name + '.png'))

    def play_weapon(weapon):
        act('start', False)
        until(lambda: js('()=>__readExpeditionForTest()!==null'))
        advance(8)
        cx,cy=js("""()=>{const r=document.querySelector('#arena').getBoundingClientRect();
                         return [r.x+.57*r.width,r.y+.66*r.height]}""")
        layout=js("""()=>{const r=document.querySelector('#arena').getBoundingClientRect();return [Math.round(r.width),Math.round(r.height),innerWidth,innerHeight]}""")
        page.mouse.move(cx,cy)
        observed=[]
        for button in ('left','right'):
            page.mouse.down(button=button)
            advance(3)
            page.mouse.up(button=button)
            state=js('()=>__readExpeditionForTest().p')
            swing=state['swing']
            assert swing, (weapon,button,state)
            observed.append((swing['move']['action'],len(swing['move']['beats'])))
            assert swing['strong'] is (button=='right')
            if button=='right':
                assert state['specialCd'] > 1.5
                capture('combat-'+weapon)
            advance(62)
        normal,special,special_beats=EXPECTED[weapon]
        assert observed == [(normal,1),(special,special_beats)], observed
        act('pause',False)
        panel('远征暂停')
        assert NAMES[weapon] in field('#panel .hero-item')
        before=js('()=>__readExpeditionForTest().time')
        advance(72)
        assert before==js('()=>__readExpeditionForTest().time')
        act('settings')
        panel('设置')
        assert js("()=>!document.querySelector('#panel [data-act=import]') && !document.querySelector('#panel [data-act=reset]')")
        act('back')
        panel('远征暂停')
        act('resume')
        until(lambda: js("()=>document.querySelector('#layer').hidden"))
        def clock_advanced():
            advance(6)
            return js('()=>__readExpeditionForTest().time') > before
        until(clock_advanced)
        act('pause',False)
        panel('远征暂停')
        act('quit')
        panel('撤回营地')
        act('abandon')
        until(lambda: js("()=>document.querySelector('#shell').dataset.screen==='menu'"))
        report['weapons'][weapon]={'normal':normal,'special':special,'special_beats':special_beats,'pause_resume':True,'canvas_css':layout}
    ready()
    assert saved() is None, 'test requires a new isolated browser context'
    act('settings',False)
    panel('设置')
    with tempfile.TemporaryDirectory() as td:
        fixture=Path(td)/'QA-FIXTURE-3-COINS.json'
        fixture.write_text(json.dumps(FIXTURE,ensure_ascii=False),encoding='utf-8')
        choose_file(fixture)
        panel('恢复备份')
        assert '3 枚' in field('#panel')
        act('cancel')
        panel('设置')
        assert field('#balance')=='0'
        choose_file(fixture)
        panel('恢复备份')
        act('replace')
        panel('设置')
        until(lambda: field('#balance')=='3')
    assert saved()['first']['id']=='fixture-first'
    check('file input, import preview, cancel and confirmed replace')
    for id,val in [('music','31'),('effects','82'),('quality','low')]:
        js("""a=>{const el=document.querySelector('[data-setting='+a[0]+']');
                 el.value=a[1];el.dispatchEvent(new Event('input',{bubbles:true}));}""",[id,val])
    for id in ['muted','shake','numbers']:
        click('[data-setting='+id+']')
    expected={'music':.31,'effects':.82,'muted':True,'shake':False,'numbers':True,'quality':'low'}
    assert saved()['settings']==expected
    assert field('#out-music')=='31%' and field('#out-effects')=='82%'
    js(CAPTURE_DOWNLOAD)
    act('export')
    backed=until(lambda: js('()=>window.__campDownload'))
    assert backed['name']=='pirate-coin-save.json' and backed['data']==saved()
    capture('camp-settings')
    check('music, effects, mute, shake, numbers, quality, export JSON bytes')
    act('back')
    play_weapon('club')
    for w,remaining in [('twins',2),('saber',0)]:
        act('armory',False)
        panel('军械与强化')
        click('[data-buy='+w+']')
        until(lambda: field('#balance')==str(remaining))
        assert field('[data-buy='+w+']')=='已装备'
        assert saved()['weapon']==w and saved()['total']==3
        if w=='saber':capture('camp-armory')
        act('back')
        play_weapon(w)
    act('armory',False)
    panel('军械与强化')
    click('[data-buy=twins]')
    assert saved()['weapon']=='twins' and saved()['coins']==0 and saved()['total']==3
    act('back')
    before_reload=saved()
    input_count=js("()=>typeof __qaInput==='function' ? __qaInput() : null")
    if input_count is not None:
        report['native_events_before_reload']=input_count
    reload_page()
    ready()
    assert saved()==before_reload
    act('armory',False)
    panel('军械与强化')
    assert field('[data-buy=twins]')=='已装备'
    assert field('[data-buy=saber]')=='装备'
    act('back')
    check('unlock cost 1+2, free re-equip, total=3 even at zero balance, reload both weapons and settings')
    act('journal',False)
    panel('航海日志')
    click('[data-tab=badges]')
    assert js("()=>Array.from(document.querySelectorAll('.logrow:not(.locked) b')).some(b=>b.textContent==='零掉落的终结')")
    click('[data-tab=coins]')
    assert js("()=>Array.from(document.querySelectorAll('.logrow:not(.locked) b')).some(b=>b.textContent==='盐蚀古币')")
    click('[data-tab=records]')
    act('memorial')
    panel('拾币纪念')
    until(lambda: js("()=>document.querySelector('#stamp img')?.naturalWidth===900"))
    assert js("()=>document.querySelector('#stamp img').naturalHeight") == 470
    if output:
        raw=js("()=>document.querySelector('#stamp img').src.split(',')[1]")
        (output/'fixture-memento.png').write_bytes(base64.b64decode(raw))
    capture('camp-memorial')
    js(CAPTURE_DOWNLOAD)
    act('png')
    image=until(lambda: js('()=>window.__campDownload'))
    assert image['name']=='pirate-coin-first.png' and image['signature']==[137,80,78,71,13,10,26,10]
    assert image['size']==[900,470] and image['type']=='image/png'
    report['png']=image
    act('back')
    panel('航海日志')
    act('back')
    check('achievements and coin book, memorial, download PNG bytes, signature and image decoder')
    act('settings',False)
    panel('设置')
    assert js("()=>document.querySelector('[data-setting=music]').value==='31' && document.querySelector('[data-setting=quality]').value==='low'")
    old=saved()
    act('reset')
    panel('重置存档')
    act('cancel')
    panel('设置')
    assert old==saved()
    act('reset')
    panel('重置存档')
    act('erase')
    panel('设置')
    reset=saved()
    assert reset['weapons']==['club'] and reset['first'] is None and reset['coins']==0 and reset['total']==0
    assert reset['wins']==0 and reset['runs']==0 and reset['settings']['shake']
    reload_page()
    ready()
    assert saved()==reset
    check('cancel reset keeps every field, confirm resets, clean state survives refresh')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',required=True)
    parser.add_argument('--chromium')
    parser.add_argument('--capture-dir',type=Path)
    args=parser.parse_args()
    with sync_playwright() as p:
        browser=p.chromium.launch(**browser_options(args.chromium))
        ctx=browser.new_context(viewport={'width':1280,'height':760},accept_downloads=True)
        page=ctx.new_page()
        def observe(route):
            r=route.fetch()
            route.fulfill(response=r,body=r.body()+b'\n'+OBSERVATION.encode())
        page.route('**/js/main.js',observe)
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        def select_file(path):
            with page.expect_file_chooser() as waiter:
                page.locator('#panel [data-act=import]').click()
            waiter.value.set_files(path)
        page.goto(args.url)
        result=run_fixture(page,select_file,lambda:page.reload(),lambda path:page.screenshot(path=path),args.capture_dir)
        assert not errors,errors
        print(json.dumps(result,ensure_ascii=False,indent=2))
        ctx.close()
        browser.close()
