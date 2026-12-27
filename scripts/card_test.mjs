// One-command test of src/card.js (replaces `python3 scripts/cards.py test`): draws every size for the named members
// plus the hard cases (longest names, initials, House and Senate pairs, missing values) in headless Chrome and fails on
// text outside the frame, overlapping boxes or text under 21 design units. Reports the smallest text as shown on a
// 375px-wide phone (owner: the design proportions win, so this is a report, not a failure). Also checks the card uses the
// mockupGold palette and that the four sizes differ. PNGs go to the folder; design-<n>.png are the eight spec pages.
// Usage: node scripts/card_test.mjs [folder] [codes...]   (after a build: reads site/)
import fs from 'fs'; import path from 'path'; import http from 'http'; import os from 'os'; import { spawn } from 'child_process';
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..'), SITE = path.join(ROOT, 'site'), OUT = process.argv[2] || '/tmp/card-preview';
const CODES = process.argv.slice(3).length ? process.argv.slice(3) : ['al04', 'mi07', 'ca-sen-schiff', 'tn03'];
fs.mkdirSync(OUT, { recursive: true });
const D = JSON.parse(fs.readFileSync(path.join(SITE, 'data/drawer.json')));
const cur = c => !/^Former/.test(D[c][4]), house = Object.keys(D).filter(c => !D[c][3] && cur(c)), sen = Object.keys(D).filter(c => D[c][3] && cur(c));
const long = L => [...L].sort((a, b) => D[b][0].length - D[a][0].length)[0], noPic = house.find(c => !D[c][5]);
const cases = CODES.map(c => ({ n: c, ppl: [c], keys: D[c][8] }));
cases.push({ n: 'long-house', ppl: [long(house)], keys: ['office', 'missed', 'raised'] }, { n: 'long-senate', ppl: [long(sen)], keys: ['office', 'people', 'bills'] },
  { n: 'initials', ppl: [noPic], keys: ['staff', 'people', 'bills'] }, { n: 'pair-house', ppl: ['az03' in D ? 'az03' : house[0], long(house)], keys: ['raised', 'missed', 'bills'] },
  { n: 'pair-senate', ppl: [sen[0], long(sen)], keys: ['office', 'staff', 'bills'] }, { n: 'one-number', ppl: [house[5]], keys: ['bills'] });
// the eight pages of the spec (MemberSpending share cards.pdf), one chamber per comparison
const hp = ['az03' in D ? 'az03' : house[0], 'al04'], sp = ['ga-sen-warnock' in D ? 'ga-sen-warnock' : sen[0], 'ca-sen-schiff'];
const DES = [[1, hp, ['raised', 'missed', 'salary'], 'wide'], [2, sp, ['raised', 'missed', 'salary'], 'wide'], [3, hp, ['raised', 'missed', 'salary'], 'tall'], [4, sp, ['raised', 'missed', 'salary'], 'tall'],
  [5, ['al04'], ['office', 'raised'], 'wide'], [6, ['ca-sen-schiff'], ['office', 'raised'], 'wide'], [7, ['mi07'], ['office', 'raised'], 'tall'], [8, ['ca-sen-schiff'], ['office', 'raised'], 'tall']];
const TYPES = { '.css': 'text/css', '.js': 'text/javascript; charset=utf-8', '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2' };
const srv = http.createServer((q, r) => { const u = decodeURIComponent(q.url.split('?')[0]);
  if (u === '/__t') { r.writeHead(200, { 'Content-Type': 'text/html' }); return r.end('<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="/style.css"><script src="/card.js"></script><canvas id="c"></canvas>'); }
  const f = path.join(SITE, path.normalize(u)); if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); });
