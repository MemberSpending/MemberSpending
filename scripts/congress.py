"""Which Congress the site is on. Nothing else in the project names a Congress or an election cycle by hand.
N = the Congress now serving. It is read from the official member list, not the calendar, so names, seats and maps always switch together.
R = the newest Congress with enough votes and bills to show. Until then the last one stays up, and every page says which Congress it is."""
import csv, datetime as dt, json, os, pathlib
from collections import Counter
ROOT = pathlib.Path(__file__).resolve().parent.parent; RAW = ROOT / "data/raw"
TODAY = dt.date.fromisoformat(os.environ["MS_TODAY"]) if os.environ.get("MS_TODAY") else dt.date.today()   # MS_TODAY is only for rehearsals
FIRST = 119; SINCE = "2025-01-04"   # this site's records start with the 119th Congress
ENOUGH = 20                         # roll calls needed in each chamber before a new Congress replaces the last one
AWARDS_LINES = 119                  # the Congress whose district lines USAspending.gov uses; raise it when they switch
y0 = lambda c: 1787 + 2 * c
th = lambda n: f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
span = lambda c: f"{y0(c)}–{y0(c) + 1}"
def _now():
    p = RAW / "legislators-current.json"
    if not p.exists(): return (TODAY.year - 1787) // 2 if TODAY.timetuple().tm_yday > 3 or TODAY.year % 2 == 0 else (TODAY.year - 1789) // 2
    c = Counter(m["terms"][-1]["end"][:4] for m in json.loads(p.read_text()) if m["terms"][-1]["type"] == "rep"); y, n = c.most_common(1)[0]
    if n < .97 * sum(c.values()): raise SystemExit(f"CHECK FAILED: the member list mixes two Congresses: {dict(c)}")
    return (int(y) - 1789) // 2
def ready(c):
    s = RAW / f"senate/S{c}_rollcalls.csv"
    if len(list((RAW / "votes").glob(f"{y0(c)}/*.xml"))) < ENOUGH or not s.exists(): return False
    if not all((RAW / f"bills/{c}/{t}.zip").exists() for t in ("hr", "hjres", "s", "sjres")): return False
    return sum(r["chamber"] == "Senate" for r in csv.DictReader(open(s, encoding="utf8"))) >= ENOUGH
N = _now(); R = N if N == FIRST or ready(N) else N - 1
OLD = range(FIRST, R)
YEARS = range(y0(R), min(TODAY.year, y0(N) + 1) + 1)   # vote years to look for
def _cycle():
    y = TODAY.year + TODAY.year % 2
    return y - 2 if TODAY.year % 2 and TODAY.month < 5 else y   # the first reports of a new cycle come out in April
WANT = _cycle()
CYCLE = WANT if (RAW / f"fec/weball{WANT % 100}.zip").exists() else WANT - 2
CSPAN = f"{CYCLE - 1}–{CYCLE}"
if __name__ == "__main__": print(dict(members=N, votes_and_bills=R, years=list(YEARS), cycle=CYCLE, today=str(TODAY)))
