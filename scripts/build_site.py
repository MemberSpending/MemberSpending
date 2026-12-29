"""data/build + data/raw -> site/ : plain HTML, one CSS file, one JS file. Standard library only."""
import csv, json, math, os, re, html, shutil, statistics as st, pathlib, datetime as dt, unicodedata
from collections import defaultdict, Counter
ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW, LK, BLD, OUT = ROOT / "data/raw", ROOT / "data/lookup", ROOT / "data/build", ROOT / "site"
J = lambda p, d=None: json.loads(p.read_text()) if p.exists() else d
import congress as G; from congress import N, th as nth
TODAY = G.TODAY; URL = "https://memberspending.com"; CONGRESS = G.R   # votes and bills; N is the Congress now serving
THIS = "this Congress" if N == CONGRESS else f"in the {nth(CONGRESS)} Congress"; SINCE = THIS if N == G.FIRST else "since January 2025"
SOD, VOTES, BILLS, FEC, ROLLS = (J(BLD / f"{n}.json") for n in ("sod", "votes", "bills", "fec", "rolls"))
LINES = lambda k: J(next(p for c in range(N, 118, -1) if (p := LK / f"{k}{'' if c == 119 else f'_{c}'}.json").exists()))   # newest district lines that apply to this Congress
ZIPS, SHAPES = LINES("zip_districts"), LINES("district_shapes"); REDRAWN = set(J(LK / f"redrawn_{N}.json", []))
OLD = {c: dict(zip(("votes", "bills", "rolls", "senate"), (J(BLD / f"old/{c}/{n}.json") for n in ("votes", "bills", "rolls", "senate")))) for c in G.OLD}
AWARDS, AGENCY, WIKI = J(RAW / "awards.json"), J(RAW / "agencies.json", {}), J(RAW / "wikidata.json", {})
Q = SOD["quarters"][-1]; QS = SOD["quarters"]; FY = max(int(k[:4]) for k in AWARDS)
MON = {"1": "Jan–Mar", "2": "Apr–Jun", "3": "Jul–Sep", "4": "Oct–Dec"}
qn = lambda q: f"{MON[q[5]]} {q[:4]}"
qstart = lambda q: dt.date(int(q[:4]), int(q[5]) * 3 - 2, 1)
FLOOR, CAP = 11250, {2024: 53025, 2025: 56425, 2026: 57000}
cap = lambda q: CAP.get(int(q[:4])) or 1.05 * CAP[max(CAP)]   # a new year's limit is not in the report; add it above once known. # full-time quarter pay range seen in the report
CATS = ["Staff pay", "Ads and town hall calls", "Mail and printing", "Rent and utilities", "Travel", "Equipment and technology", "Supplies", "Phones and internet", "Other"]
CAT_TXT = {"Staff pay": "Salaries for everyone who works in the member's Washington and district offices. It does not include the member's own salary, which is paid separately, or the separate House intern allowance.",
 "Ads and town hall calls": "Advertisements about office services and events, telephone town halls, and recorded messages.",
 "Mail and printing": "Postage for official mail (called franked mail), printing, couriers and photos.",
 "Rent and utilities": "District office rent, parking, temporary space, utilities and cleaning. Washington office space is provided by the House and is not in this number.",
 "Travel": "Flights, mileage, car rental, hotels, meals and ride shares for official trips by the member and staff.",
 "Equipment and technology": "Computers, software, websites, constituent-mail systems, repairs and equipment rental.",
 "Supplies": "Office supplies, subscriptions and publications, water, and food and drinks for official meetings.",
 "Phones and internet": "Phone and data service billed through the House for the Washington and district offices.",
 "Other": "Everything else, such as security service, training, insurance, translation and outside contracts."}
STATES = dict(x.split("=") for x in "AL=Alabama|AK=Alaska|AZ=Arizona|AR=Arkansas|CA=California|CO=Colorado|CT=Connecticut|DE=Delaware|DC=District of Columbia|FL=Florida|GA=Georgia|HI=Hawaii|ID=Idaho|IL=Illinois|IN=Indiana|IA=Iowa|KS=Kansas|KY=Kentucky|LA=Louisiana|ME=Maine|MD=Maryland|MA=Massachusetts|MI=Michigan|MN=Minnesota|MS=Mississippi|MO=Missouri|MT=Montana|NE=Nebraska|NV=Nevada|NH=New Hampshire|NJ=New Jersey|NM=New Mexico|NY=New York|NC=North Carolina|ND=North Dakota|OH=Ohio|OK=Oklahoma|OR=Oregon|PA=Pennsylvania|RI=Rhode Island|SC=South Carolina|SD=South Dakota|TN=Tennessee|TX=Texas|UT=Utah|VT=Vermont|VA=Virginia|WA=Washington|WV=West Virginia|WI=Wisconsin|WY=Wyoming|AS=American Samoa|GU=Guam|MP=Northern Mariana Islands|PR=Puerto Rico|VI=U.S. Virgin Islands".split("|"))
DELEG = {"DC", "AS", "GU", "MP", "PR", "VI"}
e = lambda s: html.escape(str(s), quote=True)
def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")
def usd(x): return ("-" if x < -.5 else "") + f"${abs(x):,.0f}"
def big(x):
    a = abs(x); s = "-" if x < 0 else ""
    return f"{s}${a/1e9:.1f} billion" if a >= 1e9 else f"{s}${a/1e6:.1f} million" if a >= 1e6 else usd(x)
def ordn(n): return f"{n}{'th' if 10 <= n % 100 <= 20 else {1:'st',2:'nd',3:'rd'}.get(n % 10, 'th')}"
pc = lambda x: f"{x:.1f}%"
D = dt.date.fromisoformat
day = lambda d: f"{d:%B} {d.day}, {d.year}"
SMALL = {"LLC", "PAC", "(PAC)", "LLP", "LP", "PC", "PA", "PLLC", "GSA", "USA", "UPS", "AT&T", "AEJ", "CDW", "II", "III", "GWC", "CVP", "DC", "NY", "WSJ"}
def vname(s):
    if s != s.upper(): return s
    return " ".join(w if w in SMALL or re.search(r"\d", w) else w.lower() if i and w in ("OF", "AND", "THE", "FOR", "IN") or ".COM" in w and i else w.capitalize() for i, w in enumerate(s.split()))

# ---------- members
PAY = [(D(r["effective"]), float(r["member"]), float(r["speaker"] or 0), float(r["leader"] or 0), float(r["senator"])) for r in csv.DictReader(open(LK / "member_pay_history.csv"))]
OCC = [(re.compile(r["pattern"], re.I), r["group"]) for r in csv.DictReader(open(LK / "occupations.csv"))]
def role_on(m, d):
    for r in m.get("leadership_roles", []):
        if D(r["start"]) <= d < D(r.get("end", "2999-01-01")):
            if r["title"] == "Speaker of the House": return 2
            if r["title"] in ("House Majority Leader", "House Minority Leader", "Senate Majority Leader", "Senate Minority Leader", "President Pro Tempore of the Senate"): return 3
    return 1
def rate(m, d, typ=None):
    r = [p for p in PAY if p[0] <= d][-1]
    return r[role_on(m, d)] or r[4 if (typ or m["terms"][-1]["type"]) == "sen" else 1]
def lifetime(m):
    tot = 0.0; days = 0
    for t in m["terms"]:
        a, b = D(t["start"]), min(D(t["end"]), TODAY)
        cuts = sorted({a, b} | {p[0] for p in PAY if a < p[0] < b} | {D(r[k]) for r in m.get("leadership_roles", []) for k in ("start", "end") if r.get(k) and a < D(r[k]) < b})
        for x, y in zip(cuts, cuts[1:]): tot += rate(m, x, t["type"]) * (y - x).days / 365.25; days += (y - x).days
    return tot, days / 365.25
M, SENS, FORMER = [], [], []
LEFT = [m for m in json.loads((RAW / "legislators-historical.json").read_text()) if m["terms"][-1]["end"] >= G.SINCE and m["terms"][-1]["type"] in ("rep", "sen")]
QEND = lambda q: qstart(q).replace(month=int(q[5]) * 3, day=28)
SSP = J(LK / "senate_spend.json"); H = max(h for m in SSP.values() for h in m["half"]); HP = f"{int(H[:4])-1}{H[4:]}"; HS = sorted({h for m in SSP.values() for h in m["half"]})
hn = lambda h: f"Oct {int(h[:4])-1}–Mar {h[:4]}" if h[5] == "1" else f"Apr–Sep {h[:4]}"
hstart = lambda h: dt.date(int(h[:4]) - 1, 10, 1) if h[5] == "1" else dt.date(int(h[:4]), 4, 1)
for m in json.loads((RAW / "legislators-current.json").read_text()) + LEFT:
    t = m["terms"][-1]
    sen = t["type"] == "sen"
    b, n = m["id"]["bioguide"], m["name"]; s, d = t["state"], t.get("district", 0)
    name = n.get("official_full") or f"{n['first']} {n['last']}"
    house = [x for x in m["terms"] if x["type"] == t["type"]]; start = D(house[-1]["start"])
    for x in reversed(house[:-1]):
        if (start - D(x["end"])).days < 60: start = D(x["start"])
        else: break
    born = D(m["bio"]["birthday"]); life, yrs = lifetime(m)
    dist = f"{s}-SEN" if sen else f"{s}-{d:02d}"
    x = dict(b=b, m=m, name=name, last=n["last"], state=s, d=d, dist=dist, party=t["party"], start=start, first=D(m["terms"][0]["start"]), born=born,
        age=TODAY.year - born.year - ((TODAY.month, TODAY.day) < (born.month, born.day)), life=life, yrs=yrs, sen=sen, ends=D(t["end"]), slug=slug(f"{name}-{s}-senate" if sen else f"{name}-{s}{d:02d}"),
        seat="Senator" if sen else ("Delegate" if s != "PR" else "Resident Commissioner") if s in DELEG else "Representative",
        where=STATES[s] if s in DELEG or sen else f"{STATES[s]}, {'at-large district' if not d else ordn(d) + ' district'}", sod={} if sen else SOD["members"].get(b, {}), photo=(RAW / f"photos/{b}.jpg").exists())
    x["code"] = f"{s.lower()}-sen-{slug(n['last'])}" if sen else f"{s.lower()}{d:02d}"   # the card's short proof link, /c/CODE/
    if m in LEFT: x["code"] += f"-{slug(n['last'])}-former" if not sen else "-former"
    x["url"] = f"/{'senator' if sen else 'member'}/{x['slug']}/"; x["q"] = x["sod"].get(Q); x["full"] = bool(x["q"]) and start <= qstart(Q) + dt.timedelta(3)
    jobs = [j for j in WIKI.get(b, {}).get("job", []) if not re.search("politician|legislator|member of|statesperson|representative|candidate", j, re.I)]
    x["jobs"] = jobs; x["groups"] = sorted({g for j in jobs for p, g in OCC if p.search(j)})
    x["left"] = D(t["end"]) if m in LEFT else None
    x["ss"] = SSP.get(b, {}) if sen else {}; x["sh"] = x["ss"].get("half", {}).get(H)
    if x["sh"] and not x["sh"]["total"]: x["sh"] = None   # the report still prints an old, empty office for a senator who left and came back
    if x["left"]:
        x["jobs"], x["groups"] = jobs, []; x["qq"] = max((q for q in x["sod"] if start <= qstart(q) + dt.timedelta(3) and x["left"] >= QEND(q)), default=None); x["q"] = x["sod"].get(x["qq"]); x["full"] = bool(x["q"])
        FORMER.append(x); continue
    (SENS if sen else M).append(x)
M.sort(key=lambda x: (x["last"], x["name"]))
SENS.sort(key=lambda x: (x["last"], x["name"])); FORMER.sort(key=lambda x: (x["last"], x["name"]))
if not 95 <= len(SENS) <= 100: raise SystemExit("CHECK FAILED: senators")
BY = {x["dist"]: x for x in M}; FULL = [x for x in M if x["full"]]
if not 425 <= len(M) <= 445: raise SystemExit(f"CHECK FAILED: {len(M)} members")
if len({x["slug"] for x in M}) != len(M): raise SystemExit("CHECK FAILED: duplicate slugs")

# ---------- metrics
def good(q, x, g):
    p = x["sod"].get(q, {}).get("titles", {}).get(g, {}).get("pay")
    return p if p and FLOOR - 1 <= p <= cap(q) + 1 else None
avg = {c: st.mean(x["q"]["cats"].get(c, 0) for x in FULL) for c in CATS}
R = {}   # key -> dict(title, rows[(member, value)], fmt, intro, ...)
RANK = defaultdict(dict)
# Every list says whose list it is: House, Senate, or House and Senate.
FULLNAME = {"total-spending": "House office spending", "movers": "House office spending: change from a year ago", "cat:Other": "House other spending", "total-payroll": "House staff pay", "bills-law": "House bills that became law", "age": "House and Senate age", "senate-lifetime-salary": "Senate years served and salary", "lifetime-salary": "House years served and salary"}
CHAMBER = lambda k: "House and Senate" if k == "age" else "Senate" if k.startswith("senate") else "House"
def full_title(k, t):
    if k in FULLNAME: return FULLNAME[k]
    if t.startswith(("House", "Senate")): return t
    return "House " + (t if k.startswith("pay:") else t[0].lower() + t[1:])
def ranking(key, title, vals, fmt, intro, src, hi="Highest", lo="Lowest", group="", col="", cols=()):
    rows = sorted(vals, key=lambda r: (-r[1], r[0]["last"])); pos = {}; last = None
    for i, (x, v) in enumerate(rows, 1):
        if v != last: at = i; last = v
        pos[x["b"]] = at; RANK[key][x["b"]] = (at, len(rows))
    R[key] = dict(topic=title, title=full_title(key, title), rows=rows, pos=pos, fmt=fmt, intro=intro, src=src, hi=hi, lo=lo, group=group, col=col or title, cols=cols)
S_SOD = f"Source: U.S. House Statement of Disbursements, {qn(Q)}."
S_VOTE = f"Source: Office of the Clerk, U.S. House, roll call votes of the {nth(CONGRESS)} Congress through {day(D(VOTES['last']))}."
S_BILL = f"Source: GovInfo bill status files (H.R. and H.J.Res.), {nth(CONGRESS)} Congress, updated {day(D(BILLS['updated']))}."
S_LEG = f"Source: congress-legislators public data, as of {day(TODAY)}."
ranking("total-spending", "Total office spending", [(x, x["q"]["total"]) for x in FULL], usd, f"What each office paid out in {qn(Q)}. Offices far from Washington or in high-rent areas get larger allowances, and one quarter can include older bills.", S_SOD, group="Office spending")
ranking("total-payroll", "Total staff pay", [(x, x["q"]["cats"].get("Staff pay", 0)) for x in FULL], usd, f"Total paid to office staff in {qn(Q)}. The member's own salary is not included.", S_SOD, group="Staff")
ranking("team-size", "Team size", [(x, x["q"]["staff"]) for x in FULL], lambda v: f"{v:.0f}", f"People on the office payroll at any point in {qn(Q)}, including part-time and shared employees and not counting paid interns.", S_SOD, "Largest", "Smallest", "Staff", "People")
ranking("staff-share", "Staff share of spending", [(x, 100 * x["q"]["cats"].get("Staff pay", 0) / x["q"]["total"]) for x in FULL], pc, f"How much of each office's {qn(Q)} spending went to staff pay, rather than travel, rent, mail and the rest.", S_SOD, group="Staff")
ranking("paid-interns", "Paid interns", [(x, x["q"]["interns"]) for x in FULL], lambda v: f"{v:.0f}", f"Number of paid interns listed for each office in {qn(Q)}. The amount paid from the separate House intern allowance is shown beside it.", S_SOD, "Most", "Fewest", "Staff", "Paid interns", (("Intern allowance used", lambda x: x["q"]["intern_allowance"], usd),))
ranking("district-vs-dc", "District staff share", [(x, 100 * x["q"]["in_district"] / (x["q"]["in_district"] + x["q"]["in_dc"])) for x in FULL if x["q"]["in_district"] + x["q"]["in_dc"] >= 5], pc, f"Share of staff with district-type titles in {qn(Q)}, among staff whose title shows it. The House report doesn't list where people work, so this is a guide based on titles: caseworkers, field representatives and district directors count as district, and legislative and policy staff count as Washington.", S_SOD, "Largest district share", "Smallest district share", "Staff", "District share", (("District titles", lambda x: x["q"]["in_district"], str), ("Washington titles", lambda x: x["q"]["in_dc"], str)))
PQ = f"{int(Q[:4])-1}{Q[4:]}"
if PQ in QS:
    ranking("movers", "Change from a year ago", [(x, x["q"]["total"] - x["sod"][PQ]["total"]) for x in FULL if PQ in x["sod"] and x["start"] <= qstart(PQ)], lambda v: ("+" if v > 0 else "") + usd(v), f"Change in total office spending, {qn(PQ)} to {qn(Q)}. Timing of bills can move these numbers a lot.", S_SOD.replace(qn(Q), f"{qn(PQ)} and {qn(Q)}"), "Largest increase", "Largest decrease", "Office spending", "Change")
for c in CATS:
    ranking("cat:" + c, c, [(x, x["q"]["cats"].get(c, 0)) for x in FULL], usd, CAT_TXT[c], S_SOD, group="cat")
TITLES = []
for g in list(dict.fromkeys(r["group"] for r in csv.DictReader(open(LK / "titles.csv")))):
    v = [(x, p) for x in M if x["q"] and (p := good(Q, x, g))]
    if len(v) < 50 or g == "Paid Intern" or not g: continue
    TITLES.append(g)
    def four(x, g=g):
        p = [p for q in QS[-4:] if (p := good(q, x, g))]
        return 4 * st.mean(p) if len(p) > 1 else None
    ranking("pay:" + g, f"{g} pay", v, usd, f"The highest regular full-quarter pay for this title in each office, {qn(Q)}. Offices without a full-quarter {g.lower() if g != 'Communications Director / Press Secretary' else 'person in this role'} are left out. Pay here is only what the member's office paid; some staff are also paid by a committee or another House office.", S_SOD, "Highest paid", "Lowest paid", "title", "Quarter pay", (("Annual rate", lambda x, g=g: 4 * good(Q, x, g), usd), ("4-quarter view, annual rate", four, usd)))
CHIEF = "Chief of Staff"
diff = [(x, 4 * p - rate(x["m"], TODAY)) for x in M if x["q"] and (p := good(Q, x, CHIEF))]
over = [(x, v) for x, v in diff if v > .5]
ranking("chief-vs-member", "Chiefs of staff paid more than the member", over, lambda v: "+" + usd(v), f"In {len(over)} of {len(diff)} offices with a full-quarter chief of staff, the chief's annual rate is higher than the member's salary. Member salaries have stayed at $174,000 since 2009, while House staff pay limits have gone up.", S_SOD + " Annual rate is quarter pay times four. Member pay: Congressional Research Service.", "Largest difference", "Smallest difference", "Staff", "Difference", (("Chief of staff, annual rate", lambda x: 4 * good(Q, x, CHIEF), usd), ("Member salary", lambda x: rate(x["m"], TODAY), usd)))
SV = J(BLD / "senate.json"); S_SV = f"Source: Voteview Congressional Roll-Call Votes Database, {nth(CONGRESS)} Congress through {day(D(SV['last']))}."
def served(x, c=G.R):
    """Was this person in the same chamber during that Congress?"""
    return any(t["type"] == x["m"]["terms"][-1]["type"] and t["start"] < f"{G.y0(c) + 2}-01-03" and t["end"] > f"{G.y0(c)}-01-03" for t in x["m"]["terms"])