await new Promise(r => srv.listen(0, '127.0.0.1', r));
const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'drawer-chrome-')), DP = 9900 + Math.floor(Math.random() * 90);
const chrome = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', `--remote-debugging-port=${DP}`, `--user-data-dir=${prof}`, '--no-first-run', 'about:blank'], { stdio: 'ignore' });
const wait = ms => new Promise(r => setTimeout(r, ms)); let t;
for (let i = 0; i < 60 && !t; i++) { await wait(250); try { t = (await (await fetch(`http://127.0.0.1:${DP}/json`)).json()).find(x => x.type === 'page'); } catch (e) {} }
const ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const P = {}; ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id && P[d.id]) P[d.id](d); };
const cmd = (method, params = {}) => new Promise(r => { P[++id] = r; ws.send(JSON.stringify({ id, method, params })); });
const ev = async x => { const r = await cmd('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true }); if (r.result.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0, 600)); return r.result.result.value; };
await cmd('Page.navigate', { url: `http://127.0.0.1:${srv.address().port}/__t` }); for (let i = 0; i < 50; i++) { await wait(100); if (await ev('!!window.MSCard').catch(() => false)) break; }
await ev('MSCard.ready()'); const fails = [], seen = {}, small375 = {};
const render = (codes, keys, z, pal) => ev(`(async () => { const cv = document.getElementById('c'), E = ${JSON.stringify(codes.map(k => [...D[k]]))}, C = ${JSON.stringify(codes)};
  E.forEach((e, i) => e.c = C[i]); const cd = MSCard.card(E, ${JSON.stringify(keys)}); await MSCard.load(cd); const res = MSCard.draw(cv, cd, '${z}', { palette: '${pal}' });
  return { p: MSCard.problems(res), s: MSCard.smallest(res), w: cv.width, h: cv.height, png: cv.toDataURL('image/png').split(',')[1], rows: cd.rows.map(r => r.k) }; })()`);
for (const c of cases) for (const z of ['x', 'tall', 'wide', 'preview']) {
  const r = await render(c.ppl, c.keys, z, 'mockupGold'); fs.writeFileSync(`${OUT}/${c.n}-${z}.png`, Buffer.from(r.png, 'base64')); seen[z] = r.w + 'x' + r.h;
  const at375 = r.s * 375 / r.w; small375[z] = Math.min(small375[z] || 99, at375);
  console.log((r.p.length ? 'FAIL ' : 'ok   ') + `${c.n} ${z} rows=${r.rows.join(',')} smallest at 375px=${at375.toFixed(1)}px` + (r.p.length ? '\n     ' + r.p.slice(0, 8).join('\n     ') : ''));
  if (r.p.length) fails.push(c.n + ' ' + z);
}
for (const [n, codes, keys, z] of DES) {
  const r = await render(codes, keys, z, 'mockupGold'); fs.writeFileSync(`${OUT}/design-${n}.png`, Buffer.from(r.png, 'base64'));
  const q = await render(codes, keys, z, 'siteTokens'); fs.writeFileSync(`${OUT}/design-${n}-site.png`, Buffer.from(q.png, 'base64'));
  console.log((r.p.length ? 'FAIL ' : 'ok   ') + `design page ${n} rows=${r.rows.join(',')}` + (r.p.length ? '\n     ' + r.p.slice(0, 8).join('\n     ') : ''));
  if (r.p.length) fails.push('design ' + n);
}
const pal = await ev(`MSCard.PALETTE + ' ' + MSCard.PALETTES[MSCard.PALETTE]().gold`); if (pal !== 'mockupGold #E3B04B') fails.push('palette is ' + pal);
const src = fs.readFileSync(path.join(ROOT, 'src/card.js'), 'utf8'); if (!/var PALETTE = 'mockupGold';/.test(src)) fails.push('cards do not use the mockupGold palette');
console.log('palette', pal, '\nsmallest text at 375px wide (px):', JSON.stringify(Object.fromEntries(Object.entries(small375).map(([k, v]) => [k, +v.toFixed(1)]))));
const sizes = Object.values(seen); if (new Set(sizes).size !== 4) fails.push('sizes not distinct: ' + sizes);
console.log('sizes', JSON.stringify(seen), fails.length ? `\n${fails.length} FAILED: ${fails.join(', ')}` : '\nall passed');
chrome.kill(); srv.close(); setTimeout(() => { fs.rmSync(prof, { recursive: true, force: true }); process.exit(fails.length ? 1 : 0); }, 400);
