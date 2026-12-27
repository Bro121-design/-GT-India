// node tests/gfx/shot.cjs PORT name "q=high&cam=chase" [name query ...]  -> shots/gfx/name.png (one browser, sequential)
const { chromium } = require(require.resolve('playwright', { paths: ['/opt/node-tools/node_modules', process.cwd()] })); const path = require('path');
(async () => {
  const [port, ...a] = process.argv.slice(2); const [w, h] = (process.env.SIZE || '960x540').split('x').map(Number); const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'] });
  for (let i = 0; i < a.length; i += 2) {
    const p = await b.newPage({ viewport: { width: w, height: h } }); const seen = new Set(); p.on('console', m => { if (['error', 'warning'].includes(m.type())) { const t = m.text().slice(0, 1500); if (!/GPU stall|swiftshader|GL Driver Message/i.test(t) && !seen.has(t)) { seen.add(t); console.log('  [' + m.type() + ']', t); } } }); p.on('pageerror', e => console.log('  [pageerror]', e.message));
    await p.goto(`http://localhost:${port}/tests/gfx/index.html?${a[i + 1]}`); try { await p.waitForFunction('window.done', null, { timeout: 170000 }); } catch { console.log('  timeout', { timeout: 90000 }); }
    console.log(a[i], JSON.stringify(await p.evaluate('window.log'))); await p.screenshot({ path: path.join(__dirname, '../../shots/gfx', a[i] + '.png'), timeout: 120000 }); await p.close();
  } await b.close();
})();
