// node shot.cjs <port> <script.js returning via page.evaluate steps> ; steps file exports async (page, shot) => {}
const { chromium } = require('playwright'); (async () => {
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'] }); const p = await b.newPage({ viewport: { width: 960, height: 540 } }); let err = 0;
  p.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') { if (!/GPU stall|swiftshader|GL Driver/i.test(m.text())) { err++; console.log('CONSOLE', m.type(), m.text().slice(0, 200)); } } }); p.on('pageerror', e => { err++; console.log('PAGEERR', e.message); });
  await p.goto(`http://127.0.0.1:${process.argv[2]}/tests/props/view.html`); await p.waitForFunction('window.ready', null, { timeout: 20000 });
  await require(require('path').resolve(process.argv[3]))(p, n => p.screenshot({ path: n })); console.log('console errors:', err); await b.close();
})();
