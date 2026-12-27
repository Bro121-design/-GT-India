// The daily challenge: one route a day, the same for everybody, one timed run from a standing start. A new one at midnight, Indian time.
// The leaderboard: on the public website a Supabase table (address and publishable key in index.html, see tools/leaderboard.sql); inside a claude.ai page that page's own
// shared database (claude.use('db')). Without either the times stay on this device.
const DAY = 864e5, IST = 5.5 * 36e5, FIRST = Date.UTC(2026, 11, 27) / DAY;     // challenge 1
const LOCAL = 'cgt.daily', NAME = 'cgt.name', SECRET = 'cgt.player', KEEP = 8;

const read = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } };
const write = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* storage blocked */ } };
export const cleanName = s => String(s ?? '').normalize('NFC').replace(/[\p{C}<>]/gu, '').replace(/\s+/g, ' ').trim().slice(0, 16);

/* today's challenge. Every group of five days uses all five routes, in an order that changes from group to group */
export function challenge(routes, now = Date.now()) {
  const d = Math.floor((now + IST) / DAY), n = d - FIRST, five = routes.length, g = Math.floor(n / five), pick = q => {
    const a = routes.map((_, i) => i); let s = (q * 2654435761 ^ 0x5bd1e995) >>> 0; for (let i = a.length - 1; i > 0; i--) { s = Math.imul(s ^ s >>> 15, 2246822519) + 1 >>> 0; const j = s % (i + 1);[a[i], a[j]] = [a[j], a[i]]; } return a;
  };
  const a = pick(g), prev = pick(g - 1); if (a[0] === prev[five - 1]) [a[0], a[1]] = [a[1], a[0]];             // never the same route two days running
  const route = routes[a[((n % five) + five) % five]];
  return { key: new Date(d * DAY).toISOString().slice(0, 10), no: n + 1, route, ends: (d + 1) * DAY - IST };
}

/* the public table. A player is a random secret kept on the device; everyone else only sees its hash */
class Remote {
  constructor(url, key) { this.url = url.replace(/\/$/, ''); this.key = key; this.secret = read(SECRET, ''); if (!/^[0-9a-f-]{36}$/.test(this.secret)) write(SECRET, this.secret = Remote.uuid()); }
  static uuid() { const b = crypto.getRandomValues(new Uint8Array(16)); b[6] = b[6] & 15 | 64; b[8] = b[8] & 63 | 128; const h = [...b].map(x => x.toString(16).padStart(2, '0')).join(''); return [h.slice(0, 8), h.slice(8, 12), h.slice(12, 16), h.slice(16, 20), h.slice(20)].join('-'); }
  async id() { const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(this.secret)); return [...new Uint8Array(h)].map(x => x.toString(16).padStart(2, '0')).join('').slice(0, 24); }
  async ask(path, body) {
    const stop = new AbortController(), t = setTimeout(() => stop.abort(), 20000); try {
      const r = await fetch(this.url + '/rest/v1/' + path, { method: body ? 'POST' : 'GET', signal: stop.signal, cache: 'no-store', headers: { apikey: this.key, ...(body ? { 'content-type': 'application/json' } : {}) }, body: body && JSON.stringify(body) });
      const j = await r.json(); if (!r.ok) throw { code: j?.code || String(r.status) }; return j;
    } finally { clearTimeout(t); }
  }
  rows(day) { return this.ask(`runs?day=eq.${day}&select=id,name,t,colour&order=t.asc&limit=200`); }
  post(day, t, name, colour) { return this.ask('rpc/post_run', { p_secret: this.secret, p_day: day, p_t: t, p_name: name, p_colour: colour }); }
}
const remote = () => { const m = globalThis.document?.querySelector('meta[name="cgt:board"]')?.content, [u, k] = (m || '').split(' '); return u && k && (!/^(localhost|127\.)/.test(location.hostname) || /[?&]board\b/.test(location.search)) ? new Remote(u, k) : null; };   // test runs on this computer do not write to the real table

export class Board {
  constructor() {
    this.state = 'wait';                                          // wait | live | late (nothing heard yet) | off (no shared table in this view)
    this.rows = []; this.key = ''; this.id = null; this.canPost = null; this.onChange = null; this.note = '';
    if (!read(NAME, '')) write(NAME, 'Driver ' + (1000 + Math.floor(Math.random() * 9000))); this.ready = this._connect();
  }
  get name() { return cleanName(read(NAME, '')) || 'Driver'; }
  async _connect() {
    try {
      const C = globalThis.claude; if (!C?.use) { this.net = remote(); if (!this.net) { this.state = 'off'; return false; } this.id = await this.net.id(); return true; }
      const lim = (p, ms) => Promise.race([p, new Promise(r => setTimeout(r, ms, undefined))]); setTimeout(() => { if (this.state === 'wait') { this.state = 'late'; this._tell(); } }, 10000);
      const [db, user] = await Promise.all([C.use('db'), C.use('user')]); this.db = db; this.id = user ? await lim(user.id(), 15000) || null : null;
      if (!db) { this.state = 'off'; this._tell(); return false; } if (!this.id) this.canPost = false; return true;
    } catch (e) { console.warn('leaderboard', e); this.state = 'off'; this._tell(); return false; }
  }
  _tell() { try { this.onChange?.(); } catch (e) { console.warn(e); } }

