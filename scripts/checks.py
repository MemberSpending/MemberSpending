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
# Check this number (plan v30): every box at the top of a member or senator page has a check button, each button opens its own
# panel, every panel names a source and links somewhere, and each House office panel's line numbers really are that office's
# rows and the House's own total in the official files.
LN = {}
def line(f, n):
    if f not in LN: LN[f] = (ROOT / "data/raw/sod" / f).read_text(encoding="latin1").split("\n")
    return [x.strip() for x in next(csv.reader([LN[f][n - 1]]))] if 0 < n <= len(LN[f]) else [""]
ckn = 0
for f, t in P.items():
    r = str(f.relative_to(S))
    if not re.match(r"(member|senator)/[^/]+/index\.html$", r) or 'http-equiv="refresh"' in t or 'class="six"' not in t: continue
    six = re.search(r'<div class="six">(.*?)</div></div>', t, re.S)
    boxes = re.findall(r"<div(?: class=\w+)?><span>(.*?)</span><b>(.*?)</b>.*?</div>", six.group(0) if six else "")
    btn = re.findall(r'class="chk" popovertarget="([^"]+)"', t); pan = {m[1]: m[2] for m in re.finditer(r'<div class="ckp" id="([^"]+)" popover(.*?)(?=<div class="ckp"|</section>)', t, re.S)}
    for span, val in boxes:
        if val != "n/a" and not re.search(rf"<span>{re.escape(span)}</span><b>{re.escape(val)}</b><small>.*?</small>(?:<button[^>]*class=\"add\"[^>]*>\+</button>)?<button type=\"button\" class=\"chk\"", t, re.S): bad.append(f"{r}: box {span} has no Check this number button")
    for i in btn:
        p_ = pan.get(i, ""); ckn += 1
        if not p_: bad.append(f"{r}: check button {i} opens nothing"); continue
        if "<dt>Source</dt>" not in p_ or "ckgo" not in p_ and "/how-we-count/#" not in p_: bad.append(f"{r}: panel {i} has no source or no link")
        if m := re.search(r'data-q="(\d{4}q\d)" data-lines="(\d+)-(\d+)"(?: data-sum="(\d+):([\d.-]+)" data-org="([^"]+)")?', p_):
            q, a, b, sl, sa, org = m.groups()
            o_ = html.unescape(org or ""); so = line(f"{q}_summary.csv", int(sl)) if sl else []
            if sl and (so[0] != o_ or len(so) < 3 or so[2] != "OFFICIAL EXPENSES OF MEMBERS TOTALS:"): bad.append(f"{r}: summary line {sl} is not the {o_} office total")
            elif sl and abs(float(so[-1] or 0) - float(sa)) > .005: bad.append(f"{r}: summary line {sl} total is not {sa}")
            if org and not all(re.fullmatch(r"\d{4} " + re.escape(o_[5:]), line(f"{q}_detail.csv", int(n_))[0]) for n_ in (a, b)): bad.append(f"{r}: detail lines {a}-{b} are not this office")
if ckn < 3000: bad.append(f"only {ckn} Check this number buttons")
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
# campaign money (plan v30): the lists exist and are in the sitemap, every page says what the money is and where it is from, and no person is named as a giver
import io, zipfile
SM = (S / "sitemap.xml").read_text(); CMP = {str(f.relative_to(S))[:-10]: t for f, t in P.items() if str(f.relative_to(S)).startswith("campaign-money/")}
for n in ["campaign-money/"] + [f"campaign-money/{px}{k}/" for px in ("", "senate-") for k in ("raised", "cash", "pac-share", "small-donor-share", "own-money")]:
    if n not in CMP: bad.append(f"{n}: missing")
