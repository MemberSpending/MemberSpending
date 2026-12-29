"""SOD CSVs -> data/build/sod.json. Staff names are used in memory only (to add up one person's rows
and to keep people out of the vendor list) and are never written."""
import csv, json, re, sys, pathlib, unicodedata, datetime as dt
from collections import defaultdict, Counter
from names import norm, title_group, vendor
ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW, LK, OUT = ROOT / "data/raw", ROOT / "data/lookup", ROOT / "data/build"
rows_of = lambda f: list(csv.DictReader(open(LK / f, encoding="utf8")))
CATS = sorted(((r["code_prefix"], r["category"]) for r in rows_of("categories.csv")), key=lambda x: -len(x[0]))
category = lambda c: next((n for p, n in CATS if c.startswith(p)), "Other")
DIST = re.compile(r"DISTRICT|FIELD|CASEWORK|CONSTITUENT|REGIONAL|STATE DIR|OUTREACH"); WASH = re.compile(r"LEGISLATI|^LEG |^DC |WASHINGTON|POLICY")
def num(s): s = s.strip().replace(",", ""); return float(s) if s else 0.0
# ---- office name -> bioguide
cur = json.loads((RAW / "legislators-current.json").read_text())
hist = json.loads((RAW / "legislators-historical.json").read_text())
people = [m for m in cur + hist if any(t["type"] == "rep" and t["end"] >= "2019-01-01" for t in m["terms"])]
alias = {r["office_name"]: r["bioguide"] for r in rows_of("office_aliases.csv")}
def match(office):
    if office in alias: return alias[office]
    w = norm(office); best = []
    for m in people:
        n = m["name"]; last = norm(n["last"])
        if w[-len(last):] != last and "".join(w[-len(last):]) != "".join(last): continue
        firsts = {x for k in ("first", "nickname", "middle", "official_full") for x in norm(n.get(k, ""))} - set(last)
        rest = w[:-len(last)]
        s = sum(2 if x in firsts and len(x) > 1 else 1 if any(f[0] == x[0] for f in firsts) else 0 for x in rest)
        if rest and rest[0] in norm(n["first"]) + norm(n.get("nickname", "")): s += 3
        best.append((s, m["id"]["bioguide"]))
    best.sort(reverse=True)
    if best and best[0][0] > 0 and (len(best) == 1 or best[0][0] > best[1][0]): return best[0][1]

def read(f):
    R = csv.reader(open(f, encoding="latin1")); h = [x.strip() for x in next(R)]
    for r in R:
        if len(r) >= 5 and re.match(r"\d{4} HON\.", r[0]): yield {**dict(zip(h, (x.strip() for x in r))), "_line": R.line_num}   # line in the file, for Check this number
def date(s):
    for f in ("%d-%b-%y", "%m/%d/%Y", "%m/%d/%y"):
        try: return dt.datetime.strptime(s, f).date()
        except ValueError: pass

files = sorted((RAW / "sod").glob("*_detail.csv"))
quarters = [f.name[:6] for f in files]
data = {f.name[:6]: [d for d in read(f) if d["SORT SEQUENCE"] == "DETAIL"] for f in files}

# ---- who is a person? (never list them as a vendor)
staff = set()
for D in data.values():
    for d in D:
        if d["BUDGET OBJECT CODE"].startswith("11"):
            n = d["VENDOR NAME"]
            staff.add(n)
staff_sets = {frozenset(x for x in norm(n) if len(x) > 1) for n in staff}
offices, ids = {}, {}
def bid(org):
    name = org[5:].strip()
    if name not in ids: ids[name] = match(name)
    return ids[name]
