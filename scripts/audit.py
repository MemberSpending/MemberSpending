"""Does the site say exactly what the government files say? Exit 1 if not.
Shares no code with the parsers on purpose: it reads the raw files again, a different way, using exact decimal math,
then compares with (1) the totals printed in those same files and (2) the numbers on the finished pages."""
import csv, html, io, json, re, sys, zipfile, hashlib, pathlib
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal as D
ROOT = pathlib.Path(__import__("os").environ.get("AUDIT_ROOT") or pathlib.Path(__file__).resolve().parent.parent); RAW, BLD, SITE = ROOT / "data/raw", ROOT / "data/build", ROOT / "site"
J = lambda p: json.loads(p.read_text())
CG = int(re.search(r"(\d+)\w\w Congress</p>", (SITE / "votes/index.html").read_text())[1]); YRS = (1787 + 2 * CG, 1788 + 2 * CG)   # the Congress the vote pages say they show
MU = J(SITE / "data/matchups.json"); RAISED = next(a[0] for a in MU["H"]["l"] if isinstance(a, list) and a[0].startswith("Raised, ")); CY = RAISED[-2:]
def rows(k):
    """matchup numbers as {bioguide: {label: value}}, plus page address"""
    L = [a[0] for a in MU[k]["l"] if isinstance(a, list)]; idx = {u: b for b, u in PAGE.items()}
    return {idx[r[3]]: dict(zip(L, r[5])) for r in MU[k]["r"]}
def page_ids():
    """Which member is on which page, read from the portrait or, without one, the name."""
    out = {}; P = {m["id"]["bioguide"]: m for n in ("current", "historical") for m in J(RAW / f"legislators-{n}.json") if m["terms"][-1]["end"] >= "2025-01-04"}
    for f in list(SITE.glob("member/*/index.html")) + list(SITE.glob("senator/*/index.html")):
        t = f.read_text(); u = "/" + str(f.parent.relative_to(SITE)) + "/"
        if 'http-equiv="refresh"' in t: continue   # an old address that forwards to the new one
        m = re.search(r'<div class="who"><img src="/photos/m/(\w+)\.webp', t) or re.search(r'src="/photos/m/(\w+)\.webp" alt="Official portrait', t)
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
        if int(y) in YRS:
          for b, v in V: held[b] += 1; miss[b] += v == "Not Voting"
        if int(y) in YRS: rolls.append([(b, p, {"Yea": 1, "Aye": 1, "Nay": -1, "No": -1}.get(v, 0)) for b, p, v in re.findall(r'name-id="(\w+)"[^>]*? party="(\w)".*?<vote>([^<]+)</vote>', t, re.S)])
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
    who = {r["icpsr"]: r["bioguide_id"] for r in csv.DictReader(open(RAW / f"senate/S{CG}_members.csv", encoding="utf8")) if r["chamber"] == "Senate"}
    held, miss, C, Y = Counter(), Counter(), defaultdict(Counter), defaultdict(list)
    for r in csv.DictReader(open(RAW / f"senate/S{CG}_votes.csv", encoding="utf8")):
        k = int(r["cast_code"])
        if r["chamber"] != "Senate" or not k or r["icpsr"] not in who: continue   # the file also lists the President's stated position
        b = who.get(r["icpsr"]); held[b] += 1; miss[b] += k == 9; Y[r["rollnumber"]].append((b, 1 if k < 4 else -1 if k < 7 else 0)); C[r["rollnumber"]]["y" if k in (1, 2, 3) else "n" if k in (4, 5, 6) else "x"] += 1
    L = [r for r in csv.DictReader(open(RAW / f"senate/S{CG}_rollcalls.csv", encoding="utf8")) if r["chamber"] == "Senate"]
    say("Senate votes: names counted = Voteview's printed totals", len(L), [(r["rollnumber"], dict(C[r["rollnumber"]]), r["yea_count"], r["nay_count"]) for r in L if (C[r["rollnumber"]]["y"], C[r["rollnumber"]]["n"]) != (int(r["yea_count"]), int(r["nay_count"]))])
    bad = []
    for r in L:
        y = YRS[0] - 1 + int(r["session"]); p = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", (SITE / f"votes/senate-{y}-{int(r['clerk_rollnumber'])}/index.html").read_text()))
        bad += [(r["rollnumber"], k, c) for k, c in (("Yea", r["yea_count"]), ("Nay", r["nay_count"])) if int(c) and f"{k} ({c})" not in p]
    say("Senate votes: counts on each vote page = Voteview's printed totals", len(L), bad)
    pt = {r["bioguide_id"]: {"100": "D", "200": "R"}.get(r["party_code"]) for r in csv.DictReader(open(RAW / f"senate/S{CG}_members.csv", encoding="utf8"))}
    party("Senate votes: votes with own party recounted", [[(b, pt[b], v) for b, v in x] for x in Y.values()], rows("S"))
    S = rows("S"); say("Senate votes: missed share recounted from the files", len(S), [(b, v["Votes missed"], miss[b], held[b]) for b, v in S.items() if v["Votes missed"] is not None and abs(D(str(v["Votes missed"])) - D(100 * miss[b]) / held[b]) > D(".0501")])

