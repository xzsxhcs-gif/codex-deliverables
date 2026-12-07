"""Private launcher for embedded_browser.py, executed inside 3D Slicer PythonQt."""
import os, sys, json, time, qt, slicer, traceback
widget = slicer.qSlicerWebWidget()
widget.handleExternalUrlWithDesktopService = False
widget.setUrl('about:blank')
width, height = (844, 390) if os.environ.get('PCE_QA_MOBILE') == '1' else (1280, 760)
if os.environ.get('PCE_QA_PORTRAIT') == '1':
    width, height = 390, 844
widget.resize(width, height)
widget.show()
widget.activateWindow()
view = widget.webView()
view.setFocus()
device = qt.QTouchDevice()
device.setType(qt.QTouchDevice.TouchScreen)
device.setCapabilities(qt.QTouchDevice.Position | qt.QTouchDevice.Area | qt.QTouchDevice.Pressure)
device.setMaximumTouchPoints(5)
device.setName('Expedition QA touchscreen')
contacts = {}
starts = {}
buf = b''

def target():
    return view.focusProxy() or view

def do(m):
    if m['kind'] == 'visibility':
        widget.setVisible(m['visible'])
        if m['visible']:
            widget.activateWindow()
            view.setFocus()
        return
    widget.activateWindow()
    view.setFocus()
    dest = target()
    if m['kind'] == 'key':
        k = m['key']
        keycode = {'Space': qt.Qt.Key_Space, 'Enter': qt.Qt.Key_Return, 'Escape': qt.Qt.Key_Escape}.get(k, ord(k[0].upper()))
        event = qt.QKeyEvent(qt.QEvent.KeyPress if m['down'] else qt.QEvent.KeyRelease, keycode, qt.Qt.NoModifier, ' ' if k == 'Space' else k)
        qt.QApplication.sendEvent(dest, event)
        return
    if m['kind'] == 'mouse':
        typ = {'mouseMoved': qt.QEvent.MouseMove, 'mousePressed': qt.QEvent.MouseButtonPress, 'mouseReleased': qt.QEvent.MouseButtonRelease}[m['event']]
        btn = {'none': qt.Qt.NoButton, 'left': qt.Qt.LeftButton, 'right': qt.Qt.RightButton}[m['button']]
        flags = m['buttons']
        pos = qt.QPointF(m['x'], m['y'])
        screen = qt.QPointF(dest.mapToGlobal(qt.QPoint(round(m['x']), round(m['y']))))
        event = qt.QMouseEvent(typ, pos, pos, screen, btn, flags, qt.Qt.NoModifier)
        event.setTimestamp(int(time.monotonic() * 1000))
        qt.QApplication.sendEvent(dest, event)
        return
    points = {int(p['id']): (p['x'], p['y']) for p in m.get('points', [])}
    mode = m['event']
    if mode == 'touchStart':
        typ = qt.QEvent.TouchBegin
        state = qt.Qt.TouchPointPressed
        starts.update(points)
    elif mode == 'touchMove':
        typ = qt.QEvent.TouchUpdate
        state = qt.Qt.TouchPointMoved
    else:
        typ = qt.QEvent.TouchEnd
        state = qt.Qt.TouchPointReleased
        points = dict(contacts)
    tps = []
    for id, pos in points.items():
        pt = qt.QTouchEvent.TouchPoint(id)
        x, y = pos
        q = qt.QPointF(x, y)
        prev = qt.QPointF(*contacts.get(id, pos))
        start = qt.QPointF(*starts.get(id, pos))
        screen = dest.mapToGlobal(qt.QPoint(int(x), int(y)))
        pt.setState(state)
        pt.setPos(q)
        pt.setScenePos(q)
        pt.setScreenPos(qt.QPointF(screen))
        pt.setStartPos(start)
        pt.setStartScenePos(start)
        pt.setStartScreenPos(start)
        pt.setLastPos(prev)
        pt.setLastScenePos(prev)
        pt.setLastScreenPos(prev)
        pt.setPressure(0.0 if mode == 'touchEnd' else 0.8)
        tps.append(pt)
    ev = qt.QTouchEvent(typ, device, qt.Qt.NoModifier, state, tps)
    ev.setTarget(dest)
    ev.setWindow(widget.windowHandle())
    ev.setTimestamp(int(time.monotonic() * 1000))
    qt.QApplication.sendEvent(dest, ev)
    contacts.clear()
    if mode == 'touchEnd':
        starts.clear()
    else:
        contacts.update(points)

def onread(*_):
    global buf
    buf += os.read(0, 65536)
    while b'\n' in buf:
        line, buf = buf.split(b'\n', 1)
        if not line:
            continue
        try:
            do(json.loads(line))
            print('PCEACK', flush=True)
        except:
            print('PCEFAIL ' + traceback.format_exc().replace('\n', ' | '), flush=True)
notifier = qt.QSocketNotifier(0, qt.QSocketNotifier.Read)
notifier.connect('activated(int)', onread)
