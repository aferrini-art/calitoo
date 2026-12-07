#!/usr/bin/env python3
"""P4: observed Calitoo AOD at 540 nm versus measurement altitude (descriptive, slide 16:9).

Same valid measurements, means and sample standard deviations as P1 (make_presentation_siteday):
new export without duplicates, fig2 QC, missing R² rejected, Near Bern and St Gallen excluded,
Bern = afternoon. One point per site–day, vertical error bar = ±1 sample std; no normalization,
no connecting lines, no regression.
Altitude: no documented altitude of the actual observation spots exists in the project (only nominal
town altitudes in plot_calitoo.SITES), so the median of the valid GPS altitudes of the QC-valid
measurements of each site–day is used (missing '0000M' and implausible values excluded).
Barometric altitude from the Calitoo pressure is reported only as a cross-check.
Writes figures_simple/P4_aod_vs_altitude.png (+ .pdf) and output/P4_aod_vs_altitude_table.csv.
"""
import sys

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

import make_presentation_siteday as ps
import make_region_figure_daily as rd
import make_simple_figures as msf

OUT_NAME = "P4_aod_vs_altitude.png"
TABLE = msf.OUT / "P4_aod_vs_altitude_table.csv"
ALT_MIN, ALT_MAX = -50, 5000          # plausibility limits for a GPS altitude (m)
DAVOS_AERONET_ELEV = 1589             # AERONET Davos station elevation (file header), 54 m from Calitoo
# label offsets in points (dx, dy); only labels move, points keep their real coordinates
OFFSETS = {("Davos", "2026-10-07"): (-16, 0), ("Bellinzona", "2026-11-28"): (16, 0),
           ("Lugano", "2026-11-29"): (-16, 0), ("Lugano", "2026-10-10"): (-18, -16),
           ("Zurich", "2026-11-13"): (20, -26), ("Zurich", "2026-10-06"): (20, 0),
           ("Zurich", "2026-09-30"): (20, 14), ("Zurich", "2026-12-02"): (20, -10),
           ("Bern", "2026-11-14"): (16, 8)}


def build():
    t = ps.plotted(ps.build_table()[0])                       # the nine P1 positions, P1 values
    _, used, _, _ = rd.compute_daily_groups()
    u = used[~used["site"].isin(ps.EXCLUDED_FROM_P1_P2)].copy()
    u["alt_ok"] = u["alt_m"].where((u["alt_m"] > ALT_MIN) & (u["alt_m"] < ALT_MAX))
    u["baro_m"] = 44330 * (1 - (u["pressure_hPa"] / 1013.25) ** 0.1903)
    a = (u.groupby(["site", "date"])
         .agg(n_check=("aot_540", "size"), mean_check=("aot_540", "mean"), std_check=("aot_540", "std"),
              alt_gps_median=("alt_ok", "median"), alt_gps_min=("alt_ok", "min"), alt_gps_max=("alt_ok", "max"),
              n_alt_valid=("alt_ok", "count"), alt_baro_median=("baro_m", "median"))
         .reset_index())
    t = t.merge(a, on=["site", "date"], how="left")
    t["n_alt_missing"] = t["n_valid"] - t["n_alt_valid"]
    t["altitude_m"] = t["alt_gps_median"].round(0)
    t["altitude_source"] = "median GPS altitude of the valid measurements"
    t.loc[t["n_alt_valid"] == 0, ["altitude_m", "altitude_source"]] = [np.nan, "not determinable"]
    return t


def main():
    targets = [msf.FIG / OUT_NAME, (msf.FIG / OUT_NAME).with_suffix(".pdf"), TABLE]
    if "--replace-own" not in sys.argv:          # replaces only this script's own outputs
        for f in targets:
            assert not f.exists(), f"{f.name} already exists: not overwritten"
    t = build()

    # checks: same values as P1 (computed twice and against the table P1 was drawn from)
    assert (t["n_valid"] == t["n_check"]).all() and np.allclose(t["cal_mean"], t["mean_check"]) \
        and np.allclose(t["cal_std"], t["std_check"], equal_nan=True), "values differ from P1"
    p1 = pd.read_csv(ps.TABLE).merge(t[["site", "date", "n_valid", "cal_mean", "cal_std"]],
                                     on=["site", "date"], suffixes=("_p1", ""))
    assert len(p1) == len(t) and (p1["n_valid_p1"] == p1["n_valid"]).all() \
        and np.allclose(p1["cal_mean_p1"], p1["cal_mean"], atol=5e-6) \
        and np.allclose(p1["cal_std_p1"], p1["cal_std"], atol=5e-6), "values differ from P1 table"
    assert t["altitude_m"].notna().all(), "altitude not determinable for some site–day"
    print(f"Checks: {len(t)} site–days, n/mean/std identical to P1 (and to {ps.TABLE.name})")
    dv = t[t["site"] == "Davos"].iloc[0]
    print(f"Davos GPS {dv['altitude_m']:.0f} m vs AERONET station {DAVOS_AERONET_ELEV} m (54 m away)")

    cols = ["region", "site", "date", "altitude_m", "altitude_source", "n_alt_valid", "n_alt_missing",
            "alt_gps_min", "alt_gps_max", "alt_baro_median", "n_valid", "cal_mean", "cal_std"]
    t[cols].to_csv(TABLE, index=False, float_format="%.5g")
    print(f"  saved {TABLE.name}")
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(t[cols].to_string(index=False, float_format=lambda v: f"{v:.4f}"))

    with plt.rc_context(ps.STYLE):
        fig, ax = plt.subplots(figsize=(16, 7))
        for r in t.itertuples():
            ax.errorbar(r.altitude_m, r.cal_mean, yerr=r.cal_std, fmt="o", ms=12, color=ps.REGION_COLORS[r.region],
                        mec="white", mew=1.5, ecolor="black", elinewidth=1.8, capsize=7, capthick=1.8, zorder=3)
            dx, dy = OFFSETS[(r.site, r.date)]
            ax.annotate(f"{r.site} {ps.mon(r.date)}", (r.altitude_m, r.cal_mean), xytext=(dx, dy),
                        textcoords="offset points", ha="left" if dx > 0 else "right", va="center", fontsize=14,
                        color="#222222", zorder=4,
                        arrowprops=dict(arrowstyle="-", color="#999999", lw=0.8, shrinkA=0, shrinkB=7)
                        if abs(dy) > 12 else None)
        ax.set_xlim(0, 1750)
        ax.set_ylim(0, np.nanmax(t["cal_mean"] + t["cal_std"]) * 1.15)
        ax.set_xlabel("Measurement altitude (m a.s.l.)")
        ax.set_ylabel("Mean Calitoo AOD at 540 nm")
        ax.set_title("Observed AOD versus measurement altitude", pad=14)
        shown = set(t["site"])
        h = [Line2D([], [], marker="o", ls="", ms=12, color=ps.REGION_COLORS[rg], mec="white",
                    label=f"{rg}: {', '.join(s for s in sites if s in shown)}") for rg, sites in ps.rr.REGIONS]
        fig.legend(handles=h, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 0.0),
                   columnspacing=2.0)
        fig.tight_layout(rect=(0, 0.07, 1, 1))
        msf.save(fig, OUT_NAME, pdf=True)


if __name__ == "__main__":
    main()
