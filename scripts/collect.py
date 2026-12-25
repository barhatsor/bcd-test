"""Run every mdn-bcd-collector test in one Safari. Usage: collect.py stable|tp OUT.json
The collector must already listen at $COLLECTOR (default https://localhost:8443), with auto.js added to its test page."""
import json, os, sys, threading, urllib.parse
import checks, native
from wd import browser_info
channel, dest = sys.argv[1], sys.argv[2]; tp = channel == 'tp'
base = os.environ.get('COLLECTOR', 'https://localhost:8443'); tls = base.startswith('https')
info = browser_info(tp); info['transport'] = 'app'; print(json.dumps(info, indent=1), flush=True)
got, done = {}, threading.Event()
def receive(body): got.clear(); got.update(body); done.set(); return {}
checks.POST['/report'] = receive; checks.serve(tls)
back = f"http{'s' if tls else ''}://localhost:{checks.PORT}/report"
for attempt in range(2):
    done.clear(); native.open_url(tp, f'{base}/tests/?selenium=true&auto=' + urllib.parse.quote(back, safe=''))
    ok = done.wait(300); info['processes'] = native.processes(); native.screenshot(os.path.join(os.path.dirname(dest) or '.', f'screen-{channel}.png'))
    if ok and 'report' in got: break
    print('attempt failed:', got.get('error', 'no report within 300 s'), info['processes'], flush=True)
else: raise SystemExit('no report')
report = got['report']; info['page'] = got['page']; report.update(controls=got['controls'], preview=tp, environment=info); json.dump(report, open(dest, 'w'))
n = [r['result'] for v in report['results'].values() for r in v]; print(info['page'], info['processes'], len(n), 'results', n.count(True), 'true')
