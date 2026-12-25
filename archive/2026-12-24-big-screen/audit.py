"""Does the site say exactly what the government files say? Exit 1 if not.
Shares no code with the parsers on purpose: it reads the raw files again, a different way, using exact decimal math,
then compares with (1) the totals printed in those same files and (2) the numbers on the finished pages."""
import csv, html, io, json, re, sys, zipfile, hashlib, pathlib
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal as D
ROOT = pathlib.Path(__import__("os").environ.get("AUDIT_ROOT") or pathlib.Path(__file__).resolve().parent.parent); RAW, BLD, SITE = ROOT / "data/raw", ROOT / "data/build", ROOT / "site"
J = lambda p: json.loads(p.read_text())
MU = J(SITE / "data/matchups.json")
def rows(k):
    """matchup numbers as {bioguide: {label: value}}, plus page address"""
    L = [a[0] for a in MU[k]["l"] if isinstance(a, list)]; idx = {u: b for b, u in PAGE.items()}
    return {idx[r[3]]: dict(zip(L, r[5])) for r in MU[k]["r"]}
def page_ids():
    """Which member is on which page, read from the portrait or, without one, the name."""
    out = {}; P = {m["id"]["bioguide"]: m for n in ("current", "historical") for m in J(RAW / f"legislators-{n}.json") if m["terms"][-1]["end"] >= "2025-01-04"}
    for f in list(SITE.glob("member/*/index.html")) + list(SITE.glob("senator/*/index.html")):
        t = f.read_text(); u = "/" + str(f.parent.relative_to(SITE)) + "/"; m = re.search(r'<div class="who"><img src="/photos/m/(\w+)\.webp', t) or re.search(r'src="/photos/m/(\w+)\.webp" alt="Official portrait', t)
        if m: out[m[1]] = u; continue
        h = html.unescape(re.search(r"<h1[^>]*>(.*?)</h1>", t)[1]); typ = "rep" if u.startswith("/member") else "sen"
        c = [b for b, p in P.items() if p["name"]["last"] in h and p["terms"][-1]["type"] == typ and (p["name"]["first"] in h or p["name"].get("nickname", "~") in h or p["name"].get("official_full") == h)]
        if not c: c = [b for b, p in P.items() if p["terms"][-1]["type"] == typ and p["name"]["first"] in h and p["terms"][-1]["state"].lower() in u.strip("/").split("-")]   # e.g. a second last name the page leaves off
        if len(c) != 1: raise SystemExit(f"audit: cannot tell who {u} is: {c}")
        out[c[0]] = u
    return out
PAGE = page_ids()
text = lambda b, votes=False: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", (SITE / (PAGE[b].strip("/") + ("/votes" if votes else "")) / "index.html").read_text())))
usd = lambda x: ("-" if x < D("-.5") else "") + f"${abs(D(x)):,.0f}"
R = []
def say(what, n, bad): R.append((what, n, bad))

