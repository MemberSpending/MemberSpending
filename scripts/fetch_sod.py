"""Download the newest quarters of the House Statement of Disbursements.
Reads the real links from house.gov (never guesses URLs), honest User-Agent, stops on 403."""
import re, sys, html, json, datetime, subprocess, urllib.request, urllib.parse, urllib.error, pathlib
UA = "MemberSpending.com data build"
BASE = "https://www.house.gov/the-house-explained/open-government/statement-of-disbursements"
OUT = pathlib.Path(__file__).resolve().parent.parent / "data/raw/sod"
KEEP = int(sys.argv[1]) if len(sys.argv) > 1 else 8

def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=300) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code} for {url} - stopping")

def quarter(name):
    n = name.upper()
    y = re.search(r"20\d\d", n.rsplit("/", 1)[-1]).group()
    q = next(i for i, m in enumerate(("JAN", "APR", "JUL", "OCT"), 1) if m in n.rsplit("/", 1)[-1])
    return f"{y}q{q}"

found = {}
for page in (BASE, BASE + "/archive"):
    for href in re.findall(r'href="([^"]+\.csv)"', get(page).decode("utf8", "replace")):
        href = html.unescape(href)
        kind = "detail" if "DETAIL" in href.upper() else "summary"
        try:
            found.setdefault((quarter(urllib.parse.unquote(href)), kind), urllib.parse.urljoin(BASE, href))
        except (AttributeError, StopIteration):
            pass
OUT.mkdir(parents=True, exist_ok=True)
# sources.json: the official address of every file and the day we downloaded it (shown by "Check this number").
SRC = OUT / "sources.json"; src = json.loads(SRC.read_text()) if SRC.exists() else {}
def first_day(f):   # a file saved before sources.json existed: the day it was first committed, else today
    r = subprocess.run(["git", "log", "--diff-filter=A", "--format=%cs", "--", str(f)], cwd=OUT, capture_output=True, text=True).stdout.split()
    return r[-1] if r else datetime.date.today().isoformat()
for q in sorted({k[0] for k in found}, reverse=True)[:KEEP]:
    for kind in ("detail", "summary"):
        f = OUT / f"{q}_{kind}.csv"
        if not f.exists():
            f.write_bytes(get(found[q, kind])); src[f.name] = {"url": found[q, kind], "pulled": datetime.date.today().isoformat()}
        src.setdefault(f.name, {"url": found[q, kind], "pulled": first_day(f)})
        print(f.name, f.stat().st_size, flush=True)
SRC.write_text(json.dumps(src, indent=1, sort_keys=True) + "\n")
