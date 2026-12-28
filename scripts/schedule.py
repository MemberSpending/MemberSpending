"""When each data source is expected to change next. The build writes data/build/schedule.json from this; src/app.js counts down.
Every date comes from the data files, the update scripts, or data/lookup/schedule_sources.json (dates set by law or by the agency, with their source).
`python3 scripts/schedule.py sod-due` exits 0 while a House spending report is due or late, so daily.sh checks for it every day then.
`python3 scripts/schedule.py fec-due` exits 0 on the 5 days after each FEC filing deadline, so daily.sh reloads campaign money on those days too.
`python3 scripts/schedule.py wh-due` exits 0 from July 1 until that year's White House staff report is loaded, so daily.sh looks for it then."""
import datetime as dt, json, os, pathlib, subprocess, sys
from zoneinfo import ZoneInfo
ROOT = pathlib.Path(__file__).resolve().parent.parent; BLD, RAW, LK = ROOT / "data/build", ROOT / "data/raw", ROOT / "data/lookup"
sys.path.insert(0, str(ROOT / "scripts")); import congress as G
ET = ZoneInfo("America/New_York")
RUN_AT, PUBLISH_MIN = (7, 0), 45   # GitHub starts scripts/daily.sh at about 7 a.m. Eastern (MS_TZ in update.yml); a run with new data is online about 45 minutes later, the same 7:45 as before
LATE_DAYS = 60                      # the House publishes each quarter "within 60 days" of its end
NEWS_DAYS = 14                      # after an FEC deadline, "New filings coming in" for two weeks
FEC_DAYS = 5                        # campaign money is reloaded every day for this many days after an FEC filing deadline
MON = {1: "Jan–Mar", 2: "Apr–Jun", 3: "Jul–Sep", 4: "Oct–Dec"}

def mac_zone():
    """The zone the Mac's timer runs in: MS_TZ, else the system zone, else Eastern."""
    z = os.environ.get("MS_TZ")
    if not z:
        try: z = os.path.realpath("/etc/localtime").split("zoneinfo/", 1)[1]
        except IndexError: z = "America/New_York"
    return ZoneInfo(z)

def file_date(p):
    """When a data file arrived: the earliest of its file date and its first git commit (copies and checkouts reset file dates)."""
    if not p.exists(): return None
    d = [dt.date.fromtimestamp(p.stat().st_mtime)]
    try:
        g = subprocess.run(["git", "log", "--diff-filter=A", "--format=%cs", "--", str(p.relative_to(ROOT))], cwd=ROOT, capture_output=True, text=True, timeout=20).stdout.split()
        if g: d.append(dt.date.fromisoformat(g[-1]))
    except (OSError, subprocess.SubprocessError, ValueError): pass
    return min(d)

def iso(x): return x.isoformat(timespec="minutes") if isinstance(x, dt.datetime) else x.isoformat()
def long(d): return f"{d:%B} {d.day}, {d.year}"
def at_et(d, h=0, m=0): return dt.datetime(d.year, d.month, d.day, h, m, tzinfo=ET)

def quarter_after(q):
    y, n = int(q[:4]), int(q[5]); return (y + 1, 1) if n == 4 else (y, n + 1)
def window(y, n):
    """Expected window for the House report on quarter n of year y: opens on the first check date in .github/workflows/quarterly.yml
    (the 1st of the second month after the quarter), closes 60 days after the quarter ends."""
    end = dt.date(y + (n == 4), 1, 1) - dt.timedelta(1) if n == 4 else dt.date(y, 3 * n + 1, 1) - dt.timedelta(1)
    m = 3 * n + 2; opens = dt.date(y + (m > 12), (m - 1) % 12 + 1, 1)
    return opens, end + dt.timedelta(LATE_DAYS)

