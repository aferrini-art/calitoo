#!/usr/bin/env python3
"""Calitoo / AERONET Davos AOD 540 nm ratio by region (Alpine, South, North).

Separate figure derived from fig2() in make_simple_figures.py. It does NOT rerun the pipeline
and does NOT touch existing outputs: it reads the new raw export directly and writes only
figures_simple/2b_ratio_davos_by_region.png (+ .pdf).

Steps
1. Calitoo: every day of the new export ("Latest Calitoo Export 0422_10"), which contains all
   rows of the old calitoo_*.txt files (identical values), so it is the only source -> no
   duplicates. Decimal commas and missing values "-,--" are handled.
2. Site per day from the GPS positions (no site is recorded in the file); 14 Nov is split at
   14:00 local into Near Bern / Bern as in plot_calitoo.FILE_SITES. Near Bern is not used.
3. Same QC as fig2() (qc_ok of plot_calitoo.load_all): R² < 0.8, > 5 km from the nominal site,
   within-session outlier at 540 nm. In addition, a missing R² ("-,--") is treated explicitly
   as a QC failure (in the original code NaN < 0.8 is False, so it would silently pass).
4. Reference: AERONET Davos Level 1.0 with the project's cloud screening and interpolation to
   540 nm (compare_aeronet.load_aeronet), mean of the screened points within ±15 min
   (compare_aeronet.match). Points without a valid reference are excluded and listed.
5. Ratio per point -> mean per site–day group -> mean of the groups per region (equal weight);
   error bar = ±1 std between group means (none if a region has a single group).
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

import plot_calitoo as pc
import compare_aeronet as ca
import make_simple_figures as msf   # style (rcParams), COLORS, save()

BASE = Path(__file__).resolve().parent
EXPORT = BASE / "Latest Calitoo Export 0422_10" / "0422_20260930_131037_10.txt"
AER = BASE / "aeronet_data"
OUT_NAME = "2b_ratio_davos_by_region.png"
WIN_MIN = 15

# site per date, deduced from the GPS positions (see README); 14 Nov split by local time
SITE_BY_DATE = {
    "2026-09-30": "Zurich", "2026-10-06": "Zurich", "2026-10-07": "Davos",
    "2026-10-10": "Lugano", "2026-11-13": "Zurich",
    "2026-11-14": [("00:00", "Near Bern"), ("14:00", "Bern")],
    "2026-11-19": "St Gallen", "2026-11-28": "Bellinzona", "2026-11-29": "Lugano",
    "2026-12-02": "Zurich",
}
# nominal positions for the sites not in plot_calitoo.SITES. Bellinzona: town centre (GPS 0.4 km
# away). St Gallen: no fixed site; the observations were ~6 km WSW of the town centre, so, as for
# "Near Bern" in plot_calitoo.SITES, the GPS mean of 19 Nov is used as nominal position.
EXTRA_SITES = {"Bellinzona": {"lat": 46.1955, "lon": 9.0238},
               "St Gallen": {"lat": 47.4024, "lon": 9.2983}}
REGIONS = [("Alpine", ["Davos"]), ("South", ["Bellinzona", "Lugano"]),
           ("North", ["St Gallen", "Bern", "Zurich"])]
# AERONET Davos Level 1.0 files (see README "AERONET level used"); 19 Nov: no data online
DAVOS_L10 = ["20260930_20260930_Davos_L10.csv", "20261005_20261010_Davos.csv",
             "20261113_20261113_Davos_L10.csv", "20261114_20261114_Davos.csv",
             "20261128_20261128_Davos_L10.csv", "20261129_20261129_Davos_L10.csv",
             "20261202_20261202_Davos_L10.csv"]


def read_export(path=EXPORT):
    rows = [l.rstrip("\r\n").split(";") for l in path.read_text(encoding="utf-8").splitlines()
            if l[:2] == "20"]
    df = pd.DataFrame(rows, columns=pc.COLUMNS)
    for c in ["temp_C", "pressure_hPa", "sun_elev_deg", "angstrom", "fit_r2", *pc.RAWS, *pc.BANDS]:
        df[c] = pd.to_numeric(df[c].str.strip().str.replace(",", "."), errors="coerce")  # "-,--" -> NaN
    df["datetime_utc"] = pd.to_datetime(df["date"] + " " + df["time"], utc=True)
    assert not df["datetime_utc"].duplicated().any(), "duplicate timestamps in export"
    df["lat"] = df["lat_raw"].map(pc.ddmm_to_deg)
    df["lon"] = df["lon_raw"].map(pc.ddmm_to_deg)
    df["alt_m"] = df["alt_m"].map(pc.parse_alt)
    return df


def assign_sites(df):
    t_loc = df["datetime_utc"].dt.tz_convert(pc.LOCAL_TZ).dt.strftime("%H:%M:%S")
    df["site"] = None
    for d, site in SITE_BY_DATE.items():
        day = df["date"] == d
        if isinstance(site, str):
            df.loc[day, "site"] = site
        else:
            for start, s in sorted(site):
                df.loc[day & (t_loc >= start), "site"] = s
    assert df["site"].notna().all(), "export contains a day without site"
    return df


def apply_qc(df):
    """Same flags as plot_calitoo.load_all (fig2 uses qc_ok), plus explicit missing-R² flag."""
    nominal = {**pc.SITES, **EXTRA_SITES}
    nom = df["site"].map(nominal)
    df["dist_site_km"] = pc.haversine_km(df["lat"], df["lon"], nom.map(lambda s: s["lat"]),
                                         nom.map(lambda s: s["lon"]))
    df["qc_r2_missing"] = df["fit_r2"].isna()
    df["qc_low_r2"] = df["fit_r2"] < pc.QC_MIN_R2
    df["qc_far_from_site"] = df["dist_site_km"] > pc.MAX_DIST_KM
    df = df.sort_values(["site", "datetime_utc"]).reset_index(drop=True)
    df["day_key"] = df["site"] + "_" + df["date"]
    sess = []
    for _, g in df.groupby("day_key", sort=False):
        gap = g["datetime_utc"].diff().dt.total_seconds().div(60)
        sess.append((gap.isna() | (gap >= pc.SESSION_GAP_MIN)).cumsum())
    df["session_id"] = df["day_key"] + "_S" + pd.concat(sess).astype(int).astype(str)

    def _outlier(x):   # identical to plot_calitoo.load_all
        if len(x) < 4:
            return pd.Series(False, index=x.index)
        med = x.median()
        sig = 1.4826 * (x - med).abs().median()
        return (x - med).abs() > max(3 * sig, pc.OUTLIER_REL * med)
    df["qc_outlier"] = df.groupby("session_id", group_keys=False)["aot_540"].apply(_outlier)
    df["qc_ok"] = ~(df["qc_low_r2"] | df["qc_r2_missing"] | df["qc_far_from_site"] | df["qc_outlier"])
    return df


def check_against_pipeline(df):
    """Rows already in output/calitoo_all.csv must get the same qc_ok (read-only check)."""
    old = pd.read_csv(pc.OUT_DIR / "calitoo_all.csv", parse_dates=["datetime_utc"])
    m = df.merge(old[["datetime_utc", "site", "qc_ok"]], on="datetime_utc", suffixes=("", "_old"))
    bad = m[(m["site"] != m["site_old"]) | (m["qc_ok"] != m["qc_ok_old"])]
    print(f"Check vs calitoo_all.csv: {len(m)} common rows, {len(bad)} with different site/qc_ok")
    for _, r in bad.iterrows():
        print(f"  {r['datetime_utc']:%Y-%m-%d %H:%M:%S} {r['site']}: qc_ok {r['qc_ok_old']} -> {r['qc_ok']}"
              " (session now contains rows that were not in the old file)")
    return bad


def load_davos():
    frames = [ca.load_aeronet(AER / f)[0] for f in DAVOS_L10]
    aer = pd.concat(frames, ignore_index=True).drop_duplicates("datetime_utc")
    return aer


def main():
    cal = apply_qc(assign_sites(read_export()))
    check_against_pipeline(cal)
    aer = load_davos()

    pts = cal[cal["qc_ok"] & (cal["site"] != "Near Bern")].copy()
    pts["aot_550"] = pts["aot_540"] * (550 / 540) ** (-pts["angstrom"])
    m = ca.match(pts, aer, WIN_MIN)            # mean of screened Davos points within ±15 min
    pts["aer_540"] = m["aer_aod_540"].values
    pts["n_aer"] = m["n_aeronet"].values
    pts["ratio"] = pts["aot_540"] / pts["aer_540"]
    ok = pts[pts["aer_540"].notna()]

    print("\nExclusions:")
    nb = cal[cal["site"] == "Near Bern"]
    print(f"  Near Bern 14 Nov: {len(nb)} measurements, not used (as in fig2)")
    for key, g in cal[cal["site"] != "Near Bern"].groupby("day_key", sort=False):
        q = g[~g["qc_ok"]]
        reasons = [f"{r['datetime_utc']:%H:%M:%S}(" + ",".join(
            n for n, f in [("R² missing", r["qc_r2_missing"]), ("R²<0.8", r["qc_low_r2"]),
                           ("far", r["qc_far_from_site"]), ("outlier", r["qc_outlier"])] if f) + ")"
                   for _, r in q.iterrows()]
        noref = pts[(pts["day_key"] == key) & pts["aer_540"].isna()]
        if len(q) or len(noref):
            print(f"  {key}: QC {len(q)}" + (f" [{'; '.join(reasons)}]" if len(q) <= 4 else
                                              f" [{reasons[0]} ... all {len(q)}]")
                  + f"; no Davos reference ±{WIN_MIN} min: {len(noref)}"
                  + (f" ({', '.join(noref['datetime_utc'].dt.strftime('%H:%M'))})" if 0 < len(noref) <= 6 else ""))

    groups = (ok.groupby(["site", "date"])
                .agg(n=("ratio", "size"), ratio_mean=("ratio", "mean"),
                     cal_540=("aot_540", "mean"), aer_540=("aer_540", "mean"))
                .reset_index())
    print("\nSite–day groups (QC ok, with Davos reference):")
    print(groups.to_string(index=False, float_format=lambda v: f"{v:.4f}"))

    rows = []
    for region, sites in REGIONS:
        g = groups[groups["site"].isin(sites)]
        rows.append(dict(region=region, n_groups=len(g), n_points=int(g["n"].sum()),
                         sites_used=", ".join(s for s in sites if s in set(g["site"])),
                         mean=g["ratio_mean"].mean(),
                         std=g["ratio_mean"].std() if len(g) > 1 else np.nan,
                         groups=", ".join(f"{s} {d[8:10]}/{d[5:7]}" for s, d in zip(g["site"], g["date"]))))
    reg = pd.DataFrame(rows)
    print("\nRegions (equal weight per site–day group; std between group means):")
    print(reg.to_string(index=False, float_format=lambda v: f"{v:.3f}"))

    fig, ax = plt.subplots(figsize=(9.5, 5))
    x = np.arange(len(reg))
    ax.bar(x, reg["mean"], color=msf.COLORS[540], width=0.6)
    has_err = reg["std"].notna()
    ax.errorbar(x[has_err], reg.loc[has_err, "mean"], yerr=reg.loc[has_err, "std"],
                fmt="none", ecolor="black", capsize=6, lw=1.5)
    ax.axhline(1, color="black", lw=1, ls="--", zorder=1)
    ax.set_xticks(x)
    # label = sites that actually contribute (excluded sites are listed in the printed summary)
    ax.set_xticklabels([f"{r.region}\n({r.sites_used})" for r in reg.itertuples()])
    ax.set_ylabel("Calitoo / AERONET Davos AOD at 540 nm")
    top = np.nanmax((reg["mean"] + reg["std"].fillna(0)).values)
    ax.set_ylim(0, max(1.2, np.ceil(top * 1.15 * 2) / 2))
    ax.set_title("Calitoo / AERONET Davos AOD at 540 nm (mean of site–days ± std)")
    for xi, r in zip(x, reg.itertuples()):
        ax.text(xi, 0.03 * ax.get_ylim()[1], f"{r.n_groups} site–day{'s' if r.n_groups != 1 else ''}\n"
                f"n={r.n_points}", ha="center", va="bottom", fontsize=10, color="white")
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    for f in (msf.FIG / OUT_NAME, (msf.FIG / OUT_NAME).with_suffix(".pdf")):
        assert not f.exists(), f"{f.name} already exists: not overwritten"
    msf.save(fig, OUT_NAME, pdf=True)


if __name__ == "__main__":
    main()
