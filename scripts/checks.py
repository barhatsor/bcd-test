"""Run custom checks in one Safari. Usage: checks.py stable|tp CHECKS.json OUT.json
CHECKS.json: [{"key": ..., "name": ..., "js": body of an async function (t) {...}, "isolated": optional bool}]. The function returns true, false or an explanation."""
import http.server, json, os, socketserver, ssl, sys, threading, time, urllib.parse, mimetypes
import native
from wd import Session, WDError, browser_info
PORT, HITS = 8444, {}
POST = {}   # path -> function(body) -> answer, for pages that report back by themselves
HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.environ.get('STATIC', '')  # the collector's static folder, for sample media under /resources/

CORS = [('Access-Control-Allow-Origin', '*'), ('Access-Control-Allow-Headers', '*')]

class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def reply(self, body, ctype, headers=(), status=200):
        if isinstance(body, str): body = body.encode()
        rng = self.headers.get('Range'); total = len(body)
        if rng and status == 200 and rng.startswith('bytes='):
            a, _, b = rng[6:].partition('-'); a = int(a or 0); b = min(int(b or total - 1), total - 1)
            body = body[a:b + 1]; status = 206; headers = [*headers, ('Content-Range', f'bytes {a}-{b}/{total}')]
        self.send_response(status)
        for k, v in [('Content-Type', ctype), ('Content-Length', str(len(body))), ('Accept-Ranges', 'bytes'), ('Cache-Control', 'no-store'), *headers]: self.send_header(k, v)
        self.end_headers()
        if self.command != 'HEAD': self.wfile.write(body)
    def do_GET(self):
        n = int(self.headers.get('Content-Length') or 0); posted = self.rfile.read(n) if n else b''
        u = urllib.parse.urlsplit(self.path); q = dict(urllib.parse.parse_qsl(u.query, keep_blank_values=True))
        try:
            if self.command == 'OPTIONS': self.reply('', 'text/plain', CORS)
            elif u.path in POST: self.reply(json.dumps(POST[u.path](json.loads(posted))), 'application/json', CORS)
            elif u.path == '/echo':    # any response the check asks for; counts requests per id
                HITS.setdefault(q.get('id', ''), []).append({'method': self.command, 'headers': dict(self.headers), 'body': posted.decode('utf-8', 'replace')[:4000]})
                time.sleep(min(float(q.get('delay', 0)), 10000) / 1000)
                self.reply(q.get('body', ''), q.get('type', 'text/plain'), json.loads(q.get('headers', '[]')), int(q.get('status', 200)))
            elif u.path == '/hits': self.reply(json.dumps(HITS.get(q.get('id', ''), [])), 'application/json')
            elif u.path == '/check':
                extra = [('Cross-Origin-Opener-Policy', 'same-origin'), ('Cross-Origin-Embedder-Policy', 'require-corp')] if q.get('isolated') else []
                self.reply(open(HERE + '/page.html').read(), 'text/html; charset=utf-8', extra)
            elif u.path.startswith('/resources/') and '..' not in u.path and os.path.isfile(STATIC + u.path):
                HITS.setdefault(q.get('id', u.path), []).append({'method': self.command, 'headers': dict(self.headers)})
                self.reply(open(STATIC + u.path, 'rb').read(), mimetypes.guess_type(u.path)[0] or 'application/octet-stream')
            else: self.reply('not found', 'text/plain', status=404)
        except (BrokenPipeError, ConnectionResetError): pass
    do_POST = do_HEAD = do_PUT = do_OPTIONS = do_GET

class Server(http.server.ThreadingHTTPServer):
    def server_bind(self):   # without the usual host name lookup, which makes macOS ask for local network access
        socketserver.TCPServer.server_bind(self); self.server_name, self.server_port = 'localhost', self.server_address[1]

def serve(tls=True):
    s = Server(('localhost', PORT), Handler); s.daemon_threads = True
    if tls:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain('/tmp/cert/cert.pem', '/tmp/cert/key.pem')
        s.socket = ctx.wrap_socket(s.socket, server_side=True, do_handshake_on_connect=False)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s

