#!/usr/bin/env bash
# Bring data/bronze up to date with the lake (used by the publish and export workflows).
# Older days come from the GitHub Actions cache, so normally only yesterday and today are downloaded:
# re-pulling the whole lake every hour would blow through Azure's free download allowance.
# After an outage the cache stops at an older day, so start from the newest day it holds and fill the gap.
set -euo pipefail
ACCOUNT=${LAKE_ACCOUNT:-belakehouselake}
download() {
  az storage blob download-batch -s bronze -d data/bronze --pattern "$1" \
    --account-name "$ACCOUNT" --auth-mode key --overwrite -o none --only-show-errors
}
shopt -s nullglob
days=(data/bronze/stib_waiting/date=*)  # glob results come sorted, so the last is the newest day
if [ ${#days[@]} -eq 0 ]; then
  # */*/* = real files only; the lake also lists its folders (source/, source/date=...) as empty blobs.
  mkdir -p data/bronze
  download '*/*/*'
  exit
fi
newest=${days[-1]#*date=}
day=$(date -u -d yesterday +%F)
if [[ $newest < $day ]]; then day=$newest; fi
today=$(date -u +%F)
while [[ ! $day > $today ]]; do
  download "*/date=$day/*"
  day=$(date -u -d "$day + 1 day" +%F)
done