CWORD = re.compile(r"\b(bought|owned by|puppet|bankrolled|in the pocket|war chest|influence|donors? names?:)\b", re.I)
for n, t in CMP.items():
    txt = html.unescape(re.sub(r"<[^>]+>", " ", t))
    if f"/{n}</loc>" not in SM: bad.append(f"{n}: not in the sitemap")
    if not re.search(r"private (funds|campaign money), not taxpayer money", txt): bad.append(f"{n}: does not say private funds, not taxpayer money")
    if not re.search(r'<p class="src">[^<]*Source: Federal Election Commission[^<]*20\d\d–20\d\d election cycle', t): bad.append(f"{n}: no FEC source line with its period")
    if 'data-cd="fec"' not in t or "Last updated" not in txt: bad.append(f"{n}: no campaign filing timer or Last updated date")
    if w := CWORD.search(txt): bad.append(f"{n}: word '{w.group()}'")
    if "fec.gov/data/committee" in t or "Top PACs" in t: bad.append(f"{n}: a list page names givers")
for o in ("raised", "senate-raised"):
    if f"/campaign-money/{o}/" not in (S / "rankings" / o / "index.html").read_text(): bad.append(f"rankings/{o}/ does not forward to /campaign-money/{o}/")
FEC_RAW = ROOT / "data/raw/fec"
for f in FEC_RAW.glob("*"):   # files that list individual donors must never be downloaded
    if re.match(r"(indiv|itcont|oth|itoth|by_date)", f.name, re.I): bad.append(f"data/raw/fec/{f.name}: an individual contributions file is in the data folder")
PACS = {}
for f in FEC_RAW.glob("cm*.zip"):
    z = zipfile.ZipFile(f)
    for l in io.TextIOWrapper(z.open(z.namelist()[0]), "latin1"):
        r = l.split("|")
        if r[9] in ("N", "Q", "V", "W", "O"): PACS[r[0]] = " ".join(r[1].upper().split())   # committee types that are PACs; never a person or a candidate's own committee
for b, v in json.loads((ROOT / "data/build/fec.json").read_text()).items():
    if extra := set(v) - {"id", "raised", "spent", "cash", "ind", "pac", "party", "self", "debt", "through", "pacs", "item", "unitem", "past"}: bad.append(f"fec.json {b}: unexpected fields {sorted(extra)}")
ncamp = 0
for f, t in P.items():
    r = str(f.relative_to(S))
    if not re.match(r"(member|senator)/[^/]+/index\.html$", r) or 'id="campaign"' not in t: continue
    ncamp += 1; c = t[t.index('id="campaign"'):]; c = c[:c.index("</section>")]; txt = html.unescape(re.sub(r"<[^>]+>", " ", c))
    if "Campaign money (private funds, not taxpayer money)" not in txt: bad.append(f"{r}: campaign tab has no private funds label")
    if not re.search(r"Source: Federal Election Commission bulk data, file date [A-Z][a-z]{2} \d{1,2}, 20\d\d, last report covers through [A-Z][a-z]{2} \d{1,2}, 20\d\d\. Individual donors are never listed\.", txt): bad.append(f"{r}: campaign tab has no source line with file date and coverage date")
    if not re.search(r'href="https://www\.fec\.gov/data/candidate/[HS]\d[A-Z]{2}\d{5}/"', c): bad.append(f"{r}: campaign tab has no fec.gov link")
    if w := CWORD.search(re.sub(r"<table.*?</table>", " ", c, flags=re.S)): bad.append(f"{r}: campaign tab word '{w.group()}'")
    for tb in re.findall(r"<table.*?</table>", c, re.S):   # the only names in the tab are PAC committees from the FEC committee file
        for row in re.findall(r"<tr><td>(.*?)</td>", tb, re.S):
            m = re.fullmatch(r'<a href="https://www\.fec\.gov/data/committee/(C\d{8})/">(.*?)</a>', row)
            if not m or PACS.get(m.group(1)) != " ".join(html.unescape(m.group(2)).upper().split()): bad.append(f"{r}: campaign tab names something that is not a PAC in the FEC committee file: {row[:60]}"); break
