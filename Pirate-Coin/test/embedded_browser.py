#!/usr/bin/env python3
"""Run native keyboard/mouse, multi-touch and Web Audio against the production build.

This alternative works on Linux with 3D Slicer, its QtWebEngine, PythonQt, an
offscreen Qt 5 plugin, websockets >=15, and the Python Playwright package.
The ordinary Chromium test in browser_playthrough.py is simpler on a PC.

A private test origin receives the actual dist/ files at /expedition/. All
game state is owned by the application. Tests read a projection, step the
presentation clock, send native Qt events and reload the document. The test
origin is intercepted internally. It never resolves to an external server.
"""
import argparse, base64, json, mimetypes, os, pathlib, queue, socket, statistics, subprocess, sys, tempfile, threading, time, urllib.parse, urllib.request
from contextlib import suppress
from websockets.sync.client import connect
ROOT = pathlib.Path(__file__).resolve().parents[1]
from browser_playthrough import Controls, Pilot, OBSERVATION, choose_upgrade
DIST = ROOT / 'dist'
NATIVE_CLOCK = """
(() => {
  const callbacks=new Map(); let id=0, t=performance.now();
  Object.defineProperty(performance,'now',{value:()=>t});
  window.requestAnimationFrame=fn=>{ callbacks.set(++id,fn);return id; };
  window.cancelAnimationFrame=n=>callbacks.delete(n);
  window.__qaFrames=n=>{for(let i=0;i<n;i++){t+=1000/60;
      const queue=Array.from(callbacks.values());callbacks.clear();for(const fn of queue)fn(t);
  }return callbacks.size};
  const pressed = new Set(),tele={touch:0,mouse:0,keys:0,maxTouches:0};
  addEventListener('pointerdown',e=>{if(e.isTrusted){if(e.pointerType==='touch'){tele.touch++;pressed.add(e.pointerId);tele.maxTouches=Math.max(tele.maxTouches,pressed.size)}else if(e.pointerType==='mouse'){tele.mouse++}}},true);
  addEventListener('pointerup',e=>pressed.delete(e.pointerId),true);
  addEventListener('pointercancel',e=>pressed.delete(e.pointerId),true);
  addEventListener('keydown',e=>{if(e.isTrusted)tele.keys++},true);
  window.__qaInput=()=>({...tele});
})();
"""

class CDP:
    """Page instrumentation and static response interception for the isolated test origin."""

    def __init__(self, url):
        self.ws = connect(url, max_size=32 * 1024 * 1024, proxy=None, ping_interval=None)
        self.next = 0
        self.pending = {}
        self.lock = threading.Lock()
        self.errors = []
        self.http = []
        self.console = []
        self._closed = False
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def send(self, method, params=None, wait=True):
        with self.lock:
            self.next += 1
            i = self.next
            if wait:
                q = queue.Queue()
                self.pending[i] = q
            self.ws.send(json.dumps({'id': i, 'method': method, 'params': params or {}}))
        if not wait:
            return
        try:
            d = q.get(timeout=6)
        except queue.Empty:
            raise RuntimeError('No protocol reply for ' + method + ' ' + str(params)[:230])
        if 'error' in d:
            raise RuntimeError(method + ': ' + str(d['error']))
        return d.get('result', {})

    def read(self):
        try:
            for raw in self.ws:
                d = json.loads(raw)
                if 'id' in d:
                    q = self.pending.pop(d['id'], None)
                    if q:
                        q.put(d)
                else:
                    name = d.get('method', '')
                    p = d.get('params', {})
                    if name == 'Fetch.requestPaused':
                        self.fulfill(p)
                    if name == 'Runtime.exceptionThrown':
                        ex = p['exceptionDetails']
                        self.errors.append(ex.get('exception', {}).get('description', str(ex)))
                    if name == 'Runtime.consoleAPICalled' and p.get('type') in ('error', 'warning'):
                        self.console.append([p['type'], [a.get('value') or a.get('description') for a in p.get('args', [])]])
        except Exception as e:
            if not self._closed:
                print('CDP closed:', repr(e), flush=True)

    def fulfill(self, p):
        url = p['request']['url']
        path = urllib.parse.urlparse(url).path
        if not path.startswith('/expedition/'):
            if path == '/favicon.ico':
                body = b''
                status = 204
                ct = 'image/x-icon'
            else:
                body = b''
                status = 404
                ct = 'text/plain'
        else:
            name = urllib.parse.unquote(path[len('/expedition/'):]) or 'index.html'
            f = (DIST / name).resolve()
            if DIST.resolve() not in f.parents:
                body = b''
                status = 404
                ct = 'text/plain'
            elif name == 'test/audio-browser.html':
                body = (ROOT / 'test/audio-browser.html').read_bytes()
                status = 200
                ct = 'text/html; charset=utf-8'
            elif not f.is_file():
                body = b''
                status = 404
                ct = 'text/plain'
            else:
                body = f.read_bytes()
                status = 200
                ct = mimetypes.guess_type(f.name)[0] or 'application/octet-stream'
                if name == 'js/main.js':
                    body += b'\n' + OBSERVATION.encode()
        self.http.append((path, status))
        self.send('Fetch.fulfillRequest', {'requestId': p['requestId'], 'responseCode': status, 'responseHeaders': [{'name': 'Content-Type', 'value': ct}, {'name': 'Cache-Control', 'value': 'no-store'}], 'body': base64.b64encode(body).decode()}, False)

    def evaluate(self, expr):
        r = self.send('Runtime.evaluate', {'expression': expr, 'returnByValue': True})
        if r.get('exceptionDetails'):
            e = r['exceptionDetails']
            raise RuntimeError(e.get('exception', {}).get('description', str(e)))
        return r['result'].get('value')

    def close(self):
        self._closed = True
        self.ws.close()

