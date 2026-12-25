"""Drive the real Safari app without WebDriver: open a local page, which reports back to a local server.
Needed because safaridriver cannot reach a Safari that was updated without a reboot (actions/runner-images#15262)."""
import base64, json, os, subprocess, threading, time
APP = {True: 'Safari Technology Preview', False: 'Safari'}
ON_RUNNER = os.environ.get('GITHUB_ACTIONS') == 'true'   # never picture the screen or move the mouse of somebody's own computer
HERE = os.path.dirname(os.path.abspath(__file__))

def open_url(tp, url): subprocess.run(['open', '-a', APP[tp], url], check=True)

def processes():
    ps = subprocess.run(['ps', 'axo', 'comm'], capture_output=True, text=True).stdout
    return sorted({l.strip() for l in ps.splitlines() if 'WebKit.WebContent' in l or l.strip().endswith(('MacOS/Safari', 'MacOS/Safari Technology Preview'))})

def screenshot(dest):
    if not ON_RUNNER: return False
    try: return subprocess.run(['screencapture', '-x', dest], capture_output=True, text=True, timeout=30).returncode == 0 and os.path.exists(dest)
    except Exception: return False

def perform(req):
    """Trusted input or a screenshot, for a page that sent {actions|screenshot, view: {x, y}} (view = screen position of the viewport)."""
    if not ON_RUNNER: return {'error': 'input and screenshots only work on a GitHub runner'}
    v = req['view']
    if req.get('screenshot'):
        p = '/tmp/shot.png'
        if not screenshot(p): return {'error': 'screencapture failed'}
        return {'value': {'png': base64.b64encode(open(p, 'rb').read()).decode(), 'x': v['x'], 'y': v['y'], 'width': v['width']}}
    exe = '/tmp/pointer'
    if not os.path.exists(exe):
        r = subprocess.run(['swiftc', '-O', HERE + '/pointer.swift', '-o', exe], capture_output=True, text=True)
        if r.returncode: return {'error': 'swiftc: ' + r.stderr[:300]}
    steps = []
    for src in req['actions']:
        if src['type'] != 'pointer': return {'error': 'only pointer input works without WebDriver'}
        for a in src['actions']:
            if a['type'] == 'pointerMove': steps.append(f"move {v['x'] + a['x']} {v['y'] + a['y']} {a.get('duration', 0)}")
            elif a['type'] == 'pause': steps.append(f"wait {a['duration']}")
            else: steps.append('down' if a['type'] == 'pointerDown' else 'up')
    r = subprocess.run([exe], input='\n'.join(steps), capture_output=True, text=True, timeout=30)
    return {'error': r.stderr[:300]} if r.returncode else {'value': None}

class Runner:
    """Hands out checks one page at a time and collects the answers."""
    def __init__(self, tp, items, base, limit=30):
        self.tp, self.items, self.base, self.limit = tp, items, base, limit
        self.answers, self.i, self.touched, self.lock = [None] * len(items), 0, time.time(), threading.Lock()
    def post(self, path, body):
        self.touched = time.time()
        if path == '/native': return perform(body)
        if path == '/take':
            i = body['i']; return {'js': self.items[i]['js']} if i < len(self.items) else {'js': None}
        if path == '/answer':
            with self.lock:
                if body['i'] == self.i: self.answers[self.i] = body['r']; self.i += 1
            return {'next': self.url() if self.i < len(self.items) else None}
    def url(self): return f"/check?i={self.i}" + ('&isolated=1' if self.items[self.i].get('isolated') else '')
    def run(self):
        while self.i < len(self.items):
            start = self.i; self.touched = time.time(); open_url(self.tp, self.base + self.url())
            while self.i < len(self.items) and time.time() - self.touched < self.limit + 15: time.sleep(0.2)
            if self.i < len(self.items):
                with self.lock: print('no progress on', self.items[self.i]['key'], flush=True); self.answers[self.i] = {'value': None, 'error': 'the page went away or hung'}; self.i += 1
                if self.i >= 3 and all(a and 'hung' in (a.get('error') or '') for a in self.answers[:self.i]): raise RuntimeError('Safari never answered')
        return self.answers