def bills():
    sp, law, n, dup = Counter(), Counter(), 0, []; seen = set()
    for t in ("hr", "hjres", "s", "sjres"):
        z = zipfile.ZipFile(RAW / f"bills/{CG}/{t}.zip")
        for f in z.namelist():
            x = z.read(f).decode("utf8"); n += 1
            if f in seen: dup.append(f)
            seen.add(f); i = x.find("<sponsors>"); L = re.findall(r"<bioguideId>(\w+)<", x[i:x.find("</sponsors>", i)]) if i > 0 else []; k = bool(re.search(r"<laws>\s*<item>", x))
            for b in L: sp[b] += 1; law[b] += k
    say("Bills: files read, no duplicates", n, dup); A = {**rows("H"), **rows("S")}
    say("Bills: sponsored and became-law counts recounted from the files", 2 * len(A), [(b, v["Bills sponsored"], sp[b], v["Sponsored bills now law"], law[b]) for b, v in A.items() if v["Bills sponsored"] is not None and (v["Bills sponsored"], v["Sponsored bills now law"]) != (sp[b], law[b])])

def fec():
    z = zipfile.ZipFile(RAW / f"fec/weball{CY}.zip"); W = {}; dup = []
    for l in io.TextIOWrapper(z.open(z.namelist()[0]), "latin1"):
        r = l.rstrip("\n").split("|"); dup += [r[0]] if r[0] in W else []; W[r[0]] = r
    say("Campaign money: one line per candidate in the FEC file", len(W), dup); F = J(BLD / "fec.json"); P = {m["id"]["bioguide"]: m for k in ("current", "historical") for m in J(RAW / f"legislators-{k}.json")}; A = {**rows("H"), **rows("S")}; bad = []; name = []; n = 0
    big = lambda x: f"${x/1000000:.1f} million" if x >= 1000000 else usd(x)
    for b, v in A.items():
        if v[RAISED] is None: continue
        r = W[F[b]["id"]]; n += 1; t = text(b)
        if F[b]["id"] not in P[b]["id"].get("fec", []) : name.append((b, r[1]))
        if abs(D(r[5]) - v[RAISED]) > D(".5") or any(big(D(r[i] or 0)) not in t for i in (5, 7, 10)): bad.append((b, r[1], r[5], v[RAISED]))
    say("Campaign money: raised, spent and cash on each page = the FEC file", n, bad); say("Campaign money: the candidate ID belongs to that member", n, name)
    # the campaign tab and the /campaign-money/ lists, recounted from the raw files
    debt = [(b, W[F[b]["id"]][16]) for b, v in A.items() if v[RAISED] is not None and big(D(W[F[b]["id"]][16] or 0)) not in text(b)]
    say("Campaign money: debts on each page = the FEC file", n, debt)
    mine = lambda b: [i for i in P[b]["id"].get("fec", []) if i in W and [W[i][k] for k in (5, 7, 10)] == [W[F[b]["id"]][k] for k in (5, 7, 10)]]   # one campaign filed under two IDs
    small = {}; cs = RAW / f"fec/committee_summary_20{CY}.csv"
    if cs.exists():
        U = {}
        for r in csv.DictReader(open(cs, encoding="latin1")): U.setdefault(r["CMTE_ID"], (D(r["INDV_ITEM_CONTB"] or 0), D(r["INDV_UNITEM_CONTB"] or 0)))
        z2 = zipfile.ZipFile(RAW / f"fec/ccl{CY}.zip"); link = defaultdict(set)
        for l in io.TextIOWrapper(z2.open(z2.namelist()[0]), "latin1"):
            r = l.rstrip("\n").split("|")
            if r[5] in ("P", "A"): link[r[0]].add(r[3])
        for b in A:
            if b not in F: continue
            L = [U[c] for c in {c for i in mine(b) for c in link[i]} if c in U]
            if L and abs(sum(a + u for a, u in L) - D(W[F[b]["id"]][17] or 0)) <= 1: small[b] = sum(u for _, u in L)
    idx = {u: b for b, u in PAGE.items()}; calc = {"cash": lambda b, r: D(r[10] or 0), "pac-share": lambda b, r: 100 * D(r[25] or 0) / D(r[5]), "own-money": lambda b, r: D(r[11] or 0) + D(r[12] or 0), "raised": lambda b, r: D(r[5]),
        "small-donor-share": lambda b, r: 100 * small[b] / D(r[5]) if b in small else None}
    for px in ("", "senate-"):
        for k, f in calc.items():
            pg = SITE / "campaign-money" / (px + k) / "index.html"; bad = []; m = 0
            if not pg.exists(): say(f"Campaign money list {px + k}: recounted from the FEC files", 0, []); continue
            for row in re.findall(r"<tr><td.*?</tr>", pg.read_text().split("id=t>")[1].split("</table>")[0], re.S):
                b = idx[re.search(r'href="(/(?:member|senator)/[^"]+)"', row)[1]]; got = D(re.findall(r'data-v="([^"]+)"', row)[0]); want = f(b, W[F[b]["id"]]); m += 1
                if want is None or abs(got - want) > D(".01"): bad.append((b, str(got), str(want)))
            say(f"Campaign money list {px + k}: recounted from the FEC files", m, bad)
    for y in (int("20" + CY) - 2, int("20" + CY) - 4, int("20" + CY) - 6):
        zp = RAW / f"fec/weball{y % 100}.zip"
        if not zp.exists(): say(f"Campaign money: {y} cycle on each page = the FEC file", 0, []); continue
        zz = zipfile.ZipFile(zp); Wy = {}
        for l in io.TextIOWrapper(zz.open(zz.namelist()[0]), "latin1"): r = l.rstrip("\n").split("|"); Wy[r[0]] = D(r[5] or 0)
        bad = []; m = 0; short = lambda x: f"${round(x)/1000000:.1f}M" if round(x) >= 999500 else usd(x)   # the bars use the short form for millions
        for b, v in A.items():
            if v[RAISED] is None: continue
            c = [Wy[i] for i in P[b]["id"].get("fec", []) if i in Wy]
            if c and max(c) > 0:
                m += 1
                if f"{y - 1} to {y} {short(max(c))}" not in text(b): bad.append((b, str(max(c))))
        say(f"Campaign money: {y} cycle on each page = the FEC file", m, bad)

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
    env = __import__("os").environ.get("MS_TODAY"); built = d(env) if env else dt.date.fromtimestamp((SITE / "data/matchups.json").stat().st_mtime)   # MS_TODAY is only for rehearsals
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
    dots = Counter(re.findall(r'<a href="/(member|senator)/[^"]*" tabindex="-1" class="p([DRI])"', t))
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
    pk = Counter(re.findall(r'<a href="/(?:member|senator)/[^"]*" tabindex="-1" class="p([DRI]) q', t)); w = Counter(p[0] for (_, p), v in C.items() for _ in range(v))
    say("Seat picker: one seat for every voting member, by party", sum(pk.values()), [] if pk == w else [(pk, w)])
    bad2 = []; k2 = 0; tk = {}
    for y, n_, body in re.findall(r'<a class="tk[^"]*" href="/votes/(\d{4})-(\d+)/">(.*?)</a>', t, re.S): tk[y, n_] = body
    for f in sorted((RAW / "votes").glob("*/*.xml")):
        x = f.read_text(); two = "<vote-type>2/3" in x; k2 += 1; res = re.search(r"<vote-result>(.*?)<", x)[1]; tot = re.search(r"<totals-by-vote>.*?<yea-total>(\d+)<.*?<nay-total>(\d+)<", x, re.S)
        if two and tot and (3 * int(tot[1]) >= 2 * (int(tot[1]) + int(tot[2]))) != (res in ("Passed", "Agreed to")): bad2.append((f.name, tot.groups(), res))
        b = tk.pop((f.parent.name, str(int(f.stem))), None)
        if b and (("Needed two-thirds" in b) != two or f"<b>{int(tot[1])}</b> yea" not in b or f"<b>{int(tot[2])}</b> nay" not in b): bad2.append((f.name, "ticket"))
        if b:
            pt = {n[0]: (yy, nn) for n, yy, nn in re.findall(r"<totals-by-party>\s*<party>(\w+)</party>\s*<yea-total>(\d+)</yea-total>\s*<nay-total>(\d+)<", x)}
            for z, side_ in enumerate(re.findall(r'<small class="s[yn]">(.*?)</small>', b) if len(re.findall(r'<small class="s[yn]">', b)) == 2 else ["missing"]):
                if any(dict((c_, n) for n, c_ in re.findall(r"(\d+) ([DRI])", side_)).get(c_, "0") != pt.get(c_, ("0", "0"))[z] for c_ in "DR"): bad2.append((f.name, "party split", side_, pt))
    k3 = 0; bad3 = []
    for v in J(BLD / "senate.json")["rolls"]:
        if "cloture" in v["q"].lower() and not re.match(r"PN|S ?RES", v["bill"]): k3 += 1; y_ = sum(c_[4] == "Yea" for c_ in v["v"]); bad3 += [(v["y"], v["n"], y_, v["result"])] if (y_ >= 60) == ("reject" in v["result"].lower()) else []
    say("Senate votes: every vote to end debate on a bill follows the 60-vote rule", k3, bad3)
    say("House votes: two-thirds votes follow the rule", k2, bad2 + list(tk))
    say("Home page: House totals and category totals added up again", n, bad)

