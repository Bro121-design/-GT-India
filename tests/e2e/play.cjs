// Plays the real game headless: node tests/e2e/play.cjs <port> <scenario> [quality] [WxH]
// software GL here: good for correctness and pictures, never for fps.
const { chromium } = require('playwright'), http = require('http'), fs = require('fs'), path = require('path');
const [port = '8300', scen = 'menu', q = 'low', size = '960x540'] = process.argv.slice(2), root = path.join(__dirname, process.env.DIST ? '../../dist' : '../../site'), out = path.join(__dirname, '../../shots/e2e/');
const MT = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.woff2': 'font/woff2', '.webp': 'image/webp', '.jpg': 'image/jpeg', '.png': 'image/png' };
const srv = http.createServer((r, s) => { const f = path.join(root, decodeURIComponent(r.url.split('?')[0]).replace(/\/$/, '/index.html')); if (/world\/index\.js$/.test(f) && !fs.existsSync(f)) { s.writeHead(200, { 'content-type': 'text/javascript' }); return fs.createReadStream(path.join(__dirname, 'stubworld.js')).pipe(s); } if (!f.startsWith(root) || !fs.existsSync(f)) { s.writeHead(404); return s.end(); } s.writeHead(200, { 'content-type': MT[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(s); }).listen(+port);
(async () => {
  const [w, h] = size.split('x').map(Number), t0 = Date.now(), el = () => ((Date.now() - t0) / 1000).toFixed(1) + 's', touch = /phone/.test(scen);
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'] });
  const c = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, hasTouch: touch, isMobile: touch }), p = await c.newPage(), log = [];
  p.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') log.push(m.type() + ': ' + m.text().slice(0, 300)); }); p.on('pageerror', e => log.push('PAGEERROR ' + String(e.stack).slice(0, 500))); p.on('requestfailed', r => log.push('FAILED ' + r.url())); p.on('response', r => { if (r.status() >= 400) log.push(r.status() + ' ' + r.url()); });
  await p.addInitScript(q => { try { localStorage.setItem('cgt.settings', JSON.stringify({ v: 1, quality: q.q, fullscreen: false, mode: q.mode, routeId: 'sector17', laps: 1, rivals: 3, })); localStorage.setItem('cgt.hour', { night: 21, noon: 12.5, low: 16.8 }[q.time]); } catch { } }, { q, mode: /free/.test(scen) ? 'free' : 'daily', time: /night/.test(scen) ? 'night' : /noon/.test(scen) ? 'noon' : 'low', weather: /wet/.test(scen) ? 'wet' : /fog/.test(scen) ? 'fog' : 'dry' });
  const shot = async n => { await p.screenshot({ path: out + `${scen}-${q}-${n}.png`, timeout: 60000 }); console.log('shot', n, el()); };
  try {
    await p.goto(`http://localhost:${port}/`); await p.waitForFunction(() => globalThis.__gt?.ready || globalThis.__gt?.errors.length, null, { timeout: 150000, polling: 500 }); console.log('ready', el(), await p.evaluate(() => __gt.errors));
    if (/^menu/.test(scen) || touch) await shot('menu');
    if (!/^menu/.test(scen)) {
      const mode = /daily/.test(scen) ? 'daily' : 'free';
      const res = await p.evaluate(async ({ mode, q, touch, scen }) => {
        const G = __gt; G.stop(); const r = G.gfx.render.bind(G.gfx); G.real = r; G.gfx.render = () => { };
        document.querySelector('.cg-menu .drive').click(); for (let i = 0; i < 200 && !G.session(); i++) await new Promise(r => setTimeout(r, 100)); if (!G.session()) throw new Error('Drive button did not start a session');
        const rt = G.city.routes[0]; if (mode === 'free') G.car.reset(rt.points[0], rt.points[1], Math.atan2(-(rt.points[2] - rt.points[0]), -(rt.points[3] - rt.points[1])), 0);
        G.ai = new G.Phys.AIDriver(mode === 'daily' ? G.session().o.route : G.city.routes[0], { skill: .7 }); G.autopilot = (car, dt) => G.ai.drive(car, dt); const t = performance.now(); let top = 0;
        for (let i = 0; i < 60 * 24; i++) { G.frame(1 / 60, 0); top = Math.max(top, G.car.state.kmh); if (i % 20 === 0) await new Promise(r => setTimeout(r)); }
        const s = G.car.state; return { ms: Math.round(performance.now() - t), top: Math.round(top), kmh: Math.round(s.kmh), x: Math.round(s.x), z: Math.round(s.z), road: G.city.nearestRoad(s.x, s.z, 50), race: G.session().raceState && (({ phase, position, lap, distance, time }) => ({ phase, position, lap, distance, time }))(G.session().raceState) };
      }, { mode, q, touch, scen }); console.log(JSON.stringify(res), el());
      for (const cam of ['chase', 'cockpit']) { const inf = await p.evaluate(cam => { const G = __gt; G.gfx.render = G.real; G.cam.mode = G.cam.modes.indexOf(cam); G.cam.first = true; G.gfx.renderer.info.autoReset = false; G.gfx.renderer.info.reset(); G.frame(1 / 60, 0); const i = G.gfx.renderer.info; return { calls: i.render.calls, tris: i.render.triangles, geo: i.memory.geometries, tex: i.memory.textures, programs: i.programs.length }; }, cam); console.log(cam, JSON.stringify(inf)); await shot(cam); if (touch) break; }
    }
    console.log('page errors', await p.evaluate(() => __gt.errors));
  } catch (e) { console.log('TEST FAILED', String(e).slice(0, 400)); try { await p.screenshot({ path: out + scen + '-fail.png', timeout: 20000 }); } catch { } }
  console.log('console:', [...new Set(log)].slice(0, 25).join('\n')); await b.close(); srv.close(); process.exit(0);
})();