if ncamp < 500: bad.append(f"only {ncamp} member pages have a campaign tab")
# White House pay (plan v30): the page exists and is in the sitemap, every card names the report and its as-of date, the timer has its date,
# and no person from the report is named: the public files have no name column, and only titles from those files are shown
WHD = ROOT / "data/raw/whitehouse"; wh = P.get(S / "white-house/index.html")
if wh is None: bad.append("white-house/: missing")
else:
    wt = html.unescape(re.sub(r"<[^>]+>", " ", wh)); wm = wh[wh.index("<main"):wh.index("</main>")]
    if "/white-house/</loc>" not in SM: bad.append("white-house/: not in the sitemap")
    if 'href="/white-house/"' not in P.get(S / "index.html", ""): bad.append("no link to /white-house/ on the home page")
    if "not affiliated with the White House" not in wt and "Not affiliated with the White House" not in wt: bad.append("white-house/: no 'not affiliated with the White House' line")
    if "3 U.S.C. 102" not in wt or "$400,000" not in wt: bad.append("white-house/: the president's salary or its law is missing")
    for sec in re.findall(r'<section class="card"[^>]*>.*?</section>', wm, re.S):
        h = re.sub(r"<[^>]+>", "", re.search(r"<h2>(.*?)</h2>", sec, re.S)[1])
        if h != "What this page is" and not re.search(r'<p class="src">Source: (?:Annual Report to Congress on White House Office Personnel, (?:as of [A-Z][a-z]+ \d{1,2}, 20\d\d|one report for each year)|United States Code, title 3, section 102)', sec): bad.append(f"white-house/: '{h}' has no source line with its date")
    if 'data-cd="white-house"' not in wh: bad.append("white-house/: no White House report timer")
    if w := re.search(r"\b(bloated|cronies|crony|overpaid|lavish|perk|taxpayers? foot)\b", wt, re.I): bad.append(f"white-house/: word '{w.group()}'")
    wtitles = set()
    for f in sorted(WHD.glob("[0-9][0-9][0-9][0-9].csv")):
        R_ = list(csv.reader(open(f, encoding="utf8")))
        if R_[0] != ["status", "salary", "pay_basis", "title"]: bad.append(f"data/raw/whitehouse/{f.name}: columns are {R_[0]}; a name column must never be in this file")
        wtitles |= {" ".join(r[3].upper().split()) for r in R_[1:]}
    tb = re.search(r'id="titles".*?<tbody>(.*?)</tbody>', wm, re.S)
    for c in re.findall(r"<tr><td>(.*?)</td>", tb[1] if tb else "", re.S):
        if " ".join(html.unescape(c).upper().split()) not in wtitles: bad.append(f"white-house/: the titles table shows something that is not a title in the report file: {c[:50]}")
    if not tb: bad.append("white-house/: no titles table")
    for f in (WHD / "private").glob("*_review.csv"):   # on the Mac that parsed the PDFs: the names themselves, in both orders, must be nowhere on the site
        for r in csv.DictReader(open(f, encoding="utf8")):
            last, _, first = r["name"].partition(","); k1 = " ".join(r["name"].upper().split()); k2 = " ".join((first.split() or [""])[0:1] + last.split()).upper()
            if len(k1) > 8 and (k1 in wt.upper() or (len(k2) > 8 and re.search(rf"\b{re.escape(k2)}\b", wt.upper()))): bad.append(f"white-house/: a person from the {f.name[:4]} report is named"); break
for f in WHD.glob("*"):
    if f.is_file() and f.suffix == ".csv" and "name" in open(f, encoding="utf8").readline().lower().split(","): bad.append(f"data/raw/whitehouse/{f.name}: has a name column")
# privately paid trips (plan v30): pages exist and are in the sitemap, each says what the money is, where the numbers are from and their period, and no staff member is named
import xml.etree.ElementTree as ET
TRP = {str(f.relative_to(S))[:-10]: t for f, t in P.items() if str(f.relative_to(S)).startswith("trips/")}
TSRC = re.compile(r"Source: Office of the Clerk, U\.S\. House, Gift Travel Filings, yearly files 20\d\d to 20\d\d, file date [A-Z][a-z]{2} \d{1,2}, 20\d\d\.")
TWORD = re.compile(r"\b(junkets?|vacations?|freebies?|perks?|lavish|luxury|luxurious|getaways?|boondoggle)\b", re.I)
def trip_part(n, t, txt):
    if "private money, not taxpayer money" not in txt: bad.append(f"{n}: trips do not say private money, not taxpayer money")
    if "A sponsored trip is allowed under House rules and does not mean wrongdoing." not in txt: bad.append(f"{n}: trips have no context line")
    if not TSRC.search(txt): bad.append(f"{n}: trips have no source line with its period and file date")
    if 'data-cd="trips"' not in t or "Last updated" not in txt: bad.append(f"{n}: trips have no timer or Last updated date")
    if w := TWORD.search(txt): bad.append(f"{n}: trips word '{w.group()}'")
    if "/gtimages/ST/" in t: bad.append(f"{n}: links a staff travel form")