class InputBridge:
    """Send native Qt input through standard input. Chromium reports trusted DOM events."""

    def __init__(self, d, proc):
        self.d = d
        self.proc = proc

    def native(self, m):
        self.proc.stdin.write((json.dumps(m) + '\n').encode())
        self.proc.stdin.flush()
        for line in self.proc.stdout:
            msg = line.decode(errors='replace').strip()
            if msg.startswith('PCEACK'):
                return
            if msg.startswith('PCEFAIL'):
                raise RuntimeError(msg)
        raise RuntimeError('Browser native input bridge closed')

    def send(self, method, params=None, wait=True):
        if method == 'Input.dispatchKeyEvent':
            k = {'Space': 'Space', 'Escape': 'Escape', 'Enter': 'Enter'}.get(params['code'], params['key'])
            return self.native({'kind': 'key', 'key': k, 'down': params['type'] != 'keyUp'})
        if method == 'Input.dispatchMouseEvent':
            return self.native({'kind': 'mouse', 'event': params['type'], 'x': params['x'], 'y': params['y'], 'button': params['button'], 'buttons': params['buttons']})
        if method == 'Input.dispatchTouchEvent':
            return self.native({'kind': 'touch', 'event': params['type'], 'points': params['touchPoints']})
        return self.d.send(method, params, wait)

    def evaluate(self, expr):
        return self.d.evaluate(expr)

class Mouse:
    """Map pointer button names to the held-button mask."""

    def __init__(self, d):
        self.d = d
        self.x = 0
        self.y = 0
        self.buttons = 0

    def send(self, name, but='none'):
        self.d.send('Input.dispatchMouseEvent', dict(type=name, button=but, buttons=self.buttons, x=self.x, y=self.y, clickCount=0 if name == 'mouseMoved' else 1))

    def move(self, x, y):
        self.x = x
        self.y = y
        self.send('mouseMoved')

    def down(self, button='left'):
        self.buttons |= {'left': 1, 'right': 2}[button]
        self.send('mousePressed', button)

    def up(self, button='left'):
        self.buttons &= ~{'left': 1, 'right': 2}[button]
        self.send('mouseReleased', button)

class Keyb:
    """Map the game keyboard controls to native key commands."""

    def __init__(self, d):
        self.d = d

    def send(self, t, k):
        norm = {'Space': ('Space', ' ', 32), 'Escape': ('Escape', 'Escape', 27), 'Enter': ('Enter', 'Enter', 13)}
        code, key, ki = norm.get(k, ('Key' + k.upper(), k, ord(k[0].upper())))
        self.d.send('Input.dispatchKeyEvent', {'type': 'rawKeyDown' if t == 'keyDown' else t, 'code': code, 'key': key, 'windowsVirtualKeyCode': ki, 'autoRepeat': False})

    def up(self, k):
        self.send('keyUp', k)

    def down(self, k):
        self.send('keyDown', k)

    def press(self, k):
        self.down(k)
        self.up(k)

