import test from 'node:test'; import assert from 'node:assert/strict';
const mem = new Map(); globalThis.localStorage = { getItem: k => mem.has(k) ? mem.get(k) : null, setItem: (k, v) => mem.set(k, String(v)), removeItem: k => mem.delete(k) };
const R = ['sector17', 'sukhna', 'grand', 'capitol', 'dakshin'].map((id, i) => ({ id, name: id, length: 4457 + i * 1000 })), D = 864e5, T0 = Date.UTC(2026, 11, 27, 6);
const { challenge, Board, cleanName, until } = await import('../../site/js/daily.js');
test('one route a day, the same all day in India, never twice running, all five in five days', () => {
  assert.equal(challenge(R, T0).no, 1); assert.equal(challenge(R, T0).key, '2026-12-27');
  assert.equal(challenge(R, Date.UTC(2026, 11, 27, 18, 29)).key, '2026-12-27'); assert.equal(challenge(R, Date.UTC(2026, 11, 27, 18, 31)).key, '2026-12-28');      // midnight in India is 18:30 UTC
  const seq = Array.from({ length: 400 }, (_, i) => challenge(R, T0 + i * D).route.id); for (let i = 1; i < 400; i++) assert.notEqual(seq[i], seq[i - 1]); for (const r of R) assert.ok(seq.filter(q => q === r.id).length === 80);
  const c = challenge(R, T0); assert.equal(c.ends, Date.UTC(2026, 11, 27, 18, 30)); assert.equal(until(c.ends, T0), '12 h 30 min');
});
// a small stand-in for the shared database, two players
function store() { const docs = new Map(), subs = new Set(); const snap = (id, v) => ({ id, exists: !!v, data: () => v }); const fire = () => subs.forEach(f => f());
  return { docs, as: (id, may = true) => ({ use: async n => n === 'user' ? { id: async () => id } : { doc: p => { const k = p.split('/')[1]; return { get: async () => snap(k, docs.get(k)), set: async v => { if (!may || k !== id) throw { code: 'invalid_argument' }; docs.set(k, v); fire(); } }; },
    collection: () => { let w; const q = { where: (f, o, v) => (w = v, q), orderBy: () => q, limit: () => q, onSnapshot: next => { const f = () => next({ metadata: { fromCache: false }, docs: [...docs].filter(([, v]) => v.day === w).sort((a, b) => a[1].t - b[1].t).map(([i, v]) => snap(i, v)) }); subs.add(f); f(); return () => subs.delete(f); } }; return q; } } }) }; }
test('two players share the table; only a better time is posted; hostile rows are dropped', async () => {
  const S = store(), day = challenge(R, T0); globalThis.claude = S.as('a'); const A = new Board(); A.rename('<b>Asha</b>  ', day); await A.open(day); assert.equal(await A.finish(day, 120.5, '#c8161d'), 'posted'); assert.equal(await A.finish(day, 130, '#c8161d'), 'kept'); assert.equal(S.docs.get('a').t, 120.5); assert.equal(S.docs.get('a').name, 'bAsha/b');
  mem.clear(); globalThis.claude = S.as('b'); const B = new Board(); await B.open(day); assert.equal(await B.finish(day, 110.25, '#0f6cb6'), 'posted'); assert.deepEqual(A.table().map(r => [r.pos, r.id, r.me]), [[1, 'b', false], [2, 'a', true]]);
  S.docs.set('x', { day: day.key, t: 1, name: 'cheat' }); S.docs.set('y', { day: day.key, t: 'NaN' }); S.docs.set('z', { day: day.key, t: 200, name: { a: 1 }, colour: 'red;x' }); await B.finish(day, 109, '#0f6cb6'); assert.deepEqual(B.table().map(r => r.id), ['b', 'a', 'z']); assert.equal(B.table()[2].colour, '#8a8a80');
});
test('a viewer who may only read keeps the time on the device', async () => {
  mem.clear(); const S = store(), day = challenge(R, T0); globalThis.claude = S.as('c', false); const w = console.warn; console.warn = () => { }; const C = new Board(); await C.open(day); assert.equal(await C.finish(day, 150, '#c8161d'), 'refused'); assert.equal(C.canPost, false); assert.equal(C.table()[0].t, 150); assert.ok(C.table()[0].local); console.warn = w;
});
test('no database at all', async () => { mem.clear(); delete globalThis.claude; const L = new Board(), day = challenge(R, T0); await L.open(day); assert.equal(await L.finish(day, 99, '#c8161d'), 'local'); assert.equal(L.state, 'off'); assert.equal(L.table().length, 1); assert.equal(cleanName('  a\u0000b   c '), 'ab c'); });
test('the public table: posts once per better run, knows its own row, survives no network', async () => {
  mem.clear(); delete globalThis.claude; const day = challenge(R, T0), calls = []; let rows = [{ id: 'x'.repeat(24), name: 'Ravi', t: 111, colour: '#0f6cb6' }], down = false; globalThis.location = { hostname: 'example.org', search: '' }; globalThis.document = { hidden: false, querySelector: q => /cgt:board/.test(q) ? { content: 'https://db.example k1' } : null }; const real = globalThis.fetch, si = globalThis.setInterval; globalThis.setInterval = () => 1;
  let me; globalThis.fetch = async (u, o) => { calls.push([o.method, u]); if (down) throw new TypeError('offline'); assert.equal(o.headers.apikey, 'k1'); if (o.method === 'POST') { const b = JSON.parse(o.body); rows = [...rows.filter(r => r.id !== me), { id: me, name: b.p_name, t: b.p_t, colour: b.p_colour }].sort((a, b) => a.t - b.t); return { ok: true, json: async () => me }; } return { ok: true, json: async () => rows }; };
  const B = new Board(); await B.ready; me = B.id; assert.match(me, /^[0-9a-f]{24}$/); assert.match(JSON.parse(mem.get('cgt.player')), /^[0-9a-f]{8}-[0-9a-f]{4}-4/); await B.open(day); assert.equal(await B.finish(day, 120.5, '#c8161d'), 'posted'); assert.deepEqual(B.table().map(r => [r.pos, r.me, r.t]), [[1, false, 111], [2, true, 120.5]]); assert.equal(await B.finish(day, 125, '#c8161d'), 'kept'); assert.equal(calls.filter(c => c[0] === 'POST').length, 1);
  const w = console.warn; console.warn = () => { }; down = true; assert.equal(await B.finish(day, 100, '#c8161d'), 'local'); assert.equal(B.table()[0].t, 100); down = false; assert.equal(await B.finish(day, 130, '#c8161d'), 'posted'); assert.equal(rows[0].t, 100); console.warn = w;
  globalThis.location.hostname = 'localhost'; const L = new Board(); await L.ready; assert.equal(L.state, 'off'); globalThis.fetch = real; globalThis.setInterval = si; delete globalThis.document;
});
