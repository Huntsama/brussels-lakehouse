# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib", "pandas", "pyarrow"]
# ///
"""The four README figures, each in a light and a dark version (GitHub shows the one matching the viewer's theme).

    uv run docs/readme_figures.py        -> docs/img/readme-<name>-{light,dark}.png

Reads the gold tables the weekly `export` workflow publishes as Parquet. They are downloaded into data/export/
(kept out of git) when not there yet; delete them to refresh. One story per figure:
  collector  STIB snapshots caught per hour, every day: the pipeline's own health
  lines      the least and most punctual lines over five weeks
  rush       excess wait by hour of a weekday, metro vs tram vs bus
  rhythms    city_hourly: the fleet, NO2 and grid load, three sources on one hourly clock
"""
import urllib.request
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "docs" / "img"
DATA = ROOT / "data" / "export"
URL = "https://belakehouselake.z1.web.core.windows.net/data/{}.parquet"
TZ = "Europe/Brussels"
STRIKE = pd.Timestamp("2026-10-12").date()

# Reference palette (dataviz skill), validated light + dark: ours = blue (slot 1), reference = orange (slot 2)
THEMES = {
    "light": dict(surface="#fcfcfb", text="#0b0b0b", text2="#52514e", muted="#8a8984", grid="#e6e5e0",
                  ours="#2a78d6", ref="#eb6834", base="#b9b8b2",
                  ramp=["#f3f7fd", "#cfe0f6", "#9fc2ee", "#6aa0e3", "#2a78d6", "#1d5aa8", "#123c72"]),
    "dark": dict(surface="#1a1a19", text="#f0efec", text2="#c3c2b7", muted="#8f8e88", grid="#2e2e2c",
                 ours="#3987e5", ref="#d95926", base="#5c5b57",
                 ramp=["#1f2633", "#203a5c", "#24538a", "#2c6cb6", "#3987e5", "#78acf0", "#bcd6f8"]),
}


def load(name):
    path = DATA / f"{name}.parquet"
    if not path.exists():
        DATA.mkdir(parents=True, exist_ok=True)
        print(f"downloading {URL.format(name)}")
        urllib.request.urlretrieve(URL.format(name), path)
    df = pd.read_parquet(path)
    df["hour"] = pd.to_datetime(df["hour"], utc=True).dt.tz_convert(TZ)  # exported in UTC
    return df


def style(t):
    plt.rcParams.update({
        "figure.facecolor": t["surface"], "axes.facecolor": t["surface"], "savefig.facecolor": t["surface"],
        "text.color": t["text"], "axes.labelcolor": t["text2"], "xtick.color": t["text2"], "ytick.color": t["text2"],
        "axes.edgecolor": t["grid"], "axes.grid": False, "font.size": 10.5, "font.family": "DejaVu Sans",
        "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 13, "axes.titleweight": "bold",
        "axes.titlelocation": "left", "axes.titlepad": 26,
    })


def subtitle(ax, text, t):
    ax.text(0, 1.02, text, transform=ax.transAxes, color=t["text2"], fontsize=10, va="bottom")


def save(fig, name, theme):
    IMG.mkdir(parents=True, exist_ok=True)
    fig.savefig(IMG / f"readme-{name}-{theme}.png", dpi=160, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)


