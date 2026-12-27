"""SOD detail CSVs -> data/build/staff_count.json: unique House staff paid in the last month of each quarter.
Names are hashed in memory only (sha256 of name + title) and never written or printed."""
import csv, json, re, sys, hashlib, pathlib, datetime as dt, calendar
from collections import defaultdict
ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW, LK, OUT = ROOT / "data/raw/sod", ROOT / "data/lookup", ROOT / "data/build"
MEMBER = re.compile(r"\d{4} HON\.")
LEAD = re.compile(r"OFFICE OF THE (SPEAKER|MAJORITY|MINORITY)|^DEMOCRATIC CAUCUS$|^REPUBLICAN CONFERENCE$")
OFFICER = re.compile(r"CLERK|SERGEANT AT ARMS|CHIEF ADMIN|INSPECTOR GENERAL|PARLIAMENTARIAN|CHAPLAIN|GENERAL COUNSEL|SALARIES +OFFICERS|COMPILATION OF PRECEDENTS")
COMM = re.compile(r"COMMITTEE|COMMMITTEE|^COMM |SELECT|HOMELAND SECURITY|HOUSE ADMINISTRATION|^INTELLIGENCE$|TRANSPORTATION-INFRASTRUCTURE")
NOTCOMM = re.compile(r"STUDY COMMITTEE|GENERAL ADMIN")   # caucus-like groups and admin lines
def kind(org):
    if MEMBER.match(org): return "member"
    n = re.sub(r"^(FISCAL YEAR )?\d{4} ", "", org)
    if LEAD.search(n): return "leadership"
    if OFFICER.search(n): return "officers"
    if COMM.search(n) and not NOTCOMM.search(n): return "committees"
    return "other"
def date(s):
    for f in ("%d-%b-%y", "%m/%d/%Y", "%m/%d/%y"):
        try: return dt.datetime.strptime(s, f).date()
        except ValueError: pass
def num(s): s = s.strip().replace(",", ""); return float(s) if s else 0.0
key = lambda n, t: hashlib.sha256((" ".join(re.sub(r"[^A-Z ]", " ", n.upper()).split()) + "|" + " ".join(t.upper().split())).encode()).digest()
TYPES = ("member", "committees", "leadership", "officers", "other")
hist, names = [], defaultdict(set)
for f in sorted(RAW.glob("*_detail.csv")):
    q = f.name[:6]; y, m = int(q[:4]), 3 * int(q[5])
    ms, me = dt.date(y, m, 1), dt.date(y, m, calendar.monthrange(y, m)[1])
    last = {}   # (org, name) -> (end date, title): one title per person per office, the latest row's
    R = csv.reader(open(f, encoding="latin1")); next(R)
    for r in R:
        if len(r) < 18 or r[7].strip() != "DETAIL" or not r[16].strip().startswith("11"): continue
        t = r[15].strip()
        if "OTHER COMP" in t.upper() or re.search(r"INTERN\b", t.upper()) or num(r[17]) <= 0: continue   # lump sums, interns, corrections
        s, e = date(r[13].strip()), date(r[14].strip())
        if not (s and e) or e < ms or s > me: continue   # row does not cover the last month
        org, n = r[0].strip(), r[11].strip()
        if (org, n) not in last or e > last[org, n][0]: last[org, n] = (e, t)
    every, by, offices = set(), defaultdict(set), set()
    for (org, n), (_, t) in last.items():
        k = key(n, t); b = kind(org); every.add(k); by[b].add(k)
        if b == "member": offices.add(org[5:].strip())
        else: names[b].add(re.sub(r"^(FISCAL YEAR )?\d{4} ", "", org))
    hist.append({"quarter": q, "month": f"{y}-{m:02d}", "total": len(every), "by_type": {b: len(by[b]) for b in TYPES},
        "member_offices": len(offices), "avg_per_member_office": round(len(by["member"]) / max(len(offices), 1), 1)})
    del last, every, by
for b in TYPES[1:]: print(f"{b} ({len(names[b])}):", "; ".join(sorted(names[b])))
for h in hist: print(h["quarter"], h["month"], h["total"], h["by_type"], h["member_offices"], h["avg_per_member_office"])
lat = hist[-1]
OUT.mkdir(exist_ok=True)
(OUT / "staff_count.json").write_text(json.dumps({"latest": lat, "history": [{k: h[k] for k in ("quarter", "month", "total", "by_type")} for h in hist]}))
if len(hist) > 1 and abs(lat["total"] - hist[-2]["total"]) > .15 * hist[-2]["total"]:
    p = LK / "staff_count_notes.csv"
    noted = p.exists() and any(r["quarter"] == lat["quarter"] for r in csv.DictReader(open(p, encoding="utf8")))
    if not noted: sys.exit(f"CHECK FAILED: {lat['quarter']} total {lat['total']} vs {hist[-2]['total']} (>15%), add a row to data/lookup/staff_count_notes.csv")
