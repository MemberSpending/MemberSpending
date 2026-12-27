"""The eleven other home pages people can pick (from "MemberSpending - The Floor.pdf"). Same numbers as the main home page, each with its own layout.
Every figure here is worked out from the data; no member is chosen by hand. Party color is only ever a member's own party."""
import json, re, statistics as st
from collections import Counter
from types import SimpleNamespace as NS

LOOKS = [  # key, name, one line, page bg, panel, ink, accent
    ("floor", "The Floor", "Every seat, poster type", "#071230", "#fff", "#fff", "#e01f2d"), ("score", "Scoreboard", "Stadium board", "#050f26", "#0b1b40", "#ffd23f", "#ffd23f"), ("receipt", "Receipt", "Printed like a store receipt", "#1747cd", "#fff", "#0a1f44", "#d8261d"),
    ("map", "Map", "Start with your state", "#fff", "#eef2ff", "#0a1f44", "#1747cd"), ("terminal", "Terminal", "Lists, charts, key numbers", "#f2f5fb", "#fff", "#0a1f44", "#1747cd"), ("cards", "Trading Cards", "Members as cards", "#e8effc", "#fff", "#0a1f44", "#1747cd"),
    ("ballot", "Ballot", "Paper form with ovals", "#dbe2ef", "#fff", "#111", "#111"), ("plain", "Plain and Big", "Large, simple, few steps", "#fff", "#fff", "#0a1f44", "#1747cd"), ("story", "Story", "One chart at a time", "#fff", "#1747cd", "#0a1f44", "#d8261d"),
    ("widgets", "Widgets", "Rounded tiles", "#e8effc", "#fff", "#0a1f44", "#1747cd"), ("flag", "Flag", "Stars and stripes", "#d8261d", "#fff", "#0a1f44", "#1747cd")]
KEYS = [k for k, *_ in LOOKS]
SKETCH = {  # small drawing of each layout for the theme picker: x y w h color-slot
    "": "0 0 48 11 d|52 0 48 11 r|0 15 100 5 k|0 24 18 36 r|21 24 58 36 p|82 24 18 36 d", "floor": "0 0 70 9 k|0 14 58 30 d|62 14 38 30 p|0 48 100 12 p", "score": "0 0 100 18 p|0 22 100 5 k|0 30 100 5 p|0 38 100 5 k|0 46 100 5 p|0 54 100 5 k", "receipt": "0 4 24 12 p|32 0 36 60 p|76 4 24 10 p|76 18 24 10 p|76 32 24 10 p",
    "map": "0 0 28 26 k|38 8 9 9 d|50 3 9 9 r|62 8 9 9 d|50 16 14 14 r|68 20 9 9 d|0 36 46 24 p|52 36 48 24 p", "terminal": "0 0 100 6 p|0 10 32 50 p|35 10 40 50 p|78 10 22 24 p|78 37 22 23 p", "cards": "0 6 17 34 r|20 3 17 34 d|41 0 17 34 r|62 3 17 34 r|83 6 17 34 d|0 46 100 14 p",
    "ballot": "4 0 92 60 p|10 6 50 12 k|64 6 26 12 a|10 24 24 30 k|38 24 24 30 k|66 24 24 30 k", "plain": "0 0 80 14 k|0 19 62 9 a|0 34 31 26 d|34 34 31 26 k|68 34 31 26 r", "story": "0 0 42 24 k|50 26 7 14 d|60 20 7 20 d|70 24 7 16 d|80 12 7 28 d|90 2 8 38 r|0 46 100 14 a", "widgets": "0 0 38 26 p|42 0 28 26 p|74 0 26 26 k|0 31 56 29 p|60 31 40 29 p",
    "flag": "0 0 40 26 d|40 0 60 8 r|40 8 60 9 w|40 17 60 9 r|0 26 100 9 w|0 35 100 9 r|0 44 100 9 w|0 53 100 8 r"}

def picker(e):
    """The Theme panel: a drawing of every layout, twelve in all."""
    def one(k, n, t, bg, p, ink, a):
        C = dict(d="#305bff", r="#d9343a", k=ink, p=p, a=a, w="#fff")
        rects = "".join('<rect x="{}" y="{}" width="{}" height="{}" fill="{}"/>'.format(*q[:4], C[q[4]]) for q in (x.split() for x in SKETCH[k].split("|")))
        return f'<button type="button" data-t="{k}" aria-pressed="{"false" if k else "true"}"><svg viewBox="-8 -8 116 76" style="background:{bg}" aria-hidden="true">{rects}</svg><span>{n}</span><small>{t}</small></button>'
    return "".join(one(*x) for x in [("", "Results Board", "The main design", "#070c1f", "#1a2545", "#fff", "#fff")] + LOOKS)

