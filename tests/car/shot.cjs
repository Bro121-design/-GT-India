// node shot.cjs outPrefix view,view [glb]   (needs a static server on the project root at $PORT)
const { chromium } = require('playwright');
const V = { rear34: [[2.7, 1.7, 5.1], [0, .6, .2], 40], front34: [[-3.1, 1.35, -5.0], [0, .55, -.3], 40], side: [[7.5, .9, 0], [0, .62, 0], 38], chase: [[0, 2.0, 7], [0, .8, 0], 45, .15], rear: [[0, .95, 7], [0, .65, 0], 26],
  cockpit: [[.355, 1.075, .32], [.33, .92, -1.2], 68, .25], front: [[0, .9, -7.5], [0, .62, 0], 24], drs: [[1.6, 1.5, 3.9], [0, 1.1, 2.0], 32, 0, -.30], close: [[1.9, 1.25, 3.7], [.35, .75, 1.7], 38], rear12: [[.62, .78, 3.5], [.02, .36, 2.2], 48], diff: [[-.45, .42, 3.3], [-.05, .33, 2.2], 40], chase56: [[0, 2.0, 5.6], [0, .62, 0], 50], top: [[0, 8, .01], [0, 0, 0], 38] };
(async () => { const [, , out, vs, glb] = process.argv, b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: 800, height: 450 } }); const err = []; p.on('console', m => { if (m.type() == 'error' || m.type() == 'warning') err.push(m.text()); }); p.on('pageerror', e => err.push(String(e)));
  await p.goto(`http://127.0.0.1:${process.env.PORT || 8093}/tests/car/view.html${glb ? '?f=' + glb : ''}`); await p.waitForFunction('window.ready', null, { timeout: 60000 });
  if (process.env.INFO) console.log(JSON.stringify(await p.evaluate('info()')));
  for (const v of vs.split(',')) { const c = await p.evaluate(a => shot(...a), V[v]); await p.screenshot({ path: `${out}_${v}.png` }); if (process.env.INFO) console.log(v, 'draw calls', c); }
  console.log('console problems:', err.filter(e => !/GPU stall|swiftshader/i.test(e))); await b.close(); })();