def build(today=None, now=None):
    today = today or G.TODAY
    now = now or (dt.datetime.now(ET) if not os.environ.get("MS_TODAY") else at_et(today, 12))
    src = json.loads((LK / "schedule_sources.json").read_text())
    sod, votes = json.loads((BLD / "sod.json").read_text()), json.loads((BLD / "votes.json").read_text())
    senate, bills = json.loads((BLD / "senate.json").read_text()), json.loads((BLD / "bills.json").read_text())
    fec = json.loads((BLD / "fec.json").read_text()) if (BLD / "fec.json").exists() else {}
    out = []

    # Votes and bills: scripts/daily.sh fetches them every morning
    mz = mac_zone(); n0 = now.astimezone(mz); run = dt.datetime(n0.year, n0.month, n0.day, *RUN_AT, tzinfo=mz) + dt.timedelta(minutes=PUBLISH_MIN)
    if run <= n0: run = dt.datetime.combine(n0.date() + dt.timedelta(1), dt.time(*RUN_AT), tzinfo=mz) + dt.timedelta(minutes=PUBLISH_MIN)
    r_et = run.astimezone(ET); clock = f"{r_et.hour % 12 or 12}:{r_et:%M} {'a.m.' if r_et.hour < 12 else 'p.m.'} Eastern"
    out.append(dict(id="votes", label="Votes and bills", last_updated=max(votes["last"], senate["last"], bills.get("updated", "")), next_expected=iso(run), is_fixed=False, kind="daily",
                    window_text=f"Votes and bills update every morning, about {clock}.", lead="Votes and bills update every morning. Next check", note="Checked every morning; the House and Senate do not vote every day."))

    # House spending: the House sets no date, so this is an expected window, never a promise
    q = sod["quarters"][-1]; y, n = quarter_after(q); opens, closes = window(y, n); qname = f"{MON[n]} {y}"
    last = file_date(RAW / f"sod/{q}_summary.csv")
    out.append(dict(id="house-spending", label="House office spending", last_updated=iso(last) if last else None, next_expected=iso(opens), window_end=iso(closes), is_fixed=False, kind="window", subject=f"Next House spending report ({qname})",
                    window_text=f"Next House spending report ({qname}) expected {opens:%B %Y}.", lead=f"Next House spending report expected {opens:%B %Y}", covers=f"{MON[int(q[5])]} {q[:4]}",
                    note=f"The House publishes each quarter within {LATE_DAYS} days of its end, with no fixed day. Expected window {long(opens)} to {long(closes)}."))

    # Campaign money: FEC filing deadlines for House and Senate campaign committees
    F = src["fec"]; dl = sorted(dt.date.fromisoformat(d) for d in F["deadlines"])
    nxt = next((d for d in dl if d >= today), None)
    if nxt is None: raise SystemExit("CHECK FAILED: no FEC filing deadline after today in data/lookup/schedule_sources.json; add the next year's dates from fec.gov")
    prev = max((d for d in dl if d < today), default=None)
    thr = sorted({v["through"] for v in fec.values() if isinstance(v, dict) and v.get("through")}, key=lambda s: s[6:] + s[:5])
    fd = file_date(RAW / f"fec/weball{G.CYCLE % 100}.zip")
    item = dict(id="fec", label="Campaign money", last_updated=iso(fd) if fd else None, next_expected=iso(at_et(nxt, 23, 59)), is_fixed=True, kind="fixed",
                window_text=f"Next campaign filing deadline: {long(nxt)}.", lead=f"Next campaign filing deadline: {nxt:%b} {nxt.day}", after="New filings coming in",
                note=f"Set by the FEC for House and Senate campaign committees. Campaign money is reloaded from FEC files every Monday, and every day for {FEC_DAYS} days after each filing deadline. Source: {F['source']}")
    if thr: item["covers"] = "reports through " + long(dt.datetime.strptime(thr[-1], "%m/%d/%Y").date())
    if prev and today < prev + dt.timedelta(NEWS_DAYS): item.update(news_until=iso(at_et(prev + dt.timedelta(NEWS_DAYS))), window_text=f"New filings coming in after the {long(prev)} deadline.")
    out.append(item)

    # White House staff salary report: every July 1, by law
    W = src["white-house"]; jul = dt.date(today.year, 7, 1); jul = jul if jul >= today else dt.date(today.year + 1, 7, 1)
    have = wh_newest()   # the newest report loaded (data/raw/whitehouse/reports.csv); the hand-kept date is used only without it
    if have and have.year < today.year and today > dt.date(today.year, 7, 1): jul = dt.date(today.year, 7, 1)   # this year's report is due and not loaded yet: say so, do not jump a year ahead
    out.append(dict(id="white-house", label="White House salary report", last_updated=iso(have) if have else W["last_report"], next_expected=iso(at_et(jul)), is_fixed=True, kind="fixed",
                    window_text=f"Next White House salary report: {long(jul)}." if jul >= today else f"Report due {long(jul)}.", lead=f"Next White House salary report: {jul:%b} {jul.day}", after=f"Report due {long(jul)}",
                    note=f"Due every July 1 by law. Source: {W['source']}"))

    # New Congress: sworn in at noon on January 3 of odd years (20th Amendment); then the first spending report for new members
    odd = [dt.date(y, 1, 3) for y in range(today.year - 3, today.year + 4) if y % 2]
    nxt_s = min(d for d in odd if d >= today); last_s = max(d for d in odd if d < today)
    md = file_date(RAW / "legislators-current.json")
    new = dict(id="new-congress", label="New Congress", last_updated=iso(md) if md else None)
    if max(sod["quarters"]) < f"{last_s.year}q1":   # sworn in, and their first House spending report is not out yet
        o2, c2 = window(last_s.year, 1)
        new.update(next_expected=iso(o2), window_end=iso(c2), is_fixed=False, kind="window", subject=f"First spending report for new members ({MON[1]} {last_s.year})", window_text=f"First spending report for new members ({MON[1]} {last_s.year}) expected {o2:%B %Y}.",
                   lead=f"First spending report for new members expected {o2:%B %Y}", note=f"The {MON[1]} {last_s.year} House report is the first one with the members sworn in on {long(last_s)}. Expected window {long(o2)} to {long(c2)}.")
    else:
        o2, _ = window(nxt_s.year, 1)
        new.update(next_expected=iso(at_et(nxt_s, 12)), is_fixed=True, kind="fixed", window_text=f"New Congress sworn in: {long(nxt_s)}.", lead=f"New Congress sworn in: {nxt_s:%b} {nxt_s.day}",
                   after=f"First spending report for new members expected {o2:%B %Y}", note="Each new Congress begins at noon on January 3 of odd-numbered years (20th Amendment).")
    out.append(new)

    # Privately paid trips: scripts/daily.sh downloads the Clerk's yearly Gift Travel files every Monday
    if (BLD / "trips.json").exists():
        tj = json.loads((BLD / "trips.json").read_text()); mon = n0.date() + dt.timedelta((7 - n0.weekday()) % 7)
        trun = dt.datetime.combine(mon, dt.time(*RUN_AT), tzinfo=mz) + dt.timedelta(minutes=PUBLISH_MIN)
        if trun <= n0: trun += dt.timedelta(7)
        out.append(dict(id="trips", label="Privately paid trips (House)", last_updated=tj["updated"], next_expected=iso(trun), is_fixed=False, kind="daily", step=7,
                        window_text=f"Privately paid trips update every Monday. Next check {trun.astimezone(ET):%b} {trun.astimezone(ET).day}.", lead="Privately paid trips update every Monday. Next check",
                        covers=f"filings in the Clerk's files through {long(dt.date.fromisoformat(tj['updated']))}", note="The Clerk of the House adds Gift Travel Filings as they arrive. We download the Clerk's yearly files every Monday. Source: disclosures-clerk.house.gov, Gift Travel Filings."))

    for s in out:   # an expected window that has opened, or passed with nothing new, says so instead of counting
        if s["kind"] == "window":
            o, c = dt.date.fromisoformat(s["next_expected"]), dt.date.fromisoformat(s["window_end"])
            s["state"] = "before" if today < o else "open" if today <= c else "late"
            s["open_text"], s["late_text"] = f"{s['subject']}: Checking every day now", f"{s['subject']}: Running late, checking daily"
            if s["state"] != "before": s["window_text"] = s[s["state"] + "_text"] + "."
    for s in out:
        if not s.get("last_updated"): raise SystemExit(f"CHECK FAILED: the {s['label']} timer has no source date")
    when = lambda s: (lambda d: d if d.tzinfo else d.replace(tzinfo=ET))(dt.datetime.fromisoformat(s["next_expected"]))
    out.sort(key=when)
    return dict(built=iso(now), today=iso(today), sources=out)

