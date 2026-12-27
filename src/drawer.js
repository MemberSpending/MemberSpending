// The card drawer: up to 3 numbers collected from member pages, two people to compare, a card drawn in the browser.
// Loaded by app.js only on pages with numbers to add, or once something was added in this tab.
// Everything stays in this tab (sessionStorage, else memory) and is never sent anywhere. GA4 events carry only
// number types, counts, card sizes, the House/Senate mix and how something was done: never names, districts or ZIPs.
(function () {
  if (window.msDrawer) return;
  var $ = function (s, r) { return (r || document).querySelector(s); }, all = function (s, r) { return [].slice.call((r || document).querySelectorAll(s)); };
  var MAX = 3, KEY = 'drawer', mem = null;
  var LBL = { office: 'Office spending', staff: 'Staff pay', missed: 'Missed votes', party: 'Votes with party', raised: 'Campaign money raised', salary: 'Est. salary so far' };
  var OWN = 'House and Senate offices are paid from different systems, so this compares House with House or Senate with Senate.';
  var SAME = { office: OWN, staff: OWN, party: 'Party-line votes are counted in each chamber on its own, so this compares within one chamber.' };
  var SRC = function (k, sen) { return k === 'raised' ? 'Federal Election Commission' : k === 'salary' ? 'Pay rates set by law' : k === 'office' || k === 'staff' ? (sen ? 'Secretary of the Senate' : 'U.S. House Statement of Disbursements') : sen ? 'Voteview' : 'Office of the Clerk, U.S. House'; };
  var SIZES = [['x', 'X post', 1200, 675], ['tall', 'TikTok / Reels / Shorts', 1080, 1920], ['wide', 'YouTube', 1920, 1080], ['preview', 'Link preview', 1200, 630]];
  var calm = function () { return matchMedia('(prefers-reduced-motion: reduce)').matches; };
  var esc = function (t) { return String(t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var plain = function (s) { return s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(); };
  var ga = function (n, p) { try { if (window.gtag) window.gtag('event', n, p); } catch (e) {} };
  // State: this tab only
  var S = (function () { try { return JSON.parse(sessionStorage.getItem(KEY)); } catch (e) { return null; } })() || {};
  S.items = (S.items || []).filter(function (it, i, a) { return it && LBL[it.k] && a.findIndex(function (o) { return o.k === it.k; }) === i; }).slice(0, MAX);
  if (!SIZES.some(function (z) { return z[0] === S.size; })) S.size = 'x';
  var save = function () { mem = S; try { sessionStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {} };
  var D = null, data = function () { return D ? Promise.resolve(D) : fetch('/data/drawer.json').then(function (r) { if (!r.ok) throw 0; return r.json(); }).then(function (d) { Object.keys(d).forEach(function (c) { d[c].c = c; }); return (D = d); }); };
  var who = function (c) { return c && D && D[c] ? D[c] : null; };
  var why = function (k) {
    var a = who(S.a), b = who(S.b);
    if (b && a && SAME[k] && a[3] !== b[3]) return SAME[k];
    if (a && !a[7][k]) return 'No report yet for Person A.';
    if (b && !b[7][k]) return 'No report yet for Person B.';
    return '';
  };
  var ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="6" width="18" height="13" rx="2"/><path d="M7 11h6M7 15h10"/></svg>';
  var X = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';
  var shape = function (w, h) { var k = 18 / Math.max(w, h), a = w * k, b = h * k; return '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="' + (12 - a / 2) + '" y="' + (12 - b / 2) + '" width="' + a + '" height="' + b + '" rx="1.5"/></svg>'; };
  // Markup
  var live = document.createElement('p'); live.className = 'dsr'; live.setAttribute('aria-live', 'polite');
  var tab = document.createElement('button'); tab.type = 'button'; tab.className = 'dtab'; tab.id = 'dtab';
  tab.setAttribute('aria-expanded', 'false'); tab.setAttribute('aria-controls', 'drawer'); tab.innerHTML = ICON + '<span class="dmk">Make a card</span><span class="dsr">Your card, numbers:</span><b class="dct">0</b>';
  var back = document.createElement('div'); back.className = 'dback'; back.hidden = true;
  var dr = document.createElement('div'); dr.className = 'drawer'; dr.id = 'drawer'; dr.hidden = true;
  dr.setAttribute('role', 'dialog'); dr.setAttribute('aria-modal', 'true'); dr.setAttribute('aria-labelledby', 'dh');
  dr.innerHTML = '<div class="dtop"><h2 id="dh">Your card</h2><button type="button" class="dclose" aria-label="Close">' + X + '</button></div><div class="dbody">' +
    '<section><h3>Your numbers <small class="dn"></small></h3><ol class="dlist"></ol><p class="dnote dempty">Tap + beside a number on a member page to add it here.</p><p class="dnote dkeys">Drag a number, or use the arrow keys on its handle, to change the order.</p></section>' +
    '<section><h3>Comparing</h3><div class="dpp"><div class="dslot" data-s="a"></div><div class="dslot" data-s="b"></div></div>' +
    '<button type="button" class="dzipt" aria-expanded="false" aria-controls="dzip">Your ZIP vs Their ZIP</button><div class="dzip" id="dzip" hidden>' +
    '<label>Your ZIP<input inputmode="numeric" maxlength="5" autocomplete="off" data-s="a"></label><label>Their ZIP<input inputmode="numeric" maxlength="5" autocomplete="off" data-s="b"></label><div class="dzhits"></div>' +
    '<p class="dnote">ZIPs stay on this device: they are not saved, not sent and never on the card.</p></div></section>' +
    '<section><h3>Card size</h3><div class="dsz" role="group" aria-label="Card size">' + SIZES.map(function (z) { return '<button type="button" data-z="' + z[0] + '" aria-pressed="false">' + shape(z[2], z[3]) + '<span>' + z[1] + '</span><small>' + z[2] + '×' + z[3] + '</small></button>'; }).join('') + '</div></section>' +
    '<section><h3>Preview</h3><div class="dpv"><canvas role="img" aria-label="Card preview"></canvas></div></section>' +
    '<div class="dact"><button type="button" data-do="share">Share</button><button type="button" data-do="down">Download</button><button type="button" data-do="cus" aria-expanded="false" aria-controls="dcus">Customize</button></div>' +
    '<div class="dcus" id="dcus" hidden><span>Background</span><div role="group" aria-label="Background"><button type="button" data-bg="0" aria-pressed="true">Dark</button><button type="button" data-bg="1" aria-pressed="false">Light</button></div></div>' +
    '<p class="dsay" aria-live="polite"></p></div>';
  document.body.append(live, tab, back, dr);
  var list = $('.dlist', dr), cv = $('canvas', dr), say = $('.dsay', dr), body = $('.dbody', dr);
  var tell = function (t) { (dr.hidden ? live : say).textContent = ''; setTimeout(function () { (dr.hidden ? live : say).textContent = t; }, 30); };
  // Your numbers
  // The tab: "Make a card" until something is added, then the count
  var count = function () { var n = S.items.length; $('.dct', tab).textContent = n; $('.dct', tab).hidden = $('.dsr', tab).hidden = !n; $('.dmk', tab).hidden = !!n; $('.dn', dr).textContent = n + ' of ' + MAX; };
  var drawList = function (focus) {
    list.innerHTML = S.items.map(function (it) { var r = why(it.k), l = LBL[it.k]; return '<li class="dchip' + (r ? ' off' : '') + '" data-k="' + it.k + '"><button type="button" class="grip" aria-label="Move ' + l + '. Arrow keys move it, it is number ' + (S.items.indexOf(it) + 1) + ' of ' + S.items.length + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6h.01M15 6h.01M9 12h.01M15 12h.01M9 18h.01M15 18h.01"/></svg></button><span class="dl"><b>' + l + '</b>' + (r ? '<small>Not on the card: ' + esc(r) + '</small>' : '') + '</span><button type="button" class="dx" aria-label="Remove ' + l + '">' + X + '</button></li>'; }).join('');
    $('.dempty', dr).hidden = !!S.items.length; $('.dkeys', dr).hidden = S.items.length < 2; count();
    if (focus) { var f = $('[data-k="' + focus[0] + '"] .' + focus[1], list) || $('.grip', list) || $('.dclose', dr); f.focus(); }
  };
  var move = function (i, j) { if (j < 0 || j >= S.items.length || i === j) return; var it = S.items.splice(i, 1)[0]; S.items.splice(j, 0, it); save(); drawList([it.k, 'grip']); draw(); tell(LBL[it.k] + ', number ' + (j + 1) + ' of ' + S.items.length); };
  list.addEventListener('click', function (e) {
    var x = e.target.closest('.dx'); if (!x) return; var li = x.closest('li'), i = S.items.findIndex(function (it) { return it.k === li.dataset.k; });
    S.items.splice(i, 1); save(); var nx = S.items[Math.min(i, S.items.length - 1)]; drawList(nx ? [nx.k, 'dx'] : null); if (!nx) $('.dclose', dr).focus(); draw(); tell(LBL[li.dataset.k] + ' removed. ' + S.items.length + ' of ' + MAX);
  });
  list.addEventListener('keydown', function (e) {
    var g = e.target.closest('.grip'); if (!g) return; var d = { ArrowUp: -1, ArrowLeft: -1, ArrowDown: 1, ArrowRight: 1 }[e.key]; if (!d) return;
    e.preventDefault(); var i = S.items.findIndex(function (it) { return it.k === g.parentNode.dataset.k; }); move(i, i + d);
  });
  var drag = null;
  list.addEventListener('pointerdown', function (e) { var g = e.target.closest('.grip'); if (!g || S.items.length < 2) return; var li = g.parentNode; drag = { li: li, y: e.clientY, i: S.items.findIndex(function (it) { return it.k === li.dataset.k; }) }; g.setPointerCapture(e.pointerId); li.classList.add('drag'); });
  list.addEventListener('pointermove', function (e) { if (drag) drag.li.style.transform = 'translateY(' + (e.clientY - drag.y) + 'px)'; });
  var drop = function (e) {
    if (!drag) return; var d = drag; drag = null; d.li.classList.remove('drag'); d.li.style.transform = '';
    var j = all('li', list).filter(function (o) { if (o === d.li) return false; var r = o.getBoundingClientRect(); return r.top + r.height / 2 < e.clientY; }).length; move(d.i, j);
  };
  list.addEventListener('pointerup', drop); list.addEventListener('pointercancel', function () { if (drag) { drag.li.classList.remove('drag'); drag.li.style.transform = ''; drag = null; } });
  // Person A and Person B
  var NAMES = { a: 'Person A', b: 'Person B' }, pairWas = '';
  var face = function (p) { return p[5] ? '<img class="face" src="/photos/s/' + p[5] + '.webp" alt="" width="38" height="38">' : '<span class="face none p' + p[2] + '" aria-hidden="true">' + esc(p[6]) + '</span>'; };
  var drawSlot = function (s, focus) {
    var el = $('.dslot[data-s="' + s + '"]', dr), p = who(S[s]);
    el.innerHTML = '<span class="dlab">' + NAMES[s] + '</span>' + (p ? '<div class="dwho">' + face(p) + '<span><b>' + esc(p[0]) + '</b><small>' + esc(p[4]) + '</small></span><span class="pt p' + p[2] + '">' + p[2] + '</span></div><button type="button" class="dchg" aria-label="Change ' + NAMES[s] + '">Change</button>'
      : '<input type="search" class="dfind" placeholder="Search by name" aria-label="' + NAMES[s] + ': search by name" autocomplete="off" spellcheck="false"><ul class="dhits"></ul>');
    if (focus) $(p ? '.dchg' : '.dfind', el).focus();
  };
  var pick = function (s, c, focus) {
    var o = s === 'a' ? 'b' : 'a';
    if (c && c === S[o]) { tell('That is already ' + NAMES[o] + '. Pick someone else for ' + NAMES[s] + '.'); return false; }
    S[s] = c; save(); drawSlot(s, focus); drawList(); draw();
    var a = who(S.a), b = who(S.b), pr = a && b ? S.a + '|' + S.b : '';
    if (pr && pr !== pairWas) ga('compare_built', { chamber_mix: [a, b].map(function (p) { return p[3] ? 'senate' : 'house'; }).sort().join('-'), number_count: S.items.filter(function (it) { return !why(it.k); }).length });
    pairWas = pr; return true;
  };
  $('.dpp', dr).addEventListener('input', function (e) {
    var box = e.target.closest('.dfind'); if (!box) return; var hits = box.nextElementSibling, q = plain(box.value).split(/\s+/).filter(Boolean);
    if (!q.length || !D) { hits.innerHTML = ''; return; }
    var r = Object.keys(D).filter(function (c) { var t = plain(D[c][0] + ' ' + D[c][4]); return q.every(function (w) { return t.indexOf(w) > -1; }); }).slice(0, 6);
    hits.innerHTML = r.length ? r.map(function (c) { var p = D[c]; return '<li><button type="button" data-c="' + c + '">' + face(p) + '<span><b>' + esc(p[0]) + '</b><small>' + esc(p[4]) + '</small></span><span class="pt p' + p[2] + '">' + p[2] + '</span></button></li>'; }).join('') : '<li class="dnote">No member matches that name.</li>';
  });
  $('.dpp', dr).addEventListener('click', function (e) {
    var s = e.target.closest('.dslot').dataset.s, h = e.target.closest('[data-c]');
    if (h) pick(s, h.dataset.c, true); else if (e.target.closest('.dchg')) { S[s] = null; save(); drawSlot(s, true); drawList(); draw(); }
  });
  // Your ZIP vs Their ZIP: uses the site's own ZIP table, file by first digit, the same one search uses
  var zt = $('.dzipt', dr), zbox = $('.dzip', dr), zh = $('.dzhits', dr);
  zt.addEventListener('click', function () { var on = zbox.hidden; zbox.hidden = !on; zt.setAttribute('aria-expanded', on); if (on) $('input', zbox).focus(); });
  zbox.addEventListener('input', function (e) {
    var box = e.target, v = box.value.replace(/\D/g, ''), s = box.dataset.s; box.value = v; zh.innerHTML = ''; if (v.length < 5) return;
    Promise.all([fetch('/data/zip/' + v[0] + '.json').then(function (r) { return r.json(); }), data()]).then(function (zz) { var z = zz[0];
      var d = z[v]; if (box.value !== v) return;
      if (!d) { zh.innerHTML = '<p class="dnote">That ZIP is not in our table. Try a nearby ZIP, or search by name.</p>'; return; }
      var opts = d.map(function (o) { var c = o[0].toLowerCase().replace('-', ''), p = who(c); return p && !/^Former/.test(p[4]) ? [c, p, d.length > 1 && o[1] !== null ? (o[1] < 1 ? 'under 1% of this ZIP' : 'about ' + Math.round(o[1]) + '% of this ZIP') : ''] : null; }).filter(Boolean);
      if (!opts.length) { zh.innerHTML = '<p class="dnote">That seat is vacant right now.</p>'; return; }
      var go = function (c) { if (pick(s, c, false)) { box.value = ''; zh.innerHTML = ''; tell(NAMES[s] + ' set.'); (s === 'a' ? $('input[data-s="b"]', zbox) : zt).focus(); } else box.value = ''; };
      if (opts.length === 1) return go(opts[0][0]);
      zh.innerHTML = '<p class="dnote">This ZIP is split. Your street address decides. Pick one:</p>' + opts.map(function (o) { return '<button type="button" data-zc="' + o[0] + '">' + face(o[1]) + '<span><b>' + esc(o[1][0]) + '</b><small>' + esc(o[1][4]) + (o[2] ? ', ' + o[2] : '') + '</small></span></button>'; }).join('');
      zh.onclick = function (ev) { var b = ev.target.closest('[data-zc]'); if (b) go(b.dataset.zc); };
      $('button', zh).focus();
    }).catch(function () { zh.innerHTML = '<p class="dnote">The ZIP table could not load. Please try again.</p>'; });
  });
  // Card size and background
  var marks = function () { all('.dsz button', dr).forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.z === S.size); }); all('.dcus [data-bg]', dr).forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.bg === (S.light ? '1' : '0')); }); };
  $('.dsz', dr).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; S.size = b.dataset.z; save(); marks(); draw(); });
  $('.dcus', dr).addEventListener('click', function (e) { var b = e.target.closest('[data-bg]'); if (!b) return; S.light = b.dataset.bg === '1'; save(); marks(); draw(); });
  // The card itself: drawn on a canvas at the real size of the chosen shape, shown scaled down. Labels and numbers only.
  var PAL = [{ bg: '#100f0e', edge: '#c99846', gold: '#e2be5c', txt: '#f5f5f0', mute: '#babac0', D: '#5896ff', R: '#f05454', I: '#b4b8c0' },
    { bg: '#f5f1e8', edge: '#9a6b1f', gold: '#7a5514', txt: '#16161a', mute: '#4a4a52', D: '#1d4ed8', R: '#b91c1c', I: '#4b5563' }];
  var pics = {}, pic = function (b) { if (!pics[b]) { var m = new Image(); m.onload = function () { draw(); }; m.src = '/photos/m/' + b + '.webp'; pics[b] = m; } return pics[b].complete && pics[b].naturalWidth ? pics[b] : null; };
  var shown = function () { return S.items.filter(function (it) { return !why(it.k); }); };
  var raf = 0, draw = function () { if (!raf && !dr.hidden) raf = requestAnimationFrame(paint); };
  var paint = function () {
    raf = 0; var z = SIZES.filter(function (q) { return q[0] === S.size; })[0], W = z[2], H = z[3], C = PAL[S.light ? 1 : 0], g = cv.getContext('2d');
    cv.width = W; cv.height = H; cv.parentNode.className = 'dpv dz-' + z[0];
    var ppl = [who(S.a), who(S.b)].filter(Boolean), nums = shown(), k = W / 1200;
    var sf = H > W ? [60, 150, W - 140, H - 400] : [48 * k, 32 * k, W - 48 * k, H - 32 * k], x0 = sf[0] + 24 * k, x1 = sf[2] - 24 * k, y0 = sf[1] + 20 * k, y1 = sf[3] - 20 * k;
    g.fillStyle = C.bg; g.fillRect(0, 0, W, H);
    var glow = g.createRadialGradient(W / 2, H / 2, 0, W / 2, H / 2, Math.max(W, H) * .6); glow.addColorStop(0, S.light ? 'rgba(201,152,70,.12)' : 'rgba(226,190,92,.10)'); glow.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = glow; g.fillRect(0, 0, W, H);
    g.strokeStyle = C.edge; g.lineWidth = Math.max(3, 3 * k); g.strokeRect(14 * k, 14 * k, W - 28 * k, H - 28 * k);
    var font = function (f, px, wt) { g.font = (wt || '') + ' ' + Math.round(px) + 'px ' + f; }, fit = function (t, f, px, w, wt) { font(f, px, wt); while (px > 10 && g.measureText(t).width > w) font(f, --px, wt); return px; };
    var text = function (t, x, y, col, al) { g.fillStyle = col; g.textAlign = al || 'left'; g.fillText(t, x, y); };
    g.textBaseline = 'alphabetic';
    var cols = Math.max(1, ppl.length), units = 40 + 230 + nums.length * 130 + 70, u = Math.min((x1 - x0) / (cols > 1 ? 1000 : 760), (y1 - y0) / units), top = y0 + Math.max(0, ((y1 - y0) - units * u) / 2);
    fit('MemberSpending.com', 'Inter', 24 * u, x1 - x0, '800'); text('MemberSpending.com', x0, top + 24 * u, C.gold);
    if (!ppl.length) { fit('Pick Person A', 'Anton', 60 * u, x1 - x0); text('Pick Person A', (x0 + x1) / 2, (y0 + y1) / 2, C.mute, 'center'); return; }
    var cw = (x1 - x0) / cols, cx = function (i) { return x0 + cw * i + cw / 2; }, y = top + 40 * u;
    ppl.forEach(function (p, i) {
      var r = 58 * u, c = cx(i), m = p[5] && pic(p[5]);
      g.save(); g.beginPath(); g.arc(c, y + r, r, 0, Math.PI * 2); g.closePath(); g.fillStyle = S.light ? '#e4ddcf' : '#24221f'; g.fill(); g.clip();
      if (m) { var s = (2 * r) / m.naturalWidth; g.drawImage(m, c - r, y - m.naturalHeight * s * .02, 2 * r, m.naturalHeight * s); } else { fit(p[6], 'Anton', 50 * u, 2 * r); text(p[6], c, y + r + 18 * u, C.gold, 'center'); }
      g.restore(); g.strokeStyle = C.edge; g.lineWidth = 2 * u; g.beginPath(); g.arc(c, y + r, r, 0, Math.PI * 2); g.stroke();
      fit(p[0], 'Anton', 46 * u, cw - 30 * u); text(p[0], c, y + 2 * r + 52 * u, C.txt, 'center');
      var tag = 30 * u; font('Inter', 18 * u, '600'); var sw = Math.min(g.measureText(p[4]).width, cw - 60 * u - tag), sx = c - (sw + 10 * u + tag) / 2;
      g.fillStyle = C[p[2]]; g.fillRect(sx, y + 2 * r + 68 * u, tag, tag); font('Inter', 17 * u, '800'); text(p[2], sx + tag / 2, y + 2 * r + 68 * u + 21 * u, C.bg, 'center');
      fit(p[4], 'Inter', 18 * u, sw, '600'); text(p[4], sx + tag + 10 * u, y + 2 * r + 68 * u + 21 * u, C.mute);
    });
    y += 240 * u;
    nums.forEach(function (it) {
      fit(LBL[it.k].toUpperCase(), 'Inter', 19 * u, x1 - x0, '700'); text(LBL[it.k].toUpperCase(), cols > 1 ? (x0 + x1) / 2 : cx(0), y + 18 * u, C.mute, 'center');
      ppl.forEach(function (p, i) { var n = p[7][it.k]; fit(n[0], 'Anton', 62 * u, cw - 40 * u); text(n[0], cx(i), y + 86 * u, p[2] === 'I' ? C.I : C[p[2]], 'center'); fit(n[1], 'Inter', 16 * u, cw - 40 * u, '500'); text(n[1], cx(i), y + 110 * u, C.mute, 'center'); });
      y += 130 * u;
    });
    var src = []; nums.forEach(function (it) { ppl.forEach(function (p) { var t = SRC(it.k, p[3]); if (src.indexOf(t) < 0) src.push(t); }); });
    var link = 'memberspending.com/c/' + ppl.map(function (p) { return p.c; }).join(' · /c/');
    var by = Math.min(y1, y + 30 * u);
    fit('Data: ' + (src.join(', ') || 'congress-legislators'), 'Inter', 16 * u, (x1 - x0) * .62, '500'); text('Data: ' + (src.join(', ') || 'congress-legislators'), x0, by, C.mute);
    fit(link, 'Inter', 19 * u, (x1 - x0) * .36, '700'); text(link, x1, by, C.gold, 'right');
    cv.setAttribute('aria-label', 'Card preview, ' + z[1] + ' size: ' + ppl.map(function (p) { return p[0]; }).join(' and ') + (nums.length ? ', ' + nums.map(function (it) { return LBL[it.k]; }).join(', ') : ', no numbers yet'));
  };
  // Share, Download, Customize
  var blob = function () { return new Promise(function (r) { paint(); cv.toBlob(r, 'image/png'); }); };
  var links = function () { return [who(S.a), who(S.b)].filter(Boolean).map(function (p) { return location.origin + '/c/' + p.c + '/'; }); };
  var stat = function (m) { return { method: m, card_size: S.size, number_count: shown().length, people: [S.a, S.b].filter(who).length }; };
  $('.dact', dr).addEventListener('click', function (e) {
    var b = e.target.closest('[data-do]'); if (!b) return; var d = b.dataset.do, L = links();
    if (d === 'cus') { var c = $('.dcus', dr), on = c.hidden; c.hidden = !on; b.setAttribute('aria-expanded', on); return; }
    if (!L.length) { tell('Pick Person A first.'); return; }
    if (d === 'down') return blob().then(function (bl) { var a = document.createElement('a'); a.href = URL.createObjectURL(bl); a.download = 'memberspending-card-' + S.size + '.png'; document.body.append(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 4e3); ga('share', stat('download')); tell('Card downloaded.'); });
    var copy = function () { var t = L.join(' '); (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(function () { ga('share', stat('copy_link')); tell('Link copied.'); }, function () { tell('Copy this link: ' + t); }); };
    if (!navigator.share) return copy();
    blob().then(function (bl) {
      var f = new File([bl], 'memberspending-card.png', { type: 'image/png' }), o = navigator.canShare && navigator.canShare({ files: [f] }) ? { files: [f], text: L.join(' ') } : { url: L[0], text: L.slice(1).join(' ') };
      return navigator.share(o).then(function () { ga('share', stat(o.files ? 'web_share_card' : 'web_share_link')); });
    }).catch(function (er) { if (!er || er.name !== 'AbortError') copy(); });
  });
  // Open and close
  var how = '', outside = [];
  var open = function (m) {
    if (!dr.hidden) return; how = m; outside = [].slice.call(document.body.children).filter(function (n) { return n !== dr && n !== live && !n.inert; }); outside.forEach(function (n) { n.inert = true; });
    dr.hidden = back.hidden = false; tab.setAttribute('aria-expanded', 'true'); data().then(function () { drawList(); drawSlot('a'); drawSlot('b'); marks(); draw(); }).catch(function () { tell('The card data could not load. Please try again.'); });
    drawList(); marks(); void dr.offsetWidth; dr.classList.add('open'); back.classList.add('open'); $('.dclose', dr).focus(); ga('drawer_opened', { method: m, number_count: S.items.length });
  };
  var close = function () {
    if (dr.hidden) return; dr.classList.remove('open'); back.classList.remove('open'); tab.setAttribute('aria-expanded', 'false'); outside.forEach(function (n) { n.inert = false; });
    tab.focus(); var end = function () { dr.hidden = back.hidden = true; count(); };
    if (calm()) end(); else setTimeout(end, 260);
  };
  var dragged = false, t0 = null;
  tab.addEventListener('click', function () { if (dragged) { dragged = false; return; } open('tap'); });
  tab.addEventListener('pointerdown', function (e) { t0 = e.clientX; });
  tab.addEventListener('pointermove', function (e) { if (t0 !== null && t0 - e.clientX > 30) { t0 = null; dragged = true; open('drag'); } });
  tab.addEventListener('pointerup', function () { t0 = null; setTimeout(function () { dragged = false; }, 0); });
  back.addEventListener('click', close); $('.dclose', dr).addEventListener('click', close);
  document.addEventListener('keydown', function (e) {
    if (dr.hidden) return;
    if (e.key === 'Escape') { e.preventDefault(); close(); return; }
    if (e.key !== 'Tab') return; var f = all('button,input,[tabindex="0"]', dr).filter(function (n) { return !n.disabled && n.getClientRects().length; }), a = f[0], z = f[f.length - 1];
    if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); } else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
  });
  // Swipe: from the right edge to open, to the right to close
  var sw = null;
  document.addEventListener('touchstart', function (e) { var t = e.touches[0]; sw = null; if (e.touches.length > 1) return;
    if (dr.hidden && t.clientX > innerWidth - 22) sw = { o: 1, x: t.clientX, y: t.clientY }; else if (!dr.hidden && dr.contains(e.target) && !e.target.closest('.grip,input')) sw = { o: 0, x: t.clientX, y: t.clientY }; }, { passive: true });
  document.addEventListener('touchmove', function (e) { if (!sw) return; var t = e.touches[0], dx = t.clientX - sw.x, dy = Math.abs(t.clientY - sw.y);
    if (sw.o && dx < -40 && dy < 40) { sw = null; open('swipe'); } else if (!sw.o && dx > 70 && dx > 2 * dy) { sw = null; close(); } }, { passive: true });
  // Adding a number from a member page
  var fly = function (from) {
    if (calm() || !from) return; var a = from.getBoundingClientRect(), b = tab.getBoundingClientRect(), d = document.createElement('span'); d.className = 'dfly'; d.style.left = a.left + a.width / 2 + 'px'; d.style.top = a.top + a.height / 2 + 'px'; document.body.append(d);
    requestAnimationFrame(function () { requestAnimationFrame(function () { d.style.transform = 'translate(' + (b.left + b.width / 2 - a.left - a.width / 2) + 'px,' + (b.top + b.height / 2 - a.top - a.height / 2) + 'px) scale(.5)'; d.style.opacity = '.2'; }); });
    setTimeout(function () { d.remove(); }, 700);
  };
  var add = function (k, c, from) {
    if (!LBL[k]) return; var l = LBL[k];
    if (S.items.some(function (it) { return it.k === k; })) { tell(l + ' is already on your card.'); return; }
    if (S.items.length >= MAX) { tell('Your card holds ' + MAX + ' numbers. Open it and remove one to add another.'); return; }
    S.items.push({ k: k }); if (!S.a) S.a = c; else if (!S.b && c !== S.a) S.b = c; save(); count(); fly(from);
    if (!calm()) { tab.classList.remove('bump'); void tab.offsetWidth; tab.classList.add('bump'); }
    tell(l + ' added to your card, ' + S.items.length + ' of ' + MAX + '.'); ga('added_to_tray', { number_type: k, number_count: S.items.length });
    if (!dr.hidden) { drawList(); drawSlot('a'); drawSlot('b'); draw(); }
  };
  all('[data-add]').forEach(function (b) { b.hidden = false; b.setAttribute('aria-label', 'Add ' + LBL[b.dataset.add] + ' to your card'); b.addEventListener('click', function () { add(b.dataset.add, b.dataset.code, b); }); });
  tab.addEventListener('animationend', function () { tab.classList.remove('bump'); });
  // Home page example card: opens the drawer with that member and the card's own numbers loaded
  all('[data-example]').forEach(function (b) { b.addEventListener('click', function (e) {
    e.preventDefault(); var c = b.dataset.example;
    data().then(function () { var p = who(c); if (!p) return; S.items = ['office', 'raised', 'missed'].filter(function (k) { return p[7][k]; }).map(function (k) { return { k: k }; }); S.a = c; S.b = null; save(); count(); open('example'); drawList(); drawSlot('a'); drawSlot('b'); draw(); ga('example_card_opened', { number_count: S.items.length }); });
  }); });
  // First-visit hint: once per browser, on the first page that shows a + beside a number. Only hint_seen=1 is kept.
  var seen = function () { try { return localStorage.getItem('hint_seen'); } catch (e) { return '1'; } };
  var AD = 'ins.adsbygoogle,[id^="google_ads"],iframe[src*="googlesyndication"],iframe[id^="aswift"],[data-ad-slot],.ad,.ads';
  var hint = function () {
    if (seen()) return; var btn = all('[data-add]').filter(function (b) { var r = b.getBoundingClientRect(); return r.width && r.top >= 0 && r.bottom <= innerHeight && r.left >= 0 && r.right <= innerWidth; })[0]; if (!btn) return;
    var tip = document.createElement('div'); tip.className = 'dhint'; tip.setAttribute('role', 'status'); tip.innerHTML = '<span>Tap to make a card</span><button type="button" aria-label="Close tip">' + X + '</button>'; document.body.append(tip);
    var r = btn.getBoundingClientRect(), w = tip.offsetWidth, l = Math.max(8, Math.min(r.right - w, innerWidth - w - 54)), tp = r.bottom + 10;
    tip.style.left = l + scrollX + 'px'; tip.style.top = tp + scrollY + 'px'; var tr = tip.getBoundingClientRect();
    if (all(AD).some(function (n) { var a = n.getBoundingClientRect(); return a.width && !(a.right <= tr.left || a.left >= tr.right || a.bottom <= tr.top || a.top >= tr.bottom); })) { tip.remove(); return; }
    try { localStorage.setItem('hint_seen', '1'); } catch (e) {}
    if (!calm()) btn.classList.add('dpulse'); ga('hint_shown', {});
    var y0 = scrollY, done = function () { tip.remove(); btn.classList.remove('dpulse'); removeEventListener('scroll', far); btn.removeEventListener('click', tap); };
    var far = function () { var q = btn.getBoundingClientRect(); if (Math.abs(scrollY - y0) > 120 || q.bottom < 0 || q.top > innerHeight) done(); };
    var tap = function () { ga('hint_tapped', {}); done(); };
    btn.addEventListener('click', tap); $('button', tip).addEventListener('click', done); addEventListener('scroll', far, { passive: true });
  };
  count(); hint(); window.msDrawer = { add: add, open: open, close: close };
  if (document.fonts && document.fonts.load) Promise.all([document.fonts.load('40px Anton'), document.fonts.load('700 20px Inter')]).then(draw, function () {});
})();