class Loc:
    """Locate UI elements by their current DOM geometry."""

    def __init__(self, p, s):
        self.p = p
        self.s = s

    @property
    def first(self):
        return self

    def evaluate_all(self, js):
        return self.p.d.evaluate('(' + js + ')(Array.from(document.querySelectorAll(' + json.dumps(self.s) + ')))')

    def box(self):
        return self.p.evaluate('s=>{const e=document.querySelector(s); if(!e)return null; const r=e.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2,w:r.width,h:r.height}}', self.s)

    def tap(self, **kwargs):
        r = self.box()
        if not r or not r['w']:
            raise RuntimeError('Missing ' + self.s)
        self.p.d.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'id': 1, 'x': r['x'], 'y': r['y'], 'radiusX': 3, 'radiusY': 3, 'force': 0.75}]})
        self.p.d.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})

    def click(self, **kwargs):
        r = self.box()
        if not r or not r['w']:
            raise RuntimeError('Missing ' + self.s)
        self.p.mouse.move(r['x'], r['y'])
        self.p.mouse.down()
        self.p.mouse.up()

class Page:
    """Minimal adapter for the shared desktop and touch pilot."""

    def __init__(self, d):
        self.d = d
        self.mouse = Mouse(d)
        self.keyboard = Keyb(d)
        self.context = self

    def new_cdp_session(self, _):
        return self.d

    def locator(self, s):
        return Loc(self, s)

    def evaluate(self, js, arg=None):
        return self.d.evaluate('(' + js + ')(' + ('' if arg is None else json.dumps(arg)) + ')')

def wait_js(d, expr, timeout=12):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        with suppress(Exception):
            val = d.evaluate(expr)
            if val:
                return val
        time.sleep(0.04)
    raise RuntimeError('Timed out: ' + expr + ' :: ' + str(d.errors)[-1000:] + ' :: ' + str(d.http)[-900:])

def realtime_sample(driver, page, controls, base, report):
    """Measure native frame intervals and prove that a menu pause freezes combat."""
    driver.send('Page.navigate', {'url': base})
    wait_js(driver, "Boolean(document.querySelector('[data-act=start]:not(:disabled)')) && typeof __readExpeditionForTest==='function'")
    driver.evaluate("""window.__qaVisibilityEvents=[];
        document.addEventListener('visibilitychange',e=>__qaVisibilityEvents.push({hidden:document.hidden,trusted:e.isTrusted}),true)""")
    report['pre_gesture_audio']={'initial':driver.evaluate('__readTitleAudioForTest()')}
    page.d.native({'kind':'visibility','visible':False})
    wait_js(driver,"document.hidden && __qaVisibilityEvents.some(e=>e.hidden && e.trusted)")
    page.d.native({'kind':'visibility','visible':True})
    wait_js(driver,"!document.hidden && __qaVisibilityEvents.some(e=>!e.hidden && e.trusted)")
    report['pre_gesture_audio']['after_return']=driver.evaluate('__readTitleAudioForTest()')
    report['pre_gesture_audio']['visibility_events']=driver.evaluate('__qaVisibilityEvents')
    controls.tap('[data-act=start]')
    wait_js(driver, "__readExpeditionForTest()?.time>.12")
    wait_js(driver,"__readTitleAudioForTest().state==='running'")
    report['pre_gesture_audio']['after_start']=driver.evaluate('__readTitleAudioForTest()')
    controls.tap('#pauseButton')
    wait_js(driver, "Boolean(document.querySelector('[data-act=resume]'))")
    before=driver.evaluate('__readExpeditionForTest().time')
    time.sleep(.5)
    report['pause_seconds_delta']=driver.evaluate('__readExpeditionForTest().time')-before
    controls.tap('[data-act=resume]')
    wait_js(driver,'__readExpeditionForTest().time>'+str(before+.08))
    driver.evaluate("""
      (() => {
        const intervals=[]; let previous=null, active=true;
        const sample = t => {
          if (!active) return;
          if (previous!==null) intervals.push(t-previous);
          previous=t; requestAnimationFrame(sample);
        };
        requestAnimationFrame(sample);
        window.__qaStopFrames=()=>{active=false;return intervals.slice()};
      })()
    """)
    pilot=Pilot()
    start=time.monotonic()
    while time.monotonic()-start<10:
        state=driver.evaluate('__readExpeditionForTest()')
        if state['mode']=='upgrade':
            controls.release()
            selected=choose_upgrade(page)
            controls.tap('[data-up='+json.dumps(selected)+']')
        elif state['mode']=='fight':
            controls.step(pilot.direct(state))
        time.sleep(.10)
    controls.release()
    durations=sorted(driver.evaluate('__qaStopFrames()'))
    if len(durations)<3:
        raise AssertionError('No usable native animation frame trace')
    report['frame_intervals']={
        'count':len(durations), 'wall_seconds':round(time.monotonic()-start,2),
        'median_ms':round(statistics.median(durations),2),
        'p95_ms':round(durations[int(.95*(len(durations)-1))],2),
        'longest_ms':round(max(durations),2),
        'mean_fps':round(1000*len(durations)/sum(durations),1),
    }
    state=driver.evaluate('__readExpeditionForTest()')
    report['time_advanced']=round(state['time']-before,2)
    report['observed_kills']=state['kills']
    report['viewport']=driver.evaluate('({w:innerWidth,h:innerHeight,d:devicePixelRatio})')
    report['ok']=(report['pause_seconds_delta']==0 and report['time_advanced']>2
        and not report['pre_gesture_audio']['initial']['created']
        and not report['pre_gesture_audio']['after_return']['created']
        and report['pre_gesture_audio']['after_start']['state']=='running')

