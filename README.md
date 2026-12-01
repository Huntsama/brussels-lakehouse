# Brussels open-data lakehouse

[![ci](https://github.com/Huntsama/brussels-lakehouse/actions/workflows/ci.yml/badge.svg)](https://github.com/Huntsama/brussels-lakehouse/actions/workflows/ci.yml)
[![publish](https://github.com/Huntsama/brussels-lakehouse/actions/workflows/publish.yml/badge.svg)](https://github.com/Huntsama/brussels-lakehouse/actions/workflows/publish.yml)
[![freshness](https://github.com/Huntsama/brussels-lakehouse/actions/workflows/freshness.yml/badge.svg)](https://github.com/Huntsama/brussels-lakehouse/actions/workflows/freshness.yml)

A small data platform on Azure for Brussels open data. Every 5 minutes it snapshots STIB's live waiting times and
vehicles, every 15 minutes air quality (IRCEL) and Belgian grid load (Elia), and dbt turns the raw JSON into hourly
gold tables: **Excess Wait Time** per stop, line and hour (how much longer people wait than the timetable promises),
and one city-wide row per hour. A public dashboard is rebuilt from them every hour.

**Live:** https://lakehouse.jwds.me · open Parquet, refreshed weekly: [stop_line_hourly](https://belakehouselake.z1.web.core.windows.net/data/stop_line_hourly.parquet), [city_hourly](https://belakehouselake.z1.web.core.windows.net/data/city_hourly.parquet)

## The collector keeps up

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/readme-collector-dark.png">
  <img alt="Snapshots per hour by day and hour: 4 per hour until 11 October, then 12 per hour almost everywhere, with one gap on the evening of 16 October" src="docs/img/readme-collector-light.png">
</picture>

STIB publishes no history, so every delay figure depends on snapshots this pipeline took. Since the switch to a
5-minute timer on 11 Oct, 96% of daytime hours carry all 12 snapshots; the only hours with none at all are the
evening of 16 Oct.
1,729,314 stop-line-hours reached the gold table between 10 Oct and 15 Nov 2026.

## What the data shows

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/readme-lines-dark.png">
  <img alt="Median excess wait by line: lines M6 +1.4 min, T81 +1.2, 69 +1.0 are the only lines over a minute; lines 72, 78 and 76 run early" src="docs/img/readme-lines-light.png">
</picture>

Outside the 12 Oct strike, STIB mostly keeps its promise: only 3 of 77 lines make people wait more than a minute
extra at a typical stop (lines M6 +1.4 min, T81 +1.2, 69 +1.0; STIB's feed records M5, M6 and T81 as buses here,
likely replacement services). On lines 72, 78 and 76 people wait less than the timetable implies. Night buses are
left out, as on the dashboard: they run every 30-60 min, and excess wait breaks on gaps that long.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/readme-rush-dark.png">
  <img alt="Excess wait by hour of a weekday for bus, tram and metro: all three peak between 15:00 and 18:00, bus highest at 0.84 min at 17:00" src="docs/img/readme-rush-light.png">
</picture>

On weekdays the morning rush barely shows; the evening one does. Bus peaks at +0.84 min at 17:00, metro at +0.76 at
16:00, tram at +0.70 at 17:00, and all three fall back after 19:00.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/readme-rhythms-dark.png">
  <img alt="Average weekday by hour from city_hourly: STIB vehicles peak at 17:00, NO2 at 19:00 with a second peak at 09:00, grid load at 11:00" src="docs/img/readme-rhythms-light.png">
</picture>

`city_hourly` joins three unrelated sources on one clock. The fleet peaks at 17:00 (856 vehicles on average), NO₂ has two
peaks, 09:00 and 19:00 (28 µg/m³), and Belgian demand peaks late morning (11.6 GW at 11:00).

## How it works

```mermaid
flowchart LR
  A[STIB / IRCEL / Elia APIs] -->|STIB every 5 min,<br/>air + grid every 15| F[Azure Function<br/>timer trigger]
  F -->|managed identity| B[(ADLS Gen2<br/>bronze: raw JSON)]
  B --> S[dbt silver<br/>clean, dedupe, typed]
  S --> G[dbt gold<br/>stop_line_hourly<br/>city_hourly]
  G --> P[report.py<br/>page + lines.json]
  P --> W[lakehouse.jwds.me<br/>+ Brussels Live map]
  K[keeper workflow] -->|triggers every hour| U[publish workflow]
  U -.->|runs dbt + report| S
  M[freshness workflow<br/>every 2 h] -.->|checks| W
  G --> E[export workflow<br/>weekly]
  E -->|Parquet| X["static site /data/<br/>read by brussels-transit-ml"]
```

Python, DuckDB, dbt (27 data tests), Terraform, GitHub Actions. The publish job refuses to upload a page whose newest
reading is more than 12 hours old, and the freshness monitor fails (and GitHub emails) when the live page goes stale.

```bash
uv sync --group dev
uv run python -m lakehouse.ingest                                  # one snapshot into data/bronze
uv run dbt build --project-dir transform --profiles-dir transform && uv run pytest -q
uv run python -m lakehouse.report                                  # dashboard -> site/index.html
uv run docs/readme_figures.py                                      # these figures (downloads the Parquet)
```

## Status and limits

Collecting since 10 Oct 2026. Next: a written-up correlation study and a Power BI / Fabric report; the ML lives in
[brussels-transit-ml](https://github.com/Huntsama/brussels-transit-ml). Actual wait comes from STIB's own arrival
predictions, not measured arrivals. Live stop IDs drop the platform letter GTFS uses (5088 vs 5088F), so both
are matched on the bare number; about 2% of live stops still have no GTFS match and are left out.

## More

- [docs/DETAILS.md](docs/DETAILS.md): the full write-up (sources, gold tables, monitoring, the 12 Oct strike and
  first-week analysis, dashboard screenshots, Azure deploy, all limits, status checklist). Field notes: [notes/](notes/).
- Sister project: [Brussels Live](https://live.jwds.me) ([code](https://github.com/Huntsama/brussels-live)), every
  STIB vehicle on a map, using this lakehouse's `lines.json`.