def house():
    B = J(BLD / "sod.json"); lines = odd = 0; orgs = badorg = 0; exT = []; T = defaultdict(D); older = []; S = {}
    for f in sorted((RAW / "sod").glob("*_detail.csv")):
        q = f.name[:6]; own = defaultdict(D); printed = defaultdict(D); r_ = csv.reader(open(f, encoding="latin1")); next(r_); ppl = defaultdict(D)
        for r in r_:
            r = [c.strip() for c in r]
            if not re.match(r"\d{4} HON\.", r[0]): continue
            k = (r[0], r[3])
            if r[7] == "DETAIL":
                lines += 1
                try: a = D(r[17].replace(",", "") or "0")
                except Exception: odd += 1; continue
                own[k] += a
                if r[16].startswith("11"): ppl[r[0][5:], r[11]] += a
            elif r[7].startswith("GRAND TOTAL"): printed[k] += D(r[17].replace(",", "") or "0")
        for k in set(own) | set(printed):
            orgs += 1
            if own[k] != printed[k]: badorg += 1; exT.append((q, *k, str(own[k]), str(printed[k])))
        for (o, p), a in printed.items():
            if p == "OFFICIAL EXPENSES OF MEMBERS": T[q, o[5:]] += a
        S[q] = own
    say("House: spending lines read, none unreadable", lines, [odd] if odd else [])
    say("House: our sum of each office's lines = total printed in the House file, to the cent", orgs, exT)
    # member page totals must equal the printed totals of the office carrying that member's name
    n = 0; bad = []; used = set(); P = {m["id"]["bioguide"]: m for k in ("current", "historical") for m in J(RAW / f"legislators-{k}.json")}
    al = {r["bioguide"]: r["office_name"] for r in csv.DictReader(open(ROOT / "data/lookup/office_aliases.csv"))}
    w = lambda s: re.sub(r"[^A-Z]", "", __import__("unicodedata").normalize("NFD", s).encode("ascii", "ignore").decode().upper())
    for b, qs in B["members"].items():
        for q, v in qs.items():
            n += 1; c = [(o, a) for (qq, o), a in T.items() if qq == q and (w(P[b]["name"]["last"]) in w(o) or o == al.get(b) or o == "HON. " + al.get(b, "~"))]
            hit = [o for o, a in c if a == D(str(v["total"]))]
            if hit: used.add((q, hit[0]))
            elif sum((a for o, a in c), D()) == D(str(v["total"])): used |= {(q, o) for o, _ in c}
            else: bad.append((b, q, v["total"], [(o, str(a)) for o, a in c][:3]))
            if abs(sum(D(str(x)) for x in v["cats"].values()) - D(str(v["total"]))) > D("0.02"): bad.append((b, q, "categories do not add up"))
    say("House: each member's quarter total = the total printed for the office in that member's name", n, bad)
    left = [(q, o, str(a)) for (q, o), a in T.items() if (q, o) not in used and a and "DISTRICT OF" not in o]
    say("House: no named office left out", len(T), left)
    # summary file, a second House publication
    q = B["quarters"][-1]; su = defaultdict(D)
    for r in csv.reader(open(RAW / f"sod/{q}_summary.csv", encoding="latin1")):
        r = [c.strip() for c in r]
        if len(r) > 4 and re.match(r"\d{4} HON\.", r[0]) and r[2] == "OFFICIAL EXPENSES OF MEMBERS TOTALS:": su[r[0]] += D(r[4].replace(",", "") or "0")
    say("House: detail file = the House's separate summary file, newest quarter", len(su), [(o, str(a), str(S[q][o, "OFFICIAL EXPENSES OF MEMBERS"])) for o, a in su.items() if a != S[q][o, "OFFICIAL EXPENSES OF MEMBERS"]])
    H = rows("H"); bad = []; n = 0
    for b, v in H.items():
        x = B["members"].get(b, {}).get(q)
        if not x or v["Office spending"] is None: continue
        t = text(b)
        for lab, val in [("Office spending", x["total"])] + [(c, x["cats"].get(c, 0)) for c in ("Staff pay", "Travel", "Mail and printing", "Ads and town hall calls")]:
            n += 1
            if abs(D(v[lab]) - D(str(val))) > D(".5") or usd(D(str(val))) not in t: bad.append((b, lab, val, v[lab]))
    say("House: spending shown on member pages and matchups = the data, rounded to the dollar", n, bad)
    # each title's pay is one real person's pay for the quarter
    pays = defaultdict(set)
    r_ = csv.reader(open(RAW / f"sod/{q}_detail.csv", encoding="latin1")); G = defaultdict(lambda: defaultdict(D))
    for r in r_:
        r = [c.strip() for c in r]
        if len(r) > 17 and r[7] == "DETAIL" and r[16].startswith("11") and "HON." in r[0]: G[r[0][5:], r[11]][r[15]] += D(r[17].replace(",", "") or "0"); pays[r[0][5:]].add(D(r[17].replace(",", "") or "0"))
    for (o, p), d in G.items(): pays[o] |= set(d.values()) | {sum(d.values()), sum(a for t, a in d.items() if "OTHER COMP" not in t)}   # someone promoted mid-quarter has two rows
    n = 0; bad = []
    for b, qs in B["members"].items():
        for g, x in qs.get(q, {}).get("titles", {}).items():
            if x["pay"] is None: continue
            n += 1
            if not any(D(str(x["pay"])) in s for o, s in pays.items() if w(P[b]["name"]["last"]) in w(o) or al.get(b, "~") in o): bad.append((b, g, x["pay"]))
    say("House: every pay figure by title is a real amount in that office's payroll", n, bad)

