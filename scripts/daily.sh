#!/bin/bash
# Once a day: get new data, rebuild, check, and publish only if something changed.
# Runs on GitHub (.github/workflows/update.yml, about 7 a.m. Central) and, as a backup, on the owner's Mac (launchd, 9:30 a.m.),
# which skips the day when GitHub already finished it.
# Any refusal (403), failed download or failed check stops it, and the site that is online stays as it is.
set -euo pipefail
CI=${GITHUB_ACTIONS:-}; R=MemberSpending/MemberSpending
if [ -z "$CI" ]; then export PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8; fi
cd "$(dirname "$0")/.."; if [ -z "$CI" ]; then LOG=~/Library/Logs/memberspending.log; exec >> "$LOG" 2>&1; fi
STEP=start; say(){ if [ -n "$CI" ]; then echo "::warning::$1"; echo "$1" >> data/notice.txt; else osascript -e "display notification \"$1\" with title \"MemberSpending\"" || true; fi; }
LOCK=/tmp/memberspending.daily.lock
if ! mkdir "$LOCK" 2>/dev/null; then
  if kill -0 "$(cat "$LOCK/pid" 2>/dev/null || echo 0)" 2>/dev/null; then echo "$(date '+%F %T') already running"; exit 0; fi
fi
echo $$ > "$LOCK/pid"
trap 'c=$?; rm -f "$LOCK/pid"; rmdir "$LOCK" 2>/dev/null || true; if [ $c -ne 0 ]; then echo "$(date "+%F %T") STOPPED at: $STEP"; say "Update stopped at: $STEP. The live site was not changed."; fi' EXIT
[ -n "$CI" ] || caffeinate -i -w $$ &   # keep the Mac awake until this run ends
# The newest run record (GitHub's or the Mac's) is kept on the "live" release, so both compare new data against the same last run
gh release download live -R $R -p last_checked.json -O data/last_checked.json --clobber 2>/dev/null || echo "no run record on the release yet"
if [ "${1:-}" = "" ] && python3 scripts/last_checked.py done-today; then echo "$(date '+%F %T') already updated today, nothing to do"; exit 0; fi
echo; echo "$(date '+%F %T') daily update"" ${1:-}"
STEP="downloading votes, bills and members"; python3 scripts/fetch_other.py members; python3 scripts/congress.py   # the member list decides which Congress the site is on, so it comes first
python3 scripts/fetch_other.py photos senate_photos former_photos votes senate_votes bills senate_bills
D=$(date +%u); M=$(date +%m-%d); FULL=no
if [ ! -f data/raw/wikidata.json ] || [ ! -f data/raw/agencies.json ] || [ ! -d data/raw/fec ] || [ ! -d data/raw/trips ]; then FULL=yes; fi   # a fresh machine (or an emptied GitHub cache) gets everything
[ -f data/raw/census/cd119_zcta.txt ] || python3 scripts/fetch_other.py census
if [ "$D" = 1 ] || [ "${1:-}" = full ]; then FULL=yes; fi
if [ $FULL = yes ]; then STEP="downloading campaign money and awards"; python3 scripts/fetch_other.py fec awards agencies wikidata; fi
if [ $FULL = yes ]; then STEP="downloading privately paid trips"; python3 scripts/trips.py fetch; fi   # the Clerk's yearly Gift Travel files, every Monday
if [ $FULL = no ] && python3 scripts/schedule.py fec-due; then STEP="downloading campaign money"; python3 scripts/fetch_other.py fec; fi   # every day for 5 days after an FEC filing deadline
SOD=no; case "$M" in 02-01|02-15|05-01|05-15|08-01|08-15|11-01|11-15) SOD=yes;; esac
if [ $SOD = yes ] || python3 scripts/schedule.py sod-due; then STEP="downloading House spending"; python3 scripts/fetch_sod.py 8; fi   # also every day while a report is due or late
if python3 scripts/schedule.py wh-due; then   # from July 1: look for the new White House staff report. It is only saved for review, never parsed or published by this run
  if WH=$(python3 scripts/fetch_other.py whitehouse_new 2>&1); then echo "$WH"; case "$WH" in *"NEW WHITE HOUSE REPORT"*) say "The new White House salary report is downloaded. It needs a review before it goes on the site.";; esac
  else echo "$WH"; say "The White House report check did not work today. Nothing else was affected."; fi
fi
STEP="reading the data"; python3 scripts/parse_sod.py; python3 scripts/parse_other.py; if [ -d data/raw/trips ]; then python3 scripts/trips.py; fi
NEW=$(python3 scripts/last_checked.py); echo "$NEW"
if [ "$NEW" = "new data: True" ] || [ $FULL = yes ] || [ "${1:-}" = test ] || [ "${1:-}" = dry ]; then STEP="checking and publishing"; DRY=$([ "${1:-}" = dry ] && echo 1 || true) ./scripts/publish.sh; else echo "nothing new, site left as it is"; fi
if [ "${1:-}" = dry ]; then echo "$(date '+%F %T') dry run done, nothing uploaded"; exit 0; fi
STEP="telling the GitHub watchdog"; gh release upload live data/last_checked.json -R $R --clobber || echo "watchdog upload failed (the site is not affected)"   # heartbeat.yml checks this file every day
echo "$(date '+%F %T') done"
