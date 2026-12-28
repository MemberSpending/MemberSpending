"""Record the run and tell GitHub Actions whether the data changed. `heartbeat` fails if the last finished run is 2 days old or more."""
import datetime as dt, hashlib, json, os, pathlib, sys
R = pathlib.Path(__file__).resolve().parent.parent; F = R / "data/last_checked.json"
old = json.loads(F.read_text()) if F.exists() else {}; now = dt.datetime.now(dt.timezone.utc)
if sys.argv[1:] == ["done-today"]:   # did a run (GitHub's or the Mac's) already finish today, Eastern time (the site's clock)? GitHub also waits until 7 a.m. there
    from zoneinfo import ZoneInfo; z = ZoneInfo("America/New_York"); t = now.astimezone(z)
    if os.environ.get("GITHUB_ACTIONS") and os.environ.get("GITHUB_EVENT_NAME") == "schedule" and t.hour < 7: print("before 7 a.m. Eastern, waiting for the next timer"); sys.exit(0)
    c = old.get("checked"); sys.exit(not (c and dt.datetime.fromisoformat(c.replace("Z", "+00:00")).astimezone(z).date() == t.date()))
if sys.argv[1:] == ["heartbeat"]:
    age = now - dt.datetime.fromisoformat(old["checked"].replace("Z", "+00:00")); print("last run", age, "ago"); sys.exit(age.days >= 2)
h = hashlib.sha256()
for f in sorted(p for p in (R / "data/build").glob("*.json") if p.name != "schedule.json") + [R / f"data/raw/{n}.json" for n in ("awards", "agencies", "wikidata", "legislators-current")]:
    d = json.loads(f.read_text()); d.pop("updated", None) if isinstance(d, dict) else None   # a new file date alone is not new data
    h.update(json.dumps(d, sort_keys=True).encode())
new = h.hexdigest() != old.get("data")
F.write_text(json.dumps({"checked": now.strftime("%Y-%m-%dT%H:%MZ"), "new_data": new, "data": h.hexdigest(), "by": "github" if os.environ.get("GITHUB_ACTIONS") else "mac"}) + "\n"); print("new data:", new)
if o := os.environ.get("GITHUB_OUTPUT"): open(o, "a").write(f"changed={str(new).lower()}\n")
