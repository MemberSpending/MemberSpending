"""Privately paid trips: the House Clerk's Gift Travel Filings, from the Clerk's own yearly download files only.
`trips.py fetch` downloads https://disclosures-clerk.house.gov/public_disc/gift-pdfs/YEARTravel.zip for every year since 2018.
`trips.py` reads the XML inside each file and writes data/build/trips.json.
Staff names are dropped here: a filing by someone other than the member keeps only the office, dates, destination and sponsor.
Costs are on each filing's PDF form and are not read (no number is ever guessed). A 403 from the Clerk stops the run."""
import sys, re, io, json, csv, zipfile, pathlib, unicodedata, datetime as dt, urllib.error, xml.etree.ElementTree as ET
from collections import defaultdict, Counter
ROOT = pathlib.Path(__file__).resolve().parent.parent; RAW, BLD, LK = ROOT / "data/raw", ROOT / "data/build", ROOT / "data/lookup"
sys.path.insert(0, str(ROOT / "scripts"))
FIRST_YEAR = 2018   # the oldest yearly file the Clerk offers
SRC = "https://disclosures-clerk.house.gov/public_disc/gift-pdfs/{}Travel.zip"
FORM = "https://disclosures-clerk.house.gov/gtimages/MT/{}/{}.pdf"   # a member's own filing: year field of the filing, document ID (staff filings sit under ST and are never linked)
# A sponsor is shown by name only when it is clearly an organization: one of these words, 5 or more trips, or a line in data/lookup/trip_sponsors.csv.
ORG = re.compile(r"\b(institute|foundation|association|university|council|inc|committee|fund|center|centre|society|college|league|alliance|coalition|forum|group|project|network|organization|chamber|federation|union|caucus|conference|academy|school|company|corp|corporation|llc|board|trust|trusts|club|partnership|initiative|program|programs|commission|ministry|government|embassy|bank|museum|hospital|consortium|institution|seminary|agency|conservancy|ministries|limited)\b", re.I)
SHOW_AT = 5

def fetch():
    import congress as G; from fetch_other import get
    (RAW / "trips").mkdir(parents=True, exist_ok=True)
    for y in range(FIRST_YEAR, G.TODAY.year + 1):
        try: b = get(SRC.format(y))
        except urllib.error.HTTPError as err:
            if err.code == 404 and y == G.TODAY.year: print(f"trips: no {y} file yet"); continue   # a new year's file appears with its first filing
            raise   # 403 or anything else: stop, never work around it
        names = zipfile.ZipFile(io.BytesIO(b)).namelist()
        if f"{y}Travel.xml" not in names: raise SystemExit(f"CHECK FAILED: {y}Travel.zip has no {y}Travel.xml inside: {names}")
        (RAW / "trips" / f"{y}Travel.zip").write_bytes(b)
    print("trips: files saved")

nk = lambda s: re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())
toks = lambda s: [t for t in re.split(r"[^a-z]+", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()) if t and t not in ("jr", "sr", "ii", "iii", "iv", "hon", "rep", "dr")]
def sponsor_key(s):
    s = " ".join(s.split()).lower().replace("&", " and "); s = re.sub(r"[^a-z0-9 ]", "", s); s = re.sub(r"^the ", "", s)
    return " ".join(re.sub(r" (inc|llc|incorporated|corp|corporation)$", "", " ".join(s.split())).split())
def date(s):
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s or "")
    return dt.date(int(m[3]), int(m[1]), int(m[2])).isoformat() if m else ""

def read():
    """Every filing in the yearly files, one per document ID. A filing with several destinations can be several rows."""
    docs = {}; made = []
    for f in sorted((RAW / "trips").glob("*Travel.zip")):
        z = zipfile.ZipFile(f); x = f.name.replace(".zip", ".xml"); made.append(dt.date(*z.getinfo(x).date_time[:3]))
        for el in ET.fromstring(z.read(x)):
            r = {c.tag: " ".join((c.text or "").split()) for c in el}
            if not r.get("DocID"): raise SystemExit(f"CHECK FAILED: a filing in {f.name} has no document ID")
            d = docs.setdefault(r["DocID"], dict(r, dests=[]))
            if r["Destination"] and r["Destination"] not in d["dests"]: d["dests"].append(r["Destination"])
    if not docs: raise SystemExit("CHECK FAILED: no Gift Travel Filings found in data/raw/trips")
    return list(docs.values()), max(made)

def people():
    """Everyone who has held a House seat since 2017, for matching the office a filing names."""
    L = json.loads((RAW / "legislators-current.json").read_text()) + json.loads((RAW / "legislators-historical.json").read_text())
    return [m for m in L if any(t["type"] == "rep" and t["end"] >= "2017-01-03" for t in m["terms"])]