def idle_defeat(driver, controls, base, report, screenshots):
    """Leave a new adventurer still until the opening skeleton wave kills them."""
    driver.send('Page.navigate', {'url': base})
    wait_js(driver, "Boolean(document.querySelector('[data-act=start]:not(:disabled)')) && typeof __readExpeditionForTest==='function'")
    controls.tap('[data-act=start]')
    wait_js(driver, '__readExpeditionForTest()')
    first_hp=driver.evaluate('__readExpeditionForTest().p.hp')
    previous_hp=first_hp
    hurts=[]
    kinds=set()
    for _ in range(1400):
        state=driver.evaluate('(__qaFrames(8),__readExpeditionForTest())')
        kinds.update(enemy['kind'] for enemy in state['enemies'])
        if state['p']['hp']<previous_hp:
            hurts.append({'time':round(state['time'],2),'remaining_hp':state['p']['hp']})
            previous_hp=state['p']['hp']
        if state['mode']=='dead':
            break
    else:
        raise AssertionError('Opening wave did not kill the idle character')
    initial_frame=driver.evaluate("document.querySelector('#arena').toDataURL()")
    initial_result=driver.evaluate("Boolean(document.querySelector('[data-act=again]'))")
    driver.evaluate('__qaFrames(18)')
    mid_frame=driver.evaluate("document.querySelector('#arena').toDataURL()")
    driver.evaluate('__qaFrames(45)')
    wait_js(driver, "Boolean(document.querySelector('[data-act=again]'))", 5)
    report['observed_fall_animation']=(initial_frame!=mid_frame and not initial_result)
    ledger_key='baguette-expedition.save'
    after_death=driver.evaluate('JSON.parse(localStorage.getItem('+json.dumps(ledger_key)+'))')
    report['defeat']={
        'hp':state['p']['hp'], 'room':state['room'], 'time':round(state['time'],2),
        'seen_enemies':sorted(kinds), 'damage_events':hurts, 'kills':state['kills'],
        'results_text':driver.evaluate('document.querySelector("#panel").innerText'),
        'achievement_text':driver.evaluate('document.querySelector("#award").innerText'),
        'runs':after_death['runs'], 'deaths':after_death['deaths'],
        'badges':after_death['badges'], 'coins':after_death['coins'],
        'first':after_death['first'],
    }
    if screenshots:
        with suppress(Exception):
            data=driver.send('Page.captureScreenshot',{'format':'png','fromSurface':True})['data']
            (screenshots/'defeat.png').write_bytes(base64.b64decode(data))
    controls.tap('[data-act="again"]')
    wait_js(driver,"__readExpeditionForTest()?.mode==='fight' && __readExpeditionForTest().p.hp===100")
    next_state=driver.evaluate('(__qaFrames(4),__readExpeditionForTest())')
    after_restart=driver.evaluate('JSON.parse(localStorage.getItem('+json.dumps(ledger_key)+'))')
    report['restarted']={'mode':next_state['mode'],'room':next_state['room'],'hp':next_state['p']['hp'],
        'runs':after_restart['runs'],'deaths':after_restart['deaths'],'awards':after_restart['badges']}
    report['ok']=(
        state['p']['hp']==0 and state['room']==0 and state['kills']==0 and kinds=={'skeleton'}
        and report['observed_fall_animation']
        and len(hurts)>=2 and first_hp==100 and after_death['runs']==1 and after_death['deaths']==1
        and 'loss' in after_death['badges'] and '一贫如洗' in report['defeat']['achievement_text']
        and after_death['coins']==0 and after_death['first'] is None
        and next_state['room']==0 and next_state['p']['hp']==100
        and after_restart['runs']==2 and after_restart['deaths']==1
    )