V = {**VOTES["members"], **SV["members"]}; NV = {"H": min(50, sum(VOTES["count"].values()) // 2), "S": min(50, len(SV["rolls"]) // 2)}; enough = lambda x: V.get(x["b"], {}).get("held", 0) >= NV["S" if x["sen"] else "H"]; voters = [x for x in M if x["state"] not in DELEG and enough(x)]
MISS = "Members can miss votes for illness, family events, or campaigning; the record doesn't give reasons."
ranking("missed-votes", "Missed votes", [(x, 100 * V[x["b"]]["missed"] / V[x["b"]]["held"]) for x in voters], pc, "Share of roll calls where the member is recorded as Not Voting, counting only votes held while they were in office. " + MISS, S_VOTE, "Most missed", "Fewest missed", "Votes and bills", "Share missed", (("Missed", lambda x: V[x["b"]]["missed"], lambda v: f"{v:,.0f}"), ("Votes held", lambda x: V[x["b"]]["held"], lambda v: f"{v:,.0f}")))
for P in ("Democrat", "Republican"):
    nm = {"Democrat": "Democrats", "Republican": "Republicans"}[P]
    ranking("party-votes-" + nm.lower(), f"Votes with party: {nm}", [(x, 100 * V[x["b"]]["pl_with"] / V[x["b"]]["pl"]) for x in voters if x["party"] == P and V[x["b"]]["pl"]], pc, "Share of party-line votes where the member voted with their own party's majority. A party-line vote is one where most Democrats voted one way and most Republicans the other. Not Voting and Present are left out.", S_VOTE, "Most often voted with their party", "Most often voted against their own party", "Votes and bills", "With party", (("Votes counted", lambda x: V[x["b"]]["pl"], lambda v: f"{v:,.0f}"),))
BL = {x["b"]: BILLS["members"][x["b"]] if served(x) else dict(sponsored=None, passed=None, law=None, cosponsored=None, laws=[]) for x in M + SENS + FORMER}; BCTX = "Most bills never get a vote; many ideas pass as part of other bills."
for k, t, i in (("sponsored", "Bills sponsored", f"Bills and joint resolutions each member introduced as lead sponsor {THIS}."), ("law", "Sponsored bills that became law", f"Bills and joint resolutions each member sponsored {THIS} that became law.")):
    ranking("bills-" + k, t, [(x, BL[x["b"]][k]) for x in M if served(x)], lambda v: f"{v:.0f}", f"{i} {BCTX}", S_BILL, "Most", "Fewest", "Votes and bills", "Bills")
sv = [x for x in SENS if enough(x)]
S_SS = f"Source: Report of the Secretary of the Senate, {hn(H)}."
SF = [x for x in SENS if x["sh"] and x["start"] <= hstart(H) + dt.timedelta(5)]
SCATS = ["Staff pay", "Travel", "Rent, phones and utilities", "Supplies", "Contract services", "Equipment", "Printing", "Security", "Other"]
savg = {c: st.mean(x["sh"]["cats"].get(c, 0) for x in SF) for c in SCATS}
SFLOOR, SCAP = 22500, 113425
sgood = lambda x, g, h=None: (lambda p: p if p and SFLOOR <= p <= SCAP + 1 else None)(x["ss"].get("half", {}).get(h or H, {}).get("titles", {}).get(g))
BFY = str(int(H[:4]) - (1 if H[5] == "1" else 0))   # newest finished budget year
SBIG = "Senate budgets are set mostly by state population and distance from Washington, so big states get more."
ranking("senate-total-spending", "Senate office spending", [(x, x["sh"]["total"]) for x in SF], usd, f"What each senator's office paid out in {hn(H)}. {SBIG}", S_SS, group="Senate", col="Spent")
ranking("senate-staff-pay", "Senate staff pay", [(x, x["sh"]["cats"].get("Staff pay", 0)) for x in SF], usd, f"Total paid to each senator's office staff in {hn(H)}. The senator's own salary is not included. {SBIG}", S_SS, group="Senate", col="Staff pay")
ranking("senate-travel", "Senate travel", [(x, x["sh"]["cats"].get("Travel", 0)) for x in SF], usd, f"What each senator's office paid for travel in {hn(H)}. Distance from Washington and the size of the state make a big difference.", S_SS, group="Senate")
ranking("senate-team-size", "Senate team size", [(x, x["sh"]["staff"]) for x in SF], lambda v: f"{v:.0f}", f"People on each senator's office payroll at any point in {hn(H)}, not counting interns. {SBIG}", S_SS, "Largest", "Smallest", "Senate", "People")
SB = [x for x in SENS if BFY in x["ss"].get("budget", {}) and x["start"] <= dt.date(int(BFY) - 1, 10, 5)]
ranking("senate-budget-left", "Senate budget left unspent", [(x, 100 * x["ss"]["budget"][BFY]["left"] / x["ss"]["budget"][BFY]["auth"]) for x in SB], pc, f"Share of each senator's fiscal year {BFY} office budget (October {int(BFY)-1} to September {BFY}) that was unspent as of {SB[0]['ss']['budget'][BFY]['asof']}. Late bills can still lower it. Only senators in office for the whole budget year are ranked.", S_SS, "Largest share left", "Smallest share left", "Senate", "Left", (("Dollars left", lambda x: x["ss"]["budget"][BFY]["left"], usd), ("Budget", lambda x: x["ss"]["budget"][BFY]["auth"], usd)))
STITLES = []
for g in ["Chief of Staff", "State Director", "Legislative Director", "Legislative Assistant", "Legislative Correspondent", "Communications Director / Press Secretary", "Scheduler", "Counsel", "Caseworker / Constituent Services", "Field Representative", "Staff Assistant", "Operations Director"]:
    v = [(x, p) for x in SENS if x["sh"] and (p := sgood(x, g))]
    if len(v) < 50: continue
    STITLES.append(g); ranking("senate-pay-" + slug(g), f"Senate {g} pay", v, usd, f"The highest pay for this title among people who held it for all of {hn(H)}. Pay here is only what the senator's office paid; some staff are also paid by a committee.", S_SS, "Highest paid", "Lowest paid", "Senate staff pay by title", "Six-month pay", (("Annual rate", lambda x, g=g: 2 * sgood(x, g), usd),))
ranking("senate-missed-votes", "Senate missed votes", [(x, 100 * V[x["b"]]["missed"] / V[x["b"]]["held"]) for x in sv], pc, "Share of roll calls where the senator is recorded as not voting, counting only votes held while they were in office. " + MISS, S_SV, "Most missed", "Fewest missed", "Senate", "Share missed", (("Missed", lambda x: V[x["b"]]["missed"], lambda v: f"{v:,.0f}"), ("Votes held", lambda x: V[x["b"]]["held"], lambda v: f"{v:,.0f}")))
for P in ("Democrat", "Republican"):
    ranking(f"senate-party-votes-{P.lower()}s", f"Senate votes with party: {P}s", [(x, 100 * V[x["b"]]["pl_with"] / V[x["b"]]["pl"]) for x in sv if x["party"] == P and V[x["b"]]["pl"]], pc, "Share of party-line votes where the senator voted with their own party's majority. A party-line vote is one where most Democrats voted one way and most Republicans the other. Votes not cast and Present are left out.", S_SV, "Most often voted with their party", "Most often voted against their own party", "Senate", "With party", (("Votes counted", lambda x: V[x["b"]]["pl"], lambda v: f"{v:,.0f}"),))
S_SB = S_BILL.replace("H.R. and H.J.Res.", "S. and S.J.Res.")
for k, t, i in (("sponsored", "Senate bills sponsored", f"Bills and joint resolutions each senator introduced as lead sponsor {THIS}."), ("law", "Senate bills that became law", f"Bills and joint resolutions each senator sponsored {THIS} that became law.")):
    ranking("senate-bills-" + k, t, [(x, BL[x["b"]][k]) for x in SENS if served(x)], lambda v: f"{v:.0f}", f"{i} {BCTX}", S_SB, "Most", "Fewest", "Senate", "Bills")
ranking("senate-age", "Senate age", [(x, x["age"]) for x in SENS], lambda v: f"{v:.0f}", f"Ages of current senators on {day(TODAY)}.", S_LEG, "Oldest", "Youngest", "Members", "Age")
ranking("senate-lifetime-salary", "Senators: years served and salary", [(x, x["life"]) for x in SENS], usd, "Estimated total salary from Congress, House and Senate, for every day served at the pay rate in effect. Estimate, salary only: benefits, pensions and outside income are not included. Leadership pay is counted from 2009 on.", S_LEG + " Pay rates: Congressional Research Service report 97-1011.", "Longest serving", "Newest", "Members", "Estimated salary", (("Years served", lambda x: x["yrs"], lambda v: f"{v:.1f}"),))
ranking("lifetime-salary", "House members: years served and salary", [(x, x["life"]) for x in M], usd, "Estimated total salary from Congress, House and Senate, for every day served at the pay rate in effect. Estimate, salary only: benefits, pensions and outside income are not included. Leadership pay is counted from 2009 on.", S_LEG + " Pay rates: Congressional Research Service report 97-1011.", "Longest serving", "Newest", "Members", "Estimated salary", (("Years served", lambda x: x["yrs"], lambda v: f"{v:.1f}"),))
AGES = M + SENS   # the whole Congress; the House-only and Senate-only lists sit beside it
ranking("age", "Age: House and Senate", [(x, x["age"]) for x in AGES], lambda v: f"{v:.0f}", f"Ages of everyone now serving in Congress on {day(TODAY)}: {len(M)} House members and {len(SENS)} senators. The average is {st.mean(x['age'] for x in AGES):.1f} and the median is {st.median(x['age'] for x in AGES):.0f}.", S_LEG, "Oldest", "Youngest", "Members", "Age")
ranking("house-age", "House age", [(x, x["age"]) for x in M], lambda v: f"{v:.0f}", f"Ages of current House members on {day(TODAY)}. The average is {st.mean(x['age'] for x in M):.1f} and the median is {st.median(x['age'] for x in M):.0f}.", S_LEG, "Oldest", "Youngest", "Members", "Age")
S_RAISED = f"Source: Federal Election Commission candidate summary file, {G.CSPAN} election cycle."
T_RAISED = f"Money raised by each {{}} own campaign in the {G.CSPAN} election cycle. This is private campaign money, not taxpayer money, and it is separate from office spending. Senators run every six years, so totals are usually higher for those who were on the ballot in {G.CYCLE}."
for k, L_, w in (("raised", M, "House member's"), ("senate-raised", SENS, "senator's")):
    ranking(k, "Senate campaign money raised" if L_ is SENS else "Campaign money raised", [(x, FEC[x["b"]]["raised"]) for x in L_ if x["b"] in FEC], usd, T_RAISED.format(w) if L_ is SENS else T_RAISED.format(w).split(" Senators run")[0] + " Some House members ran for another office, such as the Senate, and those campaigns usually raise more.", S_RAISED, "Most raised", "Least raised", "Campaign", "Raised")
# More campaign lists (plan v30). Same wording for both chambers and both parties; shares are of all money the campaign raised.
S_SMALL = f"Source: Federal Election Commission candidate summary and committee summary files, {G.CSPAN} election cycle."
CAMP_LABEL = "Campaign money (private funds, not taxpayer money)"
CNOTE = "This is private campaign money, not taxpayer money, and it is separate from office spending."
fget = lambda k: lambda x: FEC[x["b"]][k]
for L_, px, w in ((M, "", "House member's"), (SENS, "senate-", "senator's")):
    F_ = [x for x in L_ if FEC.get(x["b"], {}).get("raised", 0) > 0]; T_ = "Senate " if px else ""; six = f" Senators run every six years, so totals are usually higher for those who were on the ballot in {G.CYCLE}." if px else ""
    ranking(px + "cash", f"{T_}{'c' if px else 'C'}ampaign cash on hand", [(x, FEC[x["b"]]["cash"]) for x in F_], usd, f"Cash each {w} own campaign had on hand at the end of its newest report in the {G.CSPAN} election cycle. It can include money left over from earlier cycles. {CNOTE}{six}", S_RAISED, "Most cash on hand", "Least cash on hand", "Campaign", "Cash on hand", (("Raised", fget("raised"), usd), ("Spent", fget("spent"), usd)))
    ranking(px + "pac-share", f"{T_}{'s' if px else 'S'}hare of campaign money from PACs", [(x, 100 * FEC[x["b"]]["pac"] / FEC[x["b"]]["raised"]) for x in F_], pc, f"Share of the money each {w} own campaign raised in the {G.CSPAN} election cycle that came from PACs and other political committees. Party committees are counted apart and are not in this share. {CNOTE}", S_RAISED, "Largest share from PACs", "Smallest share from PACs", "Campaign", "From PACs, share", (("From PACs", fget("pac"), usd), ("Raised", fget("raised"), usd)))
    SM_ = [x for x in F_ if "unitem" in FEC[x["b"]]]
    if len(SM_) >= 50: ranking(px + "small-donor-share", f"{T_}{'s' if px else 'S'}hare of campaign money from small donations", [(x, 100 * FEC[x["b"]]["unitem"] / FEC[x["b"]]["raised"]) for x in SM_], pc, f"Share of the money each {w} own campaign raised in the {G.CSPAN} election cycle that came from people who gave $200 or less in total. Campaigns report these donations as one sum with no names attached; the FEC calls them unitemized. {len(F_) - len(SM_) or 'No'} campaign{'' if len(F_) - len(SM_) == 1 else 's'} whose small and larger donation totals do not add up to the individual total in the FEC candidate file {'is' if len(F_) - len(SM_) == 1 else 'are'} left out. {CNOTE}", S_SMALL, "Largest share from small donations", "Smallest share from small donations", "Campaign", "Small donations, share", (("Small donations", fget("unitem"), usd), ("Raised", fget("raised"), usd)))
    ranking(px + "own-money", f"{T_}{'c' if px else 'C'}ampaign money from the candidate", [(x, FEC[x["b"]]["self"]) for x in F_], usd, f"Money each {'senator' if px else 'House member'} gave or lent to their own campaign in the {G.CSPAN} election cycle: the candidate's own contributions plus loans from the candidate. {CNOTE}", S_RAISED, "Most from the candidate", "Least from the candidate", "Campaign", "From the candidate", (("Raised", fget("raised"), usd),))
CAMP = [k for k, r in R.items() if r["group"] == "Campaign"]   # these lists live under /campaign-money/
rurl = lambda k: f"/category/{slug(k[4:])}/" if k.startswith("cat:") else f"/rankings/pay/{slug(k[4:])}/" if k.startswith("pay:") else f"/campaign-money/{k}/" if k in CAMP else f"/rankings/{k}/"

# ---------- data drop timers (scripts/schedule.py): build-time text is right as of the build day; src/app.js counts down
import schedule as SCHED
SCH = SCHED.build(); TIMER = {t["id"]: t for t in SCH["sources"]}
(BLD / "schedule.json").write_text(json.dumps(SCH, indent=1, ensure_ascii=False) + "\n")
def _at(v, end=False):   # every time in the page is a full Eastern time, so browsers read it the same way
    return v if "T" in v else (dt.datetime.combine(D(v), dt.time(23, 59) if end else dt.time(0), SCHED.ET)).isoformat(timespec="minutes")
def timer(id):
    t = TIMER[id]; a = {"cd": id, "k": t["kind"], "at": _at(t["next_expected"]), "lead": t["lead"]}
    if t.get("window_end"): a.update(end=_at(t["window_end"], True), open=t["open_text"], late=t["late_text"])
    if t.get("after"): a["after"] = t["after"]
    if t.get("step"): a["step"] = t["step"]
    if t.get("news_until"): a.update(news=t["news_until"], nt=t["window_text"].rstrip("."))
    return '<span class="tmr" ' + " ".join(f'data-{k}="{e(v)}"' for k, v in a.items()) + f'>{e(t["window_text"])}</span>'
updated = lambda id: f'Last updated {sdate(TIMER[id]["last_updated"])}'
rtimer = lambda src: tline("house-spending") if "House Statement of Disbursements" in src else tline("votes") if src.startswith(("Source: Office of the Clerk", "Source: Voteview", "Source: GovInfo")) else tline("fec") if "Federal Election Commission" in src else tline("new-congress") if src.startswith("Source: congress-legislators") else ""
tline = lambda id: f'<p class="src cdl">{timer(id)} <span class="cdu">{updated(id)}</span></p>'

# ---------- html
PAGES = []; TAPE = ""
GID = os.environ.get("GTM_ID", ""); INKEY = os.environ.get("INDEXNOW_KEY", "")
# Google tag. Owner switch (see CLAUDE.md "Owner switch (GA4)"): this inline check runs before gtm.js is added.
# ?owner-gradi-7429 saves localStorage owner-gradi-7429=1 and the tag is never loaded on that device; =off removes it.
# The tag loads only on memberspending.com (and www), unless localStorage ga-local is set (browser tests).
OWNER_KEY = "owner-gradi-7429"
GA = ('<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag("js",new Date());'
      '(function(){var k="%s",o=null,t=null;try{var m=new URLSearchParams(location.search).get(k);if(m!==null){if(m==="off")localStorage.removeItem(k);else localStorage.setItem(k,"1")}o=localStorage.getItem(k);t=localStorage.getItem("ga-local")}catch(e){}'
      'if(o)return;if(!/(^|\\.)memberspending\\.com$/.test(location.hostname)&&!t)return;'
      'var s=document.createElement("script");s.async=true;s.src="https://www.googletagmanager.com/gtm.js?id=%s";document.head.appendChild(s)})()</script>' % (OWNER_KEY, GID)) if GID else ""   # only in the published copy: scripts/publish.sh sets GTM_ID
# Google Alerts and its share buttons add tracking with "&" instead of "?" (/member/x/&ss=tw&...), so GitHub answers 404.
# On the 404 page only: send such an address to the page before "/&", and never load the tag for it (the tail can hold an email).
FIX404 = '<script>(function(){var p=location.pathname,i=p.indexOf("/&");if(i>-1)location.replace(p.slice(0,i+1)+location.hash)})()</script>'
# The version is the moment the site was built, so it changes by itself every time.
from zoneinfo import ZoneInfo
BUILT = dt.datetime.now(ZoneInfo("America/New_York"))
STAMP = f"{BUILT:%y%m%d%H%M}"; VER = f"{BUILT:%y}.{BUILT.month}.{BUILT.day}"; VLINE = f'Version {VER} · built {BUILT:%B} {BUILT.day}, {BUILT.year}, {BUILT.hour % 12 or 12}:{BUILT:%M} {"a.m." if BUILT.hour < 12 else "p.m."} Eastern'
# picture and short line for each menu tile on small screens; hidden on wide ones
MENU = {"/": ("M4 16l5-5 4 3 7-7", "The scoreboard"), "/members/": ("M4 11l8-6 8 6v8H4z", f"{len(M)} members"), "/senators/": ("M4 19h16M6 19v-8M10 19v-8M14 19v-8M18 19v-8M4 11h16M6 8a6 4 0 0 1 12 0M12 4V2", f"{len(SENS)} senators"), "/votes/": ("M5 12l5 5 9-10", "Every roll call"), "/state/": ("M4 5h16v14H4zM4 10h16M10 5v14", "Map and members"), "/category/": ("M12 4v8h8A8 8 0 1 1 12 4zM16 4.5A8 8 0 0 1 19.5 8H16z", "Travel, mail, rent"), "/rankings/": ("M5 19v-7M10 19V6M15 19v-9M20 19H4", "Age, votes, pay"), "/how-it-works/": ("M5 4h14v16H5zM9 9h6M9 13h6M9 17h3", "Sources and method")}
NAV = [("/", "Overview"), ("/members/", "House"), ("/senators/", "Senate"), ("/votes/", "Votes"), ("/state/", "States"), ("/category/", "Categories"), ("/rankings/", "Rankings"), ("/how-it-works/", "How it works")]
SECTION = [("/member", "/members/"), ("/former", "/members/"), ("/senator", "/senators/"), ("/votes", "/votes/"), ("/state", "/state/"), ("/district", "/state/"), ("/category", "/category/"), ("/rankings", "/rankings/"), ("/campaign", "/rankings/"), ("/before", "/rankings/"), ("/how", "/how-it-works/"), ("/about", "/how-it-works/"), ("/corrections", "/how-it-works/")]
BAR5 = [("/", "Home", "M4 16l5-5 4 3 7-7"), ("/members/", "House", "M4 11l8-6 8 6v8H4z"), ("/votes/", "Votes", "M5 12l5 5 9-10"), ("/state/", "States", "M4 5h16v14H4zM4 10h16M10 5v14"), ("/rankings/", "Rank", "M5 19v-7M10 19V6M15 19v-9M20 19H4")]
MARK = '<rect width="32" height="32" rx="6" fill="#fff"/><path d="M6 22l6-7 5 4 8-9" fill="none" stroke="#c8102e" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/><circle cx="25" cy="9.5" r="3.2" fill="#1d4ed8"/>'
LOGO = f'<svg viewBox="0 0 32 32" aria-hidden="true">{MARK}</svg>'
import looks
THEME = '<div class="thm" id="thm"><button type="button" aria-expanded="false" aria-controls="thp" aria-label="Theme"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M12 4v16"/><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor"/></svg><span>Theme</span></button><div class="thp" id="thp" role="group" aria-label="Choose a design" hidden>' + looks.picker(e) + "</div></div>"
def page(path, title, desc, body, img=None, index=True, tint="", look=""):
    global TAPE
    TAPE = TAPE or tape()
    on = next((u for pre, u in SECTION if path.startswith(pre)), "/" if path == "/" or look else "")
    f = OUT / path.strip("/") / "index.html" if not path.endswith(".html") else OUT / path.strip("/")
    f.parent.mkdir(parents=True, exist_ok=True)
    if index: PAGES.append(path)
    f.write_text(f"""<!DOCTYPE html>
<html lang="en"{f' data-theme="{look}"' if look else ""}><head>{FIX404 + GA.replace("if(o)return;", "if(o||location.pathname.indexOf(\"/&\")>-1)return;") if path == "/404.html" else GA}<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{URL}{"/" if look else path}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:type" content="website"><meta property="og:url" content="{URL}{path}">{f'<meta property="og:image" content="{URL}{img}">' if img else ''}{'<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">' if img and img.startswith("/cards/") else ''}{f'<meta name="twitter:image" content="{URL}{img}">' if img else ''}
<link rel="icon" href="/favicon.ico" sizes="any"><link rel="icon" type="image/png" sizes="32x32" href="/favicon-32x32.png"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="manifest" href="/manifest.json"><meta name="theme-color" content="#070c1f"><script>document.documentElement.className="deal spin";try{{var t=localStorage.getItem("theme");if(/^({"|".join(looks.KEYS)})$/.test(t)){{{'location.replace("/look/"+t+"/"+location.search+location.hash)' if path == "/" else "" if look else 'document.documentElement.dataset.theme=t'}}}}}catch(e){{}}</script><link rel="stylesheet" href="/style.css?v={STAMP}"><link rel="stylesheet" href="/looks.css?v={STAMP}"><script src="/app.js?v={STAMP}" defer></script></head><body>
{TAPE}<header class="top"><div class="wrap"><a class="logo" href="/"><img src="/logo-dome.png" width="32" height="40" alt=""><span>M<i class="e1">e</i>mb<i class="e2">e</i>r<b>Spending</b></span></a><nav id="nav" aria-label="Main">{"".join(f'<a href="{u}"{" aria-current=page" if on == u else ""}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="{MENU[u][0]}"/></svg><span>{n}</span><small>{MENU[u][1]}</small></a>' for u, n in NAV)}</nav><form class="find" id="findform" role="search" action="/"><input id="find" name="q" type="search" placeholder="Name, ZIP or list" aria-label="Search by name, ZIP code or list, such as age or travel" autocomplete="off" spellcheck="false" aria-controls="hits"><button class="fgo">Find</button><ul class="hits" id="hits" aria-live="polite"></ul></form>{THEME}<button type="button" class="ib" id="mfind" aria-label="Search" aria-expanded="false"><svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6"/><path d="M16 16l4 4"/></svg></button><button type="button" class="ib" id="menu" aria-label="Menu" aria-expanded="false" aria-controls="nav"><svg viewBox="0 0 24 24"><path d="M5 7h14M5 12h14M5 17h14"/></svg></button></div></header>
<main class="wrap{" " + tint if tint else ""}">{body}</main>
<footer><div class="wrap"><div><p><b>▲ and ▼ show change from the same period a year earlier. Up or down is not good or bad.</b> This is not a stock market and nothing here is for sale. Not affiliated with the U.S. House, the U.S. Senate, the FEC or USAspending.gov.</p><p>Data: U.S. House Statement of Disbursements, Office of the Clerk, Secretary of the Senate, GovInfo, Voteview, USAspending.gov, Federal Election Commission, U.S. Census Bureau, Wikidata. Newest House office spending: {qn(QS[-1])}.</p></div><nav aria-label="Footer">{"".join(f'<a href="{u}">{n}</a>' for u, n in NAV[1:])}<a href="{NAV[-1][0]}#sources">All sources</a><a href="/about/">About</a><a href="/how-we-count/">How we count</a><a href="/corrections/">Corrections</a><a href="/updates/">Data updates</a>{'<a href="/white-house/">White House pay</a>' if WH else ''}{'<a href="/trips/">Privately paid trips</a>' if globals().get('TRJ') else ''}<a class="mailus" href="mailto:hello@memberspending.com?subject=MemberSpending">Contact us</a><a class="mailus" href="mailto:hello@memberspending.com" translate="no">hello@memberspending.com</a></nav><p class="by">Built by <b>Artivicolab</b> <span>{VLINE}</span></p></div><div class="ver" style="--n:{len(VER) + 1}" aria-hidden="true">V{VER}</div></footer>
<nav class="bar5" aria-label="Quick links">{"".join(f'<a href="{u}"{" aria-current=page" if on == u else ""}><svg viewBox="0 0 24 24"><path d="{d}"/></svg>{n}</a>' for u, n, d in BAR5)}</nav></body></html>""", encoding="utf8")
mini = lambda x: face(x).replace('class="face', 'class="face xs')
link = lambda x: f'<a href="{x["url"]}">{e(x["name"])}</a>'
pc_ = lambda x: "p" + (x["party"][0] if x["party"][0] in "DR" else "I")
tc = lambda x: "t" + pc_(x)[1]   # party color for everything drawn for one member
badge = lambda x: f'<span class="pt {pc_(x)}">{x["party"][0]}</span>'
def face(x, big=False):
    c = "face lg" if big else "face"
    return f'<img class="{c}" src="/photos/{"m" if big else "s"}/{x["b"]}.webp" alt="" loading="lazy" width="40" height="40">' if x["photo"] else f'<span class="{c} none {pc_(x)}" aria-hidden="true">{x["m"]["name"]["first"][0]}{x["last"][0]}</span>'
def photo(b):
    """Original for link previews, plus small WebP copies (made once, kept in data/build/thumbs) so pages stay light."""
    from PIL import Image, ImageOps
    src = RAW / f"photos/{b}.jpg"; shutil.copy(src, OUT / f"photos/{b}.jpg")
    for k, w, h in (("s", 88, 100), ("m", 300, 366)):
        t = BLD / f"thumbs/{k}/{b}.webp"; o = OUT / f"photos/{k}/{b}.webp"; t.parent.mkdir(parents=True, exist_ok=True); o.parent.mkdir(parents=True, exist_ok=True)
        if not t.exists() or t.stat().st_mtime < src.stat().st_mtime:
            im = Image.open(src).convert("RGB"); sz = (w, h) if im.width >= w else (im.width, round(im.width * h / w))
            ImageOps.fit(im, sz, Image.LANCZOS, centering=(.5, .15)).save(t, "WEBP", quality=78, method=6)
        shutil.copy(t, o)
def chg_of(x, c=None):
    """Change from the same quarter last year, when the office was open for both full quarters."""
    if not (x["full"] and PQ in x["sod"] and x["start"] <= qstart(PQ)): return None
    f = (lambda q: x["sod"][q]["total"]) if c is None else (lambda q: x["sod"][q]["cats"].get(c, 0))
    a, b = f(PQ), f(Q); return (b - a, 100 * (b - a) / a) if a > 100 else None
def chip(c, money=False):
    if c is None: return '<span class="flat">n/a</span>'
    d, p = c; k = "up" if p >= .05 else "down" if p <= -.05 else "flat"; a = {"up": "▲", "down": "▼", "flat": "="}[k]
    return f'<span class="{k}">{a} {f"{usd(abs(d))} ({abs(p):,.1f}%)" if money else f"{abs(p):,.1f}%"}</span>'
def spark(v, w=84, h=24, c=None):
    v = [a for a in v if a is not None]
    if len(v) < 2: return ""
    lo, hi = min(v), max(v); k = (hi - lo) or 1
    return f'<svg class="sp {"flat" if c is None else "up" if c[1] >= 0 else "down"}" viewBox="0 0 {w} {h}" aria-hidden="true"><polyline points="' + " ".join(f"{2+i*(w-4)/(len(v)-1):.0f},{h-2-(h-4)*(a-lo)/k:.0f}" for i, a in enumerate(v)) + '"/></svg>'
hist = lambda x: [x["sod"][q]["total"] for q in QS if q in x["sod"]]
def tape():
    L = [x for x in FULL if chg_of(x)]; L.sort(key=lambda x: chg_of(x)[1]); L = [x for p in zip(L[::-1][:16], L[:16]) for x in p]
    one = "".join(f'<a class="{tc(x)}" href="{x["url"]}" TAB>{mini(x)}<b>{x["dist"]}</b> {e(x["last"])} <span>{usd(x["q"]["total"])}</span> {chip(chg_of(x))}</a>' for x in L)
    return f'<div class="tape" data-n="{len(TAPES) + 1}" aria-label="Members in the news bar, a different ranking every hour"><a class="tl" href="/rankings/movers/" title="{qn(Q)} compared with {qn(PQ)}"><strong>Biggest changes</strong><span>House office spending vs. a year ago</span></a><div class="run"><div>{one.replace(" TAB", "")}</div><div aria-hidden="true">{one.replace("TAB", "tabindex=-1")}</div></div><button type="button" id="pause" aria-pressed="false">Pause</button></div>'
# The bar at the top shows a different ranking every hour. Number 0 is the biggest changes, already in the page; the rest are one small file each.
HO, SE = f"House · {qn(Q)}", f"Senate · {hn(H)}"; HV, SV_ = f"House · {nth(CONGRESS)} Congress", f"Senate · {nth(CONGRESS)} Congress"
TAPES = [("total-spending", "Highest office spending", HO), ("senate-missed-votes", "Most votes missed", SV_), ("cat:Travel", "Most spent on travel", HO), ("senate-total-spending", "Highest office spending", SE), ("bills-sponsored", "Most bills sponsored", HV), ("cat:Mail and printing", "Most spent on mail", HO),
    ("senate-team-size", "Most people on staff", SE), ("missed-votes", "Most votes missed", HV), ("total-payroll", "Highest staff pay", HO), ("senate-bills-sponsored", "Most bills sponsored", SV_), ("cat:Ads and town hall calls", "Most spent on ads and calls", HO), ("senate-staff-pay", "Highest staff pay", SE), ("team-size", "Most people on staff", HO)]
def tapes():
    (OUT / "data/tape").mkdir()
    for i, (k, t, s) in enumerate(TAPES, 1):
        r = R[k]; h = "".join(f'<a class="{tc(x)}" href="{x["url"]}"><small>{r["pos"][x["b"]]}</small>{mini(x)}<b>{x["dist"]}</b> {e(x["last"])} <span>{r["fmt"](v)}</span></a>' for x, v in r["rows"][:25])
        (OUT / f"data/tape/{i}.json").write_text(json.dumps(dict(t=t, s=s, u=rurl(k), h=h), separators=(",", ":"), ensure_ascii=False))
def leader(L, fmt, pos=None, top=None, both=False):
    """Leaderboard rows. pos gives ranks (ties share one); top is the value a full bar stands for."""
    bar = lambda v: f'<i class="lb"><i style="width:{max(0, min(100, 100*v/top)):.0f}%"></i></i>' if top else ""
    return '<ol class="lead">' + "".join(f'<li class="{tc(x)}"><a href="{x["url"]}">{f'<span class="rk">{pos[x["b"]]}</span>' if pos else ""}{face(x)}<span class="nm"><span class="n1">{e(x["name"])}</span><small>{("Senate · " if x["sen"] else "House · ") if both else ""}{x["party"]}, <span class="nw">{x["dist"]}</span></small>{bar(v)}</span><b class="num">{fmt(v)}</b></a></li>' for x, v in L) + "</ol>"
mcell = lambda x: f'<td><span class="cellm">{face(x)}{link(x)}</span></td><td class="hide-s">{x["party"]}</td><td>{x["dist"]}</td>'
MH = '<th>Member</th><th class="hide-s">Party</th><th>District</th>'
def table(head, rows, id=None, sort=True):
    return f'<div class="scroll"><table{" class=sort" if sort else ""}{f" id={id}" if id else ""}><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
def cell(v, fmt): return f'<td class="n" data-v="{v}">{fmt(v)}</td>' if v is not None else '<td class="n" data-v="">not shown</td>'
AGELINKS = '<p><a href="/rankings/age/">House and Senate together</a> · <a href="/rankings/house-age/">House only</a> · <a href="/rankings/senate-age/">Senate only</a></p>'
def rank_page(key):
    r = R[key]; rows = r["rows"]; vals = [v for _, v in rows]
    row = lambda x, v: f'<tr><td class="n" style="text-align:left">{r["pos"][x["b"]]}</td>{mcell(x)}{f"<td>{"Senate" if x["sen"] else "House"}</td>" if key == "age" else ""}{cell(v, r["fmt"])}{"".join(cell(f(x), g) for _, f, g in r["cols"])}</tr>'
    short = lambda L: leader(L, r["fmt"], r["pos"], max(vals), key == "age")
    camp = key in CAMP
    crumb = '<a href="/category/">Categories</a>' if key.startswith("cat:") else '<a href="/rankings/">Rankings</a> · <a href="/campaign-money/">Campaign money</a>' if camp else '<a href="/rankings/">Rankings</a>'
    stats = "" if key in ("chief-vs-member",) else f'<div class="facts"><div><div class="mid">{r["fmt"](st.mean(vals)) if r["fmt"](1.4) != "1" else f"{st.mean(vals):.1f}"}</div><div class="k">House average</div></div><div><div class="mid">{r["fmt"](st.median(vals))}</div><div class="k">Median</div></div><div><div class="mid">{len(rows)}</div><div class="k">{ {"House": "House members", "Senate": "Senators", "House and Senate": "House members and senators"}[CHAMBER(key)]} ranked</div></div></div>'
    if key.startswith("senate"): stats = stats.replace("House average", "Senate average")
    if key == "age": stats = stats.replace("House average", "Average, both chambers")
    if "party-votes" in key: stats = stats.replace("Senate average", "Party average")
    if key.startswith("party"): stats = stats.replace("House average", "Party average")
    ties = len(set(vals[-10:])) == 1 and vals.count(vals[-1]) > 20
    noun = {"House": "House members", "Senate": "senators", "House and Senate": "members"}[CHAMBER(key)]
    if ties:   # a big tie at the bottom: show how the numbers split, then a photo of everyone in the tie
        split_ = Counter(vals); V9 = sorted(split_, reverse=True); V9 = V9 if len(V9) <= 7 else V9[:3] + V9[-3:]; rest = len(vals) - sum(split_[v] for v in V9); mx = max([rest] + [split_[v] for v in V9])
        many = "senators" if noun == "senators" else "members"; one = many[:-1]
        line = lambda v, n: f'<div class="bar"><span>{v}</span><span class="track"><span class="fill" style="width:{max(1, 100 * n / mx):.1f}%"></span></span><span>{n} {one if n == 1 else many}</span></div>'
        lab = cash if key in CAMP and r["fmt"] is usd else r["fmt"]   # campaign dollars are too long for this column
        bars = [line(lab(v), split_[v]) for v in V9]
        if rest: bars.insert(3, line("In between", rest))
        tied = [x for x, v in rows if v == vals[-1]]
        low = f'<p><b>{len(tied)} {noun}</b> are tied at {r["fmt"](vals[-1])}. Here is how many {noun} are at each number.</p><div class="bars tb">{"".join(bars)}</div><h3 class="th9">Everyone at {r["fmt"](vals[-1])}</h3><div class="tied" tabindex="0" role="region" aria-label="Everyone tied at {r["fmt"](vals[-1])}">' + "".join(f'<a class="{tc(x)}" href="{x["url"]}" title="{e(x["name"])}, {x["party"]}, {x["dist"]}">{mini(x)}<span><b>{e(x["last"])}</b><small>{x["dist"].replace("-SEN", "")}</small></span></a>' for x in tied) + "</div>"
    else: low = short(rows[::-1][:10])
    extra = ""
    if key in ("age", "house-age"):
        A = AGES if key == "age" else M
        c = Counter(x["age"] // 10 * 10 for x in A); top = max(c.values())
        extra = '<section class="card"><h2>Members by age group</h2><div class="bars">' + "".join(f'<div class="bar"><span>{a} to {a+9}</span><span class="track"><span class="fill" style="width:{100*c[a]/top:.1f}%"></span></span><span>{c[a]}</span></div>' for a in range(min(c), max(c) + 1, 10)) + "</div></section>" + party_table([("Average age", lambda L: f"{st.mean(x['age'] for x in L):.1f}"), ("Median age", lambda L: f"{st.median(x['age'] for x in L):.0f}")], A) + '<section class="card"><h2>By state</h2>' + table("<th>State</th><th class=n>Members</th><th class=n>Average age</th><th class=n>Median age</th>", [f"<tr><td><a href=/state/{s.lower()}/>{n}</a></td><td class=n>{len(L)}</td><td class=n>{st.mean(L):.1f}</td><td class=n>{st.median(L):.0f}</td></tr>" for s, n in STATES.items() if (L := [x["age"] for x in A if x["state"] == s])]) + "</section>"
    if camp:   # the same two breakdowns on every campaign list: by party, and for the House by state
        A_ = [x for x, _ in rows]; val = dict((x["b"], v) for x, v in rows); med = lambda L: r["fmt"](st.median(val[x["b"]] for x in L)); avg_ = lambda L: r["fmt"](st.mean(val[x["b"]] for x in L))
        extra = party_table([("Median", med), ("Average", avg_)], A_).replace("<th class=n>Members</th>", "<th class=n>Campaigns</th>")
        if not key.startswith("senate"): extra += '<section class="card"><h2>By state</h2>' + table("<th>State</th><th class=n>Campaigns</th><th class=n>Median</th><th class=n>Highest</th>", [f'<tr><td><a href="/state/{s.lower()}/">{n}</a></td><td class="n">{len(L)}</td>{cell(st.median(L), r["fmt"])}{cell(max(L), r["fmt"])}</tr>' for s, n in STATES.items() if (L := [val[x["b"]] for x in A_ if x["state"] == s])]) + f'<p class="src">{r["src"]}</p></section>'
        extra += f'<p class="ways">{CAMP_LABEL}. More lists: ' + " ".join(f'<a href="{rurl(k)}">{e(R[k]["title"])}</a>' for k in CAMP if k != key and CHAMBER(k) == CHAMBER(key)) + ' <a href="/campaign-money/">All campaign money lists</a></p>'
    page(rurl(key), f"{r['title']}: every {"senator" if key.startswith("senate") else "member of Congress" if key == "age" else "House member" if r["group"] in ("Members", "Votes and bills", "Campaign") else "office"} ranked | MemberSpending", r["intro"][:155], f'<p class="crumb">{crumb}</p><h1>{e(r["title"])}</h1><p class="lede">{e(r["intro"])}</p>{AGELINKS if key in ("age", "house-age", "senate-age") else ""}{stats}<div class="two"><section class="card"><h2>{r["hi"]}</h2>{short(rows[:10])}{f"<p>{vals.count(vals[0])} members share the top number, so these are listed by last name.</p>" if vals.count(vals[0]) > 10 else ""}</section><section class="card"><h2>{r["lo"]}</h2>{low}</section></div>{"" if camp else extra}<section class="card"><h2>Full list</h2><div class="filter"><label class="k" for="f">Filter by name, party or state</label><input id="f" data-for="t" type="search"></div>{table("<th class=n style=text-align:left>Rank</th>" + MH + ("<th>Chamber</th>" if key == "age" else "") + f"<th class=n>{e(r["col"])}</th>" + "".join(f"<th class=n>{n}</th>" for n, _, _ in r["cols"]), [row(x, v) for x, v in rows], "t")}<p class="src">{r["src"]}</p>{rtimer(r["src"])}</section>{extra if camp else ""}')
def party_table(cols, A=None):
    G = [(p + "s", [x for x in A or M if x["party"] == p]) for p in ("Democrat", "Republican")]
    return '<section class="card"><h2>By party</h2>' + table("<th>Party</th><th class=n>Members</th>" + "".join(f"<th class=n>{n}</th>" for n, _ in cols), [f'<tr><td>{n}</td><td class="n">{len(L)}</td>' + "".join(f'<td class="n">{f(L)}</td>' for _, f in cols) + "</tr>" for n, L in G], sort=False) + "</section>"
def line_chart(P, k="", f=None, usd=usd, what="Office spending"):
    """P: [(axis label, value, full label)]. Values are written on the first, highest, lowest and newest points; the rest show on hover."""
    if len(P) < 2: return ""
    v = [p[1] for p in P]; lo, hi = min(v), max(v); X = lambda i: 34 + i * 552 / (len(P) - 1); Y = lambda a: 40 + 130 * (1 - (a - lo) / ((hi - lo) or 1)); n = len(P) - 1
    f = f or (lambda a: f"${a/1e6:.2f}M" if hi >= 1e6 else f"${a/1000:.0f}K"); show = {0, n, v.index(hi), v.index(lo)} if n > 3 else set(range(n + 1))
    dots = "".join(f'<g><title>{full}: {usd(a)}</title><rect class="hit" x="{X(i)-34:.0f}" y="8" width="68" height="200"/><circle cx="{X(i):.0f}" cy="{Y(a):.1f}" r="{8 if i == n else 6}"{' class="now"' if i == n else ""}/>' + (f'<text class="v" x="{X(i):.0f}" y="{Y(a) + (26 if a == lo and n > 3 else -15):.0f}" text-anchor="middle">{f(a)}</text>' if i in show else "") + f'<text x="{X(i):.0f}" y="222" text-anchor="middle">{l}</text></g>' for i, (l, a, full) in enumerate(P))
    return f'<div class="rd"></div><svg class="q" viewBox="0 0 620 232" role="img" aria-label="{what}: {"; ".join(f"{full} {usd(a)}" for _, a, full in P)}"><polyline points="{" ".join(f"{X(i):.0f},{Y(a):.1f}" for i, a in enumerate(v))}"/>{dots}</svg>'
def qchart(x): return line_chart([(f"Q{q[5]} {q[2:4]}", x["sod"][q]["total"], qn(q)) for q in QS if q in x["sod"]])
def rk(key, x, text="{} of {}"):
    r = RANK[key].get(x["b"])
    return f'<a href="{rurl(key)}">{text.format(ordn(r[0]), r[1])}</a>' if r else "not ranked"
def award_key(x): return f"{x['state']}-98" if x["state"] in DELEG else x["dist"]
FMEAN = st.mean(x["q"]["total"] for x in FULL)
def set_q(q):
    """Former members are shown for their last full quarter in office, against that quarter's averages."""
    global Q, PQ, S_SOD, avg, FMEAN
    old = Q
    if q != Q:
        S_SOD = S_SOD.replace(qn(Q), qn(q)); Q = q; PQ = f"{int(q[:4])-1}{q[4:]}"
        F = [x for x in M if q in x["sod"] and x["start"] <= qstart(q) + dt.timedelta(3)]
        avg = {c: st.mean(x["sod"][q]["cats"].get(c, 0) for x in F) for c in CATS}; FMEAN = st.mean(x["sod"][q]["total"] for x in F)
    return old
def senate_office(x):
    h = x["sh"] or {}; bud = x["ss"].get("budget", {}); halves = [k for k in HS if k in x["ss"].get("half", {}) and x["ss"]["half"][k]["total"] > 0]
    if not halves: return "", ""
    k = H if h else halves[-1]; h = x["ss"]["half"][k]; pk = f"{int(k[:4])-1}{k[4:]}"; full = x["start"] <= hstart(k) + dt.timedelta(5) and not x["left"]
    old = x["ss"]["half"].get(pk, {}).get("total"); c = (h["total"] - old, 100 * (h["total"] - old) / old) if old and full and x["start"] <= hstart(pk) + dt.timedelta(5) else None
    hi = max([h["cats"].get(n, 0) for n in SCATS] + list(savg.values())) or 1
    bars = "".join(f'<div class="bar"><span>{n}</span><span class="track" title="{n}: {usd(h["cats"].get(n, 0))}. Senate average: {usd(savg[n])}"><span class="fill" style="width:{max(0, 100*h["cats"].get(n, 0)/hi):.1f}%"></span><span class="tick" style="left:{100*savg[n]/hi:.1f}%"></span></span><span>{usd(h["cats"].get(n, 0))}</span></div>' for n in SCATS if savg[n] or h["cats"].get(n))
    B = "".join(f'<tr><td>{y}</td><td class="n">{usd(bud[y]["auth"])}</td><td class="n">{usd(bud[y]["auth"] - bud[y]["left"])}</td><td class="n">{usd(bud[y]["left"])}</td><td class="n">{pc(100*bud[y]["left"]/bud[y]["auth"])}</td><td class="n">{bud[y]["asof"]}</td></tr>' for y in sorted(bud, reverse=True)[:3] if bud[y]["auth"])
    src = f'<p class="src">Source: Report of the Secretary of the Senate, {hn(k)}.'
    spend = f'''<div class="split"><div><h2>Office spending · taxpayer money</h2><div class="facts"><div><div class="big">{usd(h["total"])}</div><div class="delta">{chip(c, True) if c else ""}</div><div class="k">Spent in {hn(k)}{", change from " + hn(pk) if c else ""}</div></div><div><div class="mid">{usd(st.mean(y["sh"]["total"] for y in SF))}</div><div class="k">Senate average, {hn(H)}</div></div>{f'<div><div class="mid">{rk("senate-total-spending", x)}</div><div class="k">Rank, highest first</div></div>' if full else ""}</div>{"" if full else "<p>This senator was not in office for the full period, so the office is not ranked.</p>"}
{line_chart([(f"{'Oct–Mar' if i[5] == '1' else 'Apr–Sep'} {i[2:4]}", x["ss"]["half"][i]["total"], hn(i)) for i in halves])}</div><div><div class="hrow"><h2>By category</h2><span class="key"><i class="t"></i>Senate average</span></div><div class="bars">{bars}</div></div></div>
<h3 style="margin-top:28px">Budget and what was left</h3>{table("<th>Budget year</th><th class=n>Budget</th><th class=n>Spent</th><th class=n>Left</th><th class=n>Share left</th><th class=n>As of</th>", [B], sort=False)}<p>The Senate budget year runs October to September. {SBIG} Late bills can still lower what is left.{f" Budget left in {BFY}: {rk('senate-budget-left', x)}." if x["b"] in RANK["senate-budget-left"] else ""}</p>{src} The Senate reports twice a year.</p>'''
    rows = [f'<tr><td>{ji(g)}{g}</td>' + (f'<td class="n">{usd(p)}</td><td class="n">{usd(2*p)}</td><td class="n">{rk("senate-pay-"+slug(g), x)}</td>' if k == H and (p := sgood(x, g)) else '<td class="n" colspan="3">No regular full-period pay to show</td>') + "</tr>" for g in STITLES if g in h["titles"]]
    staff = f'<h2>Staff pay</h2><div class="facts"><div><div class="mid">{usd(h["cats"].get("Staff pay", 0))}</div><div class="k">Total{", " + rk("senate-staff-pay", x) if full else ""}</div></div><div><div class="mid">{h["staff"]}</div><div class="k">People on payroll{", " + rk("senate-team-size", x) if full else ""}</div></div></div>' + (table("<th>Title</th><th class=n>Six-month pay</th><th class=n>Annual rate</th><th class=n>Rank</th>", rows, sort=False) if rows else "") + src + " Highest pay for each title among people who held it for the whole period. Staff names are never shown.</p>"
    return spend, staff
def SRCS(c):
    o = OLD[c]; t = f"{nth(c)} Congress"; b = f"{t}, updated {day(D(o['bills']['updated']))}."
    return (f"Source: Office of the Clerk, U.S. House, roll call votes of the {t} through {day(D(o['votes']['last']))}.", f"Source: Voteview Congressional Roll-Call Votes Database, {t} through {day(D(o['senate']['last']))}.",
            f"Source: GovInfo bill status files (H.R. and H.J.Res.), {b}", f"Source: GovInfo bill status files (S. and S.J.Res.), {b}")
def record(x):
    """(votes, bills, Congress) from the newest Congress this person served in."""
    if served(x) or not x["left"]: return V.get(x["b"]), BL[x["b"]], CONGRESS
    c = next(c for c in sorted(OLD, reverse=True) if served(x, c)); return OLD[c]["senate" if x["sen"] else "votes"]["members"].get(x["b"]), OLD[c]["bills"]["members"][x["b"]], c
def cash(v):
    """Card and big-number money: one decimal for millions, none for thousands ($10.4M, $1.3M, $48K)."""
    v = round(v)
    return f"${v/1e6:.1f}M" if v >= 999_500 else f"${v/1e3:.0f}K" if v >= 1e3 else f"${v:,.0f}"
def distinct(vals):
    """Money texts for numbers shown side by side: plain cash() unless two different amounts would print the
    same ($1.2M and $1.2M); those step up to two decimals ($1.20M, $1.24M), then whole thousands ($1,203K),
    then dollars, until they differ. Never shows two different numbers as the same value."""
    steps = [cash, lambda v: f"${v/1e6:.2f}M" if v >= 999_500 else f"${v/1e3:.1f}K", lambda v: f"${v/1e3:,.0f}K", lambda v: f"${v:,.0f}"]
    lvl = [0] * len(vals)
    while True:
        t = [steps[l](v) for l, v in zip(lvl, vals)]
        clash = {i for i in range(len(vals)) for j in range(len(vals)) if i != j and t[i] == t[j] and round(vals[i]) != round(vals[j])}
        if not clash or all(lvl[i] == len(steps) - 1 for i in clash): return t
        lv = max(lvl[i] for i in clash) + 1; unit = {t[i][-1] for i in clash}
        for i in range(len(vals)):   # same precision for every number of the same unit on the card ($1.28M beside $1.25M, not $1.2M)
            if i in clash: lvl[i] = min(max(lvl[i], lv), len(steps) - 1)
            elif t[i][-1] in unit: lvl[i] = max(lvl[i], min(lv, 1))   # neighbours match only up to two decimals
YAVG = {}
def share_card(x, f, ytd):
    """The member's card (drawn by src/card.js through scripts/render_cards.mjs): labels and numbers only, each with its period. House offices show
    the plain House average beside their own number; Senate budgets depend on state size, so a senator's card
    shows that office's own budget instead of an average."""
    nums, src = [], []
    if x["sen"]:
        if x["sh"]:
            nums.append(("office", x["sh"]["total"], hn(H))); fy = H[:4]
            if (bd := x["ss"].get("budget", {}).get(fy)) and bd.get("auth"): nums.append(("budget", bd["auth"], f"Oct {int(fy) - 1}–Sep {fy}"))
            src.append(f"Data: Secretary of the Senate, {hn(H)}")
    elif ytd and not x["left"]:
        y = Q[:4]; per = f"Jan–{MON[Q[5]][-3:]} {y}"
        if y not in YAVG: YAVG[y] = st.mean(v for m in M if m["start"] <= dt.date(int(y), 1, 3) and (v := SOD["ytd"].get(m["b"])))
        nums.append(("office", ytd, per))
        if x["start"] <= dt.date(int(y), 1, 3): nums.append(("avg_house", YAVG[y], per))   # right after office: card.js puts it there
        src.append(f"Data: U.S. House Statement of Disbursements, {per}")
    elif x["q"] and x["full"]:
        nums += [("office", x["q"]["total"], qn(Q)), ("avg_house", FMEAN, qn(Q))]; src.append(f"Data: U.S. House Statement of Disbursements, {qn(Q)}")
    cy = f"{G.CYCLE - 1}–{str(G.CYCLE)[2:]}"
    if f and f["raised"] > 0: nums.append(("raised", f["raised"], cy)); src.append(f"Federal Election Commission, {cy}")
    raw = {k: v for k, v, _ in nums}   # unrounded, for the pill under office spending (src/card.js pillText)
    nums = [(k, t, a) for (k, _, a), t in zip(nums, distinct([v for _, v, _ in nums]))]
    p = x["party"][0] if x["party"][0] in "DR" else "I"
    c = dict(slug=x["slug"], sen=x["sen"], name=x["name"], ini=x["m"]["name"]["first"][0] + x["last"][0], p=p, code=x["code"],
             seat=f'{"Former " if x["left"] else ""}{x["seat"]} · {x["dist"] if not x["sen"] else STATES[x["state"]]}', nums=nums, src=src or ["Data: congress-legislators"])
    DEFS[x["code"]] = dict(c, b=x["b"], raw=raw)
    if x["code"] in CARDS and CARDS[x["code"]] is not x: raise SystemExit(f"two members share the card code {x['code']}")
    CARDS[x["code"]] = x
CARDS, DEFS = {}, {}
CATKEYS = {"travel": ["Travel"], "mail": ["Mail and printing", "Printing"], "rent": ["Rent and utilities", "Rent, phones and utilities"], "equip": ["Equipment and technology", "Equipment"], "supplies": ["Supplies"], "phones": ["Phones and internet"], "ads": ["Ads and town hall calls"]}   # card key -> House name, Senate name
TRAY = {}
SAVG = st.mean(x["sh"]["total"] for x in SF) if SF else None
def tray_entry(x, tot_, pay, v, f, cc, bl, aw=None):
    """What the card builder (src/drawer.js, drawn by src/card.js) may put on a card for this member, each number
    with its period. The same six numbers for both chambers: office spending (then the House average or the
    senator's own office budget), staff pay, people on staff, missed votes, bills sponsored, campaign money.
    Office spending, its average or budget and campaign money are the member's own share card numbers, so a card
    built in the builder matches /cards/member/SLUG.jpg. A number with no report yet is left out (never zero).
    Name, page, party letter, Senate or not, seat, photo id, initials, numbers, the share card's own numbers."""
    per = hn(H) if x["sen"] else qn(Q); c = DEFS[x["code"]]; card = {k: [a, p] for k, a, p in c["nums"]}; n = {}
    yrs = f"{G.y0(cc)}–{str(G.y0(cc) + 1)[2:]}"; hd = x["sh"] if x["sen"] else x["q"]
    if "office" in card:
        n["office"] = card["office"] + [c["raw"]["office"]]
        if "avg_house" in card: n["avg"] = [card["avg_house"][0], card["office"][1], c["raw"]["avg_house"]]
        if x["sen"] and SAVG: n["savg"] = [usd(SAVG), card["office"][1], SAVG]   # the Senate average for the same six months
    elif tot_ is not None: n["office"] = [usd(tot_), per]
    if tot_ is not None: n["staff"] = [usd(pay), per] + ([round(100 * pay / tot_)] if tot_ else [])   # third item: staff pay as a share of office spending in the same months (the big number card)
    if hd and hd.get("staff"): n["people"] = [f'{hd["staff"]:,}', per]
    if v and v["held"]: n["missed"] = [pc(100*v["missed"]/v["held"]), yrs]
    if bl and bl.get("sponsored") is not None: n["bills"] = [f'{bl["sponsored"]:,}', f"{nth(cc)} Congress"]
    if "raised" in card: n["raised"] = card["raised"]
    n["salary"] = [cash(x["life"]), f"since {x['first'].year}"]
    # every other number the member page shows, so the builder offers them all (same chamber, so House names and Senate names never meet)
    if hd and tot_ is not None:
        for k, names in CATKEYS.items():
            v_ = next((hd["cats"][c] for c in names if c in hd["cats"]), None)
            if v_: n[k] = [usd(v_), per]
    if v and v.get("pl"): n["party"] = [pc(100*v["pl_with"]/v["pl"]), yrs]
    if bl and bl.get("sponsored") is not None:
        n["passed"] = [f'{bl["passed"]:,}', f"{nth(cc)} Congress"]; n["law"] = [f'{bl["law"]:,}', f"{nth(cc)} Congress"]; n["cosp"] = [f'{bl["cosponsored"]:,}', f"{nth(cc)} Congress"]
    if f and f["raised"] > 0:
        cy = f"{G.CYCLE - 1}–{str(G.CYCLE)[2:]}"
        for k, fk in (("spent", "spent"), ("cash", "cash"), ("pacs", "pac"), ("indiv", "ind"), ("self", "self")):
            if f.get(fk, 0) > 0: n[k] = [cash(f[fk]), cy]
    n["years"] = [f'{x["yrs"]:.1f}', f"since {x['first'].year}"]; n["age"] = [str(x["age"]), ""]
    if aw: n["awards"] = [cash(aw[1]), f"FY {aw[0]}"]
    return [x["name"], x["url"], c["p"], int(x["sen"]), c["seat"], x["b"] if x["photo"] else "", c["ini"], n, [k for k, _, _ in c["nums"] if k in ("office", "raised")]]
def render_cards():
    """Draw the changed /cards/member/SLUG.jpg with src/card.js in headless Chrome (scripts/render_cards.mjs). Never
    breaks the build: without Node or Chrome the cached images in data/build/cards/img are published as they are."""
    import subprocess
    try: subprocess.run(["node", str(ROOT / "scripts/render_cards.mjs"), str(OUT)], check=True, timeout=1200)
    except Exception as ex:
        print(f"WARNING cards: renderer did not run ({ex}); publishing the cached card images")
        (OUT / "cards/member").mkdir(parents=True, exist_ok=True)
        for f in (BLD / "cards/img").glob("*.jpg"): shutil.copy(f, OUT / "cards/member" / f.name)
def proof_pages():
    """/c/CODE/: the short proof link printed on each card. Carries the card as its link preview and sends
    people on to the member page."""
    (OUT / "data/drawer.json").write_text(json.dumps(TRAY, ensure_ascii=False, separators=(",", ":")))   # loaded by src/drawer.js only when the drawer is used
    (BLD / "cards").mkdir(parents=True, exist_ok=True); (BLD / "cards/defs.json").write_text(json.dumps(DEFS, ensure_ascii=False))   # for scripts/cards.py render
    ini = [x for x in CARDS.values() if not x["photo"] and not x["left"]]
    print(f"cards: {len(CARDS)}; initials instead of a photo for {len(ini)} serving members (no official portrait in unitedstates/images yet): " + ", ".join(f"{x['name']} {x['dist']}" for x in ini))
    for code, x in CARDS.items():
        u = x["url"]; img = f"{URL}/cards/member/{x['slug']}.jpg"; t = e(f"{x['name']} ({x['party'][0]}, {x['dist']}) | MemberSpending.com")
        f = OUT / "c" / code / "index.html"; f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{t}</title><meta name="robots" content="noindex"><link rel="canonical" href="{URL}{u}"><meta property="og:title" content="{t}"><meta property="og:type" content="website"><meta property="og:url" content="{URL}/c/{code}/"><meta property="og:image" content="{img}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{img}"><meta http-equiv="refresh" content="0;url={u}"></head><body><p><a href="{u}">{e(x["name"])} on MemberSpending.com</a></p><p>Not affiliated with the U.S. House, the U.S. Senate, the FEC or USAspending.gov.</p></body></html>')
def example_card():
    """Home page: one member's share card, picked by the date (the same for everyone that day, a different
    member each day, never by rank), a button that opens the card drawer with it loaded, and three steps."""
    pool = sorted(c for c, x in CARDS.items() if not x["left"] and x["photo"] and len(DEFS[c]["nums"]) >= 2 and c in TRAY)
    c = pool[TODAY.toordinal() % len(pool)]; x = CARDS[c]; u = f"/c/{c}/"
    ic = lambda d: f'<svg viewBox="0 0 24 24" aria-hidden="true">{d}</svg>'
    steps = [(ic('<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>'), "Tap a number"), (ic('<circle cx="8" cy="9" r="3"/><circle cx="16" cy="9" r="3"/><path d="M3 19c0-3 2.5-5 5-5s5 2 5 5M11 19c0-3 2.5-5 5-5s5 2 5 5"/>'), "Pick who to compare"), (ic('<path d="M5 12h12M13 6l6 6-6 6"/>'), "Share or save")]   # add "video" back once the video maker exists
    return (f'<section class="exm" id="example"><div class="strip"><h2>Today\'s example</h2><small>A share card: labels and numbers only. A different member each day.</small></div>'
            f'<div class="exw"><a class="exc" href="{u}" data-example="{c}" aria-label="Open this card for {e(x["name"])} in the card maker"><img src="/cards/member/{x["slug"]}.jpg" alt="Share card for {e(x["name"])}, {e(DEFS[c]["seat"])}" width="1200" height="630" loading="lazy"></a>'
            f'<div class="exr"><a class="exb" href="{u}" data-example="{c}">Make your own card</a><ol class="steps">' + "".join(f"<li>{i}<span>{t}</span></li>" for i, t in steps) + "</ol></div></div></section>")
def first_report(x):
    """A member in no spending report yet (new, or sworn in after the newest report's period): the first report that will
    include them. House: (period, expected month, whether it is the very next report); Senate: (period, None, False)."""
    if x["left"]: return None
    st_ = x["start"]
    if x["sen"]:
        if x["ss"].get("half"): return None
        k = f"{st_.year + 1}h1" if st_.month >= 10 else f"{st_.year}h1" if st_.month <= 3 else f"{st_.year}h2"
        return (hn(max(k, H)), None, False) if k > H else None
    if x["sod"]: return None
    ny, nn = SCHED.quarter_after(QS[-1]); sy, sn = st_.year, (st_.month - 1) // 3 + 1
    fy, fn = max((ny, nn), (sy, sn)); opens, _ = SCHED.window(fy, fn)
    return qn(f"{fy}q{fn}"), opens, (fy, fn) == (ny, nn)
def member_page(x):
    b, q = x["b"], x["q"]; v = V.get(b); bl = BL[b]; f = FEC.get(b); P = []; nav = []; PX = "senate-" if x["sen"] else ""; SRC = S_SV if x["sen"] else S_VOTE; LAST = SV["last"] if x["sen"] else VOTES["last"]
    CC, WHEN, SB_ = CONGRESS, THIS, S_SB if x["sen"] else S_BILL; v, bl, CC = record(x)
    if CC != CONGRESS: WHEN = f"in the {nth(CC)} Congress"; LAST = OLD[CC]["senate" if x["sen"] else "votes"]["last"]; SRC, SB_ = SRCS(CC)[x["sen"]], SRCS(CC)[2 + x["sen"]]
    def sec(id, label, h):
        i = h.rfind('<p class="src">')
        if i >= 0: j = h.find("</p>", i); h = h[:j] + check_links(x, id, label) + h[j:]   # How we count this · Report a problem
        nav.append((id, label)); P.append(f'<section class="card" id="{id}">{h}</section>')
    pic = f'<img src="/photos/m/{b}.webp" alt="Official portrait of {e(x["name"])}" width="150" height="183">' if x["photo"] else f'<div class="ini" aria-hidden="true">{"".join(w[0] for w in (x["m"]["name"]["first"], x["last"]))}</div>'
    edu = WIKI.get(b, {}).get("edu", [])[:3]
    bio = f'Age {x["age"]} · first took office {sdate(str(x["first"]))}' + (f' · before Congress: {e(", ".join(x["jobs"][:4]))}' if x["jobs"] else "") + (f' · {e(", ".join(edu))}' if edu else "")
    if x["sen"]:
        sp, sf = senate_office(x)
        fr = first_report(x)
        sec("spending", "Office", sp or (f'<h2>Office spending</h2><p><b>First spending report coming.</b> {e(x["name"])} took this seat {sdate(str(x["start"]))}. The Senate reports office spending twice a year, and the first report with this office will cover {fr[0]}. The newest one here covers {hn(H)}.</p>' if fr else f'<h2>Office spending</h2><p>No Senate report covers this office yet. The newest one here covers {hn(H)}.</p>'))
        if sf: sec("staff", "Staff pay", sf)
    elif q:
        T = q["total"]; hi = max(max(q["cats"].get(c, 0), avg[c]) for c in CATS) or 1
        bars = "".join(f'<div class="bar"><a href="{rurl("cat:"+c)}">{c}</a><span class="track" title="{c}: {usd(q["cats"].get(c, 0))}. House average: {usd(avg[c])}"><span class="fill" style="width:{max(0, 100*q["cats"].get(c, 0)/hi):.1f}%"></span><span class="tick" style="left:{100*avg[c]/hi:.1f}%"></span></span><span>{usd(q["cats"].get(c, 0))}</span><small>{chip(chg_of(x, c))}</small></div>' for c in CATS)
        ytd = SOD["ytd"].get(b) if Q == QS[-1] else None
        partial = "" if x["full"] else '<p class="note">This member took office during the quarter, so this is not a full quarter and is not ranked.</p>'
        sec("spending", "Office", f'''<div class="split"><div><h2>Office spending · taxpayer money</h2><div class="facts"><div><div class="big">{usd(T)}</div><div class="delta">{chip(chg_of(x), True)}</div><div class="k">Spent in {qn(Q)}{", change from " + qn(PQ) if chg_of(x) else ""}</div></div><div><div class="mid">{usd(FMEAN)}</div><div class="k">House average</div></div>{f'<div><div class="mid">{usd(ytd)}</div><div class="k">Charged to the {Q[:4]} allowance so far</div></div>' if ytd else ""}<div><div class="mid">{rk("total-spending", x)}</div><div class="k">Rank, highest first</div></div><div><div class="mid">{usd(max(hist(x)))}</div><div class="k">{len(hist(x))}-quarter high</div></div><div><div class="mid">{usd(min(hist(x)))}</div><div class="k">{len(hist(x))}-quarter low</div></div></div>{partial}{qchart(x)}</div><div><div class="hrow"><h2>By category</h2><span class="key"><i class="t"></i>House average</span></div>
<div class="bars">{bars}</div><p class="k">Change is from {qn(PQ)}.</p>
{f'<p>{usd(q["older"])} of this quarter went to bills from earlier years.</p>' if q["older"] > .5 else ""}<p class="src">{S_SOD} "This quarter" covers every bill paid in the period, including bills from earlier years.</p>{tline("house-spending")}</div></div>''')
        rows = []
        for g in TITLES:
            t = q["titles"].get(g)
            if not t: continue
            p = good(Q, x, g)
            rows.append(f'<tr><td>{ji(g)}{g}</td>' + (f'<td class="n">{usd(p)}</td><td class="n">{usd(4*p)}</td><td class="n">{rk("pay:"+g, x)}</td>' if p else '<td class="n" colspan="3">No regular full-quarter pay to show</td>') + "</tr>")
        cp = good(Q, x, CHIEF); mp = rate(x["m"], TODAY)
        lead = {1: "set by law, same for most members since 2009", 2: "Speaker's rate, set by law", 3: "party leader's rate, set by law"}[role_on(x["m"], TODAY)]
        card = f'<h3 style="margin-top:30px">Member and chief of staff</h3><div class="vs"><div><div class="mid">{usd(mp)}</div><div class="k">Member salary ({lead})</div></div><div><div class="mid">{usd(4*cp)}</div><div class="k">This office\'s chief of staff (annual rate from {qn(Q)} pay)</div></div></div><p>The chief of staff is paid ' + ("about the same" if abs(4*cp-mp) < 500 else f'about {usd(round(abs(4*cp-mp), -2))} {"more" if 4*cp > mp else "less"}') + " than the member.</p>" if cp else ""
        sec("staff", "Staff pay", f'<h2>Staff pay</h2><div class="facts"><div><div class="mid">{usd(q["cats"].get("Staff pay", 0))}</div><div class="k">Total, {rk("total-payroll", x)}</div></div><div><div class="mid">{q["staff"]}</div><div class="k">People on payroll, {rk("team-size", x)}</div></div><div><div class="mid">{q["interns"]}</div><div class="k">Paid interns</div></div><div><div class="mid">{100*q["cats"].get("Staff pay", 0)/T if T else 0:.0f}%</div><div class="k">Share of office spending</div></div></div>' + (table("<th>Title</th><th class=n>Quarter pay</th><th class=n>Annual rate</th><th class=n>Rank</th>", rows, sort=False) if rows else "") + card + f'<p class="src">{S_SOD} Highest regular full-quarter pay for each title. Rank 1 is the highest paid. Staff names are never shown.</p>')
        if q["vendors"]:
            sec("vendors", "Vendors", '<h2>Top vendors</h2>' + table("<th>Paid to</th><th class=n>Amount</th>", [f'<tr><td>{e(vname(n))}</td><td class="n">{usd(a)}</td></tr>' for n, a in q["vendors"]], sort=False) + f'<p class="src">{S_SOD} Payments to private individuals are left out. Names appear as the House reports them.</p>')
    else: sec("spending", "Office", f'<h2>Office spending (taxpayer money)</h2><p>{"This member was not in office for a full quarter in the reports on this site." if x["left"] else f"<b>First spending report coming {fr[1]:%B %Y}.</b> {e(x['name'])} took this seat {sdate(str(x['start']))}. The House reports office spending by quarter, about two months after each quarter ends, and the {fr[0]} report will be the first with this office. The newest one covers {qn(QS[-1])}." if (fr := first_report(x)) else f"No office spending has been published for this member yet. The newest House report covers {qn(Q)}."}</p>{qchart(x) if x["sod"] else ""}{"" if x["left"] or (fr and not fr[2]) else tline("house-spending")}')
    if v and v["held"]:
        yr = LAST[:4]
        h = f'<h2>Votes</h2><div class="facts"><div><div class="big">{pc(100*v["missed"]/v["held"])}</div><div class="k">Missed {v["missed"]:,} of {v["held"]:,} votes {WHEN}{", " + rk(PX + "missed-votes", x) if b in RANK[PX + "missed-votes"] else ""}</div></div>'
        if v["held_y"]: h += f'<div><div class="mid">{pc(100*v["missed_y"]/v["held_y"])}</div><div class="k">Missed {v["missed_y"]:,} of {v["held_y"]:,} votes in {yr}</div></div>'
        if v["pl"]: h += f'<div><div class="mid">{pc(100*v["pl_with"]/v["pl"])}</div><div class="k">Voted with their party on party-line votes ({v["pl_with"]:,} of {v["pl"]:,})</div></div>'
        if x["state"] in DELEG: h += "</div><p>Delegates vote only in some proceedings, so they are not ranked.</p>"
        else: h += "</div>"
        rec = MV[b][::-1]; h += f'<h3 style="margin-top:28px">How {e(x["name"])} voted recently</h3>{table(VHEAD, [vrow(x, r, w) for r, w in rec[:12]], sort=False)}<p><a href="{x["url"]}votes/">See all {len(rec)} votes</a></p>'
        sec("votes", "Votes", h + f'<p>{MISS}</p><p class="src">{SRC} Votes updated {day(D(LAST))}.</p>{tline("votes")}')
    laws = "".join(f'<li><a href="https://www.congress.gov/bill/{nth(CC)}-congress/{"senate" if t[0] == "s" else "house"}-{"bill" if t in ("hr", "s") else "joint-resolution"}/{n}">{e(ti)}</a></li>' for t, n, ti in bl["laws"])
    if bl["sponsored"] is None: sec("bills", "Votes and bills", f'<h2>Votes and bills</h2><p>Nothing to show yet. This member took this seat in {x["start"]:%B %Y}. Votes and bills of the {nth(N)} Congress will appear here once there are enough to compare.</p>')
    else: sec("bills", "Bills", f'<h2>Bills</h2><div class="facts"><div><div class="big">{bl["sponsored"]}</div><div class="k">Bills sponsored {WHEN}, {rk(PX + "bills-sponsored", x)}</div></div><div><div class="mid">{bl["passed"]}</div><div class="k">Passed the {"Senate" if x["sen"] else "House"}</div></div><div><div class="mid">{bl["law"]}</div><div class="k">Became law</div></div><div><div class="mid">{bl["cosponsored"]}</div><div class="k">Bills cosponsored</div></div></div>{f"<h3 style=margin-top:24px>Became law</h3><ul>{laws}</ul>" if laws else ""}<p>{BCTX}</p><p class="src">{SB_}</p>')
    if x["state"] in REDRAWN and N > G.AWARDS_LINES and not x["sen"] and not x["left"]: sec("awards", "Awards", f'<h2>Federal awards to {x["dist"]}</h2><p>District lines in {STATES[x["state"]]} changed on January 3, {G.y0(N)}. USAspending.gov totals by the new lines are not out yet, so none are shown here.</p>')
    k = award_key(x); A = {y: {t: AWARDS[f"{y}|{t}"].get(k, 0) for t in ("grants", "contracts", "loans")} for y in range(FY - 4, FY + 1)}
    if not x["sen"] and not x["left"] and any(A[FY].values()) and not (x["state"] in REDRAWN and N > G.AWARDS_LINES):
        ag = AGENCY.get(k) or []
        sec("awards", "Awards", f'<h2>Federal awards to {x["dist"] if x["state"] not in DELEG else STATES[x["state"]]} (from agencies)</h2><div class="facts"><div><div class="big">{big(sum(A[FY].values()))}</div><div class="k">Fiscal year {FY}</div></div></div><p>Money awarded by federal agencies to people, businesses and governments in this district. Districts that include a state capital often show more, because state government grants are recorded there.</p>' + table("<th>Fiscal year</th><th class=n>Grants</th><th class=n>Contracts</th><th class=n>Loans, cost to government</th><th class=n>Total</th>", [f'<tr><td>{y}</td>' + "".join(f'<td class="n">{big(A[y][t])}</td>' for t in ("grants", "contracts", "loans")) + f'<td class="n">{big(sum(A[y].values()))}</td></tr>' for y in range(FY, FY - 5, -1)], sort=False) + (f'<h3 style="margin-top:28px">Top agencies, FY{FY} grants and contracts</h3>' + table("<th>Agency</th><th class=n>Awarded</th>", [f'<tr><td>{e(n)}</td><td class="n">{big(a)}</td></tr>' for n, a in ag], sort=False) if ag else "") + f'<p class="src">Source: USAspending.gov, place of performance, fiscal years {FY-4} to {FY} (October to September). Using today\'s district boundaries.</p>')
    if f and f["raised"] > 0:
        oth = max(0, f["raised"] - f["ind"] - f["pac"] - f["self"] - f["party"]); mx = f["raised"]
        rows = [("Individuals", f["ind"]), ("PACs and other committees", f["pac"]), ("The candidate", f["self"]), ("Party committees", f["party"]), ("Other, including transfers", oth)]
        amt = lambda a: cash(a) if abs(a) >= 999_500 else usd(a)   # short form for millions so the number fits its column on a phone
        brow = lambda n, a, top, v: f'<div class="bar"><span>{n}</span><span class="track"><span class="fill" style="width:{max(0, min(100, 100*a/top)):.1f}%"></span></span><span>{v}</span></div>'
        thr = dt.datetime.strptime(f["through"], "%m/%d/%Y").date() if re.fullmatch(r"\d\d/\d\d/\d{4}", f["through"] or "") else None
        if "unitem" in f and f["ind"] > 0: small = '<h3 style="margin-top:28px">Donations from individuals: small and larger</h3><div class="bars">' + brow("$200 or less per person, in total", f["unitem"], f["ind"], f'{100*f["unitem"]/f["ind"]:.0f}%</span><span>{amt(f["unitem"])}') + brow("More than $200 per person", f["item"], f["ind"], f'{100*f["item"]/f["ind"]:.0f}%</span><span>{amt(f["item"])}') + '</div><p class="k">Shares of the money from individuals. Totals only. Campaigns report donations from people who gave $200 or less in total as one sum, with no names.</p>'
        else: small = '<h3 style="margin-top:28px">Donations from individuals: small and larger</h3><p>n/a: the FEC summary files do not give matching small and larger totals for this campaign.</p>' if f["ind"] > 0 else ""
        cyc = [(y, a) for y, a, _, _ in f.get("past", [])] + [(G.CYCLE, f["raised"])]; top = max(a for _, a in cyc)
        past = (f'<h3 style="margin-top:28px">Raised in each election cycle</h3><div class="bars">' + "".join(brow(f"{y - 1} to {y}", a, top, f"</span><span>{amt(a)}") for y, a in cyc) + f'</div><p class="k">Each cycle is two years. The {G.CYCLE - 1} to {G.CYCLE} cycle is still open until its last report. Earlier cycles count campaigns for any federal office under this member\'s FEC candidate IDs.</p>') if len(cyc) > 1 else ""
        sec("campaign", "Campaign", f'<h2>{CAMP_LABEL}</h2><div class="facts"><div><div class="big">{big(f["raised"])}</div><div class="k">Raised, {G.CYCLE - 1} to {G.CYCLE} cycle{", " + rk(PX + "raised", x) if RANK[PX + "raised"].get(b) else ""}</div></div><div><div class="mid">{big(f["spent"])}</div><div class="k">Spent</div></div><div><div class="mid">{big(f["cash"])}</div><div class="k">Cash on hand{", " + rk(PX + "cash", x) if RANK[PX + "cash"].get(b) else ""}</div></div><div><div class="mid">{big(f["debt"])}</div><div class="k">Debts owed by the campaign</div></div></div><h3>Where it came from</h3><div class="bars">' + "".join(f'<div class="bar"><span>{n}</span><span class="track"><span class="fill" style="width:{min(100, 100*a/mx):.1f}%"></span></span><span>{100*a/mx:.0f}%</span><span>{amt(a)}</span></div>' for n, a in rows) + "</div>" + small + (f'<h3 style="margin-top:28px">Top PACs giving to this campaign</h3>' + table("<th>PAC</th><th class=n>Given</th>", [f'<tr><td><a href="https://www.fec.gov/data/committee/{c}/">{e(vname(n))}</a></td><td class="n">{usd(a)}</td></tr>' for n, a, c in f["pacs"]], sort=False) if f["pacs"] else "") + past + f'<p><a href="https://www.fec.gov/data/candidate/{f["id"]}/">See this campaign on fec.gov</a> · <a href="/campaign-money/">Campaign money lists</a></p><p class="src">Source: Federal Election Commission bulk data, file date {sdate(TIMER["fec"]["last_updated"])}, last report covers through {sdate(str(thr)) if thr else f["through"]}. Individual donors are never listed.</p>{tline("fec")}')
    if TRJ and not x["sen"]: sec("trips", "Trips", trips_section(x))
    sec("service", "Time", f'<h2>Time in Congress</h2><div class="facts">{"" if x["left"] else f'<div><div class="mid">{x["ends"].year}</div><div class="k">Current term ends</div></div>' if x["sen"] else ""}<div><div class="big">{x["yrs"]:.1f} years</div><div class="k">Served since {x["first"].year}, {rk(PX + "lifetime-salary", x)}</div></div><div><div class="mid">about {usd(round(x["life"], -3))}</div><div class="k">Estimated total salary from Congress</div></div><div><div class="mid">{x["age"]}</div><div class="k">Age, {rk("senate-age" if x["sen"] else "house-age", x)}, oldest first</div></div></div><div class="byear"><label for="byear">Your birth year</label><input id="byear" inputmode="numeric" maxlength="4" autocomplete="off" data-since="{x["first"].year}"><span id="byout" role="status"></span></div><p class="src">Estimate, salary only: benefits, pensions and outside income are not included. Your birth year stays in your browser. {S_LEG} Pay rates: Congressional Research Service report 97-1011.{" Jobs and education: Wikidata, which can be wrong or incomplete." if x["jobs"] or edu else ""}</p>')
    if x["left"]: bio = f'Left office {day(x["left"])} · ' + bio
    chips_ = "".join(f'<a href="{rurl(k)}">{ordn(t[0]) if k.endswith("salary") else "#" + str(t[0])} of {t[1]} {w}</a>' for k, w in ((PX + "total-spending", "spending"), (PX + "missed-votes", "votes missed"), (PX + "lifetime-salary", "seniority")) if (t := RANK[k].get(b)))
    addb = lambda k: f'<button type="button" class="add" data-add="{k}" data-code="{x["code"]}" hidden>+</button>' if k else ""   # "add to card", shown by src/drawer.js
    CKF = check_facts(x, v, f, LAST, CC); CKP = []
    def ckb(ck, k, a):
        if ck not in CKF: return ""
        b_, p_ = check_ui(x, ck, re.sub(r"\s+", " ", k), a, CKF[ck]); CKP.append(p_); return b_
    box = lambda k, a, sub, c="", add="", ck="": f'<div{f" class={c}" if c else ""}><span>{k}</span><b>{a}</b><small>{sub}</small>{addb(add)}{ckb(ck, k, a)}</div>'
    if x["sen"]: h = x["sh"]; tot_, pay, per, ch = (h["total"], h["cats"].get("Staff pay", 0), "6 months", None) if h else (None, None, "", None); po = x["ss"].get("half", {}).get(HP, {}).get("total") if h else None; ch = (0, 100 * (tot_ - po) / po) if po and x["start"] <= hstart(HP) + dt.timedelta(5) else None
    else: tot_, pay, per, ch = (q["total"], q["cats"].get("Staff pay", 0), f"Q{Q[5]}", chg_of(x)) if q else (None, None, "", None)
    boxes = (box(f"Office · {per}", usd(tot_), chip(ch) + " y/y" if ch else "no year-ago match", "navy", "office", "office") + box("Staff pay", usd(pay), f"{100*pay/tot_:.0f}% of office" if tot_ else "", "", "staff", "staff")) if tot_ is not None else box("Office", "n/a", (f"first report {fr[1]:%b %Y}" if fr[1] else "first report coming") if (fr := first_report(x)) else "no report yet", "navy")
    if v and v["held"]: boxes += box("Votes missed", pc(100*v["missed"]/v["held"]), f'{v["missed"]:,} of {v["held"]:,}', "", "missed", "missed") + (box("With party", pc(100*v["pl_with"]/v["pl"]), f'{v["pl_with"]:,} of {v["pl"]:,}', "", "", "party") if v["pl"] else "")
    if f and f["raised"] > 0: boxes += box(f"Raised {G.CYCLE % 100 - 1}–{G.CYCLE % 100}", f'${f["raised"]/1e6:.1f}M' if f["raised"] >= 1e6 else usd(f["raised"]), "not taxpayer $", "", "raised", "raised")
    boxes += box("Salary so far", f'≈${x["life"]/1e6:.1f}M' if x["life"] >= 1e6 else f'≈${x["life"]/1e3:.0f}K', f'{x["yrs"]:.1f} years', "pale", "", "salary")
    head = f'<section class="card who"><div class="por {pc_(x)}">{pic}<span class="pt {pc_(x)}">{ {"Democrat": "DEM", "Republican": "REP"}.get(x["party"], "IND") }</span></div><div><p class="sym"><a href="{f"/state/{x["state"].lower()}/" if x["sen"] else f"/district/{x["dist"]}/"}">{x["dist"]}</a> · <a href="/state/{x["state"].lower()}/">{STATES[x["state"]]}</a></p><h1>{e(x["name"])}</h1><p class="role">{x["party"]} · {"former " if x["left"] else ""}{x["seat"]} for {x["where"]}</p><p class="bio">{bio}</p><p class="rks">{chips_}</p></div><div class="six">{boxes}</div>{"".join(CKP)}</section><nav class="chips tabs" aria-label="Sections">{"".join(f"<a href=#{i}>{l}</a>" for i, l in nav)}</nav>'
    share_card(x, f, ytd if not x["sen"] and q else None)
    TRAY[x["code"]] = tray_entry(x, tot_, pay, v, f, CC, bl, (FY, sum(A[FY].values())) if not x["sen"] and not x["left"] and any(A[FY].values()) and not (x["state"] in REDRAWN and N > G.AWARDS_LINES) else None)
    page(x["url"], f'{x["name"]} ({x["party"][0]}, {x["dist"]}): {"" if x["sen"] else "office spending, "}votes and campaign money', f'How {x["name"]} votes, bills sponsored, missed votes, campaign money and time in office.' if x["sen"] else f'What {x["name"]}\'s office spent, staff pay by title, missed votes, bills, federal awards to {x["dist"]} and campaign money.', head + "".join(P), f"/cards/member/{x['slug']}.jpg", tint=tc(x))

KIND = {"H R": "house-bill", "S": "senate-bill", "H RES": "house-resolution", "H J RES": "house-joint-resolution", "S J RES": "senate-joint-resolution", "H CON RES": "house-concurrent-resolution", "S CON RES": "senate-concurrent-resolution", "HR": "house-bill", "HRES": "house-resolution", "HJRES": "house-joint-resolution", "SJRES": "senate-joint-resolution", "HCONRES": "house-concurrent-resolution", "SCONRES": "senate-concurrent-resolution", "SRES": "senate-resolution", "S RES": "senate-resolution"}
for c_, H_, S_ in [(CONGRESS, ROLLS, SV["rolls"])] + [(c, o["rolls"], o["senate"]["rolls"]) for c, o in OLD.items()]:
    for r_ in H_: r_["ch"] = "House"; r_["c"] = c_
    for r_ in S_: r_["ch"] = "Senate"; r_["c"] = c_
    H_.sort(key=lambda r: (r["y"], r["n"])); S_.sort(key=lambda r: (r["y"], r["n"]))
OLDR = [r for c in sorted(OLD) for r in OLD[c]["rolls"] + OLD[c]["senate"]["rolls"]]
VU = lambda r: f"/votes/{'senate-' if r['ch'] == 'Senate' else ''}{r['y']}-{r['n']}/"
def bill(r, a=True):
    m = re.match(r"(.+?) (\d+)$", r["bill"])
    if not m: return e(r["bill"].title())
    t = {"H R": "H.R.", "S": "S.", "H RES": "H.Res.", "H J RES": "H.J.Res.", "S J RES": "S.J.Res.", "H CON RES": "H.Con.Res.", "S CON RES": "S.Con.Res.", "HR": "H.R.", "HRES": "H.Res.", "HJRES": "H.J.Res.", "SJRES": "S.J.Res.", "HCONRES": "H.Con.Res.", "SCONRES": "S.Con.Res.", "SRES": "S.Res.", "S RES": "S.Res.", "PN": "Nomination PN"}.get(m[1], m[1]) + " " + m[2]
    return f'<a href="https://www.congress.gov/bill/{nth(r["c"])}-congress/{KIND[m[1]]}/{m[2]}">{t}</a>' if a and m[1] in KIND else t
def about(r):
    d = r["desc"] or ("Amendment " + r["amdt"] if r["amdt"] else r["q"])
    return d + (f" (amendment {r['amdt']})" if r["amdt"] and r["desc"] else "")
sdate = lambda s: f"{D(s):%b} {D(s).day}, {s[:4]}"
MV = defaultdict(list)
for r in OLDR + ROLLS + SV["rolls"]:
    for b, *_, v in r["v"]: MV[b].append((r, v))
S_ROLL = f"Source: Office of the Clerk, U.S. House, roll call votes through {day(D(VOTES['last']))}."
def vrow(x, r, v):
    p = x["party"][0] if x["party"][0] in "DR" else x["m"]["terms"][-1].get("caucus", "I")[0]; maj = r["maj"].get(p, "")
    return f'<tr><td class="n" style="text-align:left" data-v="{r["date"].replace("-", "")}{r["n"]:04d}">{sdate(r["date"])}</td><td><a href="{VU(r)}">{e(about(r))}</a><small>{(bill(r, False) + ", ") if r["bill"] else ""}{e(r["q"])}</small></td><td><b class="v {slug(v)}">{e(v)}</b></td><td>{maj or "Even or none"}</td><td>{e(r["result"])}</td></tr>'
VHEAD = '<th class=n style=text-align:left>Date</th><th>What the vote was on</th><th>This member</th><th>Party majority</th><th>Result</th>'
cnt = lambda r, k: sum(v[4] == k for v in r["v"])
def split(r):
    y, n = cnt(r, "Yea"), cnt(r, "Nay"); return f'<td class="n">{y}</td><td class="n">{n}</td>'
def outcome(r):
    t = r["result"].lower(); return "bad" if re.search(r"fail|reject|not agreed|not sustained|not invoked", t) else "ok" if re.search(r"pass|agreed|confirm|invoked|sustained|adopted", t) else ""
def sides(r, mark=None):
    """Yes and no votes as two bars, each split by the party of the people who cast them."""
    C = Counter((v[4], v[2] if v[2] in "DR" else "I") for v in r["v"]); t = cnt(r, "Yea") + cnt(r, "Nay"); o = ""
    for v, w in (("Yea", "yea"), ("Nay", "nay")):
        P = [(p, C[v, p]) for p in "DIR" if C[v, p]]
        o += f'<span class="sd"><span><b>{cnt(r, v)}</b> {w}</span><small>{" · ".join(f"{k} {p}" for p, k in P) or "none"}</small><i class="vb">{"".join(f'<i class="p{p}" style="width:{100*k/t:.2f}%"></i>' for p, k in P)}{f'<em style="left:{100*mark:.1f}%"></em>' if mark and v == "Yea" else ""}</i></span>'
    return o
def rule(r):
    """How many yes votes were needed, as (share of votes cast, words)."""
    t = cnt(r, "Yea") + cnt(r, "Nay"); need = r.get("need")
    # Ending debate (cloture) takes 60 senators, except on nominations and the resolutions that bundle them. Checked against every result this Congress.
    if r["ch"] == "Senate": return (min(1, 60 / t), "Needed 60 votes to end debate") if t and "cloture" in r["q"].lower() and not re.match(r"PN|S ?RES", r["bill"]) else (None, "")
    return (need, "Needed two-thirds" if need > .6 else "Needed a majority") if need and t else (None, "")
def needed(r):
    """Yes votes needed, as (count, words, votes cast). Says nothing when the rule for that vote is not certain."""
    y, n = cnt(r, "Yea"), cnt(r, "Nay"); t = y + n; ok = outcome(r) == "ok"
    if not t: return None, "", t
    if r["ch"] == "Senate":
        q = r["q"].lower()
        if rule(r)[0]: return 60, "Needed 60 votes to end debate", t
        k = t // 2 + 1
        # A simple majority is certain for nominations, and for anything that passed with fewer than 60. Other votes can carry a 60-vote agreement.
        if (q.startswith("on the nomination") or (ok and y < 60)) and ok == (y >= k): return k, f"Needed a majority: {k} of {t}", t
        return None, "", t
    need = r.get("need")
    if not need: return None, "", t
    k = -(-2 * t // 3) if need > .6 else t // 2 + 1
    if ok != (y >= k): return None, "", t
    return k, f"Needed {'two-thirds' if need > .6 else 'a majority'}: {k} of {t}", t
def ask(r):
    """The question voted on, in shorter words where the meaning is exact."""
    q = r["q"]
    for a, b in ((r"^On Motion to Suspend the Rules and Concur in the Senate Amendments?.*", "Suspend the rules and concur in the Senate amendments"), (r"^On Motion to Suspend the Rules and Pass.*", "Suspend the rules and pass"), (r"^On Motion to Suspend the Rules and Agree.*", "Suspend the rules and agree"),
        (r"^Passage, Objections of the President.*", "Passage over the President’s objections"), (r"^On Cloture on the Motion to Proceed.*", "Motion to end debate on taking up the bill"), (r"^On the Cloture Motion.*", "Motion to end debate"), (r"^On the Nomination.*", ""), (r"^On the Motion$", "On the motion"), (r"^On Passage.*", "Passage"), (r"^On Agreeing to the Resolution$", "Agreeing to the resolution")):
        if re.match(a, q): return b
    return q
def short(r):
    m = re.search(r"(not agreed to|agreed to|not sustained|sustained|rejected|failed|passed|confirmed|not invoked|invoked|adopted)\b", r["result"], re.I)
    return m[1] if m else r["result"]
def tickets(R_, n):
    """Vote cards: one bar, yes votes from the left and no votes from the right, each split by who cast them."""
    out = ""
    for r in R_[:-n-1:-1]:
        a = about(r); C = Counter((v[4], v[2] if v[2] in "DR" else "I") for v in r["v"]); k, words, t = needed(r)
        P = {v: [(p, C[v, p]) for p in "DIR" if C[v, p]] for v in ("Yea", "Nay")}; who = lambda v: " · ".join(f"{n_} {p}" for p, n_ in P[v]) or "none"
        bar = "".join(f'<i class="p{p}{" no" if v == "Nay" else ""}" style="width:{100*n_/t:.2f}%"></i>' for v in P for p, n_ in P[v]) if t else ""
        out += f'<a class="tk" href="{VU(r)}"><span class="row"><time datetime="{r["date"]}">{sdate(r["date"])}</time><b class="res {outcome(r)}">{e(short(r))}</b></span><strong title="{e(a)}">{e(a)}</strong><small class="q">{" · ".join(x for x in (bill(r, False) if r["bill"] else "", e(ask(r))) if x)}</small>' + (f'<span class="cnt"><span class="yy"><b>{cnt(r, "Yea")}</b> yea</span><span class="nn"><b>{cnt(r, "Nay")}</b> nay</span><i class="vb">{bar}{f'<em style="left:{100*k/t:.1f}%"></em>' if k else ""}</i><small class="sy">{who("Yea")}</small><small class="sn">{who("Nay")}</small></span>' if t else '<span class="cnt">Not a yes or no vote</span>') + f'<small class="nd">{words}</small></a>'
    return f'<div class="tks" tabindex="0" aria-label="Votes, newest first">{out}</div>'
def feed(R_, n, cut=150, id=""):
    """Vote rows, newest first. Same row everywhere: date, title, bill, count, result."""
    out = ""
    for r in R_[:-n-1:-1]:
        y, k = cnt(r, "Yea"), cnt(r, "Nay"); t = y + k; o = outcome(r); a = about(r)
        out += f'<li data-o="{o}" data-m="{abs(y-k) if t else 999}"><a href="{VU(r)}"><time datetime="{r["date"]}">{sdate(r["date"])}</time><span class="what">{e(a[:cut])}{"…" if len(a) > cut else ""}<small>{(bill(r, False) + " · ") if r["bill"] else ""}{e(r["q"])}{" · " + rule(r)[1].lower() if rule(r)[1] and "majority" not in rule(r)[1] else ""}</small></span><span class="yn">{sides(r, rule(r)[0]) if t else '<span class="num">Not a yes or no vote</span>'}</span><b class="res {o}">{e(r["result"])}</b></a></li>'
    return f'<ol class="feed"{f' id="{id}"' if id else ""}>{out}</ol>'
def vote_pages():
    byid = {x["b"]: x for x in M + SENS + FORMER}
    for r in OLDR + ROLLS + SV["rolls"]:
        Gv = defaultdict(list); C = Counter()
        for b, nm, p, s, v in r["v"]: Gv[v].append((b, nm, p, s)); C[v, p] += 1
        order = sorted(Gv, key=lambda v: ({"Yea": 0, "Nay": 1, "Present": 8, "Not Voting": 9}.get(v, 2), v)); ps = [p for p in "DRI" if any(C[v, p] for v in Gv)]
        PN = {"D": "Democrats", "R": "Republicans", "I": "Independents"}
        tot = table("<th>Vote</th>" + "".join(f"<th class=n>{PN[p]}</th>" for p in ps) + "<th class=n>Total</th>", [f"<tr><td>{e(v)}</td>" + "".join(f'<td class="n">{C[v, p]}</td>' for p in ps) + f'<td class="n"><b>{len(Gv[v])}</b></td></tr>' for v in order], sort=False)
        who = "".join(f'<section class="card"><h2>{e(v)} ({len(Gv[v])})</h2><ul class="names">' + "".join(f"<li>{f'{mini(byid[b])}<a href="{byid[b]["url"]}">{e(nm)}</a>' if b in byid else e(nm)} <span>{p}, {s}</span></li>" for b, nm, p, s in Gv[v]) + "</ul></section>" for v in order)
        page(VU(r), f"{r['ch']} roll call {r['n']}, {r['y']}: {about(r)[:80]}", f"How every {'senator' if r['ch'] == 'Senate' else 'House member'} voted: {about(r)[:110]}", f'<p class="crumb"><a href="/votes/">Votes</a></p><h1 class="vt">{e(about(r)[:260])}</h1><p class="lede">{(bill(r) + ". ") if r["bill"] else ""}{e(r["q"])}. {day(D(r["date"]))}. Result: {e(r["result"])}.</p><section class="card"><h2>Totals</h2>{f'<div class="big2">{sides(r, rule(r)[0])}</div><p class="src">{rule(r)[1]}</p>' if cnt(r, "Yea") + cnt(r, "Nay") else ""}{tot}<p>{"Most Democrats voted one way and most Republicans the other." if r["pl"] else ""}</p><p class="src">{(S_SV if r["c"] == CONGRESS else SRCS(r["c"])[1]) + f" Senate roll call {r['n']}, {r['y']}." if r["ch"] == "Senate" else f'Source: Office of the Clerk, <a href="https://clerk.house.gov/Votes/{r["y"]}{r["n"]}">roll call {r["n"]}, {r["y"]}</a>.'}</p></section>{who}')
    past = lambda ch: "".join(f' <a href="/votes/{"senate/" if ch == "Senate" else ""}{c}/">{nth(c)} Congress ({G.span(c)})</a>' for c in sorted(OLD, reverse=True))
    for ch, R_, u, src, c in [("House", ROLLS, "/votes/", S_ROLL, CONGRESS), ("Senate", SV["rolls"], "/votes/senate/", S_SV, CONGRESS)] + [z for c, o in OLD.items() for z in (("House", o["rolls"], f"/votes/{c}/", SRCS(c)[0], c), ("Senate", o["senate"]["rolls"], f"/votes/senate/{c}/", SRCS(c)[1], c))]:
        other = '<a href="/votes/senate/">Senate votes</a>' if ch == "House" else '<a href="/votes/">House votes</a>'
        page(u, f"Every {ch} vote {THIS if c == CONGRESS else f'in the {nth(c)} Congress'} and how each member voted | MemberSpending", f"Every {ch} roll call vote of the {nth(c)} Congress, with how each member voted.", f'<p class="crumb">Roll call · {nth(c)} Congress</p><h1>{ch} votes</h1><p class="lede">All {len(R_)} roll call votes, newest first. Open one to see how everyone voted. Looking for {other}?{" Earlier:" + past(ch) if OLD and c == CONGRESS else ""}</p><div class="tools"><input class="fin" id="vf" type="search" placeholder="Filter by topic or bill, such as defense or H.R. 1" aria-label="Filter votes by topic or bill"><div class="chips" id="vb"><button type="button" data-f="" aria-pressed="true">All</button><button type="button" data-f="ok" aria-pressed="false">Passed</button><button type="button" data-f="bad" aria-pressed="false">Failed</button><button type="button" data-f="close" aria-pressed="false" title="Decided by 10 votes or fewer">Close calls</button></div></div><section class="card">{feed(R_, len(R_), 400, "vl")}</section><p class="src"><span id="vn" role="status">Showing all {len(R_)}.</span> Green is Yea, red is Nay. Close calls were decided by 10 votes or fewer. {src}</p>')
    for x in M + SENS + FORMER:
        L = MV[x["b"]][::-1]
        if L: page(x["url"] + "votes/", f'How {x["name"]} voted: every roll call {SINCE}', f'All {len(L)} roll call votes by {x["name"]}, {x["party"]}, {x["dist"]}.', f'<p class="crumb"><span class="cellm in">{face(x)}{link(x)}</span></p><h1>How {e(x["name"])} voted</h1><p class="lede">All {len(L)} roll calls {SINCE} while in office, newest first.</p><section class="card"><div class="filter" style="margin-top:0"><label class="k" for="f">Filter by topic, bill or vote</label><input id="f" data-for="t" type="search"></div>{table(VHEAD, [vrow(x, r, v) for r, v in L], "t")}<p>{MISS}</p><p class="src">{S_SV if x["sen"] else S_ROLL}</p></section>', tint=tc(x))
# party animals: a pose is used only when both parties have it, so neither side ever shows one the other lacks
POSES = [""] + sorted(k for f in (ROOT / "src/art").glob("donkey-*-l.webp") if (k := f.name[6:-7]) and (ROOT / f"src/art/elephant{k}-l.webp").exists())
def animal(a, pose=0, big=False):
    k = pose % len(POSES); l = "-l" if big else ""
    return f'<span class="ani {a}{" big" if big else ""}" data-poses="{",".join(POSES)}" data-i="{k}"><img src="/art/{a}{POSES[k]}{l}.webp" alt=""{" loading=lazy" if big else ""}></span>'
# symbols for staff titles: one small file, used by name
JOB = {"chief-of-staff": "M8 5H5v16h14V5h-3M9 3h6v4H9zM8.500 13.500l2.500 2.500 5-5", "legislative-director": "M14 4l6 6-4 4-6-6zM12.500 11.500L4 20M12 21h9", "legislative-assistant": "M11 21H5V3h8l5 5v2M13 3v5h5M8.500 12h5M8.500 16h2M14 21v-2.500l5.500-5.500 2.500 2.500-5.500 5.500z",
    "legislative-correspondent": "M3 6h18v13H3zM3 7l9 7 9-7", "communications-director-press-secretary": "M4 10v5h4l9 4V6l-9 4zM8 15l1.500 5H12M20.500 10v5", "scheduler": "M4 6h16v15H4zM4 11h16M8 3v5M16 3v5M8 15h2M14 15h2",
    "district-director": "M12 21s-7-6-7-11a7 7 0 0 1 14 0c0 5-7 11-7 11zM12 7.500a2.500 2.500 0 1 0 0 5 2.500 2.500 0 1 0 0-5z", "state-director": "M6 21V4M6 5h13l-3 4 3 4H6", "caseworker-constituent-services": "M3 4h12v9H8l-3 3v-3H3zM18 9h3v8h-2v3l-3-3h-5",
    "field-representative": "M12 21V3M12 5h7l2 2.500-2 2.500h-7M12 12H5l-2 2.500L5 17h7", "staff-assistant": "M5 4h4l2 5-2.500 1.500a11 11 0 0 0 5 5L15 13l5 2v4a1 1 0 0 1-1 1C11 20 4 13 4 5a1 1 0 0 1 1-1z", "operations-director": "M4 7h9M17 7h3M15 5a2 2 0 1 0 0 4 2 2 0 1 0 0-4zM4 17h3M11 17h9M9 15a2 2 0 1 0 0 4 2 2 0 1 0 0-4z",
    "office-manager": "M8 11a4 4 0 1 0 0 8 4 4 0 1 0 0-8zM11 12l9-9M16 7l3 3", "counsel": "M12 3v18M7 21h10M5 6h14M5 6l-3 7h6zM19 6l-3 7h6z"}
def ji(g, c="ji"): return f'<svg class="{c}" viewBox="0 0 24 24" aria-hidden="true"><use href="/art/jobs.svg#{slug(g)}"/></svg>' if slug(g) in JOB else ""
def seats_svg(rows, r):
    """A plain half circle of seats: many small ones for the House, fewer big ones for the Senate."""
    o = "".join(f'<circle cx="{60+R_*math.cos(math.pi*i/(n-1)):.1f}" cy="{62-R_*math.sin(math.pi*i/(n-1)):.1f}" r="{r}"/>' for R_, n in rows for i in range(n))
    return f'<svg viewBox="0 0 120 68">{o}</svg>'
# maps
def proj(keys, W=640, H=460):
    P = [q for k in keys for ring in SHAPES[k] for q in ring]
    x0, x1, y0, y1 = min(p[0] for p in P), max(p[0] for p in P), min(p[1] for p in P), max(p[1] for p in P)
    c = math.cos(math.radians((y0 + y1) / 2)); s = min(W / ((x1 - x0) * c), H / (y1 - y0)); w, h = (x1 - x0) * c * s, (y1 - y0) * s
    def path(k):
        out = ""
        for ring in SHAPES[k]:
            pts = []
            for a, b in ring:
                q = (round((a - x0) * c * s, 1), round((y1 - b) * s, 1))
                if not pts or abs(q[0] - pts[-1][0]) + abs(q[1] - pts[-1][1]) >= 1: pts.append(q)
            if len(pts) > 2: out += "M" + "L".join(f"{a:g} {b:g}" for a, b in pts) + "Z"
        return out
    return w, h, path
def state_map(s, ds):
    ds = [d for d in ds if d in SHAPES]
    if not ds: return ""
    w, h, path = proj(ds)
    return f'<svg class="map" viewBox="-2 -2 {w+4:.0f} {h+4:.0f}" role="group" aria-label="District map of {STATES[s]}">' + "".join(f'<a href="{BY[d]["url"] if d in BY else f"/district/{d}/"}" aria-label="{d}"><title>{d}: {e(BY[d]["name"]) + ", " + BY[d]["party"] if d in BY else "vacant"}</title><path d="{path(d)}"/></a>' for d in ds) + "</svg>"
def dist_map(d):
    if d not in SHAPES: return ""
    w, h, path = proj([d], 520, 380)
    return f'<section class="card"><h2>District outline</h2><svg class="map one" viewBox="-2 -2 {w+4:.0f} {h+4:.0f}" role="img" aria-label="Outline of {d}"><path d="{path(d)}"/></svg><p class="src">Source: U.S. Census Bureau, {nth(N)} Congress districts. Simplified shape.</p></section>'

NEWL = " New district lines take effect in nine states on January 3, 2027." if N == 119 else f" District lines in {' and '.join(', '.join(STATES[s] for s in sorted(REDRAWN)).rsplit(', ', 1))} changed on January 3, {G.y0(N)}." if REDRAWN else ""
# ---------- trust pages: /about/, /how-we-count/, /corrections/, and the small check and report links on member pages
from urllib.parse import quote
HELLO = "hello@memberspending.com"
CHK = {"spending": "house-spending", "staff": "house-staff-pay", "vendors": "house-vendors", "votes": "votes", "bills": "bills", "awards": "awards", "campaign": "campaign", "service": "time"}
SCHK = {"spending": "senate-spending", "staff": "senate-spending"}   # Senate pay by title is explained in the Senate spending part
def report(path, what="", nid="", src="", pt=""):
    """mailto with the page address in the subject and body; works with no script. app.js only adds a GA4 event (report_problem, no visitor data)."""
    s = f"Problem on memberspending.com{path}" + (f" ({what})" if what else ""); b = f"Page: {URL}{path}\n" + (f"Number: {nid}\n" if nid else "") + "\nWhat looks wrong:\n"
    return f'<a class="report" href="mailto:{HELLO}?subject={quote(s)}&amp;body={quote(b)}"{f" data-id={nid}" if nid else ""}{f" data-src={src}" if src else ""}{f" data-pt={pt}" if pt else ""}>Report a problem</a>'
def check_links(x, id, label):
    """' How we count this · Report a problem', added at the end of a section's source line."""
    a = (SCHK if x["sen"] else {}).get(id) or CHK.get(id)
    if not a: return ""
    per = {"spending": H if x["sen"] else x.get("qq") or Q, "staff": H if x["sen"] else x.get("qq") or Q, "vendors": x.get("qq") or Q, "votes": f"c{CONGRESS}", "bills": f"c{CONGRESS}", "awards": f"fy{FY}", "campaign": f"cy{G.CYCLE}", "service": ""}[id]
    nid = f'{x["code"]}-{id}' + (f"-{per}" if per else ""); src = {"house-spending": "sod", "house-staff-pay": "sod", "house-vendors": "sod", "senate-spending": "senate-report", "senate-staff-pay": "senate-report", "votes": "voteview" if x["sen"] else "clerk", "bills": "govinfo", "awards": "usaspending", "campaign": "fec", "time": "congress-legislators"}[a]
    return f' <a href="/how-we-count/#{a}">How we count this</a> · {report(x["url"] + "#" + id, label, nid, src, "senator" if x["sen"] else "member")}'
# ---------- Check this number (plan v30): a small check button in each box at the top of a member page opens a panel
# (native popover, no script needed) with the official source, the exact file and where in it, the period, the day we
# downloaded it, one line on how we added it up, and a button to the official record.
SODSRC = J(RAW / "sod/sources.json") if (RAW / "sod/sources.json").exists() else {}
SOSSRC = {r["file"]: r for r in csv.DictReader(open(LK / "senate_sos_sources.csv", encoding="utf8"))}
SOD_PAGE = "https://www.house.gov/the-house-explained/open-government/statement-of-disbursements"
CK_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="M8.3 11.2l1.9 1.9 3.6-3.7M16 16l4.5 4.5"/></svg>'
def iso(d): return day(dt.date.fromisoformat(d)) if d else ""
def qrange(q): s_ = qstart(q); e_ = dt.date(s_.year + (s_.month == 10), (s_.month + 2) % 12 + 1, 1) - dt.timedelta(1); return f"{day(s_)} to {day(e_)}"
def hrange(h): s_ = hstart(h); return f"{day(s_)} to {day(dt.date(s_.year + (s_.month == 10), 3 if s_.month == 10 else 9, 31 if s_.month == 10 else 30))}"
def check_facts(x, v, f, LAST, CC):
    """{box key: (rows, links, how-we-count anchor, number id part, source id)}. Only facts we really have; a box with none gets no button."""
    F = {}; pages_ = lambda L: ", ".join(str(p_) for p_ in L)
    if x["sen"] and x["sh"]:
        P_ = x["ss"]["half"][H].get("pages") or []
        if P_:
            docs = {}; [docs.setdefault(fl, []).append((pg, fy, amt)) for fl, pg, fy, amt in P_]
            where = " · ".join(f'{SOSSRC[fl]["document"]}{", " + SOSSRC[fl]["part"] if SOSSRC[fl]["part"] else ""}, PDF page{"s" if len(L) > 1 else ""} {pages_(sorted(p_ for p_, *_ in L))}' for fl, L in docs.items() if fl in SOSSRC)
            acc = "; ".join(f"funding year {fy}: {usd(amt)}" for _, _, fy, amt in sorted(P_, key=lambda r: r[2]))
            fl0, pg0 = max(P_, key=lambda r: r[2])[:2]; src_ = SOSSRC.get(fl0, {})
            base = [("Source", "Report of the Secretary of the Senate, published twice a year by the Senate"), ("Where", where), ("Period", hrange(H)), ("Downloaded", iso(src_.get("pulled")))]
            link_ = [(f'{src_["url"]}#page={pg0}', "Open the official PDF at this page")] if src_ else []
            F["office"] = (base + [("Office accounts", acc), ("How we added it up", 'We add the "Organization totals" line on each of the office\'s account pages, one account per funding year.')], link_, "senate-spending", H, "senate-report")
            F["staff"] = (base + [("How we added it up", 'We add the "Net Payroll Expenses" line on the same pages.')], link_, "senate-spending", H, "senate-report")
    elif not x["sen"] and x.get("q"):
        qq = x.get("qq") or Q; d_ = SODSRC.get(f"{qq}_detail.csv", {}); s_ = SODSRC.get(f"{qq}_summary.csv", {}); L_ = x["q"].get("lines", {}); sm = x["q"].get("sum")
        base = [("Source", "U.S. House Statement of Disbursements, published by the House each quarter"), ("Period", qrange(qq)), ("Downloaded", iso(d_.get("pulled")))]
        link_ = [(d_["url"], "Open the House file (CSV)")] if d_ else []
        link_ += [(SOD_PAGE, "The House's disbursement page")]
        if a_ := L_.get("all"):
            r_ = [("File", f"{qn(qq)} detail file, every payment"), ("Where", f'{a_[2]:,} payment rows of the office budget, lines {a_[0]:,} to {a_[1]:,}' + (f', office listed as "{sm[2]}"' if sm else ""))]
            if sm:
                o_ = x["q"].get("older", 0); tie = abs(sm[1] + o_ - x["q"]["total"]) < 1
                r_.append(("House's own total", f'{qn(qq)} summary file, line {sm[0]:,}: {usd(sm[1])}' + (f', plus {usd(o_)} of bills charged to earlier years, which the summary file leaves out' if o_ else "") + (f' = {usd(x["q"]["total"])}' if tie and o_ else "")))
            F["office"] = (base[:1] + r_ + base[1:] + [("How we added it up", "Every payment from the office budget (the Members' Representational Allowance) in the quarter, including bills from earlier years. The member's own salary and the intern allowance are not included.")], link_, "house-spending", qq, "sod",
                           {"q": qq, "lines": f"{a_[0]}-{a_[1]}", **({"sum": f"{sm[0]}:{sm[1]:.2f}", "org": sm[2]} if sm else {})})   # read back by checks.py against the House files
        if a_ := L_.get("staff"):
            F["staff"] = (base[:1] + [("File", f"{qn(qq)} detail file, every payment"), ("Where", f"{a_[2]:,} staff pay rows, lines {a_[0]:,} to {a_[1]:,}")] + base[1:] + [("How we added it up", "Every staff pay row (budget codes beginning 11 and 12, personnel pay and benefits) of the office budget in the quarter. Staff names are in the House file but are never shown here.")], link_, "house-staff-pay", qq, "sod")
    if v and v["held"]:
        rc = [("Source", "Office of the Clerk, U.S. House: roll call vote files" if not x["sen"] else "Voteview, a public database of every congressional roll call vote")]
        mine = [(x["url"] + "votes/", "Every vote by this member, here")]
        off = [("https://clerk.house.gov/Votes", "The Clerk's roll call votes")] if not x["sen"] else [("https://voteview.com/", "Voteview")]
        rc += [("Period", f"{nth(CC)} Congress, through {day(D(LAST))}"), ("Updated", "Every morning")]
        F["missed"] = (rc + [("Count", f'Recorded Not Voting in {v["missed"]:,} of the {v["held"]:,} roll calls held while in office'), ("How we added it up", "Every roll call counts, quorum calls included. Reasons for missed votes are not in the record.")], mine + off, "votes", f"c{CC}", "voteview" if x["sen"] else "clerk")
        if v["pl"]: F["party"] = (rc + [("Count", f'Voted with their own party\'s majority in {v["pl_with"]:,} of {v["pl"]:,} party-line votes'), ("How we added it up", "A party-line vote is one where most Democrats voted one way and most Republicans the other.")], mine + off, "votes", f"c{CC}", "voteview" if x["sen"] else "clerk")
    if f and f["raised"] > 0:
        F["raised"] = ([("Source", "Federal Election Commission, candidate summary file"), ("Period", f'{G.CYCLE - 1} to {G.CYCLE} election cycle' + (f', reports through {f["through"]}' if f.get("through") else "")), ("Updated", "Every Monday, and daily after FEC filing deadlines"), ("How we added it up", "Total receipts the campaign reported to the FEC. This is private campaign money, not taxpayer money.")], [(f'https://www.fec.gov/data/candidate/{f["id"]}/', "This candidate on fec.gov")], "campaign", f"cy{G.CYCLE}", "fec")
    F["salary"] = ([("Source", "Pay rates set by law since 1969 (Congressional Research Service report 97-1011); terms from the congress-legislators public data"), ("Period", f'{x["first"].year} to {"leaving office" if x["left"] else "today"}, {x["yrs"]:.1f} years'), ("How we added it up", "Every day served at the pay rate in effect that day, rounded to the nearest $1,000. Salary only: no benefits, pension or outside income.")], [], "time", "", "congress-legislators")
    return F
def check_ui(x, key, label, value, fact):
    """(button, panel) for one box."""
    rows, links, anchor, per, src, *dd = fact; i = f"ck-{key}"; nid = f'{x["code"]}-check-{key}' + (f"-{per}" if per else "")
    btn = f'<button type="button" class="chk" popovertarget="{i}" aria-label="Check this number: {e(label)}" data-id="{nid}" data-src="{src}">{CK_ICON}</button>'
    dl = "".join(f"<dt>{e(k)}</dt><dd>{e(v_)}</dd>" for k, v_ in rows if v_)
    ls = "".join(f'<a class="ckgo" href="{e(u)}"{"" if u.startswith("/") else " target=_blank rel=noopener"}>{e(t)}</a>' for u, t in links)
    pt = "senator" if x["sen"] else "member"
    data = "".join(f' data-{k}="{e(str(v_))}"' for k, v_ in (dd[0] if dd else {}).items())
    panel = f'<div class="ckp" id="{i}" popover role="dialog" aria-labelledby="{i}-h"{data}><div class="ckh"><h2 id="{i}-h">Check this number</h2><button type="button" class="ckx" popovertarget="{i}" popovertargetaction="hide" aria-label="Close">×</button></div><p class="ckv"><span>{e(label)}</span><b>{value}</b></p><dl>{dl}</dl>{f"<p class=cklinks>{ls}</p>" if ls else ""}<p class="ckfoot"><a href="/how-we-count/#{anchor}">How we count this</a> · {report(x["url"], label, nid, src, pt)}</p></div>'
    return btn, panel
def corrections():
    p = LK / "corrections.csv"
    return sorted(csv.DictReader(open(p, encoding="utf8")), key=lambda r: r["date"], reverse=True) if p.exists() else []
def trust_pages():
    q = QS[-1]; y = q[:4]; F = [x for x in M if x["sod"].get(q) and x["start"] <= qstart(q) + dt.timedelta(3)]; havg = st.mean(x["sod"][q]["total"] for x in F)
    yper = f"Jan–{MON[q[5]][-3:]} {y}"; YF = [v for m in M if m["start"] <= dt.date(int(y), 1, 3) and (v := SOD["ytd"].get(m["b"]))]; yavg = st.mean(YF)
    fy = H[:4]; SBUD = [x for x in SENS if x["sh"] and (bd := x["ss"].get("budget", {}).get(fy)) and bd.get("auth")]; sav = st.mean(x["sh"]["total"] for x in SF)
    hv, sv_ = sum(VOTES["count"].values()), len(SV["rolls"]); SC = J(BLD / "staff_count.json")
    dd = re.findall(r"\b(\d\d)-(\d\d)\b", re.search(r'case "\$M" in ([^)]*)\)', (ROOT / "scripts/daily.sh").read_text())[1])
    days = " and ".join(ordn(int(d)) for d in sorted({d for _, d in dd})); months = ", ".join(sorted({dt.date(2000, int(d), 1).strftime("%B") for d, _ in dd}, key=lambda m: dt.datetime.strptime(m, "%B").month))
    rmed = st.median(FEC[x["b"]]["raised"] for x in M if FEC.get(x["b"], {}).get("raised", 0) > 0); trav = st.mean(x["sod"][q]["cats"].get("Travel", 0) for x in F)
    pay0 = next(csv.DictReader(open(LK / "member_pay_history.csv")))["effective"][:4]
    crumb = '<p class="crumb"><a href="/how-it-works/">Rulebook</a></p>'
    # /how-we-count/
    S = lambda id, h2, body, c="": f'<section class="card{" " + c if c else ""}" id="{id}"><h2>{h2}</h2>{body}</section>'
    hs = S("house-spending", "House office spending", f'<p>From the U.S. House Statement of Disbursements, published by the House each quarter as files of every payment from each office. This site loads {len(QS)} quarters, {qn(QS[0])} to {qn(q)}.</p><p>An office\'s number for a quarter is every payment from its office budget (the Members\' Representational Allowance) paid in that quarter, including bills from earlier years. The member\'s own salary and the separate intern allowance are not included. Each payment is put in one of {len(CATS)} categories by its budget code; the <a href="/how-it-works/">rulebook</a> says what each one covers.</p><p>"Charged to the {y} allowance so far" is the year-to-date amount printed in the House summary file for {yper}.</p><p class="src">Official source: <a href="https://www.house.gov/the-house-explained/open-government/statement-of-disbursements">house.gov, Statement of Disbursements</a>.</p>')
    ha = S("house-average", "House average", f'<p>The House average counts only members who were in office for the whole period, so a member who started late does not pull it down. For {qn(q)} that is {len(F)} offices, with an average of {usd(havg)}.</p><p>On share cards the period is the year so far, {yper}, and the average uses the {len(YF)} members in office since January 3, {y}: {usd(yavg)}, shown as {cash(yavg)}.</p><p>House allowances differ from office to office, mainly by distance from Washington, local rent and the number of home addresses, but they are close enough that one House average is a fair guide. House offices are compared only with House offices.</p>')
    hp = S("house-staff-pay", "House staff pay and team size", f'<p>Staff pay is the total paid to an office\'s staff in the quarter. "People on payroll" counts everyone the office paid as staff at any point in the quarter, including part-time and shared employees, and not counting paid interns.</p><p>Pay by title uses the highest regular pay for someone who held that title for the whole quarter, between {usd(FLOOR)} and {usd(cap(q))} for the quarter. Annual rate is quarter pay times four. A title is ranked only if at least 50 offices have it. The <a href="/how-it-works/">rulebook</a> lists everything left out.</p>')
    hvn = S("house-vendors", "Top vendors", '<p>The companies and organizations an office paid the most in the quarter, as the House names them. Payments to private individuals (staff, and people paid back for costs) are left out, and their names are never shown.</p>')
    cnt = S("staff-count", "House staff count", f'<p>Our own count of everyone the House paid as staff in the last month of a quarter: {SC["latest"]["total"]:,} people in {dt.date.fromisoformat(SC['latest']['month'] + '-01'):%B %Y}, {SC["latest"]["by_type"]["member"]:,} of them in {SC["latest"]["member_offices"]} member offices (about {SC["latest"]["avg_per_member_office"]} each). A person paid on any day of that month counts once, and someone paid by two offices under the same name and title counts once. Interns and one-time payments are left out. Names are used only while counting and are never saved.</p>') if SC else ""
    ss = S("senate-spending", "Senate office spending", f'<p>From the Report of the Secretary of the Senate, a PDF the Senate publishes twice a year. Senate PDFs are added by hand, because senate.gov does not allow automated downloads. The newest report here covers {hn(H)}.</p><p>An office\'s number is everything its office account paid in those six months. The Senate average uses the {len(SF)} senators in office for the whole period: {usd(sav)}. Senate budgets are set mostly by state population and distance from Washington, so senators are compared only with senators, never with House members.</p><p>Senate pay by title uses people who held a title for the whole six months, between {usd(SFLOOR)} and {usd(SCAP)}. People on payroll counts everyone paid in the period, not counting interns.</p><p class="src">Official source: <a href="https://www.senate.gov/legislative/common/generic/report_secsen.htm">senate.gov, Report of the Secretary of the Senate</a>.</p>')
    sb = S("senate-budget", "Senate office budget", f'<p>Unlike the House, the Senate report prints each office\'s own budget for the fiscal year (October to September), what was spent and what is left. "Office budget" on a senator\'s card is that senator\'s own budget for fiscal year {fy} (October {int(fy) - 1} to September {fy}). It is shown for {len(SBUD)} senators; when the report has no budget for an office, it is left off.</p>')
    vt = S("votes", "Votes", f'<p>House votes come from the roll call files of the Office of the Clerk, U.S. House: {hv:,} roll calls of the {nth(CONGRESS)} Congress through {day(D(VOTES["last"]))}. Senate votes come from Voteview, a public research database: {sv_:,} roll calls through {day(D(SV["last"]))}.</p><p>Missed votes counts every roll call, quorum calls included, where the member is recorded as Not Voting while in office. A member is ranked only after at least {NV["H"]} House votes ({NV["S"]} in the Senate) were held while they were in office. Delegates vote only in some proceedings and are not ranked.</p><p>A party-line vote is one where most Democrats voted one way and most Republicans the other. Independents count with the party they caucus with for these votes only. Not Voting and Present are left out of the share.</p><p>When a new Congress starts, votes and bills stay on the last one, labeled, until each chamber has held {G.ENOUGH} votes.</p>')
    bi = S("bills", "Bills", f'<p>From GovInfo bill status files, updated {day(D(BILLS["updated"]))}: bills and joint resolutions (H.R. and H.J.Res. in the House, S. and S.J.Res. in the Senate) where the member is the lead sponsor, those that passed their chamber, those that became law, and the bills they cosponsored.</p>')
    aw = S("awards", "Federal awards", f'<p>From USAspending.gov: grants, contracts and loans that federal agencies awarded to people, businesses and governments in a district, by place of performance, for fiscal years {FY - 4} to {FY} (October to September). Loans are counted at their cost to the government, as USAspending.gov reports them. Delegates show their whole territory.</p><p>Awards are decided by agencies, not by members. When district lines change, USAspending.gov keeps the old lines for a while, so districts with new lines show a note instead of totals.</p>')
    cp = S("campaign", "Campaign money", f'<p>From the Federal Election Commission candidate summary file for the {G.CSPAN} election cycle. Raised is the campaign\'s total receipts; spent and cash on hand come from the same file, with each campaign\'s own "reports through" date. Debts owed by the campaign come from that file too. The split is individuals, PACs and other committees, the candidate (money and loans), party committees, and the rest.</p><p>Small and larger donations are the unitemized and itemized individual totals in the FEC committee summary file, added up over the campaign\'s own committees. Unitemized means people who gave $200 or less in total; campaigns report them as one sum with no names. We show the two totals only when they add up to the individual total in the candidate file, and say n/a otherwise. Shares on the <a href="/campaign-money/">campaign money lists</a> are of all money the campaign raised. In the bars on a member page, amounts of a million dollars or more are shown in short form, such as $1.3M.</p><p>Past cycles come from the same candidate summary file for each earlier two-year cycle, matched by the member\'s FEC candidate IDs, so they can include a campaign for another federal office. When one campaign is filed under two candidate IDs, it is counted once.</p><p>Top PACs are direct contributions from PACs to the campaign, from the FEC\'s committee contributions file. Individual donors are never named, and the files that list them are never downloaded. Campaign money is private, not taxpayer money, and it is kept apart from office spending.</p><p class="src">Official source: <a href="https://www.fec.gov/data/">fec.gov</a>; each member page links to its own campaign there.</p>')
    tm = S("time", "Time in office, salary and age", f'<p>Terms and birthdays come from the congress-legislators public data. Age is on {day(TODAY)}.</p><p>Estimated total salary adds up every day served at the pay rate in effect that day, from rates set by law since {pay0} (Congressional Research Service report 97-1011). Speaker and party leader pay is counted from 2009 on. It is an estimate of salary only: benefits, pensions and outside income are not included. It is rounded to the nearest $1,000.</p>')
    rd = S("rounding", "Rounding", f'<p>Office spending and staff pay are rounded to the whole dollar. Larger totals such as awards and campaign money are shown in millions with one decimal: the median House campaign this cycle raised {usd(rmed)}, shown as {big(rmed)}. Share cards and the summary boxes at the top of member pages use short forms, one decimal for millions and none for thousands: {usd(yavg)} is shown as {cash(yavg)}, and the average House office travel for {qn(q)}, {usd(trav)}, as {cash(trav)}. Percentages have one decimal.</p><p>Change from a year ago compares the same period a year earlier and only for offices open in both. Up or down is not good or bad.</p>', "pale")
    lo = S("left-out", "What we leave out, and why", '<ul><li><b>Staff names.</b> They are in the House and Senate files, but this site is about members, not their staff. Names are used only while adding up and are never saved or shown.</li><li><b>Private donors.</b> Only PACs and totals are shown, never a person\'s name or address.</li><li><b>Payments to private individuals</b> in vendor lists, for the same reason.</li><li><b>Washington office space</b>, which the House provides and does not bill to the office.</li><li><b>The member\'s own salary</b>, which is paid separately from the office budget.</li><li><b>Reasons for missed votes</b>, because the record does not give them.</li></ul><p>Office spending, federal awards and campaign money are three separate kinds of money, and nothing here suggests one caused another. Missing numbers say "no report yet" or "n/a", never $0.</p>')
    ck = S("checks", "How we check the numbers", '<p>Every build adds up each office\'s payments and compares them with the House\'s own summary file. The build stops, and nothing is published, if the House-wide totals differ by more than 1% or if more than five offices differ by more than 1%. A second program, written separately, reads the government files again with exact decimal math and compares them with the totals printed in those files and with the numbers on the finished pages; if they do not match, nothing is published. Another check reads every page for staff names and for loaded words.</p>')
    lim = S("limits", "Known limits", f'<ul><li>The House reports bills when they are paid, so one quarter can include rent, mail or equipment from months earlier.</li><li>Senate reports come twice a year and only as PDFs. For a few offices, the staff rows in the PDF do not add up exactly to the payroll total printed in the same report.</li><li>Someone who moved from the House to the Senate shows only their Senate record.</li><li>Jobs and education come from Wikidata, which can be wrong or incomplete.</li><li>ZIP results use Census areas that approximate ZIP codes.</li></ul>')
    sch = S("schedule", "How often it updates", f'<p>Every morning: members, photos, votes and bills. Every Monday: campaign money, federal awards, agencies and Wikidata. Campaign money is also reloaded every day for {SCHED.FEC_DAYS} days after each FEC filing deadline. House spending: checked on the {days} of {months}, and every day once a new report is due until it arrives, since the House publishes each quarter within 60 days of its end. Senate spending: when the Senate publishes a new report. A new version goes online when the data changed, and every Monday.</p>')
    nav_ = [("house-spending", "House spending"), ("house-average", "House average"), ("house-staff-pay", "Staff pay"), ("senate-spending", "Senate spending"), ("senate-budget", "Senate budget"), ("votes", "Votes"), ("bills", "Bills"), ("awards", "Awards"), ("campaign", "Campaign money"), ("time", "Time and salary"), ("rounding", "Rounding"), ("left-out", "Left out"), ("checks", "Checks"), ("limits", "Limits"), ("schedule", "Updates")]
    page("/how-we-count/", "How we count: every number explained | MemberSpending", "Where every number on MemberSpending comes from, which period it covers, how averages and ranks work, what is left out and why.", f'{crumb}<h1>How we count</h1><p class="lede">Every number on this site comes from a government file and says which period it covers. Here is how each one is added up.</p><nav class="chips" aria-label="Jump to">{"".join(f"<a href=#{i}>{l}</a>" for i, l in nav_)}</nav><div class="how" style="margin-top:16px">{hs}{ha}{hp}{hvn}{cnt}{wh_count()}{ss}{sb}{vt}{bi}{aw}{cp}{tm}{rd}{lo}{ck}{lim}{sch}</div><section class="card"><h2>Found a number that looks wrong?</h2><p>{report("/how-we-count/", pt="how-we-count")}. Tell us the page and the number, and we will check it against the official file. Fixes are listed on the <a href="/corrections/">corrections page</a>.</p></section>')
    # /about/
    page("/about/", "About MemberSpending | MemberSpending", "Who runs MemberSpending, what it shows, the rules it follows and where its numbers come from.", f'''{crumb}<h1>About MemberSpending</h1><p class="lede">What every member of the U.S. House and Senate spends on their office, how they vote, their bills, campaign money and time in office, from the official records.</p><div class="how">
<section class="card" id="who"><h2>Who runs it</h2><p>MemberSpending is built and run by Artivicolab. It is independent: it is not affiliated with the U.S. House, the U.S. Senate, the FEC, USAspending.gov or the White House, and it uses no official seals.</p><p>Write to us at <a class="mailus" href="mailto:{HELLO}?subject=MemberSpending" translate="no">{HELLO}</a>.</p></section>
<section class="card" id="what"><h2>What it is</h2><p>One page for each of the {len(M)} House members and {len(SENS)} senators now serving, plus members who left the House or Senate {SINCE if N > G.FIRST else f"during the {nth(N)} Congress"}. Each page shows office spending (taxpayer money), staff pay by title, votes, bills, federal awards to the district, campaign money (private money) and time in office, each with its source and period.</p></section>
<section class="card" id="rules"><h2>Our rules</h2><ul><li>The same words and the same layout for every member and both parties.</li><li>Plain facts, no opinions, no jokes, no loaded words.</li><li>Every number has its source and period, and matches the government file. We never change a number by hand.</li><li>Staff names and private donors\' names are never shown.</li><li>Office spending, federal awards and campaign money are kept apart, and nothing suggests one caused another.</li><li>House offices are compared with House offices, Senate offices with Senate offices.</li></ul></section>
<section class="card" id="sources"><h2>Where the numbers come from</h2><ul class="srcs"><li><b>House office spending:</b> U.S. House Statement of Disbursements.</li><li><b>Senate office spending:</b> Report of the Secretary of the Senate.</li><li><b>House votes:</b> Office of the Clerk, U.S. House.</li><li><b>Senate votes:</b> Voteview.</li><li><b>Bills:</b> GovInfo.</li><li><b>Campaign money:</b> Federal Election Commission.</li><li><b>Federal awards:</b> USAspending.gov.</li><li><b>Members and terms:</b> congress-legislators public data.</li></ul><p><a href="/how-we-count/">How we count every number</a> · <a href="/how-it-works/#privacy">Privacy</a> · <a href="/corrections/">Corrections</a></p></section></div>''')
    # /corrections/
    C = corrections()
    rows = [f'<tr><td class="n" style="text-align:left" data-v="{r["date"].replace("-", "")}">{day(D(r["date"]))}</td><td>{f"<a href={e(r['page'])}>{e(r['page'])}</a>" if r["page"].startswith("/") else e(r["page"])}</td><td>{e(r["what"])}</td></tr>' for r in C]
    updates_page()
    white_house()
    page("/corrections/", "Corrections | MemberSpending", "Every fix to a number shown on MemberSpending, with the date, and how to report a problem.", f'''{crumb}<h1>Corrections</h1><p class="lede">When a number on this site was shown wrong and we fix it, the fix is listed here with its date.</p><section class="card">{table("<th>Date</th><th>Page</th><th>What we fixed</th>", rows, sort=False) if rows else "<p>No corrections yet.</p>"}</section>
<section class="card" id="report"><h2>Report a problem</h2><p>Tell us the page, the number and what looks wrong. We check it against the official file and, if it was wrong, fix the program that made it and list the fix here.</p><p>{report("/corrections/", pt="corrections")}: it opens a new message to {HELLO} in your own email app. There is no form, and nothing is stored.</p></section>''')
# ---------- /white-house/ (plan v30): the president's salary, set by law, and the yearly White House Office staff report.
# data/raw/whitehouse/YEAR.csv is made by scripts/parse_whitehouse.py from the official PDF and has no names. Titles and pay only.
PRES_PAY = 400_000; PRES_LAW = "https://www.govinfo.gov/link/uscode/3/102"   # 3 U.S.C. 102: "compensation in the aggregate amount of $400,000 a year"
WHD = RAW / "whitehouse"
WHCHK = J(LK / "schedule_sources.json")["white-house"]["checked"]   # the day the law text and the report list were last read
WREP = {r["year"]: r for r in csv.DictReader(open(WHD / "reports.csv", encoding="utf8"))} if (WHD / "reports.csv").exists() else {}
WH = {y: [dict(status=r["status"], pay=int(r["salary"]) if r["salary"] != "" else None, title=r["title"]) for r in csv.DictReader(open(WHD / f"{y}.csv", encoding="utf8"))] for y in sorted(WREP)}
for y, L in WH.items():
    if len(L) != int(WREP[y]["rows"]): raise SystemExit(f"CHECK FAILED: data/raw/whitehouse/{y}.csv has {len(L)} rows, reports.csv says {WREP[y]['rows']}")
WBANDS = [(1, 75_000, "Under $75,000"), (75_000, 100_000, "$75,000 to $99,999"), (100_000, 125_000, "$100,000 to $124,999"), (125_000, 150_000, "$125,000 to $149,999"), (150_000, 175_000, "$150,000 to $174,999"), (175_000, 10**9, "$175,000 or more")]
def wstats(L):
    paid = sorted(r["pay"] for r in L if r["pay"])   # people with a salary above $0
    return dict(n=len(L), emp=sum(r["status"] == "Employee" for r in L), det=sum(r["status"] == "Detailee" for r in L), zero=sum(r["pay"] == 0 for r in L), held=sum(r["pay"] is None for r in L),
                paid=len(paid), avg=sum(paid) / len(paid), med=st.median(paid), lo=paid[0], hi=paid[-1])
def wbar(rows, total, unit="people"):
    mx = max(a for _, a in rows) or 1
    return '<div class="bars">' + "".join(f'<div class="bar"><span>{n}</span><span class="track"><span class="fill" style="width:{100*a/mx:.1f}%"></span></span><span>{100*a/total:.0f}%</span><span>{a:,}{"" if not unit else " person" if a == 1 else " " + unit}</span></div>' for n, a in rows) + "</div>"
wtitle = lambda t: " ".join(w.lower() if i and w in ("To", "On", "At", "By", "With") else w for i, w in enumerate(vname(t).split()))   # report titles are in capitals
SCM = lambda m: f"{D(m + '-01'):%B %Y}"
def wh_count():
    if not WH: return ""
    y = max(WH); s = wstats(WH[y])
    return f'<section class="card" id="white-house"><h2>White House pay and staff</h2><p>From the Annual Report to Congress on White House Office Personnel, which the White House sends to Congress every July 1. The newest one here is as of {day(D(WREP[y]["as_of"]))} and lists {s["n"]:,} people. We count every row of the report. Average and median pay use the {s["paid"]:,} people listed with a salary above $0; people listed at $0 are counted apart. Names in the report are not shown here, only titles and pay. The president\'s salary is not in the report: it is set by law at {usd(PRES_PAY)} a year (3 U.S.C. 102).</p><p>The report covers the White House Office only, not the rest of the Executive Office of the President. <a href="/white-house/">White House pay</a></p></section>'
def white_house():
    if not WH: return print("no White House report files in data/raw/whitehouse: /white-house/ not built")
    yrs = sorted(WH); y = yrs[-1]; L = WH[y]; rep = WREP[y]; asof = D(rep["as_of"]); s = wstats(L); T = {k: wstats(WH[k]) for k in yrs}
    AS = f"as of {day(asof)}"; REPORT = "Annual Report to Congress on White House Office Personnel"
    src = f'<p class="src">Source: {REPORT}, {AS}. <a href="{e(rep["url"])}">The report (PDF, whitehouse.gov)</a>. Names in the report are not shown here.</p>'
    fact = lambda v, k, c="mid": f'<div><div class="{c}">{v}</div><div class="k">{k}</div></div>'
    hero = f'<section class="card"><h2>The president\'s salary</h2><div class="facts">{fact(usd(PRES_PAY), "A year, set by law", "big")}</div><p>The president\'s pay is fixed by federal law, <a href="{PRES_LAW}">3 U.S.C. 102</a>, at {usd(PRES_PAY)} a year. The amount is written in the law, so it is the same for every president. It does not come from the staff report below.</p><p class="src">Source: United States Code, title 3, section 102 (govinfo.gov), read {sdate(WHCHK)}.</p></section>'
    held = f" {s['held']} more are listed with no salary shown." if s["held"] else ""
    staff = f'<section class="card" id="staff"><h2>White House Office staff, {AS}</h2><div class="facts">{fact(f"{s['n']:,}", "People listed in the report", "big")}{fact(usd(s["avg"]), f"Average pay, {s['paid']:,} people with a salary")}{fact(usd(s["med"]), "Median pay (the middle salary)")}{fact(usd(s["lo"]) + " to " + usd(s["hi"]), "Lowest and highest salary above $0")}</div><p>Every salary is a yearly rate. {s["zero"]} {"people are" if s["zero"] != 1 else "person is"} listed at $0 and {"are" if s["zero"] != 1 else "is"} left out of the average and the median.{held}</p>{src}{tline("white-house")}</section>'
    bands = [(n, sum(1 for r in L if r["pay"] and a <= r["pay"] < b)) for a, b, n in WBANDS] + [("Listed at $0", s["zero"])] + ([("No salary shown", s["held"])] if s["held"] else [])
    if sum(a for _, a in bands) != s["n"]: raise SystemExit("CHECK FAILED: White House pay bands do not add up to the staff count")
    pay = f'<section class="card" id="pay-bands"><h2>Pay bands</h2><p>How many of the {s["n"]:,} people fall in each range of yearly pay. Shares are of everyone listed.</p>{wbar(bands, s["n"])}{src}</section>'
    st_rows = [("Employees with a salary", sum(1 for r in L if r["status"] == "Employee" and r["pay"])), ("Detailees with a salary", sum(1 for r in L if r["status"] == "Detailee" and r["pay"])), ("Listed at $0", s["zero"])] + ([("No salary shown", s["held"])] if s["held"] else [])
    if sum(a for _, a in st_rows) != s["n"]: raise SystemExit("CHECK FAILED: White House status counts do not add up to the staff count")
    status = f'<section class="card" id="status"><h2>By status</h2><p>The report gives each person one of two statuses. An <b>employee</b> is on the White House Office payroll. A <b>detailee</b> works at the White House on loan from another federal agency. In all, {s["emp"]:,} are employees and {s["det"]:,} are detailees; the {s["zero"]} listed at $0 are shown on their own line.</p>{wbar(st_rows, s["n"])}{src}</section>'
    G_ = defaultdict(list)
    for r in L:
        if r["pay"]: G_[r["title"]].append(r)
    top = sorted(G_.items(), key=lambda kv: (-max(r["pay"] for r in kv[1]), kv[0]))[:20]
    rng = lambda P: usd(P[0]) if P[0] == P[-1] else f"{usd(P[0])} to {usd(P[-1])}"
    trow = lambda t, R_: f'<tr><td>{e(wtitle(t))}</td><td class="hide-s">{" and ".join(sorted({r["status"] for r in R_}))}</td><td class="n">{len(R_)}</td><td class="n" data-v="{max(r["pay"] for r in R_)}">{rng(sorted(r["pay"] for r in R_))}</td></tr>'
    titles = f'<section class="card" id="titles"><h2>Top titles by pay</h2><p>The 20 job titles with the highest yearly pay in the report, with how many people hold each one. Titles are shown as the report writes them. No names are shown. {len(G_):,} different titles are listed with a salary.</p>{table("<th>Title</th><th class=hide-s>Status</th><th class=n>People</th><th class=n>Yearly pay</th>", [trow(t, R_) for t, R_ in top], sort=False)}{src}</section>'
    cnt_f = lambda a: f"{a:,.0f}"; ppl = lambda a: f"{a:,.0f} people"
    yr_rows = [f'<tr><td>{k}<br><small class="nw">{sdate(WREP[k]["as_of"])}</small></td><td class="n">{T[k]["n"]:,}</td><td class="n">{T[k]["emp"]:,}</td><td class="n">{T[k]["det"]:,}</td><td class="n">{T[k]["zero"]:,}</td><td class="n">{usd(T[k]["avg"])}</td><td class="n">{usd(T[k]["med"])}</td><td><a href="{e(WREP[k]["url"])}" aria-label="{k} report, PDF">PDF</a></td></tr>' for k in reversed(yrs)]
    heldy = [k for k in yrs if T[k]["held"]]
    years = f'<section class="card" id="years"><h2>Year by year, {yrs[0]} to {yrs[-1]}</h2><p>People listed in each yearly report. The same count and the same wording for every year and every administration.</p>{line_chart([(f"{k[2:]}", T[k]["n"], f"{k}, as of {sdate(WREP[k]["as_of"])}") for k in yrs], f=cnt_f, usd=ppl, what="White House Office staff listed")}<h3 style="margin-top:28px">Each report</h3>{table("<th>Report</th><th class=n>People listed</th><th class=n>Employees</th><th class=n>Detailees</th><th class=n>Listed at $0</th><th class=n>Average pay</th><th class=n>Median pay</th><th>File</th>", yr_rows, sort=False)}<p class="src">Source: {REPORT}, one report for each year, each as of the date shown (whitehouse.gov for {yrs[-2]} and {yrs[-1]}; the National Archives copies of earlier White House sites for {yrs[0]} to {yrs[-3]}). Average and median pay use people with a salary above $0.{f" The {' and '.join(heldy)} report shows no salary for {sum(T[k]['held'] for k in heldy)} detailees." if heldy else ""} Dollars are as printed, not adjusted for inflation.</p></section>'
    house = ""
    SC = J(BLD / "staff_count.json")
    if SC:
        c = SC["latest"]; mo = SCM(c["month"]); BT = [("Member offices", c["by_type"]["member"]), ("Committees", c["by_type"]["committees"]), ("House officers", c["by_type"]["officers"]), ("Leadership offices", c["by_type"]["leadership"]), ("Other House offices", c["by_type"]["other"])]
        hsrc = f'<p class="src">House staff: our own count from the U.S. House Statement of Disbursements, {qn(c["quarter"])}, people paid in {mo}. Interns and one-time payments are left out, and a person paid by two offices counts once. <a href="/how-we-count/#staff-count">How we count House staff</a></p>'
        trend = line_chart([(f"Q{h['quarter'][5]} {h['quarter'][2:4]}", h["total"], SCM(h["month"])) for h in SC["history"]], f=cnt_f, usd=ppl, what="House staff paid in the last month of each quarter")
        house = f'<section class="card" id="house-staff"><h2>White House Office staff and House staff</h2><div class="facts">{fact(f"{s['n']:,}", f"White House Office staff listed, {AS}", "big")}{fact(f"{c['total']:,}", f"House staff paid in {mo}, our count from the House\'s own report", "big")}{fact("not counted yet", "Senate staff")}</div><p>The White House Office lists {s["n"]:,} staff ({asof:%B %Y}). The House paid {c["total"]:,} staff in {mo}, counted from the House\'s own report. The two numbers come from different reports and different dates, and the two workplaces do different jobs. They are side by side only to show size.</p><h3 style="margin-top:28px">House staff by kind of office, {mo} (people)</h3>{wbar(BT, c["total"], "")}<p>{c["by_type"]["member"]:,} people work in {c["member_offices"]} member offices, about {c["avg_per_member_office"]} in each on average. A few people are paid by more than one kind of office, so the lines can add up to slightly more than the total.</p><h3 style="margin-top:28px">House staff, quarter by quarter</h3>{trend}{src}{hsrc}{tline("house-spending")}</section>'
    about = f'<section class="card" id="about"><h2>What this page is</h2><ul class="srcs"><li>The staff numbers come from one file: the {REPORT}. A 1994 law (Public Law 103-270, section 6) has the White House send it to Congress each year, and it is released on or near July 1.</li><li>It covers the <b>White House Office</b> only. Other parts of the Executive Office of the President, such as the Office of Management and Budget, are not in it.</li><li>The report lists each person by name, status, salary, pay basis and title. This page shows titles, pay and counts. It does not show names.</li><li>Salaries are yearly rates as printed in the report. A detailee\'s salary is the one the report prints for that person.</li><li>The same page is made the same way for every year and every administration.</li></ul><p>MemberSpending is not affiliated with the White House. No official seal is used. <a href="/how-we-count/#white-house">How we count</a> · <a href="/updates/">When the next report is due</a></p></section>'
    page("/white-house/", f"White House pay: the president's salary and White House staff salaries, {y} | MemberSpending", f"The president is paid {usd(PRES_PAY)} a year by law. The White House Office lists {s['n']:,} staff as of {day(asof)}: average and median pay, pay bands, top titles and each year since {yrs[0]}.",
         f'''<p class="crumb"><a href="/how-it-works/">Rulebook</a></p><h1>White House pay</h1><p class="lede">What the president is paid, and what the White House Office pays its staff, from the report the White House sends to Congress every July 1. Titles and pay only. Not affiliated with the White House.</p>
<nav class="chips tabs" aria-label="White House pay sections"><a href="#staff">Staff</a><a href="#pay-bands">Pay bands</a><a href="#status">By status</a><a href="#titles">Top titles</a><a href="#years">Year by year</a>{'<a href="#house-staff">House staff</a>' if house else ""}<a href="#about">About</a></nav>
{hero}{staff}{pay}{status}{titles}{years}{house}{about}''')
def drops():
    """Home strip: every timer, soonest first, each with the date its data last changed."""
    return f'<section class="drops" id="drops"><div class="strip"><h2>Next data drops</h2><small>Expected dates unless set by law or the agency.</small><div class="stools"><a href="/updates/">All sources →</a></div></div>{drop_list("card")}</section>'
def drop_list(c=""):
    li = "".join(f'<li>{timer(t["id"])}<small class="k">{t["label"]} · {updated(t["id"])}</small></li>' for t in SCH["sources"])
    return f'<ol class="drl{" " + c if c else ""}">{li}</ol>'
def updates_page():
    rows = [f'<tr><td><b>{e(t["label"])}</b><br><small>{updated(t["id"])}{" · newest: " + e(t["covers"]) if t.get("covers") else ""}</small></td><td>{timer(t["id"])}</td><td>{"Set by law or the agency" if t["is_fixed"] else "Our estimate"}</td></tr>' for t in SCH["sources"]]
    notes = "".join(f'<li><b>{e(t["label"])}:</b> {e(t["note"])}</li>' for t in SCH["sources"])
    page("/updates/", "Data updates: when each source changes next | MemberSpending", "Every data source on MemberSpending, when it last changed and when the next update is expected.", f'''<p class="crumb"><a href="/how-it-works/">Rulebook</a></p><h1>Data updates</h1><p class="lede">When each source last changed and when the next update is expected. "Expected" dates are our estimate from how often the source has published; only dates set by law or by the agency are fixed.</p><section class="card">{table("<th>Source and last update</th><th>Next</th><th>Date</th>", rows, sort=False)}<p class="src">Times are Eastern. If an expected date passes with nothing new, the timer says it is running late and we keep checking every day. Machine-readable: <a href="/schedule.json">schedule.json</a>.</p></section><section class="card"><h2>How each date is set</h2><ul class="srcs">{notes}</ul><p>Votes and bills are checked every morning. The House and Senate do not vote every day, so many mornings bring nothing new. <a href="/how-we-count/#schedule">How often each source is checked</a>.</p></section>''')
    shutil.copy(BLD / "schedule.json", OUT / "schedule.json")
def campaign_hub(board):
    """/campaign-money/: every campaign list for both chambers, then the same numbers by party and by state."""
    HF, SF_ = ([x for x in L if FEC.get(x["b"], {}).get("raised", 0) > 0] for L in (M, SENS)); F = lambda x: FEC[x["b"]]
    thr = max((dt.datetime.strptime(F(x)["through"], "%m/%d/%Y").date() for x in HF + SF_ if re.fullmatch(r"\d\d/\d\d/\d{4}", F(x)["through"] or "")), default=None)
    fact = lambda v, k: f'<div><div class="mid">{v}</div><div class="k">{k}</div></div>'
    facts = '<div class="facts">' + fact(big(st.median(F(x)["raised"] for x in HF)), f"Median raised, House, {len(HF)} campaigns") + fact(big(st.median(F(x)["raised"] for x in SF_)), f"Median raised, Senate, {len(SF_)} campaigns") + fact(big(st.median(F(x)["cash"] for x in HF)), "Median cash on hand, House") + fact(big(st.median(F(x)["cash"] for x in SF_)), "Median cash on hand, Senate") + "</div>"
    grp = lambda i, g, px: f'<section id="{i}"><h2>{g}</h2><div class="shelf cm">{"".join(board(k) for k in CAMP if k.startswith("senate") == bool(px))}</div></section>'
    medu = lambda k: lambda L: cell(st.median(F(x)[k] for x in L), usd) if L else '<td class="n">n/a</td>'
    medp = lambda k: lambda L: (lambda V: cell(st.median(V), pc) if V else '<td class="n">n/a</td>')([100 * F(x)[k] / F(x)["raised"] for x in L if k in F(x)])
    cols = [("Median raised", medu("raised")), ("Median cash on hand", medu("cash")), ("Median share from PACs", medp("pac")), ("Median share from small donations", medp("unitem"))]
    th = "<th class=n>Campaigns</th>" + "".join(f"<th class=n>{n}</th>" for n, _ in cols); row = lambda n, L: f'<tr><td>{n}</td><td class="n">{len(L)}</td>' + "".join(f(L) for _, f in cols) + "</tr>"
    PN = (("Democrat", "Democrats"), ("Republican", "Republicans"), ("Independent", "Independents"))
    party = lambda g, L: f'<h3 style="margin-top:28px">{g}</h3>' + table("<th>Party</th>" + th, [row(n, [x for x in L if x["party"] == p]) for p, n in PN if any(x["party"] == p for x in L)], sort=False)
    states = table("<th>State</th>" + th, [row(f'<a href="/state/{s.lower()}/">{n}</a>', L) for s, n in STATES.items() if (L := [x for x in HF if x["state"] == s])])
    src = f'<p class="src">{S_SMALL} FEC file date {sdate(TIMER["fec"]["last_updated"])}{f", newest report covers through {sdate(str(thr))}" if thr else ""}. Individual donors are never listed.</p>'
    page("/campaign-money/", "Campaign money raised by every member of Congress: House and Senate | MemberSpending", f"What each House member's and senator's campaign raised, spent and had on hand in the {G.CSPAN} cycle, with PAC and small-donation shares. From FEC files.",
         f'''<p class="crumb"><a href="/rankings/">Rankings</a></p><h1>Campaign money: House and Senate</h1><p class="lede">{CAMP_LABEL}. What each member's own campaign raised, spent and had on hand in the {G.CSPAN} election cycle, from Federal Election Commission files. It is separate from office spending and from federal awards. Every member's page has the full breakdown under Campaign.</p>{facts}{src}{tline("fec")}
<nav class="chips tabs" aria-label="Campaign money sections"><a href="#house">House lists</a><a href="#senate">Senate lists</a><a href="#by-party">By party</a><a href="#by-state">By state</a><a href="#about">What the numbers are</a></nav>
{grp("house", "House campaign money lists", "")}{grp("senate", "Senate campaign money lists", "senate-")}
<section class="card" id="by-party"><h2>House and Senate campaign money by party</h2><p>The middle campaign in each group. The same four numbers for every party; independents are listed apart.</p>{party("House", HF)}{party("Senate", SF_)}{src}</section>
<section class="card" id="by-state"><h2>House campaign money by state</h2><p>The middle House campaign in each state or territory. Tap a column to sort.</p>{states}{src}</section>
<section class="card" id="about"><h2>What the numbers are</h2><ul class="srcs"><li><b>Raised</b> is the campaign's total receipts in the {G.CSPAN} cycle, and <b>cash on hand</b> is what it had left at the end of its newest report.</li><li><b>From PACs</b> counts PACs and other political committees. Party committees are counted apart.</li><li><b>Small donations</b> are from people who gave $200 or less in total. Campaigns report them as one sum, with no names.</li><li><b>From the candidate</b> is the candidate's own contributions plus loans.</li><li>Senators run every six years, so a senator who was not on the ballot in {G.CYCLE} usually shows less for this cycle.</li><li>Only totals and PAC committee names are shown. Individual donors' names and addresses are never loaded or shown.</li></ul><p>Campaign money is private. Office spending is taxpayer money and federal awards are decided by agencies. They are three separate things, and nothing here suggests one caused another. <a href="/how-we-count/#campaign">How we count campaign money</a></p></section>''')
    for o in ("raised", "senate-raised"):   # these two lists used to live under /rankings/
        f = OUT / "rankings" / o / "index.html"; f.parent.mkdir(parents=True, exist_ok=True); u = rurl(o)
        f.write_text(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Moved</title><meta name="robots" content="noindex"><link rel="canonical" href="{URL}{u}"><meta http-equiv="refresh" content="0;url={u}"></head><body><p>This page moved to <a href="{u}">{u}</a>.</p><p>Not affiliated with the U.S. House, the U.S. Senate, the FEC or USAspending.gov.</p></body></html>')
# ---------- privately paid trips (plan v30): House Clerk Gift Travel Filings, read by scripts/trips.py. Costs are on the official forms and are not read.
TRJ = J(BLD / "trips.json"); TRIPS = TRJ["trips"] if TRJ else []
TR_LABEL = "Trips paid by outside groups (private money, not taxpayer money)"
TR_CTX = "A sponsored trip is allowed under House rules and does not mean wrongdoing."
TR_RULE = "House members and staff must get written approval from the House Committee on Ethics before a privately paid trip, and must file a report with the Clerk after it. No taxpayer money pays for these trips. They are separate from office spending and from campaign money."
TR_FORM = "https://disclosures-clerk.house.gov/gtimages/MT/{}/{}.pdf"
TC0, TC1 = f"{G.y0(CONGRESS)}-01-03", f"{G.y0(CONGRESS) + 2}-01-03"; tnow = lambda t: TC0 <= t["d0"] < TC1   # this Congress, by the day the trip began
TSPAN = f"{TRJ['years'][0]} to {TRJ['years'][1]}" if TRJ else ""
S_TRIP = f"Source: Office of the Clerk, U.S. House, Gift Travel Filings, yearly files {TSPAN}, file date {sdate(TRJ['updated'])}." if TRJ else ""
TWHEN = f'"{THIS[0].upper()}{THIS[1:]}" means trips that began on or after January 3, {G.y0(CONGRESS)}' + ("" if N == CONGRESS else f" and before January 3, {G.y0(CONGRESS) + 2}")
TOWN, TSTAFF, TSP = defaultdict(list), defaultdict(list), defaultdict(list)
for t_ in TRIPS:
    (TOWN if t_["t"] == "m" else TSTAFF)[t_["b"]].append(t_)
    if t_["sk"]: TSP[t_["sk"]].append(t_)
TSLUG = {}
for k_ in sorted(TSP, key=lambda k: (-len(TSP[k]), k)):
    if len(TSP[k_]) >= 5:
        s_ = slug(TSP[k_][0]["sp"])[:70].strip("-") or "sponsor"
        while s_ in TSLUG.values(): s_ += "-2"
        TSLUG[k_] = s_
def tdates(t):
    if not t["d0"]: return "Date on the form"
    a = D(t["d0"]); b = D(t["d1"]) if t["d1"] else a
    if b <= a: return f"{a:%b} {a.day}, {a.year}"
    if (a.year, a.month) == (b.year, b.month): return f"{a:%b} {a.day}–{b.day}, {a.year}"
    return f"{a:%b} {a.day}{'' if a.year == b.year else f', {a.year}'} – {b:%b} {b.day}, {b.year}"
tsp = lambda t: (f'<a href="/trips/sponsor/{TSLUG[t["sk"]]}/">{e(t["sp"])}</a>' if t["sk"] in TSLUG else e(t["sp"])) if t["sp"] else "Named on the official form"
def tform(t):
    L = t["docs"]; u = lambda d: TR_FORM.format(d[1], d[0])
    return f'<a href="{u(L[-1])}">Cost on the official form (PDF)</a>' + (" · amended, " + ", ".join(f'<a href="{u(d)}">earlier filing</a>' for d in L[:-1]) if len(L) > 1 else "")
tbar = lambda n, a, top: f'<div class="bar"><span>{n}</span><span class="track"><span class="fill" style="width:{max(1, min(100, 100 * a / top)):.1f}%"></span></span><span></span><span>{a:,}</span></div>'
tfact = lambda v, k, c="mid": f'<div><div class="{c}">{v}</div><div class="k">{k}</div></div>'
def trips_section(x):
    """Member page: the member's own trips with a link to each official form; staff trips from the office as a count only."""
    own, stf = TOWN.get(x["b"], []), TSTAFF.get(x["b"], []); own = sorted(own, key=lambda t: t["d0"] or str(t["y"]), reverse=True)
    h = f'<h2>{TR_LABEL}</h2><div class="facts">' + tfact(sum(map(tnow, own)), f"Trips this member took {THIS}", "big") + tfact(len(own), f"This member's trips in the Clerk's files, {TSPAN}") + tfact(sum(map(tnow, stf)), f"Trips by this office's staff {THIS}. Count only") + tfact(len(stf), f"Staff trips in the Clerk's files, {TSPAN}") + "</div>"
    if own: h += '<div class="trt">' + table("<th>Dates</th><th>Destination</th><th>Paid by</th><th>Cost and details</th>", [f'<tr><td class="nw">{tdates(t)}</td><td>{e(t["dest"]) or "On the official form"}</td><td>{tsp(t)}</td><td>{tform(t)}</td></tr>' for t in own], sort=False) + "</div>"
    else: h += f"<p>No filing in the Clerk's files ({TSPAN}) reports a privately paid trip by this member.</p>"
    return h + f'<p>{TR_CTX} {TR_RULE}</p><p>The cost of each trip (transportation, lodging, meals and other costs) is on the official form. We do not show a cost total, because we do not read the forms yet. <a href="/trips/">All privately paid trips: House</a></p><p class="src">{S_TRIP} {TWHEN}. Staff names are never shown.</p>{tline("trips")}'
def trips_pages():
    """/trips/, /trips/members/, /trips/sponsors/ and one page for each sponsor with 5 or more trips."""
    ALLX = {x["b"]: x for x in M + SENS + FORMER}; NOW = [t for t in TRIPS if tnow(t)]
    who = lambda b: f'<span class="cellm">{face(ALLX[b])}{link(ALLX[b])}</span>' if b in ALLX else (e(TRJ["names"][b]) + " (former member)" if b else "Office not matched to a member")
    src = f'<p class="src">{S_TRIP} {TWHEN}. Staff names are never shown.</p>{tline("trips")}'
    ctx = f'<p class="note">{TR_CTX} {TR_RULE}</p>'
    crumb = '<p class="crumb"><a href="/rankings/">Rankings</a> · <a href="/trips/">Privately paid trips</a></p>'
    val = {x["b"]: sum(map(tnow, TOWN.get(x["b"], []))) for x in M}; rows = sorted(((x, val[x["b"]]) for x in M), key=lambda r: (-r[1], r[0]["last"])); pos = {}; last = None
    for i, (x, v) in enumerate(rows, 1):
        if v != last: at = i; last = v
        pos[x["b"]] = at
    sn = lambda b: sum(map(tnow, TSTAFF.get(b, [])))
    # /trips/members/
    trow = lambda x, v: f'<tr><td class="n" style="text-align:left">{pos[x["b"]]}</td>{mcell(x)}{cell(v, str)}{cell(sn(x["b"]), str)}{cell(len(TOWN.get(x["b"], [])), str)}{cell(len(TSTAFF.get(x["b"], [])), str)}</tr>'
    page("/trips/members/", "House members' privately paid trips: every member listed | MemberSpending", f"How many privately paid trips each House member reported {THIS}, from the House Clerk's Gift Travel Filings. Private money, not taxpayer money.",
         f'{crumb}<h1>House members\' privately paid trips</h1><p class="lede">{TR_LABEL}. Trips each House member reported taking {THIS}, with the number of staff trips from the same office. {TR_CTX}</p>{ctx}<div class="facts">{tfact(sum(v > 0 for v in val.values()), f"of {len(M)} House members reported a trip of their own {THIS}")}{tfact(f"{st.median(val.values()):g}", "Median trips by the member")}{tfact(sum(val.values()), f"Trips by serving members {THIS}")}</div><div class="two"><section class="card"><h2>Most trips by the member</h2>{leader(rows[:10], str, pos, max(1, rows[0][1]))}</section><section class="card"><h2>Most staff trips from one office</h2>{leader(sorted(((x, sn(x["b"])) for x in M), key=lambda r: (-r[1], r[0]["last"]))[:10], str, None, max([1] + [sn(x["b"]) for x in M]))}<p class="k">Staff trips are counted for the office. Staff names are never shown.</p></section></div><section class="card"><h2>Full list: House</h2><div class="filter"><label class="k" for="f">Filter by name, party or state</label><input id="f" data-for="t" type="search"></div>{table("<th class=n style=text-align:left>Rank</th>" + MH + f"<th class=n>Member's trips, {THIS}</th><th class=n>Staff trips, {THIS}</th><th class=n>Member's trips, {TSPAN}</th><th class=n>Staff trips, {TSPAN}</th>", [trow(x, v) for x, v in rows], "t")}<p>Members with the same number share a rank. A member\'s own page lists each trip with its official form.</p>{src}</section>')
    # sponsors
    S_ = sorted(TSLUG, key=lambda k: (-sum(map(tnow, TSP[k])), -len(TSP[k]), k)); sname = lambda k: TSP[k][0]["sp"]
    srow = lambda k: f'<tr><td><a href="/trips/sponsor/{TSLUG[k]}/">{e(sname(k))}</a></td>{cell(sum(map(tnow, TSP[k])), str)}{cell(sum(tnow(t) and t["t"] == "m" for t in TSP[k]), str)}{cell(sum(tnow(t) and t["t"] == "s" for t in TSP[k]), str)}{cell(len(TSP[k]), str)}</tr>'
    shead = f"<th>Sponsor, as filed</th><th class=n>Trips, {THIS}</th><th class=n>By members</th><th class=n>By staff</th><th class=n>Trips, {TSPAN}</th>"
    snote = '<p class="k">Names are shown as filed. Spellings of one group are joined only when they differ by capital letters, punctuation, "The" or "Inc."; other spellings stay apart. A filing that names several groups together is one entry.</p>'
    page("/trips/sponsors/", "Sponsors of privately paid House trips | MemberSpending", f"Organizations that paid for trips by House members and staff, with trip counts, from the House Clerk's Gift Travel Filings {TSPAN}.",
         f'{crumb}<h1>Sponsors of privately paid House trips</h1><p class="lede">{TR_LABEL}. Every organization named as the sponsor of 5 or more trips by House members or staff in the Clerk\'s files, {TSPAN}. {TR_CTX}</p>{ctx}<section class="card"><h2>{len(S_)} sponsors with 5 or more trips: House</h2><div class="filter"><label class="k" for="f">Filter by name</label><input id="f" data-for="t" type="search"></div>{table(shead, [srow(k) for k in S_], "t")}{snote}{src}</section>')
    for k in S_:
        L = TSP[k]; n = sname(k); own = sorted((t for t in L if t["t"] == "m"), key=lambda t: t["d0"] or str(t["y"]), reverse=True)
        dc = Counter(t["dest"] for t in L if t["dest"]).most_common(8); yc = Counter((t["d0"] or str(t["y"]))[:4] for t in L)
        off = defaultdict(lambda: [0, 0])
        for t in L: off[t["b"]][t["t"] == "s"] += 1
        orow = [f'<tr><td>{who(b)}</td>{cell(a, str)}{cell(s2, str)}{cell(a + s2, str)}</tr>' for b, (a, s2) in sorted(off.items(), key=lambda kv: (-sum(kv[1]), TRJ["names"].get(kv[0], "~")))]
        body = f'{crumb[:-4]} · <a href="/trips/sponsors/">Sponsors</a></p><h1>{e(n)}: House trips it paid for</h1><p class="lede">{TR_LABEL}. Trips by House members and staff that name this organization as the sponsor, in the Clerk\'s files, {TSPAN}. The name is shown as filed. {TR_CTX}</p>{ctx}<div class="facts">{tfact(len(L), f"Trips, {TSPAN}", "big")}{tfact(sum(map(tnow, L)), f"Trips {THIS}")}{tfact(len(own), "Trips by members themselves")}{tfact(len(L) - len(own), "Trips by staff. Count only")}{tfact(len(off), "House offices")}</div>'
        body += f'<div class="two"><section class="card"><h2>Where the trips went</h2><div class="bars">{"".join(tbar(e(d), c, dc[0][1]) for d, c in dc)}</div><p class="k">Destinations as filed.</p></section><section class="card"><h2>Trips by year</h2><div class="bars">{"".join(tbar(y, yc[y], max(yc.values())) for y in sorted(yc))}</div><p class="k">By the year the trip began. {TRJ["years"][1]} runs through the file date.</p></section></div>' if dc else ""
        body += f'<section class="card"><h2>House offices on these trips</h2>{table("<th>Office of</th><th class=n>Trips by the member</th><th class=n>Trips by staff</th><th class=n>All</th>", orow)}<p class="k">Staff trips are counted for the office. Staff names are never shown.</p></section>'
        if own: body += f'<section class="card trt"><h2>Trips by House members</h2>{table("<th>Dates</th><th>Member</th><th>Destination</th><th>Cost and details</th>", [f"<tr><td class=nw data-v={t['d0'].replace('-', '') or 0}>{tdates(t)}</td><td>{who(t['b'])}</td><td>{e(t['dest']) or 'On the official form'}</td><td>{tform(t)}</td></tr>" for t in own], sort=False)}</section>'
        page(f"/trips/sponsor/{TSLUG[k]}/", f"{n}: House trips it paid for | MemberSpending"[:110], f"Trips by House members and staff paid for by {n}, from the House Clerk's Gift Travel Filings {TSPAN}. Private money, not taxpayer money."[:200], body + src)
    # /trips/
    dn = Counter(t["dest"] for t in NOW if t["dest"]).most_common(20); mn = Counter(t["d0"][:7] for t in NOW); months = sorted(mn)
    nown = sum(t["t"] == "m" for t in NOW)
    page("/trips/", "Privately paid trips by House members and staff | MemberSpending", f"Trips paid for by outside groups and reported to the House Clerk: by member, sponsor, destination and month. Private money, not taxpayer money.",
         f'''<p class="crumb"><a href="/rankings/">Rankings</a></p><h1>Privately paid trips: House</h1><p class="lede">{TR_LABEL}. When an outside group pays for a trip by a House member or a staff member, the traveler must report it to the Clerk of the House. These are those reports. {TR_CTX}</p>{ctx}<div class="facts">{tfact(f"{len(NOW):,}", f"Trips {THIS}", "big")}{tfact(f"{nown:,}", "By members themselves")}{tfact(f"{len(NOW) - nown:,}", "By staff. Count only")}{tfact(f"{len({t['sk'] for t in NOW if t['sk']}):,}", "Sponsors named")}{tfact(f"{len(TRIPS):,}", f"Trips in the Clerk's files, {TSPAN}")}</div>{src}
<nav class="chips tabs" aria-label="Trips sections"><a href="#members">Members</a><a href="#sponsors">Sponsors</a><a href="#destinations">Destinations</a><a href="#by-month">By month</a><a href="#about">What is counted</a></nav>
<section class="card" id="members"><h2>House members with the most trips of their own, {THIS}</h2>{leader(rows[:10], str, pos, max(1, rows[0][1]))}<p class="more"><a href="/trips/members/">See all {len(M)} House members →</a></p>{src}</section>
<section class="card" id="sponsors"><h2>Sponsors of the most House trips, {THIS}</h2>{table(shead, [srow(k) for k in S_[:15]], sort=False)}<p class="more"><a href="/trips/sponsors/">See all {len(S_)} sponsors →</a></p>{snote}{src}</section>
<section class="card" id="destinations"><h2>Where House trips went, {THIS}</h2><div class="bars">{"".join(tbar(e(d), c, dn[0][1]) for d, c in dn)}</div><p class="k">The 20 destinations named most often, as filed. A trip with several stops is listed under all of them together. The files give place names only, so there is no map.</p>{src}</section>
<section class="card" id="by-month"><h2>House trips by month, {THIS}</h2><div class="bars">{"".join(tbar(f"{D(m + '-01'):%b %Y}", mn[m], max(mn.values())) for m in months)}</div><p class="k">By the month the trip began. Reports arrive after the trip, so the newest months can still grow.</p>{src}</section>
<section class="card" id="about"><h2>What is counted</h2><ul class="srcs"><li><b>A trip</b> is one report to the Clerk by one traveler. When a report is amended, the newer filing replaces the older one and the trip is counted once. Two reports by the same traveler with the same start and end dates count as one trip.</li><li><b>Trips by members</b> are reports the member filed for their own travel. Each one is listed on the member's page with a link to the official form.</li><li><b>Trips by staff</b> are counted for the office the report names. Staff names are never shown, and staff forms are not linked.</li><li><b>Cost</b> is on each official form (transportation, lodging, meals and other costs). We do not read the forms yet, so no cost totals are shown here. Nothing is estimated.</li><li><b>Sponsors</b> are organizations, named as filed. A sponsor name that is not clearly an organization is not shown.</li><li><b>House only.</b> Senators report privately paid trips to the Secretary of the Senate, and senate.gov does not allow automated downloads, so Senate trips are not here.</li><li><b>Period.</b> The Clerk's yearly files start in {TRJ["years"][0]}; the files for {TRJ["years"][0]} and {TRJ["years"][0] + 1} hold only a few reports. {TRJ["filings"]:,} filings were read.</li></ul><p>{TR_RULE} Office spending, campaign money, federal awards and these trips are four separate things, and nothing here suggests one caused another.</p></section>''')
def main():
    if OUT.exists(): shutil.rmtree(OUT)
    (OUT / "data/zip").mkdir(parents=True); (OUT / "photos").mkdir()
    for f in ("style.css", "app.js", "drawer.js", "card.js"): shutil.copy(ROOT / "src" / f, OUT / f)
    shutil.copytree(ROOT / "src/card-art", OUT / "card-art")
    shutil.copytree(ROOT / "src/fonts", OUT / "fonts"); shutil.copy(ROOT / "src/looks.css", OUT / "looks.css"); (OUT / "art/state").mkdir(parents=True)
    (OUT / "art/jobs.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg">' + "".join(f'<symbol id="{k}" viewBox="0 0 24 24"><path d="{d}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></symbol>' for k, d in JOB.items()) + "</svg>")
    for s_ in STATES:
        if ds := [d for d in SHAPES if d[:2] == s_]: w_, h_, path_ = proj(ds, 200, 200); (OUT / f"art/state/{s_.lower()}.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-3 -3 {w_+6:.0f} {h_+6:.0f}"><path d="{"".join(map(path_, ds))}" fill="#fff" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>')
    for f in (f"{a}{k}{l}.webp" for a in ("donkey", "elephant") for k in POSES for l in ("", "-l")): shutil.copy(ROOT / "src/art" / f, OUT / "art" / f)
    for f in (ROOT / "src/icons").iterdir(): shutil.copy(f, OUT / f.name)   # the owner's dome logo set (2026-12-27): favicon, apple, android, ms tiles, manifest
    for x in M + SENS + FORMER:
        if x["photo"]: photo(x["b"])
    for x in M + SENS: member_page(x)
    keep = set_q(Q)
    for x in FORMER:
        if not x["sen"] and x["qq"]: set_q(x["qq"])
        member_page(x); set_q(keep)
    proof_pages(); render_cards()
    page("/former/", f"Members who left {SINCE} | MemberSpending", f"Members who left the House or Senate {SINCE if N > G.FIRST else f'during the {nth(N)} Congress'}, with their spending, votes and bills.", f'<h1>Former members</h1><p class="lede">{len(FORMER)} members left the House or Senate {SINCE if N > G.FIRST else f"during the {nth(N)} Congress"}. Their records stay here but are not ranked.</p><section class="card">{table(MH + "<th class=n>Left office</th><th class=n>Votes missed</th><th class=n>Bills sponsored</th>", [f"<tr>{mcell(x)}<td class=n data-v={x['left']:%Y%m%d}>{sdate(str(x['left']))}</td>{cell(100*v['missed']/v['held'] if v and v['held'] else None, pc)}{cell(bl['sponsored'], str)}</tr>" for x in FORMER for v, bl, _ in [record(x)]])}<p class="src">{S_LEG}</p></section>')
    for k in R: rank_page(k)
    vote_pages()
    # data for the browser search
    (OUT / "data/members.json").write_text(json.dumps([[x["name"], x["url"], x["dist"] + (" (former)" if x["left"] else ""), x["party"], STATES[x["state"]], x["b"] if x["photo"] else ""] for x in M + SENS + FORMER], ensure_ascii=False, separators=(",", ":")))
    Z = defaultdict(dict); inD = defaultdict(list)
    for z, d in ZIPS.items():
        Z[z[0]][z] = d
        for k, _ in d: inD[k].append(z)
    for k, d in Z.items(): (OUT / f"data/zip/{k}.json").write_text(json.dumps(d, separators=(",", ":")))
    # states and districts
    cols = MH + f'<th class=n>Spent, {qn(Q)}</th><th class=n>Change</th><th class=n>Staff pay</th><th class=n>Team size</th><th class=n>Votes missed</th><th class=n>Bills sponsored</th>'
    def mrow(x):
        q, v = x["q"], V.get(x["b"], {})
        return f'<tr>{mcell(x)}{cell(q and q["total"], usd)}<td class="n" data-v="{chg_of(x)[1] if chg_of(x) else ""}">{chip(chg_of(x))}</td>{cell(q and q["cats"].get("Staff pay", 0), usd)}{cell(q and q["staff"], str)}{cell(100*v["missed"]/v["held"] if v.get("held") else None, pc)}{cell(BL[x["b"]]["sponsored"], str)}</tr>'
    S_ALL = f'<p class="src">{S_SOD} {S_VOTE} {S_BILL}</p>'
    SCOL = MH + f"<th class=n>Spent, {hn(H)}</th><th class=n>Staff</th><th class=n>{BFY} budget left</th>" + "<th class=n>Votes missed</th><th class=n>With party</th><th class=n>Bills sponsored</th><th class=n>Became law</th><th class=n>Term ends</th>"
    def srow(x):
        v = V.get(x["b"], {}); sh = x['sh']; bu = x['ss'].get('budget', {}).get(BFY); return f'<tr>{mcell(x)}{cell(sh and sh["total"], usd)}{cell(sh and sh["staff"], str)}{cell(100*bu["left"]/bu["auth"] if bu and x["b"] in RANK["senate-budget-left"] else None, pc)}{cell(100*v["missed"]/v["held"] if v.get("held") else None, pc)}{cell(100*v["pl_with"]/v["pl"] if v.get("pl") else None, pc)}{cell(BL[x["b"]]["sponsored"], str)}{cell(BL[x["b"]]["law"], str)}<td class="n">{x["ends"].year}</td></tr>'
    def wall(L, val, chg, note):
        top = max(val(x) or 0 for x in L)
        def card(x):
            t, c = val(x), chg(x)
            return f'<a class="mc {tc(x)}" href="{x["url"]}" data-p="{x["party"][0]}" data-st="{x["state"]}" data-s="{"" if t is None else round(t)}" data-c="{f"{c[1]:.2f}" if c else ""}"><span class="ph">{face(x, True)}{badge(x)}</span><b>{e(x["name"])}</b><small>{x["dist"]}</small><i class="lb"><i style="width:{100*max(t or 0, 0)/top:.0f}%"></i></i><span class="row"><span class="num">{usd(t) if t is not None else "no report"}</span>{chip(c) if c else ""}</span></a>'
        sts = sorted({x["state"] for x in L}, key=STATES.get)
        btn = lambda g, k, n, on=False: f'<button type="button" data-{g}="{k}" aria-pressed="{"true" if on else "false"}">{n}</button>'
        return f'<div class="tools" id="wt"><div class="chips">{btn("sort", "", "A to Z", True)}{btn("sort", "s-", "Spending")}{btn("sort", "c-", "Biggest rise")}{btn("sort", "c", "Biggest drop")}</div><div class="chips">{btn("party", "", "All", True)}{btn("party", "D", "Democrats")}{btn("party", "R", "Republicans")}</div><select id="wst" aria-label="State"><option value="">All states</option>{"".join(f'<option value="{s}">{STATES[s]}</option>' for s in sts)}</select><a class="btn" href="/#compare-{"senate" if L[0]["sen"] else "house"}">Compare two members →</a></div><div class="mcs" id="wall">{"".join(card(x) for x in L)}</div><p class="src"><span id="wn" role="status">Showing all {len(L)}.</span> Bar is office spending against the top office. {note} <a href="/former/">Former members</a> are listed separately.</p>'
    def schg(x):
        a = x["ss"].get("half", {}).get(HP, {}).get("total"); b = x["sh"] and x["sh"]["total"]
        return (b - a, 100 * (b - a) / a) if a and b and x["start"] <= hstart(HP) + dt.timedelta(5) else None
    inS = defaultdict(list)
    for x in sorted(M, key=lambda x: x["d"]): inS[x["state"]].append(x)
    DTS = sorted(set(inD) | set(BY))
    K = lambda v: "n/a" if v is None else f"${v/1000:,.0f}K"
    arrow = lambda c: "n/a" if c is None else f"{'▲' if c >= .05 else '▼' if c <= -.05 else '='} {abs(c):.1f}%"
    poss = lambda n: n + ("’" if n.endswith("Islands") else "’s")
    missp = lambda x: (lambda v: 100 * v["missed"] / v["held"] if v.get("held", 0) >= NV["H"] and x["state"] not in DELEG else None)(V.get(x["b"], {}))
    def SM(x):
        c, m = chg_of(x), missp(x); return dict(s=(x["q"]["total"], usd(x["q"]["total"])) if x["q"] else None, c=(c[1], f"{c[1]:+.1f}%") if c else None, m=(m, pc(m)) if m is not None else None, y=(x["yrs"], f'{x["yrs"]:.1f} yrs'))
    def sagg(s):
        """A state's average office, over offices open the full quarter; change over offices open in both quarters."""
        L = inS[s]; F = [x["q"]["total"] for x in L if x["full"]]; B = [(x["sod"][PQ]["total"], x["q"]["total"]) for x in L if chg_of(x)]; ms = [a for x in L if (a := missp(x)) is not None]
        return dict(n=len(L), seats=sum(d[:2] == s for d in DTS), avg=st.mean(F) if F else None, chg=100 * (sum(b for _, b in B) / sum(a for a, _ in B) - 1) if B else None, miss=st.mean(ms) if ms else None, yrs=st.mean(x["yrs"] for x in L) if L else None)
    SA = {s: sagg(s) for s in STATES}
    for s, n in STATES.items():
        L = inS[s]; ds = [d for d in DTS if d[:2] == s]; vac = [d for d in ds if d not in BY]; g = SA[s]; W = [x for x in SENS if x["state"] == s]
        order = sorted(L, key=lambda x: -(x["q"]["total"] if x["q"] else -1)); mx = {k: max([abs(m[0]) for x in L if (m := SM(x)[k])] or [1]) or 1 for k in "scmy"}
        def srw(i, x):
            m = SM(x); dat = json.dumps({k: [round(v[0], 3), v[1], round(max(0, 100 * v[0] / mx[k]))] for k, v in m.items() if v}, separators=(",", ":"), ensure_ascii=False)
            return f'<li class="{tc(x)}" data-m="{e(dat)}"><a href="{x["url"]}"><span class="rk">{i}</span>{face(x)}<span class="nm"><span class="n1">{e(x["name"])}</span><small>{x["party"]} · <span class="nw">{x["dist"]}</span></small></span><i class="lb"><i style="width:{max(0, 100*m["s"][0]/mx["s"]) if m["s"] else 0:.0f}%"></i></i><b class="num val">{m["s"][1] if m["s"] else "no report"}</b>{chip(chg_of(x))}</a></li>'
        dl = f'<section class="card pale"><h2 class="kick">Delegation</h2><div class="quad"><div><b>{" · ".join(f"{n_} {p}" for p in "DRI" if (n_ := sum(x["party"][0] == p for x in L))) or "Vacant"}</b><small>Party split</small></div><div><b>{K(g["avg"])}</b><small>Avg office spending</small></div><div><b>{chip(None if g["chg"] is None else (0, g["chg"]))}</b><small>vs a year ago</small></div><div><b>{pc(g["miss"]) if g["miss"] is not None else "n/a"}</b><small>Avg votes missed</small></div></div></section>'
        sn = f'<section class="card"><h2 class="kick">Senators</h2>{leader([(x, x["sh"]["total"] if x["sh"] else None) for x in W], lambda v: usd(v) if v is not None else "no report")}<p class="src">Office spending, {hn(H)}, six months. {S_SS}</p></section>' if W else ""
        lf = f'<section class="card"><h2 class="kick">{"Left during this Congress" if N == G.FIRST else "Left since January 2025"}</h2>{leader([(x, x["left"]) for x in FORMER if x["state"] == s], lambda d: sdate(str(d)))}</section>' if any(x["state"] == s for x in FORMER) else ""
        page(f"/state/{s.lower()}/", f"{n}: who represents you in the House and what their offices spend", f"Every U.S. House member from {n}, with office spending, staff pay, votes and bills side by side, plus a ZIP list by district.", f'<p class="crumb"><a href="/state/">States</a> · {n}</p><h1>{poss(n)} {len(L)}.</h1><p class="lede">Every current House member from {n}, ranked on office spending in {qn(Q)}.{" Senators are listed too." if W else ""}{" Vacant: " + ", ".join(vac) + "." if vac else ""}</p><div class="chips" id="ss"><button type="button" data-k="s" aria-pressed="true">Spending</button><button type="button" data-k="c" aria-pressed="false">Change</button><button type="button" data-k="m" aria-pressed="false">Votes missed</button><button type="button" data-k="y" aria-pressed="false">Years</button></div><div class="side2"><section class="card"><ol class="lead wide" id="sl">{"".join(srw(i, x) for i, x in enumerate(order, 1))}</ol>{S_ALL}</section><div>{dl}{sn}{lf}</div></div><section class="card"><h2>Full table</h2>{table(cols, [mrow(x) for x in L])}{f"<h2 style=margin-top:28px>Senators</h2>{table(SCOL, [srow(x) for x in W])}" if W else ""}{S_ALL}</section>{f"<section class=card><h2>District map</h2><p>Select a district to open its member.</p>{state_map(s, ds)}<p class=src>Source: U.S. Census Bureau, {nth(N)} Congress districts. Simplified shapes.</p></section>" if len(ds) > 1 else ""}<section class="card"><h2>ZIPs by district</h2><p>Some ZIPs are in more than one district. Your street address decides.</p>' + "".join(f'<details><summary><a href="/district/{d}/">{d}</a>{" " + mini(BY[d]) + " " + e(BY[d]["name"]) if d in BY else " vacant"} ({len(inD[d])} ZIPs)</summary><p class="zips">{" ".join(sorted(inD[d]))}</p></details>' for d in ds) + '<p class="src">Source: U.S. Census Bureau, 119th Congress districts and 2020 ZIP code areas (ZCTAs).</p></section>')
    def pct(z, d):
        p = dict(ZIPS[z])[d]; return None if p is None else "under 1%" if p < 1 else "over 99%" if p > 99 else f"{p:.0f}%"
    for d in DTS:
        x = BY.get(d); sp = [z for z in sorted(inD[d]) if len(ZIPS[z]) > 1]; wh = [z for z in sorted(inD[d]) if len(ZIPS[z]) == 1]
        page(f"/district/{d}/", f"{d}: who represents this district and which ZIPs are in it", f"The House member for {d} and every ZIP code in the district.", f'<p class="crumb"><a href="/state/{d[:2].lower()}/">{STATES[d[:2]]}</a></p><h1>{d}</h1><p class="lede">' + (f'Represented by <span class="cellm in">{face(x)}{link(x)}</span>, {x["party"]}.' if x else "This seat is vacant.") + f'</p>' + dist_map(d) + f'<section class="card"><h2>ZIPs fully in this district</h2><p class="zips">{" ".join(wh) or "None"}</p></section><section class="card"><h2>ZIPs shared with another district</h2><p>The number is the share of the ZIP\'s residents who live in {d}. Your street address decides.</p><p class="zips">{", ".join(z + (f" ({pct(z, d)})" if pct(z, d) else "") for z in sp) or "None"}</p><p class="src">Source: U.S. Census Bureau, {nth(N)} Congress districts, 2020 ZIP code areas (ZCTAs) and 2020 Census population.{NEWL}</p></section>')
    li = lambda L: '<ul class="list">' + "".join(f'<li><a href="{u}">{e(a)}<span class="num">{b}</span></a></li>' for u, a, b in L) + "</ul>"
    page("/members/", "Every current House member | MemberSpending", "All current U.S. House members with office spending, votes and bills.", f'<p class="crumb">House</p><h1>All {len(M)} members, one screen.</h1><p class="lede">Every House member with this quarter\'s office spending and the change from a year ago. Sort, filter, and tap a card to open the member.</p>{wall(M, lambda x: x["q"] and x["q"]["total"], chg_of, f"Spending is {qn(Q)}.")}<section class="card" id="compare"><h2>Full table</h2><p>Select a column heading to sort.</p><div class="filter"><label class="k" for="f">Filter by name, party or state</label><input id="f" data-for="t" type="search"></div>{table(cols, [mrow(x) for x in M], "t")}{S_ALL}</section>')
    page("/senators/", "Every U.S. senator: votes, bills and campaign money | MemberSpending", "All 100 current U.S. senators with office spending, missed votes, party votes and bills.", f'<p class="crumb">Senate</p><h1>All {len(SENS)} senators.</h1><p class="lede">Every senator, with this half-year\'s office spending and the change from a year ago. Sort, filter, and tap a card to open the member.</p>{wall(SENS, lambda x: x["sh"] and x["sh"]["total"], schg, f"Senate spending is reported for six months, {hn(H)}.")}<section class="card" id="compare"><h2>Full table</h2><div class="filter"><label class="k" for="f">Filter by name, party or state</label><input id="f" data-for="t" type="search"></div>{table(SCOL, [srow(x) for x in SENS], "t")}<p class="src">{S_SS} {S_SV} {S_SB}</p></section>')
    hs = lambda q, c: sum(m[q]["cats"].get(c, 0) for m in SOD["members"].values() if q in m)
    CC = {c: (hs(Q, c), 100 * (hs(Q, c) / hs(PQ, c) - 1)) for c in CATS}
    def big3(c):
        both = [(x["sod"][PQ]["cats"].get(c, 0), x["q"]["cats"].get(c, 0)) for x in M if chg_of(x)]; up = CC[c][1] > 0; dbl = sum(b > 2 * a and b > 0 if up else a > 0 and b < a / 2 for a, b in both); t = R["cat:" + c]["rows"][0]
        return f'<li><b>{c} {chip((0, CC[c][1]))}</b><span>${CC[c][0]/1e6:,.1f}M across the House. {dbl} of {len(both)} offices {"more than doubled" if up else "spent less than half of last year"}. Highest: <a href="{t[0]["url"]}">{e(t[0]["name"])}</a> (<span class="nw">{t[0]["dist"]}</span>), {usd(t[1])}.</span></li>'
    page("/category/", "Office spending by category | MemberSpending", "What House offices spend on staff, travel, rent, mail, ads and more.", f'<p class="crumb">Spending categories</p><h1>Where the money goes.</h1><p class="lede">Average per House office, {qn(Q)}. Pick a category to see every office ranked on it.</p><div class="side2"><section class="card"><div class="bars">' + "".join(f'<div class="bar"><a href="{rurl("cat:"+c)}">{c}</a><span class="track"><span class="fill" style="width:{100*avg[c]/max(avg.values()):.1f}%"></span></span><span>{usd(avg[c])}</span><small>{chip((0, CC[c][1]))}</small></div>' for c in CATS) + f'</div><p class="src">{S_SOD} Averages use offices in place for the full quarter. Change is the total for all offices, from {qn(PQ)}.</p></section><section class="card navy"><h2 class="kick">The big three changes this quarter</h2><ol class="b3">{"".join(big3(c) for c in sorted((c for c in CATS if c != "Other"), key=lambda c: -abs(CC[c][1]))[:3])}</ol><p class="src">Up or down is not good or bad. The timing of bills can move these numbers a lot.</p></section></div>')
    # state / party table
    def trow(n, L):
        F = [x for x in L if x["full"]]
        return f'<tr><td>{n}</td><td class="n">{len(F)}</td>' + "".join(cell(st.mean(f(x) for x in F), g) for f, g in ((lambda x: x["q"]["total"], usd), (lambda x: x["q"]["cats"].get("Staff pay", 0), usd), (lambda x: x["q"]["staff"], lambda v: f"{v:.1f}"))) + "</tr>"
    th = "<th class=n>Offices</th><th class=n>Average spending</th><th class=n>Average staff pay total</th><th class=n>Average team size</th>"
    page("/rankings/state-and-party/", "Average office spending by state and party | MemberSpending", "Average House office spending, staff pay and team size by state and party.", f'<p class="crumb"><a href="/rankings/">Rankings</a></p><h1>By state and party</h1><p class="lede">Averages per office, {qn(Q)}.</p><section class="card"><h2>By party</h2>{table("<th>Party</th>" + th, [trow(p + "s", [x for x in M if x["party"] == p]) for p in ("Democrat", "Republican")], sort=False)}</section><section class="card"><h2>By state</h2>{table("<th>State</th>" + th, [trow(f"<a href=/state/{s.lower()}/>{n}</a>", inS[s]) for s, n in STATES.items() if any(x["full"] for x in inS[s])])}<p class="src">{S_SOD}</p></section>')
    jobs = defaultdict(list)
    for x in M:
        for g in x["groups"]: jobs[g].append(x)
    if jobs:
        for g, L in jobs.items(): page(f"/before-congress/{slug(g)}/", f"Before Congress: {g} | MemberSpending", f"Current House members with this background: {g}.", f'<p class="crumb"><a href="/before-congress/">Before Congress</a></p><h1>{g}</h1><p class="lede">{len(L)} current House members have this background listed.</p><section class="card">{table(MH + "<th>Listed jobs</th>", [f"<tr>{mcell(x)}<td>{e(", ".join(x["jobs"]))}</td></tr>" for x in L])}<p class="src">Source: Wikidata, which can be wrong or incomplete.</p></section>')
        page("/before-congress/", "What House members did before Congress | MemberSpending", "Current House members grouped by the jobs they held before Congress.", '<h1>Before Congress</h1><p class="lede">Current House members grouped by earlier jobs. A member can be in more than one group.</p><section class="card">' + li([(f"/before-congress/{slug(g)}/", g, len(L)) for g, L in sorted(jobs.items(), key=lambda t: -len(t[1]))]) + '<p class="src">Source: Wikidata, which can be wrong or incomplete.</p></section>')
    grp = defaultdict(list)
    for r in csv.DictReader(open(LK / "titles.csv")): grp[r["group"]].append(r["pattern"])
    page("/how-it-works/", "How it works: House office budgets explained | MemberSpending", "What the Members' Representational Allowance is and how this site cleans the data.", f'''<p class="crumb">Rulebook</p><h1>How it works</h1><p class="lede">What the numbers mean, where they come from, and what they don't say.</p><div class="how"><section class="card" id="contact"><h2>Found a mistake?</h2><p>Tell us the page and what looks wrong, and we will check it against the official source. The button opens a new message in your own email app.</p><p><button type="button" class="btn mailus" hidden>Email us</button></p><noscript><p>Turn on JavaScript to use the contact button.</p></noscript><p>This site is built by Artivicolab. It is independent and not part of any government office.</p></section><section class="card" id="privacy"><h2>Privacy</h2><p>This site uses Google Tag Manager to count visits. Google receives the address of the page you open and basic details such as your browser and general location, and may set cookies.</p><p>This site does not send Google the names or ZIP codes you search for or the birth year you type. Your theme and picks are saved only in your own browser.</p></section>
<section class="card"><h2>What the money is</h2><p>Each House member gets a yearly office budget called the Members' Representational Allowance, or MRA. It pays for staff, travel, district offices, mail and supplies. It cannot be used for campaigns or personal costs, and it does not include the member's own salary.</p><p>For 2026, individual allowances ranged from $1,849,149 to $2,088,499, with an average of $1,928,100, according to the Congressional Research Service (report R40962). Amounts differ mainly because of distance from Washington, local rent and the number of home addresses in the district. Money that isn't spent is not kept by the member.</p><p>We did not find a public list of each office's own allowance, so this site doesn't show how much of its allowance an office has left.</p></section>
<section class="card pale"><h2>Why a quarter can look odd</h2><p>The House reports bills when they are paid. A quarter can include rent, mail or equipment from months earlier, and a few from earlier years. Year-end staff payments also raise October to December. That's why member pages show {len(QS)} quarters side by side.</p></section>
<section class="card"><h2>How staff pay is ranked</h2><p>For each office and title we use the highest regular pay for someone who held that title for the whole quarter. These are left out of the rankings:</p><ul><li>people who started or left during the quarter</li><li>rows that reach back before the quarter, since they can include back pay</li><li>separate one-time payments</li><li>shared, part-time and temporary employees</li><li>quarter pay under {usd(FLOOR)}, which usually means part-time or shared work</li><li>quarter pay over {usd(CAP[int(Q[:4])])}, which likely includes a one-time payment</li></ul><p>Annual rate is quarter pay times four. A title is ranked only if at least 50 offices have it. Similar titles are grouped, such as Press Secretary with Communications Director, and Constituent Services Representative with Caseworker. Deputy titles are not grouped with the main title.</p><p>Staff names are never shown. They are dropped before anything is saved for this site.</p></section>
<section class="card blue"><h2>Up and down is not a score</h2><p>▲ and ▼ show change in office spending from the same period a year earlier. A rise can mean a large mailing or a new district office; a drop can mean a late invoice. This is not a stock market and nothing here is for sale.</p></section>
<section class="card"><h2>Categories</h2>{table("<th>Category</th><th>What it covers</th>", [f"<tr><td>{c}</td><td>{CAT_TXT[c]}</td></tr>" for c in CATS], sort=False)}</section>
<section class="card"><h2>Votes and bills</h2><p>Missed votes counts every roll call where the Clerk lists the member as Not Voting, including quorum calls, while the member was in office. {MISS}</p><p>Bills covers House bills and joint resolutions. {BCTX}</p></section>
<section class="card"><h2>The Senate</h2><p>Senate office spending comes from the Report of the Secretary of the Senate, a PDF published twice a year. Unlike the House, it lists each office's budget, so senator pages show what was left. The newest full report we could load covers {hn(H)}. We check each office's staff rows against the payroll total printed in the report. Senate staff pay is ranked for people who held a title for the whole six months, between {usd(SFLOOR)} and {usd(SCAP)}.</p><p>Senate votes come from Voteview, a public research database.</p></section>
<section class="card"><h2>ZIP lookup</h2><p>ZIP results use Census areas that approximate ZIP codes, and {f'the district lines of the {nth(N)} Congress' if N > 119 else chr(39).join(('today','s districts (119th Congress)'))}.{NEWL}</p></section>
<section class="card"><h2>Three kinds of money</h2><p>Office spending is taxpayer money the member's office uses. Federal awards are decided by agencies. Campaign money is private. They are separate, and nothing here suggests one caused another.</p></section></div><section class="card" id="sources"><h2>All sources and dates</h2><ul class="srcs"><li><b>House office spending:</b> U.S. House Statement of Disbursements, {qn(QS[0])} to {qn(Q)}.</li><li><b>House votes:</b> Office of the Clerk, U.S. House.</li><li><b>Senate office spending:</b> Report of the Secretary of the Senate.</li><li><b>Senate votes:</b> Voteview Congressional Roll-Call Votes Database.</li><li><b>Bills:</b> GovInfo bill status files.</li><li><b>Campaign money:</b> Federal Election Commission.</li><li><b>Federal awards:</b> USAspending.gov.</li><li><b>Members, terms and ages:</b> congress-legislators public data.</li><li><b>Jobs before Congress:</b> Wikidata.</li><li><b>ZIP codes and districts:</b> U.S. Census Bureau.</li></ul></section>''')
    trust_pages()
    # home
    tot = sum(x["q"]["total"] for x in M if x["q"]); GRID = "AK@0,0 ME@0,10 VT@1,9 NH@1,10 WA@2,0 ID@2,1 MT@2,2 ND@2,3 MN@2,4 IL@2,5 WI@2,6 MI@2,7 NY@2,8 RI@2,9 MA@2,10 OR@3,0 NV@3,1 WY@3,2 SD@3,3 IA@3,4 IN@3,5 OH@3,6 PA@3,7 NJ@3,8 CT@3,9 CA@4,0 UT@4,1 CO@4,2 NE@4,3 MO@4,4 KY@4,5 WV@4,6 VA@4,7 MD@4,8 DE@4,9 AZ@5,1 NM@5,2 KS@5,3 AR@5,4 TN@5,5 NC@5,6 SC@5,7 DC@5,8 OK@6,3 LA@6,4 MS@6,5 AL@6,6 GA@6,7 HI@7,0 TX@7,3 FL@7,8 GU@7,10 MP@7,11 AS@8,9 PR@8,10 VI@8,11"
    tm = max(avg.values())
    def board(key, n=5):
        r = R[key]; rows = r["rows"]; edge = rows[0][1]; ties = sum(v == edge for _, v in rows); mul = 4 if key.startswith("pay:") else 2 if key.startswith("senate-pay-") else 1
        note = f'<p class="k">{ties} members are tied at the top. Listed by last name.</p>' if ties > n else ""
        return f'<section class="card"><h3>{ji(key.split("pay:")[-1] if "pay:" in key else key.replace("senate-pay-", "") if key.startswith("senate-pay-") else "")}{e(r["title"])}</h3><p class="k">{r["hi"]}{", annual rate" if mul > 1 else ""}</p>{leader(rows[:n], lambda v: r["fmt"](mul * v), r["pos"], edge, key == "age")}{note}<p class="more"><a href="{rurl(key)}" aria-label="See all: {e(r["title"])}">See all {len(rows)} →</a></p></section>'
    campaign_hub(board)
    if TRJ: trips_pages()
    by = lambda g: [k for k, r in R.items() if r["group"] == g]
    GROUPS = [("spending", "House spending", by("Office spending") + ["cat:" + c for c in CATS if c != "Staff pay"], f"House offices, {qn(Q)}. The timing of bills can move these numbers a lot. {S_SOD}"),
        ("staff", "House staff", by("Staff"), f"House offices, {qn(Q)}. {S_SOD}"),
        ("pay", "House pay by title", by("title"), f"House offices, {qn(Q)}. The highest regular pay for each title in each office. Annual rate is quarter pay times four. Staff names are never shown. {S_SOD}"),
        ("votes", "House votes and bills", by("Votes and bills"), f"House members, {THIS}. {MISS} {BCTX} {S_VOTE} {S_BILL}"),
        ("people", "Age and years served", [k for k in ("age", "senate-age", "house-age", "senate-lifetime-salary", "lifetime-salary") if k in by("Members")], f"House and Senate. Salary is an estimate for all years in Congress. {S_LEG}"),
        ("campaign", "Campaign money", by("Campaign"), f'{CAMP_LABEL}. <a href="/campaign-money/">All campaign money lists, by party and by state</a>. {S_SMALL}'),
        ("senate", "Senate spending, votes and bills", by("Senate"), f"Spending covers {hn(H)}. {SBIG} {MISS} {S_SS} {S_SV} {S_SB}"),
        ("senate-pay", "Senate pay by title", by("Senate staff pay by title"), f"Senators' offices, {hn(H)}. Annual rate is six-month pay times two. {S_SS}")]
    shown = [k for _, _, K, _ in GROUPS for k in K]; missing = set(R) - set(shown) - {"cat:Staff pay"}
    if missing or len(shown) != len(set(shown)): raise SystemExit(f"CHECK FAILED: lists missing from Rankings: {missing}")
    ALL = {k: board(k) for k in shown}
    groups = lambda n: "".join(f'<section class="grp" id="top-{i}"><h2 class="vh">{g}</h2><div class="shelf">{"".join(ALL[k] for k in K[:n])}</div><p class="src">{f'<a class="btn" href="/rankings/#top-{i}">See all {len(K)} lists in {g} →</a> ' if n and len(K) > n else ""}{t}</p></section>' for i, g, K, t in GROUPS)
    gnav = "".join(f'<a href="#top-{i}">{n} <span>{len(K)}</span></a>' for i, n, K, _ in GROUPS)
    med_ = '<section class="card"><h2>Typical House pay for each title</h2><p>House median, annual rate from ' + qn(Q) + " pay.</p>" + li([(rurl("pay:" + g), g, usd(4 * st.median(v for _, v in R["pay:" + g]["rows"]))) for g in TITLES]) + f'<p class="src">{S_SOD}</p></section>'
    # plain index of every list, and the same lists for the search box
    more = {"age": "old oldest young youngest ages birthday", "house-age": "old oldest young youngest ages representatives", "senate-age": "old oldest young youngest ages senators", "missed-votes": "absent attendance skipped", "senate-missed-votes": "absent attendance skipped", "lifetime-salary": "seniority longest serving years tenure", "senate-lifetime-salary": "seniority longest serving years tenure", "cat:Travel": "flights trips", "senate-travel": "flights trips", **{px + k: w for px in ("", "senate-") for k, w in (("raised", "donations fundraising fec"), ("cash", "donations fundraising fec war chest bank"), ("pac-share", "donations fundraising fec pac committees"), ("small-donor-share", "donations fundraising fec small donors unitemized grassroots"), ("own-money", "donations fundraising fec self funded loans"))}, "movers": "increase decrease change", "cat:Mail and printing": "postage"}
    # Every list by name: the user's design. A tile per list, grouped, with a find box and House / Senate buttons.
    NAMED = {"total-spending": "Office spending", "total-payroll": "Staff pay", "bills-law": "Bills that became law", "cat:Other": "Other spending"}
    def lname(k):
        if k in R and R[k]["group"] in ("Members", "Campaign"): return R[k]["title"]
        if k in NAMED: return NAMED[k]
        t = R[k]["topic"].removeprefix("Senate "); t = t.removesuffix(" pay") if "pay:" in k or "senate-pay-" in k else t
        return t[0].upper() + t[1:]
    used = []
    def tile(k, g, top):
        used.append(k); x, v = R[k]["rows"][0]; c = {"House": "H", "Senate": "S"}.get(CHAMBER(k), "B")
        words = plain_(f"{R[k]['title']} {R[k]['hi']} {R[k]['lo']} {g} {more.get(k, '')}")
        no1 = f'<span class="n1"><small>No. 1 · {e(x["last"])}</small><b class="num">{R[k]["fmt"](v)}</b></span>{mini(x)}' if top else ""
        return f'<a href="{rurl(k)}" data-c="{c}" data-w="{e(words)}" aria-label="{e(R[k]["title"])}{f", No. 1 is {e(x["name"])}, {R[k]["fmt"](v)}" if top else ""}"{f" class={tc(x)}" if top else ""}><span class="lt">{e(lname(k))}</span><i aria-hidden="true">→</i>{no1}</a>'
    plain_ = lambda t: re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()
    def lgroup(i, g, K, top=False):
        ch = {CHAMBER(k) for k in K}; tag = "Both" if len(ch) > 1 else next(iter(ch))
        return f'<section class="lg-{i}"><header><b class="ct">{len(K)}</b><div><h3>{g}</h3><small>{f"Each list shows who is No. 1 right now, {qn(Q)}." if top else "lists"}</small></div><span class="tag">{tag}</span></header><div class="tl">{"".join(tile(k, g, top) for k in K)}</div></section>'
    GI = {i: (g, K) for i, g, K, _ in GROUPS}
    index = f'<div class="allx" id="allx"><div class="strip"><h2>Every list by name</h2><small aria-live="polite">{len(shown)} lists in {len(GROUPS)} groups</small><div class="stools"><input id="lf" type="search" placeholder="Find a list, like travel" aria-label="Find a list" autocomplete="off" spellcheck="false"><button type="button" data-c="" aria-pressed="true">All</button><button type="button" data-c="H" aria-pressed="false">House</button><button type="button" data-c="S" aria-pressed="false">Senate</button></div></div><div class="lgs">{"".join(lgroup(i, *GI[i], top=i == "spending") for i in ("spending", "staff", "votes", "pay", "senate", "senate-pay", "people", "campaign"))}</div><p class="none" hidden>No list matches that. Try a word like travel, age or votes.</p><button type="button" class="btn moreg" aria-expanded="false">Show all {len(shown)} lists</button></div>'
    if sorted(used) != sorted(shown): raise SystemExit(f"CHECK FAILED: list index is missing or repeating {set(used) ^ set(shown)}")
    LISTS = [[R[k]["title"], rurl(k), f"{CHAMBER(k)} · {len(R[k]['rows'])} ranked", f"{R[k]['hi']} {R[k]['lo']} {g} {more.get(k, '')} ranking list"] for _, g, K, _ in GROUPS for k in K]
    if WH: LISTS.append(["White House pay and staff", "/white-house/", "Page", "president salary white house office staff salaries pay detailee staff count how many staff"])
    if TRJ: LISTS.append(["Privately paid trips: House", "/trips/", "Page", "travel sponsors gift travel paid by outside groups destinations"])
    LISTS += [["Campaign money: House and Senate", "/campaign-money/", "Page", "fec donations fundraising pacs cash raised election"], ["House and Senate by state and party", "/rankings/state-and-party/", "Page", "compare"], ["Jobs before Congress", "/before-congress/", "Page", "occupation career work"], ["Former members", "/former/", "Page", "past old left"], ["House votes", "/votes/", "Page", "roll call"], ["Senate votes", "/votes/senate/", "Page", "roll call"], ["All House members", "/members/", "Page", "representatives table"], ["All senators", "/senators/", "Page", "senate table"], ["All states", "/state/", "Page", "map territories"], ["Spending categories", "/category/", "Page", ""]]
    (OUT / "data/lists.json").write_text(json.dumps(LISTS, separators=(",", ":"), ensure_ascii=False))
    page("/rankings/", "Rankings: House staff pay, spending, votes and bills | MemberSpending", "Every House office ranked on staff pay by title, spending, missed votes and bills.", f'<p class="crumb">Leaderboards</p><h1>Top of every list.</h1><p class="lede">Every office, compared the same way. {len(shown)} lists in {len(GROUPS)} groups; open one to see everyone on it.</p>{index}<nav class="chips tabs" aria-label="Groups of lists">{gnav}</nav>{groups(None)}{med_}<p>More ways to compare: <a href="/rankings/state-and-party/">by state and party</a>, <a href="/before-congress/">jobs before Congress</a>.</p>')
    # comparison slider. Every slide has the same layout; opening pairs come from a role or a rank, never picked by hand.
    fv = lambda k, v: "n/a" if v is None else usd(v) if k == "$" else pc(v) if k == "%" else f"{v:.1f}" if k == "1" else f"${v:,.1f}M" if k == "M" else f"{v:,.0f}"
    rnd = lambda k, v: None if v is None else round(v, 1) if k in "%1M" else round(v)
    # rows: (label, format, value) or a plain string for a section heading. Campaign money always has its own heading.
    vote = lambda x, a, b: (lambda v: 100 * v[a] / v[b] if v.get("held", 0) >= NV["S" if x["sen"] else "H"] and v.get(b) else None)(V.get(x["b"], {}))
    tail = [("Votes missed", "%", lambda x: vote(x, "missed", "held")), ("Votes with own party", "%", lambda x: vote(x, "pl_with", "pl") if x["party"] != "Independent" else None),
        ("Bills sponsored", "n", lambda x: BL[x["b"]]["sponsored"]), ("Sponsored bills now law", "n", lambda x: BL[x["b"]]["law"]), "Campaign money (not taxpayer money)", (f"Raised, {G.CSPAN}", "$", lambda x: FEC[x["b"]]["raised"] if x["b"] in FEC else None),
        "Age and time in office", ("Age", "n", lambda x: x["age"]), ("Years in Congress", "1", lambda x: x["yrs"])]
    hc = lambda c: lambda x: x["q"]["cats"].get(c, 0) if x["full"] else None
    HR = ["Office (taxpayer money, three months)", ("Office spending", "$", lambda x: x["q"]["total"] if x["full"] else None), ("Staff pay", "$", hc("Staff pay")), ("Travel", "$", hc("Travel")), ("Mail and printing", "$", hc("Mail and printing")), ("Ads and town hall calls", "$", hc("Ads and town hall calls")),
        ("People on staff", "n", lambda x: x["q"]["staff"] if x["full"] else None), ("Chief of staff, a year", "$", lambda x: 4 * p if x["q"] and (p := good(Q, x, CHIEF)) else None), "Votes and bills"] + tail
    sfull = {x["b"] for x in SF}; sbr = RANK["senate-budget-left"]; sv_ = lambda f: lambda x: f(x["sh"]) if x["b"] in sfull else None
    SR = ["Office (taxpayer money, six months)", ("Office spending", "$", sv_(lambda h: h["total"])), ("Staff pay", "$", sv_(lambda h: h["cats"].get("Staff pay", 0))), ("Travel", "$", sv_(lambda h: h["cats"].get("Travel", 0))), ("People on staff", "n", sv_(lambda h: h["staff"])),
        ("Chief of staff, a year", "$", lambda x: 2 * p if x["sh"] and (p := sgood(x, CHIEF)) else None), (f"{BFY} budget left", "%", lambda x: 100 * x["ss"]["budget"][BFY]["left"] / x["ss"]["budget"][BFY]["auth"] if x["b"] in sbr else None), "Votes and bills"] + tail
    vals = lambda RR, x: [rnd(t[1], t[2](x)) for t in RR if t.__class__ is tuple]
    def mean(RR, L):
        o = []
        for t in RR:
            if t.__class__ is tuple:
                v = [a for x in L if (a := t[2](x)) is not None]; o.append(round(st.mean(v), 1 if t[1] in "%1M" or t[1] == "n" else 0) if v else None)
        return o
    lab = lambda RR, avg=False: [t if t.__class__ is str else [t[0], "1" if avg and t[1] == "n" else t[1]] for t in RR]
    # Each label opens the ranking for its own chamber.
    UH = {"House members": "/members/", "Office spending": rurl("total-spending"), "Staff pay": rurl("total-payroll"), "Travel": rurl("cat:Travel"), "Mail and printing": rurl("cat:Mail and printing"), "Ads and town hall calls": rurl("cat:Ads and town hall calls"), "People on staff": rurl("team-size"), "Chief of staff, a year": rurl("pay:" + CHIEF),
        "Votes missed": rurl("missed-votes"), "Votes with own party": "/rankings/#top-votes", "Bills sponsored": rurl("bills-sponsored"), "Sponsored bills now law": rurl("bills-law"), f"Raised, {G.CSPAN}": rurl("raised"), "Age": rurl("house-age"), "Years in Congress": rurl("lifetime-salary")} | {g: rurl("pay:" + g) for g in TITLES}
    US = {"Office spending": rurl("senate-total-spending"), "Staff pay": rurl("senate-staff-pay"), "Travel": rurl("senate-travel"), "People on staff": rurl("senate-team-size"), "Chief of staff, a year": rurl("senate-pay-" + slug(CHIEF)), f"{BFY} budget left": rurl("senate-budget-left"),
        "Votes missed": rurl("senate-missed-votes"), "Votes with own party": "/rankings/#top-senate", "Bills sponsored": rurl("senate-bills-sponsored"), "Sponsored bills now law": rurl("senate-bills-law"), f"Raised, {G.CSPAN}": rurl("senate-raised"), "Age": rurl("senate-age"), "Years in Congress": rurl("senate-lifetime-salary")}
    def tale(L, A, B, skip=False, U=UH):
        """Two columns of numbers with a bar behind each. A bar's length compares the two sides on that line only."""
        o = []; i = 0
        for t in L:
            if t.__class__ is str: o.append(f'<tr class="g"><th colspan="3">{e(t)}</th></tr>'); continue
            a, b = A[i], B[i]; i += 1
            if b is None and (skip or a is None): continue
            m = max(a or 0, b or 0) or 1
            c = lambda v: f'<td style="--w:{max(0, (v or 0)/m):.2f}"><b>{fv(t[1], v)}</b><i></i></td>'
            o.append(f'<tr>{c(a)}<th scope="row">{ji(t[0])}{f'<a href="{U[t[0]]}">{e(t[0])}</a>' if t[0] in U else e(t[0])}</th>{c(b)}</tr>')
        return f'<table class="tale"><tbody>{"".join(o)}</tbody></table>'
    pic = lambda x: f'<img class="pic" src="/photos/m/{x["b"]}.webp" alt="">' if x["photo"] else f'<span class="pic {pc_(x)}" aria-hidden="true">{x["m"]["name"]["first"][0]}{x["last"][0]}</span>'
    txt = lambda t, c="": f'<span class="pic {c}" aria-hidden="true">{t}</span>'
    sym = lambda t, c="": f'<span class="pic {c} sy0" aria-hidden="true">{t}</span>'; art = lambda f: f'<img src="/art/{f}" alt="" loading="lazy">'
    ICON = sym(ji("Chief of Staff", "jb"))
    who = lambda x: (pic(x), x["name"], f'{x["party"]} · {x["dist"]}', x["url"])
    def side(im, name, sub, u=None): c = re.search(r'class="pic p([DRI])\b', im) or re.match(r"(Democrat|Republican|Independent) ", sub); return f'<div class="side{" t" + c[1][0] if c else ""}">{im}<b>{f'<a href="{u}">{e(name)}</a>' if u else e(name)}</b><small>{sub}</small></div>'
    def slide(kind, t, A, B, body, text, u, more, src):
        return f'<section class="slide" data-kind="{kind}" data-title="{"Compare any two members" if kind in ("SS", "HH") else e(t)}" aria-roledescription="slide" aria-label="{e(t)}"><div class="duel">{side(*A)}<div class="mat"><span class="versus" aria-hidden="true"><i>V</i><i>S</i></span><p class="per">{ {"SS": f"Office spending is {hn(H)}", "boss": f"Annual pay · {qn(Q)}"}.get(kind, f"Office spending is {qn(Q)}") }</p>{body}<div class="say"><p>{text}</p><a href="{u}">{more} →</a></div></div>{side(*B)}</div><p class="src">{src}</p></section>'
    med = lambda k, m: m * st.median(v for _, v in R[k]["rows"])
    led = lambda t, L, alt: next((x for x in L for r_ in x["m"].get("leadership_roles", []) if r_["title"] == t and D(r_["start"]) <= TODAY < D(r_.get("end", "2999-01-01"))), alt)
    ST = [s for s in STATES if s not in DELEG and any(x["state"] == s for x in M)]; size = lambda s: sum(x["state"] == s for x in M)
    dele = {s: [size(s)] + mean(HR, [x for x in M if x["state"] == s]) for s in ST}; TL = ["House delegation", ["House members", "n"], *(["Average House office (taxpayer money, three months)"] + lab(HR, True)[1:])]
    CH = sorted((x for x, _ in diff), key=lambda x: (x["last"], x["name"])); pays = lambda x: [rnd("$", 4 * p) if (p := good(Q, x, g)) else None for g in TITLES]
    boss = lambda x: ([[g, "$"] for g in TITLES], [round(rate(x["m"], TODAY))] * len(TITLES), pays(x))
    c0 = R["chief-vs-member"]["rows"][0][0]
    h1, h2 = led("Speaker of the House", M, M[0]), led("House Minority Leader", M, M[1]); s1, s2 = led("Senate Majority Leader", SENS, SENS[0]), led("Senate Minority Leader", SENS, SENS[1]); t1, t2 = sorted(ST, key=lambda s: -size(s))[:2]
    PT = {p: [x for x in M if x["party"] == p] for p in ("Democrat", "Republican")}
    S_FEC = f"Campaign money: Federal Election Commission, {G.CSPAN} election cycle."; S_H = f"{S_SOD} Votes: Office of the Clerk. Bills: GovInfo. {S_FEC}"; S_S = f"{S_SS} Votes: Voteview. Bills: GovInfo. {S_FEC}"
    BARS = "Each bar compares the two sides on that line only."; YR = "Annual rate is quarter pay times four"
    vm = lambda L: [a for x in L if (a := vote(x, "missed", "held")) is not None]; vp = lambda L: [a for x in L if x["party"] != "Independent" and (a := vote(x, "pl_with", "pl")) is not None]
    both = lambda L, tot, n, ch, rolls, npl: [len(L), round(tot), round(n, 1), round(ch), rolls, round(100 * npl / rolls, 1), round(st.mean(vm(L)), 1), round(st.mean(vp(L)), 1), round(st.mean(BL[x["b"]]["sponsored"] for x in L if served(x)), 1), sum(BL[x["b"]]["law"] or 0 for x in L), round(st.mean(FEC[x["b"]]["raised"] for x in L if x["b"] in FEC)), round(st.mean(x["age"] for x in L), 1), round(st.mean(x["yrs"] for x in L), 1)]
    CL = [["Members", "n"], "Average office (taxpayer money)", ["Office spending, a month", "$"], ["People on staff", "1"], ["Median chief of staff, a year", "$"], "Votes and bills", ["Roll call votes held", "n"], ["Votes split by party", "%"], ["Average votes missed", "%"], ["Average votes with own party", "%"], ["Bills sponsored, per member", "1"], ["Sponsored bills now law, total", "n"], "Campaign money (not taxpayer money)", [f"Average raised, {G.CSPAN}", "$"], "Age and time in office", ["Average age", "1"], ["Average years in Congress", "1"]]
    spl = SV["party_line"]
    H2 = both(M, st.mean(x["q"]["total"] for x in FULL) / 3, st.mean(x["q"]["staff"] for x in FULL), med("pay:" + CHIEF, 4), sum(VOTES["count"].values()), VOTES["party_line"])
    S2 = both(SENS, st.mean(x["sh"]["total"] for x in SF) / 6, st.mean(x["sh"]["staff"] for x in SF), med("senate-pay-chief-of-staff", 2), len(SV["rolls"]), spl)
    def pair(kind, t, x, y, RR, text, u, more, src): return slide(kind, t, who(x), who(y), tale(lab(RR), vals(RR, x), vals(RR, y), U=US if kind == "SS" else UH), text, u, more, src)
    slides = [
        pair("SS", "Compare any two senators", s1, s2, SR, f"{BARS} {SBIG}", "/senators/", "See all senators", S_S + " Two senators are picked at random every hour."),
        pair("HH", "Compare any two House members", h1, h2, HR, BARS, "/members/", "See all House members", S_H + " Two members are picked at random every hour."),
        slide("boss", "The boss vs. the chief of staff", who(c0), (ICON, "The office staff", "Highest pay for each title, annual rate"), tale(*boss(c0), True), f'In {len(over)} of {len(diff)} House offices, the chief of staff is paid more than the member. The left side is the member\'s own salary on every line.', rurl("chief-vs-member"), "See every office", S_SOD + f" {YR}. Titles with no regular full-quarter pay are left out. Member pay: Congressional Research Service. Opens on the largest difference; ties go by last name."),
        slide("TT", "Compare any two states", (sym(art(f"state/{t1.lower()}.svg")), STATES[t1], "House members, on average", f"/state/{t1.lower()}/"), (sym(art(f"state/{t2.lower()}.svg")), STATES[t2], "House members, on average", f"/state/{t2.lower()}/"), tale(TL, dele[t1], dele[t2]), "Averages for each state's current House members.", "/state/", "See every state", S_H + " Opens on the two largest delegations."),
        slide("", "Democrats vs. Republicans in the House", (sym(animal("donkey", 1, True), "pD"), "Democrats", f"{len(PT['Democrat'])} House members, on average"), (sym(animal("elephant", 1, True), "pR"), "Republicans", f"{len(PT['Republican'])} House members, on average"), tale(lab(HR, True), mean(HR, PT["Democrat"]), mean(HR, PT["Republican"])), BARS, "/rankings/state-and-party/", "See spending by state and party", S_H),
        slide("", "The House vs. the Senate", (sym(seats_svg([(56, 30), (48.5, 26), (41, 22), (33.5, 18), (26, 14)], 2.4)), "House", "Current members"), (sym(seats_svg([(55, 16), (43, 12), (31, 8)], 4.3)), "Senate", "Current members"), tale(CL, H2, S2, U={"Average age": rurl("age")}), "Senators represent whole states, so their offices are larger.", "/senators/", "See the Senate", f"{S_H} Senate: {S_SS[8:]} Votes: Voteview.")]
    ent = lambda x: [x["b"] if x["photo"] else "", x["name"], f'{x["last"]}, {x["m"]["name"]["first"]} ({x["dist"]})', x["url"], f'{x["party"]}, {x["dist"]}']
    tapes()
    (OUT / "data/matchups.json").write_text(json.dumps(dict(H=dict(l=lab(HR), r=[ent(x) + [vals(HR, x), round(rate(x["m"], TODAY)), pays(x)] for x in M]), S=dict(l=lab(SR), r=[ent(x) + [vals(SR, x)] for x in SENS]), T=dict(l=TL, r=[["", STATES[s], STATES[s], f"/state/{s.lower()}/", s, dele[s]] for s in ST]), B=[[g, "$"] for g in TITLES], U=dict(H=UH, S=US)), separators=(",", ":"), ensure_ascii=False))
    strip = lambda t, sub="", tools="", id="": f'<div class="strip"{f' id="{id}"' if id else ""}><h2>{t}</h2>{f"<small>{sub}</small>" if sub else ""}{f'<div class="stools">{tools}</div>' if tools else ""}</div>'
    arrows = lambda what: f'<div class="pg" data-what="{what}" hidden><span></span><button type="button" data-d="-1" aria-label="Previous {what.lower()}">←</button><button type="button" data-d="1" aria-label="Next {what.lower()}">→</button></div>'
    dtools = f'<button type="button" data-slide="0" aria-pressed="true">Senate</button><button type="button" data-slide="1" aria-pressed="false">House</button><button type="button" data-go="-1" aria-label="Previous comparison">←</button><span id="at" class="num">1 / {len(slides)}</span><button type="button" data-go="1" aria-label="Next comparison">→</button><button type="button" id="rando" hidden>Random</button>'
    deck = f'<section class="deck" id="deck" aria-roledescription="carousel" aria-label="Comparisons">{strip("Compare any two members", "A longer bar is more, not better.", dtools)}<div class="reel" tabindex="0" aria-label="Comparison slides">{"".join(slides)}</div></section>'
    laws = sum(BL[x["b"]]["law"] or 0 for x in M); nv = sum(VOTES["count"].values())
    allq = [m for m in SOD["members"].values()]
    q4 = lambda q: f"{q[4:].strip('-').upper()} {q[:4]}"
    def index(name, c, u):
        v = [sum((m[q]["total"] if c is None else m[q]["cats"].get(c, 0)) for m in allq if q in m) for q in QS]; i = QS.index(PQ); d = v[-1] - v[i]
        return f'<a href="{u}"{' class="navy"' if c is None else ""}><span>{name}</span><b>${v[-1]/1e6:,.1f}M</b><span class="chg">{chip((d, 100*d/v[i]))} from a year ago</span>{spark(v, 280, 46, (d, d)).replace("<svg ", f'<svg preserveAspectRatio="none" data-v="{";".join(f"{qn(q)}|{round(a)}" for q, a in zip(QS, v))}" ')}<span class="ax"><span>{q4(QS[0])}</span><span>{q4(QS[-1])}</span></span></a>'
    idx = index("All offices", None, rurl("total-spending")) + "".join(index(c, c, rurl("cat:" + c)) for c in CATS)
    byn = sorted(STATES, key=lambda s: (-SA[s]["seats"], STATES[s])); pos = {t.split("@")[0]: t.split("@")[1].split(",") for t in GRID.split()}; ac = lambda c: '<span class="flat">n/a</span>' if c is None else chip((0, c))
    def tile(s):
        g = SA[s]; row, col = pos[s]; seat = f'{g["seats"]} seat{"" if g["seats"] == 1 else "s"}'
        return f'<a href="/state/{s.lower()}/" class="{held(s)}" style="--r:{int(row)+1};--c:{int(col)+1}" data-n="{STATES[s]}" data-seats="{g["seats"]}" data-avg="{K(g["avg"])}" data-chg="{arrow(g["chg"])}" data-miss="{pc(g["miss"]) if g["miss"] is not None else "n/a"}" data-yrs="{f"{g['yrs']:.1f}" if g["yrs"] is not None else "n/a"}" aria-label="{STATES[s]}, {seat}, average {K(g["avg"])}, change {arrow(g["chg"])}"><b>{s}</b><span>{seat}</span><span class="m1">{K(g["avg"])}</span><span class="m2">{ac(g["chg"])}</span><span class="m3">{pc(g["miss"]) if g["miss"] is not None else "n/a"}</span></a>'
    def cnt(L): return {p: sum(x["party"][0] == p for x in L) for p in "DRI"}
    HV = [x for x in M if x["state"] not in DELEG]; hc, sc = cnt(HV), cnt(SENS); vac_h = 435 - len(HV)
    def held(s): c = cnt(inS[s]); return "sD" if c["D"] > c["R"] else "sR" if c["R"] > c["D"] else "sI" if c["I"] > c["D"] else "sT"
    split = lambda s: " · ".join(f"{n_} {p}" for p, n_ in cnt(inS[s]).items() if n_) or "vacant"
    def seats(L, total, rows, rad, val):
        """Half circle of seats: Democrats left, independents and vacant seats between, Republicans right. Each dot is one member."""
        L = [x for p in "DI" for x in L if x["party"][0] == p] + [None] * (total - len(L)) + [x for x in L if x["party"][0] == "R"]
        R0, R1 = (92 if rows < 10 else 70), 235; rs = [R0 + (R1 - R0) * i / (rows - 1) for i in range(rows)]; n_ = [round(total * a / sum(rs)) for a in rs]; n_[-1] += total - sum(n_)
        P = sorted((math.pi * (1 - i / (k - 1)), a) for a, k in zip(rs, n_) for i in range(k)); P = sorted(P, key=lambda t: (-t[0], t[1])); o = []
        for (t, a), x in zip(P, L):
            c = f'<circle cx="{250+a*math.cos(t):.1f}" cy="{246-a*math.sin(t):.1f}" r="{rad}"/>'
            o.append(f'<a href="{x["url"]}" tabindex="-1" class="p{x["party"][0]}"><title>{e(x["name"])} · {x["party"]}, {x["dist"]} · {val(x)}</title>{c}</a>' if x else c)
        return f'<svg class="hemi" viewBox="0 0 500 256" aria-hidden="true">{"".join(o)}</svg>'
    def seatmap(L, total, rows, R0, w, key):
        """Half circle of seats: Democrats left, independents and vacant seats between, Republicans right. Brighter means a bigger number on the list shown."""
        L = [x for p in "DI" for x in L if x["party"][0] == p] + [None] * (total - len(L)) + [x for x in L if x["party"][0] == "R"]
        R1 = 235; rs = [R0 + (R1 - R0) * i / (rows - 1) for i in range(rows)]; n_ = [round(total * a / sum(rs)) for a in rs]; n_[-1] += total - sum(n_)
        P = sorted(((math.pi * (1 - i / (k - 1)), a) for a, k in zip(rs, n_) for i in range(k)), key=lambda t: (-t[0], t[1])); o = []; pos_ = R[key]["pos"]; N = len(pos_)
        for (t, a), x in zip(P, L):
            c = f'<rect x="{250+a*math.cos(t)-w/2:.1f}" y="{244-a*math.sin(t)-w/2:.1f}" width="{w}" height="{w}" rx="{w/4:.1f}"/>'; k = pos_.get(x["b"]) if x else None
            o.append(f'<a href="{x["url"]}" tabindex="-1" class="p{x["party"][0]} {f"q{min(4, 5*(k-1)//N)}" if k else "q5"}{" t5" if k and k <= 5 else ""}" data-b="{x["b"]}">{c}</a>' if x else c)
        return f'<svg class="hemi" viewBox="0 0 500 254" aria-hidden="true">{"".join(o)}</svg>'
    def top5(c):
        d = SJ[c]; k = d["m"][0]; T = sorted(((v[4][0][1], b) for b, v in d["r"].items() if v[4][0] and v[4][0][1] <= 5))[:5]; byb = {x["b"]: x for x in M + SENS}
        return f'<div class="tf" data-c="{c}"{" hidden" if c == "S" else ""}><p>Top five on <span>{k[0].lower()}</span> · choose one</p><div>' + "".join(f'<button type="button" class="{tc(byb[b])}" data-b="{b}" aria-pressed="{"false" if i else "true"}">{mini(byb[b])}<span>{n} · {e(byb[b]["last"])}<b>{usd(d["r"][b][4][0][0])}</b></span></button>' for i, (n, b) in enumerate(T)) + "</div></div>"
    SEATM = {"H": [("total-spending", "Total spending"), ("total-payroll", "Staff pay"), ("missed-votes", "Votes missed"), ("bills-sponsored", "Bills sponsored")], "S": [(k, n) for k, n in (("senate-total-spending", "Total spending"), ("senate-missed-votes", "Votes missed"), ("senate-bills-sponsored", "Bills sponsored")) if k in R]}
    if len(SEATM["S"]) < 3: raise SystemExit(f"CHECK FAILED: Senate lists for the seat chart: {[k for k in R if k.startswith('senate')]}")
    kind = lambda k: "%" if "missed" in k else "n" if "bills" in k else "$"
    SJ = {c: dict(m=[[n, kind(k), st.mean(v for _, v in R[k]["rows"]), len(R[k]["rows"]), max(v for _, v in R[k]["rows"]) or 1] for k, n in SEATM[c]], r={x["b"]: [x["name"], f'{x["party"]} · {x["dist"]}', x["url"], int(x["photo"]), [[round(D_[x["b"]], 2), R[k]["pos"][x["b"]]] if x["b"] in (D_ := {y["b"]: v for y, v in R[k]["rows"]}) else None for k, _ in SEATM[c]]] for x in L}) for c, L in (("H", HV), ("S", SENS))}
    (OUT / "data/seats.json").write_text(json.dumps(SJ, separators=(",", ":"), ensure_ascii=False))
    def seatcard(c):
        x, _ = R[SEATM[c][0][0]]["rows"][0]; d = SJ[c]; big = "House" if c == "H" else "Senate"
        f1 = lambda k, v: usd(v) if k == "$" else f"{v:.1f}%" if k == "%" else f"{v:.1f}".rstrip("0").rstrip(".")
        rows = "".join(f'<button type="button" class="scs1" data-m="{i}" aria-pressed="{"false" if i else "true"}"><span class="k">{m[0]}</span><b class="v">{f1(m[1], v[0]) if v else "n/a"}</b><span class="rk2">{f"No. {v[1]} of {m[3]}" if v else "Not ranked"}</span><i class="trk"><i style="width:{100*v[0]/m[4] if v else 0:.1f}%"></i><em style="left:{100*m[2]/m[4]:.1f}%"></em></i><span class="avg">{big} average {f1(m[1], m[2])}</span></button>' for i, (m, v) in enumerate(zip(d["m"], d["r"][x["b"]][4])))
        return f'<div class="seatc {tc(x)}" data-c="{c}" aria-live="polite"{" hidden" if c == "S" else ""}><div class="sch1">{face(x, True)}<div><small>{x["party"]} · {x["dist"]}</small><b>{e(x["name"])}</b><a class="go" href="{x["url"]}">Open this member →</a></div></div><div class="scs">{rows}</div></div>'
    sbtn = lambda c: f'<div class="chips" data-c="{c}"{" hidden" if c == "S" else ""}>' + "".join(f'<button type="button" data-m="{i}" aria-pressed="{"false" if i else "true"}">{n}</button>' for i, (_, n) in enumerate(SEATM[c])) + "</div>"
    x0, x1 = R["total-spending"]["rows"][0][0], R[SEATM["S"][0][0]]["rows"][0][0]
    now = lambda c, x: f'<div class="nowseat" data-c="{c}"{" hidden" if c == "S" else ""} aria-live="polite"><small>Selected seat</small><b>{e(x["name"])}</b><span>{x["party"]} · {x["dist"]}</span></div>'
    pick = '<section id="seats">' + strip("Pick a seat", f"Current members serve until January 3, {G.y0(N + 1)}. Choose a seat to see who holds it." if TODAY < dt.date(G.y0(N + 1), 1, 3) else f"The {nth(N + 1)} Congress began January 3, {G.y0(N + 1)}. Seats here change as soon as the official member list does.", '<span id="sch"><button type="button" data-c="H" aria-pressed="true">House</button><button type="button" data-c="S" aria-pressed="false">Senate</button></span>') + f'<div class="seatw"><div class="card">{sbtn("H")}{sbtn("S")}<div class="hw"><div data-c="H">{seatmap(HV, 435, 12, 70, 9.4, "total-spending")}</div><div data-c="S" hidden>{seatmap(SENS, 100, 5, 95, 20, SEATM["S"][0][0])}</div>{now("H", x0)}{now("S", x1)}</div><p class="lg"><span><i class="pD"></i>Democrats</span><span><i class="pR"></i>Republicans</span><span><i class="pI"></i>Independents</span><span><i class="vac"></i>Vacant</span><span><i class="t5"></i>Top five</span><span>Stronger color, bigger number</span></p>{top5("H")}{top5("S")}</div>{seatcard("H")}{seatcard("S")}</div><p class="src">House spending: Statement of Disbursements, {qn(Q)}. Senate spending: Report of the Secretary of the Senate, {hn(H)}. House votes: Office of the Clerk. Senate votes: Voteview. The mark on each bar is the average. The six nonvoting delegates are not on the chart. <a href="{NAV[-1][0]}#sources">All sources and dates →</a></p></section>'
    def bop(name, c, total, need, extra, u):
        w = lambda k: f"{100*c[k]/total:.2f}%"
        return f'<a class="bop" href="{u}" aria-label="{name}: {c["D"]} Democrats, {c["R"]} Republicans, {extra}"><span class="nD"><span><b>{c["D"]}</b>Democrats</span>{animal("donkey", name != "House")}</span><span class="bm"><strong>{name}</strong><small>{extra}</small></span><span class="nR">{animal("elephant", name != "House")}<span><b>{c["R"]}</b>Republicans</span></span><span class="bt"><i class="pD" style="width:{w("D")}"></i><i class="pI" style="width:{w("I")}"></i><i class="gap"></i><i class="pR" style="width:{w("R")}"></i><em>{need} is a majority</em></span></a>'
    ind = lambda k: f'{k} independent{"" if k == 1 else "s"}' if k else ""
    power = f'<div class="power">{bop("House", hc, 435, 218, " · ".join(t for t in (ind(hc["I"]), f"{vac_h} vacant" if vac_h else "") if t) or "435 seats", "/members/")}{bop("Senate", sc, 100, 51, ind(sc["I"]) or "100 seats", "/senators/")}</div>'
    s0 = max((s for s in STATES if SA[s]["avg"]), key=lambda s: SA[s]["avg"]); g0 = SA[s0]; want = ["Office spending", "Staff pay", "Votes missed", "Years in Congress", f"Raised, {G.CSPAN}"]; flat = [t for t in TL if t.__class__ is list]
    ix = [next(i for i, t in enumerate(flat) if t[0] == w) for w in want]; sopt = lambda k: "".join(f'<option{" selected" if s == k else ""}>{STATES[s]}</option>' for s in ST)
    page("/state/", "All states and territories | MemberSpending", "House members by state, with office spending side by side.", f'<p class="crumb">States and territories</p><h1>Pick a state.</h1><p class="lede">Each tile is a state: seats, average office spending per member this quarter, and the change from a year ago. Tap one for its delegation, or put two states side by side.</p><div class="side2 mapside"><section class="card"><div class="hrow"><h2 class="kick">The map</h2><div class="chips" id="mm"><button type="button" data-k="s" aria-pressed="true">Spending</button><button type="button" data-k="c" aria-pressed="false">Change</button><button type="button" data-k="m" aria-pressed="false">Votes missed</button></div></div><nav class="usa" id="usa" data-k="s" aria-label="States">{"".join(tile(s) for s in byn)}</nav><p class="src">Blue: Democrats hold more of the state\'s House seats. Red: Republicans hold more. Split color: tied. Seats include vacant ones. Averages use offices open for the full quarter; change uses offices open in both quarters. {S_SOD} {S_VOTE}</p></section><div><section class="card pale" id="sel" aria-live="polite"><h2 class="kick">Selected · <span data-f="n">{STATES[s0]}</span></h2><div class="quad"><div><b data-f="seats">{g0["seats"]}</b><small>House seats</small></div><div><b data-f="avg">{K(g0["avg"])}</b><small>Avg office spending</small></div><div><b data-f="chg">{arrow(g0["chg"])}</b><small>vs a year ago</small></div><div><b data-f="yrs">{g0["yrs"]:.1f}</b><small>Avg years in Congress</small></div></div><p><a class="btn" data-f="go" href="/state/{s0.lower()}/">Open delegation →</a></p></section><section class="card" id="svs"><h2 class="kick">State vs. state</h2><div class="twosel"><select aria-label="First state">{sopt(t1)}</select><b>vs</b><select aria-label="Second state">{sopt(t2)}</select></div>{tale([flat[i] for i in ix], [dele[t1][i] for i in ix], [dele[t2][i] for i in ix])}<p class="src">Averages for current House members. Raised is campaign money, not taxpayer money. <a href="/#compare-states">Compare on every line →</a></p></section></div></div>')
    mapt = "".join(f'<a href="/state/{s.lower()}/" class="{held(s)}" style="--r:{int(pos[s][0])+1};--c:{int(pos[s][1])+1}" title="{STATES[s]}: {split(s)}" aria-label="{STATES[s]}: {split(s)}">{s}</a>' for s in byn)
    page("/", "MemberSpending: what your member of Congress spends", "Look up any member of Congress by name or ZIP. See how they vote, office spending, staff pay, bills and campaign money.", f'''<h1 class="vh">What Congress spends, and how it votes</h1><div class="home0"></div>{power}
{deck}
<div class="newls"><a class="newl" href="/campaign-money/"><b>New</b><span>Campaign money: {len(CAMP)} new lists<small> and a full Campaign tab on every member page. Private funds, not taxpayer money.</small></span><i>See the lists →</i></a>{'<a class="newl" href="/white-house/"><b>New</b><span>White House pay<small>: every staff title and salary the White House reports to Congress, by year. No names shown.</small></span><i>See the pay →</i></a>' if WH else ''}</div>
{example_card()}
{drops()}
{pick}
{strip(f"House spending, {qn(Q)}", f"All offices together. Change is from {qn(PQ)}.", '<a href="/category/">All categories →</a>')}<nav class="idx" aria-label="House spending, {qn(Q)}">{idx}</nav>
{strip("Top of every list", f"{len(shown)} lists", arrows("Lists"), "lists")}<nav class="chips tabs" aria-label="Groups of lists">{gnav}</nav>{groups(None)}<p class="ways">More ways to compare: <a href="/rankings/state-and-party/">by state and party</a> <a href="/before-congress/">jobs before Congress</a> <a href="/former/">former members</a></p>
{strip("Latest votes", "Blue is Democrats, red is Republicans, gray is independents. The mark on the bar is the yes votes needed.")}
<section class="vr"><div class="vh2"><h3>House <span>· through {sdate(ROLLS[-1]["date"])}</span></h3><a href="/votes/">All {len(ROLLS)} →</a>{arrows("House votes")}</div>{tickets(ROLLS, 12)}</section>
<section class="vr"><div class="vh2"><h3>Senate <span>· through {sdate(SV["rolls"][-1]["date"])}</span></h3><a href="/votes/senate/">All {len(SV["rolls"]):,} →</a>{arrows("Senate votes")}</div>{tickets(SV["rolls"], 12)}</section><p class="src">{S_ROLL} {S_SV}</p>
{strip("Every state", f"Average House office, {qn(Q)}, and change from a year ago.", '<span id="sts">Sort <button type="button" data-k="n" aria-pressed="true">Most seats</button><button type="button" data-k="a" aria-pressed="false">A to Z</button><button type="button" data-k="c" aria-pressed="false">Biggest change</button></span>')}<nav class="st15" id="st15" aria-label="Every state">{"".join(f'<a href="/state/{s.lower()}/" title="{STATES[s]}" class="{held(s)}" data-c="{abs(SA[s]["chg"] or 0):.3f}"><b>{s}</b><small>{split(s).replace(" · ", "  ")}</small><span class="num">{K(SA[s]["avg"])}</span>{ac(SA[s]["chg"])}</a>' for s in byn)}</nav><p class="lg"><i class="pD"></i>More Democrats <i class="pR"></i>More Republicans <i class="tie"></i>Tied <span class="lsrc">{S_SOD}</span></p>''')
    looks.build({**globals(), **locals(), "cnt0": globals()["cnt"]})
    seen = J(LK / "urls.json", {}); live = {x["b"]: x["url"] for x in M + SENS + FORMER}
    for b, u in live.items():
        for o in seen.setdefault(b, []):
            if o not in live.values():
                for z in ("", "votes/"):
                    if (OUT / u.strip("/") / z / "index.html").exists(): f = OUT / o.strip("/") / z / "index.html"; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Moved</title><meta name="robots" content="noindex"><link rel="canonical" href="{URL}{u}{z}"><meta http-equiv="refresh" content="0;url={u}{z}"></head><body><p>This page moved to <a href="{u}{z}">{u}{z}</a>.</p><p>Not affiliated with the U.S. House, the U.S. Senate, the FEC or USAspending.gov.</p></body></html>')
        if u not in seen[b]: seen[b].append(u)
    if not os.environ.get("MS_TODAY"): (LK / "urls.json").write_text(json.dumps(seen, indent=0, sort_keys=True))
    page("/404.html", "Page not found | MemberSpending", "Page not found.", '<h1>Page not found</h1><p class="lede">Try the <a href="/members/">member list</a> or <a href="/">search by ZIP or name</a>.</p>', index=False)
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{URL}{p}</loc></url>" for p in PAGES) + "</urlset>")
    if INKEY: (OUT / f"{INKEY}.txt").write_text(INKEY)
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {URL}/sitemap.xml\n")
    print(len(M), "members,", len(FULL), "full-quarter offices,", len(PAGES), "pages; titles:", TITLES, "| chiefs above member:", len(over), "/", len(diff), "| wiki:", len(WIKI))
main()