def run_one(s, c, limit=30):
    s.go(f'https://localhost:{PORT}/check' + ('?isolated=1' if c.get('isolated') else ''))
    s.js('window.__start(arguments[0])', c['js'])
    end = time.time() + limit
    while time.time() < end:
        r = s.js('return window.__poll()')
        if r and r.get('done'): return r
        if r and r.get('screenshot'):
            err = png = None
            try: png = s.call('GET', '/screenshot', timeout=20)
            except WDError as e: err = str(e)
            s.js('window.__acted(arguments[0], arguments[1], arguments[2])', r['id'], err, png)
            continue
        if r and r.get('driver'):   # any other WebDriver command
            err = val = None; method, path, body = r['driver']
            try: val = s.call(method, path, body, timeout=20)
            except WDError as e: err = str(e)
            s.js('window.__acted(arguments[0], arguments[1], arguments[2])', r['id'], err, val)
            continue
        if r and r.get('actions') is not None:   # trusted input, performed by WebDriver
            err = None
            try: s.call('POST', '/actions', {'actions': r['actions']}, timeout=20)
            except WDError as e: err = str(e)
            s.js('window.__acted(arguments[0], arguments[1])', r['id'], err)
            continue
        time.sleep(0.05)
    try: log = s.js('return window.__log()')   # shows how far the check got
    except WDError: log = []
    return {'done': True, 'value': None, 'error': f'no answer within {limit} s', 'log': log}

def by_webdriver(tp, checks, info):
    s, out = Session(tp, attempts=1), []
    for c in checks:
        t0 = time.time()
        try:
            if s is None: s = Session(tp)
            r = run_one(s, c)
        except Exception as e:
            r = {'value': None, 'error': 'driver: ' + repr(e)[:400]}
            try: s and s.quit()
            except Exception: pass
            s = None
        out.append(r)
    if s: s.quit()
    return out

def main():
    channel, src, dest = sys.argv[1:4]; tp = channel == 'tp'; checks = json.load(open(src))
    if any("'/peer'" in c['js'] for c in checks): import peer; POST['/peer'] = peer.answer   # needs the aiortc package
    serve()
    info = browser_info(tp); print(json.dumps(info), flush=True)
    twice = [c for c in checks for _ in range(2)]   # twice, so that flaky checks show
    try: answers = by_webdriver(tp, twice, info); info['transport'] = 'safaridriver'
    except WDError as e:
        print('safaridriver is not usable, opening the app instead:', str(e)[:300], flush=True)
        info['transport'] = 'app'; run = native.Runner(tp, twice, f'https://localhost:{PORT}')
        for path in ('/take', '/answer', '/native'): POST[path] = lambda body, path=path: run.post(path, body)
        try: answers = run.run()
        finally: info['processes'] = native.processes(); native.screenshot(os.path.join(os.path.dirname(dest) or '.', f'screen-{channel}.png'))
    rows = []
    for i, c in enumerate(checks):
        runs = [{'value': r.get('value'), 'error': r.get('error'), 'log': r.get('log') or []} for r in answers[2 * i:2 * i + 2]]
        same = json.dumps(runs[0]['value']) == json.dumps(runs[1]['value']); v = runs[0]['value']
        # A pass that the harness lost says nothing; two real answers have to agree.
        real = [r['value'] for r in runs if not r['error']]; agreed = real[0] if real and all(x is real[0] for x in real) and isinstance(real[0], bool) else None
        rows.append({'key': c['key'], 'name': c.get('name', ''), 'result': agreed, 'stable': same, 'value': v, 'error': runs[0]['error'] or runs[1]['error'], 'runs': runs})
        print(f"{c['key']} | {c.get('name', '')} | {json.dumps([r['value'] for r in runs])[:300]} {rows[-1]['error'] or ''} {runs[0]['log']}"[:600], flush=True)
    json.dump({'environment': info, 'results': rows}, open(dest, 'w'), indent=1)
if __name__ == '__main__': main()