def party(what, rolls, site):
    """A party-line vote: most Democrats one way, most Republicans the other."""
    n, w = Counter(), Counter()
    for V in rolls:
        t = {p: sum(v for _, q, v in V if q == p) for p in "DR"}
        if t["D"] * t["R"] >= 0: continue
        for b, p, v in V:
            if v and p in t: n[b] += 1; w[b] += v * t[p] > 0
    L = {b: v["Votes with own party"] for b, v in site.items() if v["Votes with own party"] is not None}
    say(what, len(L), [(b, x, w[b], n[b]) for b, x in L.items() if not n[b] or abs(D(str(x)) - D(100 * w[b]) / n[b]) > D(".0501")])

def votes():
    rolls = []
    held, miss = Counter(), Counter(); nums = defaultdict(set); bad = []; pbad = []; n = 0
    for f in sorted((RAW / "votes").glob("*/*.xml")):
        t = f.read_text(encoding="utf8"); n += 1; y = f.parent.name; nums[y].add(int(re.search(r"<rollcall-num>(\d+)<", t)[1]))
        V = re.findall(r'name-id="(\w+)".*?<vote>([^<]+)</vote>', t, re.S); c = Counter({"Aye": "Yea", "No": "Nay"}.get(v, v) for _, v in V)
        for b, v in V: held[b] += 1; miss[b] += v == "Not Voting"
        rolls.append([(b, p, {"Yea": 1, "Aye": 1, "Nay": -1, "No": -1}.get(v, 0)) for b, p, v in re.findall(r'name-id="(\w+)"[^>]*? party="(\w)".*?<vote>([^<]+)</vote>', t, re.S)])
        z = t[t.find("<totals-by-vote>"):]; tot = {k: int(m[1]) for k, tag in (("Yea", "yea"), ("Nay", "nay"), ("Present", "present"), ("Not Voting", "not-voting")) if (m := re.search(rf"<{tag}-total>(\d+)<", z))}
        if "<totals-by-vote>" in t and any(c[k] != a for k, a in tot.items()): bad.append((y, f.stem, dict(c), tot))
        p = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", (SITE / f"votes/{y}-{int(f.stem)}/index.html").read_text()))
        for k in ("Yea", "Nay", "Not Voting"):
            if c[k] and f"{k} ({c[k]})" not in p: pbad.append((y, f.stem, k, c[k]))
    say("House votes: names counted in each roll call = the Clerk's printed totals", n, bad); say("House votes: counts on each vote page = the Clerk's file", n, pbad)
    say("House votes: no roll call number missing", n, [(y, sorted(set(range(1, max(s) + 1)) - s)) for y, s in nums.items() if len(s) != max(s)])
    party("House votes: votes with own party recounted", rolls, rows("H"))
    H = rows("H"); bad = [(b, v["Votes missed"], miss[b], held[b]) for b, v in H.items() if v["Votes missed"] is not None and abs(D(str(v["Votes missed"])) - D(100 * miss[b]) / held[b]) > D(".0501")]
    say("House votes: missed share recounted from the files", sum(v["Votes missed"] is not None for v in H.values()), bad)

