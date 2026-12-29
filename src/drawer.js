// The card builder: numbers collected from member pages, one or two people of ONE chamber, and the card drawn by
// card.js (MSCard, the same renderer as Today's example, the home "Your card" and every published card image).
// A full-screen overlay: the card as large as it fits beside (desktop) or pinned above (phone) the controls.
// Everything stays in this tab (sessionStorage, else memory) and is never sent anywhere. GA4 events carry only
// number types, counts, card sizes, the chamber and how something was done: never names, districts or ZIPs.
(function () {
  if (window.msDrawer) return;
  var me = document.currentScript, VS = (me && me.src.split('?')[1]) || '';
  if (!window.MSCard) { var s = document.createElement('script'); s.src = '/card.js?' + VS; s.onload = function () { boot(); }; document.head.append(s); } else boot();
  function boot() {
  if (window.msDrawer) return;
  var M = window.MSCard, $ = function (s, r) { return (r || document).querySelector(s); }, all = function (s, r) { return [].slice.call((r || document).querySelectorAll(s)); };
  var MAX = 3, KEY = 'drawer', LBL = M.LBL, ONE = M.KEYS, TWO = M.VS_KEYS;
  var calm = function () { return matchMedia('(prefers-reduced-motion: reduce)').matches; };
  var esc = function (t) { return String(t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var plain = function (s) { return s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(); };
  var ga = function (n, p) { try { if (window.gtag) window.gtag('event', n, p); } catch (e) {} };
  var senCode = function (c) { return /-sen-/.test(c || ''); }, chOf = function (c) { return senCode(c) ? 'S' : 'H'; };
  var CHN = { H: ['House', 'representatives', 'Pick two representatives'], S: ['Senate', 'senators', 'Pick two senators'] };
  // State: this tab only. Checked on load, so a hand-edited value can never mix chambers or hold an unknown number.
  var mem = null, S = (function () { try { return JSON.parse(sessionStorage.getItem(KEY)); } catch (e) { return null; } })() || {};
  var clean = function (l, ok) { return (Array.isArray(l) ? l : []).map(function (x) { return x && x.k ? x.k : x; }).filter(function (k, i, a) { return ok.indexOf(k) > -1 && a.indexOf(k) === i; }).slice(0, MAX); };
  S.one = clean(S.one || S.items, ONE); S.two = S.two ? clean(S.two, TWO) : null; delete S.items;
  if (!M.SIZES[S.size]) S.size = 'x';
  if (S.style !== 'big') S.style = 'full';
  if (S.ch !== 'H' && S.ch !== 'S') S.ch = S.a ? chOf(S.a) : 'H';
  ['a', 'b'].forEach(function (k) { if (typeof S[k] !== 'string' || chOf(S[k]) !== S.ch) S[k] = null; });
  if (S.b && S.b === S.a) S.b = null; if (!S.a && S.b) { S.a = S.b; S.b = null; }
  if (S.home !== 'ex') S.home = 'mine';
  var subs = [], emit = function () { var c = JSON.parse(JSON.stringify(S)); subs.forEach(function (f) { try { f(c); } catch (e) {} }); try { document.dispatchEvent(new CustomEvent('msdrawer:change')); } catch (e) {} };
  var save = function () { if (S.b && !S.two) S.two = M.VS_DEFAULT.slice(); mem = S; try { sessionStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {} emit(); };
  var D = null, data = function () {
    return D ? Promise.resolve(D) : fetch('/data/drawer.json').then(function (r) { if (!r.ok) throw 0; return r.json(); }).then(function (d) {
      Object.keys(d).forEach(function (c) { d[c].c = c; }); D = d;
      ['a', 'b'].forEach(function (k) { if (S[k] && (!D[S[k]] || !!D[S[k]][3] !== (S.ch === 'S'))) S[k] = null; }); if (!S.a && S.b) { S.a = S.b; S.b = null; } save(); return D;
    });
  };
  var who = function (c) { return c && D && D[c] ? D[c] : null; };
  var list = function () { return S.b ? (S.two || (S.two = M.VS_DEFAULT.slice())) : S.one; };   // the numbers on the card now
  var ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="6" width="18" height="13" rx="2"/><path d="M7 11h6M7 15h10"/></svg>';
  var X = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';
  var GRIP = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6h.01M15 6h.01M9 12h.01M15 12h.01M9 18h.01M15 18h.01"/></svg>';
  var shape = function (w, h) { var k = 18 / Math.max(w, h), a = w * k, b = h * k; return '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="' + (12 - a / 2) + '" y="' + (12 - b / 2) + '" width="' + a + '" height="' + b + '" rx="1.5"/></svg>'; };
  var sizeBtns = function () { return M.ORDER.map(function (z) { var q = M.SIZES[z]; return '<button type="button" data-z="' + z + '" aria-pressed="false">' + shape(q[0], q[1]) + '<span>' + q[2] + '</span><small>' + q[0] + '×' + q[1] + '</small></button>'; }).join(''); };
  // Markup
  var live = document.createElement('p'); live.className = 'dsr'; live.setAttribute('aria-live', 'polite');
  var tab = document.createElement('button'); tab.type = 'button'; tab.className = 'dtab'; tab.id = 'dtab';
  tab.setAttribute('aria-expanded', 'false'); tab.setAttribute('aria-controls', 'drawer'); tab.innerHTML = ICON + '<span class="dmk">Make a card</span><span class="dsr">Your card, numbers:</span><b class="dct">0</b>';
  var back = document.createElement('div'); back.className = 'dback'; back.hidden = true;
  var dr = document.createElement('div'); dr.className = 'drawer'; dr.id = 'drawer'; dr.hidden = true;
  dr.setAttribute('role', 'dialog'); dr.setAttribute('aria-modal', 'true'); dr.setAttribute('aria-labelledby', 'dh');
  dr.innerHTML = '<div class="dtop"><h2 id="dh">Card builder</h2><button type="button" class="dclose" aria-label="Close the card builder">' + X + '</button></div>' +
    '<div class="dpvw"><canvas class="dcv" role="img" aria-label="Card preview"></canvas></div><div class="dbody">' +
    '<section><h3>Your numbers <small class="dn"></small></h3><ol class="dlist"></ol><p class="dnote dempty">Add a number below, or tap + beside a number on a member page.</p><p class="dnote dkeys">Drag a number, or use the arrow keys on its handle, to change the order.</p>' +
    '<div class="dadd" role="group" aria-label="Add a number"></div><p class="dnote dfull">A card holds 3 numbers. Remove one to add another.</p></section>' +
    '<section><h3>Comparing</h3><div class="dch" role="group" aria-label="Chamber"><button type="button" data-ch="H" aria-pressed="false">House</button><button type="button" data-ch="S" aria-pressed="false">Senate</button></div><p class="dnote dchn"></p>' +
    '<div class="dpp"><div class="dslot" data-s="a"></div><div class="dslot" data-s="b"></div></div>' +
    '<button type="button" class="dzipt" aria-expanded="false" aria-controls="dzip">Your ZIP vs Their ZIP</button><div class="dzip" id="dzip" hidden>' +
    '<label>Your ZIP<input inputmode="numeric" maxlength="5" autocomplete="off" data-s="a"></label><label>Their ZIP<input inputmode="numeric" maxlength="5" autocomplete="off" data-s="b"></label><div class="dzhits"></div>' +
    '<p class="dnote">ZIPs stay on this device: they are not saved, not sent and never on the card.</p></div></section>' +
    '<section><h3>Card style</h3><div class="dch dst" role="group" aria-label="Card style"><button type="button" data-st="full" aria-pressed="false">All numbers</button><button type="button" data-st="big" aria-pressed="false">Big number</button></div><p class="dnote dstn"></p></section>' +
    '<section><h3>Card size</h3><div class="dsz" role="group" aria-label="Card size">' + sizeBtns() + '</div></section>' +
    '<div class="dact"><button type="button" data-do="share">Share</button><button type="button" data-do="down">Download</button></div><p class="dsay"></p></div>';
  document.body.append(live, tab, back, dr);
  var lst = $('.dlist', dr), cv = $('.dcv', dr), say = $('.dsay', dr), pane = $('.dpvw', dr);
  // Announcements: screen readers only (visually hidden live region); `show` also prints it in the builder for things a sighted person must see
  var tell = function (t, show) { live.textContent = ''; setTimeout(function () { live.textContent = t; }, 30); if (show) say.textContent = t; };
  var count = function () { var n = list().length; $('.dct', tab).textContent = n; $('.dct', tab).hidden = $('.dsr', tab).hidden = !n; $('.dmk', tab).hidden = !!n; $('.dn', dr).textContent = n + ' of ' + MAX; };
  // Your numbers: only numbers that exist for both people's chamber, so nothing is ever crossed out
  var drawList = function (focus) {
    var L = list(), pp = people(), ok = (S.b ? TWO : ONE).filter(function (k) { return !pp.length || pp.every(function (p) { return p[7] && p[7][k]; }); });   // only numbers every picked person has
    lst.innerHTML = L.map(function (k, i) { var l = LBL[k]; return '<li class="dchip" data-k="' + k + '"><button type="button" class="grip" aria-label="Move ' + l + ', number ' + (i + 1) + ' of ' + L.length + '. Use the arrow keys">' + GRIP + '</button><span class="dl"><b>' + l + '</b></span><button type="button" class="dx" aria-label="Remove ' + l + '">' + X + '</button></li>'; }).join('');
    $('.dadd', dr).innerHTML = L.length >= MAX ? '' : ok.filter(function (k) { return L.indexOf(k) < 0; }).map(function (k) { return '<button type="button" data-k="' + k + '">+ ' + LBL[k] + '</button>'; }).join('');
    $('.dempty', dr).hidden = !!L.length; $('.dkeys', dr).hidden = L.length < 2; $('.dfull', dr).hidden = L.length < MAX; count();
    if (focus) { var f = $('[data-k="' + focus[0] + '"] .' + focus[1], lst) || $('.dadd button', dr) || $('.grip', lst) || $('.dclose', dr); f.focus(); }
  };
  var move = function (i, j) { var L = list(); if (j < 0 || j >= L.length || i === j) return; var k = L.splice(i, 1)[0]; L.splice(j, 0, k); save(); drawList([k, 'grip']); draw(); tell(LBL[k] + ', number ' + (j + 1) + ' of ' + L.length); };
  lst.addEventListener('click', function (e) {
    var x = e.target.closest('.dx'); if (!x) return; var L = list(), k = x.closest('li').dataset.k, i = L.indexOf(k);
    L.splice(i, 1); save(); var nx = L[Math.min(i, L.length - 1)]; drawList(nx ? [nx, 'dx'] : ['', '']); draw(); tell(LBL[k] + ' removed. ' + L.length + ' of ' + MAX);
  });
  $('.dadd', dr).addEventListener('click', function (e) {
    var b = e.target.closest('[data-k]'); if (!b) return; var L = list(); if (L.length >= MAX) return; L.push(b.dataset.k); S.home = 'mine'; save(); drawList([b.dataset.k, 'grip']); draw();
    tell(LBL[b.dataset.k] + ' added, ' + L.length + ' of ' + MAX + '.'); ga('added_to_tray', { number_type: b.dataset.k, number_count: L.length });
  });
  lst.addEventListener('keydown', function (e) {
    var g = e.target.closest('.grip'); if (!g) return; var d = { ArrowUp: -1, ArrowLeft: -1, ArrowDown: 1, ArrowRight: 1 }[e.key]; if (!d) return;
    e.preventDefault(); var i = list().indexOf(g.parentNode.dataset.k); move(i, i + d);
  });
  var drag = null;
  lst.addEventListener('pointerdown', function (e) { var g = e.target.closest('.grip'); if (!g || list().length < 2) return; var li = g.parentNode; drag = { li: li, y: e.clientY, i: list().indexOf(li.dataset.k) }; g.setPointerCapture(e.pointerId); li.classList.add('drag'); });
  lst.addEventListener('pointermove', function (e) { if (drag) drag.li.style.transform = 'translateY(' + (e.clientY - drag.y) + 'px)'; });
  var drop = function (e) {
    if (!drag) return; var d = drag; drag = null; d.li.classList.remove('drag'); d.li.style.transform = '';
    var j = all('li', lst).filter(function (o) { if (o === d.li) return false; var r = o.getBoundingClientRect(); return r.top + r.height / 2 < e.clientY; }).length; move(d.i, j);
  };
  lst.addEventListener('pointerup', drop); lst.addEventListener('pointercancel', function () { if (drag) { drag.li.classList.remove('drag'); drag.li.style.transform = ''; drag = null; } });
  // Comparing: House or Senate, then Person A and Person B from that chamber only
  var NAMES = { a: 'Person A', b: 'Person B' }, pairWas = '';
  var face = function (p) { return p[5] ? '<img class="face" src="/photos/s/' + p[5] + '.webp" alt="" width="38" height="38">' : '<span class="face none p' + p[2] + '" aria-hidden="true">' + esc(p[6]) + '</span>'; };
  var row = function (p, extra) { return face(p) + '<span><b>' + esc(p[0]) + '</b><small>' + esc(p[4]) + (extra ? ', ' + extra : '') + '</small></span><span class="pt p' + p[2] + '">' + p[2] + '</span>'; };
  var drawCh = function () { all('.dch [data-ch]', dr).forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.ch === S.ch); }); };
  var drawSlot = function (s, focus) {
    var el = $('.dslot[data-s="' + s + '"]', dr), p = who(S[s]), n = CHN[S.ch][1];
    el.innerHTML = '<span class="dlab">' + NAMES[s] + '</span>' + (p ? '<div class="dwho">' + row(p) + '</div><button type="button" class="dchg" aria-label="Change ' + NAMES[s] + '">Change</button>'
      : '<input type="search" class="dfind" placeholder="Search ' + n + '" aria-label="' + NAMES[s] + ': search ' + n + ' by name" autocomplete="off" spellcheck="false"><ul class="dhits"></ul>');
    if (focus) $(p ? '.dchg' : '.dfind', el).focus();
  };
  var slots = function () { drawCh(); drawSlot('a'); drawSlot('b'); };
  var pick = function (s, c, focus) {
    var o = s === 'a' ? 'b' : 'a', p = who(c);
    if (c && p && !!p[3] !== (S.ch === 'S')) { tell('Pick ' + CHN[S.ch][1] + ' only.', true); return false; }   // never a representative with a senator
    if (c && c === S[o]) { tell('That is already ' + NAMES[o] + '. Pick someone else for ' + NAMES[s] + '.', true); return false; }
    S[s] = c; if (!S.a && S.b) { S.a = S.b; S.b = null; } if (c) S.home = 'mine'; $('.dchn', dr).textContent = ''; save(); drawSlot('a', focus && s === 'a'); drawSlot('b', focus && s === 'b'); drawList(); draw();
    var pr = S.a && S.b ? S.a + '|' + S.b : '';
    if (pr && pr !== pairWas) ga('compare_built', { chamber: S.ch === 'S' ? 'senate' : 'house', number_count: list().length });
    pairWas = pr; return true;
  };
  var setCh = function (ch, why) {
    if (ch === S.ch) return; S.ch = ch; S.a = S.b = null; save(); var t = (why ? why + ' ' : '') + CHN[ch][2] + '.';
    $('.dchn', dr).textContent = t; tell(t); slots(); drawList(); draw();
  };
  $('.dch', dr).addEventListener('click', function (e) { var b = e.target.closest('[data-ch]'); if (b) setCh(b.dataset.ch); });
  $('.dpp', dr).addEventListener('input', function (e) {
    var box = e.target.closest('.dfind'); if (!box) return; var hits = box.nextElementSibling, q = plain(box.value).split(/\s+/).filter(Boolean), sen = S.ch === 'S';
    if (!q.length || !D) { hits.innerHTML = ''; return; }
    var r = Object.keys(D).filter(function (c) { if (!!D[c][3] !== sen) return false; var t = plain(D[c][0] + ' ' + D[c][4]); return q.every(function (w) { return t.indexOf(w) > -1; }); }).slice(0, 6);
    hits.innerHTML = r.length ? r.map(function (c) { return '<li><button type="button" data-c="' + c + '">' + row(D[c]) + '</button></li>'; }).join('') : '<li class="dnote">No ' + (sen ? 'senator' : 'representative') + ' matches that name.</li>';
  });
  $('.dpp', dr).addEventListener('click', function (e) {
    var sl = e.target.closest('.dslot'); if (!sl) return; var s = sl.dataset.s, h = e.target.closest('[data-c]');
    if (h) pick(s, h.dataset.c, true); else if (e.target.closest('.dchg')) { S[s] = null; if (s === 'a' && S.b) { S.a = S.b; S.b = null; } save(); slots(); drawSlot(S.a ? 'b' : 'a', true); drawList(); draw(); }
  });
  // Your ZIP vs Their ZIP, from the site's own ZIP table. House: each ZIP's representative (a split ZIP asks which
  // district). Senate: the ZIP's state, then which of its two senators.
  var zt = $('.dzipt', dr), zbox = $('.dzip', dr), zh = $('.dzhits', dr);
  zt.addEventListener('click', function () { var on = zbox.hidden; zbox.hidden = !on; zt.setAttribute('aria-expanded', on); if (on) $('input', zbox).focus(); });
  var zipPeople = function (d) {   // [code, entry, note] for the chosen chamber
    if (S.ch === 'H') return d.map(function (o) { var c = o[0].toLowerCase().replace('-', ''), p = who(c); return p && !p[3] && !/^Former/.test(p[4]) ? [c, p, d.length > 1 && o[1] !== null ? (o[1] < 1 ? 'under 1% of this ZIP' : 'about ' + Math.round(o[1]) + '% of this ZIP') : ''] : null; }).filter(Boolean);
    var st = d.map(function (o) { return o[0].slice(0, 2).toLowerCase(); }).filter(function (x, i, a) { return a.indexOf(x) === i; });
    return Object.keys(D).filter(function (c) { return D[c][3] && st.some(function (x) { return c.indexOf(x + '-sen-') === 0; }) && !/^Former/.test(D[c][4]); }).map(function (c) { return [c, D[c], '']; });
  };
  zbox.addEventListener('input', function (e) {
    var box = e.target, v = box.value.replace(/\D/g, ''), s = box.dataset.s; box.value = v; zh.innerHTML = ''; if (v.length < 5) return;
    Promise.all([fetch('/data/zip/' + v[0] + '.json').then(function (r) { return r.json(); }), data()]).then(function (zz) {
      var d = zz[0][v]; if (box.value !== v) return;
      if (!d) { zh.innerHTML = '<p class="dnote">That ZIP is not in our table. Try a nearby ZIP, or search by name.</p>'; return; }
      var opts = zipPeople(d);
      if (!opts.length) { zh.innerHTML = '<p class="dnote">That seat is vacant right now.</p>'; return; }
      var go = function (c) { if (pick(s, c, false)) { box.value = ''; zh.innerHTML = ''; tell(NAMES[s] + ' set.'); (s === 'a' ? $('input[data-s="b"]', zbox) : zt).focus(); } else box.value = ''; };
      if (opts.length === 1) return go(opts[0][0]);
      zh.innerHTML = '<p class="dnote">' + (S.ch === 'S' ? 'Which senator for this ZIP? Pick one:' : 'This ZIP is split. Your street address decides. Pick one:') + '</p>' + opts.map(function (o) { return '<button type="button" data-zc="' + o[0] + '">' + row(o[1], o[2]) + '</button>'; }).join('');
      zh.onclick = function (ev) { var b = ev.target.closest('[data-zc]'); if (b) go(b.dataset.zc); };
      $('button', zh).focus();
    }).catch(function () { zh.innerHTML = '<p class="dnote">The ZIP table could not load. Please try again.</p>'; });
  });
  // Card size
  var marks = function () { all('[data-z]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.z === S.size); }); };
  // Card style: "Big number" (owner 2026-12-29) is one person and the first number only, drawn huge
  var bigOn = function () { return S.style === 'big' && people().length === 1 && list().length > 0; };
  var stMarks = function () { all('[data-st]', dr).forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.st === S.style); });
    $('.dstn', dr).textContent = S.style !== 'big' ? '' : people().length > 1 ? 'Big number shows one person. With two people the card shows all numbers.' : 'Shows your first number. Drag a number to the top to pick it.'; };
  $('.dst', dr).addEventListener('click', function (e) { var b = e.target.closest('[data-st]'); if (!b || b.dataset.st === S.style) return; S.style = b.dataset.st; save(); stMarks(); draw(); ga('card_style', { style: S.style }); });
  var setSize = function (z) { if (!M.SIZES[z]) return; S.size = z; save(); marks(); draw(); };
  $('.dsz', dr).addEventListener('click', function (e) { var b = e.target.closest('[data-z]'); if (b) setSize(b.dataset.z); });
  // The card: card.js, exactly the numbers in "Your numbers", in that order, for the people in "Comparing"
  var people = function () { return [who(S.a), who(S.b)].filter(Boolean); };
  var cd = function () { return M.card(people(), list()); };
  var label = function () { var p = people(), z = M.SIZES[S.size]; return 'Card preview, ' + z[2] + ' size: ' + (p.length ? p.map(function (x) { return x[0]; }).join(' and ') : 'nobody picked yet') + (list().length ? ', ' + list().map(function (k) { return LBL[k]; }).join(', ') : ', no numbers yet'); };
  var sharp = function (c) { return c.isConnected ? Math.min(2.5, Math.max(2, window.devicePixelRatio || 1)) : 1; };   // on-screen canvases only; downloads keep the exact size
  var paintTo = function (c) { var res = M.draw(c, cd(), S.size, { redraw: draw, scale: sharp(c), style: bigOn() ? 'big' : '' }); stMarks(); c.setAttribute('aria-label', label()); c._res = res; return res; };
  var fit = function () {   // the preview as large as it fits: desktop the left pane (wide cards up to 1100px), phones full width, tall at least 60% of the screen height
    if (dr.hidden) return; var z = M.SIZES[S.size], W = z[0], H = z[1], phone = innerWidth < 760;
    if (phone) pane.style.height = Math.round(H > W ? innerHeight * .64 + 20 : (innerWidth - 20) * H / W + 20) + 'px'; else pane.style.height = '';
    var bw = pane.clientWidth - (phone ? 20 : 48), bh = pane.clientHeight - (phone ? 20 : 48), k = Math.min(bw / W, bh / H, 1100 / W);
    cv.style.width = Math.floor(W * k) + 'px'; cv.style.height = Math.floor(H * k) + 'px';
  };
  var raf = 0, draw = function () { if (!raf) raf = requestAnimationFrame(paint); };
  var paint = function () {
    raf = 0; dr.dataset.z = S.size;
    if (!dr.hidden) { paintTo(cv); fit(); }
    home();
  };
  // Share and Download: the same canvas, at full size. Share text carries the page links (never on a comparison picture).
  var links = function () { return people().map(function (p) { return location.origin + '/c/' + p.c + '/'; }); };
  var stat = function (m) { return { method: m, card_size: S.size, card_style: bigOn() ? 'big' : 'full', number_count: list().length, people: people().length, chamber: S.ch === 'S' ? 'senate' : 'house' }; };
  var blob = function () { return new Promise(function (r) { var c = document.createElement('canvas'); paintTo(c); c.toBlob(r, 'image/png'); }); };   // a fresh canvas, so the file is the exact card size
  var act = function (d, c) {
    var L = links(); if (!L.length) { tell('Pick Person A first.', true); return; }
    if (d === 'down') return blob(c).then(function (bl) { var a = document.createElement('a'); a.href = URL.createObjectURL(bl); a.download = 'memberspending-card-' + S.size + '.png'; document.body.append(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 4e3); ga('share', stat('download')); tell('Card downloaded.', true); });
    var text = (L.length > 1 ? 'Compare: ' : 'From MemberSpending.com: ') + L.join(' ');
    var copy = function () { (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(function () { ga('share', stat('copy_link')); tell('Link copied.', true); }, function () { tell('Copy this link: ' + L.join(' '), true); }); };
    if (!navigator.share) return copy();
    blob(c).then(function (bl) {
      var f = new File([bl], 'memberspending-card.png', { type: 'image/png' }), o = navigator.canShare && navigator.canShare({ files: [f] }) ? { files: [f], text: text } : { url: L[0], text: text };
      return navigator.share(o).then(function () { ga('share', stat(o.files ? 'web_share_card' : 'web_share_link')); });
    }).catch(function (er) { if (!er || er.name !== 'AbortError') copy(); });
  };
  $('.dact', dr).addEventListener('click', function (e) { var b = e.target.closest('[data-do]'); if (b) act(b.dataset.do, cv); });
  // Open and close: a full-screen overlay sliding in from the right, focus kept inside, back to where it came from
  var how = '', outside = [], opener = null;
  var open = function (m, from) {
    if (!dr.hidden) return; how = m; opener = from || tab; outside = [].slice.call(document.body.children).filter(function (n) { return n !== dr && n !== live && !n.inert; }); outside.forEach(function (n) { n.inert = true; });
    document.documentElement.classList.add('dlock');
    dr.hidden = back.hidden = false; tab.setAttribute('aria-expanded', 'true');
    data().then(function () { drawList(); slots(); marks(); draw(); }).catch(function () { tell('The card data could not load. Please try again.', true); });
    drawList(); drawCh(); marks(); void dr.offsetWidth; dr.classList.add('open'); back.classList.add('open'); $('.dclose', dr).focus(); draw(); ga('drawer_opened', { method: m, number_count: list().length });
  };
  var close = function () {
    if (dr.hidden) return; dr.classList.remove('open'); back.classList.remove('open'); tab.setAttribute('aria-expanded', 'false'); outside.forEach(function (n) { n.inert = false; });
    document.documentElement.classList.remove('dlock'); say.textContent = '';
    home(); var yb = ex && !yc.hidden && $('.ycb', yc), to = opener && document.contains(opener) && opener.getClientRects().length ? opener : yb || tab; to.focus(); var end = function () { dr.hidden = back.hidden = true; count(); place(); home(); };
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
    if (!dr.contains(document.activeElement)) { e.preventDefault(); a.focus(); return; }
    if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); } else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
  });
  addEventListener('resize', function () { if (!dr.hidden) fit(); });
  // Swipe: from the right edge to open, to the right to close
  var sw = null;
  document.addEventListener('touchstart', function (e) { var t = e.touches[0]; sw = null; if (e.touches.length > 1) return;
    if (dr.hidden && t.clientX > innerWidth - 22) sw = { o: 1, x: t.clientX, y: t.clientY }; else if (!dr.hidden && dr.contains(e.target) && !e.target.closest('.grip,input')) sw = { o: 0, x: t.clientX, y: t.clientY }; }, { passive: true });
  document.addEventListener('touchmove', function (e) { if (!sw) return; var t = e.touches[0], dx = t.clientX - sw.x, dy = Math.abs(t.clientY - sw.y);
    if (sw.o && dx < -40 && dy < 40) { sw = null; open('swipe'); } else if (!sw.o && dx > 70 && dx > 2 * dy) { sw = null; close(); } }, { passive: true });
  // Adding a number from a member page. A page of the other chamber starts over in that chamber, with that member.
  var fly = function (from) {
    if (calm() || !from) return; var a = from.getBoundingClientRect(), b = tab.getBoundingClientRect(), d = document.createElement('span'); d.className = 'dfly'; d.style.left = a.left + a.width / 2 + 'px'; d.style.top = a.top + a.height / 2 + 'px'; document.body.append(d);
    requestAnimationFrame(function () { requestAnimationFrame(function () { d.style.transform = 'translate(' + (b.left + b.width / 2 - a.left - a.width / 2) + 'px,' + (b.top + b.height / 2 - a.top - a.height / 2) + 'px) scale(.5)'; d.style.opacity = '.2'; }); });
    setTimeout(function () { d.remove(); }, 700);
  };
  var add = function (k, c, from) {
    if (!LBL[k] || ONE.indexOf(k) < 0 || !c) return; var l = LBL[k], ch = chOf(c), note = '';
    if (ch !== S.ch) { if (S.a) note = 'Switched to the ' + CHN[ch][0] + '. '; S.ch = ch; S.a = S.b = null; S.two = null; }
    if (!S.a) S.a = c; else if (!S.b && c !== S.a) S.b = c;
    var L = list(); S.home = 'mine';
    if (L.indexOf(k) > -1) { save(); count(); tell(note + l + ' is already on your card.'); refresh(); return; }
    if (L.length >= MAX) { save(); count(); tell(note + 'Your card holds ' + MAX + ' numbers. Open it and remove one to add another.'); refresh(); return; }
    L.push(k); save(); count(); fly(from);
    if (!calm()) { tab.classList.remove('bump'); void tab.offsetWidth; tab.classList.add('bump'); }
    tell(note + l + ' added to your card, ' + L.length + ' of ' + MAX + '.'); ga('added_to_tray', { number_type: k, number_count: L.length });
    if (note) $('.dchn', dr).textContent = note + CHN[ch][2] + ' to compare.';
    refresh();
  };
  var refresh = function () { if (!dr.hidden) { drawList(); slots(); } draw(); };
  all('[data-add]').forEach(function (b) { b.hidden = false; b.setAttribute('aria-label', 'Add ' + LBL[b.dataset.add] + ' to your card'); b.addEventListener('click', function () { add(b.dataset.add, b.dataset.code, b); }); });
  tab.addEventListener('animationend', function () { tab.classList.remove('bump'); });
  // Home page: Today's example, drawn by card.js, until something is on the visitor's card; then "Your card", big
  // and live, the same card as the builder (one draw function, same state, same size).
  var ex = $('#example'), exc = ex && $('[data-example]', ex), exCode = exc && exc.dataset.example, exCv = null, yc = null, ycv = null;
  var loadExample = function () { var p = who(exCode); if (!p) return false; S.ch = p[3] ? 'S' : 'H'; S.one = (p[8] || []).filter(function (k) { return ONE.indexOf(k) > -1; }); S.a = exCode; S.b = null; S.home = 'mine'; save(); count(); return true; };
  if (ex) {
    exCv = document.createElement('canvas'); exCv.className = 'excv'; exCv.width = 1200; exCv.height = 630; exCv.setAttribute('role', 'img');
    yc = document.createElement('div'); yc.className = 'ymine'; yc.hidden = true;
    yc.innerHTML = '<div class="yz dsz" role="group" aria-label="Card size">' + sizeBtns() + '</div><div class="ycw"><button type="button" class="ycb" aria-label="Open your card in the full-screen builder"><canvas class="ycv" role="img"></canvas></button>' +
      '<div class="yact"><button type="button" data-do="share">Share</button><button type="button" data-do="down">Download</button><button type="button" data-do="full">Open full screen</button><button type="button" class="yback">Back to today\'s example</button><p class="ysay"></p></div></div>';
    $('.exw', ex).after(yc); ycv = $('.ycv', yc);
    $('.yz', yc).addEventListener('click', function (e) { var b = e.target.closest('[data-z]'); if (b) setSize(b.dataset.z); });
    $('.yact', yc).addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      if (b.classList.contains('yback')) { S.home = 'ex'; save(); home(); $('.exb', ex).focus(); return; }
      if (b.dataset.do === 'full') return data().then(function () { open('home', b); });
      say = $('.ysay', yc); act(b.dataset.do, ycv); say = $('.dsay', dr);
    });
    var ycb = $('.ycb', yc); ycb.addEventListener('click', function () { data().then(function () { open('home', ycb); }); });
  }
  var mine = function () { return S.home === 'mine' && S.a && list().length; };
  var home = function () {
    if (!ex) return; var on = !!(mine() && who(S.a));
    $('.exw', ex).hidden = on; yc.hidden = !on; $('.strip h2', ex).textContent = on ? 'Your card' : 'Today\'s example';
    var sm = $('.strip small', ex); if (sm) sm.textContent = on ? 'Live: it changes as you add, remove or reorder numbers, or change people.' : 'A share card: labels and numbers only. A different member each day.';
    ex.dataset.z = S.size; yc.dataset.z = S.size;
    if (on) { paintTo(ycv); marks(); }
    else if (D && who(exCode) && exc) {   // today's example, card.js at the link preview size, in place of the published picture of the same card
      var p = who(exCode), r = M.draw(exCv, M.card([p], p[8] || []), 'preview', { redraw: draw, scale: 2.5 }); exCv.setAttribute('aria-label', 'Share card for ' + p[0] + ', ' + p[4]);
      var im = $('img', exc); if (im) im.replaceWith(exCv);
    }
  };
  if (exc) all('[data-example]', ex).forEach(function (b) { b.addEventListener('click', function (e) {
    e.preventDefault(); data().then(function () { if (!loadExample()) return; open('example', b); refresh(); ga('example_card_opened', { number_count: list().length }); });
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
  // The tab finds its own spot: from the middle of the screen outward, the first place with no link, button, field,
  // ad, header or bottom bar under it. Checked again when scrolling stops, on resize and after a tap.
  var BUSY = 'a,button,select,input,textarea,summary,label,[role=button],[tabindex="0"],header.top,.bar5,.tape,' + AD;
  var place = function () {
    if (!dr.hidden) return; var th = tab.offsetHeight, L = innerWidth - tab.offsetWidth - 2, H = innerHeight, busy = [];
    all(BUSY).forEach(function (n) { if (tab.contains(n) || dr.contains(n)) return; var r = n.getBoundingClientRect(); if (r.width && r.height && r.right > L && r.bottom > 0 && r.top < H && getComputedStyle(n).visibility !== 'hidden') busy.push(r); });
    var c = Math.round(H / 2 - th / 2), best = null;
    for (var d = 0; d <= H && best === null; d += 6) [c - d, c + d].forEach(function (t) {
      if (best !== null || t < 4 || t + th > H - 4) return;
      if (!busy.some(function (r) { return r.top < t + th + 4 && r.bottom > t - 4; })) best = t;
    });
    // Nowhere free (a column of links down the whole edge): tuck the tab away. A swipe from the edge still opens
    // the builder, and the tab slides back in when it gets keyboard focus.
    tab.classList.toggle('dout', best === null); if (best !== null) tab.style.top = best + 'px';
    requestAnimationFrame(function () { tab.classList.add('dready'); });
  };
  var stillFree = function () {   // a cheap look under the tab where it is now
    var a = tab.getBoundingClientRect(); if (tab.classList.contains('dout')) return false;
    for (var y = a.top - 3; y <= a.bottom + 3; y += 8) for (var x = a.left + 3; x < innerWidth; x += 10) if (document.elementsFromPoint(x, y).some(function (n) { return !tab.contains(n) && n.closest && n.closest(BUSY); })) return false;
    return true;
  };
  setInterval(function () { if (dr.hidden && document.visibilityState === 'visible' && !stillFree()) place(); }, 1500);
  var later = 0, soon = function (ms) { clearTimeout(later); later = setTimeout(place, ms || 160); };
  addEventListener('scroll', function () { soon(); }, { passive: true }); addEventListener('resize', function () { soon(); });
  document.addEventListener('click', function () { soon(350); }); addEventListener('load', function () { soon(50); });
  if (document.fonts) document.fonts.ready.then(function () { soon(50); });
  place(); setTimeout(place, 1200);
  count(); hint(); window.msDrawer = { add: add, open: open, close: close, state: function () { return JSON.parse(JSON.stringify(S)); }, paint: function () { paint(); } };
  // Stable API for other parts of the site (the home page card spot). load = { chamber: 'H'|'S', people: [codes], nums: [keys] };
  // people of the other chamber are dropped, so it can never mix chambers.
  var load = function (o) {
    var ch = o.chamber === 'S' || o.chamber === 'senate' ? 'S' : o.chamber === 'H' || o.chamber === 'house' ? 'H' : chOf((o.people || [])[0]);
    var pp = (o.people || []).filter(function (c) { return typeof c === 'string' && chOf(c) === ch && (!D || (D[c] && !!D[c][3] === (ch === 'S'))); }).filter(function (c, i, a) { return a.indexOf(c) === i; }).slice(0, 2);
    S.ch = ch; S.a = pp[0] || null; S.b = pp[1] || null; S.home = 'mine';
    if (o.nums) { if (S.b) S.two = clean(o.nums, TWO); else S.one = clean(o.nums, ONE); } else if (S.b) S.two = null;
    save(); count(); refresh();
  };
  window.MSDrawer = {
    state: function () { return JSON.parse(JSON.stringify(S)); },
    on: function (fn) { if (typeof fn === 'function') subs.push(fn); },
    open: function (opts) { opts = opts || {}; return data().then(function () { if (opts.load) load(opts.load); open(opts.method || 'api', opts.from); }); },
    card: function (size) { return cd(); },
    size: function () { return S.size; }
  };
  M.ready().then(function () { if (ex) data().then(draw, function () {}); else draw(); });
  }
})();