def looks():
    """The other home pages: every number on them against the data, and every vote card against the checked one on the main home page."""
    B = J(BLD / "sod.json"); q, pq = B["quarters"][-1], B["quarters"][-5]; SM = B["members"]; idx = {u: b for b, u in PAGE.items()}; A = lambda k, c=None: sum(D(str(m[k]["cats"].get(c, 0) if c else m[k]["total"])) for m in SM.values() if k in m)
    T = f"${A(q)/10**6:,.1f}M"; tk = lambda t: dict(re.findall(r'<a class="tk[^"]*" href="([^"]+)">(.*?)</a>', t, re.S)); H = tk((SITE / "index.html").read_text()); bad = []; n = 0; val = lambda u: usd(D(str(SM[idx[u]][q]["total"])))
    full = [idx[u] for u in re.findall(r'<a href="(/member/[^"]+)"', (SITE / "rankings/total-spending/index.html").read_text().split("<main")[1]) if u in idx]; full = list(dict.fromkeys(full))
    pages = sorted((SITE / "look").glob("*/index.html"))
    for f in pages:
        t = f.read_text(); k = f.parent.name; V = tk(t); n += len(V) + 1
        if T not in t and f"${A(q)/10**6:,.1f} million" not in t: bad.append((k, "total"))
        bad += [(k, u) for u, b in V.items() if H.get(u) != b]
        for body in re.findall(r'<ol class="(?:r5|bl)">(.*?)</ol>', t, re.S)[:1]:
            for u, v in re.findall(r'<a href="(/member/[^"]+)">.*?<b(?: class="num")?>(\$[\d,]+)</b></a>', body): n += 1; bad += [(k, u, v)] if v != val(u) else []
    g = lambda k: html.unescape((SITE / f"look/{k}/index.html").read_text())
    for c, v in re.findall(r"<dt>([^<]+)</dt><dd>([\d,]+)</dd>", g("receipt")): n += 1; w = sum(D(str(SM[b][q]["cats"].get(c, 0))) for b in full) / len(full); bad += [("receipt", c, v, w)] if f"{w:,.0f}" != v else []
    av = sum(D(str(SM[b][q]["total"])) for b in full) / len(full); n += 1; bad += [] if f"<dt>Total</dt><dd>{usd(av)}</dd>" in g("receipt") else [("receipt average", usd(av), len(full))]
    for u, v in re.findall(r'<a href="(/member/[^"]+)"><(?:img|span)[^>]*>(?:</span>)?<span>\d\..*?</span><span>([\d,]+)</span>', g("receipt")): n += 1; bad += [("receipt", u, v)] if "$" + v != val(u) else []
    for u, v in re.findall(r'<a class="tcd \w+" href="([^"]+)".*?<dt>Spent</dt><dd>([^<]+)</dd>', g("cards")): n += 1; bad += [("card", u, v)] if v != val(u) else []
    for c, m, chg in re.findall(r'<small>([^<]+)</small><b>\$([\d.]+)M</b><span class="\w+">. ([\d.]+)%', g("terminal")):
        if c in SM[full[0]][q]["cats"]: n += 1; bad += [("quote", c)] if (f"{A(q, c)/10**6:,.1f}", f"{abs(100*(A(q, c)/A(pq, c)-1)):.1f}") != (m, chg) else []
    for d in json.loads(re.search(r'id="termd">(.*?)</script>', (SITE / "look/terminal/index.html").read_text())[1].replace("&lt;", "<")):
        m = SM[idx[d["u"]]]; kv = dict(map(tuple, d["k"])); n += 5; w = [round(m[x]["total"]) for x in B["quarters"] if x in m]
        if [v for _, v, _ in d["h"]] != w or d["v"] != val(d["u"]) or any(kv[c] != usd(D(str(m[q]["cats"].get(c, 0)))) for c in ("Staff pay", "Mail and printing", "Ads and town hall calls")) or kv[f"Lowest of {len(w)} quarters"] != usd(D(str(min(m[x]["total"] for x in B["quarters"] if x in m)))): bad.append(("terminal", d["n"]))
    say_ = []; k_ = 0
    for name, dv in re.findall(r"<a [^>]*><span>([^<]+)</span><b>.*?data-v=\"([^\"]+)\"", (SITE / "index.html").read_text().split('class="idx"')[1].split("</nav>")[0]):
        got = [int(x.split("|")[1]) for x in dv.split(";")]; w = [A(x, None if name == "All offices" else html.unescape(name)) for x in B["quarters"]]; k_ += len(got)
        if len(got) != len(w) or any(abs(D(a_) - b_) > D(".51") for a_, b_ in zip(got, w)): say_.append((name, got[:2], [str(z) for z in w[:2]]))
    say("Money tiles: every point on the moving lines added up again", k_, say_ if k_ else [("no points",)])
    say("Other home pages: totals, lists, receipt, cards and charts = the data; votes = the checked ones", n, bad + ([] if len(pages) == 11 else [("pages", len(pages))]))
    # year to date on the gauge, added up again from the House summary file
    m = re.search(r'<h2>Highest total · (\S+) .*?: (\$[\d,]+) charged so far', g("widgets")); f = sorted((RAW / "sod").glob("*summary*.csv"))
    if m and f:
        o = B["members"]; b = next(b for b in full if val(PAGE[b]) == max((val(PAGE[x]) for x in full), key=lambda v: int(v[1:].replace(",", "")))); last = J(RAW / "legislators-current.json"); nm = next(x["name"]["last"] for x in last if x["id"]["bioguide"] == b).split()[0].upper(); s = D(0)
        for r in csv.DictReader(open(f[-1], encoding="latin1")):
            r = {(k or "").strip(): (v or "").strip() for k, v in r.items() if not isinstance(v, list)}
            if re.match(rf"{q[:4]} HON\..*\b{nm}\b", r["ORGANIZATION"]) and r.get("PROGRAM") == "OFFICIAL EXPENSES OF MEMBERS" and "TOTAL" not in r.get("DESCRIPTION", ""): s += D(r["YTD AMOUNT"].replace(",", "") or "0")
        say("Widgets page: year-to-date figure added up again from the House summary file", 1, [] if usd(s) == m[2] else [(m[2], usd(s))])

