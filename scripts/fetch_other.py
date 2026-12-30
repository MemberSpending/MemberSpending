"""Download every non-SOD source. Usage: fetch_other.py members|photos|votes|bills|fec|census|awards|agencies|wikidata
Cached files are kept; only new votes are fetched."""
import sys, json, re, time, datetime, pathlib, urllib.request, urllib.parse, urllib.error
from concurrent.futures import ThreadPoolExecutor
RAW = pathlib.Path(__file__).resolve().parent.parent / "data/raw"
UA = "MemberSpending.com data build"
import congress as C
YY = C.WANT % 100; SPANC = range(C.R, C.N + 1)   # the Congress shown now, plus the new one while it fills up

def get(url, body=None, tries=3):
    h = {"User-Agent": UA}
    if body is not None:
        body = json.dumps(body).encode(); h["Content-Type"] = "application/json"
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, body, h), timeout=180) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404): raise
            if i == tries - 1: raise
        except OSError:
            if i == tries - 1: raise
        time.sleep(3 * (i + 1))

def save(url, path, force=False):
    p = RAW / path
    if force or not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(get(url))
    return p

def pool(fn, items, n=6):
    with ThreadPoolExecutor(n) as ex: return list(ex.map(fn, items))

def members():
    for f in ("legislators-current", "legislators-historical"):
        save(f"https://unitedstates.github.io/congress-legislators/{f}.json", f"{f}.json", True)

def reps():
    L = json.loads((RAW / "legislators-current.json").read_text())
    return [m for m in L if m["terms"][-1]["type"] == "rep"]

def photos():
    def one(m):
        b = m["id"]["bioguide"]
        try: save(f"https://unitedstates.github.io/images/congress/225x275/{b}.jpg", f"photos/{b}.jpg")
        except urllib.error.HTTPError as e: return b, e.code
    print("missing photos:", [x for x in pool(one, reps()) if x])

def votes():
    """Walk forward until a roll call isn't a vote. The Clerk used to answer a tiny placeholder past the last vote; since
    2026-12-29 it answers 500 "The vote file could not be read". A 500 counts as the end only when the next number is
    a 500 too, so a short Clerk outage on a real vote stops the walk with an error instead of skipping that vote."""
    def fetch(y, n):
        try: return get(f"https://clerk.house.gov/evs/{y}/roll{n:03d}.xml", tries=2)
        except urllib.error.HTTPError as e:
            if e.code == 500: return None
            raise
    def one(a):
        y, n = a; p = RAW / f"votes/{y}/{n:03d}.xml"
        if p.exists(): return True
        d = fetch(y, n)
        if d is None:
            if fetch(y, n + 1) is None: return False
            raise RuntimeError(f"Clerk answered 500 for {y} roll {n} but roll {n + 1} exists: try again later")
        if b"<rollcall-vote" not in d: return False
        p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(d); return True
    for y in C.YEARS:
        n = 1
        while all(pool(one, [(y, i) for i in range(n, n + 24)], 6)): n += 24
        print(y, len(list((RAW / f"votes/{y}").glob("*.xml"))), flush=True)

def early(url, path, c):
    """A new Congress's files don't exist for the first days. Not found is fine then, and only then. A refusal (403) always stops the run."""
    try: save(url, path, True)
    except urllib.error.HTTPError as e:
        if e.code != 404 or c == C.R: raise
        print("not out yet:", path)

def billzips(kinds):
    pool(lambda a: early(f"https://www.govinfo.gov/bulkdata/BILLSTATUS/{a[0]}/{a[1]}/BILLSTATUS-{a[0]}-{a[1]}.zip", f"bills/{a[0]}/{a[1]}.zip", a[0]), [(c, t) for c in SPANC for t in kinds], 2)
def bills(): billzips(("hr", "hjres"))
def senate_bills(): billzips(("s", "sjres"))

def fec():
    """Official FEC bulk files only. Individual contribution files (donor names and addresses) are never downloaded."""
    B = "https://www.fec.gov/files/bulk-downloads"
    for y in (C.WANT - 2, C.WANT - 4, C.WANT - 6): save(f"{B}/{y}/weball{y % 100}.zip", f"fec/weball{y % 100}.zip")   # past cycles for the member pages; kept once downloaded
    save(f"{B}/{C.WANT}/committee_summary_{C.WANT}.csv", f"fec/committee_summary_{C.WANT}.csv", True)   # small (unitemized) and larger (itemized) donation totals
    # weball goes last: the site moves to a new cycle only when that file is here
    for L in (("pas2", "cm", "cn", "ccl"), ("weball",)): pool(lambda f: save(f"{B}/{C.WANT}/{f}{YY}.zip", f"fec/{f}{YY}.zip", True), L, 3)

def census():
    save("https://www2.census.gov/geo/docs/maps-data/data/rel2020/cd-sld/tab20_cd11920_zcta520_natl.txt", "census/cd119_zcta.txt")

API = "https://api.usaspending.gov/api/v2/search/"
KINDS = {"grants": ["02", "03", "04", "05"], "contracts": ["A", "B", "C", "D"], "loans": ["07", "08"]}
LASTFY = C.TODAY.year - (C.TODAY.month < 10)   # newest finished federal budget year
FYS = range(LASTFY - 4, LASTFY + 1)
def period(fy): return [{"start_date": f"{fy-1}-10-01", "end_date": f"{fy}-09-30"}]