def wh_newest():
    """As-of date of the newest White House staff report loaded, or None."""
    p = RAW / "whitehouse/reports.csv"
    if not p.exists(): return None
    import csv
    return max((dt.date.fromisoformat(r["as_of"]) for r in csv.DictReader(open(p, encoding="utf8"))), default=None)

def wh_due(today=None):
    """True from July 1 until that year's White House staff report is loaded, so daily.sh looks for it each day."""
    today = today or G.TODAY; have = wh_newest()
    return today >= dt.date(today.year, 7, 1) and (have is None or have.year < today.year)

def sod_due(today=None):
    """True from the day the next House report's window opens until that report is loaded."""
    if not (BLD / "sod.json").exists(): return False   # a fresh machine reads the House files in git first; the next run checks
    today = today or G.TODAY; q = json.loads((BLD / "sod.json").read_text())["quarters"][-1]
    return today >= window(*quarter_after(q))[0]

def fec_due(today=None):
    """True on the FEC_DAYS days after each FEC filing deadline, when most new reports arrive."""
    today = today or G.TODAY; dl = json.loads((LK / "schedule_sources.json").read_text())["fec"]["deadlines"]
    return any(0 < (today - dt.date.fromisoformat(d)).days <= FEC_DAYS for d in dl)

if __name__ == "__main__":
    if sys.argv[1:] == ["sod-due"]: sys.exit(0 if sod_due() else 1)
    if sys.argv[1:] == ["fec-due"]: sys.exit(0 if fec_due() else 1)
    if sys.argv[1:] == ["wh-due"]: sys.exit(0 if wh_due() else 1)
    print(json.dumps(build(), indent=1))