def senate_votes():
    who = {r["icpsr"]: r["bioguide_id"] for r in csv.DictReader(open(RAW / "senate/S119_members.csv", encoding="utf8")) if r["chamber"] == "Senate"}
    held, miss, C, Y = Counter(), Counter(), defaultdict(Counter), defaultdict(list)
    for r in csv.DictReader(open(RAW / "senate/S119_votes.csv", encoding="utf8")):
        k = int(r["cast_code"])
        if r["chamber"] != "Senate" or not k or r["icpsr"] not in who: continue   # the file also lists the President's stated position
        b = who.get(r["icpsr"]); held[b] += 1; miss[b] += k == 9; Y[r["rollnumber"]].append((b, 1 if k < 4 else -1 if k < 7 else 0)); C[r["rollnumber"]]["y" if k in (1, 2, 3) else "n" if k in (4, 5, 6) else "x"] += 1
    L = [r for r in csv.DictReader(open(RAW / "senate/S119_rollcalls.csv", encoding="utf8")) if r["chamber"] == "Senate"]
    say("Senate votes: names counted = Voteview's printed totals", len(L), [(r["rollnumber"], dict(C[r["rollnumber"]]), r["yea_count"], r["nay_count"]) for r in L if (C[r["rollnumber"]]["y"], C[r["rollnumber"]]["n"]) != (int(r["yea_count"]), int(r["nay_count"]))])
    bad = []
    for r in L:
        y = 2024 + int(r["session"]); p = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", (SITE / f"votes/senate-{y}-{int(r['clerk_rollnumber'])}/index.html").read_text()))
        bad += [(r["rollnumber"], k, c) for k, c in (("Yea", r["yea_count"]), ("Nay", r["nay_count"])) if int(c) and f"{k} ({c})" not in p]
    say("Senate votes: counts on each vote page = Voteview's printed totals", len(L), bad)
    pt = {r["bioguide_id"]: {"100": "D", "200": "R"}.get(r["party_code"]) for r in csv.DictReader(open(RAW / "senate/S119_members.csv", encoding="utf8"))}
    party("Senate votes: votes with own party recounted", [[(b, pt[b], v) for b, v in x] for x in Y.values()], rows("S"))
    S = rows("S"); say("Senate votes: missed share recounted from the files", len(S), [(b, v["Votes missed"], miss[b], held[b]) for b, v in S.items() if v["Votes missed"] is not None and abs(D(str(v["Votes missed"])) - D(100 * miss[b]) / held[b]) > D(".0501")])

def bills():
    sp, law, n, dup = Counter(), Counter(), 0, []; seen = set()
    for t in ("hr", "hjres", "s", "sjres"):
        z = zipfile.ZipFile(RAW / f"bills/{t}.zip")
        for f in z.namelist():
            x = z.read(f).decode("utf8"); n += 1
            if f in seen: dup.append(f)
            seen.add(f); i = x.find("<sponsors>"); L = re.findall(r"<bioguideId>(\w+)<", x[i:x.find("</sponsors>", i)]) if i > 0 else []; k = bool(re.search(r"<laws>\s*<item>", x))
            for b in L: sp[b] += 1; law[b] += k
    say("Bills: files read, no duplicates", n, dup); A = {**rows("H"), **rows("S")}
    say("Bills: sponsored and became-law counts recounted from the files", 2 * len(A), [(b, v["Bills sponsored"], sp[b], v["Sponsored bills now law"], law[b]) for b, v in A.items() if (v["Bills sponsored"], v["Sponsored bills now law"]) != (sp[b], law[b])])

def fec():
    z = zipfile.ZipFile(RAW / "fec/weball26.zip"); W = {}; dup = []
    for l in io.TextIOWrapper(z.open(z.namelist()[0]), "latin1"):
        r = l.rstrip("\n").split("|"); dup += [r[0]] if r[0] in W else []; W[r[0]] = r
    say("Campaign money: one line per candidate in the FEC file", len(W), dup); F = J(BLD / "fec.json"); P = {m["id"]["bioguide"]: m for k in ("current", "historical") for m in J(RAW / f"legislators-{k}.json")}; A = {**rows("H"), **rows("S")}; bad = []; name = []; n = 0
    big = lambda x: f"${x/1000000:.1f} million" if x >= 1000000 else usd(x)
    for b, v in A.items():
        if v["Raised, 2025–2026"] is None: continue
        r = W[F[b]["id"]]; n += 1; t = text(b)
        if F[b]["id"] not in P[b]["id"].get("fec", []) : name.append((b, r[1]))
        if abs(D(r[5]) - v["Raised, 2025–2026"]) > D(".5") or any(big(D(r[i] or 0)) not in t for i in (5, 7, 10)): bad.append((b, r[1], r[5], v["Raised, 2025–2026"]))
    say("Campaign money: raised, spent and cash on each page = the FEC file", n, bad); say("Campaign money: the candidate ID belongs to that member", n, name)