def collector(s, t, theme):
    # stop_line_hourly.snapshots = distinct snapshots that saw a prediction for that stop and line in that hour;
    # the max over all stops and lines is how many snapshots the collector delivered in the hour (12 at 5 min)
    per_hour = s.groupby("hour")["snapshots"].max()
    per_hour.index = per_hour.index.tz_localize(None)
    hours = pd.date_range(per_hour.index.min().normalize(), per_hour.index.max().normalize() + pd.Timedelta(hours=4),
                          freq="h", inclusive="left")
    per_hour = per_hour.reindex(hours)  # an hour with no row at all is a missing hour, not a skipped one
    service_day = (hours - pd.Timedelta(hours=4)).date  # 00:00-03:59 belongs to the day before, like the timetable
    grid = per_hour.groupby([hours.hour, service_day]).first().unstack()
    grid = grid.loc[list(range(4, 24)) + [0, 1], grid.columns[1:]]  # 02-03h: no service; the first column is half
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("seq", t["ramp"][1:])
    cmap.set_bad(t["surface"])
    fig, ax = plt.subplots(figsize=(9, 4.1))
    im = ax.imshow(np.ma.masked_invalid(grid.values.astype(float)), aspect="auto", cmap=cmap, vmin=0, vmax=12,
                   interpolation="nearest")
    ax.set_yticks(range(0, len(grid.index), 4), [f"{h:02d}h" for h in grid.index[::4]])
    mondays = [i for i, d in enumerate(grid.columns) if d.weekday() == 0]
    ax.set_xticks(mondays, [f"{grid.columns[i]:%a %d %b}" for i in mondays])
    ax.tick_params(left=False, bottom=False)
    for sp in ax.spines.values():
        sp.set_visible(False)
    # daytime hours (06:00-22:59) of full days at the 5-minute cadence, a missing hour counted as 0
    day = per_hour[(per_hour.index >= "2026-10-12") & (per_hour.index.hour.isin(range(6, 23)))]
    full = (day.fillna(0) == 12).mean() * 100
    cols = list(grid.columns)
    box = dict(boxstyle="round,pad=0.3", fc=t["surface"], ec="none")
    first = cols.index(pd.Timestamp("2026-10-11").date())
    ax.annotate("every 15 min\nuntil 11 Oct 14:00", (first, 8), xytext=(first + 2.5, 8), color=t["text"], fontsize=9,
                va="center", bbox=box, arrowprops=dict(arrowstyle="-", color=t["muted"], lw=1))
    gap = cols.index(pd.Timestamp("2026-10-16").date())
    ax.annotate("16 Oct: nothing\nfrom 20:00 to 02:00", (gap, 18), xytext=(gap + 2.5, 15), color=t["text"], fontsize=9,
                va="center", bbox=box, arrowprops=dict(arrowstyle="-", color=t["muted"], lw=1))
    cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.015, ticks=[0, 4, 8, 12])
    cb.outline.set_visible(False)
    cb.ax.tick_params(colors=t["text2"], length=0)
    cb.set_label("snapshots / hour", color=t["text2"])
    ax.set_title(f"Since 12 Oct, {full:.0f}% of daytime hours got all 12 five-minute snapshots", pad=40)
    subtitle(ax, f"STIB waiting-time snapshots per hour that reached the gold table, by service day (columns) and hour\n"
                 f"({len(s):,} stop-line-hours, {cols[0]:%d %b} to {cols[-1]:%d %b %Y}; "
                 f"02:00-04:00 not shown: no service)", t)
    save(fig, "collector", theme)
    return full


def day_lines(s):
    # night buses (N..) run every 30-60 min and excess wait breaks on gaps that long; the page leaves them out too
    return s[~s["line_id"].str.startswith("N")]