def white_house():
    """/white-house/: every year's counts, average and median added up again from data/raw/whitehouse/YEAR.csv, the newest year's bands, statuses and titles,
    the report PDFs read again as plain text where they are on this machine, and the House staff count recounted from the newest House file."""
    import statistics, datetime, calendar
    W = RAW / "whitehouse"; f = SITE / "white-house/index.html"
    if not f.exists(): return say("White House page: built", 0, [("no page",)])
    t = f.read_text(); cellsof = lambda tr: [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
    Y = {}
    for c in sorted(W.glob("[0-9][0-9][0-9][0-9].csv")):
        rows = list(csv.DictReader(open(c, encoding="utf8"))); pay = [D(r["salary"]) for r in rows if r["salary"] not in ("", "0")]
        Y[c.stem] = dict(rows=rows, n=len(rows), emp=sum(r["status"] == "Employee" for r in rows), det=sum(r["status"] == "Detailee" for r in rows), zero=sum(r["salary"] == "0" for r in rows), avg=sum(pay) / len(pay), med=statistics.median(pay), pay=sorted(pay))
    comma = lambda n: f"{n:,}"; n = 0; bad = []
    yt = re.search(r'id="years".*?<tbody>(.*?)</tbody>', t, re.S)[1]
    for tr in re.findall(r"<tr>(.*?)</tr>", yt, re.S):
        c = cellsof(tr); y = c[0][:4]; v = Y.get(y); n += 1
        want = v and [comma(v["n"]), comma(v["emp"]), comma(v["det"]), comma(v["zero"]), usd(v["avg"]), usd(v["med"])]
        if c[1:7] != want: bad.append((y, c[1:7], want))
    if n != len(Y): bad.append(("years on the page", n, len(Y)))
    say("White House: each year's people, employees, detailees, $0 rows, average and median = the report files", n, bad)
    y = max(Y); v = Y[y]; n = 0; bad = []; txt = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))
    for label, k in ((f"{comma(v['n'])} People listed in the report", 1), (f"{usd(v['avg'])} Average pay, {comma(len(v['pay']))} people with a salary", 1), (f"{usd(v['med'])} Median pay", 1), (f"{usd(v['pay'][0])} to {usd(v['pay'][-1])} Lowest and highest", 1)):
        n += 1
        if label not in txt: bad.append(label)
    bars = lambda i: {c[0]: c[-1] for c in ([re.sub(r"<[^>]+>", "", x).strip() for x in re.findall(r"<span[^>]*>((?:(?!<span).)*?)</span>", b, re.S) if "class=\"fill\"" not in x] for b in re.findall(r'<div class="bar">(.*?)</div>', re.search(rf'id="{i}".*?</section>', t, re.S)[0], re.S))}
    ppl = lambda k: f"{k:,} " + ("person" if k == 1 else "people")
    B = [(1, 75000, "Under $75,000"), (75000, 100000, "$75,000 to $99,999"), (100000, 125000, "$100,000 to $124,999"), (125000, 150000, "$125,000 to $149,999"), (150000, 175000, "$150,000 to $174,999"), (175000, 10**9, "$175,000 or more")]
    got = bars("pay-bands"); want = {l: ppl(sum(1 for p_ in v["pay"] if a <= p_ < b)) for a, b, l in B}; want["Listed at $0"] = ppl(v["zero"])
    held = sum(r["salary"] == "" for r in v["rows"])
    if held: want["No salary shown"] = ppl(held)
    n += len(want); bad += [("band", k, got.get(k), w) for k, w in want.items() if got.get(k) != w] + [("extra band", k) for k in got if k not in want]
    got = bars("status"); want = {"Employees with a salary": ppl(sum(r["status"] == "Employee" and r["salary"] not in ("", "0") for r in v["rows"])), "Detailees with a salary": ppl(sum(r["status"] == "Detailee" and r["salary"] not in ("", "0") for r in v["rows"])), "Listed at $0": ppl(v["zero"])}
    if held: want["No salary shown"] = ppl(held)
    n += len(want); bad += [("status", k, got.get(k), w) for k, w in want.items() if got.get(k) != w]
    by = defaultdict(list)
    for r in v["rows"]:
        if r["salary"] not in ("", "0"): by[" ".join(r["title"].upper().split())].append(D(r["salary"]))
    for tr in re.findall(r"<tr>(.*?)</tr>", re.search(r'id="titles".*?<tbody>(.*?)</tbody>', t, re.S)[1], re.S):
        c = cellsof(tr); P_ = sorted(by.get(c[0].upper(), [])); n += 1
        w = [str(len(P_)), usd(P_[0]) if P_ and P_[0] == P_[-1] else f"{usd(P_[0])} to {usd(P_[-1])}" if P_ else None]
        if c[2:4] != w: bad.append((c[0][:40], c[2:4], w))
    top20 = sorted(max(x) for x in by.values())[-20:]
    if n and min(top20) > min(max(by.get(cellsof(tr)[0].upper(), [D(0)])) for tr in re.findall(r"<tr>(.*?)</tr>", re.search(r'id="titles".*?<tbody>(.*?)</tbody>', t, re.S)[1], re.S)): bad.append(("a higher-paid title is missing from the top 20",))
    say(f"White House {y}: headline numbers, pay bands, statuses and the top titles = the report file", n, bad)
    pdfs = sorted((W / "pdf").glob("[0-9][0-9][0-9][0-9].pdf")); n = 0; bad = []
    if pdfs:
        try: import pypdfium2
        except ImportError: pdfs = []
    for f_ in pdfs:   # the PDF as plain text: every dollar amount in it, counted and added, against the file the page is built from
        d = pypdfium2.PdfDocument(f_); x = "\n".join(d[i].get_textpage().get_text_range() for i in range(len(d))); v = Y.get(f_.stem); n += 1
        if not v: bad.append((f_.stem, "no csv")); continue
        amts = [D(a.replace(",", "")) for a in re.findall(r"\$\s?([\d,]+(?:\.\d\d)?)", x)]; held = sum(r["salary"] == "" for r in v["rows"])
        st_ = len(re.findall(r"(?<= )(?:EMPLOYEE|DETAILEE|Employee|Detailee)(?= +(?:\$|\*|Per |PER ))", x))
        if len(amts) != v["n"] - held or sum(amts) != sum(v["pay"]) or (st_ and f_.stem != "2020" and st_ != v["n"]): bad.append((f_.stem, len(amts), v["n"] - held, str(sum(amts)), str(sum(v["pay"])), st_))
        tot = re.search(r"TOTAL(?: COUNT)?: *(\d+)", x, re.I)
        if tot and int(tot[1]) != v["n"]: bad.append((f_.stem, "printed total", tot[1], v["n"]))
    say("White House: number of salaries and their sum in each report PDF = the report files (PDFs are not in git)", n, bad)
    # House staff count on the page, recounted from the newest House detail file
    m = re.search(r'<div class="big">([\d,]+)</div><div class="k">House staff paid in ([A-Z][a-z]+ \d{4})', t)
    if m:
        f_ = sorted((RAW / "sod").glob("*_detail.csv"))[-1]; q = f_.name[:6]; yy, mm = int(q[:4]), 3 * int(q[5]); a0, a1 = datetime.date(yy, mm, 1), datetime.date(yy, mm, calendar.monthrange(yy, mm)[1])
        def dd(z):
            for fm in ("%d-%b-%y", "%m/%d/%Y", "%m/%d/%y"):
                try: return datetime.datetime.strptime(z, fm).date()
                except ValueError: pass
        keep = {}
        r_ = csv.reader(open(f_, encoding="latin1")); next(r_)
        for r in r_:
            if len(r) < 18 or r[7].strip() != "DETAIL" or not r[16].strip().startswith("11"): continue
            ti = r[15].strip().upper()
            try: amt = D(r[17].replace(",", "").strip() or "0")
            except Exception: continue
            if amt <= 0 or "OTHER COMP" in ti or re.search(r"INTERN\b", ti): continue
            s0, e0 = dd(r[13].strip()), dd(r[14].strip())
            if not s0 or not e0 or e0 < a0 or s0 > a1: continue
            k = (r[0].strip(), r[11].strip())
            if k not in keep or e0 > keep[k][0]: keep[k] = (e0, ti)
        people = {(" ".join(re.sub(r"[^A-Z ]", " ", nm.upper()).split()), " ".join(ti.split())) for (_, nm), (_, ti) in keep.items()}
        mo = datetime.date(yy, mm, 1).strftime("%B %Y")
        say("White House page: House staff count recounted from the newest House file", 1, [] if (m[1], m[2]) == (f"{len(people):,}", mo) else [(m[1], m[2], f"{len(people):,}", mo)])