def names_of(m):
    n = m["name"]; s = set(toks(" ".join(str(n.get(k, "")) for k in ("first", "middle", "nickname", "official_full"))))
    for o in m.get("other_names", []): s |= set(toks(" ".join(str(o.get(k, "")) for k in ("first", "middle"))))
    return s - set(toks(n["last"]))
NICK = [set(x.split()) for x in ("andrew andy drew", "charles chip chuck charlie", "william bill will billy", "thomas tom tommy", "robert bob bobby rob", "michael mike", "james jim jimmy jamie", "richard rick dick rich", "katherine kathy kate katie kathryn kat", "david dave", "dustin dusty", "angela angie", "christina chrissy chris tina", "christopher chris", "randall randy", "suzanne susan susie sue", "joseph joe", "john jack johnny", "edward ed eddie ted", "theodore ted", "daniel dan danny", "gregory greg", "stephen steven steve", "timothy tim", "patrick pat", "anthony tony", "kenneth ken", "donald don", "douglas doug", "elizabeth liz beth betsy", "margaret maggie peggy", "deborah debbie debra", "jeffrey jeff", "lawrence larry", "raymond ray", "ronald ron", "samuel sam", "benjamin ben", "nicholas nick", "matthew matt", "peter pete", "gerald jerry", "frederick fred", "harold hal", "henry hank", "francis frank", "vincent vince", "zachary zach", "abigail abby", "jennifer jen jenny", "pramila pam", "garland andy", "russell russ")]
def near(a, b):
    """True when two names of 5 or more letters differ by one letter (a typing slip in a filing)."""
    if min(len(a), len(b)) < 5 or abs(len(a) - len(b)) > 1: return False
    if len(a) > len(b): a, b = b, a
    i = next((i for i in range(len(a)) if a[i] != b[i]), len(a))
    return a[i + (len(a) == len(b)):] == b[i + 1:]
def first_ok(given, m):
    """True when the given names fit this member: a shared name, a usual short form (Bill and William), one the start of the other (Dan and Daniel), an initial, or one letter off."""
    have = names_of(m); g = set(given)
    return bool(g & have) or any(a in n and b in n for n in NICK for a in g for b in have) or any((len(a) >= 3 and len(b) >= 3 and (a.startswith(b) or b.startswith(a))) or (len(a) == 1 and b.startswith(a)) or near(a, b) for a in g for b in have)
def served(m, when, st=None, d=None):
    """True when this person held a House seat on that day (or took one within 75 days after it: members-elect travel before they are sworn in)."""
    soon = (dt.date.fromisoformat(when) + dt.timedelta(75)).isoformat()
    return any(t["type"] == "rep" and t["start"] <= soon and when <= t["end"] and (st is None or t["state"] == st) and (d is None or t.get("district", 0) == d) for t in m["terms"])
def office(r, P):
    """The House member whose office a filing names: by last name and state, then district on the travel date, then first name.
    Returns (member, True), or (member, False) when that person was not in the House on the travel date, or (None, False) when nobody fits."""
    last, _, first = r["MemberName"].partition(","); st = {"AQ": "AS"}.get(r["State"], r["State"]); when = date(r["DepartureDate"]) or f"{r['Year']}-07-01"
    d = int(r["District"]) if r["District"].isdigit() else None
    c = [m for m in P if nk(m["name"]["last"]) == nk(last) and (not st or any(t["type"] == "rep" and t["state"] == st for t in m["terms"]))]
    if not c and st: c = [m for m in P if served(m, when, st, d) and set(toks(last)) & set(toks(m["name"]["last"]))]   # a filed last name that is part of a longer one
    if len(c) > 1 and st: c = [m for m in c if served(m, when, st, d)] or c
    if len(c) > 1: c = [m for m in c if first_ok(toks(first), m)] or c
    if len(c) > 1: c = [m for m in c if served(m, when)] or c
    return (c[0], served(c[0], when)) if len(c) == 1 else (None, False)
def is_member(filer, m):
    """True when the person who filed is the member, not someone who works for the member."""
    f = toks(filer); last = toks(m["name"]["last"]); every = names_of(m) | set(last)
    return (f[-len(last):] == last and first_ok(f[:-len(last)], m)) or (len(f) >= 2 and set(f) & set(last) and set(f) <= every)

