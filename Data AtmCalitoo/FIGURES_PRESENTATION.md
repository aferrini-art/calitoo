# Presentation figures (December 2026)

Four slide figures (16:9, PNG 300 dpi + PDF) in `figures_simple/`:

| Figure | Content |
|---|---|
| `P1_aod_by_site_day` | Observed Calitoo AOD at 540 nm per site and day (mean ± 1 sample std) |
| `P2_daily_normalized_by_site_day` | Calitoo mean / daily AERONET Davos mean at 540 nm, per site and day |
| `P4_aod_vs_altitude` | Observed Calitoo AOD at 540 nm versus measurement altitude (descriptive) |
| `AERONET_station_coverage_9days` | AERONET coverage of Davos, Payerne, Ispra and Lake Varese on the nine Calitoo days |

These figures do not rerun the original pipeline (`plot_calitoo.py` → … → `make_simple_figures.py`);
they read the Calitoo export directly.

## How to run

Python 3 (tested with 3.9) with `numpy`, `pandas` and `matplotlib`. Run from inside
`Data AtmCalitoo/`, in this order, with a normal `python3 script.py` call (the scripts import
each other from this folder):

```
cd "Data AtmCalitoo"
python3 make_presentation_siteday.py   # -> figures_simple/P1_aod_by_site_day.png/.pdf
                                       #    figures_simple/P2_daily_normalized_by_site_day.png/.pdf
                                       #    output/presentation_siteday_table.csv
python3 make_P4_aod_vs_altitude.py     # -> figures_simple/P4_aod_vs_altitude.png/.pdf
                                       #    output/P4_aod_vs_altitude_table.csv
                                       #    (reads output/presentation_siteday_table.csv: run it second)
python3 make_aeronet_coverage_9days.py # -> figures_simple/AERONET_station_coverage_9days.png/.pdf
```

The scripts never overwrite existing outputs: they stop if a target file already exists. To
regenerate, pass `--replace-own` (replaces only that script's own figures and table).
`make_presentation_siteday.py --only=aod` or `--only=ratio` redraws a single figure without
rewriting the table.

## Inputs

- Calitoo: `Latest Calitoo Export 0422_10/0422_20260930_131037_10.txt` (all days, 30 Sep – 2 Dec 2026).
- `output/calitoo_all.csv` from the original pipeline, read only for an automatic consistency check.
- AERONET Davos Version 3, Level 1.0, in `aeronet_data/`:
  `20260930_20260930_Davos_L10.csv`, `20261005_20261010_Davos.csv`, `20261113_20261113_Davos_L10.csv`,
  `20261114_20261114_Davos.csv`, `20261128_20261128_Davos_L10.csv`, `20261129_20261129_Davos_L10.csv`,
  `20261202_20261202_Davos_L10.csv` (no Davos data exist for 19 Nov).

## Code dependencies

| File | Role |
|---|---|
| `make_presentation_siteday.py`, `make_P4_aod_vs_altitude.py`, `make_aeronet_coverage_9days.py` | the three commands above |
| `make_region_ratio_figure.py` | shared module: reads the export, assigns sites, applies the QC, loads the Davos files (the name is historical) |
| `make_region_figure_daily.py` | shared module: site–day groups and the daily-reference criterion (the name is historical) |
| `compare_aeronet.py` | AERONET loader `load_aeronet()` (cloud screening, interpolation to 540 nm) |
| `plot_calitoo.py` | QC thresholds, site positions, helper functions |
| `make_simple_figures.py` | output folders and `save()` |

## Essential criteria

- **Calitoo selection and QC** (as in the original figure 2): Ångström-fit R² < 0.80, more than 5 km
  from the nominal site, or within-session outlier at 540 nm → rejected; in addition a missing R²
  (`-,--` in the export) is a rejection. Sites are deduced from the GPS position of each day.
  Near Bern is excluded; Bern = afternoon only (from 14:00 local). St Gallen (19 Nov) is not shown:
  all 11 measurements lack R².
- **Data differences with the original pipeline:** the export also contains Zurich 30 Sep
  13:10–13:16 UTC, so Zurich 30 Sep has 9 valid measurements here against 3 in the original figures.
- **AERONET Davos:** Level 1.0 with the project's own cloud screening (triplet variability at 870 and
  1020 nm > max(0.01, 1.5 % of AOD); α 440–870 < 0.4 with AOD 500 > 0.15; AOD 500 present).
  AOD at 540 nm is interpolated log-log between 500 and 675 nm using the exact wavelengths of each
  row.
- **Daily reference (P2):** a day is used only with at least **5 valid points at 540 nm spanning at
  least 1 hour**; a single point is never used. Ratio = site–day Calitoo mean / Davos daily mean
  (no ±15 min matching). Lugano 10 Oct and 29 Nov have no valid Davos reference and are shown
  without a bar.
- **Error bars:** P1 and P4 show ±1 sample standard deviation of the valid Calitoo measurements
  (variability, not instrument uncertainty); in P2 the same standard deviation is divided by the
  Davos daily mean, which is treated as fixed, so it is not the full uncertainty of the ratio.
- **Altitude (P4):** median GPS altitude of the valid measurements of each site–day (missing values
  excluded); no documented altitude of the actual observation spots exists. Descriptive figure:
  different sites and days do not allow the altitude effect to be isolated.
- Davos is a same-site reference only for Davos 7 Oct; for the other sites it is 77–190 km away.

## AERONET coverage matrix

`make_aeronet_coverage_9days.py` **redraws the results of the coverage audit of 7 Dec 2026**: the
matrix (adequate / not adequate for each station and day) is written in the script, which checks the
totals (Davos 7/9, Payerne 5/9, Ispra 6/9, Lake Varese 6/9) but **does not recompute them from the
data**.

Audit method: AERONET Version 3 Level 1.0 from the official web service; adequate coverage =
at least 5 valid observations spanning at least 1 hour after the project's screening thresholds.
Ispra and Lake Varese have different channels, so the screening was adapted: triplet variability at
865 nm instead of 870 nm, AOD 500 interpolated between 490 and 510 nm, AOD 540 between 510 and 560 nm,
exact wavelengths per row. 19 Nov is not part of the nine days.

Data behind the matrix, in `aeronet_data/`:
- Davos: the per-day files listed under *Inputs*;
- Payerne: `20260930_20261202_Payerne_L10.csv` (one request for 30 Sep – 2 Dec, all days with data;
  it also contains 14 Nov, which is in `20261114_20261114_Payerne_L10.csv` as well);
- Ispra: `20260930_20261202_Ispra_L10.csv` (one request for 30 Sep – 2 Dec, all days with data);
- Lake Varese: `2026MMDD_2026MMDD_Lake_Varese_L10.csv`, one file per day (no data online on 7 Oct and
  14 Nov).
