// Published share cards: /cards/member/SLUG.jpg (1200x630), drawn by src/card.js in headless Chrome, the same
// renderer the card builder uses. Called by build_site.py after site/data/drawer.json is written.
// Cached in data/build/cards/img/ by a hash of the card's data, card.js, the art and the photo's time; only changed
// cards are drawn. JPEG at falling quality until it is 140 KB or less. If Chrome is missing or fails, the cached
// JPEGs are kept and a warning is printed: the daily build never breaks on this.
// Usage: node scripts/render_cards.mjs SITE_DIR   (env CHROME = path to a Chrome or Chromium binary)
import fs from 'fs'; import path from 'path'; import http from 'http'; import crypto from 'crypto'; import { spawn } from 'child_process'; import os from 'os';
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..'), SITE = path.resolve(process.argv[2] || 'site');
const BLD = path.join(ROOT, 'data/build/cards'), CACHE = path.join(BLD, 'img'), OUT = path.join(SITE, 'cards/member'), HASHES = path.join(CACHE, 'hashes.json');
fs.mkdirSync(CACHE, { recursive: true }); fs.mkdirSync(OUT, { recursive: true });
const T0 = Date.now(), D = JSON.parse(fs.readFileSync(path.join(SITE, 'data/drawer.json'))), DEFS = JSON.parse(fs.readFileSync(path.join(BLD, 'defs.json')));
const sha = b => crypto.createHash('sha1').update(b).digest('hex');
const eng = sha(fs.readFileSync(path.join(ROOT, 'src/card.js')) + fs.readFileSync(path.join(ROOT, 'src/card-art/dome.png')) + fs.readFileSync(path.join(ROOT, 'src/card-art/logo-white.png')) + fs.readFileSync(path.join(ROOT, 'src/card-art/marble.png')) + (String(fs.readFileSync(path.join(ROOT, 'src/style.css'))).match(/:root\{[^}]*\}/) || [''])[0] + fs.readFileSync(path.join(SITE, 'fonts/inter.woff2')).length + fs.readFileSync(path.join(SITE, 'fonts/anton.woff2')).length);   // tokens and fonts, not the whole stylesheet
const old = fs.existsSync(HASHES) ? JSON.parse(fs.readFileSync(HASHES)) : {}, now = {}, todo = [];
for (const c of Object.keys(DEFS)) {
  const slug = DEFS[c].slug, e = D[c]; if (!e) continue; const ph = e[5] ? path.join(ROOT, 'data/raw/photos', e[5] + '.jpg') : '';
  const h = sha(eng + JSON.stringify(e) + (ph && fs.existsSync(ph) ? fs.statSync(ph).mtimeMs : '')); now[slug] = h;
  if (old[slug] !== h || !fs.existsSync(path.join(CACHE, slug + '.jpg'))) todo.push({ c, slug });
}
const keep = () => { let n = 0; for (const s of Object.keys(now)) { const f = path.join(CACHE, s + '.jpg'); if (fs.existsSync(f)) { fs.copyFileSync(f, path.join(OUT, s + '.jpg')); n++; } } return n; };
const done = (msg, ok) => { const n = keep(); console.log(`cards: ${msg}; ${n} of ${Object.keys(now).length} published from data/build/cards/img (${((Date.now() - T0) / 1000).toFixed(1)} s)`); process.exit(0); };
if (!todo.length) done('nothing changed');
const BIN = [process.env.CHROME, '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser'].find(b => b && fs.existsSync(b));
if (!BIN) { console.warn('WARNING cards: no Chrome found, kept the cached card images'); done(`${todo.length} not redrawn`); }
// a tiny server for the built site plus the render page (never written to site/)
const TYPES = { '.css': 'text/css', '.js': 'text/javascript; charset=utf-8', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.woff2': 'font/woff2', '.json': 'application/json' };
const PAGE = '<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="/style.css"><script src="/card.js"></script><canvas id="c"></canvas>';
const srv = http.createServer((q, r) => { const u = decodeURIComponent(q.url.split('?')[0]);
  if (u === '/__render') { r.writeHead(200, { 'Content-Type': 'text/html' }); return r.end(PAGE); }
  const f = path.join(SITE, path.normalize(u)); if (!f.startsWith(SITE) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); });
await new Promise(r => srv.listen(0, '127.0.0.1', r)); const PORT = srv.address().port;
const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'ms-cards-')), DP = 9300 + Math.floor(Math.random() * 600);
const chrome = spawn(BIN, ['--headless=new', `--remote-debugging-port=${DP}`, `--user-data-dir=${prof}`, '--no-first-run', '--no-sandbox', '--hide-scrollbars', 'about:blank'], { stdio: 'ignore' });
const fail = m => { console.warn('WARNING cards: ' + m + ', kept the cached card images'); try { chrome.kill(); } catch (e) {} srv.close(); fs.rmSync(prof, { recursive: true, force: true }); done(`${todo.length} not redrawn`); };
const wait = ms => new Promise(r => setTimeout(r, ms)); setTimeout(() => fail('timed out'), 15 * 60e3).unref();
let t; for (let i = 0; i < 60 && !t; i++) { await wait(250); try { t = (await (await fetch(`http://127.0.0.1:${DP}/json`)).json()).find(x => x.type === 'page'); } catch (e) {} }
if (!t) fail('Chrome did not start');
const ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; }).catch(() => fail('no DevTools connection'));
let id = 0; const P = {}; ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id && P[d.id]) P[d.id](d); };
const cmd = (method, params = {}) => new Promise(r => { P[++id] = r; ws.send(JSON.stringify({ id, method, params })); });
const ev = async x => { const r = await cmd('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true }); if (r.error || r.result.exceptionDetails) throw new Error(JSON.stringify(r.error || r.result.exceptionDetails).slice(0, 300)); return r.result.result.value; };
try {
  await cmd('Page.enable'); await cmd('Page.navigate', { url: `http://127.0.0.1:${PORT}/__render` });
  for (let i = 0; i < 80; i++) { await wait(100); if (await ev('!!window.MSCard').catch(() => false)) break; }
  await ev('MSCard.ready()');
  const bad = [];
  for (let i = 0; i < todo.length; i += 25) {
    const part = todo.slice(i, i + 25).map(o => ({ ...o, e: D[o.c] }));
    const got = await ev(`(async L => { const cv = document.getElementById('c'), out = [];
      for (const o of L) { o.e.c = o.c; const cd = MSCard.card([o.e], o.e[8]); await MSCard.load(cd); const res = MSCard.draw(cv, cd, 'preview');
        let q = .92, u; do { u = cv.toDataURL('image/jpeg', q); q -= .06; } while (u.length * .75 > 140000 && q > .3);
        out.push({ slug: o.slug, b64: u.split(',')[1], p: MSCard.problems(res) }); }
      return out; })(${JSON.stringify(part)})`);
    for (const g of got) { fs.writeFileSync(path.join(CACHE, g.slug + '.jpg'), Buffer.from(g.b64, 'base64')); if (g.p.length) bad.push(g.slug + ': ' + g.p.join('; ')); }
  }
  for (const o of todo) old[o.slug] = now[o.slug];
  fs.writeFileSync(HASHES, JSON.stringify(old));
  if (bad.length) console.warn(`WARNING cards: layout problems on ${bad.length} cards, first: ${bad[0]}`);
} catch (e) { fail('render failed (' + e.message.slice(0, 200) + ')'); }
try { chrome.kill(); } catch (e) {} srv.close(); setTimeout(() => fs.rmSync(prof, { recursive: true, force: true }), 500);
await wait(600); done(`${todo.length} drawn`);
