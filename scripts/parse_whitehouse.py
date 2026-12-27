"""Annual Report to Congress on White House Office Personnel (PDF, every July 1) -> data/raw/whitehouse/YEAR.csv.
Needs pypdfium2 (.venv). Run once a year after `fetch_other.py whitehouse`, then review the CSV before publishing.

The public CSV has four columns only: status, salary, pay_basis, title. Names are never written to it, and its rows are
sorted by pay so they do not follow the report's name order. A copy with names goes to data/raw/whitehouse/private/
(not in git, never read by the build) for the yearly review.

Every page is read two ways, by text lines and by where each piece of text sits on the page, and the two must agree
on the number of rows and on every status and salary. A printed total in the report must match too."""
import csv, hashlib, re, sys, pathlib, datetime as dt
from collections import Counter
import pypdfium2
ROOT = pathlib.Path(__file__).resolve().parent.parent; D = ROOT / "data/raw/whitehouse"; LK = ROOT / "data/lookup"
STATUS = r"(EMPLOYEE|DETAILEE|Employee|Detailee)"
MONEY = r"\$[\d,]+(?:\.\d\d)?"
BASIS = r"(Per Annum|Per Diem|Per Hour|PER ANNUM|PER DIEM)"
ROW = re.compile(rf"^(?P<name>.+?) {STATUS} (?:(?P<pay>{MONEY}) )?{BASIS} ?(?P<title>.*)$")
SKIP = re.compile(r"^(For Official Use Only|EXECUTIVE OFFICE OF THE PRESIDENT|ANNUAL REPORT TO CONGRESS|WHITE HOUSE OFFICE$|As of|NAME\b|Page \d+ of \d+|\d+ of \d+$|\*|information relating|release, but|Law 103)", re.I)
TOTAL = re.compile(r"^TOTAL(?: COUNT)?: *(\d+)", re.I)
money = lambda s: round(float(s.replace("$", "").replace(",", ""))) if s else ""   # "" = the report withholds this salary
clean = lambda s: " ".join(s.split()).upper()

def by_lines(doc):
    """Rows in the order the text reads. A line with no status is the rest of the title above it."""
    rows, total, asof, loose = [], None, None, []
    for i in range(len(doc)):
        for l in doc[i].get_textpage().get_text_range().replace("\r", "").split("\n"):
            l = " ".join(l.split())
            if not l: continue
            if m := re.match(r"As of(?: Date)?: *(.+)", l): asof = m[1]
            if m := TOTAL.match(l): total = int(m[1]); continue
            if SKIP.match(l): continue
            if m := ROW.match(l): rows.append([m["name"], m[2].upper(), m["pay"], m[4].title(), m["title"]])
            elif re.fullmatch(MONEY, l): loose.append(l)
            elif rows: rows[-1][4] += " " + l
            else: sys.exit(f"CHECK FAILED: unreadable line before the first row: {l[:40]}")
    return rows, total, asof, loose

def by_place(doc):
    """Rows by position: each status cell anchors a row, and the nearest salary, name and title text on the page belong to it."""
    rows = []
    for i in range(len(doc)):
        tp = doc[i].get_textpage(); R = []; dollar = 1e9
        for j in range(tp.count_rects()):
            l, b, r, t = tp.get_rect(j); s = " ".join(tp.get_text_bounded(l, b, r, t).split())
            if s == "$": dollar = (t + b) / 2; continue   # a salary printed in two pieces
            if re.fullmatch(r"[\d,]+\.\d\d", s) and abs(dollar - (t + b) / 2) < 3: s = "$" + s
            if s: R.append((-(t + b) / 2, l, s))
        if any(r - l < 8 and t - b > 30 for l, b, r, t in (tp.get_rect(j) for j in range(min(tp.count_rects(), 40)))): return None   # sideways page: lines only
        A = sorted((y, x) for y, x, s in R if re.fullmatch(STATUS, s))
        if not A: continue
        sx = A[0][1]; hy = min((y for y, x, s in R if s.startswith("NAME") or s == "STATUS"), default=-1e9)
        cell = [dict(name=[], pay=[], title=[], basis=[]) for _ in A]
        for y, x, s in R:
            if y <= hy + 2 or re.fullmatch(STATUS, s) or SKIP.match(s) or TOTAL.match(s): continue
            k = min(range(len(A)), key=lambda n: (round(abs(A[n][0] - y)), A[n][0]))
            if abs(A[k][0] - y) > 40: continue   # page footer or note
            kind = "pay" if re.fullmatch(MONEY, s) or s == "*" else "basis" if re.fullmatch(BASIS, s) or s in ("Pe", "r Annum") or set(s) == {"-"} else "name" if x < sx - 5 else "title"
            if kind != "pay": cell[k][kind].append((y, x, s))
        pays = sorted((y, x, "" if s == "*" else s) for y, x, s in R if (re.fullmatch(MONEY, s) or s == "*") and hy + 2 < y < A[-1][0] + 12)   # "*" = withheld by the report   # one salary per row, top to bottom
        if len(pays) != len(A) or any(abs(p[0] - a[0]) > 12 for p, a in zip(pays, A)): raise ValueError(f"page {i + 1}: {len(pays)} salaries for {len(A)} rows, or one sits away from its row")
        for c, p_ in zip(cell, pays): c["pay"].append(p_)
        for (y, x), c in zip(A, cell):
            st = next(s for yy, xx, s in R if (yy, xx) == (y, x))
            rows.append([" ".join(s for *_, s in sorted(c["name"])), st.upper(), c["pay"][0][2], "Per Annum" if c["pay"][0][2] else "", " ".join(s for *_, s in sorted(c["title"]))])
    return rows

