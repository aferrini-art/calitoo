#!/usr/bin/env python3
"""Slide figure (16:9): AERONET coverage of four stations on the nine Calitoo days of 2026.

Summarises the coverage audit already done (AERONET Level 1.0 from the official web service,
7 Dec 2026; project screening thresholds; Ispra and Lake Varese with the documented channel
adaptations). No download or new analysis here: the matrix below is the audit result.
Adequate = >= 5 valid observations spanning >= 1 hour after screening. A grey cell means
"missing or insufficient", not necessarily that no raw data exist.
Writes figures_simple/AERONET_station_coverage_9days.png (+ .pdf); never overwrites.
"""
import sys

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

import make_simple_figures as msf   # FIG, save()

OUT_NAME = "AERONET_station_coverage_9days.png"
DAYS = ["30 Sep", "6 Oct", "7 Oct", "10 Oct", "13 Nov", "14 Nov", "28 Nov", "29 Nov", "2 Dec"]
# days WITHOUT adequate coverage (audit result)
MISSING = {"Davos": ["10 Oct", "29 Nov"],
           "Payerne": ["30 Sep", "7 Oct", "28 Nov", "29 Nov"],
           "Ispra": ["30 Sep", "7 Oct", "14 Nov"],
           "Lake Varese": ["7 Oct", "14 Nov", "2 Dec"]}
EXPECTED = {"Davos": 7, "Payerne": 5, "Ispra": 6, "Lake Varese": 6}
GREEN, GREY, DARK = "#2e9a3a", "#e4e4e4", "#333333"


def main():
    if "--replace-own" not in sys.argv:   # --replace-own: replace only this figure's own PNG/PDF
        for f in (msf.FIG / OUT_NAME, (msf.FIG / OUT_NAME).with_suffix(".pdf")):
            assert not f.exists(), f"{f.name} already exists: not overwritten"
    stations = list(MISSING)
    ok = np.array([[d not in MISSING[s] for d in DAYS] for s in stations])
    totals = ok.sum(axis=1)
    assert dict(zip(stations, totals.tolist())) == EXPECTED, f"totals {dict(zip(stations, totals))}"
    print("Totals:", {s: f"{t}/{len(DAYS)}" for s, t in zip(stations, totals)})
    print("Days covered by all four:", [d for d, c in zip(DAYS, ok.all(axis=0)) if c] or "none")
    print("Station with all nine:", [s for s, t in zip(stations, totals) if t == len(DAYS)] or "none")

    nr, nc = len(stations), len(DAYS)
    with plt.rc_context({"font.size": 18, "font.family": "DejaVu Sans"}):
        fig = plt.figure(figsize=(16, 7), facecolor="white")
        ax = fig.add_axes([0.13, 0.30, 0.85, 0.47])
        cov_w = 1.35   # width of the "Coverage" column
        for i, s in enumerate(stations):
            y = nr - 1 - i
            for j, d in enumerate(DAYS):
                good = ok[i, j]
                ax.add_patch(Rectangle((j, y), 1, 1, facecolor=GREEN if good else GREY,
                                       edgecolor="white", lw=3))
                ax.text(j + 0.5, y + 0.5, "✓" if good else "–", ha="center", va="center",
                        fontsize=26 if good else 24, color="white" if good else "#8a8a8a",
                        fontweight="bold")
            ax.add_patch(Rectangle((nc + 0.15, y), cov_w, 1, facecolor="#f5f5f5", edgecolor="white", lw=3))
            ax.text(nc + 0.15 + cov_w / 2, y + 0.5, f"{totals[i]}/{nc}", ha="center", va="center",
                    fontsize=22, fontweight="bold", color=DARK)
            ax.text(-0.15, y + 0.5, s, ha="right", va="center", fontsize=20, fontweight="bold", color=DARK)
        for j, d in enumerate(DAYS):
            day, mon = d.split()
            ax.text(j + 0.5, nr + 0.12, f"{day}\n{mon}", ha="center", va="bottom", fontsize=17,
                    color=DARK, linespacing=1.1)
        ax.text(nc + 0.15 + cov_w / 2, nr + 0.12, "Coverage", ha="center", va="bottom", fontsize=17,
                fontweight="bold", color=DARK)
        ax.set_xlim(0, nc + 0.15 + cov_w)
        ax.set_ylim(0, nr)
        ax.axis("off")

        fig.text(0.5, 0.985, "AERONET coverage on Calitoo observation days", ha="center", va="top",
                 fontsize=26, color="black")
        # compact legend under the matrix (drawn by hand so the symbols match the cells)
        ly, lx = 0.215, 0.30
        for x0, col, sym, scol, lab in [(lx, GREEN, "✓", "white", "Adequate coverage"),
                                        (lx + 0.25, GREY, "–", "#8a8a8a", "Missing or insufficient coverage")]:
            fig.patches.append(Rectangle((x0, ly - 0.022), 0.022, 0.05, transform=fig.transFigure,
                                         facecolor=col, edgecolor="none"))
            fig.text(x0 + 0.011, ly + 0.003, sym, ha="center", va="center", fontsize=15, color=scol,
                     fontweight="bold")
            fig.text(x0 + 0.03, ly + 0.003, lab, ha="left", va="center", fontsize=16, color=DARK)
        fig.text(0.5, 0.125, "Adequate coverage: ≥5 valid observations spanning ≥1 hour after the "
                 "project’s screening.", ha="center", va="center", fontsize=15, color="#555555")
        fig.text(0.5, 0.045, "No single station provides adequate coverage for all nine days.",
                 ha="center", va="center", fontsize=20, fontweight="bold", color="black")
        msf.save(fig, OUT_NAME, pdf=True)


if __name__ == "__main__":
    main()
