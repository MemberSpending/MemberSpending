// Search, sortable tables, list filter, birth-year line. Every page also works without this file.
(function () {
  var $ = function (s, r) { return (r || document).querySelector(s); }, all = function (s, r) { return [].slice.call((r || document).querySelectorAll(s)); };
  var plain = function (s) { return s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(); };
  var cache = {}, load = function (u) { return cache[u] || (cache[u] = fetch(u).then(function (r) { if (!r.ok) throw 0; return r.json(); }).catch(function (e) { delete cache[u]; throw e; })); };
  // A photo that fails to load is tried again, up to twice.
  var again = function (m) { var n = +(m.dataset.n || 0); if (n < 2) { m.dataset.n = n + 1; setTimeout(function () { m.src = m.src.split('?')[0] + '?' + (n + 1); }, 600 * (n + 1)); } };
  document.addEventListener('error', function (e) { if (e.target.tagName === 'IMG') again(e.target); }, true);
  all('img').forEach(function (m) { if (m.complete && m.src && !m.naturalWidth && m.loading !== 'lazy') again(m); });
  var pause = $('#pause');
  if (pause) pause.addEventListener('click', function () { var on = pause.parentNode.classList.toggle('stop'); pause.setAttribute('aria-pressed', on); pause.textContent = on ? 'Play' : 'Pause'; });
  var box = $('#find');
  if (box) {
    var hits = $('#hits'), run = 0;
    var row = function (href, a, b, img) { var li = document.createElement('li'), l = document.createElement(href ? 'a' : 'p'), s = document.createElement('span'); if (href) l.href = href; if (img !== undefined) { var p = document.createElement(img ? 'img' : 'i'); p.className = 'face'; if (img) { p.src = '/photos/s/' + img + '.webp'; p.alt = ''; } else { p.className += ' none'; p.textContent = a.replace(/[^A-Z]/g, '').slice(0, 2); } l.append(p); } var nm = document.createElement('b'); nm.textContent = a; l.append(nm); if (b) { s.textContent = b; l.append(s); } li.append(l); return li; };
    var show = function () {
      var id = ++run, v = box.value.trim(), done = function (rows) { if (id === run) hits.replaceChildren.apply(hits, rows); };
      if (v.length < 2) return done([]);
      if (/^\d+$/.test(v)) {
        if (v.length < 5) return done([]);
        return Promise.all([load('/data/zip/' + v[0] + '.json'), load('/data/members.json')]).then(function (r) {
          var d = r[0][v.slice(0, 5)];
          if (!d) return done([row('https://www.house.gov/representatives/find-your-representative', 'ZIP not found. Try a nearby ZIP or the House lookup tool', 'house.gov')]);
          var rows = d.map(function (z) { var x = z[0], p = d.length > 1 && z[1] !== null ? (z[1] < 1 ? ', under 1% of residents' : ', about ' + (d.length === 2 && z === d[1] ? 100 - Math.round(d[0][1]) : Math.round(z[1])) + '% of residents') : '', m = r[1].find(function (m) { return m[2] === x; }); return m ? row(m[1], m[0], m[3] + ', ' + x + p, m[5]) : row(null, x + ': seat is vacant', p.slice(2)); });
          r[1].forEach(function (m) { if (m[2] === d[0][0].slice(0, 2) + '-SEN') rows.push(row(m[1], m[0], m[3] + ', Senator', m[5])); });
          if (d.length > 1) rows.push(row(null, 'This ZIP is split between ' + d.length + ' districts. Your street address decides.'));
          done(rows);
        }).catch(function () { done([row(null, 'Search could not load. Please try again.')]); });
      }
      load('/data/members.json').then(function (M) {
        var q = plain(v).split(/\s+/);
        var r = M.filter(function (m) { var t = plain(m[0] + ' ' + m[2] + ' ' + m[4]); return q.every(function (w) { return t.indexOf(w) > -1; }); }).slice(0, 8);
        done(r.length ? r.map(function (m) { return row(m[1], m[0], m[3] + ', ' + m[2], m[5]); }) : [row(null, 'No current member of Congress matches that.')]);
      }).catch(function () { done([row(null, 'Search could not load. Please try again.')]); });
    };
    box.addEventListener('input', show);
    $('#findform').addEventListener('submit', function (e) { e.preventDefault(); var a = $('a', hits); if (a) location.href = a.href; });
    var q0 = new URLSearchParams(location.search).get('q'); if (q0) box.value = q0;
    if (box.value) show();
  }
  var deck = $('#deck');
  if (deck) {
    var reel = $('.reel', deck), S = all('.slide', deck), at = 0, calm = matchMedia('(prefers-reduced-motion: reduce)').matches, timer = null, pb = $('#deckpause'), over = false, sync = function () {};
    var mark = function () { S.forEach(function (x, i) { x.inert = i !== at; x.classList.toggle('on', i === at); }); $('#at').textContent = (at + 1) + ' / ' + S.length; sync(); };
    var go = function (i) { at = (i + S.length) % S.length; mark(); reel.scrollTo({ left: S[at].offsetLeft, behavior: calm ? 'auto' : 'smooth' }); };
    var stop = function () { clearInterval(timer); timer = null; pb.textContent = 'Play'; };
    var play = function () { timer = setInterval(function () { if (!over && !document.hidden) go(at + 1); }, 10000); pb.textContent = 'Pause'; };
    var settle; reel.addEventListener('scroll', function () { clearTimeout(settle); settle = setTimeout(function () { at = Math.round(reel.scrollLeft / reel.clientWidth); mark(); }, 120); });
    window.addEventListener('resize', function () { reel.scrollTo({ left: S[at].offsetLeft, behavior: 'auto' }); });
    deck.addEventListener('mouseenter', function () { over = true; }); deck.addEventListener('mouseleave', function () { over = false; });
    reel.addEventListener('pointerdown', stop); reel.addEventListener('focusin', stop); reel.addEventListener('wheel', function (e) { if (Math.abs(e.deltaX) > Math.abs(e.deltaY)) stop(); }, { passive: true });
    reel.addEventListener('keydown', function (e) { if (e.target === reel && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) { e.preventDefault(); go(at + (e.key === 'ArrowRight' ? 1 : -1)); } });
    all('[data-go]', deck).forEach(function (b) { b.addEventListener('click', function () { stop(); go(at + +b.dataset.go); }); });
    pb.addEventListener('click', function () { if (timer) stop(); else play(); });
    $('.ctl', deck).hidden = false; mark(); if (calm) stop(); else play();
    // Matchups people choose themselves. The numbers are one small file, fetched after the page has loaded.
    var fmt = function (k, v) { return v === null ? 'n/a' : k === '$' ? (v < 0 ? '-$' : '$') + Math.abs(v).toLocaleString('en-US') : k === '%' ? v.toFixed(1) + '%' : k === '1' ? v.toFixed(1) : v.toLocaleString('en-US'); };
    var el = function (t, c, x) { var n = document.createElement(t); if (c) n.className = c; if (x !== undefined) n.textContent = x; return n; };
    var ini = function (n) { return n.split(' ').map(function (w) { return w[0]; }).join('').slice(0, 2); };
    var tale = function (T, L, A, B, skip) {
      if (skip) { var keep = L.map(function (_, i) { return i; }).filter(function (i) { return B[i] !== null; }), only = function (x) { return keep.map(function (i) { return x[i]; }); }; L = only(L); A = only(A); B = only(B); if (!L.length) L = ['No regular full-quarter pay to show for this office']; }
      var i = 0; T.tBodies[0].replaceChildren.apply(T.tBodies[0], L.map(function (t) {
        var tr = el('tr'), h; if (typeof t === 'string') { tr.className = 'g'; h = el('th', '', t); h.colSpan = 3; tr.append(h); return tr; }
        var a = A[i], b = B[i++], m = Math.max(a || 0, b || 0) || 1, td = function (v) { var d = el('td', '', fmt(t[1], v)); d.style.setProperty('--w', Math.max(0, 100 * (v || 0) / m) + '%'); return d; };
        h = el('th', '', t[0]); h.scope = 'row'; tr.append(td(a), h, td(b)); return tr;
      }));
    };
    var setup = function (D) {
      var who = { boss: 'H', HH: 'H', SS: 'S', TT: 'T' }, two = { HH: 1, SS: 1, TT: 1 }, X = {}, faces = {}, P = all('.picks', deck), rando = $('#rando'), now = [];
      S.forEach(function (sl, n) {
        var k = sl.dataset.kind; if (!k) return;
        var set = D[who[k]].r, sides = all('.side', sl), c = X[n] = { k: k, set: set, sel: [], sides: sides };
        (two[k] ? [0, 1] : [0]).forEach(function (i) {
          var s = el('select'); s.setAttribute('aria-label', (who[k] === 'T' ? 'State' : 'Member') + (two[k] ? (i ? ', right side' : ', left side') : ''));
          s.append.apply(s, set.map(function (r) { return new Option(r[2]); }));
          s.selectedIndex = set.findIndex(function (r) { return r[3] === $('a', sides[i]).getAttribute('href'); });
          s.addEventListener('change', function () { put(n, i, s.selectedIndex); show(P[i], i); }); sides[i].append(s); c.sel[i] = s;
        });
      });
      var put = function (n, i, j) {
        var c = X[n], r = c.set[j], d = c.sides[i], a = $('b a', d), p = el(r[0] ? 'img' : 'span', 'pic', r[0] ? undefined : who[c.k] === 'T' ? r[4] : ini(r[1]));
        if (r[0]) { p.src = '/photos/m/' + r[0] + '.webp'; p.alt = ''; } $('.pic', d).replaceWith(p); a.textContent = r[1]; a.href = r[3]; if (who[c.k] !== 'T') $('small', d).textContent = r[4];
        c.sel[i].selectedIndex = j; var A = c.set[c.sel[0].selectedIndex], T = $('.tale', S[n]);
        if (c.k === 'boss') tale(T, D.B, D.B.map(function () { return A[6]; }), A[7], true);
        else tale(T, D[who[c.k]].l, A[5], c.set[c.sel[1].selectedIndex][5]);
        press();
      };
      var cur = function () { return X[at] ? at : 1; };
      // Each side has its own strip of faces. A strip only ever changes its own side.
      var pick = function (i, j) { var n = cur(); stop(); put(n, i, j); if (at !== n) go(n); };
      var press = function () { var c = X[cur()]; P.forEach(function (p, i) { all('button', p).forEach(function (b, j) { b.setAttribute('aria-pressed', !!c.sel[i] && c.sel[i].selectedIndex === j); }); }); };
      var show = function (p, i) { var c = X[cur()], b = c.sel[i] && p.children[c.sel[i].selectedIndex]; if (b) p.scrollLeft = b.offsetLeft - p.offsetLeft - (p.clientWidth - b.offsetWidth) / 2; };
      sync = function () {
        var c = X[cur()], g = who[c.k], w = g === 'T' ? 'state' : g === 'S' ? 'senator' : 'House member', pair = !!two[c.k];
        P.forEach(function (p, i) {
          $('h3', p.parentNode).textContent = pair ? (i ? 'Right side: ' : 'Left side: ') + 'choose a ' + w : 'Choose a ' + w;
          p.parentNode.hidden = i > 0 && !pair;
          if (now[i] !== g) {
            now[i] = g; faces[g + i] = faces[g + i] || D[g].r.map(function (r, j) { var b = el('button', '', r[0] ? undefined : g === 'T' ? r[4] : ini(r[1])), m; b.type = 'button'; b.title = g === 'T' ? r[1] : r[1] + ', ' + r[4]; b.setAttribute('aria-label', b.title + (pair ? (i ? ', right side' : ', left side') : '')); if (r[0]) { m = el('img'); m.loading = 'lazy'; m.alt = ''; m.src = '/photos/s/' + r[0] + '.webp'; b.append(m); } b.addEventListener('click', function () { pick(i, j); }); return b; });
            p.replaceChildren.apply(p, faces[g + i]);
          }
          show(p, i);
        });
        press();
      };
      rando.hidden = false; rando.addEventListener('click', function () { var n = cur(), c = X[n], a = Math.floor(Math.random() * c.set.length), b = (a + 1 + Math.floor(Math.random() * (c.set.length - 1))) % c.set.length; stop(); put(n, 0, a); if (two[c.k]) put(n, 1, b); if (at !== n) go(n); else sync(); });
      sync();
    };
    var start = function () { load('/data/matchups.json').then(setup).catch(function () { $('#roster').hidden = true; }); };
    if (document.readyState === 'complete') start(); else window.addEventListener('load', start);
  }
  // Lists: one group at a time. Without this script every group is shown.
  var tabs = $('#tabs');
  if (tabs) {
    var T = all('a', tabs), openTab = function (h) { if (!T.some(function (a) { return a.hash === h; })) h = T[0].hash; T.forEach(function (a) { var on = a.hash === h; if (on) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); $(a.hash).hidden = !on; }); };
    tabs.addEventListener('click', function (e) { var a = e.target.closest('a'); if (!a) return; e.preventDefault(); history.replaceState(null, '', a.hash); openTab(a.hash); });
    openTab(location.hash);
  }
  all('table.sort').forEach(function (t) {
    all('thead th', t).forEach(function (th, i) {
      var b = document.createElement('button'); b.type = 'button'; b.textContent = th.textContent; th.replaceChildren(b);
      b.addEventListener('click', function () {
        var num = th.classList.contains('n'), up = th.getAttribute('aria-sort') ? th.getAttribute('aria-sort') !== 'ascending' : !num, body = t.tBodies[0];
        all('th', t).forEach(function (x) { x.removeAttribute('aria-sort'); }); th.setAttribute('aria-sort', up ? 'ascending' : 'descending');
        var val = function (r) { var c = r.cells[i]; if (!num) return c.textContent; var v = parseFloat(c.dataset.v !== undefined ? c.dataset.v : c.textContent.replace(/[^0-9.\-]/g, '')); return isNaN(v) ? null : v; };
        var rows = [].slice.call(body.rows).sort(function (x, y) { var a = val(x), c = val(y); if (a === null || c === null) return (a === null) - (c === null); return (num ? a - c : a.localeCompare(c)) * (up ? 1 : -1); });
        body.append.apply(body, rows);
      });
    });
  });
  all('.filter input').forEach(function (f) {
    var rows = all('tbody tr', document.getElementById(f.dataset.for));
    f.addEventListener('input', function () { var q = plain(f.value); rows.forEach(function (r) { r.hidden = plain(r.textContent).indexOf(q) < 0; }); });
  });
  var by = $('#byear');
  if (by) by.addEventListener('input', function () {
    var y = +by.value, s = +by.dataset.since, o = $('#byout');
    if (!/^\d{4}$/.test(by.value) || y < 1900 || y > new Date().getFullYear()) { o.textContent = ''; return; }
    o.textContent = y > s ? 'This member first took office before you were born.' : y === s ? 'This member first took office the year you were born.' : 'This member first took office the year you turned ' + (s - y) + '.';
  });
})();
