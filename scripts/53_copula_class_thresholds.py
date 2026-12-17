"""Klassegrenzen van de copulakant: welke gemiddelde-SRI-drempel telt evenveel droogtes
als piek <= -1 en piek <= -1,5, en hoe overlappen de klassen. Onderbouwing van
Besluit 4 (2 december 2026, route B): piek -1 / -1,5, gemiddelde SRI -0,85 / -1,15.
Schrijft alle droogte-events (piek, gemiddelde |SRI|, duur) per cel weg.

  uv run --frozen python scripts/53_copula_class_thresholds.py results/2026-11-26_coauthor_checks/copula_class_events.csv
"""
import sys, json, re, ast, warnings
sys.path.insert(0, "src"); warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, xarray as xr
from dtf.pipeline import (find_nearest_grid_point, river_runoff_time_location_mean,
    river_runoff_time_location_maximum, SRI_calculate, transform_to_quantiles, Intensity_calc, extract_events)
OUT = sys.argv[1]
d = xr.open_dataset("data/efas_v5_dis06_48_locations_1995_2024.nc").set_index(point=["latitude", "longitude"])
src = "\n".join("".join(c["source"]) for c in json.load(open("notebooks/drought_to_flood_europe_r1_published.ipynb"))["cells"])
rivers = ast.literal_eval(re.search(r'rivers\s*=\s*(\[.*?\n\])', src, re.S).group(1))
locs = [(r["river"], l["village"], l["latitude"], l["longitude"]) for r in rivers for l in r["locations"]]
PERIODS = (("first", (0, 5479)), ("second", (5480, 10958)))
rows = []
for river, village, lat, lon in locs:
    nlon, nlat = find_nearest_grid_point(d, lon, lat)
    for pname, (b, e) in PERIODS:
        mean_ = river_runoff_time_location_mean(d, nlon, nlat, b, e, "1W")
        raw = d.isel(valid_time=slice(b, e)).sel(longitude=nlon, latitude=nlat)
        wmax = river_runoff_time_location_maximum(d, nlon, nlat, b, e, "1W")
        q = transform_to_quantiles(wmax, raw)
        inten = Intensity_calc(SRI_calculate(mean_), q, 0.5, 0.6915)
        dr = extract_events(inten["Drought_Intensity"] * -1, inten["SRI"] * -1, q, 4)
        for p, m, du in zip(dr["drought_peak"].values, dr["mean_drought_severity"].values + 0.5, dr["duration_weeks"].values):
            rows.append((river, village, pname, float(p), float(m), float(du)))
ev = pd.DataFrame(rows, columns=["river", "village", "period", "peak", "mean_abs", "dur"])
ev.to_csv(OUT, index=False)
N = len(ev); print("events", N)
for pk in (1.0, 1.5):
    k = int((ev.peak >= pk).sum()); share = k / N
    t = float(np.quantile(ev.mean_abs, 1 - share))
    print(f"peak>={pk}: {k} events ({share:.3f}); gelijk aantal bij mean_abs >= {t:.3f}")
    # per cel mediaan van de matchende drempel
    per = ev.groupby(["river","village","period"]).apply(lambda g: np.quantile(g.mean_abs, 1 - (g.peak >= pk).mean()) if (g.peak>=pk).any() else np.nan)
    print(f"   per cel: mediaan {per.median():.3f}, kwartielen {per.quantile(.25):.3f}-{per.quantile(.75):.3f}")
for mt in (0.75, 0.8, 0.85, 0.9, 1.0):
    k = int((ev.mean_abs >= mt).sum()); print(f"mean_abs>={mt}: {k} events ({k/N:.3f})")
a = ev.peak >= 1.0; b = ev.mean_abs >= 1.0
print(f"overlap minor: peak>=1 {a.sum()}, mean>=1 {b.sum()}, beide {(a&b).sum()}, mean>=1 maar peak<1: {(b&~a).sum()}, peak>=1 maar mean<1: {(a&~b).sum()}")
print("aandeel van mean>=1 events dat ook peak>=1 is:", round((a&b).sum()/b.sum(), 3))
print("aandeel van peak>=1 events dat ook mean>=1 is:", round((a&b).sum()/a.sum(), 3))
print("duur mediaan: alle", ev.dur.median(), " peak>=1", ev[a].dur.median(), " mean>=1", ev[b].dur.median(), " peak>=1.5", ev[ev.peak>=1.5].dur.median())
print("events met duur 1 week:", int((ev.dur==1).sum()), " daarvan mean==peak:", int(((ev.dur==1)&(np.isclose(ev.mean_abs, ev.peak, atol=1e-6))).sum()))
