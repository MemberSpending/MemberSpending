"""data/build + data/raw -> site/ : plain HTML, one CSS file, one JS file. Standard library only."""
import csv, json, math, os, re, html, shutil, statistics as st, pathlib, datetime as dt, unicodedata
from collections import defaultdict, Counter
ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW, LK, BLD, OUT = ROOT / "data/raw", ROOT / "data/lookup", ROOT / "data/build", ROOT / "site"
J = lambda p, d=None: json.loads(p.read_text()) if p.exists() else d
TODAY = dt.date.today(); URL = "https://memberspending.com"; CONGRESS = 119
SOD, VOTES, BILLS, FEC, ROLLS = (J(BLD / f"{n}.json") for n in ("sod", "votes", "bills", "fec", "rolls"))
ZIPS, SHAPES = J(LK / "zip_districts.json"), J(LK / "district_shapes.json", {})
AWARDS, AGENCY, WIKI = J(RAW / "awards.json"), J(RAW / "agencies.json", {}), J(RAW / "wikidata.json", {})
Q = SOD["quarters"][-1]; QS = SOD["quarters"]; FY = max(int(k[:4]) for k in AWARDS)
MON = {"1": "Jan–Mar", "2": "Apr–Jun", "3": "Jul–Sep", "4": "Oct–Dec"}
qn = lambda q: f"{MON[q[5]]} {q[:4]}"
qstart = lambda q: dt.date(int(q[:4]), int(q[5]) * 3 - 2, 1)
FLOOR, CAP = 11250, {2024: 53025, 2025: 56425, 2026: 57000}  # full-time quarter pay range seen in the report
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
    return f"{s}${a/1e9:.2f} billion" if a >= 1e9 else f"{s}${a/1e6:.1f} million" if a >= 1e6 else usd(x)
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
LEFT = [m for m in json.loads((RAW / "legislators-historical.json").read_text()) if m["terms"][-1]["end"] >= "2025-01-04" and m["terms"][-1]["type"] in ("rep", "sen")]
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
        age=TODAY.year - born.year - ((TODAY.month, TODAY.day) < (born.month, born.day)), life=life, yrs=yrs, sen=sen, ends=D(t["end"]), slug=slug(f"{name}-{s}-{'senate' if sen else d if d else 'at-large'}"),
        seat="Senator" if sen else ("Delegate" if s != "PR" else "Resident Commissioner") if s in DELEG else "Representative",
        where=STATES[s] if s in DELEG or sen else f"{STATES[s]}, {'at-large district' if not d else ordn(d) + ' district'}", sod={} if sen else SOD["members"].get(b, {}), photo=(RAW / f"photos/{b}.jpg").exists())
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
    return p if p and FLOOR - 1 <= p <= CAP[int(q[:4])] + 1 else None
avg = {c: st.mean(x["q"]["cats"].get(c, 0) for x in FULL) for c in CATS}
R = {}   # key -> dict(title, rows[(member, value)], fmt, intro, ...)
RANK = defaultdict(dict)
def ranking(key, title, vals, fmt, intro, src, hi="Highest", lo="Lowest", group="", col="", cols=()):
    rows = sorted(vals, key=lambda r: (-r[1], r[0]["last"])); pos = {}; last = None
    for i, (x, v) in enumerate(rows, 1):
        if v != last: at = i; last = v
        pos[x["b"]] = at; RANK[key][x["b"]] = (at, len(rows))
    R[key] = dict(title=title, rows=rows, pos=pos, fmt=fmt, intro=intro, src=src, hi=hi, lo=lo, group=group, col=col or title, cols=cols)
S_SOD = f"Source: U.S. House Statement of Disbursements, {qn(Q)}."
S_VOTE = f"Source: Office of the Clerk, U.S. House, roll call votes of the {CONGRESS}th Congress through {day(D(VOTES['last']))}."
S_BILL = f"Source: GovInfo bill status files (H.R. and H.J.Res.), {CONGRESS}th Congress, updated {day(D(BILLS['updated']))}."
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
SV = J(BLD / "senate.json"); S_SV = f"Source: Voteview Congressional Roll-Call Votes Database, {CONGRESS}th Congress through {day(D(SV['last']))}."
V = {**VOTES["members"], **SV["members"]}; voters = [x for x in M if x["state"] not in DELEG and V.get(x["b"], {}).get("held", 0) >= 50]
MISS = "Members can miss votes for illness, family events, or campaigning; the record doesn't give reasons."
ranking("missed-votes", "Missed votes", [(x, 100 * V[x["b"]]["missed"] / V[x["b"]]["held"]) for x in voters], pc, "Share of roll calls where the member is recorded as Not Voting, counting only votes held while they were in office. " + MISS, S_VOTE, "Most missed", "Fewest missed", "Votes and bills", "Share missed", (("Missed", lambda x: V[x["b"]]["missed"], lambda v: f"{v:,.0f}"), ("Votes held", lambda x: V[x["b"]]["held"], lambda v: f"{v:,.0f}")))
for P in ("Democrat", "Republican"):
    nm = {"Democrat": "Democrats", "Republican": "Republicans"}[P]
    ranking("party-votes-" + nm.lower(), f"Votes with party: {nm}", [(x, 100 * V[x["b"]]["pl_with"] / V[x["b"]]["pl"]) for x in voters if x["party"] == P and V[x["b"]]["pl"]], pc, "Share of party-line votes where the member voted with their own party's majority. A party-line vote is one where most Democrats voted one way and most Republicans the other. Not Voting and Present are left out.", S_VOTE, "Most often voted with their party", "Most often voted against their own party", "Votes and bills", "With party", (("Votes counted", lambda x: V[x["b"]]["pl"], lambda v: f"{v:,.0f}"),))
BL = BILLS["members"]; BCTX = "Most bills never get a vote; many ideas pass as part of other bills."
for k, t, i in (("sponsored", "Bills sponsored", "Bills and joint resolutions each member introduced as lead sponsor this Congress."), ("law", "Sponsored bills that became law", "Bills and joint resolutions each member sponsored this Congress that became law.")):
    ranking("bills-" + k, t, [(x, BL[x["b"]][k]) for x in M], lambda v: f"{v:.0f}", f"{i} {BCTX}", S_BILL, "Most", "Fewest", "Votes and bills", "Bills")
sv = [x for x in SENS if V.get(x["b"], {}).get("held", 0) >= 50]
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
for k, t, i in (("sponsored", "Senate bills sponsored", "Bills and joint resolutions each senator introduced as lead sponsor this Congress."), ("law", "Senate bills that became law", "Bills and joint resolutions each senator sponsored this Congress that became law.")):
    ranking("senate-bills-" + k, t, [(x, BL[x["b"]][k]) for x in SENS], lambda v: f"{v:.0f}", f"{i} {BCTX}", S_SB, "Most", "Fewest", "Senate", "Bills")
ranking("senate-age", "Senate age", [(x, x["age"]) for x in SENS], lambda v: f"{v:.0f}", f"Ages of current senators on {day(TODAY)}.", S_LEG, "Oldest", "Youngest", "Senate", "Age")
ranking("senate-lifetime-salary", "Senators: years served and salary", [(x, x["life"]) for x in SENS], usd, "Estimated total salary from Congress, House and Senate, for every day served at the pay rate in effect. Estimate, salary only: benefits, pensions and outside income are not included. Leadership pay is counted from 2009 on.", S_LEG + " Pay rates: Congressional Research Service report 97-1011.", "Longest serving", "Newest", "Senate", "Estimated salary", (("Years served", lambda x: x["yrs"], lambda v: f"{v:.1f}"),))
ranking("lifetime-salary", "Years served and salary from Congress", [(x, x["life"]) for x in M], usd, "Estimated total salary from Congress, House and Senate, for every day served at the pay rate in effect. Estimate, salary only: benefits, pensions and outside income are not included. Leadership pay is counted from 2009 on.", S_LEG + " Pay rates: Congressional Research Service report 97-1011.", "Longest serving", "Newest", "Members", "Estimated salary", (("Years served", lambda x: x["yrs"], lambda v: f"{v:.1f}"),))
ranking("age", "Age", [(x, x["age"]) for x in M], lambda v: f"{v:.0f}", f"Ages of current House members on {day(TODAY)}. The average is {st.mean(x['age'] for x in M):.1f} and the median is {st.median(x['age'] for x in M):.0f}.", S_LEG, "Oldest", "Youngest", "Members")
rurl = lambda k: f"/category/{slug(k[4:])}/" if k.startswith("cat:") else f"/rankings/pay/{slug(k[4:])}/" if k.startswith("pay:") else f"/rankings/{k}/"