def senate_money():
    X = J(ROOT / "data/lookup/senate_spend.json"); src = set()
    if not list((RAW / "senate_sos").glob("*.pdf")): say("Senate spending: NOT CHECKED, no report PDFs here", 0, []); return
    try: import pypdfium2
    except ImportError: say("Senate spending: NOT CHECKED, run with .venv/bin/python", 0, []); return
    bad = []; n = 0; leaves = set()
    for f in sorted((RAW / "senate_sos").glob("*.pdf")):
        d = pypdfium2.PdfDocument(f)
        for i in range(len(d)):
            t = d[i].get_textpage().get_text_range().replace("\r", "")
            if not re.search(r"^SENATOR ", t, re.M) or "UNEXPENDED BALANCE" not in t: continue
            c = lambda s: D(re.sub(r"[$,]", "", s).replace("--", "-") or "0"); n += 1
            m = re.search(r"ORGANIZATION TOTALS (\S+) (-?\$-?[\d,]*\.\d\d) (-?\$-?[\d,]*\.\d\d)", t); left = c(re.search(r"UNEXPENDED BALANCE AS OF \S+ (-?\$-?[\d,.]+)", t)[1])
            if c(m[1]) + c(m[3]) != left: bad.append((f.name, i + 1, m[0], str(left)))
            leaves.add((c(m[1]), left)); src.add(-c(m[2]))
    say("Senate spending: budget minus spending = unspent balance printed in the report, to the cent", n, bad)
    B = [(b, y, v) for b, x in X.items() for y, v in x["budget"].items()]
    say("Senate spending: every budget and balance we hold is printed in the report", len(B), [(b, y, v) for b, y, v in B if (D(str(v["auth"])).quantize(D(".01")), D(str(v["left"])).quantize(D(".01"))) not in {(a.quantize(D(".01")), l.quantize(D(".01"))) for a, l in leaves}])
    S = rows("S"); h = max(k for x in X.values() for k in x["half"]); bad = []; n = 0
    for b, v in S.items():
        x = X.get(b, {}).get("half", {}).get(h)
        if not x: continue
        n += 1; T = D(str(x["total"])); t = text(b)
        if abs(sum(D(str(a)) for a in x["cats"].values()) - T) > D(".05"): bad.append((b, "categories", str(T)))
        if v["Office spending"] is not None and (abs(v["Office spending"] - T) > D(".5") or usd(T) not in t): bad.append((b, "page", str(T), v["Office spending"]))
    say("Senate spending: page and matchup totals = the data, and categories add up", n, bad)

def people():
    """Age, years served, staff count and chief of staff pay, on matchups and member pages."""
    import datetime as dt
    P = {m["id"]["bioguide"]: m for m in J(RAW / "legislators-current.json")}; d = dt.date.fromisoformat; A = {**rows("H"), **rows("S")}; bad = []; yb = []
    built = dt.date.fromtimestamp((SITE / "data/matchups.json").stat().st_mtime)
    for b, v in A.items():
        n = d(P[b]["bio"]["birthday"]); age = built.year - n.year - ((built.month, built.day) < (n.month, n.day))
        if v["Age"] != age or f"Age {age} ·" not in text(b): bad.append((b, v["Age"], age))
        days = {k for t in P[b]["terms"] for k in range(d(t["start"]).toordinal(), min(d(t["end"]), built).toordinal())}
        if abs(v["Years in Congress"] - len(days) / 365.25) > .06: yb.append((b, v["Years in Congress"], round(len(days) / 365.25, 2)))
    say("People: ages recounted from birth dates, matchups and member pages", len(A), bad); say("People: years in Congress recounted from the dates of each term", len(A), yb)
    B = J(BLD / "sod.json"); q = B["quarters"][-1]; X = J(ROOT / "data/lookup/senate_spend.json"); h = max(k for x in X.values() for k in x["half"]); bad = []; n = 0
    for k, mul in (("H", 4), ("S", 2)):
        for b, v in rows(k).items():
            x = B["members"].get(b, {}).get(q, {}) if k == "H" else X.get(b, {}).get("half", {}).get(h, {}); c = x.get("titles", {}).get("Chief of Staff"); c = c.get("pay") if isinstance(c, dict) else c
            if v["People on staff"] is not None: n += 1; bad += [(b, "staff", v["People on staff"], x["staff"])] if v["People on staff"] != x["staff"] else []
            if v["Chief of staff, a year"] is not None: n += 1; bad += [(b, "chief", v["Chief of staff, a year"], c)] if abs(D(v["Chief of staff, a year"]) - mul * D(str(c))) > D(".5") else []
    say("People: staff counts and chief of staff pay on matchups = the data", n, bad)