  /* follow one day's table; a second call for the same day does nothing */
  async open(day) {
    if (this.key === day.key) { if (this.net) this._pull(); return; } this.key = day.key; this.min = day.route.length / 92; this.rows = []; this._un?.(); this._un = null; if (!await this.ready || this.key !== day.key) return;
    if (this.net) { this._pull(); this.timer ||= setInterval(() => { if (!document.hidden && document.querySelector('.cg-menu, .results')) this._pull(); }, 30000); return; }
    this._un = this.db.collection('runs').where('day', '==', day.key).orderBy('t').limit(200).onSnapshot(q => {
      if (this.key !== day.key) return; this.rows = q.docs.map(d => this._row(d)).filter(Boolean); if (!q.metadata.fromCache || this.rows.length) this.state = 'live'; this._tell();
    }, e => { console.warn('leaderboard', e?.code); this.state = 'off'; this._un = null; this._tell(); });
  }
  async _pull() {
    if (this._pulling) return; this._pulling = true; const key = this.key; try { const L = await this.net.rows(key); if (key === this.key) { this.rows = L.map(v => this._row({ id: String(v.id), data: () => ({ ...v, day: key }) })).filter(Boolean); this.state = 'live'; this.miss = 0; } } catch (e) { console.warn('leaderboard', e?.code || e?.name || e); if (this.state !== 'live') this.state = 'late'; if ((this.miss = (this.miss || 0) + 1) < 5) setTimeout(() => this._pull(), 2500 * this.miss); } finally { this._pulling = false; this._tell(); }
  }
  _row(d) {                                                       // other people's data: keep only what makes sense
    const v = d.data(), t = v && +v.t; if (!v || v.day !== this.key || !(t > this.min && t < 3600)) return null;
    return { id: d.id, me: d.id === this.id, name: cleanName(v.name) || 'Driver', t, colour: /^#[0-9a-f]{6}$/i.test(v.colour) ? v.colour : '#8a8a80' };
  }
  mine(key = this.key) { const r = read(LOCAL, {})[key]; return r && r.t > 0 ? r : null; }       // this device's best for a day

  /* the table as shown: sorted, with this player's best time in it even before (or without) the network */
  table() {
    const L = this.rows.filter(r => !r.me), up = this.rows.find(r => r.me), own = this.mine(), t = Math.min(up?.t ?? 1e9, own?.t ?? 1e9);
    if (t < 1e9) L.push({ id: this.id || 'me', me: true, name: this.name, t, colour: own?.colour || up?.colour || '#f2b705', local: !up || up.t > t + .0005 });
    return L.sort((a, b) => a.t - b.t).map((r, i) => ({ ...r, pos: i + 1 }));
  }

  /* a finished run. Resolves 'posted', 'kept' (not better), 'local' (no shared table here) or 'refused' (this viewer may only read) */
  async finish(day, t, colour) {
    const all = read(LOCAL, {}), was = all[day.key]?.t; if (!(was <= t)) { all[day.key] = { t: Math.round(t * 1000) / 1000, colour }; for (const k of Object.keys(all).sort().slice(0, -KEEP)) delete all[k]; write(LOCAL, all); }
    try { for (const k of Object.keys(localStorage)) if (k.startsWith('cgt.best.day-') && k !== 'cgt.best.day-' + day.key) localStorage.removeItem(k); } catch { /* storage blocked */ } this._tell(); return this.post(day);
  }
  async post(day) {                                               // sends this device's best when it beats the one on the table. One write at a time
    if (this._busy) await this._busy; const own = this.mine(day.key); if (!own) return 'kept'; if (!await this.ready || !this.id) return 'local'; if (this.canPost === false) return 'refused';
    const up = this.key === day.key && this.rows.find(r => r.me); if (up && up.t <= own.t + .0005 && up.name === this.name) return 'kept'; let end; this._busy = new Promise(r => end = r);
    try {
      if (this.net) { await this.net.post(day.key, own.t, this.name, own.colour || '#c8161d'); await this._pull(); return 'posted'; }
      const doc = this.db.doc('runs/' + this.id), old = await doc.get(), o = old.exists ? old.data() : null, t = o && o.day === day.key && +o.t > 0 ? Math.min(+o.t, own.t) : own.t;      // another device of the same player may have been faster
      if (o && o.day > day.key) return 'kept'; await doc.set({ day: day.key, t, name: this.name, colour: own.colour || '#c8161d' }); this.canPost = true; return 'posted';
    } catch (e) { console.warn('leaderboard', e?.code || e); if (!this.net && e?.code === 'invalid_argument') { this.canPost = false; return 'refused'; } return 'local'; } finally { this._busy = null; end(); this._tell(); }
  }
  rename(s, day) { const n = cleanName(s); if (!n || n === this.name) return; write(NAME, n); this._tell(); if (this.mine(day.key)) this.post(day); }
}

export const until = (ends, now = Date.now()) => { const m = Math.max(0, Math.ceil((ends - now) / 6e4)); return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`; };
