"""Download every non-SOD source. Usage: fetch_other.py members|photos|votes|bills|fec|census|awards|agencies|wikidata
Cached files are kept; only new votes are fetched."""
import sys, json, re, time, datetime, pathlib, urllib.request, urllib.parse, urllib.error
from concurrent.futures import ThreadPoolExecutor
RAW = pathlib.Path(__file__).resolve().parent.parent / "data/raw"
UA = "MemberSpending.com data build"
YEARS = (2025, 2026)  # sessions of the current Congress
CYCLE = 2026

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
    """The Clerk answers a tiny placeholder for roll calls that don't exist yet, so walk forward until one isn't a vote."""
    def one(a):
        y, n = a; p = RAW / f"votes/{y}/{n:03d}.xml"
        if p.exists(): return True
        d = get(f"https://clerk.house.gov/evs/{y}/roll{n:03d}.xml")
        if b"<rollcall-vote" not in d: return False
        p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(d); return True
    for y in YEARS:
        n = 1
        while all(pool(one, [(y, i) for i in range(n, n + 24)], 6)): n += 24
        print(y, len(list((RAW / f"votes/{y}").glob("*.xml"))), flush=True)

def bills():
    pool(lambda t: save(f"https://www.govinfo.gov/bulkdata/BILLSTATUS/119/{t}/BILLSTATUS-119-{t}.zip", f"bills/{t}.zip", True), ("hr", "hjres"), 2)

def fec():
    pool(lambda f: save(f"https://www.fec.gov/files/bulk-downloads/{CYCLE}/{f}26.zip", f"fec/{f}26.zip", True), ("weball", "pas2", "cm", "cn", "ccl"), 3)

def census():
    save("https://www2.census.gov/geo/docs/maps-data/data/rel2020/cd-sld/tab20_cd11920_zcta520_natl.txt", "census/cd119_zcta.txt")

API = "https://api.usaspending.gov/api/v2/search/"
KINDS = {"grants": ["02", "03", "04", "05"], "contracts": ["A", "B", "C", "D"], "loans": ["07", "08"]}
FYS = range(2022, 2027)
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
    for k in ("members", "votes", "rollcalls"):
        save(f"https://voteview.com/static/data/out/{k}/S119_{k}.csv", f"senate/S119_{k}.csv", True)

def senate_photos():
    def one(m):
        b = m["id"]["bioguide"]
        try: save(f"https://unitedstates.github.io/images/congress/225x275/{b}.jpg", f"photos/{b}.jpg")
        except urllib.error.HTTPError as e: return b, e.code
    print("missing photos:", [x for x in pool(one, sens()) if x])

def senate_bills():
    pool(lambda t: save(f"https://www.govinfo.gov/bulkdata/BILLSTATUS/119/{t}/BILLSTATUS-119-{t}.zip", f"bills/{t}.zip", True), ("s", "sjres"), 2)

def former():
    """Everyone who left during this Congress."""
    return [m for m in json.loads((RAW / "legislators-historical.json").read_text()) if m["terms"][-1]["end"] >= f"{YEARS[0]}-01-04" and m["terms"][-1]["type"] in ("rep", "sen")]

def former_photos():
    def one(m):
        b = m["id"]["bioguide"]
        try: save(f"https://unitedstates.github.io/images/congress/225x275/{b}.jpg", f"photos/{b}.jpg")
        except urllib.error.HTTPError as e: return b, e.code
    print("missing photos:", [x for x in pool(one, former()) if x])

if __name__ == "__main__":
    for a in sys.argv[1:]:
        globals()[a](); print(a, "ok", flush=True)
