#!/usr/bin/env python3
"""Slide figures P1 and P2 (16:9) from the new Calitoo export and AERONET Davos Level 1.0.

  P1_aod_by_site_day.png            observed Calitoo AOD 540 nm per site–day (mean ± sample std)
  P2_daily_normalized_by_site_day.png  Calitoo mean / daily AERONET Davos mean at 540 nm
  output/presentation_siteday_table.csv   the table P1 and P2 are drawn from (also read by P4)

Data and QC: make_region_figure_daily.compute_daily_groups (new export without duplicates, fig2 QC,
missing R² rejected, Near Bern excluded, Bern = afternoon). AERONET: Davos Level 1.0, project cloud
screening, 540 nm by log-log 500/675 nm with per-row exact wavelengths (compare_aeronet.load_aeronet).
A Davos day is a usable daily reference only with >= MIN_AER_POINTS valid points spanning
>= MIN_AER_SPAN_MIN minutes; a single point is never used (its ratio is kept in the table only).
Nothing existing is overwritten; the pipeline is not rerun.
"""
import sys

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

import make_region_ratio_figure as rr
import make_region_figure_daily as rd
import make_simple_figures as msf   # FIG, save(), base style

NAMES = {"aod": "P1_aod_by_site_day.png", "ratio": "P2_daily_normalized_by_site_day.png"}
TABLE = msf.OUT / "presentation_siteday_table.csv"
MIN_AER_POINTS, MIN_AER_SPAN_MIN = rd.MIN_AER_POINTS, rd.MIN_AER_SPAN_MIN   # central criterion
REGION_COLORS = {"Alpine": "#1f5fbf", "South": "#e08a1e", "North": "#2e9a3a"}
# colours of the coverage states (used by the Lake Varese script)
COV_COLORS = {"ok": "#2e9a3a", "one": "#e08a1e", "none": "#b0b0b0", "lost": "#d23a2a"}
DATES = ["2026-09-30", "2026-10-06", "2026-10-07", "2026-10-10", "2026-11-13", "2026-11-14",
         "2026-11-19", "2026-11-28", "2026-11-29", "2026-12-02"]