for n in ("trips/", "trips/members/", "trips/sponsors/"):
    if n not in TRP: bad.append(f"{n}: missing")
if sum(n.startswith("trips/sponsor/") for n in TRP) < 50: bad.append("fewer than 50 trip sponsor pages")
TTXT = {}
for n, t in TRP.items():
    TTXT[n] = txt = html.unescape(re.sub(r"<[^>]+>", " ", t)); trip_part(n, t, txt)
    if f"/{n}</loc>" not in SM: bad.append(f"{n}: not in the sitemap")
ntrip = 0
for f, t in P.items():
    r = str(f.relative_to(S))
    if re.match(r"senator/[^/]+/index\.html$", r) and 'id="trips"' in t: bad.append(f"{r}: a senator page has House trips")
    if not re.match(r"member/[^/]+/index\.html$", r) or 'id="trips"' not in t: continue
    ntrip += 1; c = t[t.index('id="trips"'):]; c = c[:c.index("</section>")]; TTXT[r] = txt = html.unescape(re.sub(r"<[^>]+>", " ", c)); trip_part(r, c, txt)
if ntrip < 400: bad.append(f"only {ntrip} House member pages have a trips section")
TJ = ROOT / "data/build/trips.json"
if TJ.exists():
    for t in json.loads(TJ.read_text())["trips"]:
        if set(t) - {"b", "t", "d0", "d1", "y", "dest", "sp", "sk", "docs"} or (t["t"] == "s" and "docs" in t): bad.append("trips.json: a trip carries a field that could name a traveler"); break
tk = lambda s: re.findall(r"[a-z]+", s.lower())
tstaff = set(); mnames = {" ".join(tk(m[0])) for m in members}
for f in (ROOT / "data/raw/trips").glob("*Travel.zip"):   # everyone who filed for an office whose member has a different last name is staff
    z = zipfile.ZipFile(f)
    for el in ET.fromstring(z.read(f.name.replace(".zip", ".xml"))):
        fl, mb = tk(el.findtext("FilerName") or ""), tk((el.findtext("MemberName") or "").split(",")[0])
        if len(fl) >= 2 and mb and not set(fl) & set(mb) and " ".join(fl) not in mnames: tstaff.add(" ".join(fl))
if TRP and len(tstaff) < 1000: bad.append(f"only {len(tstaff)} trip filers to test against; is data/raw/trips complete?")
mlast = {w for m in members for w in tk(m[0])}
for n, txt in TTXT.items():
    words = " " + " ".join(tk(txt)) + " "
    hit = next((s_ for s_ in tstaff if f" {s_} " in words and not set(s_.split()) <= mlast), None)
    if hit: bad.append(f"{n}: a staff traveler's name is shown")
if (nf := sum(1 for f in S.rglob("*") if f.is_file())) > 19_500: bad.append(f"{nf} files, over the 19,500 limit")
MAIL = re.compile(r"(?:mailto:)?[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.(?:com|org|net|gov|io|co)\b|mailto:", re.I)   # only our own address may appear
OURS = {"hello@memberspending.com", "mailto:hello@memberspending.com"}
for f in S.rglob("*"):
    if f.suffix in (".html", ".js", ".css", ".json", ".xml", ".txt", ".svg"):
        for m in MAIL.finditer(f.read_text(errors="ignore")):
            if m.group().lower() not in OURS: bad.append(f"{f.relative_to(S)}: email address shown: {m.group()}"); break
print(len(P), "pages,", len(links), "internal links,", len(staff), "staff names tested,", len(bad), "problems"); print("\n".join(bad[:25]))
sys.exit(bool(bad))
