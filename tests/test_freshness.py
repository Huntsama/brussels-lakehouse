import datetime as dt
import json

import pytest

from lakehouse import freshness

NOW = dt.datetime(2026, 11, 15, 12, 0, tzinfo=dt.timezone.utc)


def test_page_stamps_reads_the_data_block():
    html = '<script>const D={"city":[],"updated":"2026-11-15T11:07","last_snapshot":"2026-11-15T11:05"};</script>'
    assert freshness.page_stamps(html) == ("2026-11-15T11:07", "2026-11-15T11:05")


def test_page_without_data_is_an_error():
    with pytest.raises(ValueError):
        freshness.page_stamps('{"updated":"2026-11-15T11:07","last_snapshot":null}')


def test_thresholds():
    failures, warnings = freshness.check(
        {"fresh": "2026-11-15T11:00", "late": "2026-11-15T04:00", "stale": "2026-11-14T23:00"}, NOW)
    assert warnings == ["late is 8.0 h old (2026-11-15T04:00 UTC)"]
    assert failures == ["stale is 13.0 h old (2026-11-14T23:00 UTC)"]


def test_main_fails_on_stale_site(monkeypatch):
    pages = {
        "/": '{"updated":"2026-11-14T20:00","last_snapshot":"2026-11-14T19:55"}',
        "/lines.json": json.dumps({"updated": "2026-11-14T20:00", "lines": {"71": {}}}),
    }
    monkeypatch.setattr(freshness, "fetch", lambda url: pages[url.split("example.org")[1].split("?")[0]])
    assert freshness.main("https://example.org", NOW) == 1
    assert freshness.main("https://example.org", NOW - dt.timedelta(hours=10)) == 0