GAP = 0.7      # extra space between regions on the x axis
EXCLUDED_FROM_P1_P2 = ["St Gallen"]
STYLE = {"font.size": 17, "axes.titlesize": 22, "axes.labelsize": 18, "xtick.labelsize": 15,
         "ytick.labelsize": 15, "legend.fontsize": 15, "axes.grid": True, "grid.color": "#e5e5e5",
         "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True}


def mon(d):
    t = pd.Timestamp(d)
    return f"{t.day} {t:%b}"


def build_table():
    cal, used, g, aer = rd.compute_daily_groups()
    region_of = {s: r for r, sites in rr.REGIONS for s in sites}
    aer["date"] = aer["datetime_utc"].dt.strftime("%Y-%m-%d")
    ok = aer[aer["screened_ok"] & aer["aod_540"].notna()]

    # Davos per day (all 10 Calitoo dates, also without a Calitoo group)
    dav = []
    for d in DATES:
        a, v = aer[aer["date"] == d], ok[ok["date"] == d]
        span = (v["datetime_utc"].max() - v["datetime_utc"].min()).total_seconds() / 60 if len(v) else 0.0
        dav.append(dict(date=d, davos_raw=len(a), davos_valid=len(v), davos_span_min=span,
                        davos_window_utc=f"{v['datetime_utc'].min():%H:%M}–{v['datetime_utc'].max():%H:%M}" if len(v) else "–",
                        davos_mean_540=v["aod_540"].mean() if len(v) else np.nan))
    dav = pd.DataFrame(dav)
    dav["davos_status"] = rd.daily_reference_status(dav["davos_raw"], dav["davos_valid"], dav["davos_span_min"])

    # site–day positions: every group of the export except Near Bern (incl. groups fully rejected by QC)
    pos = (cal[cal["site"] != "Near Bern"].groupby(["site", "date"])
           .agg(n_total=("aot_540", "size"), n_r2_missing=("qc_r2_missing", "sum")).reset_index())
    stats = (used.groupby(["site", "date"])["aot_540"]
             .agg(n_valid="size", cal_mean="mean", cal_std="std").reset_index())   # std: ddof=1
    t = pos.merge(stats, on=["site", "date"], how="left").merge(dav, on="date", how="left")
    t["n_valid"] = t["n_valid"].fillna(0).astype(int)
    t["region"] = t["site"].map(region_of)
    t["ratio_diag"] = t["cal_mean"] / t["davos_mean_540"]          # any Davos value, diagnostics only
    usable = t["davos_status"] == "ok"
    t["ratio"] = np.where(usable, t["ratio_diag"], np.nan)
    t["ratio_err"] = np.where(usable, t["cal_std"] / t["davos_mean_540"], np.nan)

    def reasons(r):
        if r.n_valid == 0:
            cal_r = "Excluded: missing R²" if r.n_r2_missing == r.n_total else "Excluded by Calitoo QC"
            return cal_r, cal_r + (" and Davos reference" if r.davos_status != "ok" else "")
        if r.davos_status == "ok":
            return "", ""
        if r.davos_status == "one":
            return "", "Insufficient Davos reference: 1 point"
        return "", "No valid Davos reference"
    t[["reason_aod", "reason_ratio"]] = [reasons(r) for r in t.itertuples()]

    order = {r: i for i, (r, _) in enumerate(rr.REGIONS)}
    t = t.sort_values(["region", "date"], key=lambda s: s.map(order) if s.name == "region" else s)
    t = t.reset_index(drop=True)
    # x positions with a gap between regions
    xs, x, prev = [], 0.0, None
    for reg in t["region"]:
        if prev is not None and reg != prev:
            x += GAP
        xs.append(x); x += 1; prev = reg
    t["x"] = xs
    return t, dav


def assign_x(t):
    """x positions with a gap between regions (recomputed for the rows actually plotted)."""
    t = t.reset_index(drop=True).copy()
    xs, x, prev = [], 0.0, None
    for reg in t["region"]:
        if prev is not None and reg != prev:
            x += GAP
        xs.append(x); x += 1; prev = reg
    t["x"] = xs
    return t


def plotted(t):
    """Rows shown in P1/P2: St Gallen (19 Nov, all measurements without R²) is removed from these two
    figures; its data stay in the table and in the coverage figure."""
    return assign_x(t[~t["site"].isin(EXCLUDED_FROM_P1_P2)])


def xlabels(t):
    return [f"{r.site}\n{mon(r.date)}\nn = {r.n_valid}" for r in t.itertuples()]


def region_decor(ax, t, ytop):
    for reg, g in t.groupby("region", sort=False):
        ax.text(g["x"].mean(), ytop, reg, ha="center", va="bottom", fontsize=16, fontweight="bold",
                color=REGION_COLORS[reg])
    for a, b in zip(t["x"][:-1].values, t["x"][1:].values):
        if b - a > 1.01:   # only between regions (float-safe)
            ax.axvline((a + b) / 2, color="#cccccc", lw=1.2, ls=":", zorder=0)


def legend_regions(fig, extra=(), ncol=None, shown=None):
    """shown: sites actually plotted (legend lists only those); None = all sites of the region."""
    h = [Patch(color=REGION_COLORS[r], label=f"{r}: {', '.join(x for x in s if shown is None or x in shown)}")
         for r, s in rr.REGIONS]
    fig.legend(handles=h + list(extra), loc="lower center", ncol=ncol or len(h) + len(extra), frameon=False,
               bbox_to_anchor=(0.5, 0.0), handlelength=1.4, columnspacing=1.6)


def fig_aod(t):
    t = plotted(t)
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(16, 7))
        ymax = np.nanmax(t["cal_mean"] + t["cal_std"].fillna(0)) * 1.18
        for r in t.itertuples():
            if r.n_valid:
                ax.bar(r.x, r.cal_mean, width=0.7, color=REGION_COLORS[r.region], zorder=2)
                if r.n_valid > 1:
                    ax.errorbar(r.x, r.cal_mean, yerr=r.cal_std, fmt="none", ecolor="black", capsize=7,
                                lw=1.8, capthick=1.8, zorder=3)
            else:
                ax.text(r.x, ymax * 0.45, r.reason_aod.replace(": ", ":\n"), ha="center", va="center",
                        fontsize=13, color="#444444")
        ax.set_xticks(t["x"]); ax.set_xticklabels(xlabels(t))
        ax.set_xlim(t["x"].min() - 0.6, t["x"].max() + 0.6)
        ax.set_ylim(0, ymax)
        ax.grid(axis="x", visible=False)
        ax.set_ylabel("Mean AOD at 540 nm")
        ax.set_title("Observed AOD by site and day", pad=34)
        region_decor(ax, t, ymax * 1.005)
        legend_regions(fig, shown=set(t["site"]))
        fig.tight_layout(rect=(0, 0.06, 1, 1))
        msf.save(fig, NAMES["aod"], pdf=True)


