"""Report of the Secretary of the Senate (PDF, twice a year) -> data/lookup/senate_spend.json.
Needs pypdfium2 (.venv). Staff names are used in memory only, never saved."""
import json, re, sys, pathlib, datetime as dt
from collections import defaultdict, Counter
import pypdfium2
from names import norm, title_group, vendor
ROOT = pathlib.Path(__file__).resolve().parent.parent; D = ROOT / "data/raw/senate_sos"
CATS = {"Net Payroll Expenses": "Staff pay", "Travel and Transportation of Persons": "Travel", "Rent, Communications and Utilities": "Rent, phones and utilities", "Printing and Reproduction": "Printing",
        "Other Contractual Services": "Contract services", "Supplies and Materials": "Supplies", "Acquisition of Assets": "Equipment", "Transportation of Things": "Other", "Member Protection Expenses": "Security"}
PEOPLE = [m for n in ("current", "historical") for m in json.loads((ROOT / f"data/raw/legislators-{n}.json").read_text()) if any(t["type"] == "sen" and t["end"] >= "2022-10-01" for t in m["terms"])]
money = lambda s: float(re.sub(r"[$,]", "", s).replace("--", "-") or 0)
def who(name):
    w = norm(name); c = []
    for m in PEOPLE:
        n = m["name"]; last = norm(n["last"])
        if w[-len(last):] == last or "".join(w).endswith("".join(last)):
            f = {x for k in ("first", "nickname", "middle", "official_full") for x in norm(n.get(k, ""))}; c.append((len(f & set(w)), m["id"]["bioguide"]))
    c.sort(reverse=True); return c[0][1] if c and (len(c) == 1 or c[0][0] > c[1][0]) else None
WORDS = r"(DEPUTY|ASSISTANT TO|CHIEF|SENIOR|LEGISLATIVE|COUNSEL|REGIONAL|STATE |DIRECTOR|COMMUNICATIONS|PRESS|SCHEDUL|CONSTITUENT|CASEWORK|FIELD|STAFF ASSISTANT|OFFICE MANAGER|ADMINISTRATIVE|SYSTEMS|SPECIAL|EXECUTIVE|POLICY|PROJECTS?|OUTREACH|INTERN|FELLOW|MILITARY|GENERAL|DIGITAL|NATIONAL|ECONOMIC|SPEECH|CORRESPONDENCE|MAIL|OPERATIONS|LAW CLERK|RESEARCH|ADVISOR|DISTRICT|AREA|CENTRAL|NORTH|SOUTH|EAST|WEST|PROFESSIONAL|INFORMATION|MANAGER|REPRESENTATIVE|COORDINATOR|AIDE|ASSISTANT|STAFF)"
PERSON = re.compile(r"^([A-Z][A-Za-z'’\- .]+, .+?) ?(-?\$-?[\d,]+\.\d\d)$")
DOC = re.compile(r"^\S+ \d\d/\d\d/\d{4} (.+?) ?\d\d/\d\d/\d{4} \d\d/\d\d/\d{4} (.+?) (-?\$-?[\d,]*\.\d\d)$")
SKIP = re.compile(r"STAFF|SENATOR|PER DIEM|TRANSPORTATION|INCIDENTAL|TICKET|MILEAGE|LODGING")
raw = []   # (period, org, fy, header, rows, [file, PDF page]) ; the page is for Check this number
for f in sorted(D.glob("*.pdf")):
    d = pypdfium2.PdfDocument(f); prev = None
    for i in range(len(d)):
        t = d[i].get_textpage().get_text_range().replace("\r", "").replace("\ufffe", "").replace("\u00ad", "")
        m = re.search(r"^SENATOR (.+)\nFunding Year (\d{4})\n", t, re.M)
        if not m:
            if "Funding Year" in t: prev = None          # another account starts here
            elif prev: raw[-1][4].extend(t.split("START END\n")[-1].split("\n"))   # continuation pages carry no office name
            continue
        k = (m[1].strip(), m[2]); h = {}
        if "UNEXPENDED BALANCE" in t:
            p = re.search(r"PERIOD OF\n(\d\d)/\d\d/(\d{4}) THRU\n(\d\d/\d\d/\d{4})", t); h["asof"] = p[3]
            per = f"{int(p[2]) + (p[1] == '10')}h{1 if p[1] == '10' else 2}"
            h["auth"] = sum(money(x) for x in re.findall(r"^(?:Authorization|Supplementals|Transfers|Resc / Withdrawals) (-?[\d,.]+)$", t, re.M))
            h["left"] = money(re.search(r"UNEXPENDED BALANCE AS OF \S+ (-?\$-?[\d,.]+)", t)[1]); h["cats"] = {}
            for c, n in CATS.items():
                if x := re.search(rf"^{re.escape(c)} ?(-?[\d,]+\.\d\d) ?(-?[\d,]+\.\d\d)$", t, re.M): h["cats"][n] = -money(x[1])
            h["period"] = -money(re.search(r"ORGANIZATION TOTALS \S+ (-?\$-?[\d,]*\.\d\d) ", t)[1])
            raw.append([per, *k, h, [], [f.stem, i + 1]]); prev = k
        if prev == k: raw[-1][4].extend(t.split("DETAILED AND SUMMARY STATEMENT")[0].split("START END\n")[-1].split("\n"))
