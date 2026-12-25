"""A tiny WebDriver client for safaridriver (standard library only)."""
import glob, json, os, plistlib, subprocess, time, urllib.error, urllib.request
STP = '/Applications/Safari Technology Preview.app'

class WDError(Exception):
    pass

def out(*cmd):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception as e: return f'({e})'

def plist(path):
    try:
        with open(path, 'rb') as f: d = plistlib.load(f)
        return {'short': d.get('CFBundleShortVersionString'), 'bundle': d.get('CFBundleVersion')}
    except Exception: return None

def browser_info(tp):
    """Exact versions, read from the installed files rather than from the user agent."""
    app = STP if tp else next((p for p in ('/Applications/Safari.app', '/System/Cryptexes/App/System/Applications/Safari.app') if os.path.exists(p)), '')
    wk = [f'{STP}/Contents/Frameworks/WebKit.framework/Versions/A/Resources/Info.plist'] if tp else \
         ['/System/Cryptexes/App/System/Library/StagedFrameworks/Safari/WebKit.framework/Versions/A/Resources/Info.plist', '/System/Cryptexes/OS/System/Library/Frameworks/WebKit.framework/Versions/A/Resources/Info.plist', '/System/Library/Frameworks/WebKit.framework/Versions/A/Resources/Info.plist']
    found = [p for p in wk if os.path.exists(p)] or (glob.glob(STP + '/Contents/**/WebKit.framework/Versions/A/Resources/Info.plist', recursive=True) if tp else [])
    domain = 'com.apple.SafariTechnologyPreview' if tp else 'com.apple.Safari'
    prefs = out('defaults', 'read', domain)
    return {'channel': 'tp' if tp else 'stable', 'safaridriver': out(driver_path(tp), '--version'), 'safari_app': plist(app + '/Contents/Info.plist'),
            'webkit': plist(found[0]) if found else None, 'macos': out('sw_vers', '-productVersion'), 'macos_build': out('sw_vers', '-buildVersion'), 'arch': out('uname', '-m'),
            'feature_flag_overrides': [l.strip() for l in prefs.splitlines() if 'WebKitExperimental' in l or 'WebKitInternal' in l or 'FeatureFlag' in l]}

def driver_path(tp):
    return STP + '/Contents/MacOS/safaridriver' if tp else '/usr/bin/safaridriver'

class Session:
    def __init__(self, tp, port=4460, attempts=4):
        self.tp, self.port, self.id = tp, port, None
        self.proc = subprocess.Popen([driver_path(tp), '-p', str(port)])
        time.sleep(2)
        last = None
        for attempt in range(attempts):
            for name in (['Safari Technology Preview', 'safari'] if tp else ['safari']):
                try:
                    r = self.call('POST', '/session', {'capabilities': {'alwaysMatch': {'browserName': name}}}, timeout=90)
                    self.id, self.caps = r['sessionId'], r['capabilities']; return
                except Exception as e: last = e; print('new session failed:', name, e, flush=True)
            time.sleep(3)
        self.proc.kill(); raise WDError(f'cannot start a session: {last}')
    def call(self, method, path, body=None, timeout=60):
        url = f'http://localhost:{self.port}' + (f'/session/{self.id}' if self.id else '') + path
        req = urllib.request.Request(url, method=method, data=None if body is None else json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r: return json.load(r)['value']
        except urllib.error.HTTPError as e:
            raise WDError(e.read().decode('utf-8', 'replace')[:600])
    def go(self, url, timeout=60): self.call('POST', '/url', {'url': url}, timeout)
    def js(self, script, *args, timeout=60): return self.call('POST', '/execute/sync', {'script': script, 'args': list(args)}, timeout)
    def js_async(self, script, *args, timeout=60): return self.call('POST', '/execute/async', {'script': script, 'args': list(args)}, timeout)
    def quit(self):
        try: self.call('DELETE', '', timeout=20)
        except Exception as e: print('quit:', e)
        self.proc.kill(); self.proc.wait()