def parse():
    import congress as G
    docs, made = read(); P = people(); who = {}
    okd = {sponsor_key(r["name"]) for r in csv.DictReader(open(LK / "trip_sponsors.csv"))}
    moved = away = 0
    for r in docs:
        key = (r["MemberName"], r["State"], r["District"], r["DepartureDate"] or r["Year"])
        if key not in who: who[key] = office(r, P)
        r["d0"], r["d1"] = date(r["DepartureDate"]), date(r["ReturnDate"]); r["sk"] = sponsor_key(r["TravelSponsor"])
        r["m"], here = who[key]; r["own"] = bool(r["m"]) and is_member(r["FilerName"], r["m"])
        if r["m"] and not r["own"] and set(toks(r["FilerName"])) & set(toks(r["m"]["name"]["last"])):   # a member who filed under another member with the same last name
            c = [m for m in P if m is not r["m"] and served(m, r["d0"] or f"{r['Year']}-07-01") and is_member(r["FilerName"], m)]
            if len(c) == 1: r["m"], r["own"], here = c[0], True, True; moved += 1
        r["named"] = bool(r["m"])
        if r["m"] and not here: r["m"], r["own"] = None, False; away += 1   # the office named was not a House office on the travel date
    lost = Counter((r["MemberName"], r["State"], r["District"]) for r in docs if not r["named"] and r["State"])
    recent = [k for k in lost if any(not x["named"] and (x["MemberName"], x["State"], x["District"]) == k and (x["d0"] or x["Year"]) >= f"{G.y0(G.FIRST)}-01-03" for x in docs)]
    if recent: raise SystemExit(f"CHECK FAILED: trip filings name a House office that matches no member: {recent}")
    if lost or away or moved: print(f"trips: kept in the totals only: {sum(lost.values())} older filings whose office matches no member, {away} naming someone not in the House on the travel date; {moved} filed by a member under another member's name were moved to the member who filed")
    # One trip per traveler, office, departure and return date. An amendment replaces the filing it corrects (same traveler, office and departure date).
    G_ = defaultdict(list)
    for r in sorted(docs, key=lambda r: int(r["DocID"])):
        t = (r["m"]["id"]["bioguide"] if r["own"] else nk(r["FilerName"]), nk(r["MemberName"]) + r["State"], r["d0"]) if r["d0"] else (r["DocID"],)   # a member is one traveler however the name was typed
        if r["FilingType"] == "Amendment" and any(k[:3] == t for k in G_): k = next(k for k in reversed(list(G_)) if k[:3] == t)
        else: k = t + (r["d1"],)
        G_[k].append(r)
    seen = Counter(r["sk"] for L in G_.values() for r in L[-1:])
    spell = defaultdict(Counter)
    for r in docs: spell[r["sk"]][r["TravelSponsor"]] += 1
    shown = lambda k: bool(k) and (seen[k] >= SHOW_AT or k in okd or bool(ORG.search(spell[k].most_common(1)[0][0])))
    hidden = sorted({spell[k].most_common(1)[0][0] for k in seen if k and not shown(k)})
    if hidden: print(f"trips: {len(hidden)} sponsor names are not shown until checked (add organizations to data/lookup/trip_sponsors.csv):", hidden)
    out = []
    for L in G_.values():
        r = L[-1]; t = dict(b=r["m"]["id"]["bioguide"] if r["m"] else "", t="m" if r["own"] else "s", d0=r["d0"], d1=r["d1"], y=int(r["Year"]), dest="; ".join(r["dests"]),
                            sp=spell[r["sk"]].most_common(1)[0][0] if shown(r["sk"]) else "", sk=r["sk"] if shown(r["sk"]) else "")
        if r["own"]: t["docs"] = [[x["DocID"], int(x["Year"]), x["FilingType"]] for x in L]   # form links for the member's own trips only
        out.append(t)
    out.sort(key=lambda t: (t["d0"] or f"{t['y']}-00-00", t["b"], t["dest"]))
    years = sorted(int(f.name[:4]) for f in (RAW / "trips").glob("*Travel.zip"))
    BLD.mkdir(parents=True, exist_ok=True)
    names = {r["m"]["id"]["bioguide"]: r["m"]["name"].get("official_full") or f'{r["m"]["name"]["first"]} {r["m"]["name"]["last"]}' for r in docs if r["m"]}
    (BLD / "trips.json").write_text(json.dumps(dict(updated=made.isoformat(), years=[years[0], years[-1]], filings=len(docs), names=names, trips=out), ensure_ascii=False, separators=(",", ":")))
    print(f"trips: {len(docs)} filings, {len(out)} trips, {sum(t['t'] == 'm' for t in out)} by members themselves, file date {made}")

if __name__ == "__main__":
    fetch() if sys.argv[1:] == ["fetch"] else parse()
