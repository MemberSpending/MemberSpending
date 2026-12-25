# MemberSpending
`site/` is the finished website: plain HTML, one CSS file, one JS file. The Python scripts only prepare it (no installs needed).

    python3 scripts/fetch_sod.py 8        # newest 8 quarters from house.gov
    python3 scripts/fetch_other.py members photos senate_photos former_photos votes senate_votes bills senate_bills fec census awards agencies wikidata
    python3 scripts/parse_sod.py && python3 scripts/parse_other.py
    python3 scripts/build_site.py && python3 scripts/checks.py
    python3 -m http.server 8081 --bind 127.0.0.1 --directory site   # preview

Look and behavior: `src/style.css`, `src/app.js`. Groupings: `data/lookup/`.

When a new Congress has new district lines: put the Census block file and outlines in `data/raw/census/`, then run `.venv/bin/python scripts/new_lines.py 120` (needs `pip install shapely`).

Senate spending (twice a year): put the Report of the Secretary of the Senate PDFs in `data/raw/senate_sos/`, then run `.venv/bin/python scripts/parse_senate_sos.py` (needs `pip install pypdfium2`). The result is saved in `data/lookup/senate_spend.json`.

Photos: `build_site.py` makes small WebP copies with Pillow (`pip install pillow`) and keeps them in `data/build/thumbs/`. Pages only load the WebP copies; the JPG originals are for link previews.

Exactness: `scripts/audit.py` rereads the raw government files with separate code and compares them with the totals printed in those files and with the finished pages. Any difference exits 1 and the site is not published. Run it with `.venv/bin/python` to include the Senate PDFs. Never edit a number by hand: fix the script and rebuild.
