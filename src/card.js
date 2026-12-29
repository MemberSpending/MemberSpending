// MSCard: the one share-card renderer. Today's example, the card builder, the home "YOUR CARD", the downloaded and
// shared image and the published /cards/member/SLUG.jpg link previews (scripts/render_cards.mjs, headless Chrome) all
// call draw(). Layout and sizes follow the owner's final spec, project/designs/MemberSpending share cards.pdf, in design
// units (wide 1672x941, tall 941x1672) scaled to the output; the 1200x630 link preview is the wide layout on a 1672x878
// canvas (the rows give up the height, nothing is stretched). Dome art on House cards, marble veins on Senate cards.
// Colours: one palette (PALETTES, PALETTE). Labels and numbers only, each with its period and source; never a
// representative with a senator.
(function (root) {
  var SIZES = { x: [1200, 675, 'X post'], tall: [1080, 1920, 'TikTok / Reels / Shorts'], wide: [1920, 1080, 'YouTube'], preview: [1200, 630, 'Link preview'] };
  var ORDER = ['x', 'tall', 'wide', 'preview'];
  var LBL = { office: 'Office spending', staff: 'Staff pay', people: 'People on staff', missed: 'Missed votes', bills: 'Bills sponsored', raised: 'Campaign money raised', salary: 'Est. salary so far', travel: 'Travel', mail: 'Mail', rent: 'Rent', equip: 'Equipment', supplies: 'Supplies', phones: 'Phones', ads: 'Ads and calls',
    party: 'Votes with party', passed: 'Bills passed House', law: 'Bills became law', cosp: 'Bills cosponsored', spent: 'Campaign money spent', cash: 'Cash on hand', pacs: 'From PACs', indiv: 'From individuals', self: 'Own money', years: 'Years in Congress', age: 'Age', awards: 'Federal awards' };
  var KEYS = ['office', 'staff', 'people', 'travel', 'mail', 'rent', 'equip', 'supplies', 'phones', 'ads', 'missed', 'party', 'bills', 'passed', 'law', 'cosp', 'raised', 'spent', 'cash', 'pacs', 'indiv', 'self', 'awards', 'salary', 'years', 'age'];   // every number a member page shows; a member only gets the ones they have
  var VS_KEYS = KEYS;
  var VS_DEFAULT = ['raised', 'missed', 'salary'];   // the owner's compare design
  var SRC = function (k, sen) {
    return /^(raised|spent|cash|pacs|indiv|self)$/.test(k) ? 'Federal Election Commission' : k === 'salary' ? 'pay rates set by law' : /^(years|age)$/.test(k) ? 'congress-legislators' : k === 'awards' ? 'USAspending.gov' : /^(bills|passed|law|cosp)$/.test(k) ? 'GovInfo bill status files'
      : /^(office|staff|people|travel|mail|rent|equip|supplies|phones|ads)$/.test(k) ? (sen ? 'Secretary of the Senate' : 'U.S. House Statement of Disbursements') : sen ? 'Voteview' : 'Office of the Clerk, U.S. House';
  };
  var NOTE = 'Not affiliated with the U.S. House or Senate', DASH = '\u2014', DOT = ' \u00b7 ';
  var FB = { bg: '#070c1f', card: '#101731', mute: '#a8b5d3', dem: '#305bff', rep: '#d9343a', ind: '#69758c' };
  var tok = null, tokens = function () {
    if (tok) return tok; tok = {}; var cs = root.getComputedStyle ? getComputedStyle(document.documentElement) : null;
    Object.keys(FB).forEach(function (k) { var v = cs && cs.getPropertyValue('--' + k).trim(); tok[k] = /^#[0-9a-f]{3,8}$/i.test(v) ? v : FB[k]; }); return tok;
  };
  var imgs = {}, img = function (url, done) {   // cached loader: the image once loaded, else null (done runs when it arrives)
    if (!url) return null; var m = imgs[url];
    if (!m) { m = imgs[url] = new Image(); m.decoding = 'async'; m.cbs = []; m.onload = m.onerror = function () { var c = m.cbs; m.cbs = []; c.forEach(function (f) { f(); }); }; m.src = url; }
    if (m.complete) return m.naturalWidth ? m : null; if (done) m.cbs.push(done); return null;
  };
  var load = function (cd, base) {   // every picture a card needs, loaded; resolves even if one fails
    var u = (cd.people || []).filter(function (p) { return p.photo; }).map(function (p) { return (base || '') + p.photo; });
    u.push((base || '') + '/card-art/' + (isSen(cd) ? 'marble' : 'dome') + '.png'); u.push((base || '') + '/card-art/logo-white.png');
    return Promise.all(u.map(function (x) { return new Promise(function (r) { if (img(x, r) || imgs[x].complete) r(); }); }));
  };
  var isSen = function (cd) { var p = cd.people || []; return p.length > 0 && p.every(function (x) { return x.sen; }); };
  // the card fonts (spec: Anton for last names and numbers, Archivo 700 for the rest), loaded by card.js on any page
  var fontsP = null, ready = function (base) {
    if (fontsP) return fontsP; if (!root.FontFace || !document.fonts) return (fontsP = Promise.resolve());
    var ff = [new FontFace('MSAnton', 'url(' + (base || '') + '/fonts/anton.woff2)'), new FontFace('MSArchivo', 'url(' + (base || '') + '/fonts/archivo-7.woff2)', { weight: '700' })];
    return (fontsP = Promise.all(ff.map(function (f) { return f.load().then(function (x) { document.fonts.add(x); }, function () {}); })).then(function () {}));
  };
  // The card's content from drawer entries ([name, url, party, senate, seat, photo id, initials, numbers, card keys], .c = code)
  // and the ordered number types. On single cards the office row carries the chamber average as its pill.
  var card = function (ppl, keys) {
    var rows = [], src = [], two = ppl.length > 1;
    if (two && ppl.some(function (p) { return !!p[3] !== !!ppl[0][3]; })) { ppl = ppl.slice(0, 1); two = false; }   // never a representative with a senator
    ppl = ppl.slice(0, 2);
    (keys || []).forEach(function (k) {
      if ((two ? VS_KEYS : KEYS).indexOf(k) < 0 || !ppl.length || rows.some(function (r) { return r.k === k; })) return;
      var r = { k: k, c: ppl.map(function (p) { var n = p[7][k]; if (n) return n.slice(0, 2); n = [DASH, '']; n.none = 1; return n; }) };
      var a = ppl[0][3] ? 'savg' : 'avg', nm = ppl[0][7];
      if (k === 'office' && !two && nm[a] && nm.office && nm.office[2] != null && nm[a][2] != null) r.avg = { sen: !!ppl[0][3], own: nm.office[2], avg: nm[a][2] };
      rows.push(r);
    });
    rows.forEach(function (r) { r.c.forEach(function (n, i) { if (n.none) return; var t = (two ? SRC(r.k, ppl[i][3]) : SRC(r.k, ppl[i][3]).replace('Federal Election Commission', 'FEC')) + (n[1] && !two ? ', ' + n[1] : ''); if (src.indexOf(t) < 0) src.push(t); }); }); src = (function (a) { var o = [], by = {}; a.forEach(function (t) { var i = t.lastIndexOf(', '), per = i > 0 && /\d{4}/.test(t.slice(i)) ? t.slice(i + 2) : '', k = per ? t.slice(0, i) : t; if (!(k in by)) { by[k] = o.length; o.push([k, []]); } if (per && o[by[k]][1].indexOf(per) < 0) o[by[k]][1].push(per); }); return o.map(function (g) { return g[1].length ? g[0] + ', ' + g[1].join(' and ') : g[0]; }); })(src);
    return { people: ppl.map(function (p) { return { name: p[0], p: p[2], sen: !!p[3], seat: p[4], photo: p[5] ? '/photos/' + p[5] + '.jpg' : '', ini: p[6], code: p.c, n: p[7] || {} }; }), rows: rows,
      link: 'memberspending.com/c/' + (ppl[0] ? ppl[0].c : ''), src: src };
  };
  // Palettes. PALETTE is the one in use (owner 2026-12-27: the gold of the designs). Party colour only on the photo ring
  // and the party square; numbers ivory (num is the one value to change).
  var PALETTES = {
    mockupGold: function () { var t = tokens(); return { bg: '#0c0b0b', glow: 'rgba(120,84,36,0.42)', frame: '#E3B04B', gold: '#E3B04B', ivory: '#F6F0E1', note: '#D5CDB9', num: '#F6F0E1',
      row: 'rgba(227,176,75,0.045)', edge: 'rgba(227,176,75,0.55)', rule: 'rgba(227,176,75,0.5)', art: '#e8bf6a', artA: 1, photoBg: '#23211d', D: t.dem, R: t.rep, I: t.ind }; },
    siteTokens: function () { var t = tokens(); return { bg: t.bg, glow: 'rgba(48,91,255,0.18)', frame: 'rgba(205,217,255,0.4)', gold: t.mute, ivory: '#ffffff', note: t.mute, num: '#ffffff',
      row: 'rgba(255,255,255,0.04)', edge: 'rgba(205,217,255,0.22)', rule: 'rgba(205,217,255,0.3)', art: '#ffffff', artA: 0.25, photoBg: t.card, D: t.dem, R: t.rep, I: t.ind }; }
  };
  var PALETTE = 'mockupGold';
  // the office pill, in words: "$48K under the House average", "$1.22M over the Senate average"
  var money = function (v) { v = Math.abs(v); return v >= 999500 ? '$' + (v / 1e6).toFixed(2) + 'M' : v >= 1000 ? '$' + Math.round(v / 1e3) + 'K' : '$' + Math.round(v); };
  var pillText = function (a) {
    var d = a.own - a.avg, w = a.sen ? 'Senate' : 'House';
    return Math.abs(d) < 500 ? 'About the ' + w + ' average' : money(d) + (d > 0 ? ' over' : ' under') + ' the ' + w + ' average';
  };
  var lastName = function (n) {
    var w = n.replace(/,/g, '').split(' ').filter(Boolean), last = w.pop() || '';
    if (/^(Jr\.?|Sr\.?|II|III|IV)$/i.test(last) && w.length) last = w.pop() + ' ' + last;
    return { first: w.join(' '), last: last.toUpperCase() };
  };
  var made = function (d) { d = d || new Date(); return 'Card made ' + ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][d.getMonth()] + ' ' + d.getDate() + ', ' + d.getFullYear(); };

  var draw = function (cv, cd, size, opt) {
    opt = opt || {}; var z = SIZES[size] || SIZES.x, W = z[0], H = z[1], tall = H > W, DW = tall ? 941 : 1672, s = W / DW, DH = Math.round(H / s), g = cv.getContext('2d');
    var C = PALETTES[opt.palette || PALETTE](), B = [], base = opt.base || '', AN = 'MSAnton, Anton, Impact, sans-serif', AR = 'MSArchivo, Archivo, Arial, sans-serif';
    var q = opt.scale || 1, PW = Math.round(W * q), PH = Math.round(H * q); if (cv.width !== PW) cv.width = PW; if (cv.height !== PH) cv.height = PH; g.setTransform(s * q, 0, 0, s * q, 0, 0);   // opt.scale: extra pixels for on-screen copies, so zooming in stays sharp; exports leave it at 1
    var pic = function (u) { return img(u, opt.redraw); };
    var F = function (px, an, sp) { g.font = (an ? '400 ' : '700 ') + px + 'px ' + (an ? AN : AR); if ('letterSpacing' in g) g.letterSpacing = sp ? (px * sp).toFixed(1) + 'px' : '0px'; };
    var tw = function (t) { return g.measureText(t).width; };
    var fit = function (t, px, floor, w, an, sp) { var p = px; F(p, an, sp); while (tw(t) > w && p > floor) F(p = Math.max(floor, p - 1), an, sp); return p; };
    // text at baseline y; its box (cap top to descent) goes into B for the checks, in design units
    var put = function (kind, t, x, y, px, col, al, an, sp) {
      F(px, an, sp); var w = tw(t), x0 = al === 'center' ? x - w / 2 : al === 'right' ? x - w : x, cap = px * (an ? .86 : .72);
      g.fillStyle = col; g.textAlign = 'left'; g.textBaseline = 'alphabetic'; g.fillText(t, x0, y);
      B.push({ kind: kind, t: t, x: x0, y: y - cap, w: w, h: cap + px * (an ? .04 : .2), px: px }); return w;
    };
    var wrap = function (t, px, w, most, sp) {
      F(px, false, sp); var ws = t.split(' '), L = [], cur = '';
      ws.forEach(function (x) { var n = cur ? cur + ' ' + x : x; if (tw(n) > w && cur) { L.push(cur); cur = x; } else cur = n; }); L.push(cur);
      if (L.length > most) { L = L.slice(0, most - 1).concat([L.slice(most - 1).join(' ')]); }
      return L;
    };
    var lfit = function (t, px, min, w, most) {   // a label in at most `most` lines, shrinking from px toward min until it fits
      for (var p = px; p >= min; p--) { var L = wrap(t, p, w, 99, .08); F(p, false, .08); if (L.length <= most && L.every(function (x) { return tw(x) <= w; })) return { L: L, px: p, ok: 1 }; }
      return { L: wrap(t, min, w, most, .08), px: min };
    };
    var rr = function (x, y, w, h, r) { g.beginPath(); if (g.roundRect) g.roundRect(x, y, w, h, r); else g.rect(x, y, w, h); };
    var panel = function (x, y, w, h, r) { rr(x, y, w, h, r || 18); g.fillStyle = C.row; g.fill(); g.lineWidth = 1.6; g.strokeStyle = C.edge; g.stroke(); B.push({ kind: 'panel', x: x, y: y, w: w, h: h }); };
    // background, warm glow, frame
    g.fillStyle = C.bg; g.fillRect(0, 0, DW, DH);
    var gl = g.createRadialGradient(DW / 2, DH * .45, 0, DW / 2, DH * .45, Math.max(DW, DH) * .62); gl.addColorStop(0, C.glow); gl.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = gl; g.fillRect(0, 0, DW, DH);
    var ppl = cd.people || [], two = ppl.length > 1, sen = isSen(cd), rows = (cd.rows || []).slice(0, 3);
    var tint = function (m) {
      var key = '_t' + C.art; if (!m[key]) { var c = document.createElement('canvas'); c.width = m.naturalWidth; c.height = m.naturalHeight; var x = c.getContext('2d'); x.drawImage(m, 0, 0); x.globalCompositeOperation = 'source-in'; x.fillStyle = C.art; x.fillRect(0, 0, c.width, c.height); m[key] = c; }
      return m[key];
    };
    var dome = function (x, y, w, h) {   // fitted in the keep-clear box, bottom aligned, fading at its foot
      var m = pic(base + '/card-art/dome.png'); B.push({ kind: 'art', x: x, y: y, w: w, h: h }); if (!m) return;
      var k = Math.min(w / m.naturalWidth, h / m.naturalHeight), dw = m.naturalWidth * k, dh = m.naturalHeight * k, dx = x + (w - dw) / 2, dy = y + h - dh;
      g.save(); g.globalAlpha = C.artA; g.drawImage(tint(m), dx, dy, dw, dh); g.restore();
    };
    var veins = function () {   // marble veins in the four corners, behind everything
      var m = pic(base + '/card-art/marble.png'); if (!m) return; var k = Math.min(DW, DH) * .5 / m.naturalWidth, w = m.naturalWidth * k, h = m.naturalHeight * k, t = tint(m);
      [[1, 1, 0, 0], [-1, 1, DW, 0], [1, -1, 0, DH], [-1, -1, DW, DH]].forEach(function (c) { g.save(); g.globalAlpha = C.artA * .5; g.translate(c[2], c[3]); g.scale(c[0], c[1]); g.drawImage(t, 0, 0, w, h); g.restore(); });
    };
    if (sen) veins();
    g.strokeStyle = C.frame; g.lineWidth = 2.5; g.strokeRect(22, 22, DW - 44, DH - 44);
    var photo = function (p, x, y, w, h, round, r) {   // cover crop, face in the upper part; 6px party ring; initials in gold Anton
      var m = p.photo && pic(base + p.photo), rad = round ? w / 2 : (r || 26);
      g.save(); rr(x, y, w, h, rad); g.fillStyle = C.photoBg; g.fill(); g.clip();
      if (m) { var k = Math.max(w / m.naturalWidth, h / m.naturalHeight), sw = w / k, sh = h / k; g.drawImage(m, (m.naturalWidth - sw) / 2, Math.max(0, (m.naturalHeight - sh) * .3), sw, sh, x, y, w, h); }
      else { var ip = Math.min(w, h) * .44; F(ip, true); g.fillStyle = C.gold; g.textAlign = 'center'; g.textBaseline = 'alphabetic'; g.fillText(p.ini || '', x + w / 2, y + h / 2 + ip * .43); g.textAlign = 'left'; }
      g.restore(); rr(x + 3, y + 3, w - 6, h - 6, Math.max(0, rad - 3)); g.lineWidth = 6; g.strokeStyle = C[p.p] || C.I; g.stroke();
      B.push({ kind: 'photo', x: x, y: y, w: w, h: h });
    };
    var logo = function (x, y, px, al, mark, k) {   // the owner's white dome, then the name all in gold (owner 2026-12-27: no colored e's on cards)
      var t = 'MemberSpending.com', an = !!mark, w = put('logo', t, -9999, -9999, px, 'rgba(0,0,0,0)', 'left', an), b = B[B.length - 1];
      var ih = px * (k || (an ? 1.3 : 1.45)), iw = ih * 191 / 240, gap = px * .3, full = w + iw + gap, s0 = al === 'center' ? x - full / 2 : al === 'right' ? x - full : x, x0 = s0 + iw + gap;
      var m = pic(base + '/card-art/logo-white.png'); if (m) g.drawImage(m, s0, y - ih, iw, ih);
      b.x = s0; b.w = full; b.y = y - ih; b.h = ih; F(px, an); g.textAlign = 'left'; g.textBaseline = 'alphabetic';
      g.fillStyle = C.gold; g.fillText(t, x0, y);
      return full; };
    // party square and role line; "Representative" shortens to "Rep." when the line would not fit, then to the seat alone
    var tag = function (p, x, y, px, bx, w, al) {
      var opts = [p.seat, p.seat.replace(/^Representative/, 'Rep.'), p.seat.split(DOT).pop()], gap = px * .4; F(px);
      var seat = opts.filter(function (t) { F(px); return bx + gap + tw(t) <= w; })[0], pp = px;
      if (!seat) { seat = opts[2]; pp = fit(seat, px, 21, w - bx - gap); }
      F(pp); var tot = bx + gap + tw(seat), x0 = al === 'center' ? x - tot / 2 : al === 'right' ? x - tot : x, by = y - pp * .72 / 2 - bx / 2;
      rr(x0 + (al === 'right' ? tot - bx : 0), by, bx, bx, bx * .18); g.fillStyle = C[p.p] || C.I; g.fill();
      var sqx = x0 + (al === 'right' ? tot - bx : 0); F(bx * .62); g.fillStyle = '#ffffff'; g.textAlign = 'center'; g.fillText(p.p, sqx + bx / 2, by + bx / 2 + bx * .62 * .36); g.textAlign = 'left';
      B.push({ kind: 'tagbox', x: sqx, y: by, w: bx, h: bx });
      put('tag', seat, al === 'right' ? x0 : x0 + bx + gap, y, pp, C.ivory, 'left');
    };
    // first name small on top, LAST NAME huge in Anton on one line (shrinks to the column, floor 60%), then the tag line
    var names = function (p, x, w, al, f, l, t, tw2) {
      var n = lastName(p.name); if (n.first) put('name', n.first, x, f[0], fit(n.first, f[1], Math.max(21, f[1] * .6), w), C.ivory, al);
      var lp = fit(n.last, l[1], l[1] * .6, w, true); if (tw(n.last) > w) lp = fit(n.last, lp, l[1] * .4, w, true);   // past the 60% floor only for the very longest names, never over the VS
      put('name', n.last, x, l[0], lp, C.ivory, al, true); tag(p, x, t[0], t[1], t[2], tw2 || w, al);
    };
    var val = function (n, x, y, px, w, al) { var p = fit(n[0], px, px * .6, w, true); return put('num', n[0], x, y, p, n.none ? C.note : C.num, al, true); };
    var label = function (r, per) { var q = r.c[0][1]; return (LBL[r.k] + (per && q && !r.c[0].none ? ' ' + q : '')).toUpperCase(); };
    var pill = function (t, x, y, maxW) {   // gold outline pill with words, top at y; two lines in a narrow tile; returns its height
      var px = fit(t, 24, 21, maxW - 40), L = [t]; if (tw(t) > maxW - 40) { L = wrap(t, 21, maxW - 40, 2); px = 21; }
      F(px); var pw = Math.max.apply(null, L.map(tw)) + 40, ph = L.length > 1 ? 76 : 50; rr(x, y, pw, ph, 25); g.lineWidth = 2; g.strokeStyle = C.gold; g.stroke();
      B.push({ kind: 'pillbox', x: x, y: y, w: pw, h: ph }); L.forEach(function (q, k) { put('pill', q, x + 20, y + ph / 2 + px * .36 + (k - (L.length - 1) / 2) * 26, px, C.ivory, 'left'); }); return ph;
    };
    var stamp = made(opt.date);
    if (!ppl.length) put('name', 'Pick Person A', DW / 2, DH / 2, 80, C.note, 'center');
    else if (two) (tall ? tallVs : wideVs)(); else if (opt.style === 'big' && rows.length) bigSingle(); else (tall ? tallSingle : wideSingle)();
    g.setTransform(1, 0, 0, 1, 0, 0);
    return { boxes: B, size: size, w: DW, h: DH, s: s, tall: tall, two: two, sen: sen };

    // Head to head, wide (spec pages 1 and 2)
    function wideVs() {
      var r = sen ? 125 : 100, cA = sen ? 196 : 446, cB = sen ? 1476 : 1495, ax = sen ? 352 : 588, bx = sen ? 1320 : 1353, vx = (ax + bx) / 2, cw = (bx - ax) / 2 - 56;
      if (!sen) dome(46, 34, 254, 318);
      photo(ppl[0], cA - r, 196 - r, 2 * r, 2 * r, true); photo(ppl[1], cB - r, 196 - r, 2 * r, 2 * r, true);
      names(ppl[0], ax, cw, 'left', [118, 43], [222, 100], [289, 30, 32], cw + 110); names(ppl[1], bx, cw, 'right', [118, 43], [222, 100], [289, 30, 32], cw + 110);
      put('vs', 'VS', vx, 222, 62, C.gold, 'center', true);
      var y0 = 363, y1 = DH - 98, gap = 15, rh = Math.min(140, (y1 - y0 - 2 * gap) / 3), n = rows.length, top = y0 + ((y1 - y0) - (n * rh + (n - 1) * gap)) / 2;
      rows.forEach(function (rw, i) {
        var y = top + i * (rh + gap), mid = y + rh / 2, vp = Math.min(118, rh - 22), by = mid + vp * .43; panel(65, y, 1542, rh);
        var L = wrap(label(rw), 33, 440, 2, .08), lp = L.length > 1 && rh < 100 ? 27 : 33; L = wrap(label(rw), lp, 440, 2, .08);
        L.forEach(function (t, j) { put('label', t, 836, mid + lp * .36 + (j - (L.length - 1) / 2) * lp * 1.2, lp, C.gold, 'center', false, .08); });
        [[0, 110, 'left'], [1, 1562, 'right']].forEach(function (q) {
          var c = rw.c[q[0]], w = val(c, q[1], by, vp, 360, q[2]);
          if (c[1] && !c.none) { var pw = fit(c[1], 26, 21, 560 - w - 120 > 60 ? 560 - w - 120 : 120); put('per', c[1], q[2] === 'left' ? q[1] + w + 18 : q[1] - w - 18, by, pw, C.note, q[2]); }
        });
      });
      logo(72, DH - 53, 40, 'left', false, .8);
      var L = wrap('Data: ' + cd.src.join(', '), 21, 1000, 2);
      L.forEach(function (x, i) { put('small', x, 1600, DH - 66 - (L.length - 1 - i) * 25, 21, C.note, 'right'); }); put('small', stamp, 1600, DH - 38, 21, C.ivory, 'right');
    }

    // Head to head, tall (spec pages 3 and 4)
    function tallVs() {
      var r = sen ? 160 : 98, cy = sen ? 330 : 595, xs = [247, 694], t = sen ? [540, 638, 690] : [755, 845, 890];
      if (!sen) { dome(320, 40, 300, 357); logo(470, 448, 41, 'center', false, .8); } else logo(470, 114, 44, 'center', false, .8);
      ppl.forEach(function (p, i) { photo(p, xs[i] - r, cy - r, 2 * r, 2 * r, true); names(p, xs[i], 400, 'center', [t[0], 41], [t[1], 84], [t[2], 28, 30]); });
      put('vs', 'VS', 470, cy + 25, 57, C.gold, 'center', true);
      var y0 = sen ? 743 : 917, y1 = 1555, gap = 15, n = rows.length, rh = Math.min(sen ? 260 : 205, (y1 - y0 - 2 * gap) / 3), top = y0 + ((y1 - y0) - (n * rh + (n - 1) * gap)) / 2;
      rows.forEach(function (rw, i) {
        var y = top + i * (rh + gap), lp = fit(label(rw), 30, 22, 760, false, .08), vp = Math.min(sen ? 136 : 104, rh - 120), ly = y + 26 + lp * .72, vy = ly + 22 + vp * .86;
        panel(53, y, 835, rh, 20); put('label', label(rw), 470, ly, lp, C.gold, 'center', false, .08);
        rw.c.forEach(function (c, j) { val(c, xs[j], vy, vp, 380, 'center'); if (c[1] && !c.none) put('per', c[1], xs[j], vy + 38, fit(c[1], 25, 21, 390), C.note, 'center'); });
      });
      var L = wrap('Data: ' + cd.src.join(', '), 21, 840, 2);
      L.forEach(function (x, i) { put('small', x, 470, 1600 - (L.length - 1 - i) * 25, 21, C.note, 'center'); }); put('small', stamp, 470, 1628, 21, C.ivory, 'center');
    }

    // Single member, wide (spec pages 5 and 6): the numbers as tiles side by side (1 to 3)
    function wideSingle() {
      var p = ppl[0], nx = sen ? 72 : 330, ph = Math.min(590, DH - 64 - 287);
      if (!sen) dome(47, 40, 246, 310);
      photo(p, 1171, 64, 430, ph, false, 26);
      var k = DH < 941 ? 30 : 0;   // the link preview is 63 units shorter: the name block gives up 30 of it
      names(p, nx, 1141 - 30 - nx, 'left', [106, 41], [273 - k, 172 - k], [334 - k, 36, 40]);
      var ty = 373 - k, th = DH - 265 - ty, n = Math.max(1, rows.length), gap = 17, tW = (1141 - 72 - gap * (n - 1)) / n;
      rows.forEach(function (rw, i) {
        var x = 72 + i * (tW + gap), iw = tW - 64, per = !!rw.avg && n < 3, has = !rw.avg && rw.c[0][1] && !rw.c[0].none;
        var lf = k && lfit(label(rw, per), 33, 26, iw, 1); if (!lf || !lf.ok) lf = lfit(label(rw, per), 33, 24, iw, 2); var L = lf.L, lh = lf.px * 1.2; panel(x, ty, tW, th, 20);
        L.forEach(function (t, j) { put('label', t, x + 32, ty + 56 + j * lh, lf.px, C.gold, 'left', false, .08); });
        var foot = rw.avg ? (F(24), tw(pillText(rw.avg)) > iw - 40 ? 92 : 66) : has ? 56 : 0, room = th - (56 + (L.length - 1) * lh + 30) - foot - 24, vp = Math.min(128, room / .86), vy = ty + 56 + (L.length - 1) * lh + 30 + vp * .86;
        val(rw.c[0], x + 32, vy, vp, iw, 'left');
        if (rw.avg) pill(pillText(rw.avg), x + 32, vy + 18, iw);
        else if (has) put('per', rw.c[0][1], x + 32, vy + 48, fit(rw.c[0][1], 26, 21, iw), C.note, 'left');
      });
      g.fillStyle = C.rule; g.fillRect(72, DH - 227, 1528, 2);
      put('link', cd.link, 72, DH - 174, 41, C.ivory, 'left');
      var L = wrap('Data: ' + cd.src.join('; '), 21, 1000, 2), dn = (L.length - 1) * 22; L.forEach(function (x, i) { put('small', x, 72, DH - 131 + i * 25, 21, C.note, 'left'); });
      var w1 = put('small', NOTE + DOT, 72, DH - 100 + dn, 21, C.note, 'left'); put('small', stamp, 72 + w1, DH - 100 + dn, 21, C.ivory, 'left');
      logo(1600, DH - 96, 53, 'right', true);
    }

    // Big number (owner 2026-12-29, after the feed images he sent): one member, ONE number (the first row) in huge type, the
    // portrait in a big circle, the label with its period, and for office spending a plain line that staff salaries are in
    // it (a big office total often just means a big staff). Same palette, frame, source line, link, note and logo.
    function bigSingle() {
      var p = ppl[0], rw = rows[0], n = rw.c[0], num = n[0], m = /^\$([\d,]+)$/.exec(num), v = m ? +m[1].replace(/,/g, '') : 0, big = v >= 1000 ? money(v) : num;
      var dol = function (t) { var x = /^\$([\d,]+)$/.exec(t || ''); return x ? +x[1].replace(/,/g, '') : 0; };
      var raw = p.n && p.n[rw.k] && p.n[rw.k][2]; if (raw > 0 && /^\$/.test(num)) v = raw;   // the exact amount when the data has it
      var exact = v >= 1000 && /^\$/.test(num) ? '$' + Math.round(v).toLocaleString('en-US') : '';
      var fair = exact && exact !== big ? 'Exact total ' + exact + '.' : '', st = p.n && p.n.staff;
      if (rw.k === 'office') fair += (fair ? ' ' : '') + (st && dol(st[0]) && v && st[1] === n[1] ? 'Includes ' + st[0] + ' in staff pay (' + Math.round(dol(st[0]) / v * 100) + '%).'
        : st && st[2] > 0 && st[2] <= 100 ? 'Includes staff pay: ' + st[2] + '% of office spending in ' + st[1] + '.' : 'Includes staff pay.');   // never a share across different months: the staff share is for its own months, named
      var lab = label(rw, true), full = p.name, one = SRC(rw.k, p.sen), srcs = cd.src.filter(function (t) { return t.indexOf(one) === 0 || t.indexOf(one.replace('Federal Election Commission', 'FEC')) === 0; });
      if (!srcs.length) srcs = cd.src;   // only the source of the one number shown
      if (!tall) {
        var r = DH < 941 ? 270 : 300, cy = 64 + r + (DH < 941 ? 0 : 14); photo(p, 342 - r, cy - r, 2 * r, 2 * r, true);
        var x = 720, w = 1600 - x, lf = lfit(lab, 36, 26, w, 2), y = 150 + (DH < 941 ? 0 : 20);
        lf.L.forEach(function (t, j) { put('label', t, x, y + j * lf.px * 1.2, lf.px, C.gold, 'left', false, .08); }); y += (lf.L.length - 1) * lf.px * 1.2;
        var vp = fit(big, DH < 941 ? 250 : 280, 140, w, true); y += 30 + vp * .86; put('num', big, x, y, vp, n.none ? C.note : C.num, 'left', true);
        y += 92; put('name', full, x, y, fit(full, 62, 36, w, true), C.ivory, 'left', true);
        tag(p, x, y + 52, 30, 34, w, 'left'); y += 52;
        if (fair) wrap(fair, 26, w, 2).forEach(function (t, j) { y += j ? 32 : 50; put('per', t, x, y, fit(t, 26, 21, w), C.note, 'left'); });
        g.fillStyle = C.rule; g.fillRect(72, DH - 227, 1528, 2);
        put('link', cd.link, 72, DH - 174, 41, C.ivory, 'left');
        var L = wrap('Data: ' + srcs.join('; '), 21, 1000, 2), dn = (L.length - 1) * 22; L.forEach(function (t, i) { put('small', t, 72, DH - 131 + i * 25, 21, C.note, 'left'); });
        var w1 = put('small', NOTE + DOT, 72, DH - 100 + dn, 21, C.note, 'left'); put('small', stamp, 72 + w1, DH - 100 + dn, 21, C.ivory, 'left');
        logo(1600, DH - 96, 53, 'right', true);
        return;
      }
      photo(p, 470 - 290, 100, 580, 580, true);
      var lf2 = lfit(lab, 36, 26, 820, 2), ty = 780;
      lf2.L.forEach(function (t, j) { put('label', t, 470, ty + j * lf2.px * 1.2, lf2.px, C.gold, 'center', false, .08); }); ty += (lf2.L.length - 1) * lf2.px * 1.2;
      var tp = fit(big, 290, 140, 820, true); ty += 34 + tp * .86; put('num', big, 470, ty, tp, n.none ? C.note : C.num, 'center', true);
      ty += 92; put('name', full, 470, ty, fit(full, 66, 36, 820, true), C.ivory, 'center', true);
      tag(p, 470, ty + 56, 32, 36, 820, 'center'); ty += 56;
      if (fair) wrap(fair, 28, 800, 2).forEach(function (t, j) { ty += j ? 36 : 60; put('per', t, 470, ty, fit(t, 28, 21, 820), C.note, 'center'); });
      logo(470, 1478, 54, 'center', true, 1);
      var L2 = wrap('Data: ' + srcs.join('; '), 21, 840, 2);
      put('link', cd.link, 470, 1545 - (L2.length - 1) * 25, fit(cd.link, 30, 24, 820), C.ivory, 'center'); L2.forEach(function (t, i) { put('small', t, 470, 1583 - (L2.length - 1 - i) * 25, 21, C.note, 'center'); });
      F(21); var a1 = tw(NOTE + DOT), b1 = tw(stamp), x1 = 470 - (a1 + b1) / 2; put('small', NOTE + DOT, x1, 1611, 21, C.note, 'left'); put('small', stamp, x1 + a1, 1611, 21, C.ivory, 'left');
    }

    // Single member, tall (spec pages 7 and 8): one row per number, label left, value right
    function tallSingle() {
      var p = ppl[0], y;
      if (!sen) { dome(320, 40, 300, 357); logo(470, 457, 57, 'center', true, 1); photo(p, 330, 486, 280, 280, false, 26); y = 766; }
      else { logo(470, 115, 62, 'center', true, 1); photo(p, 240, 147, 460, 560, false, 28); y = 707; }
      names(p, 470, 800, 'center', [y + 60, 41], [y + 179, 120], [y + 239, 32, 36]);
      var y0 = y + 282, y1 = 1480, n = Math.max(2, rows.length), gap = 18, rh = (y1 - y0 - gap * (n - 1)) / n, top = y0 + ((y1 - y0) - (rows.length * rh + (rows.length - 1) * gap)) / 2;
      rows.forEach(function (rw, i) {
        var ry = top + i * (rh + gap), has = !rw.avg && rw.c[0][1] && !rw.c[0].none, lf = lfit(label(rw, !!rw.avg), 30, 22, 330, 2), L = lf.L, extra = rw.avg ? 62 : has ? 38 : 0;
        panel(56, ry, 829, rh, 20);
        var lh = lf.px * 1.2, lt = ry + (rh - (L.length * lh - lh + lf.px * .72) - extra) / 2 + lf.px * .72;
        L.forEach(function (t, j) { put('label', t, 104, lt + j * lh, lf.px, C.gold, 'left', false, .08); });
        var ve = lt + (L.length - 1) * lh;
        if (rw.avg) pill(pillText(rw.avg), 104, ve + 16, 400); else if (has) put('per', rw.c[0][1], 104, ve + 38, fit(rw.c[0][1], 25, 21, 330), C.note, 'left');
        var vp = Math.min(110, (rh - 30) / .86); F(vp, true); val(rw.c[0], 849, ry + rh / 2 + vp * .43, vp, rw.avg ? 840 - 104 - 330 : 400, 'right');
      });
      var L = wrap('Data: ' + cd.src.join('; '), 21, 840, 2);
      put('link', cd.link, 470, 1545 - (L.length - 1) * 25, fit(cd.link, 30, 24, 820), C.ivory, 'center'); L.forEach(function (x, i) { put('small', x, 470, 1583 - (L.length - 1 - i) * 25, 21, C.note, 'center'); });
      F(21); var a = tw(NOTE + DOT), b = tw(stamp), x0 = 470 - (a + b) / 2; put('small', NOTE + DOT, x0, 1611, 21, C.note, 'left'); put('small', stamp, x0 + a, 1611, 21, C.ivory, 'left');
    }
  };

  // Checks in design units: text inside the frame, nothing under 21, no text over another box.
  var problems = function (res) {
    var P = [], W = res.w, H = res.h, bx = res.boxes, txt = bx.filter(function (b) { return b.t !== undefined; });
    txt.forEach(function (b) {
      if (b.x < 26 || b.y < 26 || b.x + b.w > W - 26 || b.y + b.h > H - 24) P.push(res.size + ': "' + b.t + '" leaves the frame');
      if (b.px < 20.9) P.push(res.size + ': "' + b.t + '" is under 21px');
    });
    var inside = function (a, b) { return a.x >= b.x - 1 && a.y >= b.y - 1 && a.x + a.w <= b.x + b.w + 1 && a.y + a.h <= b.y + b.h + 1; };
    for (var i = 0; i < bx.length; i++) for (var j = i + 1; j < bx.length; j++) {
      var a = bx[i], b = bx[j]; if (a.t === undefined && b.t === undefined) continue;
      if ((a.kind === 'panel' || a.kind === 'pillbox') && inside(b, a) || (b.kind === 'panel' || b.kind === 'pillbox') && inside(a, b)) continue;
      if (a.x < b.x + b.w - 1 && b.x < a.x + a.w - 1 && a.y < b.y + b.h - 1 && b.y < a.y + a.h - 1) P.push(res.size + ': "' + (a.t || a.kind) + '" overlaps "' + (b.t || b.kind) + '"');
    }
    return P;
  };
  // the smallest text on the card in output px; times (shown width / output width) for screen px
  var smallest = function (res) { var v = res.boxes.filter(function (b) { return b.px; }).map(function (b) { return b.px * res.s; }); return Math.min.apply(null, v); };
  root.MSCard = { PALETTES: PALETTES, PALETTE: PALETTE, pillText: pillText, SIZES: SIZES, ORDER: ORDER, LBL: LBL, KEYS: KEYS, VS_KEYS: VS_KEYS, VS_DEFAULT: VS_DEFAULT, SRC: SRC,
    card: card, draw: draw, problems: problems, smallest: smallest, ready: ready, load: load, img: img, tokens: tokens, made: made };
})(window);