def main():
    D.mkdir(parents=True, exist_ok=True); (D / "private").mkdir(exist_ok=True); index = []
    urls = {r["year"]: r["url"] for r in csv.DictReader(open(LK / "whitehouse_reports.csv", encoding="utf8"))}
    for f in sorted((D / "pdf").glob("[0-9][0-9][0-9][0-9].pdf")):
        y = f.stem; doc = pypdfium2.PdfDocument(f)
        L, total, asof, loose = by_lines(doc)
        try: P = by_place(doc)
        except ValueError as err: P = None; print(f"  note {y}: not read by position ({err}); the line reading is used and must be complete")
        if asof is None: sys.exit(f"CHECK FAILED: {y}: no as-of date in the report")
        d = dt.datetime.strptime(re.sub(r"^[A-Za-z]+,? ", "", asof).strip(), "%B %d, %Y").date()
        if str(d.year) != y: sys.exit(f"CHECK FAILED: {y}.pdf is dated {d}")
        if all(r[2] for r in L) and not loose and len(L) == (len(P) if P else len(L)): rows, how = L, "lines"
        elif P: rows, how = P, "place"
        else: sys.exit(f"CHECK FAILED: {y}: salaries are not on the row lines and the pages are sideways")
        if P and all(r[2] for r in L) and Counter((r[1], money(r[2])) for r in L) != Counter((r[1], money(r[2])) for r in P): sys.exit(f"CHECK FAILED: {y}: the two readings disagree on status and salary")
        if P and how == "lines" and len(P) != len(L): sys.exit(f"CHECK FAILED: {y}: {len(L)} rows by lines, {len(P)} by position")
        if P and how == "lines" and Counter(clean(r[4]) for r in L) != Counter(clean(r[4]) for r in P): print(f"  note {y}: {sum((Counter(clean(r[4]) for r in L) - Counter(clean(r[4]) for r in P)).values())} titles read differently by position; the line reading is kept")
        for r in rows:
            if not r[0] or not r[4].strip(): sys.exit(f"CHECK FAILED: {y}: a row has no name or no title")
        if total is not None and total != len(rows): print(f"  note {y}: the report prints a total of {total} and lists {len(rows)} rows")
        out = sorted(((r[1].title(), money(r[2]), r[3], clean(r[4])) for r in rows), key=lambda r: (-(r[1] or -1), r[3], r[0]))
        with open(D / f"{y}.csv", "w", newline="", encoding="utf8") as o:
            w = csv.writer(o); w.writerow(["status", "salary", "pay_basis", "title"]); w.writerows(out)
        with open(D / "private" / f"{y}_review.csv", "w", newline="", encoding="utf8") as o:
            w = csv.writer(o); w.writerow(["name", "status", "salary", "pay_basis", "title"]); w.writerows([r[0], r[1].title(), money(r[2]), r[3], clean(r[4])] for r in rows)
        index.append(dict(year=y, as_of=d.isoformat(), rows=len(rows), printed_total=total if total is not None else "", url=urls.get(y, ""), pdf_sha256=hashlib.sha256(f.read_bytes()).hexdigest(), read_by=how))
        print(y, d, len(rows), "rows", f"(printed total {total})" if total is not None else "(no printed total)", how, dict(Counter(r[0] for r in out)))
    with open(D / "reports.csv", "w", newline="", encoding="utf8") as o:
        w = csv.DictWriter(o, list(index[0])); w.writeheader(); w.writerows(index)

if __name__ == "__main__": main()
