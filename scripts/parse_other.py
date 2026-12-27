"""Votes, bills, FEC, ZIPs -> data/build/*.json"""
import csv, json, re, io, zipfile, pathlib, datetime as dt, xml.etree.ElementTree as ET
from collections import defaultdict, Counter
import congress as G
ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "data/raw", ROOT / "data/build"; OUT.mkdir(exist_ok=True)
CUR = [m for m in json.loads((RAW / "legislators-current.json").read_text()) if m["terms"][-1]["type"] == "rep"]
IDS = {m["id"]["bioguide"]: m for m in CUR}
SEN = {m["id"]["bioguide"]: m for m in json.loads((RAW / "legislators-current.json").read_text()) if m["terms"][-1]["type"] == "sen"}
FORMER = {m["id"]["bioguide"]: m for m in json.loads((RAW / "legislators-historical.json").read_text()) if m["terms"][-1]["end"] >= G.SINCE and m["terms"][-1]["type"] in ("rep", "sen")}
IDS.update({b: m for b, m in FORMER.items() if m["terms"][-1]["type"] == "rep"}); SEN.update({b: m for b, m in FORMER.items() if m["terms"][-1]["type"] == "sen"})
ALL = {**IDS, **SEN}
def dump(n, o, c=None):
    p = OUT / n if c in (None, G.R) else OUT / f"old/{c}/{n}"; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(o))

def votes(c):
    caucus = {b: m["terms"][-1].get("caucus", m["terms"][-1]["party"])[0] for b, m in IDS.items()}
    M = defaultdict(lambda: {"held": 0, "missed": 0, "held_y": 0, "missed_y": 0, "pl": 0, "pl_with": 0})
    n = Counter(); last = None; line = 0; F = [f for y in (G.y0(c), G.y0(c) + 1) for f in sorted((RAW / f"votes/{y}").glob("*.xml"))]; newest = F[-1].parent.name
    rolls = []
    for f in F:
        R = ET.parse(f).getroot(); y = f.parent.name; n[y] += 1
        d = dt.datetime.strptime(R.findtext(".//action-date"), "%d-%b-%Y").date(); last = max(last or d, d)
        V = [(v.find("legislator").get("name-id"), v.find("legislator").get("party"), v.findtext("vote")) for v in R.iter("recorded-vote")]
        side = {"Yea": 1, "Aye": 1, "Nay": -1, "No": -1}
        t = {p: sum(side.get(x, 0) for _, q, x in V if q == p) for p in "DR"}
        pl = t["D"] * t["R"] < 0; line += pl
        g = lambda k: (R.findtext(".//" + k) or "").strip()
        L = [(v.find("legislator"), v.findtext("vote")) for v in R.iter("recorded-vote")]
        rolls.append({"y": y, "n": int(f.stem), "date": str(d), "q": g("vote-question"), "bill": g("legis-num"), "desc": g("vote-desc"), "result": g("vote-result"), "need": 2/3 if g("vote-type").startswith("2/3") else 1/2,
            "amdt": " ".join(x for x in (g("amendment-num"), g("amendment-author")) if x), "pl": pl, "maj": {p: "Yea" if t[p] > 0 else "Nay" if t[p] < 0 else "" for p in "DR"},
            "v": [[a.get("name-id"), a.text, a.get("party"), a.get("state"), {"Aye": "Yea", "No": "Nay"}.get(x, x)] for a, x in L]})
        for b, p, x in V:
            if b not in IDS: continue
            m = M[b]; miss = x == "Not Voting"
            m["held"] += 1; m["missed"] += miss
            if y == newest: m["held_y"] += 1; m["missed_y"] += miss
            if pl and x in side:
                p = p if p in "DR" else caucus[b]
                m["pl"] += 1; m["pl_with"] += side[x] * t[p] > 0
    dump("rolls.json", rolls, c)
    dump("votes.json", {"members": M, "last": str(last), "count": n, "party_line": line}, c); print(c, "votes", dict(n), line, last)