QEND = {1: (3, 31), 2: (6, 30), 3: (9, 30), 4: (12, 31)}
out = defaultdict(dict); err = []
for q in quarters:
    y, k = int(q[:4]), int(q[5])
    qs, qe = dt.date(y, 3 * k - 2, 1), dt.date(y, *QEND[k])
    cats, vend, ppl, bonus, intern = (defaultdict(Counter), defaultdict(Counter), defaultdict(lambda: defaultdict(list)), Counter(), Counter())
    icount = defaultdict(set); older = Counter(); lines = defaultdict(lambda: defaultdict(list))   # Check this number: file lines per office
    for d in data[q]:
        b = bid(d["ORGANIZATION"])
        if not b: continue
        amt, code = num(d["AMOUNT"]), d["BUDGET OBJECT CODE"]
        mra = d["PROGRAM"] == "OFFICIAL EXPENSES OF MEMBERS"
        if mra:
            cats[b][category(code)] += amt; lines[b]["all"].append(d["_line"])
            if category(code) == "Staff pay": lines[b]["staff"].append(d["_line"])
            if not d["ORGANIZATION"].startswith(q[:4]): older[b] += amt   # bills charged to an earlier year
        elif d["PROGRAM"] == "INTERN ALLOWANCES": intern[b] += amt
        if code.startswith("11"):
            t = d["DESCRIPTION"].upper()
            s, e = date(d["PERFORM START DT"]), date(d["PERFORM END DT"])
            if not (s and e) or e < qs or s > qe or amt <= 0: continue   # back pay or corrections
            if "INTERN" in title_group(t).upper(): icount[b].add(d["VENDOR NAME"])
            ppl[b][d["VENDOR NAME"]].append((t, max(s, qs), min(e, qe), amt, s >= qs and e <= qe))
        elif mra:
            v = vendor(d["VENDOR NAME"], code.startswith("21"), staff, staff_sets)
            vend[b][v or "Individuals (names not shown)"] += amt
    for b, c in cats.items():
        T = defaultdict(list)
        nstaff = set(); where = Counter()
        for person, rows in ppl[b].items():
            groups = {title_group(t) for t, *_ in rows if "OTHER COMP" not in t}
            if groups != {"Paid Intern"} and groups:
                nstaff.add(person); ts = " | ".join(t for t, *_ in rows)
                if DIST.search(ts): where["d"] += 1
                elif WASH.search(ts): where["w"] += 1
            for g in groups - {"", "Paid Intern"}:
                r = [x for x in rows if title_group(x[0]) == g]
                reg = [x for x in r if x[4]]   # rows reaching back before the quarter mix in back pay
                r = reg if len(reg) == len(r) else []
                days = set()
                for _, s, e, *_ in r: days.update(range(s.toordinal(), e.toordinal() + 1))
                full = len(days) >= (qe - qs).days - 1
                T[g].append((full, round(sum(x[3] for x in r), 2)))
        titles = {}
        for g, L in T.items():
            f = [a for full, a in L if full]
            titles[g] = {"pay": max(f) if f else None, "n": len(L), "partial": not f}
        out[b][q] = {"total": round(sum(c.values()), 2), "cats": {k: round(v, 2) for k, v in c.items()},
            "older": round(older[b], 2), "staff": len(nstaff), "in_district": where["d"], "in_dc": where["w"], "interns": len(icount[b]), "intern_allowance": round(intern[b], 2), "titles": titles,
            "vendors": [[n, round(a, 2)] for n, a in vend[b].most_common(12) if a > 0 and not n.startswith(("Individuals", "House internal"))][:8],
            "hidden": round(vend[b]["Individuals (names not shown)"], 2),
            "lines": {k: [min(v), max(v), len(v)] for k, v in lines[b].items()}}
vacant = sorted(k for k in ids if re.search(r"\d(ST|ND|RD|TH) DISTRICT OF", k))   # seat empty: no member to credit
print("vacant-seat offices skipped:", vacant)
unmatched = sorted(k for k, v in ids.items() if not v and k not in vacant)
if unmatched: sys.exit(f"UNMATCHED OFFICES: {unmatched}")
by = defaultdict(list)
for n, b in ids.items(): by[b].append(n)
print("several names, one member:", [v for v in by.values() if len(v) > 1])

# ---- the House's own total line for each office in every quarter's summary file (Check this number)
for q_ in quarters:
    for d in read(RAW / f"sod/{q_}_summary.csv"):
        if d["PROGRAM"] == "OFFICIAL EXPENSES OF MEMBERS" and d["DESCRIPTION"] == "OFFICIAL EXPENSES OF MEMBERS TOTALS:" and d["ORGANIZATION"].startswith(q_[:4]):
            b = bid(d["ORGANIZATION"])
            if b and q_ in out[b]: out[b][q_]["sum"] = [d["_line"], round(num(d["QTD AMOUNT"]), 2), d["ORGANIZATION"]]
# ---- summary CSV: year to date + cross-check
q = quarters[-1]; ytd = Counter(); s_q = Counter()
for d in read(RAW / f"sod/{q}_summary.csv"):
    if d["PROGRAM"] == "OFFICIAL EXPENSES OF MEMBERS" and d["DESCRIPTION"] == "OFFICIAL EXPENSES OF MEMBERS TOTALS:":
        if not d["ORGANIZATION"].startswith(q[:4]): continue
        b = bid(d["ORGANIZATION"])
        if b: s_q[b] += num(d["QTD AMOUNT"]); ytd[b] += num(d["YTD AMOUNT"])
now = {b: m[q]["total"] - m[q]["older"] for b, m in out.items() if q in m}   # the summary file leaves out earlier-year bills
bad = [(b, round(now[b], 2), round(s_q[b], 2)) for b in now if abs(now[b] - s_q[b]) > max(1, .01 * abs(s_q[b]))]
print("offices off by >1% vs summary:", len(bad), bad[:5])
a, b_ = sum(now.values()), sum(s_q.values())
print("House total detail/summary:", round(a), round(b_))
if abs(a - b_) > .01 * b_ or len(bad) > 5: sys.exit("CHECK FAILED: detail and summary disagree")
OUT.mkdir(exist_ok=True)
(OUT / "sod.json").write_text(json.dumps({"quarters": quarters, "members": out, "ytd": ytd}))
