"""Exit 1 if the built site breaks a rule: dead links, staff names, loaded words, missing notices."""
import csv, re, sys, json, html, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent; S = ROOT / "site"; bad = []
P = {f: f.read_text() for f in S.rglob("*.html")}
members = json.loads((S / "data/members.json").read_text()); now = sum("(former)" not in m[2] for m in members)
if not 520 <= now <= 541 or len({m[1] for m in members}) != len(members): bad.append(f"member count {now} serving, {len(members)} in all")
def ok(u):
    u = u.split("#")[0].split("?")[0]
    if not u: return True
    p = S / u.strip("/"); return (p / "index.html").exists() if u.endswith("/") else p.is_file()
links = {u for t in P.values() for u in re.findall(r'(?:href|src)="?(/[^"\s>]*)', t)}
bad += [f"dead link {u}" for u in links if not ok(u)]
staff = set()
for f in (ROOT / "data/raw/sod").glob("*_detail.csv"):
    for r in csv.reader(open(f, encoding="latin1")):
        if len(r) > 16 and r[16].startswith("11") and len(r[11].split()) > 1: staff.add(" ".join(r[11].upper().split()))
WORD = re.compile(r"\b(wasteful|wasted|stingy|overpaid|frugal|lazy|no-show|traitor|rebel|brought home|biggest spender|senile)\b", re.I)
mem = {" ".join(sorted(re.findall(r"[A-Z]+", m[0].upper()))) for m in members}
for f, t in P.items():
    t = re.sub(r'<a href="/votes/.*?</a>|<h1 class="vt">.*?</h1>|<title>.*?</title>|<a href="https://www.congress.gov.*?</a>', " ", t, flags=re.S)   # official bill titles are quoted as is
    txt = html.unescape(re.sub(r"<[^>]+>", "\n", t)); n = f.relative_to(S)
    if "Not affiliated with the U.S. House" not in txt: bad.append(f"{n}: no notice")
    if m := re.search(r"\{(?:G\.|N\b|THIS|SINCE|nth)", t): bad.append(f"{n}: unfilled text {t[m.start():m.start()+30]}")
    if any(float(x) > 100.1 for x in re.findall(r'style="width:([\d.]+)%', t)): bad.append(f"{n}: a bar is wider than its box")
    if w := WORD.search(txt): bad.append(f"{n}: word '{w.group()}'")
    if re.search(r"\b(nan|None|undefined)\b(?! *$)", txt.replace("None\n", "")): bad.append(f"{n}: empty value")
    for line in txt.split("\n"):
        k = " ".join(line.upper().split())
        if k in staff: bad.append(f"{n}: staff name shown: {k}")
for f, t in P.items():   # every member and senator page carries its own share card
    if re.match(r"(member|senator)/[^/]+/index\.html$", str(f.relative_to(S))) and 'http-equiv="refresh"' not in t:   # forwarding pages from old addresses have no card
        m = re.search(r'og:image" content="https://memberspending\.com(/cards/member/[^"]+\.jpg)"', t)
        if not m or not (S / m.group(1).lstrip("/")).is_file(): bad.append(f"{f.relative_to(S)}: no share card")
        elif (S / m.group(1).lstrip("/")).stat().st_size > 150_000: bad.append(f"{m.group(1)}: card over 150 KB")
for n in ("about", "how-we-count", "corrections"):   # trust pages: exist, no em dashes, every "How we count this" anchor is on the page
    t = P.get(S / n / "index.html")
    if t is None: bad.append(f"{n}/: missing"); continue
    if "\u2014" in t or "&mdash;" in t: bad.append(f"{n}/: em dash")
hwc = set(re.findall(r'id="([^"]+)"', P.get(S / "how-we-count/index.html", "")))
for u in {a for t in P.values() for a in re.findall(r'href="/how-we-count/#([^"]+)"', t)} - hwc: bad.append(f"no #{u} on /how-we-count/")
for f, t in P.items():   # member and senator pages carry Report a problem, with the page address in the message
    r = str(f.relative_to(S))
    if re.match(r"(member|senator)/[^/]+/index\.html$", r) and 'http-equiv="refresh"' not in t and not re.search(r'class="report" href="mailto:hello@memberspending\.com\?subject=[^"]*' + re.escape(r[:-10]), t): bad.append(f"{r}: no Report a problem link")
# data drop timers: every timer has a source date and stands next to its "Last updated" line (scripts/schedule.py)
import datetime as dt
try: SCH = {t["id"]: t for t in json.loads((S / "schedule.json").read_text())["sources"]}
except (OSError, ValueError, KeyError): SCH = None; bad.append("schedule.json missing or unreadable")
for t in (SCH or {}).values():
    try:
        if dt.date.fromisoformat(t["last_updated"]) > dt.date.today() + dt.timedelta(1): bad.append(f"timer {t['id']}: last_updated in the future")
        dt.datetime.fromisoformat(t["next_expected"])
    except (KeyError, TypeError, ValueError): bad.append(f"timer {t.get('id')}: no source date or no next date"); continue
    if not isinstance(t.get("is_fixed"), bool) or not t.get("window_text") or not t.get("label"): bad.append(f"timer {t['id']}: missing fields")
    if any(c in json.dumps(t, ensure_ascii=False) for c in "\u2014"): bad.append(f"timer {t['id']}: em dash")
for f, t in P.items():
    for m in re.finditer(r'<span class="tmr" data-cd="([^"]+)"', t):
        if SCH is not None and m.group(1) not in SCH: bad.append(f"{f.relative_to(S)}: timer {m.group(1)} has no schedule entry")
        o = max(t.rfind(x, 0, m.start()) for x in ("<li", "<p ", "<p>", "<tr"))   # the line, list item or table row the timer sits in
        tag = t[o + 1:o + 3].strip(" >"); end = t.find(f"</{tag}>", m.start())
        if o < 0 or end < 0 or not re.search(r"Last updated [A-Z][a-z]{2} \d{1,2}, 20\d\d", t[o:end]): bad.append(f"{f.relative_to(S)}: timer {m.group(1)} has no Last updated date")
up = P.get(S / "updates/index.html")
if up is None or "\u2014" in up: bad.append("updates/: missing or em dash")
if "/updates/</loc>" not in (S / "sitemap.xml").read_text(): bad.append("updates/ not in the sitemap")
if 'href="/updates/"' not in P.get(S / "index.html", ""): bad.append("no link to /updates/ on the home page")
if (nf := sum(1 for f in S.rglob("*") if f.is_file())) > 19_500: bad.append(f"{nf} files, over the 19,500 limit")
MAIL = re.compile(r"(?:mailto:)?[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.(?:com|org|net|gov|io|co)\b|mailto:", re.I)   # only our own address may appear
OURS = {"hello@memberspending.com", "mailto:hello@memberspending.com"}
for f in S.rglob("*"):
    if f.suffix in (".html", ".js", ".css", ".json", ".xml", ".txt", ".svg"):
        for m in MAIL.finditer(f.read_text(errors="ignore")):
            if m.group().lower() not in OURS: bad.append(f"{f.relative_to(S)}: email address shown: {m.group()}"); break
print(len(P), "pages,", len(links), "internal links,", len(staff), "staff names tested,", len(bad), "problems"); print("\n".join(bad[:25]))
sys.exit(bool(bad))
