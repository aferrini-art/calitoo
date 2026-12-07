#!/usr/bin/env python3
"""Figure 2, daily-normalized version: Calitoo / AERONET Davos AOD 540 nm by region.

Differences from fig2() in make_simple_figures.py (only these):
  1. each site–day mean Calitoo AOD 540 is divided by the DAILY mean of AERONET Davos at 540 nm
     (Level 1.0, project cloud screening, log-log interpolation of compare_aeronet.load_aeronet),
     no ±15 min matching;
  2. three regional bars (Alpine, South, North) instead of the site–day bars; region value = mean
     of the site–day ratios (equal weight), error bar = ±1 std of those ratios (none for one group).
Calitoo data: new export, same QC as fig2 (see make_region_ratio_figure.py; missing R² rejected),
Near Bern excluded, Bern = afternoon only. Writes only figures_simple/2e_daily_normalized_by_region.*
"""
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

import make_region_ratio_figure as rr
import make_simple_figures as msf   # style (rcParams), COLORS, FIG, save()

OUT_NAME = "2e_daily_normalized_by_region.png"

# Daily AERONET reference criterion, shared by all our normalized figures (2e, 2f, P2, Lake Varese):
# a day is a usable reference only with >= MIN_AER_POINTS valid points at 540 nm (after screening)
# spanning >= MIN_AER_SPAN_MIN minutes. A single point is never used.
MIN_AER_POINTS, MIN_AER_SPAN_MIN = 5, 60


def daily_reference_status(n_raw, n_valid, span_min):
    """Vectorised status of a daily AERONET reference:
    'none' = no raw data, 'lost' = raw data but no valid point, 'one' = a single valid point,
    'insufficient' = fewer than MIN_AER_POINTS or span < MIN_AER_SPAN_MIN, 'ok' = usable."""
    n_raw, n_valid, span_min = (np.asarray(x) for x in (n_raw, n_valid, span_min))
    return np.select([n_raw == 0, n_valid == 0, n_valid == 1,
                      (n_valid >= MIN_AER_POINTS) & (span_min >= MIN_AER_SPAN_MIN)],
                     ["none", "lost", "one", "ok"], "insufficient")


def compute_daily_groups():
    """Shared by 2e and the site–day panel figure: returns (cal, used, g, aer).
    cal = all export rows with QC flags; used = QC-ok rows without Near Bern;
    g = site–day groups with Calitoo mean/std and the Davos daily mean (Level 1.0, screened)."""
    cal = rr.apply_qc(rr.assign_sites(rr.read_export()))
    rr.check_against_pipeline(cal)

    # Calitoo site–day means (QC ok, no Near Bern)
    used = cal[cal["qc_ok"] & (cal["site"] != "Near Bern")]
    g = (used.groupby(["site", "date"]).agg(n_cal=("aot_540", "size"), cal_540=("aot_540", "mean"),
                                            cal_540_std=("aot_540", "std"))
         .reset_index())

    # AERONET Davos daily mean at 540 nm after the project cloud screening
    aer = rr.load_davos()
    aer["date"] = aer["datetime_utc"].dt.strftime("%Y-%m-%d")
    ok = aer[aer["screened_ok"] & aer["aod_540"].notna()]
    daily = (aer.groupby("date").agg(n_aer_total=("aod_540", "size")).join(
        ok.groupby("date").agg(n_aer=("aod_540", "size"), aer_540=("aod_540", "mean"),
                               aer_first=("datetime_utc", "min"), aer_last=("datetime_utc", "max")))
        .reset_index())
    g = g.merge(daily, on="date", how="left")
    g["n_aer_total"] = g["n_aer_total"].fillna(0).astype(int)
    g["n_aer"] = g["n_aer"].fillna(0).astype(int)
    g["aer_span_min"] = ((g["aer_last"] - g["aer_first"]).dt.total_seconds() / 60).fillna(0.0)
    g["davos_status"] = daily_reference_status(g["n_aer_total"], g["n_aer"], g["aer_span_min"])
    g["ratio_diag"] = g["cal_540"] / g["aer_540"]                      # any Davos value (diagnostics)
    g["ratio"] = g["ratio_diag"].where(g["davos_status"] == "ok")      # only with a usable reference
    g["status"] = g["davos_status"].map({"ok": "included", "none": "EXCLUDED: no Davos data",
                                         "lost": "EXCLUDED: no valid Davos point",
                                         "one": "EXCLUDED: Davos reference from ONE point",
                                         "insufficient": "EXCLUDED: insufficient Davos reference"})
    g["davos_window_utc"] = [f"{a:%H:%M}–{b:%H:%M}" if pd.notna(a) else "–"
                             for a, b in zip(g["aer_first"], g["aer_last"])]
    return cal, used, g, aer