def senate(c):
    P = {"100": "D", "200": "R", "328": "I"}; rd = lambda k: csv.DictReader(open(RAW / f"senate/S{c}_{k}.csv", encoding="utf8"))
    who = {}
    for m in rd("members"):
        if m["chamber"] == "Senate": who[m["icpsr"]] = (m["bioguide_id"], m["bioname"].split(",")[0].title(), P.get(m["party_code"], "I"), m["state_abbrev"])
    for b, m in SEN.items():
        for k, w in who.items():
            if w[0] == b: who[k] = (b, m["name"]["last"], w[2], w[3])
    cast = defaultdict(list)
    for v in rd("votes"):
        k = int(v["cast_code"])
        if v["chamber"] == "Senate" and k and v["icpsr"] in who: cast[v["rollnumber"]].append([*who[v["icpsr"]], "Yea" if k < 4 else "Nay" if k < 7 else "Present" if k < 9 else "Not Voting"])
    rolls = []; M = defaultdict(lambda: {"held": 0, "missed": 0, "held_y": 0, "missed_y": 0, "pl": 0, "pl_with": 0}); line = 0
    R = [r for r in rd("rollcalls") if r["chamber"] == "Senate"]; newest = max(r["date"] for r in R)[:4]
    for r in R:
        V = sorted(cast[r["rollnumber"]], key=lambda v: v[1]); y = str(G.y0(c) - 1 + int(r["session"])); side = {"Yea": 1, "Nay": -1}
        t = {p: sum(side.get(v[4], 0) for v in V if v[2] == p) for p in "DR"}; pl = t["D"] * t["R"] < 0; line += pl
        rolls.append({"y": y, "n": int(r["clerk_rollnumber"]), "date": r["date"], "q": r["vote_question"], "bill": re.sub(r"^([A-Z]+)(\d.*)$", r"\1 \2", r["bill_number"]), "desc": r["vote_desc"] or r["dtl_desc"], "result": r["vote_result"], "amdt": "", "pl": pl,
            "maj": {p: "Yea" if t[p] > 0 else "Nay" if t[p] < 0 else "" for p in "DR"}, "v": V})
        for b, _, p, _, v in V:
            if b not in SEN: continue
            m = M[b]; miss = v == "Not Voting"; m["held"] += 1; m["missed"] += miss
            if y == newest: m["held_y"] += 1; m["missed_y"] += miss
            if pl and v in side:
                p = p if p in "DR" else SEN[b]["terms"][-1].get("caucus", "D")[0]
                m["pl"] += 1; m["pl_with"] += side[v] * t[p] > 0
    dump("senate.json", {"members": M, "last": max(r["date"] for r in R), "count": len(rolls), "party_line": line, "rolls": rolls}, c); print(c, "senate", len(rolls), line, len(M), [m["name"]["last"] for b, m in SEN.items() if b not in M])

def bills(c):
    M = defaultdict(lambda: {"sponsored": 0, "passed": 0, "law": 0, "cosponsored": 0, "laws": []}); latest = ""
    for t in ("hr", "hjres", "s", "sjres"):
        z = zipfile.ZipFile(RAW / f"bills/{c}/{t}.zip")
        for n in z.namelist():
            B = ET.fromstring(z.read(n)).find("bill")
            latest = max(latest, B.findtext("updateDate")[:10])
            for a in B.findall("cosponsors/item"):
                if not a.findtext("sponsorshipWithdrawnDate"): M[a.findtext("bioguideId")]["cosponsored"] += 1
            codes = {a.findtext("actionCode") for a in B.findall("actions/item")}
            law = B.find("laws/item") is not None
            for s in B.findall("sponsors/item"):
                m = M[s.findtext("bioguideId")]; m["sponsored"] += 1
                m["passed"] += (("17000" in codes) if t[0] == "s" else bool(codes & {"8000", "H37300", "H37100"})) or law; m["law"] += law
                if law: m["laws"].append([t, B.findtext("number"), B.findtext("title")])
    dump("bills.json", {"members": {b: M[b] for b in ALL}, "updated": latest}, c); print(c, "bills", latest, sum(m["law"] for m in M.values()))