def trips():
    """Privately paid trips: count the Clerk's yearly files again, a different way, and compare with the trips pages and every House member's trips section."""
    import xml.etree.ElementTree as ET, datetime as dt, unicodedata
    zs = sorted((RAW / "trips").glob("*Travel.zip")); hub = SITE / "trips/index.html"
    if not zs or not hub.exists(): say("Trips: no Clerk files or no trips pages", 0, []); return
    docs = {}
    for f in zs:
        for el in ET.fromstring(zipfile.ZipFile(f).read(f.stem + ".xml")):
            r = {c.tag: " ".join((c.text or "").split()) for c in el}; docs.setdefault(r["DocID"], r)
    az = lambda t: re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower())
    def day(t):
        try: m, d, y = t.split("/"); return dt.date(int(y), int(m), int(d))
        except ValueError: return None
    T = []; open_ = defaultdict(list)   # trips; and for each traveler, office and start day, the trips already seen
    for i in sorted(docs, key=int):
        r = docs[i]; fl = r["FilerName"].replace(",", " ").split(); ml = az(r["MemberName"].split(",")[0])
        k = ("member " + ml if fl and ml and any(az(w) in [az(v) for v in fl] for w in r["MemberName"].split(",")[0].replace("-", " ").split()) and az(fl[0])[:1] in [az(w)[:1] for w in r["MemberName"].split(",", 1)[-1].split()] else az(r["FilerName"]), az(r["MemberName"]) + r["State"], r["DepartureDate"])   # a member is one traveler however the name was typed
        same = open_[k] if day(r["DepartureDate"]) else []
        hit = (same[-1:] if r["FilingType"] == "Amendment" else [t for t in same if t["ret"] == r["ReturnDate"]][:1])
        if hit: hit[0]["docs"].append(i); hit[0]["now"] = r
        else: t = dict(ret=r["ReturnDate"], docs=[i], now=r); T.append(t); open_[k].append(t)
    c0, c1 = dt.date(YRS[0], 1, 3), dt.date(YRS[0] + 2, 1, 3); inc = lambda t: (d := day(t["now"]["DepartureDate"])) is not None and c0 <= d < c1
    h = html.unescape(re.sub(r"<[^>]+>", " ", hub.read_text())); num = lambda pat, x=None: int(re.search(pat, x or h)[1].replace(",", ""))
    say("Trips: filings in the Clerk's yearly files, counted again", len(docs), [] if num(r"([\d,]+) filings were read") == len(docs) else [(num(r"([\d,]+) filings were read"), len(docs))])
    say("Trips: all trips in the files, amendments and repeats joined again", len(T), [] if num(r"([\d,]+)\s+Trips in the Clerk's files") == len(T) else [(num(r"([\d,]+)\s+Trips in the Clerk's files"), len(T))])
    nc = sum(map(inc, T)); say("Trips: trips of the Congress shown, counted again", nc, [] if num(r"campaign money\.\s+([\d,]+)\s+Trips ") == nc else [(num(r"campaign money\.\s+([\d,]+)\s+Trips "), nc)])
    # every House member's page: all trips naming the office (member and staff together), and every linked form
    P = {m["id"]["bioguide"]: m for n in ("current", "historical") for m in J(RAW / f"legislators-{n}.json")}
    given = lambda m: {az(w)[:3] for k in ("first", "middle", "nickname", "official_full") for w in str(m["name"].get(k, "")).replace(".", " ").split() if az(w)} | {az(w)[:1] for k in ("first", "middle", "nickname") for w in str(m["name"].get(k, "")).split()}
    def sits(m, t):
        d = day(t["now"]["DepartureDate"]) or dt.date(int(t["now"]["Year"]), 7, 1)
        return any(x["type"] == "rep" and dt.date.fromisoformat(x["start"]) - dt.timedelta(75) <= d <= dt.date.fromisoformat(x["end"]) for x in m["terms"])
    by = defaultdict(list)
    for t in T: by[az(t["now"]["MemberName"].split(",")[0])].append(t)
    for t in T:   # a member who filed under another member with the same last name: the trip belongs to the member who filed
        r = t["now"]; fl = [az(w) for w in r["FilerName"].replace(".", " ").split() if az(w)]; ln = az(r["MemberName"].split(",")[0]); mf = {az(w)[:3] for w in r["MemberName"].split(",", 1)[-1].split()}
        if len(fl) >= 2 and fl[-1] == ln and fl[0][:3] not in mf:
            o = [ob for ob, o_ in P.items() if az(o_["name"]["last"]) == ln and fl[0][:3] in given(o_) and sits(o_, t) and not any(x_["type"] == "rep" and x_["state"] == r["State"] and x_.get("district", 0) == int(r["District"] or 0) for x_ in o_["terms"])]
            if len(o) == 1: t["to"] = o[0]
    bad = []; badl = []; n = links = 0
    for b, u in PAGE.items():
        if not u.startswith("/member/"): continue
        pg = (SITE / u.strip("/") / "index.html").read_text()
        if 'id="trips"' not in pg: bad.append((u, "no trips section")); continue
        c = pg[pg.index('id="trips"'):]; c = c[:c.index("</section>")]; x = html.unescape(re.sub(r"<[^>]+>", " ", c)); m = P[b]; last = az(m["name"]["last"]); n += 1
        states = {x_["state"] for x_ in m["terms"] if x_["type"] == "rep"}
        mine = [t for k, L in by.items() if k == last or (len(k) > 3 and k in [az(w) for w in m["name"]["last"].replace("-", " ").split()]) for t in L
                if ({"AQ": "AS"}.get(t["now"]["State"], t["now"]["State"]) in states or not t["now"]["State"]) and sits(m, t)]
        rivals = [o for ob, o in P.items() if ob != b and az(o["name"]["last"]) == last and any(x_["type"] == "rep" and x_["end"] >= "2017-01-03" and x_["state"] in states for x_ in o["terms"])]
        if rivals or any(not t["now"]["State"] for t in mine):   # two members with one last name: the first name, then the district on that day, decides
            fn = lambda t: [az(w) for w in t["now"]["MemberName"].split(",", 1)[-1].replace(".", " ").split() if az(w)]
            dd = lambda mm, t: any(x_["type"] == "rep" and x_["state"] == t["now"]["State"] and str(x_.get("district", 0)) == t["now"]["District"].lstrip("0").zfill(1) and x_["start"] <= (day(t["now"]["DepartureDate"]) or dt.date(int(t["now"]["Year"]), 7, 1)).isoformat() <= x_["end"] for x_ in mm["terms"])
            fits = lambda mm, t: any(w[:3] in given(mm) or (len(w) == 1 and w in given(mm)) for w in fn(t))
            mine = [t for t in mine if (dd(m, t) or not any(dd(o, t) for o in rivals)) and (fits(m, t) or not any(fits(o, t) for o in rivals + [o for o in P.values() if o is not m and az(o["name"]["last"]) == last and not t["now"]["State"]]))]
        mine = [t for t in mine if t.get("to") in (None, b)] + [t for t in T if t.get("to") == b and t not in mine]
        f = [int(v.replace(",", "")) for v in re.findall(r"([\d,]+)\s+(?:Trips this member took|This member's trips in the Clerk's files|Trips by this office's staff|Staff trips in the Clerk's files)", x)]
        if len(f) != 4: bad.append((u, "numbers not found")); continue
        if f[1] + f[3] != len(mine) or f[0] + f[2] != sum(map(inc, mine)): bad.append((u, f"page {f[1] + f[3]} and {f[0] + f[2]}", f"files {len(mine)} and {sum(map(inc, mine))}"))
        ids = re.findall(r'href="https://disclosures-clerk\.house\.gov/gtimages/MT/(\d{4})/(\d+)\.pdf"', c); links += len(ids)
        if c.count("<tr><td") != f[1]: badl.append((u, "rows listed", c.count("<tr><td"), f[1]))
        for y, i in ids:
            r = docs.get(i)
            if not r or r["Year"] != y or not (set(re.findall(r"[a-z]+", unicodedata.normalize("NFKD", r["FilerName"]).encode("ascii", "ignore").decode().lower())) & set(re.findall(r"[a-z]+", unicodedata.normalize("NFKD", m["name"]["last"]).encode("ascii", "ignore").decode().lower()))): badl.append((u, i)); break
    say("Trips: each House member's office, member and staff trips together, all years and this Congress", n, bad)
    say("Trips: every official form linked on a member page is that member's own filing in the Clerk's file", links, badl)

def files():
    """Fingerprints. Published House quarters and past reports must never change once saved."""
    M = ROOT / "data/source_fingerprints.json"; old = J(M) if M.exists() else {}
    now = {str(f.relative_to(RAW)): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted([*(RAW / "sod").glob("*.csv"), *(RAW / "senate_sos").glob("*.pdf")])}
    say("Source files: unchanged since we saved them", len(now), [k for k, v in old.items() if k in now and now[k] != v])
    M.write_text(json.dumps({**now, **old}, indent=1, sort_keys=True) + "\n")

def run(n): globals()[n](); return R[:]
if __name__ == "__main__":
    P = ["house", "votes", "senate_votes", "bills", "fec", "senate_money", "people", "cards", "looks", "white_house", "trips", "files"]
    with ProcessPoolExecutor(4) as X: out = [r for L in X.map(run, P) for r in L]
    seen = set(); fail = 0
    for w, n, bad in out:
        if w in seen: continue
        seen.add(w); fail += bool(bad); print(f"{'DIFF' if bad else 'OK  ' if n else 'SKIP'} {n:>9,}  {w}" + (f"  -> {len(bad)} different: {bad[:4]}" if bad else ""))
    sys.exit(bool(fail))
