"""Run every mdn-bcd-collector test in one Safari. Usage: collect.py stable|tp OUT.json  (the collector must already listen on https://localhost:8443)"""
import json, os, sys, time
from wd import Session, browser_info
channel, dest = sys.argv[1], sys.argv[2]
base = os.environ.get('COLLECTOR', 'https://localhost:8443')
info = browser_info(channel == 'tp'); print(json.dumps(info, indent=1), flush=True)
error = None
for attempt in range(3):
    s = Session(channel == 'tp')
    try:
        s.call('POST', '/timeouts', {'script': 120000, 'pageLoad': 120000})
        s.go(f'{base}/?selenium=true')
        s.go(f'{base}/tests/?selenium=true', timeout=150)
        info['page'] = s.js('return {ua: navigator.userAgent, secure: isSecureContext, isolated: self.crossOriginIsolated, origin: location.origin, screen: [screen.width, screen.height, devicePixelRatio], webgl: !!document.createElement("canvas").getContext("webgl2")}')
        print(info['page'], flush=True)
        s.js("document.getElementById('run').click()")
        end, status = time.time() + 300, ''
        while time.time() < end:
            time.sleep(1); now = s.js("return document.getElementById('status').textContent")
            if now != status: status = now; print(status[:200], flush=True)
            if 'uploaded' in status or 'Failed' in status: break
        if 'uploaded' not in status: raise RuntimeError('collector did not finish: ' + status)
        report = json.loads(s.js_async("var done = arguments[arguments.length - 1]; fetch('/api/results').then(function (r) { return r.text(); }).then(done, function (e) { done(String(e)); });", timeout=120))
        keys = sorted({r['name'] for v in report['results'].values() for r in v})
        report['controls'] = s.js(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'controls.js')).read().replace('of keys)', 'of arguments[0])', 1), keys)
        report['preview'] = channel == 'tp'; report['environment'] = info
        json.dump(report, open(dest, 'w'))
        print('results:', sum(len(v) for v in report['results'].values())); s.quit(); break
    except Exception as e:
        error = e; print('attempt failed:', repr(e), flush=True); s.quit(); time.sleep(3)
else:
    raise SystemExit(f'failed: {error}')