def fig_ratio(t):
    t = plotted(t)
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(16, 7))
        ymax = np.nanmax(t["ratio"] + t["ratio_err"].fillna(0)) * 1.12
        ax.axhline(1, color="black", lw=1.5, ls="--", zorder=1)
        for r in t.itertuples():
            if np.isfinite(r.ratio):
                ax.bar(r.x, r.ratio, width=0.7, color=REGION_COLORS[r.region], zorder=2)
                ax.errorbar(r.x, r.ratio, yerr=r.ratio_err, fmt="none", ecolor="black", capsize=7,
                            lw=1.8, capthick=1.8, zorder=3)
            else:   # no ratio (Lugano 10/10: no valid point; 29/11: only 1 point): empty slot + label
                ax.text(r.x, ymax * 0.5, "No valid\nDavos\nreference", ha="center", va="center",
                        fontsize=13, color="#333333", linespacing=1.15, zorder=4)
        ax.set_xticks(t["x"]); ax.set_xticklabels(xlabels(t))
        ax.set_xlim(t["x"].min() - 0.6, t["x"].max() + 0.6)
        ax.set_ylim(0, ymax)
        ax.grid(axis="x", visible=False)
        ax.set_ylabel("AOD ratio at 540 nm\n(Calitoo / daily AERONET Davos)")
        ax.set_title("Daily-normalized AOD by site and day", pad=34)
        region_decor(ax, t, ymax * 1.005)
        legend_regions(fig, [plt.Line2D([], [], color="black", ls="--", lw=1.5, label="Daily Davos reference")],
                       shown=set(t["site"]))
        fig.tight_layout(rect=(0, 0.06, 1, 1))
        msf.save(fig, NAMES["ratio"], pdf=True)


def main():
    targets = [msf.FIG / n for n in NAMES.values()] + [(msf.FIG / n).with_suffix(".pdf") for n in NAMES.values()]
    # --replace-own: replace only this script's own outputs (P1, P2 and the table), never other files
    only = [a.split("=", 1)[1] for a in sys.argv if a.startswith("--only=")]   # e.g. --only=ratio
    if only:
        targets = [msf.FIG / NAMES[k] for k in only] + [(msf.FIG / NAMES[k]).with_suffix(".pdf") for k in only]
    if "--replace-own" not in sys.argv:
        for f in targets + [TABLE]:
            assert not f.exists(), f"{f.name} already exists: not overwritten"
    t, dav = build_table()

    # consistency checks against values verified earlier (raw / valid Davos points)
    expected = {"2026-09-30": (145, 123), "2026-10-06": (73, 58), "2026-10-07": (43, 29), "2026-10-10": (1, 0),
                "2026-11-13": (62, 37), "2026-11-14": (113, 112), "2026-11-19": (0, 0), "2026-11-28": (104, 104),
                "2026-11-29": (83, 1), "2026-12-02": (101, 98)}
    got = {r.date: (r.davos_raw, r.davos_valid) for r in dav.itertuples()}
    assert got == expected, f"Davos counts changed: {got}"
    g2e = rd.compute_daily_groups()[2]
    m = t.dropna(subset=["ratio"]).merge(g2e[["site", "date", "ratio"]], on=["site", "date"], suffixes=("", "_2e"))
    assert len(m) == 7 and np.allclose(m["ratio"], m["ratio_2e"]), "ratios differ from the shared daily groups"
    print(f"Checks: Davos counts as verified; {len(m)} ratios identical to the shared daily groups")

    cols = ["region", "site", "date", "n_total", "n_valid", "cal_mean", "cal_std", "davos_raw", "davos_valid",
            "davos_window_utc", "davos_mean_540", "ratio", "ratio_err", "ratio_diag", "reason_aod", "reason_ratio"]
    if not only:
        t[cols].to_csv(TABLE, index=False, float_format="%.5g")
        print(f"  saved {TABLE.name}")
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(t[cols].to_string(index=False, float_format=lambda v: f"{v:.4f}"))
        print(dav.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    for key, fn in [("aod", lambda: fig_aod(t)), ("ratio", lambda: fig_ratio(t))]:
        if not only or key in only:
            fn()


if __name__ == "__main__":
    main()
