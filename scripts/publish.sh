#!/bin/bash
# Build, check and put the site online. Any failed check stops it and the old site stays up.
set -euo pipefail
cd "$(dirname "$0")/.."; R=MemberSpending/MemberSpending; T=$(mktemp -d)
GTM_ID=GTM-NZ9Z5N9H python3 scripts/build_site.py
python3 scripts/checks.py
.venv/bin/python scripts/audit.py > "$T/audit.txt" || { tail -20 "$T/audit.txt"; exit 1; }
if [ -n "${DRY:-}" ]; then echo "dry run: built and checked, not published"; exit 0; fi
COPYFILE_DISABLE=1 tar -C site --exclude .DS_Store -czf "$T/site.tar.gz" .
gh release upload live "$T/site.tar.gz" -R $R --clobber
gh release edit live -R $R --notes "$(grep -o 'Version [^<]*' site/index.html)" > /dev/null
gh workflow run publish.yml -R $R
echo "Sent. It is online in about a minute."