def lines(s, t, theme):
    s = day_lines(s[s["hour"].dt.date != STRIKE])
    g = s.groupby(["line_id", "mode"])["excess_wait_min"].agg(["median", "size"]).reset_index()
    g = g[g["size"] >= 500].sort_values("median")  # at least ~500 stop-hours, so one bad hour can't top the list
    late, early = g.tail(8)[::-1], g.head(5)[::-1]
    show = pd.concat([late, early])
    y = np.r_[np.arange(len(early)), np.arange(len(late)) + len(early) + 0.9][::-1]  # late on top, a gap, then early
    over = (g["median"] > 1).sum()
    fig, ax = plt.subplots(figsize=(9, 4.4))
    colors = [t["ours"] if v > 0 else t["base"] for v in show["median"]]
    ax.barh(y, show["median"], color=colors, height=0.62)
    for yi, (_, r) in zip(y, show.iterrows()):
        v = r["median"]
        ax.text(v + (0.04 if v > 0 else -0.04), yi, f"{v:+.1f}", va="center", ha="left" if v > 0 else "right",
                color=t["text"], fontsize=9.5)
    ax.set_yticks(y, [f"line {r['line_id']}" for _, r in show.iterrows()])  # STIB tags M5/M6/T81 as bus here (likely replacement buses): show the code only
    ax.axvline(0, color=t["muted"], lw=1)
    ax.set_xlim(-2.6, 1.9)
    ax.xaxis.grid(True, color=t["grid"], lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(left=False)
    ax.spines["left"].set_visible(False)
    ax.text(1.85, y[len(late) + 2], "these lines run ahead\nof the timetable", ha="right",
            va="center", color=t["text2"], fontsize=9)
    ax.set_xlabel("Median excess wait at a stop, minutes (negative = shorter wait than the timetable)")
    ax.set_title(f"Only {over} of {len(g)} lines keep people waiting more than a minute extra")
    subtitle(ax, f"Median extra wait beyond the timetable per stop and hour, by line, "
                 f"{s['hour'].min():%d %b} to {s['hour'].max():%d %b %Y} (12 Oct strike and night buses left out)", t)
    save(fig, "lines", theme)
    return over, len(g)


def rush(s, t, theme):
    s = day_lines(s)
    w = s[(s["hour"].dt.day_of_week < 5) & (s["hour"].dt.date != STRIKE) & s["hour"].dt.hour.between(6, 23)]
    p = w.groupby([w["hour"].dt.hour, "mode"])["excess_wait_min"].mean().unstack()
    series = [("bus", t["ours"], 2.2), ("tram", t["ref"], 2.0), ("metro", t["muted"], 2.0)]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.axvspan(15, 18, color=t["grid"], alpha=0.6, lw=0)
    ax.text(16.5, 0.02, "15:00-18:00", ha="center", va="bottom", color=t["text2"], fontsize=9)
    for mode, col, lw in series:
        ax.plot(p.index, p[mode], color=col, lw=lw, marker="o", ms=3, zorder=3)
        ax.text(23.3, p[mode].iloc[-1], mode, color=col, va="center", fontsize=10, fontweight="bold")
    peaks = {m: (p[m].idxmax(), p[m].max()) for m, *_ in series if p[m].idxmax() >= 15}
    bh, bv = peaks.get("bus", (p["bus"].idxmax(), p["bus"].max()))
    ax.annotate(f"bus {bv:.2f} min at {bh:02d}:00", (bh, bv), xytext=(bh - 4.5, bv + 0.05), color=t["text"],
                fontsize=9.5, va="center", arrowprops=dict(arrowstyle="-", color=t["muted"], lw=1))
    ax.set_xlim(5.6, 24.3)
    ax.set_ylim(0, max(p.max()) + 0.15)
    ax.set_xticks(range(6, 24, 2), [f"{h:02d}h" for h in range(6, 24, 2)])
    ax.set_ylabel("Excess wait (min)")
    ax.yaxis.grid(True, color=t["grid"], lw=0.8)
    ax.set_axisbelow(True)
    ax.set_title("All three modes slip most in the evening rush, not the morning one")
    subtitle(ax, f"Average extra wait beyond the timetable per stop, line and hour, weekdays 06:00-23:00, "
                 f"{s['hour'].min():%d %b} to {s['hour'].max():%d %b %Y} (strike day left out)", t)
    save(fig, "rush", theme)
    return p


def rhythms(c, t, theme):
    w = c[(c["hour"].dt.day_of_week < 5) & (c["hour"].dt.date != STRIKE)]
    p = w.groupby(w["hour"].dt.hour)[["vehicles_avg", "no2", "load_mw"]].mean()
    p["load_mw"] /= 1000
    panels = [("vehicles_avg", "STIB vehicles in service", "{:.0f}", "STIB"),
              ("no2", "NO₂ in Brussels air, µg/m³", "{:.0f}", "IRCEL"),
              ("load_mw", "Belgian grid load, GW", "{:.1f}", "Elia")]
    fig, axes = plt.subplots(1, 3, figsize=(9, 2.9), gridspec_kw={"wspace": 0.28})
    for ax, (col, label, fmt, src) in zip(axes, panels):
        ax.plot(p.index, p[col], color=t["ours"], lw=2)
        h = p[col].idxmax()
        ax.scatter([h], [p[col].max()], color=t["ours"], s=22, zorder=3)
        ax.annotate(f"peak {h:02d}:00", (h, p[col].max()), xytext=(0, 6), textcoords="offset points",
                    ha="center", va="bottom", color=t["text"], fontsize=9)
        lo, hi = p[col].min(), p[col].max()
        ax.set_ylim(lo - 0.05 * (hi - lo), hi + 0.25 * (hi - lo))
        ax.set_xticks([0, 6, 12, 18], ["00h", "06h", "12h", "18h"])
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _, f=fmt: f.format(v)))
        ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(4))
        ax.yaxis.grid(True, color=t["grid"], lw=0.8)
        ax.set_axisbelow(True)
        ax.text(0, 1.04, label, transform=ax.transAxes, color=t["text2"], fontsize=9.5)
        ax.text(1, -0.2, src, transform=ax.transAxes, color=t["muted"], fontsize=8.5, ha="right")
    fig.suptitle("One hourly table, three sources, three different daily clocks", x=0.02, ha="left", fontsize=13,
                 fontweight="bold", y=1.17, color=t["text"])
    fig.text(0.02, 1.03, f"Gold table city_hourly: average weekday by hour, "
             f"{c['hour'].min():%d %b} to {c['hour'].max():%d %b %Y}", ha="left", fontsize=10, color=t["text2"])
    save(fig, "rhythms", theme)
    return p


if __name__ == "__main__":
    s, c = load("stop_line_hourly"), load("city_hourly")
    for theme, t in THEMES.items():
        style(t)
        full = collector(s, t, theme)
        over, n = lines(s, t, theme)
        p = rush(s, t, theme)
        r = rhythms(c, t, theme)
    print(f"{len(s):,} stop-line-hours, {len(c):,} city hours; all 12 snapshots in {full:.1f}% of daytime hours since 12 Oct")
    print(f"lines more than 1 min late: {over} of {n}")
    print("weekday excess wait by hour:\n" + p.round(2).to_string())
    print("weekday city_hourly by hour:\n" + r.round(1).to_string())
    print("\n".join(sorted(x.name for x in IMG.glob("readme-*.png"))))