def fec():
    """Campaign money per member, totals and PAC committee names only.
    Individual contribution files (names, addresses, employers, occupations) are never downloaded or read."""
    Y = G.CYCLE; fz = lambda f, y: RAW / f"fec/{f}{y % 100}.zip"
    rd = lambda f, y=Y: (l.rstrip("\n").split("|") for l in io.TextIOWrapper((lambda z: z.open(z.namelist()[0]))(zipfile.ZipFile(fz(f, y))), "latin1"))
    W = {r[0]: r for r in rd("weball")}
    C = {r[0]: (r[1], r[9]) for r in rd("cm")}
    amt = lambda r: tuple(float(r[k] or 0) for k in (5, 7, 10))
    want = {}; same = {}
    for b, m in ALL.items():
        c = [i for i in m["id"].get("fec", []) if i in W]
        if not c: continue
        o = "S" if m["terms"][-1]["type"] == "sen" else "H"   # when one campaign is filed under two IDs, link the one for the office held now
        i = max(c, key=lambda i: (float(W[i][5] or 0), i[0] == o)); want[i] = b
        same[b] = {j for j in c if amt(W[j]) == amt(W[i])}   # the same campaign under an older ID: its PAC money counts too
    ids = {j: b for b, L in same.items() for j in L}
    P = defaultdict(Counter)
    for r in rd("pas2"):
        if r[5] in ("24K", "24Z") and r[16] in ids and C.get(r[0], ("", ""))[1] in ("N", "Q", "V", "W", "O"): P[ids[r[16]]][r[0]] += float(r[14] or 0)
    # small and large donations from individuals: totals only, from the FEC committee summary file, for the campaign's own committees
    IT = {}; cs = RAW / f"fec/committee_summary_{Y}.csv"
    if cs.exists():
        S = {}
        for r in csv.DictReader(open(cs, encoding="latin1")):   # only these three columns are read
            S.setdefault(r["CMTE_ID"], (float(r["INDV_ITEM_CONTB"] or 0), float(r["INDV_UNITEM_CONTB"] or 0)))
        link = defaultdict(set)
        for r in rd("ccl"):
            if r[5] in ("P", "A") and r[0] in ids: link[ids[r[0]]].add(r[3])
        for b, L in link.items():
            L = [S[c] for c in L if c in S]
            if L: IT[b] = (sum(a for a, _ in L), sum(u for _, u in L))
    else: print("fec: no committee summary file, small and large donations left out")
    past = {y: {r[0]: r for r in rd("weball", y)} for y in (Y - 2, Y - 4, Y - 6) if fz("weball", y).exists()}
    out = {}; noitem = []
    for i, b in want.items():
        r = W[i]; f = lambda k: float(r[k] or 0)
        out[b] = {"id": i, "raised": f(5), "spent": f(7), "cash": f(10), "ind": f(17), "pac": f(25), "party": f(26), "self": f(11) + f(12), "debt": f(16),
                  "through": r[27], "pacs": [[C[c][0], a, c] for c, a in P[b].most_common(10) if a > 0]}
        it = IT.get(b)
        if it and abs(sum(it) - f(17)) <= 1: out[b]["item"], out[b]["unitem"] = it   # shown only when the two parts add up to the individual total in the main file
        else: noitem.append(ALL[b]["name"]["last"])
        out[b]["past"] = [[y, *(float(q[k] or 0) for k in (5, 7, 10))] for y, Wy in sorted(past.items()) for q in [max((Wy[j] for j in ALL[b]["id"].get("fec", []) if j in Wy), key=lambda q: float(q[5] or 0), default=None)] if q and float(q[5] or 0) > 0]
    # every serving member must be matched, unless listed with a reason in data/lookup/fec_exceptions.csv; members sworn in within the last 60 days get time to appear in the files
    ex = {r["bioguide"] for r in csv.DictReader(open(ROOT / "data/lookup/fec_exceptions.csv"))}
    serving = {**{m["id"]["bioguide"]: m for m in CUR}, **{b: m for b, m in SEN.items() if b not in FORMER}}
    miss = [(b, m) for b, m in serving.items() if b not in out and b not in ex]
    new = [m["name"]["last"] for b, m in miss if (G.TODAY - dt.date.fromisoformat(m["terms"][0]["start"])).days <= 60]
    late = [f'{b} {m["name"]["last"]}' for b, m in miss if (G.TODAY - dt.date.fromisoformat(m["terms"][0]["start"])).days > 60]
    if late: raise SystemExit(f"CHECK FAILED: no FEC candidate row for {late}. Fix the ID match, or list them with a reason in data/lookup/fec_exceptions.csv")
    dump("fec.json", out); print("fec", len(out), "missing", [m["name"]["last"] for b, m in ALL.items() if b not in out], "new members not matched yet", new, "no small/large split", len(noitem), "past cycles", sorted(past))

def zips():
    fips = {s: n for n, s in (x.split() for x in "01 AL,02 AK,04 AZ,05 AR,06 CA,08 CO,09 CT,10 DE,11 DC,12 FL,13 GA,15 HI,16 ID,17 IL,18 IN,19 IA,20 KS,21 KY,22 LA,23 ME,24 MD,25 MA,26 MI,27 MN,28 MS,29 MO,30 MT,31 NE,32 NV,33 NH,34 NJ,35 NM,36 NY,37 NC,38 ND,39 OH,40 OK,41 OR,42 PA,44 RI,45 SC,46 SD,47 TN,48 TX,49 UT,50 VT,51 VA,53 WA,54 WV,55 WI,56 WY,60 AS,66 GU,69 MP,72 PR,78 VI".split(","))}
    st = {n: s for s, n in fips.items()}
    Z = defaultdict(list)
    for r in csv.DictReader(open(RAW / "census/cd119_zcta.txt", encoding="utf-8-sig"), delimiter="|"):
        z, g = r["GEOID_ZCTA5_20"], r["GEOID_CD119_20"]
        if not z or g[2:] == "ZZ": continue
        d = "00" if g[2:] in ("98", "00") else g[2:]
        Z[z].append((int(r["AREALAND_PART"]), f"{st[g[:2]]}-{d}"))
    out = {}
    for z, L in Z.items():
        tot = sum(a for a, _ in L) or 1
        out[z] = [d for a, d in sorted(L, reverse=True) if a / tot >= .002] or [max(L)[1]]
    dump("zips.json", out); print("zips", len(out), "split", sum(len(v) > 1 for v in out.values()), out.get("30303"), out.get("10001"))

for c in (*G.OLD, G.R): votes(c); senate(c); bills(c)
fec(); zips()