def awards():
    def one(a):
        fy, k = a
        r = json.loads(get(API + "spending_by_geography/", {"scope": "place_of_performance", "geo_layer": "district",
            "filters": {"time_period": period(fy), "award_type_codes": KINDS[k]}}))
        return f"{fy}|{k}", {x["display_name"]: x["aggregated_amount"] for x in r["results"] if x["display_name"]}
    (RAW / "awards.json").write_text(json.dumps(dict(pool(one, [(f, k) for f in FYS for k in KINDS], 3))))

def agencies():
    def one(m):
        t = m["terms"][-1]; st, d = t["state"], f"{t['district']:02d}"
        if t["district"] == 0 and st in ("DC", "PR", "GU", "VI", "AS", "MP"): d = "98"
        try:
            r = json.loads(get(API + "spending_by_category/awarding_agency/", {"limit": 5, "filters": {"time_period": period(max(FYS)),
                "award_type_codes": KINDS["grants"] + KINDS["contracts"],
                "place_of_performance_locations": [{"country": "USA", "state": st, "district_current": d}]}}))
            return f"{st}-{d}", [[x["name"], x["amount"]] for x in r["results"]]
        except Exception as e:
            print(st, d, e); return f"{st}-{d}", None
    (RAW / "agencies.json").write_text(json.dumps(dict(pool(one, reps(), 5))))

def wikidata():
    ids = [m["id"]["bioguide"] for m in reps() + sens() + former()]; out = {}
    for i in range(0, len(ids), 60):
        v = " ".join(f'"{b}"' for b in ids[i:i+60])
        for k, prop in (("job", "P106"), ("edu", "P69")):
            q = f'SELECT ?b ?l WHERE {{ VALUES ?b {{ {v} }} ?p wdt:P1157 ?b ; wdt:{prop} ?o . ?o rdfs:label ?l . FILTER(LANG(?l)="en") }}'
            r = json.loads(get("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(q)))
            for x in r["results"]["bindings"]:
                s = out.setdefault(x["b"]["value"], {"job": [], "edu": []})[k]
                if x["l"]["value"] not in s: s.append(x["l"]["value"])
            time.sleep(1)
    (RAW / "wikidata.json").write_text(json.dumps(out))

def sens():
    return [m for m in json.loads((RAW / "legislators-current.json").read_text()) if m["terms"][-1]["type"] == "sen"]

def senate_votes():
    """Voteview bulk files. senate.gov refuses automated downloads (403), so we don't fetch from it."""
    for c in SPANC:
        for k in ("members", "votes", "rollcalls"): early(f"https://voteview.com/static/data/out/{k}/S{c}_{k}.csv", f"senate/S{c}_{k}.csv", c)

def senate_photos():
    def one(m):
        b = m["id"]["bioguide"]
        try: save(f"https://unitedstates.github.io/images/congress/225x275/{b}.jpg", f"photos/{b}.jpg")
        except urllib.error.HTTPError as e: return b, e.code
    print("missing photos:", [x for x in pool(one, sens()) if x])

def former():
    """Everyone who left since this site's records begin."""
    return [m for m in json.loads((RAW / "legislators-historical.json").read_text()) if m["terms"][-1]["end"] >= C.SINCE and m["terms"][-1]["type"] in ("rep", "sen")]

def former_photos():
    def one(m):
        b = m["id"]["bioguide"]
        try: save(f"https://unitedstates.github.io/images/congress/225x275/{b}.jpg", f"photos/{b}.jpg")
        except urllib.error.HTTPError as e: return b, e.code
    print("missing photos:", [x for x in pool(one, former()) if x])

def whitehouse():
    """The yearly White House staff report PDFs listed in data/lookup/whitehouse_reports.csv (official whitehouse.gov and National Archives addresses).
    Kept once downloaded. After a new one arrives, run scripts/parse_whitehouse.py and review the CSV before publishing."""
    import csv
    for r in csv.DictReader(open(RAW.parent / "lookup/whitehouse_reports.csv", encoding="utf8")):
        save(r["url"], f"whitehouse/pdf/{r['year']}.pdf")

def whitehouse_new():
    """From July 1: is this year's report linked on whitehouse.gov/disclosures yet? If so, save the PDF for review. Nothing is parsed or published here."""
    import csv
    y = datetime.date.today().year; L = RAW.parent / "lookup/whitehouse_reports.csv"
    if any(r["year"] == str(y) for r in csv.DictReader(open(L, encoding="utf8"))): return print("already listed:", y)
    page = get("https://www.whitehouse.gov/disclosures/").decode("utf8", "replace")
    m = re.search(rf'href="(https://www\.whitehouse\.gov/[^"]+\.pdf)"[^>]*>\s*{y} Annual Report to Congress on White House (?:Staff|Office Personnel)', page)
    if not m: return print("not posted yet:", y)
    save(m[1], f"whitehouse/pdf/{y}.pdf")
    with open(L, "a", encoding="utf8") as o: o.write(f"{y},{m[1]}\n")
    print(f"NEW WHITE HOUSE REPORT {y}: saved for review. Run .venv/bin/python scripts/parse_whitehouse.py, check data/raw/whitehouse/{y}.csv, then publish.")

if __name__ == "__main__":
    for a in sys.argv[1:]:
        globals()[a](); print(a, "ok", flush=True)
