// node tests/car/cabin.cjs out_prefix '{"name":{...options for shot()}, ...}' [WxH] [query]     own static server, the real renderer on software GL
const { chromium } = require('playwright'), http = require('http'), fs = require('fs'), path = require('path'), root = path.join(__dirname, '../..'), [, , out, js, wh = '844x390', qs = ''] = process.argv, [W, H] = wh.split('x').map(Number);
const T = { '.js': 'text/javascript', '.html': 'text/html', '.webp': 'image/webp', '.json': 'application/json', '.png': 'image/png' }, X = process.env.GLB;
const srv = http.createServer((r, s) => { const u = decodeURIComponent(r.url.split('?')[0]), f = X && /interior\.glb$/.test(u) ? X : path.join(root, u); if (!f.startsWith(root) && f !== X || !fs.existsSync(f)) { s.writeHead(404); return s.end(); } s.writeHead(200, { 'content-type': T[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(s); }).listen(0, async () => {
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'] }); let bad = 0;
  try {
    const p = await b.newPage({ viewport: { width: W, height: H } }); p.setDefaultTimeout(100000); p.on('console', m => /error|warning/.test(m.type()) && !/ReadPixels|GPU stall/.test(m.text()) && (bad++, console.log(m.type(), m.text().slice(0, 1200)))); p.on('pageerror', e => { bad++; console.log('ERR', String(e.stack).slice(0, 600)); });
    await p.goto(`http://127.0.0.1:${srv.address().port}/tests/car/cabin.html?${qs}`); await p.waitForFunction('window.ok', null, { timeout: 100000 });
    for (const [n, o] of Object.entries(JSON.parse(js))) { console.log(n, JSON.stringify(await p.evaluate(o => { if (o.js) (0, eval)(o.js); return shot(o); }, o))); await p.screenshot({ path: `${out}${n}.png` }); }
    if (process.env.COST) console.log('cost', JSON.stringify(await p.evaluate('cost()'))); console.log('console problems', bad);
  } catch (e) { console.log('FAIL', String(e).slice(0, 500)); } await b.close(); srv.close(); process.exit(bad ? 1 : 0);
});