# ---------- html
PAGES = []; TAPE = ""
GID = os.environ.get("GA4_ID", ""); INKEY = os.environ.get("INDEXNOW_KEY", "")
GA = f'<script async src="https://www.googletagmanager.com/gtag/js?id={GID}"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}gtag("js",new Date());gtag("config","{GID}",{{page_location:location.origin+location.pathname}})</script>' if GID else ""
NAV = [("/", "Overview"), ("/members/", "House"), ("/senators/", "Senate"), ("/votes/", "Votes"), ("/state/", "States"), ("/category/", "Categories"), ("/rankings/", "Rankings"), ("/how-it-works/", "How it works")]
SECTION = [("/member", "/members/"), ("/former", "/members/"), ("/senator", "/senators/"), ("/votes", "/votes/"), ("/state", "/state/"), ("/district", "/state/"), ("/category", "/category/"), ("/rankings", "/rankings/"), ("/before", "/rankings/"), ("/how", "/how-it-works/")]
BAR5 = [("/", "Home", "M4 16l5-5 4 3 7-7"), ("/members/", "House", "M4 11l8-6 8 6v8H4z"), ("/votes/", "Votes", "M5 12l5 5 9-10"), ("/state/", "States", "M4 5h16v14H4zM4 10h16M10 5v14"), ("/rankings/", "Rank", "M5 19v-7M10 19V6M15 19v-9M20 19H4")]
MARK = '<rect width="32" height="32" rx="6" fill="#fff"/><path d="M6 22l6-7 5 4 8-9" fill="none" stroke="#c8102e" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/><circle cx="25" cy="9.5" r="3.2" fill="#1d4ed8"/>'
LOGO = f'<svg viewBox="0 0 32 32" aria-hidden="true">{MARK}</svg>'
def page(path, title, desc, body, img=None, index=True, tint=""):
    global TAPE
    TAPE = TAPE or tape()
    on = next((u for pre, u in SECTION if path.startswith(pre)), "/" if path == "/" else "")
    f = OUT / path.strip("/") / "index.html" if not path.endswith(".html") else OUT / path.strip("/")
    f.parent.mkdir(parents=True, exist_ok=True)
    if index: PAGES.append(path)
    f.write_text(f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{URL}{path}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:type" content="website"><meta property="og:url" content="{URL}{path}">{f'<meta property="og:image" content="{URL}{img}">' if img else ''}
<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="/style.css"><script src="/app.js" defer></script>{GA}</head><body>
{TAPE}<header class="top"><div class="wrap"><a class="logo" href="/">{LOGO}<span>Member<b>Spending</b></span></a><nav id="nav" aria-label="Main">{"".join(f'<a href="{u}"{" aria-current=page" if on == u else ""}>{n}</a>' for u, n in NAV)}</nav><form class="find" id="findform" role="search" action="/"><button aria-label="Search"><svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6"/><path d="M16 16l4 4"/></svg></button><input id="find" name="q" type="search" placeholder="Your ZIP code or a name" aria-label="ZIP code or a name" autocomplete="off" spellcheck="false" aria-controls="hits"><ul class="hits" id="hits" aria-live="polite"></ul></form><button type="button" class="ib" id="mfind" aria-label="Search" aria-expanded="false"><svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6"/><path d="M16 16l4 4"/></svg></button><button type="button" class="ib" id="menu" aria-label="Menu" aria-expanded="false" aria-controls="nav"><svg viewBox="0 0 24 24"><path d="M5 7h14M5 12h14M5 17h14"/></svg></button></div></header>
<main class="wrap{" " + tint if tint else ""}">{body}</main>
<footer><div class="wrap"><div><p>Data: U.S. House Statement of Disbursements, Office of the Clerk, Secretary of the Senate, GovInfo, Voteview, USAspending.gov, Federal Election Commission, U.S. Census Bureau, Wikidata. Newest House office spending: {qn(QS[-1])}.</p><p>▲ and ▼ show change in office spending from the same period a year earlier. Up or down is not good or bad. This is not a stock market and nothing here is for sale. Not affiliated with the U.S. House, the U.S. Senate, the FEC or USAspending.gov.</p></div><nav aria-label="Footer">{" · ".join(f'<a href="{u}">{n}</a>' for u, n in NAV[1:])}</nav></div></footer>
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
    return f'<div class="tape" aria-label="Largest changes in office spending"><div class="run"><div>{one.replace(" TAB", "")}</div><div aria-hidden="true">{one.replace("TAB", "tabindex=-1")}</div></div><button type="button" id="pause" aria-pressed="false">Pause</button></div>'
def leader(L, fmt, pos=None, top=None):
    """Leaderboard rows. pos gives ranks (ties share one); top is the value a full bar stands for."""
    bar = lambda v: f'<i class="lb"><i style="width:{max(0, min(100, 100*v/top)):.0f}%"></i></i>' if top else ""
    return '<ol class="lead">' + "".join(f'<li class="{tc(x)}"><a href="{x["url"]}">{f'<span class="rk">{pos[x["b"]]}</span>' if pos else ""}{face(x)}<span class="nm">{e(x["name"])}<small>{x["party"]}, <span class="nw">{x["dist"]}</span></small>{bar(v)}</span><b class="num">{fmt(v)}</b></a></li>' for x, v in L) + "</ol>"
mcell = lambda x: f'<td><span class="cellm">{face(x)}{link(x)}</span></td><td class="hide-s">{x["party"]}</td><td>{x["dist"]}</td>'
MH = '<th>Member</th><th class="hide-s">Party</th><th>District</th>'
def table(head, rows, id=None, sort=True):
    return f'<div class="scroll"><table{" class=sort" if sort else ""}{f" id={id}" if id else ""}><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
def cell(v, fmt): return f'<td class="n" data-v="{v}">{fmt(v)}</td>' if v is not None else '<td class="n" data-v="">not shown</td>'
def rank_page(key):
    r = R[key]; rows = r["rows"]; vals = [v for _, v in rows]
    row = lambda x, v: f'<tr><td class="n" style="text-align:left">{r["pos"][x["b"]]}</td>{mcell(x)}{cell(v, r["fmt"])}{"".join(cell(f(x), g) for _, f, g in r["cols"])}</tr>'
    short = lambda L: leader(L, r["fmt"], r["pos"], max(vals))
    crumb = '<a href="/category/">Categories</a>' if key.startswith("cat:") else '<a href="/rankings/">Rankings</a>'
    stats = "" if key in ("chief-vs-member",) else f'<div class="facts"><div><div class="mid">{r["fmt"](st.mean(vals)) if r["fmt"](1.4) != "1" else f"{st.mean(vals):.1f}"}</div><div class="k">House average</div></div><div><div class="mid">{r["fmt"](st.median(vals))}</div><div class="k">Median</div></div><div><div class="mid">{len(rows)}</div><div class="k">Members ranked</div></div></div>'
    if key.startswith("senate"): stats = stats.replace("House average", "Senate average")
    if "party-votes" in key: stats = stats.replace("Senate average", "Party average")
    if key.startswith("party"): stats = stats.replace("House average", "Party average")
    ties = len(set(vals[-10:])) == 1 and vals.count(vals[-1]) > 20
    low = f'<p>{vals.count(vals[-1])} members are at {r["fmt"](vals[-1])}. See the full list below.</p>' if ties else short(rows[::-1][:10])
    extra = ""
    if key == "age":
        c = Counter(x["age"] // 10 * 10 for x in M); top = max(c.values())
        extra = '<section class="card"><h2>Members by age group</h2><div class="bars">' + "".join(f'<div class="bar"><span>{a} to {a+9}</span><span class="track"><span class="fill" style="width:{100*c[a]/top:.1f}%"></span></span><span>{c[a]}</span></div>' for a in range(min(c), max(c) + 1, 10)) + "</div></section>" + party_table([("Average age", lambda L: f"{st.mean(x['age'] for x in L):.1f}"), ("Median age", lambda L: f"{st.median(x['age'] for x in L):.0f}")]) + '<section class="card"><h2>By state</h2>' + table("<th>State</th><th class=n>Members</th><th class=n>Average age</th><th class=n>Median age</th>", [f"<tr><td><a href=/state/{s.lower()}/>{n}</a></td><td class=n>{len(L)}</td><td class=n>{st.mean(L):.1f}</td><td class=n>{st.median(L):.0f}</td></tr>" for s, n in STATES.items() if (L := [x["age"] for x in M if x["state"] == s])]) + "</section>"
    page(rurl(key), f"{r['title']}: every {"senator" if key.startswith("senate") else "House office"} ranked | MemberSpending", r["intro"][:155], f'<p class="crumb">{crumb}</p><h1>{e(r["title"])}</h1><p class="lede">{e(r["intro"])}</p>{stats}<div class="two"><section class="card"><h2>{r["hi"]}</h2>{short(rows[:10])}{f"<p>{vals.count(vals[0])} members share the top number, so these are listed by last name.</p>" if vals.count(vals[0]) > 10 else ""}</section><section class="card"><h2>{r["lo"]}</h2>{low}</section></div>{extra}<section class="card"><h2>Full list</h2><div class="filter"><label class="k" for="f">Filter by name, party or state</label><input id="f" data-for="t" type="search"></div>{table("<th class=n style=text-align:left>Rank</th>" + MH + f"<th class=n>{e(r["col"])}</th>" + "".join(f"<th class=n>{n}</th>" for n, _, _ in r["cols"]), [row(x, v) for x, v in rows], "t")}<p class="src">{r["src"]}</p></section>')
def party_table(cols):
    G = [(p + "s", [x for x in M if x["party"] == p]) for p in ("Democrat", "Republican")]
    return '<section class="card"><h2>By party</h2>' + table("<th>Party</th><th class=n>Members</th>" + "".join(f"<th class=n>{n}</th>" for n, _ in cols), [f'<tr><td>{n}</td><td class="n">{len(L)}</td>' + "".join(f'<td class="n">{f(L)}</td>' for _, f in cols) + "</tr>" for n, L in G], sort=False) + "</section>"
def line_chart(P, k=""):
    """P: [(axis label, value, full label)]. Values are written on the first, highest, lowest and newest points; the rest show on hover."""
    if len(P) < 2: return ""
    v = [p[1] for p in P]; lo, hi = min(v), max(v); X = lambda i: 34 + i * 552 / (len(P) - 1); Y = lambda a: 40 + 130 * (1 - (a - lo) / ((hi - lo) or 1)); n = len(P) - 1
    f = lambda a: f"${a/1e6:.2f}M" if hi >= 1e6 else f"${a/1000:.0f}K"; show = {0, n, v.index(hi), v.index(lo)} if n > 3 else set(range(n + 1))
    dots = "".join(f'<g><title>{full}: {usd(a)}</title><rect class="hit" x="{X(i)-34:.0f}" y="8" width="68" height="200"/><circle cx="{X(i):.0f}" cy="{Y(a):.1f}" r="{8 if i == n else 6}"{' class="now"' if i == n else ""}/>' + (f'<text class="v" x="{X(i):.0f}" y="{Y(a) + (26 if a == lo and n > 3 else -15):.0f}" text-anchor="middle">{f(a)}</text>' if i in show else "") + f'<text x="{X(i):.0f}" y="222" text-anchor="middle">{l}</text></g>' for i, (l, a, full) in enumerate(P))
    return f'<svg class="q" viewBox="0 0 620 232" role="img" aria-label="Office spending: {"; ".join(f"{full} {usd(a)}" for _, a, full in P)}"><polyline points="{" ".join(f"{X(i):.0f},{Y(a):.1f}" for i, a in enumerate(v))}"/>{dots}</svg>'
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
    rows = [f'<tr><td>{g}</td>' + (f'<td class="n">{usd(p)}</td><td class="n">{usd(2*p)}</td><td class="n">{rk("senate-pay-"+slug(g), x)}</td>' if k == H and (p := sgood(x, g)) else '<td class="n" colspan="3">No regular full-period pay to show</td>') + "</tr>" for g in STITLES if g in h["titles"]]
    staff = f'<h2>Staff pay</h2><div class="facts"><div><div class="mid">{usd(h["cats"].get("Staff pay", 0))}</div><div class="k">Total{", " + rk("senate-staff-pay", x) if full else ""}</div></div><div><div class="mid">{h["staff"]}</div><div class="k">People on payroll{", " + rk("senate-team-size", x) if full else ""}</div></div></div>' + (table("<th>Title</th><th class=n>Six-month pay</th><th class=n>Annual rate</th><th class=n>Rank</th>", rows, sort=False) if rows else "") + src + " Highest pay for each title among people who held it for the whole period. Staff names are never shown.</p>"
    return spend, staff
def member_page(x):
    b, q = x["b"], x["q"]; v = V.get(b); bl = BL[b]; f = FEC.get(b); P = []; nav = []; PX = "senate-" if x["sen"] else ""; SRC = S_SV if x["sen"] else S_VOTE; LAST = SV["last"] if x["sen"] else VOTES["last"]
    def sec(id, label, h): nav.append((id, label)); P.append(f'<section class="card" id="{id}">{h}</section>')
    pic = f'<img src="/photos/m/{b}.webp" alt="Official portrait of {e(x["name"])}" width="150" height="183">' if x["photo"] else f'<div class="ini" aria-hidden="true">{"".join(w[0] for w in (x["m"]["name"]["first"], x["last"]))}</div>'
    edu = WIKI.get(b, {}).get("edu", [])[:3]
    bio = f'Age {x["age"]} · first took office {sdate(str(x["first"]))}' + (f' · before Congress: {e(", ".join(x["jobs"][:4]))}' if x["jobs"] else "") + (f' · {e(", ".join(edu))}' if edu else "")
    if x["sen"]:
        sp, sf = senate_office(x)
        sec("spending", "Office", sp or f'<h2>Office spending</h2><p>No Senate report covers this office yet. The newest one here covers {hn(H)}.</p>')
        if sf: sec("staff", "Staff pay", sf)
    elif q:
        T = q["total"]; hi = max(max(q["cats"].get(c, 0), avg[c]) for c in CATS) or 1
        bars = "".join(f'<div class="bar"><a href="{rurl("cat:"+c)}">{c}</a><span class="track" title="{c}: {usd(q["cats"].get(c, 0))}. House average: {usd(avg[c])}"><span class="fill" style="width:{max(0, 100*q["cats"].get(c, 0)/hi):.1f}%"></span><span class="tick" style="left:{100*avg[c]/hi:.1f}%"></span></span><span>{usd(q["cats"].get(c, 0))}</span><small>{chip(chg_of(x, c))}</small></div>' for c in CATS)
        ytd = SOD["ytd"].get(b) if Q == QS[-1] else None
        partial = "" if x["full"] else '<p class="note">This member took office during the quarter, so this is not a full quarter and is not ranked.</p>'
        sec("spending", "Office", f'''<div class="split"><div><h2>Office spending · taxpayer money</h2><div class="facts"><div><div class="big">{usd(T)}</div><div class="delta">{chip(chg_of(x), True)}</div><div class="k">Spent in {qn(Q)}{", change from " + qn(PQ) if chg_of(x) else ""}</div></div><div><div class="mid">{usd(FMEAN)}</div><div class="k">House average</div></div>{f'<div><div class="mid">{usd(ytd)}</div><div class="k">Charged to the {Q[:4]} allowance so far</div></div>' if ytd else ""}<div><div class="mid">{rk("total-spending", x)}</div><div class="k">Rank, highest first</div></div><div><div class="mid">{usd(max(hist(x)))}</div><div class="k">{len(hist(x))}-quarter high</div></div><div><div class="mid">{usd(min(hist(x)))}</div><div class="k">{len(hist(x))}-quarter low</div></div></div>{partial}{qchart(x)}</div><div><div class="hrow"><h2>By category</h2><span class="key"><i class="t"></i>House average</span></div>
<div class="bars">{bars}</div><p class="k">Change is from {qn(PQ)}.</p>
{f'<p>{usd(q["older"])} of this quarter went to bills from earlier years.</p>' if q["older"] > .5 else ""}<p class="src">{S_SOD} "This quarter" covers every bill paid in the period, including bills from earlier years.</p></div></div>''')
        rows = []
        for g in TITLES:
            t = q["titles"].get(g)
            if not t: continue
            p = good(Q, x, g)
            rows.append(f'<tr><td>{g}</td>' + (f'<td class="n">{usd(p)}</td><td class="n">{usd(4*p)}</td><td class="n">{rk("pay:"+g, x)}</td>' if p else '<td class="n" colspan="3">No regular full-quarter pay to show</td>') + "</tr>")
        cp = good(Q, x, CHIEF); mp = rate(x["m"], TODAY)
        lead = {1: "set by law, same for most members since 2009", 2: "Speaker's rate, set by law", 3: "party leader's rate, set by law"}[role_on(x["m"], TODAY)]
        card = f'<h3 style="margin-top:30px">Member and chief of staff</h3><div class="vs"><div><div class="mid">{usd(mp)}</div><div class="k">Member salary ({lead})</div></div><div><div class="mid">{usd(4*cp)}</div><div class="k">This office\'s chief of staff (annual rate from {qn(Q)} pay)</div></div></div><p>The chief of staff is paid ' + ("about the same" if abs(4*cp-mp) < 500 else f'about {usd(round(abs(4*cp-mp), -2))} {"more" if 4*cp > mp else "less"}') + " than the member.</p>" if cp else ""
        sec("staff", "Staff pay", f'<h2>Staff pay</h2><div class="facts"><div><div class="mid">{usd(q["cats"].get("Staff pay", 0))}</div><div class="k">Total, {rk("total-payroll", x)}</div></div><div><div class="mid">{q["staff"]}</div><div class="k">People on payroll, {rk("team-size", x)}</div></div><div><div class="mid">{q["interns"]}</div><div class="k">Paid interns</div></div><div><div class="mid">{100*q["cats"].get("Staff pay", 0)/T if T else 0:.0f}%</div><div class="k">Share of office spending</div></div></div>' + (table("<th>Title</th><th class=n>Quarter pay</th><th class=n>Annual rate</th><th class=n>Rank</th>", rows, sort=False) if rows else "") + card + f'<p class="src">{S_SOD} Highest regular full-quarter pay for each title. Rank 1 is the highest paid. Staff names are never shown.</p>')
        if q["vendors"]:
            sec("vendors", "Vendors", '<h2>Top vendors</h2>' + table("<th>Paid to</th><th class=n>Amount</th>", [f'<tr><td>{e(vname(n))}</td><td class="n">{usd(a)}</td></tr>' for n, a in q["vendors"]], sort=False) + f'<p class="src">{S_SOD} Payments to private individuals are left out. Names appear as the House reports them.</p>')
    else: sec("spending", "Office", f'<h2>Office spending (taxpayer money)</h2><p>{"This member was not in office for a full quarter in the reports on this site." if x["left"] else f"No office spending has been published for this member yet. The newest House report covers {qn(Q)}."}</p>{qchart(x) if x["sod"] else ""}')
    if v and v["held"]:
        yr = LAST[:4]
        h = f'<h2>Votes</h2><div class="facts"><div><div class="big">{pc(100*v["missed"]/v["held"])}</div><div class="k">Missed {v["missed"]:,} of {v["held"]:,} votes this Congress{", " + rk(PX + "missed-votes", x) if b in RANK[PX + "missed-votes"] else ""}</div></div>'
        if v["held_y"]: h += f'<div><div class="mid">{pc(100*v["missed_y"]/v["held_y"])}</div><div class="k">Missed {v["missed_y"]:,} of {v["held_y"]:,} votes in {yr}</div></div>'
        if v["pl"]: h += f'<div><div class="mid">{pc(100*v["pl_with"]/v["pl"])}</div><div class="k">Voted with their party on party-line votes ({v["pl_with"]:,} of {v["pl"]:,})</div></div>'
        if x["state"] in DELEG: h += "</div><p>Delegates vote only in some proceedings, so they are not ranked.</p>"
        else: h += "</div>"
        rec = MV[b][::-1]; h += f'<h3 style="margin-top:28px">How {e(x["name"])} voted recently</h3>{table(VHEAD, [vrow(x, r, w) for r, w in rec[:12]], sort=False)}<p><a href="{x["url"]}votes/">See all {len(rec)} votes</a></p>'
        sec("votes", "Votes", h + f'<p>{MISS}</p><p class="src">{SRC} Votes updated {day(D(LAST))}.</p>')
    laws = "".join(f'<li><a href="https://www.congress.gov/bill/{CONGRESS}th-congress/{"senate" if t[0] == "s" else "house"}-{"bill" if t in ("hr", "s") else "joint-resolution"}/{n}">{e(ti)}</a></li>' for t, n, ti in bl["laws"])
    sec("bills", "Bills", f'<h2>Bills</h2><div class="facts"><div><div class="big">{bl["sponsored"]}</div><div class="k">Bills sponsored this Congress, {rk(PX + "bills-sponsored", x)}</div></div><div><div class="mid">{bl["passed"]}</div><div class="k">Passed the {"Senate" if x["sen"] else "House"}</div></div><div><div class="mid">{bl["law"]}</div><div class="k">Became law</div></div><div><div class="mid">{bl["cosponsored"]}</div><div class="k">Bills cosponsored</div></div></div>{f"<h3 style=margin-top:24px>Became law</h3><ul>{laws}</ul>" if laws else ""}<p>{BCTX}</p><p class="src">{S_SB if x["sen"] else S_BILL}</p>')
    k = award_key(x); A = {y: {t: AWARDS[f"{y}|{t}"].get(k, 0) for t in ("grants", "contracts", "loans")} for y in range(FY - 4, FY + 1)}
    if not x["sen"] and not x["left"] and any(A[FY].values()):
        ag = AGENCY.get(k) or []
        sec("awards", "Awards", f'<h2>Federal awards to {x["dist"] if x["state"] not in DELEG else STATES[x["state"]]} (from agencies)</h2><div class="facts"><div><div class="big">{big(sum(A[FY].values()))}</div><div class="k">Fiscal year {FY}</div></div></div><p>Money awarded by federal agencies to people, businesses and governments in this district. Districts that include a state capital often show more, because state government grants are recorded there.</p>' + table("<th>Fiscal year</th><th class=n>Grants</th><th class=n>Contracts</th><th class=n>Loans, cost to government</th><th class=n>Total</th>", [f'<tr><td>{y}</td>' + "".join(f'<td class="n">{big(A[y][t])}</td>' for t in ("grants", "contracts", "loans")) + f'<td class="n">{big(sum(A[y].values()))}</td></tr>' for y in range(FY, FY - 5, -1)], sort=False) + (f'<h3 style="margin-top:28px">Top agencies, FY{FY} grants and contracts</h3>' + table("<th>Agency</th><th class=n>Awarded</th>", [f'<tr><td>{e(n)}</td><td class="n">{big(a)}</td></tr>' for n, a in ag], sort=False) if ag else "") + f'<p class="src">Source: USAspending.gov, place of performance, fiscal years {FY-4} to {FY} (October to September). Using today\'s district boundaries.</p>')
    if f and f["raised"] > 0:
        oth = max(0, f["raised"] - f["ind"] - f["pac"] - f["self"] - f["party"]); mx = f["raised"]
        rows = [("Individuals", f["ind"]), ("PACs and other committees", f["pac"]), ("The candidate", f["self"]), ("Party committees", f["party"]), ("Other, including transfers", oth)]
        sec("campaign", "Campaign", f'<h2>Campaign money (private funds, not taxpayer money)</h2><div class="facts"><div><div class="big">{big(f["raised"])}</div><div class="k">Raised, 2025 to 2026 cycle</div></div><div><div class="mid">{big(f["spent"])}</div><div class="k">Spent</div></div><div><div class="mid">{big(f["cash"])}</div><div class="k">Cash on hand</div></div></div><div class="bars">' + "".join(f'<div class="bar"><span>{n}</span><span class="track"><span class="fill" style="width:{min(100, 100*a/mx):.1f}%"></span></span><span>{100*a/mx:.0f}%</span></div>' for n, a in rows) + "</div>" + (f'<h3 style="margin-top:28px">Top PACs giving to this campaign</h3>' + table("<th>PAC</th><th class=n>Given</th>", [f'<tr><td><a href="https://www.fec.gov/data/committee/{c}/">{e(vname(n))}</a></td><td class="n">{usd(a)}</td></tr>' for n, a, c in f["pacs"]], sort=False) if f["pacs"] else "") + f'<p><a href="https://www.fec.gov/data/candidate/{f["id"]}/">See this campaign on fec.gov</a></p><p class="src">Source: Federal Election Commission bulk data, reports through {f["through"]}. Individual donors are never listed.</p>')
    sec("service", "Time", f'<h2>Time in Congress</h2><div class="facts">{"" if x["left"] else f'<div><div class="mid">{x["ends"].year}</div><div class="k">Current term ends</div></div>' if x["sen"] else ""}<div><div class="big">{x["yrs"]:.1f} years</div><div class="k">Served since {x["first"].year}, {rk(PX + "lifetime-salary", x)}</div></div><div><div class="mid">about {usd(round(x["life"], -3))}</div><div class="k">Estimated total salary from Congress</div></div><div><div class="mid">{x["age"]}</div><div class="k">Age, {rk(PX + "age", x)}, oldest first</div></div></div><div class="byear"><label for="byear">Your birth year</label><input id="byear" inputmode="numeric" maxlength="4" autocomplete="off" data-since="{x["first"].year}"><span id="byout" role="status"></span></div><p class="src">Estimate, salary only: benefits, pensions and outside income are not included. Your birth year stays in your browser. {S_LEG} Pay rates: Congressional Research Service report 97-1011.{" Jobs and education: Wikidata, which can be wrong or incomplete." if x["jobs"] or edu else ""}</p>')
    if x["left"]: bio = f'Left office {day(x["left"])} · ' + bio
    chips_ = "".join(f'<a href="{rurl(k)}">{ordn(t[0]) if k.endswith("salary") else "#" + str(t[0])} of {t[1]} {w}</a>' for k, w in ((PX + "total-spending", "spending"), (PX + "missed-votes", "votes missed"), (PX + "lifetime-salary", "seniority")) if (t := RANK[k].get(b)))
    box = lambda k, a, sub, c="": f'<div{f" class={c}" if c else ""}><span>{k}</span><b>{a}</b><small>{sub}</small></div>'
    if x["sen"]: h = x["sh"]; tot_, pay, per, ch = (h["total"], h["cats"].get("Staff pay", 0), "6 months", None) if h else (None, None, "", None); po = x["ss"].get("half", {}).get(HP, {}).get("total") if h else None; ch = (0, 100 * (tot_ - po) / po) if po and x["start"] <= hstart(HP) + dt.timedelta(5) else None
    else: tot_, pay, per, ch = (q["total"], q["cats"].get("Staff pay", 0), f"Q{Q[5]}", chg_of(x)) if q else (None, None, "", None)
    boxes = (box(f"Office · {per}", usd(tot_), chip(ch) + " y/y" if ch else "no year-ago match", "navy") + box("Staff pay", usd(pay), f"{100*pay/tot_:.0f}% of office" if tot_ else "")) if tot_ is not None else box("Office", "n/a", "no report yet", "navy")
    if v and v["held"]: boxes += box("Votes missed", pc(100*v["missed"]/v["held"]), f'{v["missed"]:,} of {v["held"]:,}') + (box("With party", pc(100*v["pl_with"]/v["pl"]), f'{v["pl_with"]:,} of {v["pl"]:,}') if v["pl"] else "")
    if f and f["raised"] > 0: boxes += box("Raised 25–26", f'${f["raised"]/1e6:.1f}M' if f["raised"] >= 1e6 else usd(f["raised"]), "not taxpayer $")
    boxes += box("Salary so far", f'≈${x["life"]/1e6:.2f}M' if x["life"] >= 1e6 else f'≈${x["life"]/1e3:.0f}K', f'{x["yrs"]:.1f} years', "pale")
    head = f'<section class="card who"><div class="por {pc_(x)}">{pic}<span class="pt {pc_(x)}">{ {"Democrat": "DEM", "Republican": "REP"}.get(x["party"], "IND") }</span></div><div><p class="sym"><a href="{f"/state/{x["state"].lower()}/" if x["sen"] else f"/district/{x["dist"]}/"}">{x["dist"]}</a> · <a href="/state/{x["state"].lower()}/">{STATES[x["state"]]}</a></p><h1>{e(x["name"])}</h1><p class="role">{x["party"]} · {"former " if x["left"] else ""}{x["seat"]} for {x["where"]}</p><p class="bio">{bio}</p><p class="rks">{chips_}</p></div><div class="six">{boxes}</div></section><nav class="chips tabs" aria-label="Sections">{"".join(f"<a href=#{i}>{l}</a>" for i, l in nav)}</nav>'
    page(x["url"], f'{x["name"]} ({x["party"][0]}, {x["dist"]}): {"" if x["sen"] else "office spending, "}votes and campaign money', f'How {x["name"]} votes, bills sponsored, missed votes, campaign money and time in office.' if x["sen"] else f'What {x["name"]}\'s office spent, staff pay by title, missed votes, bills, federal awards to {x["dist"]} and campaign money.', head + "".join(P), f"/photos/{b}.jpg" if x["photo"] else None, tint=tc(x))

KIND = {"H R": "house-bill", "S": "senate-bill", "H RES": "house-resolution", "H J RES": "house-joint-resolution", "S J RES": "senate-joint-resolution", "H CON RES": "house-concurrent-resolution", "S CON RES": "senate-concurrent-resolution", "HR": "house-bill", "HRES": "house-resolution", "HJRES": "house-joint-resolution", "SJRES": "senate-joint-resolution", "HCONRES": "house-concurrent-resolution", "SCONRES": "senate-concurrent-resolution", "SRES": "senate-resolution", "S RES": "senate-resolution"}
for r_ in ROLLS: r_["ch"] = "House"
for r_ in SV["rolls"]: r_["ch"] = "Senate"
VU = lambda r: f"/votes/{'senate-' if r['ch'] == 'Senate' else ''}{r['y']}-{r['n']}/"
def bill(r, a=True):
    m = re.match(r"(.+?) (\d+)$", r["bill"])
    if not m: return e(r["bill"].title())
    t = {"H R": "H.R.", "S": "S.", "H RES": "H.Res.", "H J RES": "H.J.Res.", "S J RES": "S.J.Res.", "H CON RES": "H.Con.Res.", "S CON RES": "S.Con.Res.", "HR": "H.R.", "HRES": "H.Res.", "HJRES": "H.J.Res.", "SJRES": "S.J.Res.", "HCONRES": "H.Con.Res.", "SCONRES": "S.Con.Res.", "SRES": "S.Res.", "S RES": "S.Res.", "PN": "Nomination PN"}.get(m[1], m[1]) + " " + m[2]
    return f'<a href="https://www.congress.gov/bill/{CONGRESS}th-congress/{KIND[m[1]]}/{m[2]}">{t}</a>' if a and m[1] in KIND else t
def about(r):
    d = r["desc"] or ("Amendment " + r["amdt"] if r["amdt"] else r["q"])
    return d + (f" (amendment {r['amdt']})" if r["amdt"] and r["desc"] else "")
sdate = lambda s: f"{D(s):%b} {D(s).day}, {s[:4]}"
MV = defaultdict(list)
ROLLS.sort(key=lambda r: (r["y"], r["n"])); SV["rolls"].sort(key=lambda r: (r["y"], r["n"]))
for r in ROLLS + SV["rolls"]:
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
def feed(R_, n, cut=150, id=""):
    """Vote rows, newest first. Same row everywhere: date, title, bill, count, result."""
    out = ""
    for r in R_[:-n-1:-1]:
        y, k = cnt(r, "Yea"), cnt(r, "Nay"); t = y + k; o = outcome(r); a = about(r)
        out += f'<li data-o="{o}" data-m="{abs(y-k) if t else 999}"><a href="{VU(r)}"><time datetime="{r["date"]}">{sdate(r["date"])}</time><span class="what">{e(a[:cut])}{"…" if len(a) > cut else ""}<small>{(bill(r, False) + " · ") if r["bill"] else ""}{e(r["q"])}{" · needs two-thirds" if r.get("need", 0) > .6 else ""}</small></span><span class="yn">{f'<span class="num">{y} Yea · {k} Nay</span><i><i style="width:{100*y/t:.1f}%"></i></i>' if t else '<span class="num">Not a yes or no vote</span>'}</span><b class="res {o}">{e(r["result"])}</b></a></li>'
    return f'<ol class="feed"{f' id="{id}"' if id else ""}>{out}</ol>'
def tickets(R_, n):
    """Newest votes as cards. The mark on a House bar is the share of yes votes needed, from the Clerk's vote type."""
    out = ""
    for r in R_[:-n-1:-1]:
        y, k = cnt(r, "Yea"), cnt(r, "Nay"); t = y + k; a = about(r); need = r.get("need"); lab = "Needed two-thirds" if need and need > .6 else "Needed a majority" if need else ""
        # Ending debate (cloture) takes 60 senators, except on nominations and the resolutions that bundle them. Checked against every result this Congress.
        if r["ch"] == "Senate" and "cloture" in r["q"].lower() and t and not re.match(r"PN|S ?RES", r["bill"]): need, lab = min(1, 60 / t), "Needed 60 votes to end debate"
        out += f'<a class="tk {outcome(r)}" href="{VU(r)}"><span class="row"><time datetime="{r["date"]}">{sdate(r["date"])}</time><b class="res {outcome(r)}">{e(r["result"])}</b></span><strong>{e(a[:90])}{"…" if len(a) > 90 else ""}</strong><small>{(bill(r, False) + " · ") if r["bill"] else ""}{e(r["q"])}</small><span class="cnt"><span><b>{y}</b> yea</span><span><b>{k}</b> nay</span></span>' + (f'<i class="tb"><i style="width:{100*y/t:.1f}%"></i>{f'<em style="left:{100*need:.1f}%"></em>' if need else ""}</i>' if t else "") + (f'<small class="nd">{lab}</small>' if need else "") + '</a>'
    return f'<div class="tks">{out}</div>'
def vote_pages():
    byid = {x["b"]: x for x in M + SENS + FORMER}
    for r in ROLLS + SV["rolls"]:
        G = defaultdict(list); C = Counter()
        for b, nm, p, s, v in r["v"]: G[v].append((b, nm, p, s)); C[v, p] += 1
        order = sorted(G, key=lambda v: ({"Yea": 0, "Nay": 1, "Present": 8, "Not Voting": 9}.get(v, 2), v)); ps = [p for p in "DRI" if any(C[v, p] for v in G)]
        PN = {"D": "Democrats", "R": "Republicans", "I": "Independents"}
        tot = table("<th>Vote</th>" + "".join(f"<th class=n>{PN[p]}</th>" for p in ps) + "<th class=n>Total</th>", [f"<tr><td>{e(v)}</td>" + "".join(f'<td class="n">{C[v, p]}</td>' for p in ps) + f'<td class="n"><b>{len(G[v])}</b></td></tr>' for v in order], sort=False)
        who = "".join(f'<section class="card"><h2>{e(v)} ({len(G[v])})</h2><ul class="names">' + "".join(f"<li>{f'{mini(byid[b])}<a href="{byid[b]["url"]}">{e(nm)}</a>' if b in byid else e(nm)} <span>{p}, {s}</span></li>" for b, nm, p, s in G[v]) + "</ul></section>" for v in order)
        page(VU(r), f"{r['ch']} roll call {r['n']}, {r['y']}: {about(r)[:80]}", f"How every {'senator' if r['ch'] == 'Senate' else 'House member'} voted: {about(r)[:110]}", f'<p class="crumb"><a href="/votes/">Votes</a></p><h1 class="vt">{e(about(r)[:260])}</h1><p class="lede">{(bill(r) + ". ") if r["bill"] else ""}{e(r["q"])}. {day(D(r["date"]))}. Result: {e(r["result"])}.</p><section class="card"><h2>Totals</h2>{tot}<p>{"Most Democrats voted one way and most Republicans the other." if r["pl"] else ""}</p><p class="src">{S_SV + f" Senate roll call {r['n']}, {r['y']}." if r["ch"] == "Senate" else f'Source: Office of the Clerk, <a href="https://clerk.house.gov/Votes/{r["y"]}{r["n"]}">roll call {r["n"]}, {r["y"]}</a>.'}</p></section>{who}')
    for ch, R_, u, src in (("House", ROLLS, "/votes/", S_ROLL), ("Senate", SV["rolls"], "/votes/senate/", S_SV)):
        other = '<a href="/votes/senate/">Senate votes</a>' if ch == "House" else '<a href="/votes/">House votes</a>'
        page(u, f"Every {ch} vote this Congress and how each member voted | MemberSpending", f"Every {ch} roll call vote of the {CONGRESS}th Congress, with how each member voted.", f'<p class="crumb">Roll call · {CONGRESS}th Congress</p><h1>{ch} votes</h1><p class="lede">All {len(R_)} roll call votes, newest first. Open one to see how everyone voted. Looking for {other}?</p><div class="tools"><input class="fin" id="vf" type="search" placeholder="Filter by topic or bill, such as defense or H.R. 1" aria-label="Filter votes by topic or bill"><div class="chips" id="vb"><button type="button" data-f="" aria-pressed="true">All</button><button type="button" data-f="ok" aria-pressed="false">Passed</button><button type="button" data-f="bad" aria-pressed="false">Failed</button><button type="button" data-f="close" aria-pressed="false" title="Decided by 10 votes or fewer">Close calls</button></div></div><section class="card">{feed(R_, len(R_), 400, "vl")}</section><p class="src"><span id="vn" role="status">Showing all {len(R_)}.</span> Green is Yea, red is Nay. Close calls were decided by 10 votes or fewer. {src}</p>')
    for x in M + SENS + FORMER:
        L = MV[x["b"]][::-1]
        if L: page(x["url"] + "votes/", f'How {x["name"]} voted: every roll call this Congress', f'All {len(L)} roll call votes by {x["name"]}, {x["party"]}, {x["dist"]}.', f'<p class="crumb"><span class="cellm in">{face(x)}{link(x)}</span></p><h1>How {e(x["name"])} voted</h1><p class="lede">All {len(L)} roll calls this Congress while in office, newest first.</p><section class="card"><div class="filter" style="margin-top:0"><label class="k" for="f">Filter by topic, bill or vote</label><input id="f" data-for="t" type="search"></div>{table(VHEAD, [vrow(x, r, v) for r, v in L], "t")}<p>{MISS}</p><p class="src">{S_SV if x["sen"] else S_ROLL}</p></section>', tint=tc(x))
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
    return f'<section class="card"><h2>District outline</h2><svg class="map one" viewBox="-2 -2 {w+4:.0f} {h+4:.0f}" role="img" aria-label="Outline of {d}"><path d="{path(d)}"/></svg><p class="src">Source: U.S. Census Bureau, 119th Congress districts. Simplified shape.</p></section>'

def main():
    if OUT.exists(): shutil.rmtree(OUT)
    (OUT / "data/zip").mkdir(parents=True); (OUT / "photos").mkdir()
    for f in ("style.css", "app.js"): shutil.copy(ROOT / "src" / f, OUT / f)
    shutil.copytree(ROOT / "src/fonts", OUT / "fonts")
    (OUT / "favicon.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">{MARK}</svg>')
    for x in M + SENS + FORMER:
        if x["photo"]: photo(x["b"])
    for x in M + SENS: member_page(x)
    keep = set_q(Q)
    for x in FORMER:
        if not x["sen"] and x["qq"]: set_q(x["qq"])
        member_page(x); set_q(keep)
    page("/former/", "Members who left this Congress | MemberSpending", f"Members who left the House or Senate during the {CONGRESS}th Congress, with their spending, votes and bills.", f'<h1>Former members</h1><p class="lede">{len(FORMER)} members left the House or Senate during the {CONGRESS}th Congress. Their records stay here but are not ranked.</p><section class="card">{table(MH + "<th class=n>Left office</th><th class=n>Votes missed</th><th class=n>Bills sponsored</th>", [f"<tr>{mcell(x)}<td class=n data-v={x['left']:%Y%m%d}>{sdate(str(x['left']))}</td>{cell(100*V[x['b']]['missed']/V[x['b']]['held'] if V.get(x['b'], {}).get('held') else None, pc)}{cell(BL[x['b']]['sponsored'], str)}</tr>" for x in FORMER])}<p class="src">{S_LEG}</p></section>')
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
    missp = lambda x: (lambda v: 100 * v["missed"] / v["held"] if v.get("held", 0) >= 50 and x["state"] not in DELEG else None)(V.get(x["b"], {}))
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
            return f'<li class="{tc(x)}" data-m="{e(dat)}"><a href="{x["url"]}"><span class="rk">{i}</span>{face(x)}<span class="nm">{e(x["name"])}<small>{x["party"]} · <span class="nw">{x["dist"]}</span></small></span><i class="lb"><i style="width:{max(0, 100*m["s"][0]/mx["s"]) if m["s"] else 0:.0f}%"></i></i><b class="num val">{m["s"][1] if m["s"] else "no report"}</b>{chip(chg_of(x))}</a></li>'
        dl = f'<section class="card pale"><h2 class="kick">Delegation</h2><div class="quad"><div><b>{" · ".join(f"{n_} {p}" for p in "DRI" if (n_ := sum(x["party"][0] == p for x in L))) or "Vacant"}</b><small>Party split</small></div><div><b>{K(g["avg"])}</b><small>Avg office spending</small></div><div><b>{arrow(g["chg"])}</b><small>vs a year ago</small></div><div><b>{pc(g["miss"]) if g["miss"] is not None else "n/a"}</b><small>Avg votes missed</small></div></div></section>'
        sn = f'<section class="card"><h2 class="kick">Senators</h2>{leader([(x, x["sh"]["total"] if x["sh"] else None) for x in W], lambda v: usd(v) if v is not None else "no report")}<p class="src">Office spending, {hn(H)}, six months. {S_SS}</p></section>' if W else ""
        lf = f'<section class="card"><h2 class="kick">Left during this Congress</h2>{leader([(x, x["left"]) for x in FORMER if x["state"] == s], lambda d: sdate(str(d)))}</section>' if any(x["state"] == s for x in FORMER) else ""
        page(f"/state/{s.lower()}/", f"{n}: who represents you in the House and what their offices spend", f"Every U.S. House member from {n}, with office spending, staff pay, votes and bills side by side, plus a ZIP list by district.", f'<p class="crumb"><a href="/state/">States</a> · {n}</p><h1>{poss(n)} {len(L)}.</h1><p class="lede">Every current House member from {n}, ranked on office spending in {qn(Q)}.{" Senators are listed too." if W else ""}{" Vacant: " + ", ".join(vac) + "." if vac else ""}</p><div class="chips" id="ss"><button type="button" data-k="s" aria-pressed="true">Spending</button><button type="button" data-k="c" aria-pressed="false">Change</button><button type="button" data-k="m" aria-pressed="false">Votes missed</button><button type="button" data-k="y" aria-pressed="false">Years</button></div><div class="side2"><section class="card"><ol class="lead wide" id="sl">{"".join(srw(i, x) for i, x in enumerate(order, 1))}</ol>{S_ALL}</section><div>{dl}{sn}{lf}</div></div><section class="card"><h2>Full table</h2>{table(cols, [mrow(x) for x in L])}{f"<h2 style=margin-top:28px>Senators</h2>{table(SCOL, [srow(x) for x in W])}" if W else ""}{S_ALL}</section>{f"<section class=card><h2>District map</h2><p>Select a district to open its member.</p>{state_map(s, ds)}<p class=src>Source: U.S. Census Bureau, 119th Congress districts. Simplified shapes.</p></section>" if len(ds) > 1 else ""}<section class="card"><h2>ZIPs by district</h2><p>Some ZIPs are in more than one district. Your street address decides.</p>' + "".join(f'<details><summary><a href="/district/{d}/">{d}</a>{" " + mini(BY[d]) + " " + e(BY[d]["name"]) if d in BY else " vacant"} ({len(inD[d])} ZIPs)</summary><p class="zips">{" ".join(sorted(inD[d]))}</p></details>' for d in ds) + '<p class="src">Source: U.S. Census Bureau, 119th Congress districts and 2020 ZIP code areas (ZCTAs).</p></section>')
    def pct(z, d):
        p = dict(ZIPS[z])[d]; return None if p is None else "under 1%" if p < 1 else "over 99%" if p > 99 else f"{p:.0f}%"
    for d in DTS:
        x = BY.get(d); sp = [z for z in sorted(inD[d]) if len(ZIPS[z]) > 1]; wh = [z for z in sorted(inD[d]) if len(ZIPS[z]) == 1]
        page(f"/district/{d}/", f"{d}: who represents this district and which ZIPs are in it", f"The House member for {d} and every ZIP code in the district.", f'<p class="crumb"><a href="/state/{d[:2].lower()}/">{STATES[d[:2]]}</a></p><h1>{d}</h1><p class="lede">' + (f'Represented by <span class="cellm in">{face(x)}{link(x)}</span>, {x["party"]}.' if x else "This seat is vacant.") + f'</p>' + dist_map(d) + f'<section class="card"><h2>ZIPs fully in this district</h2><p class="zips">{" ".join(wh) or "None"}</p></section><section class="card"><h2>ZIPs shared with another district</h2><p>The number is the share of the ZIP\'s residents who live in {d}. Your street address decides.</p><p class="zips">{", ".join(z + (f" ({pct(z, d)})" if pct(z, d) else "") for z in sp) or "None"}</p><p class="src">Source: U.S. Census Bureau, 119th Congress districts 2020 ZIP code areas (ZCTAs) and 2020 Census population. New district lines take effect in some states on January 3, 2027.</p></section>')
    li = lambda L: '<ul class="list">' + "".join(f'<li><a href="{u}">{e(a)}<span class="num">{b}</span></a></li>' for u, a, b in L) + "</ul>"
    page("/members/", "Every current House member | MemberSpending", "All current U.S. House members with office spending, votes and bills.", f'<p class="crumb">House</p><h1>All {len(M)} members, one screen.</h1><p class="lede">Every House member with this quarter\'s office spending and the change from a year ago. Sort, filter, and tap a card to open the member.</p>{wall(M, lambda x: x["q"] and x["q"]["total"], chg_of, f"Spending is {qn(Q)}.")}<section class="card" id="compare"><h2>Full table</h2><p>Select a column heading to sort.</p><div class="filter"><label class="k" for="f">Filter by name, party or state</label><input id="f" data-for="t" type="search"></div>{table(cols, [mrow(x) for x in M], "t")}{S_ALL}</section>')
    page("/senators/", "Every U.S. senator: votes, bills and campaign money | MemberSpending", "All 100 current U.S. senators with office spending, missed votes, party votes and bills.", f'<p class="crumb">Senate</p><h1>All {len(SENS)} senators.</h1><p class="lede">Every senator, with this half-year\'s office spending and the change from a year ago. Sort, filter, and tap a card to open the member.</p>{wall(SENS, lambda x: x["sh"] and x["sh"]["total"], schg, f"Senate spending is reported for six months, {hn(H)}.")}<section class="card" id="compare"><h2>Full table</h2><div class="filter"><label class="k" for="f">Filter by name, party or state</label><input id="f" data-for="t" type="search"></div>{table(SCOL, [srow(x) for x in SENS], "t")}<p class="src">{S_SS} {S_SV} {S_SB}</p></section>')
    hs = lambda q, c: sum(m[q]["cats"].get(c, 0) for m in SOD["members"].values() if q in m)
    CC = {c: (hs(Q, c), 100 * (hs(Q, c) / hs(PQ, c) - 1)) for c in CATS}
    def big3(c):
        both = [(x["sod"][PQ]["cats"].get(c, 0), x["q"]["cats"].get(c, 0)) for x in M if chg_of(x)]; up = CC[c][1] > 0; dbl = sum(b > 2 * a and b > 0 if up else a > 0 and b < a / 2 for a, b in both); t = R["cat:" + c]["rows"][0]
        return f'<li><b>{c} {arrow(CC[c][1])}</b><span>${CC[c][0]/1e6:,.1f}M across the House. {dbl} of {len(both)} offices {"more than doubled" if up else "spent less than half of last year"}. Highest: <a href="{t[0]["url"]}">{e(t[0]["name"])}</a> (<span class="nw">{t[0]["dist"]}</span>), {usd(t[1])}.</span></li>'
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
    page("/how-it-works/", "How it works: House office budgets explained | MemberSpending", "What the Members' Representational Allowance is and how this site cleans the data.", f'''<p class="crumb">Rulebook</p><h1>How it works</h1><p class="lede">What the numbers mean, where they come from, and what they don't say.</p><div class="how">
<section class="card"><h2>What the money is</h2><p>Each House member gets a yearly office budget called the Members' Representational Allowance, or MRA. It pays for staff, travel, district offices, mail and supplies. It cannot be used for campaigns or personal costs, and it does not include the member's own salary.</p><p>For 2026, individual allowances ranged from $1,849,149 to $2,088,499, with an average of $1,928,100, according to the Congressional Research Service (report R40962). Amounts differ mainly because of distance from Washington, local rent and the number of home addresses in the district. Money that isn't spent is not kept by the member.</p><p>We did not find a public list of each office's own allowance, so this site doesn't show how much of its allowance an office has left.</p></section>
<section class="card pale"><h2>Why a quarter can look odd</h2><p>The House reports bills when they are paid. A quarter can include rent, mail or equipment from months earlier, and a few from earlier years. Year-end staff payments also raise October to December. That's why member pages show {len(QS)} quarters side by side.</p></section>
<section class="card"><h2>How staff pay is ranked</h2><p>For each office and title we use the highest regular pay for someone who held that title for the whole quarter. These are left out of the rankings:</p><ul><li>people who started or left during the quarter</li><li>rows that reach back before the quarter, since they can include back pay</li><li>separate one-time payments</li><li>shared, part-time and temporary employees</li><li>quarter pay under {usd(FLOOR)}, which usually means part-time or shared work</li><li>quarter pay over {usd(CAP[int(Q[:4])])}, which likely includes a one-time payment</li></ul><p>Annual rate is quarter pay times four. A title is ranked only if at least 50 offices have it. Similar titles are grouped, such as Press Secretary with Communications Director, and Constituent Services Representative with Caseworker. Deputy titles are not grouped with the main title.</p><p>Staff names are never shown. They are dropped before anything is saved for this site.</p></section>
<section class="card blue"><h2>Up and down is not a score</h2><p>▲ and ▼ show change in office spending from the same period a year earlier. A rise can mean a large mailing or a new district office; a drop can mean a late invoice. This is not a stock market and nothing here is for sale.</p></section>
<section class="card"><h2>Categories</h2>{table("<th>Category</th><th>What it covers</th>", [f"<tr><td>{c}</td><td>{CAT_TXT[c]}</td></tr>" for c in CATS], sort=False)}</section>
<section class="card"><h2>Votes and bills</h2><p>Missed votes counts every roll call where the Clerk lists the member as Not Voting, including quorum calls, while the member was in office. {MISS}</p><p>Bills covers House bills and joint resolutions. {BCTX}</p></section>
<section class="card"><h2>The Senate</h2><p>Senate office spending comes from the Report of the Secretary of the Senate, a PDF published twice a year. Unlike the House, it lists each office's budget, so senator pages show what was left. The newest full report we could load covers {hn(H)}. We check each office's staff rows against the payroll total printed in the report. Senate staff pay is ranked for people who held a title for the whole six months, between {usd(SFLOOR)} and {usd(SCAP)}.</p><p>Senate votes come from Voteview, a public research database.</p></section>
<section class="card"><h2>ZIP lookup</h2><p>ZIP results use Census areas that approximate ZIP codes, and today's districts (119th Congress). The 120th Congress starts January 3, 2027, with new lines in several states.</p></section>
<section class="card"><h2>Three kinds of money</h2><p>Office spending is taxpayer money the member's office uses. Federal awards are decided by agencies. Campaign money is private. They are separate, and nothing here suggests one caused another.</p></section></div>''')
    # home
    tot = sum(x["q"]["total"] for x in M if x["q"]); GRID = "AK@0,0 ME@0,10 VT@1,9 NH@1,10 WA@2,0 ID@2,1 MT@2,2 ND@2,3 MN@2,4 IL@2,5 WI@2,6 MI@2,7 NY@2,8 RI@2,9 MA@2,10 OR@3,0 NV@3,1 WY@3,2 SD@3,3 IA@3,4 IN@3,5 OH@3,6 PA@3,7 NJ@3,8 CT@3,9 CA@4,0 UT@4,1 CO@4,2 NE@4,3 MO@4,4 KY@4,5 WV@4,6 VA@4,7 MD@4,8 DE@4,9 AZ@5,1 NM@5,2 KS@5,3 AR@5,4 TN@5,5 NC@5,6 SC@5,7 DC@5,8 OK@6,3 LA@6,4 MS@6,5 AL@6,6 GA@6,7 HI@7,0 TX@7,3 FL@7,8 GU@7,10 MP@7,11 AS@8,9 PR@8,10 VI@8,11"
    tm = max(avg.values())
    def board(key, n=5):
        r = R[key]; rows = r["rows"]; edge = rows[0][1]; ties = sum(v == edge for _, v in rows); mul = 4 if key.startswith("pay:") else 2 if key.startswith("senate-pay-") else 1
        note = f'<p class="k">{ties} members are tied at the top. Listed by last name.</p>' if ties > n else ""
        return f'<section class="card"><h3>{e(r["title"])}</h3><p class="k">{r["hi"]}{", annual rate" if mul > 1 else ""}</p>{leader(rows[:n], lambda v: r["fmt"](mul * v), r["pos"], edge)}{note}<p class="more"><a href="{rurl(key)}" aria-label="See all: {e(r["title"])}">See all {len(rows)} →</a></p></section>'
    by = lambda g: [k for k, r in R.items() if r["group"] == g]
    GROUPS = [("spending", "Office spending", by("Office spending") + ["cat:" + c for c in CATS if c != "Staff pay"], f"House offices, {qn(Q)}. The timing of bills can move these numbers a lot. {S_SOD}"),
        ("staff", "Staff", by("Staff"), f"House offices, {qn(Q)}. {S_SOD}"),
        ("pay", "Staff pay by title", by("title"), f"House offices, {qn(Q)}. The highest regular pay for each title in each office. Annual rate is quarter pay times four. Staff names are never shown. {S_SOD}"),
        ("votes", "Votes and bills", by("Votes and bills"), f"House members, this Congress. {MISS} {BCTX} {S_VOTE} {S_BILL}"),
        ("people", "Age and time in office", by("Members"), f"House members. Salary is an estimate for all years in Congress. {S_LEG}"),
        ("senate", "Senate", by("Senate"), f"Spending covers {hn(H)}. {SBIG} {MISS} {S_SS} {S_SV} {S_SB}"),
        ("senate-pay", "Senate staff pay by title", by("Senate staff pay by title"), f"Senators' offices, {hn(H)}. Annual rate is six-month pay times two. {S_SS}")]
    shown = [k for _, _, K, _ in GROUPS for k in K]; missing = set(R) - set(shown) - {"cat:Staff pay"}
    if missing or len(shown) != len(set(shown)): raise SystemExit(f"CHECK FAILED: lists missing from Rankings: {missing}")
    ALL = {k: board(k) for k in shown}
    groups = lambda n: "".join(f'<section class="grp" id="top-{i}"><h2 class="vh">{g}</h2><div class="shelf">{"".join(ALL[k] for k in K[:n])}</div><p class="src">{f'<a class="btn" href="/rankings/#top-{i}">See all {len(K)} lists in {g} →</a> ' if n and len(K) > n else ""}{t}</p></section>' for i, g, K, t in GROUPS)
    gnav = "".join(f'<a href="#top-{i}">{n} <span>{len(K)}</span></a>' for i, n, K, _ in GROUPS)
    med_ = '<section class="card"><h2>Typical pay for each title</h2><p>House median, annual rate from ' + qn(Q) + " pay.</p>" + li([(rurl("pay:" + g), g, usd(4 * st.median(v for _, v in R["pay:" + g]["rows"]))) for g in TITLES]) + f'<p class="src">{S_SOD}</p></section>'
    page("/rankings/", "Rankings: House staff pay, spending, votes and bills | MemberSpending", "Every House office ranked on staff pay by title, spending, missed votes and bills.", f'<p class="crumb">Leaderboards</p><h1>Top of every list.</h1><p class="lede">Every office, compared the same way. {len(shown)} lists in {len(GROUPS)} groups; open one to see everyone on it.</p><nav class="chips tabs" aria-label="Groups of lists">{gnav}</nav>{groups(None)}{med_}<p>More ways to compare: <a href="/rankings/state-and-party/">by state and party</a>, <a href="/before-congress/">jobs before Congress</a>.</p>')
    # comparison slider. Every slide has the same layout; opening pairs come from a role or a rank, never picked by hand.
    fv = lambda k, v: "n/a" if v is None else usd(v) if k == "$" else pc(v) if k == "%" else f"{v:.1f}" if k == "1" else f"${v:,.1f}M" if k == "M" else f"{v:,.0f}"
    rnd = lambda k, v: None if v is None else round(v, 1) if k in "%1M" else round(v)
    # rows: (label, format, value) or a plain string for a section heading. Campaign money always has its own heading.
    vote = lambda x, a, b: (lambda v: 100 * v[a] / v[b] if v.get("held", 0) >= 50 and v.get(b) else None)(V.get(x["b"], {}))
    tail = [("Votes missed", "%", lambda x: vote(x, "missed", "held")), ("Votes with own party", "%", lambda x: vote(x, "pl_with", "pl") if x["party"] != "Independent" else None),
        ("Bills sponsored", "n", lambda x: BL[x["b"]]["sponsored"]), ("Sponsored bills now law", "n", lambda x: BL[x["b"]]["law"]), "Campaign money (not taxpayer money)", ("Raised, 2025–2026", "$", lambda x: FEC[x["b"]]["raised"] if x["b"] in FEC else None),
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
    def tale(L, A, B, skip=False):
        """Two columns of numbers with a bar behind each. A bar's length compares the two sides on that line only."""
        o = []; i = 0
        for t in L:
            if t.__class__ is str: o.append(f'<tr class="g"><th colspan="3">{e(t)}</th></tr>'); continue
            a, b = A[i], B[i]; i += 1
            if b is None and (skip or a is None): continue
            m = max(a or 0, b or 0) or 1
            c = lambda v: f'<td style="--w:{max(0, (v or 0)/m):.2f}"><b>{fv(t[1], v)}</b><i></i></td>'
            o.append(f'<tr>{c(a)}<th scope="row">{e(t[0])}</th>{c(b)}</tr>')
        return f'<table class="tale"><tbody>{"".join(o)}</tbody></table>'
    pic = lambda x: f'<img class="pic" src="/photos/m/{x["b"]}.webp" alt="">' if x["photo"] else f'<span class="pic {pc_(x)}" aria-hidden="true">{x["m"]["name"]["first"][0]}{x["last"][0]}</span>'
    txt = lambda t, c="": f'<span class="pic {c}" aria-hidden="true">{t}</span>'
    ICON = txt('<svg viewBox="0 0 48 48"><circle cx="24" cy="18" r="8"/><path d="M8 44c0-10 7-15 16-15s16 5 16 15z"/></svg>')
    who = lambda x: (pic(x), x["name"], f'{x["party"]} · {x["dist"]}', x["url"])
    def side(im, name, sub, u=None): c = re.search(r'class="pic p([DRI])"', im) or re.match(r"(Democrat|Republican|Independent) ", sub); return f'<div class="side{" t" + c[1][0] if c else ""}">{im}<b>{f'<a href="{u}">{e(name)}</a>' if u else e(name)}</b><small>{sub}</small></div>'
    def slide(kind, t, A, B, body, text, u, more, src):
        return f'<section class="slide" data-kind="{kind}" aria-roledescription="slide" aria-label="{e(t)}"><h2 class="kick">{t}</h2><div class="duel">{side(*A)}<div class="mat"><span class="versus" aria-hidden="true">vs</span><p class="per">{ {"SS": f"Office spending is {hn(H)}", "boss": f"Annual pay · {qn(Q)}"}.get(kind, f"Office spending is {qn(Q)}") }</p>{body}</div>{side(*B)}</div><div class="say"><p>{text}</p><a href="{u}">{more}</a></div><p class="src">{src}</p></section>'
    med = lambda k, m: m * st.median(v for _, v in R[k]["rows"])
    led = lambda t, L, alt: next((x for x in L for r_ in x["m"].get("leadership_roles", []) if r_["title"] == t and D(r_["start"]) <= TODAY < D(r_.get("end", "2999-01-01"))), alt)
    ST = [s for s in STATES if s not in DELEG and any(x["state"] == s for x in M)]; size = lambda s: sum(x["state"] == s for x in M)
    dele = {s: [size(s)] + mean(HR, [x for x in M if x["state"] == s]) for s in ST}; TL = ["House delegation", ["House members", "n"], *(["Average House office (taxpayer money, three months)"] + lab(HR, True)[1:])]
    CH = sorted((x for x, _ in diff), key=lambda x: (x["last"], x["name"])); pays = lambda x: [rnd("$", 4 * p) if (p := good(Q, x, g)) else None for g in TITLES]
    boss = lambda x: ([[g, "$"] for g in TITLES], [round(rate(x["m"], TODAY))] * len(TITLES), pays(x))
    c0 = R["chief-vs-member"]["rows"][0][0]
    h1, h2 = led("Speaker of the House", M, M[0]), led("House Minority Leader", M, M[1]); s1, s2 = led("Senate Majority Leader", SENS, SENS[0]), led("Senate Minority Leader", SENS, SENS[1]); t1, t2 = sorted(ST, key=lambda s: -size(s))[:2]
    PT = {p: [x for x in M if x["party"] == p] for p in ("Democrat", "Republican")}
    S_FEC = "Campaign money: Federal Election Commission, 2025–2026 election cycle."; S_H = f"{S_SOD} Votes: Office of the Clerk. Bills: GovInfo. {S_FEC}"; S_S = f"{S_SS} Votes: Voteview. Bills: GovInfo. {S_FEC}"
    BARS = "Each bar compares the two sides on that line."; YR = "Annual rate is quarter pay times four"
    vm = lambda L: [a for x in L if (a := vote(x, "missed", "held")) is not None]; vp = lambda L: [a for x in L if x["party"] != "Independent" and (a := vote(x, "pl_with", "pl")) is not None]
    both = lambda L, tot, n, ch, rolls, npl: [len(L), round(tot), round(n, 1), round(ch), rolls, round(100 * npl / rolls, 1), round(st.mean(vm(L)), 1), round(st.mean(vp(L)), 1), round(st.mean(BL[x["b"]]["sponsored"] for x in L), 1), sum(BL[x["b"]]["law"] for x in L), round(st.mean(FEC[x["b"]]["raised"] for x in L if x["b"] in FEC)), round(st.mean(x["age"] for x in L), 1), round(st.mean(x["yrs"] for x in L), 1)]
    CL = [["Members", "n"], "Average office (taxpayer money)", ["Office spending, a month", "$"], ["People on staff", "1"], ["Median chief of staff, a year", "$"], "Votes and bills", ["Roll call votes held", "n"], ["Votes split by party", "%"], ["Average votes missed", "%"], ["Average votes with own party", "%"], ["Bills sponsored, per member", "1"], ["Sponsored bills now law, total", "n"], "Campaign money (not taxpayer money)", ["Average raised, 2025–2026", "$"], "Age and time in office", ["Average age", "1"], ["Average years in Congress", "1"]]
    spl = SV["party_line"]
    H2 = both(M, st.mean(x["q"]["total"] for x in FULL) / 3, st.mean(x["q"]["staff"] for x in FULL), med("pay:" + CHIEF, 4), sum(VOTES["count"].values()), VOTES["party_line"])
    S2 = both(SENS, st.mean(x["sh"]["total"] for x in SF) / 6, st.mean(x["sh"]["staff"] for x in SF), med("senate-pay-chief-of-staff", 2), len(SV["rolls"]), spl)
    def pair(kind, t, x, y, RR, text, u, more, src): return slide(kind, t, who(x), who(y), tale(lab(RR), vals(RR, x), vals(RR, y)), text, u, more, src)
    slides = [
        pair("SS", "Compare any two senators", s1, s2, SR, f"{BARS} {SBIG}", "/senators/", "See all senators", S_S + " Opens on the majority and minority leaders."),
        pair("HH", "Compare any two House members", h1, h2, HR, BARS, "/members/", "See all House members", S_H + " Opens on the Speaker and the minority leader."),
        slide("boss", "The boss vs. the chief of staff", who(c0), (ICON, "The office staff", "Highest pay for each title, annual rate"), tale(*boss(c0), True), f'In {len(over)} of {len(diff)} House offices, the chief of staff is paid more than the member. The left side is the member\'s own salary on every line.', rurl("chief-vs-member"), "See every office", S_SOD + f" {YR}. Titles with no regular full-quarter pay are left out. Member pay: Congressional Research Service. Opens on the largest difference; ties go by last name."),
        slide("TT", "Compare any two states", (txt(t1), STATES[t1], "House members, on average", f"/state/{t1.lower()}/"), (txt(t2), STATES[t2], "House members, on average", f"/state/{t2.lower()}/"), tale(TL, dele[t1], dele[t2]), "Averages for each state's current House members.", "/state/", "See every state", S_H + " Opens on the two largest delegations."),
        slide("", "Democrats vs. Republicans in the House", (txt("D", "pD"), "Democrats", f"{len(PT['Democrat'])} House members, on average"), (txt("R", "pR"), "Republicans", f"{len(PT['Republican'])} House members, on average"), tale(lab(HR, True), mean(HR, PT["Democrat"]), mean(HR, PT["Republican"])), BARS, "/rankings/state-and-party/", "See spending by state and party", S_H),
        slide("", "The House vs. the Senate", (txt("H"), "House", "Current members"), (txt("S"), "Senate", "Current members"), tale(CL, H2, S2), "Senators represent whole states, so their offices are larger.", "/senators/", "See the Senate", f"{S_H} Senate: {S_SS[8:]} Votes: Voteview.")]
    ent = lambda x: [x["b"] if x["photo"] else "", x["name"], f'{x["last"]}, {x["m"]["name"]["first"]} ({x["dist"]})', x["url"], f'{x["party"]}, {x["dist"]}']
    (OUT / "data/matchups.json").write_text(json.dumps(dict(H=dict(l=lab(HR), r=[ent(x) + [vals(HR, x), round(rate(x["m"], TODAY)), pays(x)] for x in M]), S=dict(l=lab(SR), r=[ent(x) + [vals(SR, x)] for x in SENS]), T=dict(l=TL, r=[["", STATES[s], STATES[s], f"/state/{s.lower()}/", s, dele[s]] for s in ST]), B=[[g, "$"] for g in TITLES]), separators=(",", ":"), ensure_ascii=False))
    deck = f'<section class="deck" id="deck" aria-roledescription="carousel" aria-label="Comparisons"><div class="reel" tabindex="0" aria-label="Comparison slides">{"".join(slides)}</div><div class="ctl" hidden><button type="button" data-go="-1" aria-label="Previous comparison">←</button><span id="at" class="num">1 / {len(slides)}</span><button type="button" data-go="1" aria-label="Next comparison">→</button><button type="button" id="rando" hidden>Random</button></div><div class="roster" id="roster"><div class="pickset"><h3>Choose a member</h3><div class="picks"></div></div><div class="pickset"><h3>Choose a member</h3><div class="picks"></div></div></div></section>'
    laws = sum(BL[x["b"]]["law"] for x in M); nv = sum(VOTES["count"].values())
    allq = [m for m in SOD["members"].values()]
    def index(name, c, u):
        v = [sum((m[q]["total"] if c is None else m[q]["cats"].get(c, 0)) for m in allq if q in m) for q in QS]; i = QS.index(PQ); d = v[-1] - v[i]
        return f'<a href="{u}"{' class="navy"' if c is None else ""}><span>{name}</span><b>${v[-1]/1e6:,.1f}M</b>{chip((d, 100*d/v[i]))}{spark(v, 280, 46, (d, d)).replace("<svg ", '<svg preserveAspectRatio="none" ')}</a>'
    idx = index("All offices", None, rurl("total-spending")) + "".join(index(c, c, rurl("cat:" + c)) for c in CATS)
    byn = sorted(STATES, key=lambda s: (-SA[s]["seats"], STATES[s])); pos = {t.split("@")[0]: t.split("@")[1].split(",") for t in GRID.split()}; ac = lambda c: '<span class="flat">n/a</span>' if c is None else chip((0, c))
    def tile(s):
        g = SA[s]; row, col = pos[s]; seat = f'{g["seats"]} seat{"" if g["seats"] == 1 else "s"}'
        return f'<a href="/state/{s.lower()}/" class="{held(s)}" style="--r:{int(row)+1};--c:{int(col)+1}" data-n="{STATES[s]}" data-seats="{g["seats"]}" data-avg="{K(g["avg"])}" data-chg="{arrow(g["chg"])}" data-miss="{pc(g["miss"]) if g["miss"] is not None else "n/a"}" data-yrs="{f"{g['yrs']:.1f}" if g["yrs"] is not None else "n/a"}" aria-label="{STATES[s]}, {seat}, average {K(g["avg"])}, change {arrow(g["chg"])}"><b>{s}</b><span>{seat}</span><span class="m1">{K(g["avg"])}</span><span class="m2">{ac(g["chg"])}</span><span class="m3">{pc(g["miss"]) if g["miss"] is not None else "n/a"}</span></a>'
    def cnt(L): return {p: sum(x["party"][0] == p for x in L) for p in "DRI"}
    HV = [x for x in M if x["state"] not in DELEG]; hc, sc = cnt(HV), cnt(SENS); vac_h = 435 - len(HV)
    def held(s): c = cnt(inS[s]); return "sD" if c["D"] > c["R"] else "sR" if c["R"] > c["D"] else "sI" if c["I"] > c["D"] else "sT"
    split = lambda s: " · ".join(f"{n_} {p}" for p, n_ in cnt(inS[s]).items() if n_) or "vacant"
    def seats(L, total, rows, R0, w, key):
        """Half circle of seats: Democrats left, independents and vacant seats between, Republicans right. Brighter means a bigger number on the list shown."""
        L = [x for p in "DI" for x in L if x["party"][0] == p] + [None] * (total - len(L)) + [x for x in L if x["party"][0] == "R"]
        R1 = 235; rs = [R0 + (R1 - R0) * i / (rows - 1) for i in range(rows)]; n_ = [round(total * a / sum(rs)) for a in rs]; n_[-1] += total - sum(n_)
        P = sorted(((math.pi * (1 - i / (k - 1)), a) for a, k in zip(rs, n_) for i in range(k)), key=lambda t: (-t[0], t[1])); o = []; pos_ = R[key]["pos"]; N = len(pos_)
        for (t, a), x in zip(P, L):
            c = f'<rect x="{250+a*math.cos(t)-w/2:.1f}" y="{244-a*math.sin(t)-w/2:.1f}" width="{w}" height="{w}" rx="{w/4:.1f}"/>'; k = pos_.get(x["b"]) if x else None
            o.append(f'<a href="{x["url"]}" tabindex="-1" class="p{x["party"][0]} {f"q{min(4, 5*(k-1)//N)}" if k else "q5"}{" t5" if k and k <= 5 else ""}" data-b="{x["b"]}">{c}</a>' if x else c)
        return f'<svg class="hemi" viewBox="0 0 500 254" aria-hidden="true">{"".join(o)}</svg>'
    SEATM = {"H": [("total-spending", "Total spending"), ("total-payroll", "Staff pay"), ("missed-votes", "Votes missed"), ("bills-sponsored", "Bills sponsored")], "S": [(k, n) for k, n in (("senate-total-spending", "Total spending"), ("senate-missed-votes", "Votes missed"), ("senate-bills-sponsored", "Bills sponsored")) if k in R]}
    if len(SEATM["S"]) < 3: raise SystemExit(f"CHECK FAILED: Senate lists for the seat chart: {[k for k in R if k.startswith('senate')]}")
    kind = lambda k: "%" if "missed" in k else "n" if "bills" in k else "$"
    SJ = {c: dict(m=[[n, kind(k), st.mean(v for _, v in R[k]["rows"]), len(R[k]["rows"])] for k, n in SEATM[c]], r={x["b"]: [x["name"], f'{x["party"]} · {x["dist"]}', x["url"], int(x["photo"]), [[round(D_[x["b"]], 2), R[k]["pos"][x["b"]]] if x["b"] in (D_ := {y["b"]: v for y, v in R[k]["rows"]}) else None for k, _ in SEATM[c]]] for x in L}) for c, L in (("H", HV), ("S", SENS))}
    (OUT / "data/seats.json").write_text(json.dumps(SJ, separators=(",", ":"), ensure_ascii=False))
    def seatcard(c):
        x, v = R[SEATM[c][0][0]]["rows"][0]; m = SJ[c]["m"][0]; big = "House" if c == "H" else "Senate"
        return f'<div class="seatc {tc(x)}" data-c="{c}" aria-live="polite"{" hidden" if c == "S" else ""}><div class="sc1">{face(x, True)}<div><small>{x["party"]} · {x["dist"]}</small><b>{e(x["name"])}</b></div></div><p class="scm">{m[0]}</p><div class="scb"><span>This office</span><i class="lb"><i style="width:100%"></i></i><b>{usd(v)}</b></div><div class="scb av"><span>{big} average</span><i class="lb"><i style="width:{100*m[2]/v:.0f}%"></i></i><b>{usd(m[2])}</b></div><p class="scr">No. 1 of {m[3]}, {v/m[2]:.1f} times the {big} average.</p><a class="go" href="{x["url"]}">Open this member →</a></div>'
    sbtn = lambda c: f'<div class="chips" data-c="{c}"{" hidden" if c == "S" else ""}>' + "".join(f'<button type="button" data-m="{i}" aria-pressed="{"false" if i else "true"}">{n}</button>' for i, (_, n) in enumerate(SEATM[c])) + "</div>"
    # the top five, one at a time on the big screen
    FE = [("total-spending", "Total spending", "The <b>{}</b> quarter"), ("movers", "Biggest rise", "Up <b>{}</b> in a year"), ("cat:Ads and town hall calls", "Ads and calls", "<b>{}</b> on ads and calls"), ("cat:Mail and printing", "Mail", "<b>{}</b> on mail")]
    def feature(n, key, name, head):
        r = R[key]; av = st.mean(v for _, v in r["rows"]); top = r["rows"][:5]; arts = film = ""
        for i, (x, v) in enumerate(top):
            q = x["q"]; rk = "".join(f'<a href="{rurl(k)}"><b>#{RANK[k][x["b"]][0]}</b><span>of {RANK[k][x["b"]][1]}</span>{t}</a>' for k, t in (("total-spending", "Office spending"), ("movers", "Change in a year"), ("team-size", "Team size"), ("missed-votes", "Votes missed")) if x["b"] in RANK[k])
            ft = "".join(f"<span>{t} <b>{b}</b></span>" for t, b in [("Office total", usd(q["total"])), ("Staff pay", usd(q["cats"].get("Staff pay", 0))), ("Mail", usd(q["cats"].get("Mail and printing", 0))), ("Ads and calls", usd(q["cats"].get("Ads and town hall calls", 0))), ("On payroll", q["staff"]), ("From a year ago", chip(chg_of(x)))])
            arts += f'<article class="fx {tc(x)}"{" hidden" if i else ""}><div class="fp">{face(x, True)}<span class="pt {pc_(x)}">{x["party"]}</span></div><div class="ft"><p class="fk">No. {r["pos"][x["b"]]} · {name} · {qn(Q)}</p><h3>{head.format(usd(v))}</h3><p class="fn"><a href="{x["url"]}">{e(x["name"])}</a><small>{x["party"]} · {STATES[x["state"]]}, {x["dist"]}</small></p><div class="fr">{rk}</div><div class="fa"><a class="go" href="{x["url"]}">See the full picture →</a><button type="button" class="nx">Next</button></div><p class="ff">{ft}</p></div></article>'
            film += f'<button type="button" class="{tc(x)}" aria-pressed="{"false" if i else "true"}"><i class="fnum">{r["pos"][x["b"]]}</i>{face(x)}<span><b>{e(x["name"])}</b><small>{x["dist"]}</small></span><strong>{r["fmt"](v)}</strong><small class="fm">{chip(chg_of(x)) if key == "movers" else f"{v/av:.1f}× the average"}</small><i class="lb"><i style="width:{100*v/top[0][1]:.0f}%"></i></i></button>'
        return f'<div class="fl"{" hidden" if n else ""}>{arts}<div class="film">{film}</div><p class="more"><a href="{rurl(key)}">The full list, all {len(r["rows"])} offices →</a></p></div>'
    mast = lambda k, t, extra="", id="": f'<div class="mast"{f' id="{id}"' if id else ""}><div><p>{k}</p><h2>{t}</h2></div>{extra}</div>'
    feat = '<section id="feat">' + mast(f"House offices · {qn(Q)}", "The top five", '<div class="chips" id="fk">' + "".join(f'<button type="button" aria-pressed="{"false" if i else "true"}">{f[1]}</button>' for i, f in enumerate(FE)) + "</div>") + "".join(feature(i, *f) for i, f in enumerate(FE)) + "</section>"
    pick = '<section id="seats">' + mast("Every seat in Congress", "Pick a seat. Any seat.", '<div class="chips" id="sch"><button type="button" data-c="H" aria-pressed="true">House</button><button type="button" data-c="S" aria-pressed="false">Senate</button></div>') + f'<div class="seatw"><div class="card">{sbtn("H")}{sbtn("S")}<div data-c="H">{seats(HV, 435, 11, 80, 10, "total-spending")}</div><div data-c="S" hidden>{seats(SENS, 100, 5, 95, 20, SEATM["S"][0][0])}</div><p class="seat" id="seatn">Pick any seat to see who holds it.</p><p class="lg"><span><i class="pD"></i>Democrats</span><span><i class="pR"></i>Republicans</span><span><i class="pI"></i>Independents</span><span><i class="t5"></i>Top five</span><span><i class="vac"></i>Vacant</span><span>Brighter seat, bigger number</span></p></div>{seatcard("H")}{seatcard("S")}</div><p class="src">{S_SOD} {S_SS} {S_VOTE} {S_SV} The six nonvoting House delegates are not on the chart.</p></section>'
    def bop(name, c, total, need, extra, u):
        w = lambda k: f"{100*c[k]/total:.2f}%"
        return f'<a class="bop" href="{u}" aria-label="{name}: {c["D"]} Democrats, {c["R"]} Republicans, {extra}"><span class="nD"><b>{c["D"]}</b>Democrats</span><span class="bm"><strong>{name}</strong><small>{extra}</small></span><span class="nR"><b>{c["R"]}</b>Republicans</span><span class="bt"><i class="pD" style="width:{w("D")}"></i><i class="pI" style="width:{w("I")}"></i><i class="gap"></i><i class="pR" style="width:{w("R")}"></i><em>{need} is a majority</em></span></a>'
    ind = lambda k: f'{k} independent{"" if k == 1 else "s"}' if k else ""
    power = f'<div class="power">{bop("House", hc, 435, 218, " · ".join(t for t in (ind(hc["I"]), f"{vac_h} vacant" if vac_h else "") if t) or "435 seats", "/members/")}{bop("Senate", sc, 100, 51, ind(sc["I"]) or "100 seats", "/senators/")}</div>'
    s0 = max((s for s in STATES if SA[s]["avg"]), key=lambda s: SA[s]["avg"]); g0 = SA[s0]; want = ["Office spending", "Staff pay", "Votes missed", "Years in Congress", "Raised, 2025–2026"]; flat = [t for t in TL if t.__class__ is list]
    ix = [next(i for i, t in enumerate(flat) if t[0] == w) for w in want]; sopt = lambda k: "".join(f'<option{" selected" if s == k else ""}>{STATES[s]}</option>' for s in ST)
    page("/state/", "All states and territories | MemberSpending", "House members by state, with office spending side by side.", f'<p class="crumb">States and territories</p><h1>Pick a state.</h1><p class="lede">Each tile is a state: seats, average office spending per member this quarter, and the change from a year ago. Tap one for its delegation, or put two states side by side.</p><div class="side2 mapside"><section class="card"><div class="hrow"><h2 class="kick">The map</h2><div class="chips" id="mm"><button type="button" data-k="s" aria-pressed="true">Spending</button><button type="button" data-k="c" aria-pressed="false">Change</button><button type="button" data-k="m" aria-pressed="false">Votes missed</button></div></div><nav class="usa" id="usa" data-k="s" aria-label="States">{"".join(tile(s) for s in byn)}</nav><p class="src">Blue: Democrats hold more of the state\'s House seats. Red: Republicans hold more. Split color: tied. Seats include vacant ones. Averages use offices open for the full quarter; change uses offices open in both quarters. {S_SOD} {S_VOTE}</p></section><div><section class="card pale" id="sel" aria-live="polite"><h2 class="kick">Selected · <span data-f="n">{STATES[s0]}</span></h2><div class="quad"><div><b data-f="seats">{g0["seats"]}</b><small>House seats</small></div><div><b data-f="avg">{K(g0["avg"])}</b><small>Avg office spending</small></div><div><b data-f="chg">{arrow(g0["chg"])}</b><small>vs a year ago</small></div><div><b data-f="yrs">{g0["yrs"]:.1f}</b><small>Avg years in Congress</small></div></div><p><a class="btn" data-f="go" href="/state/{s0.lower()}/">Open delegation →</a></p></section><section class="card" id="svs"><h2 class="kick">State vs. state</h2><div class="twosel"><select aria-label="First state">{sopt(t1)}</select><b>vs</b><select aria-label="Second state">{sopt(t2)}</select></div>{tale([flat[i] for i in ix], [dele[t1][i] for i in ix], [dele[t2][i] for i in ix])}<p class="src">Averages for current House members. Raised is campaign money, not taxpayer money. <a href="/#compare-states">Compare on every line →</a></p></section></div></div>')
    mapt = "".join(f'<a href="/state/{s.lower()}/" class="{held(s)}" style="--r:{int(pos[s][0])+1};--c:{int(pos[s][1])+1}" title="{STATES[s]}: {split(s)}" aria-label="{STATES[s]}: {split(s)}">{s}</a>' for s in byn)
    page("/", "MemberSpending: what your member of Congress spends", "Look up any member of Congress by name or ZIP. See how they vote, office spending, staff pay, bills and campaign money.", f'''<h1 class="vh">What Congress spends, and how it votes</h1>{power}
{feat}
{pick}
{mast("Side by side", "Two members. One screen.")}<div class="hero">{deck}</div>
{mast(f"All offices together, change from {qn(PQ)}", f"House spending, {qn(Q)}")}<nav class="idx" aria-label="House spending, {qn(Q)}">{idx}</nav>
{mast(f"{len(shown)} lists", "Top of every list", id="lists")}<nav class="chips tabs" aria-label="Groups of lists">{gnav}</nav>{groups(None)}<p class="ways">More ways to compare: <a href="/rankings/state-and-party/">by state and party</a> <a href="/before-congress/">jobs before Congress</a> <a href="/former/">former members</a></p>
{mast("From the House floor", "The latest votes", f'<a class="btn" href="/votes/">All {len(ROLLS)} House votes →</a>')}{tickets(ROLLS, 6)}<p class="src">{S_ROLL} The mark on each bar shows the yes votes needed.</p>
{mast("From the Senate floor", "Senate votes", f'<a class="btn" href="/votes/senate/">All {len(SV["rolls"]):,} Senate votes →</a>')}{tickets(SV["rolls"], 6)}<p class="src">{S_SV}</p>
{mast(f"Average House office, {qn(Q)}, and change from a year ago", "Every state")}<div class="stw"><section class="card"><nav class="mini" aria-label="House seats by state">{mapt}</nav><p class="lg"><i class="pD"></i>More Democrats <i class="pR"></i>More Republicans <i class="tie"></i>Tied</p></section><nav class="st15" aria-label="Every state">{"".join(f'<a href="/state/{s.lower()}/" title="{STATES[s]}" class="{held(s)}"><b>{s}</b><small>{re.sub(r"(\d) ([DRI])", r"\1\2", split(s)).replace(" · ", " ")}</small><span class="num">{K(SA[s]["avg"])}</span>{ac(SA[s]["chg"])}</a>' for s in byn)}</nav></div><p class="src">{S_SOD}</p>''')
    page("/404.html", "Page not found | MemberSpending", "Page not found.", '<h1>Page not found</h1><p class="lede">Try the <a href="/members/">member list</a> or <a href="/">search by ZIP or name</a>.</p>', index=False)
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{URL}{p}</loc></url>" for p in PAGES) + "</urlset>")
    if INKEY: (OUT / f"{INKEY}.txt").write_text(INKEY)
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {URL}/sitemap.xml\n")
    print(len(M), "members,", len(FULL), "full-quarter offices,", len(PAGES), "pages; titles:", TITLES, "| chiefs above member:", len(over), "/", len(diff), "| wiki:", len(WIKI))
main()
