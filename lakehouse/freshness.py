"""Freshness monitor for the published dashboard and its lines.json data product.

    python3 -m lakehouse.freshness [base_url]

Reads what the hourly publish workflow puts online and checks two clocks:
- page built: "updated" in lines.json and in the page. Old means publishing stopped.
- newest reading: "last_snapshot" in the page (latest STIB snapshot). Old means ingestion stopped.
Older than WARN_HOURS prints a GitHub warning; older than FAIL_HOURS exits 1, so the
scheduled workflow fails and GitHub emails the repo owner. Standard library only.
"""
import datetime as dt
import json
import re
import sys
import urllib.request

BASE_URL = "https://lakehouse.jwds.me"
WARN_HOURS = 6   # the hourly schedule on GitHub has skipped up to ~11 h at a time
FAIL_HOURS = 12  # same limit publish.sh uses; STIB itself is silent ~5 h a night


def page_stamps(html):
    """(updated, last_snapshot) from the data block of the dashboard page."""
    stamps = []
    for key in ("updated", "last_snapshot"):
        m = re.search(rf'"{key}":\s*(?:"([^"]+)"|null)', html)
        if not m or not m.group(1):
            raise ValueError(f"no {key} in the page data")
        stamps.append(m.group(1))
    return tuple(stamps)


def age_hours(stamp, now):
    """Hours between a naive UTC 'YYYY-MM-DDTHH:MM' stamp and now (aware UTC)."""
    return (now - dt.datetime.fromisoformat(stamp).replace(tzinfo=dt.timezone.utc)).total_seconds() / 3600


def check(stamps, now, warn=WARN_HOURS, fail=FAIL_HOURS):
    """stamps: {label: stamp}. Returns (failures, warnings) as lists of messages."""
    failures, warnings = [], []
    for label, stamp in stamps.items():
        age = age_hours(stamp, now)
        msg = f"{label} is {age:.1f} h old ({stamp} UTC)"
        if age > fail:
            failures.append(msg)
        elif age > warn:
            warnings.append(msg)
    return failures, warnings


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "lakehouse-freshness", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode()


def main(base_url=BASE_URL, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    updated, last_snapshot = page_stamps(fetch(f"{base_url}/?nocache={int(now.timestamp())}"))
    lines = json.loads(fetch(f"{base_url}/lines.json?nocache={int(now.timestamp())}"))
    if not lines.get("lines"):
        print("::error::lines.json has no lines")
        return 1
    failures, warnings = check({"page built": updated, "lines.json built": lines["updated"],
                                "newest STIB reading": last_snapshot}, now)
    for w in warnings:
        print(f"::warning::{w}")
    for f in failures:
        print(f"::error::{f}")
    if not failures:
        print(f"fresh: page {updated}, lines.json {lines['updated']}, newest reading {last_snapshot} "
              f"({len(lines['lines'])} lines; warn > {WARN_HOURS} h, fail > {FAIL_HOURS} h)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:2]))