def run(mode, args):
    mobile = mode in ('touch', 'portrait', 'frames')
    qa_clock = mode not in ('audio', 'frames')
    socket_probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    with socket_probe:
        socket_probe.bind(('127.0.0.1', 0))
        port = socket_probe.getsockname()[1]
    now = int(time.time() * 1000)
    base = 'http://qa-pce-' + mode + str(now) + '.invalid/expedition/'
    log = tempfile.TemporaryFile(mode='w+')
    env = dict(os.environ, PCE_QA_MOBILE='1' if mobile else '0', PCE_QA_PORTRAIT='1' if mode=='portrait' else '0', QT_QPA_PLATFORM='offscreen', QT_QUICK_BACKEND='software', QTWEBENGINE_REMOTE_DEBUGGING=str(port), QTWEBENGINE_CHROMIUM_FLAGS='--disable-gpu --disable-gpu-compositing --disable-dev-shm-usage')
    if args.qt_platform_plugins:
        env['QT_QPA_PLATFORM_PLUGIN_PATH'] = str(args.qt_platform_plugins)
    proc = subprocess.Popen([str(args.slicer), '--no-main-window', '--no-splash', '--disable-modules', '--disable-settings', '--ignore-slicerrc', '--python-script', str(ROOT / 'test' / 'qt_input_host.py')], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    d = None
    report = {'mode': mode, 'target': 'QtWebEngine, offscreen', 'rooms': [], 'upgrades': [], 'attacks': set(), 'boss_phases': set(), 'enemy_kinds': set(), 'http_errors': []}
    try:
        for _ in range(70):
            try:
                with opener.open('http://127.0.0.1:' + str(port) + '/json/list', timeout=0.5) as rr:
                    tabs = json.load(rr)
                if tabs:
                    break
            except OSError:
                pass
            time.sleep(0.1)
        else:
            raise RuntimeError('No page target')
        d = CDP(tabs[0]['webSocketDebuggerUrl'])
        pg = Page(InputBridge(d, proc))
        ctrl = Controls(pg, mobile)
        for method in ['Runtime.enable', 'Page.enable', 'Network.enable']:
            d.send(method)
        d.send('Fetch.enable', {'patterns': [{'urlPattern': 'http://*.invalid/*', 'requestStage': 'Request'}]})
        if qa_clock:
            d.send('Page.addScriptToEvaluateOnNewDocument', {'source': NATIVE_CLOCK})
        width, height = (390, 844) if mode == 'portrait' else ((844, 390) if mobile else (1280, 760))
        d.send('Emulation.setDeviceMetricsOverride', {'width': width, 'height': height, 'deviceScaleFactor': 2 if mobile else 1, 'mobile': mobile, 'screenWidth': width, 'screenHeight': height})
        d.send('Emulation.setTouchEmulationEnabled', {'enabled': mobile, 'maxTouchPoints': 5})
        with suppress(Exception):
            d.send('Page.bringToFront')
        with suppress(Exception):
            d.send('Emulation.setFocusEmulationEnabled', {'enabled': True})
        report['native_user_agent'] = d.evaluate('navigator.userAgent')
        if mobile:
            d.send('Network.setUserAgentOverride', {'userAgent': 'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/83.0.4103.122 Mobile Safari/537.36'})
        if mode == 'defeat':
            idle_defeat(d,ctrl,base,report,args.screenshots)
            return report
        if mode == 'frames':
            realtime_sample(d,pg,ctrl,base,report)
            return report
        if mode == 'audio':
            d.send('Page.navigate', {'url': base + 'test/audio-browser.html?module=../js/audio/sound.js'})
            wait_js(d, "document.querySelector('#start')&&!document.querySelector('#start').disabled")
            pg.locator('#start').click()
            wait_js(d, "document.querySelector('#start')?.textContent==='再次测试'", 50)
            report['audio_log'] = d.evaluate('document.querySelector("#log").innerText')
            report['ok'] = not d.evaluate('Boolean(document.querySelector("#log .fail"))')
            return report
        d.send('Page.navigate', {'url': base})
        wait_js(d, "Boolean(document.querySelector('[data-act=start]')&&typeof __readExpeditionForTest==='function')")
        for _ in range(15):
            d.evaluate('__qaFrames(3)')
            time.sleep(0.02)
        report['viewport'] = d.evaluate('({w:innerWidth,h:innerHeight,d:devicePixelRatio,width:document.documentElement.scrollWidth,height:document.documentElement.scrollHeight})')
        if args.screenshots:
            with suppress(Exception):
                (args.screenshots / (mode + '-menu.png')).write_bytes(base64.b64decode(d.send('Page.captureScreenshot', {'format': 'png', 'fromSurface': True})['data']))
        ctrl.tap('[data-act=start]')
        wait_js(d, '__readExpeditionForTest()')
        pilot = Pilot()
        report['gameplay_geometry']=d.evaluate("""
          (()=>Object.fromEntries(['#arena','#stick','#atk','#spec','#dodge','#use']
            .map(selector=>{
              const el=document.querySelector(selector),r=el.getBoundingClientRect();
              const hit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
              return [selector,{x:r.x,y:r.y,w:r.width,h:r.height,
                visible:r.width>0&&r.height>0&&r.left>=0&&r.top>=0&&r.right<=innerWidth+.01&&r.bottom<=innerHeight+.01,
                hit:hit===el||el.contains(hit)}];
            })))()
        """)
        report['audio_states']=[]
        last_room = -1
        last_mode = ''
        pilot_started = time.monotonic()
        s = None
        for i in range(9600):
            s = d.evaluate('(__qaFrames(8), __readExpeditionForTest())')
            if s['audioState'] not in report['audio_states']:
                report['audio_states'].append(s['audioState'])
            if s['room'] != last_room:
                last_room = s['room']
                report['rooms'].append([s['room'], s['kind'], round(s['time'], 1), s['p']['hp']])
                print(mode, 'room', report['rooms'][-1], flush=True)
            if i == 28 and args.screenshots:
                with suppress(Exception):
                    (args.screenshots / (mode + '-fight.png')).write_bytes(base64.b64decode(d.send('Page.captureScreenshot', {'format': 'png', 'fromSurface': True})['data']))
                with suppress(Exception):
                    (args.screenshots / (mode + '-canvas.png')).write_bytes(base64.b64decode(d.evaluate("document.querySelector('#arena').toDataURL().split(',')[1]")))
            for e in s['enemies']:
                report['enemy_kinds'].add(e['kind'])
                if e['kind'] == 'boss':
                    report['boss_phases'].add(e['phase'])
                if e.get('pattern'):
                    report['attacks'].add(e['kind'] + ':' + e['pattern'])
            st = s['mode']
            if st in ['won', 'dead']:
                ctrl.release()
                break
            if st == 'upgrade':
                ctrl.release()
                state = d.evaluate('__readExpeditionForTest()')
                if state['mode'] != 'upgrade':
                    continue
                v = choose_upgrade(pg)
                ctrl.tap('[data-up=' + json.dumps(v) + ']')
                wait_js(d, "__readExpeditionForTest()?.mode!=='upgrade' || JSON.stringify(__readExpeditionForTest().offer)!==" + json.dumps(json.dumps(state['offer'], separators=(',', ':'))), 2)
                report['upgrades'].append(v)
            elif st in ['fight', 'coin']:
                if st == 'coin' and st != last_mode:
                    report['saw_coin'] = True
                ctrl.step(pilot.direct(s))
            else:
                raise RuntimeError('unknown mode ' + st)
            last_mode = st
        else:
            raise RuntimeError('uncompleted loop ' + str(s)[:900])
        report.update(outcome=s['mode'], secs=round(s['time'], 1), kills=s['kills'], boss_damage=s['bossDamage'], hp=s['p']['hp'], pilot_wall=round(time.monotonic() - pilot_started, 1))
        report['evidence'] = d.evaluate('__qaInput()')
        report['room_count']=s['roomCount']
        report['paint_colors'] = d.evaluate("(()=>{const c=document.querySelector('#arena');const data=c.getContext('2d').getImageData(0,0,c.width,c.height).data;\n     const rgb=new Set();for(let i=0;i<data.length;i+=4*13){rgb.add((data[i]<<16)|(data[i+1]<<8)|data[i+2]);}return rgb.size})()")
        report['before'] = d.evaluate("JSON.parse(localStorage.getItem('baguette-expedition.save'))")
        report['ui_text'] = d.evaluate('document.body.innerText')
        if s['mode'] == 'won':
            ctrl.tap('[data-act="memorial"]')
            wait_js(d, "Boolean(document.querySelector('#stamp img')?.naturalWidth)")
            report['memorial_png'] = d.evaluate("(()=>{const i=document.querySelector('#stamp img');return {w:i.naturalWidth,h:i.naturalHeight,png:i.src.startsWith('data:image/png;base64,')}})()")
        birth = d.evaluate('performance.timeOrigin')
        d.send('Page.reload', {'ignoreCache': True})
        wait_js(d, 'performance.timeOrigin!==' + str(birth) + " && typeof __readExpeditionForTest==='function' && Boolean(document.querySelector('[data-act=start]:not(:disabled)')) && document.readyState==='complete'")
        report['camp_balance'] = d.evaluate('document.querySelector("#balance").textContent')
        report['after'] = d.evaluate("JSON.parse(localStorage.getItem('baguette-expedition.save'))")
        report['ok'] = bool(s['mode'] == 'won' and report.get('saw_coin') and (report['before'] == report['after']) and (report['camp_balance'] == str(report['after']['coins'])) and (report['paint_colors'] > 15) and report['memorial_png']['png'] and ('first' in report['after']['badges']) and (report['after']['coins'] >= 1) and (report['after']['total'] >= 1) and (report['evidence']['maxTouches'] >= 2 if mobile else report['evidence']['keys'] and report['evidence']['mouse']))
        if len(report['rooms']) != report['room_count']:
            report['ok']=False
    except Exception as e:
        report['ok'] = False
        report['error'] = repr(e)
        if d:
            with suppress(Exception):
                report['body'] = d.evaluate('document.body?.innerText')
            with suppress(Exception):
                report['last'] = d.evaluate('typeof __readExpeditionForTest==="function"?__readExpeditionForTest():null')
    finally:
        if d:
            report['errors'] = d.errors
            report['console'] = d.console
            report['http_errors'] = [r for r in d.http if r[1] >= 400]
            report['asset_requests'] = len(set((x[0] for x in d.http)))
            if d.errors or (mode != 'audio' and (report['http_errors'] or any((x[0] == 'error' for x in d.console)))):
                report['ok'] = False
            d.close()
        for k in ['attacks', 'boss_phases', 'enemy_kinds']:
            report[k] = sorted(report[k])
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3)
        log.close()
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--slicer', type=pathlib.Path, required=True, help='3D Slicer 5.12 executable with its QtWebEngine and PythonQt modules')
    parser.add_argument('--qt-platform-plugins', type=pathlib.Path, help='Qt 5 platform plugin directory containing the offscreen plugin')
    parser.add_argument('--mode', choices=['both', 'desktop', 'touch', 'portrait', 'defeat', 'audio', 'frames', 'all'], default='both')
    parser.add_argument('--report', type=pathlib.Path, help='Write structured test observations here')
    parser.add_argument('--screenshots', type=pathlib.Path, help='Optionally save test screenshots here')
    args = parser.parse_args()
    if not (DIST / 'js' / 'main.js').is_file():
        parser.error('Run npm run build before this acceptance test.')
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    modes = ['desktop', 'touch', 'portrait', 'defeat', 'audio', 'frames'] if args.mode == 'all' else ['desktop', 'touch'] if args.mode == 'both' else [args.mode]
    results = [run(mode, args) for mode in modes]
    payload = json.dumps(results, ensure_ascii=False, indent=2)
    if args.report:
        args.report.write_text(payload + '\n', encoding='utf-8')
        print(json.dumps([{k: r.get(k) for k in ['mode', 'ok', 'error', 'outcome', 'secs', 'kills', 'boss_damage', 'evidence', 'memorial_png', 'http_errors', 'errors']} for r in results], ensure_ascii=False, indent=2))
    else:
        print(payload)
    return 0 if all((r.get('ok') for r in results)) else 1
if __name__ == '__main__':
    sys.exit(main())