def build(ns):
    g = NS(**ns); e, R, Q, PQ, QS, qn, usd = g.e, g.R, g.Q, g.PQ, g.QS, g.qn, g.usd
    FULL, STATES, SA, held, chip, chg_of, face, tc = g.FULL, g.STATES, g.SA, g.held, g.chip, g.chg_of, g.face, g.tc
    total = sum(m[Q]["total"] for m in g.SOD["members"].values() if Q in m); was = sum(m[PQ]["total"] for m in g.SOD["members"].values() if PQ in m); T = f"${total/1e6:,.1f}M"; up = chip((total - was, 100 * (total - was) / was))
    top = R["total-spending"]["rows"]; N = len(top); avg = st.mean(v for _, v in top); lead = top[0][0]
    cat = lambda c: sum(m[Q]["cats"].get(c, 0) for m in g.SOD["members"].values() if Q in m)
    old = lambda c: sum(m[PQ]["cats"].get(c, 0) for m in g.SOD["members"].values() if PQ in m); cchip = lambda c: chip((cat(c) - old(c), 100 * (cat(c) - old(c)) / old(c)))
    nH, nS = len(g.ROLLS), len(g.SV["rolls"])

    # ---- shared pieces, styled differently by each look
    def sec(eye, title, body, tools="", cls="", id=""):
        return f'<section class="ks {cls}"{f' id="{id}"' if id else ""}><header class="kh"><div>{f"<p>{eye}</p>" if eye else ""}<h2>{title}</h2></div>{f'<div class="kt">{tools}</div>' if tools else ""}</header>{body}</section>'
    def find(btn, ph="ZIP code or a name", label=""):
        return f'<form class="bf" role="search" action="/">{f"<label>{label}</label>" if label else ""}<div><input name="q" type="search" placeholder="{ph}" aria-label="ZIP code or a name" autocomplete="off" spellcheck="false"><button>{btn}</button></div><ul class="hits" aria-live="polite"></ul></form>'
    def rows(key="total-spending", n=5, ch=True):
        r = R[key]; m = r["rows"][0][1]; o = ""
        for x, v in r["rows"][:n]:
            o += f'<li class="{tc(x)}"><a href="{x["url"]}"><i class="rk">{r["pos"][x["b"]]}</i>{face(x)}<span class="nm"><b>{e(x["name"])}</b><small>{x["party"]} · {x["dist"]}</small></span><span class="br"><i style="width:{100*v/m:.1f}%"></i></span><span class="ch">{(chip(chg_of(x)) if chg_of(x) else "") if ch else ""}</span><b class="num">{r["fmt"](v)}</b></a></li>'
        return f'<ol class="r5">{o}</ol>'
    allv = f'<span class="vtog"><button type="button" data-v="0" aria-pressed="true">House</button><button type="button" data-v="1" aria-pressed="false">Senate</button></span>'
    def votes(n=8):
        return f'<div class="vset">{g.tickets(g.ROLLS, n)}<div hidden>{g.tickets(g.SV["rolls"], n)}</div></div><p class="kn">The mark on each bar is the yes votes needed. Blue is Democrats, red is Republicans, gray is independents. <a href="/votes/">All {nH} House votes →</a> <a href="/votes/senate/">All {nS:,} Senate votes →</a></p>'
    lists = f'<nav class="chips tabs" aria-label="Groups of lists">{g.gnav}</nav>{g.groups(None)}'
    listool = g.arrows("Lists") + '<a href="/rankings/">All leaderboards →</a>'
    money = f'<nav class="idx" aria-label="House spending, {qn(Q)}">{g.idx}</nav>'
    moneyt = '<a href="/category/">All categories →</a>'
    def compare(eye, title):
        d = g.deck.replace("Compare any two members", title); return f'<div class="ks kcmp"><p class="eye">{eye}</p>{d}</div>'
    s0 = lead["state"]; seat = lambda s: f'{SA[s]["seats"]} seat{"" if SA[s]["seats"] == 1 else "s"}'
    def mapgrid(cls="mp"):
        return f'<nav class="{cls}" aria-label="States">' + "".join(f'<a href="/state/{s.lower()}/" class="{held(s)}" style="--r:{int(g.pos[s][0])+1};--c:{int(g.pos[s][1])+1};--n:{SA[s]["seats"]}" data-n="{STATES[s]}" data-s="{seat(s)}" title="{STATES[s]}: {g.split(s)}"{" aria-current=true" if s == s0 else ""}><b>{s}</b><small>{SA[s]["seats"]}</small></a>' for s in g.byn) + "</nav>"
    chosen = f'<a class="msel {held(s0)}" href="/state/{s0.lower()}/"><small>Selected</small><b><span data-n>{STATES[s0]}</span> · <span data-s>{seat(s0)}</span></b><span>Open <span data-n>{STATES[s0]}</span> →</span></a>'
    sopts = "".join(f'<option value="/state/{s.lower()}/"{" selected" if s == s0 else ""}>{n}</option>' for s, n in sorted(STATES.items(), key=lambda t: t[1]))
    def statemap(eye, title):
        return f'<section class="ks kmap" data-map><div class="ml"><p class="eye">{eye}</p><h2>{title}</h2><p>Each square is a state or territory; the small number is its House seats. Tap one to see every member from there, what their offices spent and how they voted.</p><label>Or choose from a list</label><select aria-label="State">{sopts}</select>{chosen}</div>{mapgrid()}</section>'
    foot = f'<p class="src">{g.S_SOD} {g.S_ROLL} {g.S_SV} Change is from {qn(PQ)}. The timing of bills can move an office\'s total a lot.</p>'
    ql = lambda q: f'{q[4:].strip("-").upper()} {q[2:4]}'
    hist = lambda x: [(q, x["sod"][q]["total"]) for q in QS if q in x["sod"]]
    P = {}

    # 1 ---- The Floor: every seat, then the leaderboard
    tabs = [("total-spending", "Total spending"), ("movers", "Largest increase"), ("cat:Ads and town hall calls", "Ads and calls"), ("cat:Mail and printing", "Mail")]
    tabs = [(k, n) for k, n in tabs if k in R]
    boxes = "".join(f'<a href="{g.rurl("cat:" + c)}"><small>{n}</small><b>${cat(c)/1e6:,.1f}M</b>{cchip(c)}</a>' for c, n in (("Staff pay", "Staff pay"), ("Ads and town hall calls", "Ads and calls"), ("Mail and printing", "Mail"), ("Travel", "Travel")))
    pick = re.sub(r'<div class="strip"><h2>Pick a seat</h2>.*?<div class="stools">(.*?)</div></div>', r'<div class="fsch">\1</div>', g.pick, count=1, flags=re.S)
    P["floor"] = f'''<div class="band"><p class="eye">The House · 435 seats · tap any one</p><p class="h0">The House spent <em>{T}</em><br>this quarter.</p>{pick}</div>
<div class="band lt">{sec(f"The leaderboard · House · {qn(Q)}", "Highest totals", '<div class="fl"><div>' + "".join(f'<div class="rset"{"" if i == 0 else " hidden"}>{rows(k)}<p class="kn"><a href="{g.rurl(k)}">See all {len(R[k]["rows"])} offices →</a></p></div>' for i, (k, _) in enumerate(tabs)) + f'</div><aside><a class="tot" href="/rankings/total-spending/"><small>All offices together</small><b>{T}</b><span>{up} from a year ago</span></a><div class="bx">{boxes}</div><p class="kn">▲▼ compare with the same quarter a year earlier. Up or down is not good or bad.</p></aside></div>', '<span class="rtog">' + "".join(f'<button type="button" data-v="{i}" aria-pressed="{"false" if i else "true"}">{n}</button>' for i, (_, n) in enumerate(tabs)) + "</span>")}</div>
<div class="band">{sec(f"Roll call · {g.nth(g.CONGRESS)} Congress", "The latest votes", votes(), allv)}</div><div class="band lt">{compare("Side by side", "Compare any two members")}</div>
<div class="band">{sec(f"{len(g.shown)} lists", "Top of every list", lists, listool)}</div><div class="band lt">{sec(f"All offices · {qn(Q)}", "Where the money went", money, moneyt)}{statemap("Home states", "Pick a state")}{foot}</div>'''

    # 2 ---- Scoreboard
    P["score"] = f'''<div class="jumbo"><div><small>From a year ago</small><b>{up}</b></div><div class="mid0"><small>The House spent · {qn(Q)}</small><b>{T}</b></div><div><small>Offices reporting</small><b>{N}</b></div></div>
{sec("", "Standings · Office spending", rows(), f'<a href="/rankings/total-spending/">All {N} offices →</a>')}{sec("", "Final scores · Latest votes", votes(), allv)}{sec(f"All House offices · {qn(Q)}", "Box score · Where the money went", money, moneyt)}{sec(f"{len(g.shown)} lists · top five on each board", "More standings", lists, listool)}{compare("The matchup", "Head to head · Any two members")}{statemap("Home states", "Pick a state")}{foot}'''

    # 3 ---- Receipt: one average office, printed line by line
    lines = [(c, st.mean(x["q"]["cats"].get(c, 0) for x in FULL)) for c in g.CATS]
    paper = f'''<div class="paper"><h2>U.S. House of Representatives</h2><p>One average office · {qn(Q)}<br>Taxpayer money</p><dl>{"".join(f"<div><dt>{e(c)}</dt><dd>{v:,.0f}</dd></div>" for c, v in lines)}</dl><dl class="tt"><div><dt>Total</dt><dd>{usd(avg)}</dd></div></dl><dl><div><dt>All House offices</dt><dd>{T}</dd></div><div><dt>vs a year ago</dt><dd>{up}</dd></div></dl><h3>Highest totals this quarter</h3><ol>{"".join(f'<li class="{tc(x)}"><a href="{x["url"]}">{face(x)}<span>{i}. {e(x["name"])} <b>({x["party"][0]}) {x["dist"]}</b></span><span>{v:,.0f}</span></a></li>' for i, (x, v) in enumerate(top[:5], 1))}</ol><i class="barcode" aria-hidden="true"></i><p>Thank you for paying attention<br><small>Not a stock market · Nothing here is for sale</small></p></div>'''
    P["receipt"] = f'''<div class="rc"><div class="rl"><p class="h0">Here’s the receipt.</p><p>Every quarter, each House office files what it spent. We print it out like a store receipt, line by line. The average covers the {N} offices open for the full quarter.</p>{find("Print", label="Print your member’s receipt")}</div>{paper}<div class="rr"><p class="eye">At the counter · Latest votes</p>{g.tickets(g.ROLLS, 4)}<a href="/votes/">All {nH} votes →</a></div></div>
{sec(f"{len(g.shown)} more tabs · top five on each", "More receipts.", lists, listool)}{sec(f"All offices added up · {qn(Q)}", "Department totals.", money, moneyt)}{compare("Two receipts, side by side", "Split the check: compare two members.")}{sec("At the counter", "Every recent vote.", votes(), allv)}{statemap("Store locator", "Find your state.")}{foot}'''

    # 4 ---- Map
    P["map"] = f'''<section class="mh" data-map><div class="mt"><p class="h0">Start with your <em>state.</em></p><p>Bigger circle, more House seats. Blue: Democrats hold more of them. Red: Republicans hold more. Tap one to see what its members spent and how they voted.</p>{find("Go", "ZIP code", "Or type your ZIP code")}{chosen}</div>{mapgrid("mp bub")}<div class="mz"><small>All House offices · {qn(Q)}</small><b>{T}</b><span>{up} from a year ago</span></div></section>
<div class="two">{sec("", "Highest totals this quarter", rows())}{sec("", "Latest votes", votes(5), allv)}</div>{sec(f"All House offices · {qn(Q)}", "Where the money went", money, moneyt)}{sec(f"{len(g.shown)} lists", "Top of every list", lists, listool)}{compare("Side by side", "Compare any two members")}{foot}'''

    # 5 ---- Terminal: largest changes, one office in detail
    mv = [x for x in FULL if chg_of(x)]; mv.sort(key=lambda x: chg_of(x)[1]); mv = mv[::-1][:8] + mv[:6][::-1]
    pos = R["total-spending"]["pos"]; miss = {x["b"]: v for x, v in R["missed-votes"]["rows"]}
    def det(x):
        c = x["q"]["cats"]; h = hist(x); vt = g.V.get(x["b"], {}); wp = f"{100*vt['pl_with']/vt['pl']:.1f}%" if vt.get("pl") and vt.get("held", 0) >= 50 and x["party"] != "Independent" else "n/a"; d = chg_of(x)
        return dict(n=x["name"], s=f'{x["dist"]} · {x["party"]}', u=x["url"], p=x["b"] if x["photo"] else "", c=tc(x), v=usd(x["q"]["total"]), d=f'{"▲" if d[0] >= 0 else "▼"} {usd(abs(d[0]))} ({abs(d[1]):.1f}%)', h=[[ql(q), round(v), qn(q)] for q, v in h],
            k=[["Rank", f'{pos[x["b"]]} of {N}'], ["Staff pay", usd(c.get("Staff pay", 0))], ["Mail and printing", usd(c.get("Mail and printing", 0))], ["Ads and town hall calls", usd(c.get("Ads and town hall calls", 0))], ["Votes missed", f'{miss[x["b"]]:.1f}%' if x["b"] in miss else "n/a"], ["With own party", wp], [f"Lowest of {len(h)} quarters", usd(min(v for _, v in h))]])
    D_ = [det(x) for x in mv]; q0 = D_[0]
    def area(h):
        m = max(v for _, v in h) * 1.12; w, H = 560, 380; X = [34 + i * (w - 68) / max(1, len(h) - 1) for i in range(len(h))]; Y = [H - 26 - (H - 56) * v / m for _, v in h]; pt = " ".join(f"{a:.1f},{b:.1f}" for a, b in zip(X, Y))
        return f'<svg viewBox="0 0 {w} {H}" role="img" aria-label="Office spending by quarter"><polygon points="{X[0]:.1f},{H-26} {pt} {X[-1]:.1f},{H-26}"/><polyline points="{pt}"/>' + "".join(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="4"/><text x="{a:.1f}" y="{b-11:.1f}">${v/1000:,.0f}K</text><text class="q" x="{a:.1f}" y="{H-6}">{q}</text>' for a, b, (q, v) in zip(X, Y, h)) + "</svg>"
    mvl = "".join(f'<li class="{tc(x)}"><button type="button" data-i="{i}" aria-pressed="{"false" if i else "true"}">{face(x)}<b>{x["dist"]}</b><span>{e(x["last"])}</span>{g.spark([v for _, v in hist(x)], 60, 22, chg_of(x))}<b class="num">{usd(x["q"]["total"])}</b>{chip(chg_of(x))}</button></li>' for i, x in enumerate(mv))
    quote = "".join(f'<a href="{u}"><small>{n}</small><b>{v}</b>{c}</a>' for n, v, c, u in [("House · all offices", T, up, "/rankings/total-spending/")] + [(c, f"${cat(c)/1e6:,.1f}M", cchip(c), g.rurl("cat:" + c)) for c in g.CATS])
    P["terminal"] = f'''<nav class="quote" aria-label="House totals">{quote}</nav><div class="term" id="term"><section class="card"><h2>Largest changes <small>vs a year ago</small></h2><ol class="mv">{mvl}</ol><p class="kn"><a href="/rankings/movers/">All offices →</a></p></section>
<section class="card tdet {q0["c"]}"><div class="th">{face(mv[0], True)}<div><small data-f="s">{q0["s"]}</small><h2 data-f="n">{e(q0["n"])}</h2></div><div class="rg"><button type="button" data-y="4" aria-pressed="false">1Y</button><button type="button" data-y="8" aria-pressed="true">2Y</button></div></div><p class="tv"><b data-f="v">{q0["v"]}</b> <span data-f="d">{q0["d"]}</span></p><p class="kn">Office spending, {qn(Q)} · taxpayer money · House average {usd(avg)}. Change is from {qn(PQ)}.</p><div class="rd"></div><div class="ta">{area(hist(mv[0]) and [(ql(q), v) for q, v in hist(mv[0])])}</div><a class="go" data-f="u" href="{q0["u"]}">Open this member →</a></section>
<div><section class="card"><h2>Key numbers</h2><dl class="kn2">{"".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in q0["k"])}</dl></section><section class="card tvs"><h2>Latest votes</h2>{g.tickets(g.ROLLS, 4)}</section></div></div><script type="application/json" id="termd">{json.dumps(D_, separators=(",", ":"), ensure_ascii=False).replace("<", "&lt;")}</script>
{sec(f"{len(g.shown)} lists", "Screeners · top five on every list", lists, listool)}{sec(f"Roll call · {g.nth(g.CONGRESS)} Congress", "Latest votes", votes(), allv)}{compare("Side by side", "Compare two members")}{statemap("States and territories", "Browse by state")}{foot}'''

    # 6 ---- Trading cards
    fan = "".join(f'<a class="tcd {tc(x)}" href="{x["url"]}"><span class="t1"><b>#{i}</b><i>{x["dist"]}</i></span>{face(x, True)}<strong>{e(x["name"])}</strong><small>{x["party"]}</small><dl><div><dt>Spent</dt><dd>{usd(v)}</dd></div><div><dt>Change</dt><dd>{chip(chg_of(x))}</dd></div></dl></a>' for i, (x, v) in enumerate(top[:5], 1))
    P["cards"] = f'''<div class="ch0"><p class="eye">{qn(Q)} · The five highest totals</p><p class="h0">Every member of Congress gets a card.</p><p>On the front: who they are. On the back: what their office spent and how they voted. These are the five highest office totals this quarter.</p></div><div class="fan">{fan}</div>
<div class="four"><a href="/members/"><b>{len(g.M)}</b><span>House cards →</span><small>Every representative</small></a><a href="/senators/"><b>{len(g.SENS)}</b><span>Senate cards →</span><small>Every senator</small></a><a href="/state/"><b>{len(STATES)}</b><span>State sets →</span><small>States and territories</small></a><a href="/votes/"><b>{nH}</b><span>Votes →</span><small>Every House roll call</small></a></div>
<div class="wide1"><div><small>All House offices together</small><b>{T}</b> <span>{up} from a year ago</span></div><a class="go" href="#deck">Put two cards side by side →</a></div>{sec(f"{len(g.shown)} lists", "More decks: top five on every list", lists, listool)}{sec(f"Roll call · {g.nth(g.CONGRESS)} Congress", "Latest votes", votes(), allv)}{compare("Compare any two members", "Two cards, side by side")}{statemap(f"{len(STATES)} sets · one per state and territory", "Collect a state set")}{sec(f"All House offices · {qn(Q)}", "Where the money went", money, moneyt)}{foot}'''

    # 7 ---- Ballot
    ov = '<i class="ov" aria-hidden="true"></i>'
    def bvote(r):
        y, n = g.cnt0(r, "Yea"), g.cnt0(r, "Nay"); ok = g.outcome(r) == "ok"
        return f'<li><a href="{g.VU(r)}"><b>{e(g.about(r)[:90])}</b><span class="{"on" if ok else ""}">{ov} Yea {y}</span><span class="{"" if ok else "on"}">{ov} Nay {n}</span></a></li>'
    P["ballot"] = f'''<div class="b1"><div class="bi"><h2>Instructions</h2><p>To see what your member of Congress spent and how they voted, write your ZIP code in the box and press <b>Look up</b>. Or mark any oval below. Filled ovals show the highest on each list.</p>{find("Look up", "ZIP code")}</div><div class="bt0"><small>All House offices</small><b>{T}</b><span>{up} from a year ago</span></div></div>
<div class="b3x"><section><header><h2>Office spending</h2><p>Highest this quarter · mark one to open</p></header><ol class="bl">{"".join(f'<li class="{"on" if i == 0 else ""}"><a href="{x["url"]}">{ov}{face(x)}<span><b>{e(x["name"])}</b><small>{x["party"]} · {x["dist"]}</small></span><b>{usd(v)}</b></a></li>' for i, (x, v) in enumerate(top[:5]))}</ol></section><section><header><h2>Where the money goes</h2><p>Average per House office</p></header><ol class="bl">{"".join(f'<li class="{"on" if i == 0 else ""}"><a href="{g.rurl("cat:" + c)}">{ov}<span>{e(c)}</span><b>{usd(v)}</b></a></li>' for i, (c, v) in enumerate(lines))}</ol></section><section><header><h2>Latest votes</h2><p>House · filled oval is the side that carried</p></header><ol class="bv">{"".join(bvote(r) for r in g.ROLLS[:-6:-1])}</ol></section></div>
{sec("Section B · Read them all", "More contests", lists, listool)}{compare("Section C", "Measure 1 · Compare two members")}{sec("Section D · Roll call", "Latest votes", votes(), allv)}{statemap("Section E · States and territories", "Find your state")}{sec(f"Section F · {qn(Q)}", "Where the money went", money, moneyt)}{foot}'''

    # 8 ---- Plain and big
    P["plain"] = f'''<div class="p0"><button type="button" id="bigger" aria-pressed="false">A+ Bigger text</button><p class="h0">Who represents <em>you?</em></p><p class="ld">Type your ZIP code. We’ll show what your member of Congress spent and how they voted. Nothing to sign up for.</p>{find("Show me", "ZIP code")}<p>No ZIP code handy? <a href="#pick-state">Pick your state from a list.</a></p></div>
<div class="p3"><a href="/rankings/total-spending/"><i>1</i><b>See what they spend</b><span>Every office, every quarter →</span></a><a href="/votes/"><i>2</i><b>See how they vote</b><span>All {nH} House votes {g.THIS} →</span></a><a href="#deck"><i>3</i><b>Compare two members</b><span>Side by side, same numbers →</span></a></div><p class="pl">This quarter House offices spent <b>${total/1e6:,.1f} million</b>. <a href="/rankings/total-spending/">See every office →</a></p>
{sec("Question 1", "Who is at the top of each list?", lists, listool)}{sec("Question 2", "What did they vote on?", votes(), allv)}{compare("Question 3", "How do two members compare?")}{sec("No ZIP code needed", "Or pick your state.", '<nav class="snm">' + "".join(f'<a href="/state/{s.lower()}/">{n}</a>' for s, n in sorted(STATES.items(), key=lambda t: t[1])) + "</nav>", id="pick-state")}{sec("Question 4", "Where did the money go?", money, moneyt)}{foot}'''

    # 9 ---- Story: the office at the top of the list, quarter by quarter
    h = hist(lead); mx = max(v for _, v in h); prev = lead["sod"].get(PQ); dc = sorted(((lead["q"]["cats"].get(c, 0) - prev["cats"].get(c, 0), c) for c in g.CATS), reverse=True)[:2] if chg_of(lead) else []
    bars = "".join(f'<div class="{"now" if q == Q else ""}" data-v="{qn(q)}|{round(v)}"><b>${v/1000:,.0f}K</b><i style="height:{100*v/mx:.1f}%"></i><span>{ql(q)}</span></div>' for q, v in h)
    y1 = R["movers"]["rows"][0]; ads = g.CATS[1]; cc = lambda c: 100 * (cat(c) - old(c)) / old(c)
    rec = [r for r in g.ROLLS[-12:] if g.cnt0(r, "Yea") + g.cnt0(r, "Nay")]; far = max(rec, key=lambda r: abs(g.cnt0(r, "Yea") - g.cnt0(r, "Nay")))
    P["story"] = f'''<div class="s0"><div class="{tc(lead)}"><p class="eye">This quarter’s highest total · {lead["dist"]}</p><p class="h0">{usd(top[0][1])}: the highest office total this quarter.</p><p class="whox">{face(lead)}<span><b>{e(lead["name"])}</b><small>{lead["party"]} · {lead["dist"]}</small></span></p><p>This House office spent <b>{usd(top[0][1])}</b> in {qn(Q)}, No. 1 of {N}. The House average was {usd(avg)}.{f" A year earlier it spent {usd(prev['total'])}." if chg_of(lead) else ""}</p>{f'<p>The largest increases were in <b>{dc[0][1].lower()}</b> (up {usd(dc[0][0])}) and <b>{dc[1][1].lower()}</b> (up {usd(dc[1][0])}).</p>' if len(dc) == 2 and dc[1][0] > 0 else ""}<a class="go" href="{lead["url"]}">Read the full record →</a></div><figure class="{tc(lead)}"><div class="rd"></div><div class="bars8">{bars}</div><figcaption>Office spending by quarter, taxpayer money. The House reports bills when they are paid.</figcaption></figure></div>
{sec("", "More in the numbers", f'<div class="s4"><a class="{tc(y1[0])}" href="{y1[0]["url"]}"><b>{R["movers"]["fmt"](y1[1])}</b><strong>{face(y1[0])}Largest increase: {e(y1[0]["name"])}</strong><span>{y1[0]["party"]} · {y1[0]["dist"]}, from a year ago.</span></a><a href="{g.rurl("cat:" + ads)}"><b class="{"up" if cc(ads) >= 0 else "down"}">{"▲" if cc(ads) >= 0 else "▼"} {abs(cc(ads)):.0f}%</b><strong>Ads and town hall calls</strong><span>${cat(ads)/1e6:,.1f}M across the House this quarter.</span></a><a href="{g.rurl("cat:Mail and printing")}"><b class="{"up" if cc("Mail and printing") >= 0 else "down"}">{"▲" if cc("Mail and printing") >= 0 else "▼"} {abs(cc("Mail and printing")):.0f}%</b><strong>Mail and printing</strong><span>${cat("Mail and printing")/1e6:,.1f}M across the House this quarter.</span></a><a href="{g.VU(far)}"><b>{g.cnt0(far, "Yea")}–{g.cnt0(far, "Nay")}</b><strong>Widest margin in the last {len(rec)} House votes</strong><span>{e(g.about(far)[:80])}, {g.sdate(far["date"])[:-6]}.</span></a></div>', f'<a href="/rankings/total-spending/">All {N} offices →</a>')}
<div class="sband"><b>What are the numbers in your district?</b>{find("Find mine")}</div>{sec("Chapter 2 · Every list", "The leaders, list by list", lists, listool)}{sec("Chapter 3 · The latest roll calls", "What they voted on", votes(), allv)}{compare("Chapter 4 · Compare any two", "Two members, same numbers")}{statemap("Chapter 5 · Pick a state", "Your state’s numbers")}{sec("Chapter 6 · The categories", "Where the money went", money, moneyt)}{foot}'''

    # 10 --- Widgets
    ytd = g.SOD["ytd"].get(lead["b"]) if Q == QS[-1] else None; MRA = 1928100; qv = [sum(m[q]["total"] for m in g.SOD["members"].values() if q in m) for q in QS]
    share = 100 * ytd / MRA if ytd else 0; arc = 251.3
    gauge = f'<section class="w g"><h2>Highest total · {lead["dist"]} · this year so far</h2><svg viewBox="0 0 200 112" aria-hidden="true" class="{tc(lead)}"><path d="M20 100a80 80 0 0 1 160 0"/><path class="v" d="M20 100a80 80 0 0 1 160 0" stroke-dasharray="{arc*min(100, share)/100:.1f} 400"/></svg><b>{share:.0f}%</b><p>{face(lead)}<span>{e(lead["name"])}: {usd(ytd)} charged so far, against the average House allowance of {usd(MRA)}. Each office’s own allowance differs.</span></p></section>' if ytd else ""
    vl = "".join(f'<li><a href="{g.VU(r)}"><i class="{g.outcome(r)}" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="{"M5 12l5 5 9-10" if g.outcome(r) == "ok" else "M6 6l12 12M18 6L6 18"}"/></svg></i><span><b>{e(g.about(r)[:80])}</b><small>{e(g.short(r))} · {g.cnt0(r, "Yea")} yea, {g.cnt0(r, "Nay")} nay</small></span></a></li>' for r in g.ROLLS[:-6:-1])
    P["widgets"] = f'''<div class="w3{"" if ytd else " two0"}"><section class="w f"><p class="eye">Every member, House and Senate</p><p class="h0">Look up your member of Congress.</p>{find("Find mine")}<p class="kn">ZIP code or a name. No sign-up.</p></section>{gauge}<a class="w tot" href="/rankings/total-spending/"><h2>All House offices</h2><b>{T}</b><span>{up} from a year ago</span>{g.spark(qv, 200, 70, (1, 1)).replace("<svg ", '<svg preserveAspectRatio="none" data-v="' + ";".join(f"{qn(q)}|{round(a)}" for q, a in zip(QS, qv)) + '" ')}</a></div>
<div class="w2"><section class="w">{sec("", "Highest totals this quarter", rows(), f'<a href="/rankings/total-spending/">All {N} →</a>')}</section><section class="w">{sec("", "Latest votes", f'<ol class="wv">{vl}</ol>', f'<a href="/votes/">All {nH} →</a>')}</section></div>{money}
{sec(f"Widgets · {len(g.shown)} lists", "More lists", lists, listool)}{sec("Roll call widget", "How the votes split", votes(), allv)}{compare("Compare widget", "Compare two members")}{statemap("Map widget", "Pick a state")}{foot}'''

    # 11 --- Flag: a star for each of the fifty states, a stripe for each office
    F50 = [s for s, _ in sorted(STATES.items(), key=lambda t: t[1]) if s not in g.DELEG]
    star = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 1.8l3 7h7.4l-6 4.6 2.3 7.6L12 16.4 5.300 21l2.300-7.600-6-4.600H9z"/></svg>'
    P["flag"] = f'''<div class="fg"><div class="canton"><p class="eye">Fifty states · tap a star</p><nav aria-label="States">{"".join(f'<a href="/state/{s.lower()}/" title="{STATES[s]}" aria-label="{STATES[s]}">{star}<span>{s}</span></a>' for s in F50)}</nav><select class="jump" aria-label="State">{'<option value="">Or choose a state by name</option>' + "".join(f'<option value="/state/{s.lower()}/">{n}</option>' for s, n in sorted(STATES.items(), key=lambda t: t[1]))}</select></div>
<div class="s1"><p class="h0">The House spent <em>{T}</em> this quarter</p></div><div class="s2"><span>Find your member</span>{find("Find mine")}</div><div class="s3"><h2>Highest totals · {qn(Q)}</h2><a href="/rankings/total-spending/">All {N} offices →</a></div></div>{rows()}
<div class="stripes">{sec("", "Latest votes", votes(), allv)}</div>{sec(f"{len(g.shown)} lists", "Top of every list", lists, listool)}{compare("Side by side", "Compare any two members")}{sec(f"All House offices · {qn(Q)}", "Where the money went", money, moneyt)}{foot}'''

    for k, n, *_ in LOOKS:
        g.page(f"/look/{k}/", f"MemberSpending: what your member of Congress spends ({n})", "Look up any member of Congress by name or ZIP. See how they vote, office spending, staff pay, bills and campaign money.", f'<h1 class="vh">What Congress spends, and how it votes</h1><div class="look">{P[k]}{sec("Coming up", "Next data drops", g.drop_list(), '<a href="/updates/">All sources →</a>', "drops", "drops")}</div>', index=False, look=k)