def main():
    for f in (msf.FIG / OUT_NAME, (msf.FIG / OUT_NAME).with_suffix(".pdf")):
        assert not f.exists(), f"{f.name} already exists: not overwritten"
    cal, used, g, aer = compute_daily_groups()

    print("\nExcluded before grouping:")
    print(f"  Near Bern 14 Nov: {(cal['site'] == 'Near Bern').sum()} measurements (not in fig2)")
    sg = cal[cal["site"] == "St Gallen"]
    print(f"  St Gallen 19 Nov: {sg['qc_r2_missing'].sum()}/{len(sg)} measurements with missing R² -> "
          f"whole group excluded by QC (Davos 19 Nov: {int((aer['date'] == '2026-11-19').sum())} points)")
    for key, q in cal[(~cal["qc_ok"]) & ~cal["site"].isin(["Near Bern", "St Gallen"])].groupby("day_key"):
        print(f"  {key}: {len(q)} rejected by QC at {', '.join(q['datetime_utc'].dt.strftime('%H:%M:%S'))}")

    cols = ["site", "date", "n_cal", "cal_540", "n_aer_total", "n_aer", "davos_window_utc", "aer_540",
            "ratio", "status"]
    print("\nSite–day groups:")
    print(g[cols].to_string(index=False, float_format=lambda v: f"{v:.4f}"))

    inc = g[g["davos_status"] == "ok"]
    rows = []
    for region, sites in rr.REGIONS:
        r = inc[inc["site"].isin(sites)]
        rows.append(dict(region=region, mean=r["ratio"].mean(),
                         std=r["ratio"].std() if len(r) > 1 else np.nan,
                         n_groups=len(r), n_cal=int(r["n_cal"].sum()),
                         groups=", ".join(f"{s} {d[8:10]}/{d[5:7]}" for s, d in zip(r["site"], r["date"]))))
    reg = pd.DataFrame(rows)
    print("\nRegions (mean of site–day ratios, equal weight; std of the ratios):")
    print(reg.to_string(index=False, float_format=lambda v: f"{v:.3f}"))

    # labels under the bars: sites actually included and number of site–day groups
    included = {"Alpine": "Davos", "South": "Bellinzona only", "North": "Zurich and Bern"}
    for r, (region, sites) in zip(reg.itertuples(), rr.REGIONS):
        got = [s for s in sites if s in set(inc.loc[inc["site"].isin(sites), "site"])]
        assert got == {"Alpine": ["Davos"], "South": ["Bellinzona"], "North": ["Bern", "Zurich"]}[region], \
            f"{region}: included sites changed ({got}); update the labels"
    labels = [f"{r.region}\n{included[r.region]} · {r.n_groups} site–day{'s' if r.n_groups != 1 else ''}"
              for r in reg.itertuples()]

    # slide style: green bars, black error bar (only where >1 group), light grid, large fonts
    with plt.rc_context({"font.size": 18, "axes.titlesize": 22, "axes.labelsize": 19,
                         "xtick.labelsize": 17, "ytick.labelsize": 17}):
        fig, ax = plt.subplots(figsize=(14.5, 7.5))
        x = np.arange(len(reg))
        ax.bar(x, reg["mean"], color=msf.COLORS[540], width=0.6, zorder=2)
        e = reg["std"].notna().values
        ax.errorbar(x[e], reg.loc[e, "mean"], yerr=reg.loc[e, "std"], fmt="none", ecolor="black",
                    capsize=10, lw=2, capthick=2, zorder=3)
        ax.axhline(1, color="black", lw=1.5, ls="--", zorder=1)
        ax.text(0.5, 1.04, "Daily Davos reference", ha="center", va="bottom", fontsize=14,
                color="#333333")
        ax.set_xticks(x)
        ax.set_xticklabels(labels)
        ax.set_ylabel("AOD ratio at 540 nm\n(Calitoo / daily AERONET Davos)")
        top = np.nanmax((reg["mean"] + reg["std"].fillna(0)).values)
        ax.set_ylim(0, max(1.2, top * 1.1))
        ax.set_title("Regional AOD normalized to daily AERONET Davos", pad=14)
        ax.grid(axis="x", visible=False)
        fig.tight_layout()
        msf.save(fig, OUT_NAME, pdf=True)


if __name__ == "__main__":
    main()
