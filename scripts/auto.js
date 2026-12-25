// Added to the runner's copy of the collector page: start the tests and send the report to the local script.
addEventListener('load', async () => {
  const to = new URLSearchParams(location.search).get('auto'); if (!to) return;
  const send = (o) => fetch(to, {method: 'POST', body: JSON.stringify(o)});
  try {
    const status = document.getElementById('status'); document.getElementById('run').click();
    const end = Date.now() + 240000;
    while (!/uploaded|Failed/.test(status.textContent) && Date.now() < end) await new Promise((r) => setTimeout(r, 300));
    if (!/uploaded/.test(status.textContent)) return send({error: 'collector did not finish: ' + status.textContent});
    const report = await (await fetch('/api/results')).json();
    const keys = [...new Set(Object.values(report.results).flat().map((r) => r.name))].sort();
    const controls = new Function('keys', await (await fetch('/controls.js')).text())(keys);
    await send({report, controls, page: {ua: navigator.userAgent, secure: isSecureContext, isolated: self.crossOriginIsolated, origin: location.origin, screen: [screen.width, screen.height, devicePixelRatio], webgl: !!document.createElement('canvas').getContext('webgl2')}});
  } catch (e) { send({error: String(e)}); }
});