def cards():
    """The House and Senate cards, state tiles and category totals, worked out again from the data."""
    B = J(BLD / "sod.json"); q, pq = B["quarters"][-1], B["quarters"][-5]; SM = B["members"]; X = J(ROOT / "data/lookup/senate_spend.json"); h = max(k for x in X.values() for k in x["half"]); bad = []; n = 0
    idx = {u: b for b, u in PAGE.items()}; day = lambda k: f"{k[:4]}-{3*int(k[5])-2:02d}-05"
    for f, get in (("members", lambda b: SM.get(b, {}).get(q, {}).get("total")), ("senators", lambda b: X.get(b, {}).get("half", {}).get(h, {}).get("total") or None)):
        for u, body in re.findall(r'<a class="mc \w+" href="([^"]+)"(.*?)</a>', (SITE / f / "index.html").read_text(), re.S):
            n += 1; v = get(idx[u]); got = re.search(r'<span class="num">(.*?)</span>', body)[1]
            if got != ("no report" if v is None else usd(D(str(v)))): bad.append((u, got, v))
    say("Cards: spending on each House and Senate card = the data", n, bad)
    ST = defaultdict(list); bad = []; n = 0
    for m in J(RAW / "legislators-current.json"):
        t = m["terms"][-1]; b = m["id"]["bioguide"]
        if t["type"] == "rep" and b in PAGE and q in SM.get(b, {}): ST[t["state"]].append((b, max((a["start"] for a, p in zip(m["terms"], [{}] + m["terms"]) if p.get("type") != "rep" or (__import__("datetime").date.fromisoformat(a["start"]) - __import__("datetime").date.fromisoformat(p["end"])).days > 60))))
    t = (SITE / "state/index.html").read_text()
    for s, avg, chg in re.findall(r'<a href="/state/(\w\w)/"[^>]*data-avg="([^"]*)" data-chg="([^"]*)"', t):
        L = ST[s.upper()]; F = [D(str(SM[b][q]["total"])) for b, d in L if d <= day(q)]; P = [(D(str(SM[b][pq]["total"])), D(str(SM[b][q]["total"]))) for b, d in L if d <= day(pq) and pq in SM[b]]; n += 1
        a = f"${sum(F)/len(F)/1000:,.0f}K" if F else "n/a"; c = 100 * (sum(y for _, y in P) / sum(x for x, _ in P) - 1) if P else None
        if a != avg or (chg == "n/a") != (c is None) or c is not None and f"{abs(c):.1f}%" != chg.split()[-1]: bad.append((s, avg, a, chg, c and round(c, 1)))
    say("States: average spending and change on each tile recounted", n, bad)
    bad = []; n = 0; home = (SITE / "index.html").read_text().split('class="idx"')[1].split("</nav>")[0]
    for name, m, c in re.findall(r"<span>([^<]+)</span><b>\$([\d.,]+)M</b><span[^>]*>(.*?)</span>", home):
        g = lambda k: sum(D(str(x[k]["total"] if name == "All offices" else x[k]["cats"].get(html.unescape(name), 0))) for x in SM.values() if k in x); n += 1
        if f"{g(q)/10**6:,.1f}" != m or f"{abs(100*(g(q)/g(pq)-1)):.1f}%" != c.split()[-1]: bad.append((name, m, c, float(g(q)), float(g(pq))))
    C = Counter((m["terms"][-1]["type"], m["terms"][-1]["party"]) for m in J(RAW / "legislators-current.json") if m["terms"][-1]["state"] not in ("DC", "PR", "GU", "VI", "AS", "MP")); t = (SITE / "index.html").read_text(); sb = []
    for k, name in (("rep", "House"), ("sen", "Senate")):
        got = re.search(rf'aria-label="{name}: (\d+) Democrats, (\d+) Republicans', t); w = (C[k, "Democrat"], C[k, "Republican"])
        if (int(got[1]), int(got[2])) != w: sb.append((name, got[0], w))
    dots = Counter(re.findall(r'<a href="/(member|senator)/[^"]*" tabindex="-1" class="p([DRI])\b', t))
    for (a, p), k in dots.items():
        if k != C[{"member": "rep", "senator": "sen"}[a], {"D": "Democrat", "R": "Republican", "I": "Independent"}[p]]: sb.append((a, p, k))
    say("Home page: seats held by each party, counts and seat charts, recounted", 2 + len(dots), sb)
    SJ = J(SITE / "data/seats.json"); bad2 = []; k2 = 0
    for c, get in (("H", lambda b: SM.get(b, {}).get(q, {}).get("total")), ("S", lambda b: X.get(b, {}).get("half", {}).get(h, {}).get("total"))):
        ranked = {b: r_[4][0] for b, r_ in SJ[c]["r"].items() if r_[4][0]}
        for b, (v, pos) in ranked.items():
            k2 += 1; w = get(b)
            if w is None or abs(D(str(w)) - D(str(v))) > D(".01"): bad2.append((b, v, w))
    say("Seat charts: spending on every seat = the data", k2, bad2)
    bad2 = []; k2 = 0; tk = {}
    for y, n_, body in re.findall(r'<a class="tk[^"]*" href="/votes/(\d{4})-(\d+)/">(.*?)</a>', t, re.S): tk[y, n_] = body
    for f in sorted((RAW / "votes").glob("*/*.xml")):
        x = f.read_text(); two = "<vote-type>2/3" in x; k2 += 1; res = re.search(r"<vote-result>(.*?)<", x)[1]; tot = re.search(r"<totals-by-vote>.*?<yea-total>(\d+)<.*?<nay-total>(\d+)<", x, re.S)
        if two and tot and (3 * int(tot[1]) >= 2 * (int(tot[1]) + int(tot[2]))) != (res in ("Passed", "Agreed to")): bad2.append((f.name, tot.groups(), res))
        b = tk.pop((f.parent.name, str(int(f.stem))), None)
        if b and (("Needed two-thirds" in b) != two or f"<b>{int(tot[1])}</b> yea" not in b or f"<b>{int(tot[2])}</b> nay" not in b): bad2.append((f.name, "ticket"))
    k3 = 0; bad3 = []
    for v in J(BLD / "senate.json")["rolls"]:
        if "cloture" in v["q"].lower() and not re.match(r"PN|S ?RES", v["bill"]): k3 += 1; y_ = sum(c_[4] == "Yea" for c_ in v["v"]); bad3 += [(v["y"], v["n"], y_, v["result"])] if (y_ >= 60) == ("reject" in v["result"].lower()) else []
    say("Senate votes: every vote to end debate on a bill follows the 60-vote rule", k3, bad3)
    say("House votes: two-thirds votes follow the rule, and home page tickets match the Clerk", k2, bad2 + list(tk))
    say("Home page: House totals and category totals added up again", n, bad)

def files():
    """Fingerprints. Published House quarters and past reports must never change once saved."""
    M = ROOT / "data/source_fingerprints.json"; old = J(M) if M.exists() else {}
    now = {str(f.relative_to(RAW)): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted([*(RAW / "sod").glob("*.csv"), *(RAW / "senate_sos").glob("*.pdf")])}
    say("Source files: unchanged since we saved them", len(now), [k for k, v in old.items() if k in now and now[k] != v])
    M.write_text(json.dumps({**now, **old}, indent=1))

def run(n): globals()[n](); return R[:]
if __name__ == "__main__":
    P = ["house", "votes", "senate_votes", "bills", "fec", "senate_money", "people", "cards", "files"]
    with ProcessPoolExecutor(4) as X: out = [r for L in X.map(run, P) for r in L]
    seen = set(); fail = 0
    for w, n, bad in out:
        if w in seen: continue
        seen.add(w); fail += bool(bad); print(f"{'DIFF' if bad else 'OK  ' if n else 'SKIP'} {n:>9,}  {w}" + (f"  -> {len(bad)} different: {bad[:4]}" if bad else ""))
    sys.exit(bool(fail))