staff = {re.split(WORDS, m[1], maxsplit=1)[0].strip() for r in raw for l in r[4] if (m := PERSON.match(l))}
sets = {frozenset(x for x in norm(n) if len(x) > 1) for n in staff}
out = defaultdict(lambda: {"half": {}, "budget": {}}); bad = Counter(); off = []; noT = 0; checked = 0
A = defaultdict(lambda: {"total": 0, "cats": Counter(), "rows": [], "vend": Counter(), "pages": []})
for per, name, fy, h, rows, pg in raw:
    b = who(name)
    if not b: bad[name] += 1; continue
    a = A[b, per]; a["total"] += h["period"]; a["pages"].append([*pg, fy, round(h["period"], 2)])
    if abs(sum(h["cats"].values()) - h["period"]) > 1: off.append((name, per, fy, round(sum(h["cats"].values()) - h["period"], 2)))
    a["cats"].update(h["cats"]); got = 0; want = None
    for l in rows:
        if m := re.match(r"PERSONNEL COMP\. FULL-TIME PERMANENT (-?\$-?[\d,.]+)", l): want = money(m[1])
        elif m := PERSON.match(l):
            got += money(m[2]); x = re.search(WORDS + ".*", m[1].split(", ", 1)[1])
            if x: a["rows"].append((m[1][:12], x[0], money(m[2]), fy))
        elif (m := DOC.match(l)) and not SKIP.search(m[2]):
            v = vendor(m[1], False, staff, sets)
            if v: a["vend"][v] += money(m[3])
    if want is None and got: noT += 1
    if want and abs(got - want) > 1: off.append((name, per, fy, "staff", round(got - want, 2)))
    checked += want is not None
    z = out[b]["budget"].get(fy)
    if not z or dt.datetime.strptime(h["asof"], "%m/%d/%Y") > dt.datetime.strptime(z["asof"], "%m/%d/%Y"): out[b]["budget"][fy] = {k: round(h[k], 2) if k != "asof" else h[k] for k in ("auth", "left", "asof")}
if bad: sys.exit(f"UNMATCHED SENATE OFFICES: {bad}")
for (b, per), a in A.items():
    T = defaultdict(list); cur = [r for r in a["rows"] if r[3] == (per[:4])]
    for _, t, p, _ in cur:
        part = re.search(r" (FROM|TO) [A-Z]{3}", t); g = "State Director" if re.match(r"STATE DIRECTOR", t) else title_group(t)
        if g: T[g].append((not part, p))
    out[b]["half"][per] = {"total": round(a["total"], 2), "cats": {k: round(v, 2) for k, v in a["cats"].items()}, "staff": len({(r[0], r[1][:8]) for r in cur if "INTERN" not in r[1][:8]}),
        "titles": {g: max([p for full, p in L if full], default=None) for g, L in T.items() if g != "Paid Intern"}, "vendors": [[v, round(x, 2)] for v, x in a["vend"].most_common(8) if x > 0], "pages": a["pages"]}
print("periods", sorted({p for _, p in A}), {p: sum(1 for _, q in A if q == p) for p in {p for _, p in A}}, "| payrolls checked:", checked, "without a total:", noT, "| not adding up:", len(off), off[:12])
(ROOT / "data/lookup/senate_spend.json").write_text(json.dumps(out, separators=(",", ":")))
