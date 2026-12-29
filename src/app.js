// Search, sortable tables, list filter, birth-year line. Every page also works without this file.
(function () {
  var VS = (document.currentScript && document.currentScript.src.split('?')[1]) || '';
  var $ = function (s, r) { return (r || document).querySelector(s); }, all = function (s, r) { return [].slice.call((r || document).querySelectorAll(s)); };
  var plain = function (s) { return s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(); };
  var cache = {}, load = function (u) { return cache[u] || (cache[u] = fetch(u).then(function (r) { if (!r.ok) throw 0; return r.json(); }).catch(function (e) { delete cache[u]; throw e; })); };
  // A photo that fails to load is tried again, up to twice.
  var again = function (m) { var n = +(m.dataset.n || 0); if (n < 2) { m.dataset.n = n + 1; setTimeout(function () { m.src = m.src.split('?')[0] + '?' + (n + 1); }, 600 * (n + 1)); } };
  document.addEventListener('error', function (e) { if (e.target.tagName === 'IMG') again(e.target); }, true);
  all('img').forEach(function (m) { if (m.complete && m.src && !m.naturalWidth && m.loading !== 'lazy') again(m); });
  // The bar at the top: a different ranking every hour, the same one for everybody
  var bar = $('.tape'), root = document.documentElement; if (!$('#deck')) root.classList.remove('deal');
  var spun = function () { root.classList.remove('spin'); };
  if (bar) { var nth = Math.floor(Date.now() / 36e5) % +bar.dataset.n; if (!nth) spun(); else { setTimeout(spun, 3000); load('/data/tape/' + nth + '.json').then(function (d) {
    var tl = $('.tl', bar), run = $('.run', bar), half = run.children; tl.href = d.u; tl.removeAttribute('title'); $('strong', tl).textContent = d.t; $('span', tl).textContent = d.s;
    var was = half[0].offsetWidth; half[0].innerHTML = half[1].innerHTML = d.h; all('a', half[1]).forEach(function (a) { a.tabIndex = -1; }); if (was) run.style.animationDuration = Math.round(110 * half[0].offsetWidth / was) + 's';
  }).catch(function () {}).then(spun); } } else spun();
  // Small memory for this tab only: what was picked stays picked after a refresh. Gone when the tab is closed.
  var note = function (k, v) { try { sessionStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }, noted = function (k) { try { return JSON.parse(sessionStorage.getItem(k)); } catch (e) { return null; } };
  var pause = $('#pause');
  if (pause) pause.addEventListener('click', function () { var on = pause.parentNode.classList.toggle('stop'); pause.setAttribute('aria-pressed', on); pause.textContent = on ? 'Play' : 'Pause'; note('paused', on); });
  if (pause && noted('paused')) pause.click();
  var drops = [['#menu', '#nav'], ['#mfind', '#findform']].map(function (p) { return { b: $(p[0]), t: $(p[1]) }; }).filter(function (d) { return d.b && d.t; });
  var drop = function (d, on) { d.t.classList.toggle('open', on); d.b.setAttribute('aria-expanded', on); };
  drops.forEach(function (d) { d.b.addEventListener('click', function () { var on = !d.t.classList.contains('open'); drops.forEach(function (o) { drop(o, o === d && on); }); if (on && d.t.id === 'findform') $('#find').focus(); }); });
  document.addEventListener('click', function (e) { drops.forEach(function (d) { if (d.t.classList.contains('open') && !d.t.contains(e.target) && !d.b.contains(e.target)) drop(d, false); }); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') drops.forEach(function (d) { if (d.t.classList.contains('open')) { drop(d, false); d.b.focus(); } }); });
  // Theme choice, kept in this browser only.
  var tm = $('#thm');
  if (tm) (function () {
    var b = $('button', tm), p = $('#thp'), bs = all('button', p), H = document.documentElement;
    var mark = function () { bs.forEach(function (x) { x.setAttribute('aria-pressed', x.dataset.t === (H.dataset.theme || '')); }); };
    var open = function (on) { p.hidden = !on; b.setAttribute('aria-expanded', on); };
    b.addEventListener('click', function () { mark(); open(p.hidden); });
    bs.forEach(function (x) { x.addEventListener('click', function () { var t = x.dataset.t; try { if (t) localStorage.setItem('theme', t); else localStorage.removeItem('theme'); } catch (e) {} if (location.pathname === '/' || /^\/look\//.test(location.pathname)) { location.href = t ? '/look/' + t + '/' : '/'; return; } if (t) H.dataset.theme = t; else delete H.dataset.theme; mark(); window.dispatchEvent(new Event('resize')); }); });
    document.addEventListener('click', function (e) { if (!tm.contains(e.target)) open(false); });
    tm.addEventListener('keydown', function (e) { if (e.key === 'Escape') { open(false); b.focus(); } });
  })();
  var press = function (bs, b) { bs.forEach(function (x) { x.setAttribute('aria-pressed', x === b); }); };
  // Every list by name: find box and House / Senate buttons
  (function (X) {
    if (!X) return; var box = $('#lf'), bs = all('.stools button', X), say = $('.strip small', X), was = say.textContent, mb = $('.moreg', X), c = '';
    var go = function () {
      var q = plain(box.value).split(/[^a-z0-9]+/).filter(Boolean), n = 0, g = 0;
      all('section', X).forEach(function (s) { var k = 0; all('.tl a', s).forEach(function (a) { var w = ' ' + a.dataset.w, on = (!c || a.dataset.c === c || a.dataset.c === 'B') && q.every(function (x) { return w.indexOf(' ' + x) > -1; }); a.hidden = !on; if (on) k++; }); s.hidden = !k; $('.ct', s).textContent = k; n += k; if (k) g++; });
      say.textContent = c || q.length ? n + (n === 1 ? ' list in ' : ' lists in ') + g + (g === 1 ? ' group' : ' groups') : was; $('.none', X).hidden = n > 0;
      if (c || q.length) { X.classList.add('full'); mb.setAttribute('aria-expanded', 'true'); }
    };
    box.addEventListener('input', go); bs.forEach(function (b) { b.addEventListener('click', function () { c = b.dataset.c; bs.forEach(function (x) { x.setAttribute('aria-pressed', x === b); }); go(); }); });
    box.addEventListener('keydown', function (e) { if (e.key === 'Enter') { var a = all('.tl a', X).filter(function (a) { return !a.hidden; })[0]; if (a && box.value.trim()) location.href = a.href; } });
    mb.addEventListener('click', function () { X.classList.add('full'); mb.setAttribute('aria-expanded', 'true'); });
  })($('#allx'));
  // Tabs: one section at a time. Without this script every section is shown.
  all('nav.tabs').forEach(function (nav) {
    var T = all('a', nav), open = function (h) { if (!T.some(function (a) { return a.hash === h; })) h = T[0].hash; T.forEach(function (a) { var on = a.hash === h; if (on) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); $(a.hash).hidden = !on; }); };
    nav.addEventListener('click', function (e) { var a = e.target.closest('a'); if (!a) return; e.preventDefault(); history.replaceState(null, '', a.hash); open(a.hash); });
    window.addEventListener('hashchange', function () { if (T.some(function (a) { return a.hash === location.hash; })) open(location.hash); });
    open(location.hash);
  });
  all('#findform, .bf').forEach(function (form) {
    var box = $('input', form), hits = $('.hits', form), run = 0;
    var row = function (href, a, b, img) { var li = document.createElement('li'), l = document.createElement(href ? 'a' : 'p'), s = document.createElement('span'); if (href) l.href = href; if (img !== undefined) { var p = document.createElement(img ? 'img' : 'i'); p.className = 'face'; if (img) { p.src = '/photos/s/' + img + '.webp'; p.alt = ''; } else { p.className += ' none ' + (/^Dem/.test(b) ? 'pD' : /^Rep/.test(b) ? 'pR' : 'pI'); p.textContent = a.replace(/[^A-Z]/g, '').slice(0, 2); } l.append(p); } var nm = document.createElement('b'); nm.textContent = a; l.append(nm); if (b) { s.textContent = b; l.append(s); } li.append(l); return li; };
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
      Promise.all([load('/data/members.json'), load('/data/lists.json').catch(function () { return []; })]).then(function (d) {
        var q = plain(v).split(/\s+/).filter(Boolean), starts = function (t) { t = ' ' + plain(t).replace(/[^a-z0-9]+/g, ' '); return q.every(function (w) { return t.indexOf(' ' + w) > -1; }); };
        var P = d[0].filter(function (m) { var t = plain(m[0] + ' ' + m[2] + ' ' + m[4]); return q.every(function (w) { return t.indexOf(w) > -1; }); }), sure = P.some(function (m) { return starts(m[0] + ' ' + m[2] + ' ' + m[4]); });
        var L = d[1].filter(function (l) { return starts(l[0] + ' ' + l[3]); }).sort(function (a, b) { return starts(b[0]) - starts(a[0]); });
        var ppl = function (n) { return P.slice(0, n).map(function (m) { return row(m[1], m[0], m[3] + ', ' + m[2], m[5]); }); }, lst = function (n) { return L.slice(0, n).map(function (l) { return row(l[1], l[0], l[2]); }); };
        var r = sure ? ppl(L.length ? 5 : 8).concat(lst(3)) : lst(6).concat(ppl(L.length ? 2 : 8));
        done(r.length ? r : [row(null, 'Nothing matches that. Try a last name, a ZIP code, or a word like age, travel or votes.')]);
      }).catch(function () { done([row(null, 'Search could not load. Please try again.')]); });
    };
    box.addEventListener('input', show);
    form.addEventListener('submit', function (e) { e.preventDefault(); var a = $('a', hits); if (a) location.href = a.href; });
    var q0 = new URLSearchParams(location.search).get('q'); if (q0) box.value = q0;
    if (box.value) show();
  });
  var fmt = function (k, v) { return v === null ? 'n/a' : k === '$' ? (v < 0 ? '-$' : '$') + Math.abs(v).toLocaleString('en-US') : k === '%' ? v.toFixed(1) + '%' : k === '1' ? v.toFixed(1) : v.toLocaleString('en-US'); };
  var el = function (t, c, x) { var n = document.createElement(t); if (c) n.className = c; if (x !== undefined) n.textContent = x; return n; };
  var tale = function (T, L, A, B, skip, U) {
    // Leave out a line neither side has a number for (or, with skip, one the right side does not have).
    var n = 0, a2 = [], b2 = [];
    L = L.filter(function (t) { if (typeof t === 'string') return true; var a = A[n], b = B[n++], ok = b !== null || (!skip && a !== null); if (ok) { a2.push(a); b2.push(b); } return ok; });
    A = a2; B = b2; if (!L.length) L = ['No regular full-quarter pay to show for this office'];
    var i = 0; T.tBodies[0].replaceChildren.apply(T.tBodies[0], L.map(function (t) {
      var tr = el('tr'), h; if (typeof t === 'string') { tr.className = 'g'; h = el('th', '', t); h.colSpan = 3; tr.append(h); return tr; }
      var a = A[i], b = B[i++], m = Math.max(a || 0, b || 0) || 1, td = function (v) { var d = el('td'); d.append(el('b', '', fmt(t[1], v)), el('i')); d.style.setProperty('--w', Math.max(0, (v || 0) / m)); return d; };
      h = el('th'); h.scope = 'row'; if (U && U[t[0]]) { var k = el('a', '', t[0]); k.href = U[t[0]]; h.append(k); } else h.textContent = t[0]; tr.append(td(a), h, td(b)); return tr;
    }));
  };
  // Our own picker in place of the browser's dropdown. The hidden <select> still holds the choice, so everything else works as before.
  var shut = null, pid = 0;
  var picker = function (s, o) {
    var id = 'pk' + (++pid), b = el('button', 'pk'), t = el('span'), name = s.getAttribute('aria-label'); b.type = 'button'; b.append(t); b.insertAdjacentHTML('beforeend', '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>');
    b.setAttribute('aria-haspopup', 'dialog'); b.setAttribute('aria-expanded', 'false');
    var label = function () { var v = s.options[s.selectedIndex]; t.textContent = o.label || (v ? v.text : ''); b.setAttribute('aria-label', name + ': ' + (v ? v.text : '')); };
    s.hidden = true; s.after(b); s.addEventListener('change', label); label();
    b.addEventListener('click', function () {
      if (shut) { var mine = shut.b === b; shut(); if (mine) return; }
      label(); var box = el('div', 'pkp'), q = el('input'), ul = el('ul'), none = el('p', '', 'No match. Try fewer letters.'), at = -1, live = [];
      box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', name); q.type = 'search'; q.placeholder = o.find; q.autocomplete = 'off'; q.spellcheck = false;
      q.setAttribute('role', 'combobox'); q.setAttribute('aria-label', o.find); q.setAttribute('aria-expanded', 'true'); q.setAttribute('aria-controls', id); q.setAttribute('aria-autocomplete', 'list'); ul.id = id; ul.setAttribute('role', 'listbox'); ul.setAttribute('aria-label', name);
      var rows = [].map.call(s.options, function (v, i) {
        var d = o.item(i, v), li = el('li', d.party ? d.party.replace('p', 't') : ''), f; li.id = id + '-' + i; li.setAttribute('role', 'option'); li.setAttribute('aria-selected', i === s.selectedIndex);
        if (d.photo) { f = el('img', 'face'); f.loading = 'lazy'; f.alt = ''; f.src = '/photos/s/' + d.photo + '.webp'; li.append(f); } else if (d.mark) { f = el('i', 'face none ' + d.party, d.mark); f.setAttribute('aria-hidden', 'true'); li.append(f); }
        li.append(el('b', '', d.name)); if (d.sub) li.append(el('small', '', d.sub)); li._t = plain(d.name + ' ' + (d.sub || '') + ' ' + (d.more || '')); li._i = i; return li;
      });
      var mark = function (n, quiet) { if (live[at]) live[at].classList.remove('at'); at = n; var li = live[at]; if (!li) return q.removeAttribute('aria-activedescendant'); li.classList.add('at'); q.setAttribute('aria-activedescendant', li.id); if (!quiet) { var a = li.offsetTop, z = a + li.offsetHeight; if (a < ul.scrollTop) ul.scrollTop = a; else if (z > ul.scrollTop + ul.clientHeight) ul.scrollTop = z - ul.clientHeight; } };
      var sift = function () { if (live[at]) live[at].classList.remove('at'); var w = plain(q.value.trim()).split(/\s+/); live = rows.filter(function (li) { return li.hidden = !w.every(function (x) { return li._t.indexOf(x) > -1; }), !li.hidden; }); none.hidden = live.length > 0; ul.scrollTop = 0; at = -1; mark(live.length ? 0 : -1); };
      var close = function (back) { box.remove(); b.setAttribute('aria-expanded', 'false'); document.removeEventListener('pointerdown', out, true); window.removeEventListener('resize', place); shut = null; if (back) b.focus({ preventScroll: true }); };
      var take = function (li) { if (!li) return; close(true); if (li._i !== s.selectedIndex) { s.selectedIndex = li._i; s.dispatchEvent(new Event('change')); } };
      var out = function (e) { if (!box.contains(e.target) && !b.contains(e.target)) close(); };
      var place = function () { if (innerWidth <= 700) { box.style.cssText = ''; return; } var r = b.getBoundingClientRect(), w = Math.max(r.width, o.width), h = Math.min(420, innerHeight - 24), below = innerHeight - r.bottom - 12, up = below < 280 && r.top > below, x = Math.max(12, Math.min(r.left, document.documentElement.clientWidth - w - 12)); h = Math.min(h, up ? r.top - 12 : Math.max(below, 240)); box.style.cssText = 'width:' + w + 'px;left:' + (x + scrollX) + 'px;max-height:' + h + 'px;' + (up ? 'top:' + (r.top + scrollY - 6) + 'px;transform:translateY(-100%)' : 'top:' + (r.bottom + scrollY + 6) + 'px'); };
      q.addEventListener('input', sift);
      q.addEventListener('keydown', function (e) { var k = e.key; if (k === 'ArrowDown' || k === 'ArrowUp') { e.preventDefault(); if (live.length) mark((at + (k === 'ArrowDown' ? 1 : -1) + live.length) % live.length); } else if (k === 'Enter') { e.preventDefault(); take(live[at]); } else if (k === 'Escape') { e.preventDefault(); close(true); } else if (k === 'Tab') close(true); });
      ul.addEventListener('click', function (e) { take(e.target.closest('li')); }); ul.addEventListener('mousemove', function (e) { var li = e.target.closest('li'); if (li && li !== live[at]) mark(live.indexOf(li), true); });
      ul.append.apply(ul, rows); none.hidden = true; box.append(q, ul, none); document.body.append(box); place(); live = rows; b.setAttribute('aria-expanded', 'true');
      document.addEventListener('pointerdown', out, true); window.addEventListener('resize', place); shut = close; shut.b = b; q.focus({ preventScroll: true }); mark(s.selectedIndex); var c = rows[s.selectedIndex]; if (c) ul.scrollTop = c.offsetTop - ul.clientHeight / 2 + c.offsetHeight / 2;
    });
  };
  // House and Senate cards: sort and filter
  var wall = $('#wall');
  if (wall) {
    var cards = [].slice.call(wall.children), B = all('#wt button'), f = { party: '', st: '' };
    var apply = function () { var n = 0; cards.forEach(function (c) { var ok = (!f.party || c.dataset.p === f.party) && (!f.st || c.dataset.st === f.st); c.hidden = !ok; n += ok; }); $('#wn').textContent = 'Showing ' + n + ' of ' + cards.length + '.'; };
    B.forEach(function (b) { b.addEventListener('click', function () {
      var k = 'sort' in b.dataset ? 'sort' : 'party'; press(B.filter(function (x) { return k in x.dataset; }), b);
      if (k === 'party') { f.party = b.dataset.party; return apply(); }
      var key = b.dataset.sort[0], dir = b.dataset.sort[1] === '-' ? -1 : 1, v = function (c) { return c.dataset[key] === '' ? null : +c.dataset[key]; };
      wall.append.apply(wall, !key ? cards : cards.slice().sort(function (x, y) { var a = v(x), c = v(y); return a === null || c === null ? (a === null) - (c === null) : (a - c) * dir; }));
    }); });
    $('#wst').addEventListener('change', function () { f.st = this.value; apply(); });
    picker($('#wst'), { find: 'Find a state', width: 300, item: function (i, v) { return { name: v.text, more: v.value, sub: String(v.value ? cards.filter(function (c) { return c.dataset.st === v.value; }).length : cards.length) }; } });
  }
  // Vote lists: words plus passed, failed or close
  var vl = $('#vl');
  if (vl) {
    var rows = [].slice.call(vl.children), txt = rows.map(function (r) { return plain(r.textContent); }), vb = all('#vb button'), kind = '';
    var sift = function () { var q = plain($('#vf').value.trim()), n = 0; rows.forEach(function (r, i) { var ok = txt[i].indexOf(q) > -1 && (!kind || (kind === 'close' ? +r.dataset.m <= 10 : r.dataset.o === kind)); r.hidden = !ok; n += ok; }); $('#vn').textContent = 'Showing ' + n + ' of ' + rows.length + '.'; };
    $('#vf').addEventListener('input', sift); vb.forEach(function (b) { b.addEventListener('click', function () { press(vb, b); kind = b.dataset.f; sift(); }); });
  }
  // One state: rank its members four ways
  var sl = $('#sl');
  if (sl) {
    var L0 = [].slice.call(sl.children).map(function (n) { return [n, JSON.parse(n.dataset.m)]; }), sb = all('#ss button');
    sb.forEach(function (b) { b.addEventListener('click', function () {
      var k = b.dataset.k; press(sb, b);
      L0.sort(function (x, y) { var a = x[1][k], c = y[1][k]; return !a || !c ? !a - !c : c[0] - a[0]; }).forEach(function (r, i) { var m = r[1][k]; $('.rk', r[0]).textContent = i + 1; $('.val', r[0]).textContent = m ? m[1] : 'n/a'; $('.lb i', r[0]).style.width = (m ? m[2] : 0) + '%'; sl.append(r[0]); });
    }); });
  }
  // Green for up, pink for down, read from the arrow itself
  var tint = function (n) { if (n) { n.classList.toggle('up', /^▲/.test(n.textContent)); n.classList.toggle('down', /^▼/.test(n.textContent)); } };
  all('[data-f=chg],[data-f=d]').forEach(tint);
  // States map
  var usa = $('#usa');
  if (usa) {
    var mm = all('#mm button'), sel = $('#sel'), wide = matchMedia('(min-width:701px)');
    mm.forEach(function (b) { b.addEventListener('click', function () { press(mm, b); usa.dataset.k = b.dataset.k; }); });
    var choose = function (a) { all('a', usa).forEach(function (x) { x.removeAttribute('aria-current'); }); a.setAttribute('aria-current', 'true'); ['n', 'seats', 'avg', 'chg', 'yrs'].forEach(function (k) { $('[data-f=' + k + ']', sel).textContent = a.dataset[k]; }); tint($('[data-f=chg]', sel)); $('[data-f=go]', sel).href = a.getAttribute('href'); };
    usa.addEventListener('click', function (e) { var a = e.target.closest('a'); if (!a || !wide.matches || e.metaKey || e.ctrlKey || a.hasAttribute('aria-current')) return; e.preventDefault(); choose(a); });
    var s0 = all('a', usa).filter(function (a) { return a.getAttribute('href') === $('[data-f=go]', sel).getAttribute('href'); })[0]; if (s0) s0.setAttribute('aria-current', 'true');
    var two = all('#svs select'), names = all('#svs .tale th').map(function (t) { return t.textContent; });
    two.forEach(function (x) { picker(x, { find: 'Find a state', width: 280, item: function (i, v) { return { name: v.text }; } }); x.addEventListener('change', function () { load('/data/matchups.json').then(function (D) {
      var L = D.T.l.filter(function (t) { return typeof t !== 'string'; }), ix = names.map(function (n) { return L.findIndex(function (t) { return t[0] === n; }); }), row = function (s) { var r = D.T.r.filter(function (r) { return r[1] === s.value; })[0]; return ix.map(function (i) { return r[5][i]; }); };
      tale($('#svs .tale'), ix.map(function (i) { return L[i]; }), row(two[0]), row(two[1]), false, D.U.H);
    }); }); });
  }
  var deck = $('#deck');
  if (deck) {
    var fit, reel = $('.reel', deck), S = all('.slide', deck), kept = { at: 0, on: {} }, at = 0, calm = matchMedia('(prefers-reduced-motion: reduce)').matches, sync = function () {};
    // Refreshing keeps the same comparison and the same picks, for as long as the tab is open.
    try { kept = JSON.parse(sessionStorage.getItem('compare')) || kept; } catch (e) {}
    if (S[kept.at]) at = kept.at;
    var keep = function () { kept.at = at; try { sessionStorage.setItem('compare', JSON.stringify(kept)); } catch (e) {} };
    var mark = function () { keep(); S.forEach(function (x, i) { x.inert = i !== at; x.classList.toggle('on', i === at); }); fit(); $('#at').textContent = (at + 1) + ' / ' + S.length; var ti = S[at].dataset.title, h = $('.strip h2', deck); if (h && ti) { h.textContent = ti; shrink(); } all('[data-slide]', deck).forEach(function (b) { b.setAttribute('aria-pressed', +b.dataset.slide === at); });
      // Matchups with nobody to pick get a VS button in place of Random
      var rb = $('#rando'), vs = !S[at].dataset.kind && !calm; rb.textContent = vs ? 'VS' : 'Random'; if (vs) rb.setAttribute('aria-label', 'Play the VS animation'); else rb.removeAttribute('aria-label'); sync(); };
    all('[data-slide]', deck).forEach(function (b) { b.addEventListener('click', function () { go(+b.dataset.slide); }); });
    // The strip is as tall as the comparison on show, so shorter ones leave no gap.
    // Phones: the title and each side's name and line under it stay on one line and get smaller when they are long.
    var one = matchMedia('(max-width: 640px)'), shrink = function () { all('.strip h2, .slide.on .side>b, .slide.on .side>small', deck).forEach(function (e) { if (e.style.fontSize) e.style.fontSize = ''; if (!one.matches || document.documentElement.dataset.theme) return; var c = getComputedStyle(e), room = e.clientWidth - parseFloat(c.paddingLeft) - parseFloat(c.paddingRight) - 0.5, g = document.createRange(); g.selectNodeContents(e); for (var f = parseFloat(c.fontSize), m = f * 0.4; g.getBoundingClientRect().width > room && f > m;) e.style.fontSize = (f -= 0.5) + 'px'; }); };
    fit = function () { shrink(); reel.style.height = S[at].offsetHeight + 'px'; }; if (document.fonts) document.fonts.ready.then(function () { fit(); }); if (window.ResizeObserver) { var ro = new ResizeObserver(fit); S.forEach(function (x) { ro.observe(x); }); }
    var go = function (i) { at = (i + S.length) % S.length; mark(); reel.scrollTo({ left: S[at].offsetLeft, behavior: calm ? 'auto' : 'smooth' }); };
    var settle; reel.addEventListener('scroll', function () { clearTimeout(settle); settle = setTimeout(function () { at = Math.round(reel.scrollLeft / reel.clientWidth); mark(); }, 120); });
    window.addEventListener('resize', function () { reel.scrollTo({ left: S[at].offsetLeft, behavior: 'auto' }); });
    reel.addEventListener('keydown', function (e) { if (e.target === reel && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) { e.preventDefault(); go(at + (e.key === 'ArrowRight' ? 1 : -1)); } });
    all('[data-go]', deck).forEach(function (b) { b.addEventListener('click', function () { go(at + +b.dataset.go); }); });
    mark(); if (at) reel.scrollTo({ left: S[at].offsetLeft, behavior: 'instant' });
    // Matchups people choose themselves. The numbers are one small file.
    var party = function (t) { return /^Dem/.test(t) ? 'pD' : /^Rep/.test(t) ? 'pR' : /^Ind/.test(t) ? 'pI' : ''; };
    var ini = function (n) { return n.split(' ').map(function (w) { return w[0]; }).join('').slice(0, 2); };
    var setup = function (D) {
      var who = { boss: 'H', HH: 'H', SS: 'S', TT: 'T' }, two = { HH: 1, SS: 1, TT: 1 }, X = {}, stn = { PR: 'Puerto Rico', GU: 'Guam', VI: 'Virgin Islands', AS: 'American Samoa', MP: 'Northern Mariana Islands', DC: 'District of Columbia' }, rando = $('#rando');
      D.T.r.forEach(function (r) { stn[r[4]] = r[1]; });
      S.forEach(function (sl, n) {
        var k = sl.dataset.kind; if (!k) return;
        var set = D[who[k]].r, sides = all('.side', sl), c = X[n] = { k: k, set: set, sel: [], sides: sides };
        (two[k] ? [0, 1] : [0]).forEach(function (i) {
          var s = el('select'); s.setAttribute('aria-label', (who[k] === 'T' ? 'State' : 'Member') + (two[k] ? (i ? ', right side' : ', left side') : ''));
          s.append.apply(s, set.map(function (r) { return new Option(r[2]); }));
          s.selectedIndex = set.findIndex(function (r) { return r[3] === $('a', sides[i]).getAttribute('href'); });
          s.addEventListener('change', function () { put(n, i, s.selectedIndex); }); sides[i].append(s); c.sel[i] = s;
          var w = who[k] === 'T' ? 'state' : who[k] === 'S' ? 'senator' : 'member'; picker(s, { label: 'Change ' + w, find: w === 'state' ? 'Find a state' : 'Name, state or party', width: 340, item: function (j) { var r = set[j]; return w === 'state' ? { name: r[1], sub: r[4] } : { name: r[1], sub: r[4], photo: r[0], party: party(r[4]), mark: ini(r[1]), more: r[2] + ' ' + (stn[(/, (..)-/.exec(r[4]) || [])[1]] || '') }; } });
          var st = el('div', 'near'); st.setAttribute('aria-label', 'Nearby on the list'); sides[i].append(st); near(n, i);
        });
      });
      // The big VS behind the numbers: the letter on the side that changed slams into the other one
      var hit = function (n, i) { var v = $('.versus', S[n]); if (!v) return; var k = 'hit' + i, both = v.dataset.t && performance.now() - v.dataset.t < 50; if (!both) { v.classList.remove('hit0', 'hit1'); void v.offsetWidth; } v.dataset.t = performance.now(); v.classList.add(k); };
      var put = function (n, i, j, dealt) {
        var c = X[n], r = c.set[j], d = c.sides[i], a = $('b a', d), tint = party(r[4]).replace('p', 't'), p = el(r[0] ? 'img' : 'span', 'pic ' + party(r[4]), r[0] ? undefined : who[c.k] === 'T' ? '' : ini(r[1]));
        if (who[c.k] === 'T') { p.className = 'pic sy0'; var m0 = el('img'); m0.alt = ''; m0.src = '/art/state/' + r[4].toLowerCase() + '.svg'; p.append(m0); }
        if (r[0]) { p.src = '/photos/m/' + r[0] + '.webp'; p.alt = ''; } $('.pic', d).replaceWith(p); d.className = 'side ' + tint; a.textContent = r[1]; a.href = r[3]; if (who[c.k] !== 'T') $('small', d).textContent = r[4];
        c.sel[i].selectedIndex = j; var A = c.set[c.sel[0].selectedIndex], T = $('.tale', S[n]);
        if (c.k === 'boss') { tale(T, D.B, D.B.map(function () { return A[6]; }), A[7], true, D.U.H); all('th[scope=row]', T).forEach(function (h) { var v = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), u = document.createElementNS('http://www.w3.org/2000/svg', 'use'); v.setAttribute('class', 'ji'); v.setAttribute('viewBox', '0 0 24 24'); v.setAttribute('aria-hidden', 'true'); u.setAttribute('href', '/art/jobs.svg#' + h.textContent.trim().toLowerCase().replace(/[^a-z0-9]+/g, '-')); v.append(u); h.prepend(v); }); }
        else tale(T, D[who[c.k]].l, A[5], c.set[c.sel[1].selectedIndex][5], false, who[c.k] === 'S' ? D.U.S : D.U.H);
        near(n, i); shrink(); if (dealt) return; hit(n, i); kept.on[n] = c.sel.map(function (s) { return c.set[s.selectedIndex][3]; }); keep();
      };
      // Nobody is the default. Each hour everyone gets a new random draw; anyone with a photo and office spending on file can come up. A missing figure shows n/a.
      var hour = Math.floor(Date.now() / 36e5), draw = function (salt, n) { var h = (hour * 2654435761 + salt * 40503) >>> 0; h = Math.imul(h ^ h >>> 16, 0x45d9f3b); h = Math.imul(h ^ h >>> 16, 0x45d9f3b); return ((h ^ h >>> 16) >>> 0) % n; };
      Object.keys(X).forEach(function (n) {
        if (kept.on[n]) return; var c = X[n], T = who[c.k] === 'T', ok = c.set.map(function (r, j) { return j; }).filter(function (j) { var r = c.set[j]; return T || r[0] && r[5][0] !== null && (c.k !== 'boss' || r[7].some(function (v) { return v !== null; })); }), a = draw(+n * 2 + 1, ok.length);
        put(+n, 0, ok[a], true); if (two[c.k]) put(+n, 1, ok[(a + 1 + draw(+n * 2 + 2, ok.length - 1)) % ok.length], true);
      });
      Object.keys(kept.on).forEach(function (n) { var c = X[n], was = kept.on[n]; if (c) was.forEach(function (u, i) { var j = c.set.findIndex(function (r) { return r[3] === u; }); if (j > -1 && c.sel[i] && j !== c.sel[i].selectedIndex) put(+n, i, j); }); });
      var cur = function () { return X[at] ? at : 1; };
      // Five faces under each side: the current choice and its neighbors on the list. They only ever change their own side.
      function near(n, i) {
        var c = X[n], box = $('.near', c.sides[i]), N = c.set.length, j0 = c.sel[i].selectedIndex; if (!box) return;
        box.replaceChildren.apply(box, [-2, -1, 0, 1, 2].map(function (d) {
          var j = (j0 + d + N) % N, r = c.set[j], g = who[c.k], b = el('button', r[0] ? '' : party(r[4]), r[0] ? undefined : g === 'T' ? r[4] : ini(r[1])), m; b.type = 'button'; b.title = r[1] + (g === 'T' ? '' : ', ' + r[4]); b.setAttribute('aria-label', b.title); b.setAttribute('aria-pressed', d === 0);
          if (r[0]) { m = el('img'); m.alt = ''; m.loading = 'lazy'; m.src = '/photos/s/' + r[0] + '.webp'; b.append(m); } b.addEventListener('click', function () { put(n, i, j); }); return b;
        }));
      }
      rando.hidden = false; rando.addEventListener('click', function () { if (!S[at].dataset.kind && !calm) { hit(at, 0); hit(at, 1); if (pose) pose(S[at]); return; } var n = cur(), c = X[n], a = Math.floor(Math.random() * c.set.length), b = (a + 1 + Math.floor(Math.random() * (c.set.length - 1))) % c.set.length; put(n, 0, a); if (two[c.k]) put(n, 1, b); if (at !== n) go(n); });
    };
    var jump = function () { var i = { '#compare-senate': 0, '#compare-house': 1, '#compare-states': 3 }[location.hash]; if (i !== undefined) { go(i); deck.scrollIntoView(); } }; window.addEventListener('hashchange', jump); var nav = performance.getEntriesByType('navigation')[0]; if (!nav || nav.type !== 'reload') jump();
    var start = function () { load('/data/matchups.json').then(setup).catch(function () {}).then(function () { document.documentElement.classList.remove('deal'); }); }; setTimeout(function () { document.documentElement.classList.remove('deal'); }, 3000);
    start();
  }
  // Party animals: once in a while (every 30 seconds) one panel changes pose. Both sides of a panel change to the same pose together. Pause stops them too, and so does the reduced-motion setting.
  var pose, pens = []; all('.ani').forEach(function (a) { var box = a.closest('.bop,.slide'), p = pens.filter(function (x) { return x.box === box; })[0]; if (!p) pens.push(p = { box: box, a: [] }); p.a.push(a); });
  if (pens.length && !matchMedia('(prefers-reduced-motion: reduce)').matches) { var beat = 0; setInterval(function () {
    if (document.hidden || $('.tape.stop')) return;
    var on = pens.filter(function (x) { var b = x.box.getBoundingClientRect(); return !x.box.inert && b.bottom > 0 && b.top < innerHeight; }), p = on[beat++ % on.length]; if (p) swap(p); }, 30000);
    pose = function (box) { pens.forEach(function (p) { if (p.box === box && !$('.bye', box)) swap(p); }); };
    var swap = function (p) {
    var used = pens.map(function (x) { return +x.a[0].dataset.i; }), N = p.a[0].dataset.poses.split(',').length, to = (+p.a[0].dataset.i + 1) % N; for (var k = 0; k < N && used.indexOf(to) > -1; k++) to = (to + 1) % N;
    var next = p.a.map(function (a) { var L = a.dataset.poses.split(','), i = to, m = el('img'); m.alt = ''; m.src = '/art/' + (a.classList.contains('donkey') ? 'donkey' : 'elephant') + L[i] + (a.classList.contains('big') ? '-l' : '') + '.webp'; return { a: a, i: i, m: m, n: L.length }; });
    if (next[0].n < 2) return;
    Promise.all(next.map(function (x) { return x.m.decode(); })).then(function () { next.forEach(function (x) { var old = $('img:not(.bye)', x.a); x.a.dataset.i = x.i; x.m.className = 'hi'; old.className = 'bye'; x.a.append(x.m); setTimeout(function () { old.remove(); }, 450); }); }).catch(function () {});
  }; }
  // Seat charts: name the seat being pointed at
  all('.hc').forEach(function (c) { var o = $('.seat', c), t0 = o.textContent; c.addEventListener('mouseover', function (e) { var a = e.target.closest('a'); o.textContent = a ? $('title', a).textContent : t0; o.classList.toggle('on', !!a); }); });
  // Pick a seat
  var hall = $('#seats');
  if (hall) {
    var ch = 'H', met = { H: 0, S: 0 }, sel2 = {}, SD = function () { return load('/data/seats.json'); };
    var part = function (q) { return all(q + '[data-c=' + ch + ']', hall).filter(function (n) { return n.id !== 'sch'; }); };
    var card = function (D) {
      saveSeat();
      var d = D[ch], b = sel2[ch], r = d.r[b], c = $('.seatc[data-c=' + ch + ']', hall), k = /^Dem/.test(r[1]) ? 'D' : /^Rep/.test(r[1]) ? 'R' : 'I', p = $('.sch1 .face', c), n;
      c.className = 'seatc t' + k; n = el(r[3] ? 'img' : 'span', r[3] ? 'face lg' : 'face lg none p' + k, r[3] ? undefined : r[0].replace(/[^A-Z]/g, '').slice(0, 2)); if (r[3]) { n.src = '/photos/m/' + b + '.webp'; n.alt = ''; } p.replaceWith(n);
      $('.sch1 b', c).textContent = r[0]; $('.sch1 small', c).textContent = r[1]; $('.go', c).href = r[2];
      all('.scs1', c).forEach(function (row, i) {
        var m = d.m[i], v = r[4][i], R1 = function (x) { return m[1] === '$' ? fmt('$', Math.round(x)) : m[1] === '%' ? x.toFixed(1) + '%' : String(+x.toFixed(1)); };
        row.setAttribute('aria-pressed', i === met[ch]); $('.v', row).textContent = v ? R1(v[0]) : 'n/a'; $('.rk2', row).textContent = v ? 'No. ' + v[1] + ' of ' + m[3] : 'Not ranked'; $('.trk > i', row).style.width = (v ? 100 * v[0] / m[4] : 0) + '%';
      });
      all('.hemi a', hall).forEach(function (a) { a.classList.toggle('on', a.dataset.b === b); });
      var i = met[ch], m = d.m[i], T = Object.keys(d.r).filter(function (x) { return d.r[x][4][i] && d.r[x][4][i][1] <= 5; }).sort(function (x, y) { return d.r[x][4][i][1] - d.r[y][4][i][1]; }).slice(0, 5), tf = $('.tf[data-c=' + ch + ']', hall), nw = $('.nowseat[data-c=' + ch + ']', hall);
      $('b', nw).textContent = r[0]; $('span', nw).textContent = r[1]; $('p span', tf).textContent = m[0].toLowerCase();
      $('div', tf).replaceChildren.apply($('div', tf), T.map(function (x) {
        var q = d.r[x], v = q[4][i], w = el('button', 't' + (/^Dem/.test(q[1]) ? 'D' : /^Rep/.test(q[1]) ? 'R' : 'I')), f = el(q[3] ? 'img' : 'span', q[3] ? 'face xs' : 'face xs none', q[3] ? undefined : q[0].replace(/[^A-Z]/g, '').slice(0, 2)), sp = el('span', '', v[1] + ' · ' + last(q[0]));
        if (q[3]) { f.src = '/photos/s/' + x + '.webp'; f.alt = ''; } w.type = 'button'; w.dataset.b = x; w.setAttribute('aria-pressed', x === b); sp.append(el('b', '', m[1] === '$' ? fmt('$', Math.round(v[0])) : m[1] === '%' ? v[0].toFixed(1) + '%' : String(v[0]))); w.append(f, sp); return w;
      }));
    };
    var saveSeat = function () { note('seat', { ch: ch, met: met, sel: sel2 }); };
    var last = function (n) { var w = n.replace(/,? (Jr\.|Sr\.|II|III|IV)$/, '').split(' '); return w[w.length - 1]; };
    var paint = function (D) { var i = met[ch], n = D[ch].m[i][3]; all('div[data-c=' + ch + '] .hemi a', hall).forEach(function (a) { var v = D[ch].r[a.dataset.b][4][i], q = v ? Math.min(4, Math.floor(5 * (v[1] - 1) / n)) : 5; a.setAttribute('class', a.getAttribute('class').split(' ')[0] + ' q' + q + (v && v[1] <= 5 ? ' t5' : '')); }); };
    var best = function (D) { var i = met[ch], r = D[ch].r; return Object.keys(r).filter(function (b) { return r[b][4][i] && r[b][4][i][1] === 1; })[0]; };
    all('.chips[data-c] button', hall).forEach(function (b) { b.addEventListener('click', function () { var g = b.parentNode; press(all('button', g), b); met[ch] = +b.dataset.m; SD().then(function (D) { paint(D); sel2[ch] = best(D); card(D); }); }); });
    all('.scs1', hall).forEach(function (row) { row.addEventListener('click', function () { var i = +row.dataset.m, cs = all('.chips[data-c=' + ch + '] button', hall); met[ch] = i; press(cs, cs[i]); SD().then(function (D) { paint(D); if (!sel2[ch]) sel2[ch] = Object.keys(D[ch].r).filter(function (b) { return D[ch].r[b][0] === $('.seatc[data-c=' + ch + '] .sch1 b', hall).textContent; })[0]; card(D); }); }); });
    var cb = all('#sch button'); cb.forEach(function (b) { b.addEventListener('click', function () { press(cb, b); ch = b.dataset.c; all('.seatw [data-c]', hall).forEach(function (n) { n.hidden = n.dataset.c !== ch; }); saveSeat(); }); });
    hall.addEventListener('click', function (e) { var a = e.target.closest('.hemi a, .tf button'); if (!a || e.metaKey || e.ctrlKey) return; e.preventDefault(); SD().then(function (D) { sel2[ch] = a.dataset.b; card(D); }); });
    var old = noted('seat'); if (old) {
      cb.forEach(function (b) { if (b.dataset.c === old.ch && old.ch !== ch) b.click(); });
      if (Object.keys(old.sel).length) SD().then(function (D) { var now = ch; ['H', 'S'].forEach(function (c) { if (!D[c].r[old.sel[c]]) return; ch = c; met[c] = old.met[c]; sel2[c] = old.sel[c]; var cs = all('.chips[data-c=' + c + '] button', hall); press(cs, cs[met[c]]); paint(D); card(D); }); ch = now; saveSeat(); }).catch(function () {});
    }
  }
  // Toggles on the other home pages: House or Senate votes, and which list the leaderboard shows
  all('.vtog, .rtog').forEach(function (g) {
    var bs = all('button', g), sec = g.closest('.ks'), rank = g.classList.contains('rtog');
    bs.forEach(function (b, i) { b.addEventListener('click', function () { press(bs, b); (rank ? all('.rset', sec) : all('.vset > *', sec)).forEach(function (n, j) { n.hidden = j !== i; }); }); });
  });
  // State maps: a tap selects, a second tap (or the card) opens. The list does the same.
  all('[data-map]').forEach(function (m) {
    var A = all('.mp a', m), card = $('.msel', m), s = $('select', m);
    var choose = function (a) { A.forEach(function (x) { x.removeAttribute('aria-current'); }); a.setAttribute('aria-current', 'true'); all('[data-n]', card).forEach(function (n) { n.textContent = a.dataset.n; }); $('[data-s]', card).textContent = a.dataset.s; card.href = a.href; card.className = 'msel ' + a.className; if (s) { s.value = a.getAttribute('href'); s.dispatchEvent(new Event('sync')); } };
    A.forEach(function (a) { a.addEventListener('click', function (e) { if (e.metaKey || e.ctrlKey || a.hasAttribute('aria-current')) return; e.preventDefault(); choose(a); }); });
    if (s) { picker(s, { find: 'Find a state', width: 280, item: function (i, v) { return { name: v.text }; } }); s.addEventListener('sync', function () { var t = $('.pk span', m); if (t) t.textContent = s.options[s.selectedIndex].text; }); s.addEventListener('change', function () { var a = A.filter(function (x) { return x.getAttribute('href') === s.value; })[0]; if (a) choose(a); }); }
  });
  all('select.jump').forEach(function (s) { picker(s, { find: 'Find a state', width: 280, item: function (i, v) { return { name: v.text }; } }); s.addEventListener('change', function () { if (s.value) location.href = s.value; }); });
  var bigger = $('#bigger'); if (bigger) bigger.addEventListener('click', function () { var on = document.documentElement.classList.toggle('zoom'); bigger.setAttribute('aria-pressed', on); bigger.textContent = on ? 'A− Smaller text' : 'A+ Bigger text'; window.dispatchEvent(new Event('resize')); });
  // Terminal: pick an office on the left, its quarters and key numbers fill in
  var term = $('#term');
  if (term) {
    var TD = JSON.parse($('#termd').textContent.replace(/&lt;/g, '<')), box8 = $('.tdet', term), ti = 0, yrs = 8, tb = all('.mv button', term), yb = all('.rg button', term), NS8 = 'http://www.w3.org/2000/svg';
    var chart = function (h) {
      var W = 560, H = 380, m = Math.max.apply(null, h.map(function (q) { return q[1]; })) * 1.12, X = function (i) { return 34 + i * (W - 68) / Math.max(1, h.length - 1); }, Y = function (v) { return H - 26 - (H - 56) * v / m; }, sv = document.createElementNS(NS8, 'svg'), add = function (t, a, x) { var n = document.createElementNS(NS8, t); Object.keys(a).forEach(function (k) { n.setAttribute(k, a[k]); }); if (x) n.textContent = x; sv.append(n); };
      sv.setAttribute('viewBox', '0 0 ' + W + ' ' + H); sv.setAttribute('role', 'img'); sv.setAttribute('aria-label', 'Office spending by quarter'); var pt = h.map(function (q, i) { return X(i).toFixed(1) + ',' + Y(q[1]).toFixed(1); }).join(' ');
      add('polygon', { points: X(0) + ',' + (H - 26) + ' ' + pt + ' ' + X(h.length - 1) + ',' + (H - 26) }); add('polyline', { points: pt }); h.forEach(function (q, i) { add('circle', { cx: X(i), cy: Y(q[1]), r: 4 }); add('text', { x: X(i), y: Y(q[1]) - 11 }, '$' + Math.round(q[1] / 1000) + 'K'); add('text', { x: X(i), y: H - 6, 'class': 'q' }, q[0]); }); return sv;
    };
    var draw = function () { var d = TD[ti], f; box8.className = 'card tdet ' + d.c; ['n', 's', 'v', 'd'].forEach(function (k) { $('[data-f=' + k + ']', box8).textContent = d[k]; }); tint($('[data-f=d]', box8)); $('[data-f=u]', box8).href = d.u; f = el(d.p ? 'img' : 'span', 'face lg' + (d.p ? '' : ' none ' + d.c.replace('t', 'p')), d.p ? undefined : d.n.replace(/[^A-Z]/g, '').slice(0, 2)); if (d.p) { f.src = '/photos/m/' + d.p + '.webp'; f.alt = ''; } $('.th > .face', box8).replaceWith(f); (function (n) { var o = $('.ta svg', box8); o.replaceWith(n); })(chart(d.h.slice(-yrs - (yrs === 4 ? 1 : 0)))); all('.kn2 > div', term).forEach(function (r, i) { $('dt', r).textContent = d.k[i][0]; $('dd', r).textContent = d.k[i][1]; }); };
    tb.forEach(function (b) { b.addEventListener('click', function () { press(tb, b); ti = +b.dataset.i; draw(); }); }); yb.forEach(function (b) { b.addEventListener('click', function () { press(yb, b); yrs = +b.dataset.y; draw(); }); });
  }
  // Charts you can run a mouse or a finger along, as on a stock chart. A line snaps to the nearest period and the exact number rides with it.
  // Sideways moves the line, up and down still scrolls the page, and nothing on the page gets selected meanwhile.
  var money = function (n) { return (n < 0 ? '-$' : '$') + Math.abs(Math.round(n)).toLocaleString('en-US'); }, root = document.documentElement;
  var split = function (t) { var p = t.split('|'); return { l: p[0], v: +p[1] }; };
  var scrub = function (host, area, points, show, hide) {   // points(): [{l: period, v: dollars, x, y}] with x and y on screen
    var line = el('i', 'cx'), dot = el('i', 'cd'), at = -1, down = null, moved = false, kept = false;
    host.classList.add('scr'); host.append(line, dot);
    var off = function () { if (at < 0) return; at = -1; host.classList.remove('live'); hide(points()); };
    var pick = function (i, P) { P = P || points(); i = Math.max(0, Math.min(P.length - 1, i)); var h = host.getBoundingClientRect(), a = area().getBoundingClientRect(), p = P[i], bx = h.left + host.clientLeft, by = h.top + host.clientTop;
      line.style.cssText = 'left:' + (p.x - bx) + 'px;top:' + (a.top - by) + 'px;height:' + a.height + 'px'; dot.style.cssText = 'left:' + (p.x - bx) + 'px;top:' + (p.y - by) + 'px'; host.classList.add('live'); if (i !== at) { at = i; show(P, i); } };
    var near = function (e) { var P = points(), b = 0; P.forEach(function (p, i) { if (Math.abs(p.x - e.clientX) < Math.abs(P[b].x - e.clientX)) b = i; }); pick(b, P); };
    var end = function () { down = null; root.classList.remove('scrubbing'); };
    host.addEventListener('pointerdown', function (e) { if (e.button) return; down = e.clientX; moved = false; kept = false; root.classList.add('scrubbing'); var s = window.getSelection(); if (s && s.rangeCount) s.removeAllRanges(); if (!host.closest('a')) { try { host.setPointerCapture(e.pointerId); } catch (x) {} } near(e); });
    host.addEventListener('pointermove', function (e) { if (down !== null && Math.abs(e.clientX - down) > 8) moved = true; if (e.pointerType === 'mouse' || down !== null) near(e); });
    host.addEventListener('pointerup', function (e) { end(); if (e.pointerType !== 'mouse') { if (moved || host.closest('a')) off(); else kept = true; } });
    host.addEventListener('pointercancel', function () { end(); off(); });
    host.addEventListener('pointerleave', function (e) { if (down === null && !kept) off(); });
    host.addEventListener('click', function (e) { if (moved) { e.preventDefault(); e.stopPropagation(); moved = false; } }, true);
    ['selectstart', 'dragstart'].forEach(function (n) { host.addEventListener(n, function (e) { e.preventDefault(); }); });
    if (!host.closest('a')) host.addEventListener('mousedown', function (e) { e.preventDefault(); });
    host.addEventListener('contextmenu', function (e) { if (down !== null) e.preventDefault(); });
    document.addEventListener('pointerdown', function (e) { if (kept && !host.contains(e.target)) { kept = false; off(); } });
    window.addEventListener('pointerup', end); window.addEventListener('blur', end); window.addEventListener('resize', off);
    return { pick: pick, off: off, at: function () { return at; } };
  };
  // The number above the chart: it sits over the newest period, and follows the line while you move
  var rides = function (rd, area, points, name) {
    var put = function (P, i) { var p = P[i], q = P[i - 1], d = q ? p.v - q.v : 0, bx = el('div'), r, w;
      bx.append(el('span', '', p.l), el('b', 'num', money(p.v))); if (q) bx.append(el('small', d > 0 ? 'up' : d < 0 ? 'down' : '', (d > 0 ? '▲ ' : d < 0 ? '▼ ' : '= ') + money(Math.abs(d)) + (q.v > 0 ? ' (' + Math.abs(100 * d / q.v).toFixed(1) + '%)' : '') + ' from ' + q.l));
      rd.replaceChildren(bx); r = rd.getBoundingClientRect(); w = bx.offsetWidth; bx.style.left = Math.max(0, Math.min(r.width - w, p.x - r.left - w / 2)) + 'px'; area().setAttribute('aria-valuenow', i + 1); area().setAttribute('aria-valuetext', p.l + ', ' + money(p.v)); };
    var last = function (P) { put(P, P.length - 1); };
    return { put: put, last: last, keys: function (S) { var a = area(), P = points(); a.tabIndex = 0; a.setAttribute('role', 'slider'); a.setAttribute('aria-label', name); a.setAttribute('aria-valuemin', 1); a.setAttribute('aria-valuemax', P.length); last(P);
      a.addEventListener('keydown', function (e) { var n = points().length, i = S.at() < 0 ? n - 1 : S.at(), k = { ArrowLeft: i - 1, ArrowRight: i + 1, Home: 0, End: n - 1 }[e.key]; if (k === undefined) return; e.preventDefault(); S.pick(k); }); a.addEventListener('blur', S.off); } };
  };
  var onsvg = function (sv, L) { var b = sv.getBoundingClientRect(), vb = sv.viewBox.baseVal; return L.map(function (p) { return { l: p.l, v: p.v, x: b.left + (p.cx - vb.x) / vb.width * b.width, y: b.top + (p.cy - vb.y) / vb.height * b.height }; }); };
  var riding = function (host, rd, area, points, name) { var R = rides(rd, area, points, name), S = scrub(host, area, points, R.put, R.last); R.keys(S); window.addEventListener('resize', function () { R.last(points()); }); if (document.fonts) document.fonts.ready.then(function () { if (S.at() < 0) R.last(points()); }); return R; };
  all('svg.q').forEach(function (sv) {
    var rd = sv.previousElementSibling, L = all('g', sv).map(function (g) { var t = $('title', g).textContent, c = $('circle', g), k = t.lastIndexOf(': '); return { l: t.slice(0, k), v: +t.slice(k + 2).replace(/[$,]/g, ''), cx: +c.getAttribute('cx'), cy: +c.getAttribute('cy') }; });
    if (!rd || !rd.classList.contains('rd') || L.length < 2 || L.some(function (p) { return isNaN(p.v); })) { if (rd && rd.classList.contains('rd')) rd.remove(); return; }
    all('title', sv).forEach(function (t) { t.remove(); }); var h = el('div', 'qh'); sv.before(h); h.append(sv);
    riding(h, rd, function () { return sv; }, function () { return onsvg(sv, L); }, 'Office spending by period');
  });
  all('.bars8').forEach(function (b) { var D = all('div', b); riding(b, b.previousElementSibling, function () { return b; }, function () { return D.map(function (d) { var p = split(d.dataset.v), r = $('i', d).getBoundingClientRect(); p.x = r.left + r.width / 2; p.y = r.top; return p; }); }, 'Office spending by quarter'); });
  if (term) { var tbox = $('.ta', term), tpts = function () { return onsvg($('svg', tbox), TD[ti].h.slice(-yrs - (yrs === 4 ? 1 : 0)).map(function (q, i) { var c = all('circle', tbox)[i]; return { l: q[2], v: q[1], cx: +c.getAttribute('cx'), cy: +c.getAttribute('cy') }; })); }; draw(); var tr = riding(tbox, tbox.previousElementSibling, function () { return tbox; }, tpts, 'Office spending by quarter'); tb.concat(yb).forEach(function (b) { b.addEventListener('click', function () { tbox.append($('.cx', term) || el('i', 'cx'), $('.cd', term) || el('i', 'cd')); tr.last(tpts()); }); }); }
  // Money tiles: the tile's own number changes as you move along its line
  all('svg.sp[data-v]').forEach(function (sv) {
    var a = sv.closest('a'), b = $('b', a), c = $('.chg', a) || b.nextElementSibling, was = b.textContent, L = sv.dataset.v.split(';').map(split), pl = $('polyline', sv).getAttribute('points').split(' '), old;
    L.forEach(function (p, i) { var k = pl[i].split(','); p.cx = +k[0]; p.cy = +k[1]; });
    scrub(a, function () { return sv; }, function () { return onsvg(sv, L); }, function (P, i) { if (!old) old = [].slice.call(c.childNodes); b.textContent = '$' + (P[i].v / 1e6).toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + 'M'; c.replaceChildren(el('span', '', P[i].l)); }, function () { b.textContent = was; if (old) c.replaceChildren.apply(c, old); old = null; });
  });
  // Rows that page sideways: arrows move by one screenful and say where you are.
  all('.pg').forEach(function (g) {
    var home = g.closest('.vr'), rows = home ? all('.tks', home) : all('.grp .shelf'), lab = $('span', g), bs = all('button', g);
    var cur = function () { return rows.filter(function (x) { return x.offsetParent; })[0]; };
    var tell = function () { var x = cur(); if (!x) return; var k = x.children, w = k[0].offsetWidth || 1, gap = k[1] ? k[1].offsetLeft - k[0].offsetLeft - w : 0, per = Math.max(1, Math.round((x.clientWidth + gap) / (w + gap))), a = Math.round(x.scrollLeft / (w + gap)), last = Math.min(k.length, a + per); g.hidden = k.length <= per; if (g.dataset.what === 'Lists') lab.textContent = 'Lists ' + (a + 1) + (last > a + 1 ? '–' + last : '') + ' of ' + k.length; bs[0].disabled = a <= 0; bs[1].disabled = last >= k.length; };
    bs.forEach(function (b) { b.addEventListener('click', function () { var x = cur(); x.scrollBy({ left: b.dataset.d * (x.clientWidth + 12), behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); }); });
    rows.forEach(function (x) { x.addEventListener('scroll', function () { clearTimeout(x._t); x._t = setTimeout(tell, 90); }); }); all('nav.tabs a').forEach(function (a) { a.addEventListener('click', function () { setTimeout(tell, 0); }); });
    window.addEventListener('resize', tell); window.addEventListener('load', tell); tell();
  });
  // Every state: three ways to sort
  var sts = $('#sts');
  if (sts) { var box9 = $('#st15'), K0 = all('a', box9), bb = all('button', sts); bb.forEach(function (b) { b.addEventListener('click', function () { press(bb, b); var k = b.dataset.k; box9.append.apply(box9, k === 'n' ? K0 : K0.slice().sort(k === 'a' ? function (x, y) { return x.title.localeCompare(y.title); } : function (x, y) { return y.dataset.c - x.dataset.c; })); }); }); }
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
  // Wide tables: pin the name column and show when there is more to the right
  all('.scroll').forEach(function (b) {
    var t = $('table', b); if (!t) return; var c = $('tbody .cellm', t), k = c ? c.closest('td').cellIndex : -1;
    if (k > -1) all('tr', t).forEach(function (r) { if (r.cells[k]) r.cells[k].classList.add('pin'); });
    var see = function () { b.classList.toggle('wide0', b.scrollWidth > b.clientWidth + 1); b.classList.toggle('more0', b.scrollLeft + b.clientWidth < b.scrollWidth - 4); if (b.scrollWidth > b.clientWidth + 1) { b.tabIndex = 0; b.setAttribute('role', 'region'); b.setAttribute('aria-label', 'Table, scrolls sideways'); } else b.removeAttribute('tabindex'); };
    b.addEventListener('scroll', see, { passive: true }); if (window.ResizeObserver) new ResizeObserver(see).observe(b); see();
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
  // Contact: plain mailto links to hello@memberspending.com (they work without JS); here the message also names the page
  all('a.mailus').forEach(function (b) {
    b.addEventListener('click', function (ev) {
      ev.preventDefault();
      location.href = 'mailto:hello@memberspending.com?subject=' + encodeURIComponent('MemberSpending: ' + document.title.split(' | ')[0]) + '&body=' + encodeURIComponent('\n\nPage: ' + location.origin + location.pathname);
    });
  });
  // Report a problem: a plain mailto (page address already in it); this only counts the click, with public page data, never anything about the visitor
  // Check this number: the panel is a native popover; this only counts which number was checked (public page data, nothing about the visitor).
  all('button.chk').forEach(function (b) {
    b.addEventListener('click', function () { if (window.dataLayer) dataLayer.push({ event: 'check_number', number_id: b.dataset.id || '', source: b.dataset.src || '', page_type: /^\/senator\//.test(location.pathname) ? 'senator' : 'member' }); });
  });
  all('a.report').forEach(function (a) {
    a.addEventListener('click', function () { if (window.dataLayer) dataLayer.push({ event: 'report_problem', number_id: a.dataset.id || '', source: a.dataset.src || '', page_type: a.dataset.pt || '' }); });
  });
  // Every other tab, sort, filter, list and picker in the page. The comparison and the seat picker keep their own; the birth year is never kept.
  var main = $('main'); if (main) {
    var mem = 'here:' + location.pathname, M = noted(mem) || { on: [], val: {}, open: {}, roll: {} }, out9 = '#deck,#seats,#byear,.pkp,select.jump';
    var where = function (n) { var p = []; for (; n && n !== main; n = n.parentElement) p.unshift([].indexOf.call(n.parentElement.children, n)); return p.join('.'); };
    var at9 = function (p) { return p.split('.').reduce(function (n, i) { return n && n.children[i]; }, main); };
    var state = function (n) { return n.getAttribute('aria-pressed') || n.getAttribute('aria-current') || (n.closest('th') && n.closest('th').getAttribute('aria-sort')) || ''; };
    var set = function (n, go) { if (n && main.contains(n) && !n.closest(out9)) go(n); }, each = function (o, f) { Object.keys(o).forEach(function (k) { set(at9(k), function (n) { f(n, o[k]); }); }); };
    M.on.forEach(function (x) { set(at9(x[0]), function (n) { if (n.closest('.usa') && !matchMedia('(min-width:701px)').matches) return; for (var i = 0; i < 2 && state(n) !== x[1]; i++) n.click(); }); });
    each(M.val, function (n, v) { if (n.value === v || !/^(SELECT|INPUT)$/.test(n.tagName)) return; n.value = v; n.dispatchEvent(new Event(n.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true })); });
    each(M.open, function (n, v) { if (n.tagName === 'DETAILS') n.open = v; });
    var roll = function () { each(M.roll, function (n, v) { n.scrollTo({ left: v, behavior: 'instant' }); }); }; roll();
    main.addEventListener('click', function (e) { var n = e.target.closest('button[aria-pressed],thead th button,.usa a,[data-map] .mp a'); set(n, function () { setTimeout(function () {
      if (!main.contains(n) || n.tagName === 'A' && !e.defaultPrevented) return; var p = where(n), v = state(n);
      M.on = M.on.filter(function (x) { var o = at9(x[0]); return x[0] !== p && o && state(o) === x[1]; }); if (v && v !== 'false') M.on.push([p, v]); note(mem, M);
    }, 0); }); });
    ['change', 'input'].forEach(function (t) { main.addEventListener(t, function (e) { set(e.target, function (n) { if (/^(SELECT|INPUT)$/.test(n.tagName)) { M.val[where(n)] = n.value; note(mem, M); } }); }, true); });
    main.addEventListener('toggle', function (e) { set(e.target, function (n) { M.open[where(n)] = n.open; note(mem, M); }); }, true);
    main.addEventListener('scroll', function (e) { var n = e.target; if (n === document || !n.closest) return; set(n, function () { clearTimeout(n._r); n._r = setTimeout(function () { if (!main.contains(n)) return; M.roll[where(n)] = n.scrollLeft; note(mem, M); }, 200); }); }, true);
  }
  // Data drop timers (scripts/schedule.py writes the dates into the page). Without this script the page keeps its build-day text.
  // Under a day the digits tick each second; with reduced motion the text is plain ("in about 3 hours"). Never a zero or negative count:
  // a passed date switches to its own words ("Checking every day now", "Running late, checking daily").
  var cds = all('.tmr[data-cd]');
  if (cds.length) {
    var still = matchMedia('(prefers-reduced-motion: reduce)').matches, DAY = 864e5, two = function (n) { return (n < 10 ? '0' : '') + n; };
    var left = function (ms) {
      if (ms >= DAY) { var d = Math.round(ms / DAY); return 'in ' + d + ' day' + (d === 1 ? '' : 's'); }
      if (still) { var h = Math.round(ms / 36e5); return h >= 1 ? 'in about ' + h + ' hour' + (h === 1 ? '' : 's') : 'in under an hour'; }
      var s = Math.max(1, Math.ceil(ms / 1e3)), H = Math.floor(s / 3600), M = Math.floor(s % 3600 / 60);
      return 'in ' + (H ? H + 'h ' + two(M) + 'm ' + two(s % 60) : M ? M + 'm ' + two(s % 60) : s) + 's';
    };
    var tick = function () {
      var now = Date.now(), fast = false;
      cds.forEach(function (c) {
        var d = c.dataset, at = Date.parse(d.at), t, n = '';
        if (d.k === 'daily') { while (at <= now) at += DAY * (+d.step || 1); t = d.lead; n = left(at - now); }
        else if (d.news && now < Date.parse(d.news)) t = d.nt;
        else if (now >= at) t = d.k === 'window' ? (now <= Date.parse(d.end) ? d.open : d.late) : d.after || d.lead;
        else { t = d.lead; n = left(at - now); }
        if (n && at - now < DAY) fast = true;
        if (c._t === t + n) return; c._t = t + n; c.textContent = t;
        if (n) { var b = document.createElement('b'); b.className = 'cdn'; b.textContent = n; c.append(' ', b); }
      });
      setTimeout(tick, fast && !still ? 1000 - Date.now() % 1000 : 6e4);
    };
    tick();
  }
  // The card drawer (drawer.js): at once where there are numbers to add or an example card, else when the page is idle. Its data loads only when opened.
  var dj = function () { var d = document.createElement('script'); d.src = '/drawer.js?' + VS; document.head.append(d); };
  if ($('[data-add],[data-example]')) dj(); else if (window.requestIdleCallback) requestIdleCallback(dj, { timeout: 3000 }); else setTimeout(dj, 1500);
})();
