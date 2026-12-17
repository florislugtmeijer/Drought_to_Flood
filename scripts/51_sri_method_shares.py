"""Gamma-SRI tegen niet-parametrische SRI (Gringorten per kalenderweek): aandelen weken
onder de drempels en aantallen droogtegebeurtenissen per copulacategorie, 48 x 2 cellen.
Robuustheidscheck 27 november 2026 bij de vraag of de gammafit verstandig is.

  uv run --frozen python scripts/51_sri_method_shares.py results/2026-11-26_coauthor_checks
"""
import sys, json, re, ast, warnings
sys.path.insert(0, "src"); warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, xarray as xr
from scipy.stats import norm, rankdata
from dtf.pipeline import (find_nearest_grid_point, river_runoff_time_location_mean,
    river_runoff_time_location_maximum, SRI_calculate, transform_to_quantiles, Intensity_calc, extract_events)

OUTDIR = sys.argv[1] if len(sys.argv) > 1 else "results/2026-11-26_coauthor_checks"
d = xr.open_dataset("data/efas_v5_dis06_48_locations_1995_2024.nc").set_index(point=["latitude", "longitude"])
src = "\n".join("".join(c["source"]) for c in json.load(open("notebooks/drought_to_flood_europe_r1_published.ipynb"))["cells"])
rivers = ast.literal_eval(re.search(r'rivers\s*=\s*(\[.*?\n\])', src, re.S).group(1))
locs = [(r["river"], l["village"], l["latitude"], l["longitude"]) for r in rivers for l in r["locations"]]
PERIODS = (("first", (0, 5479)), ("second", (5480, 10958)))
TH = (0.5, 1.0, 1.5, 2.0)

def sri_np(runoff):
    vals = runoff["dis06"].values.astype(float)
    wk = runoff.valid_time.dt.isocalendar().week.values; wk = np.where(wk == 53, 52, wk)
    out = np.full(len(vals), np.nan)
    for k in np.unique(wk):
        idx = np.where((wk == k) & np.isfinite(vals) & (vals > 0))[0]
        if len(idx) < 5: continue
        r = rankdata(vals[idx]); n = len(idx)
        out[idx] = norm.ppf((r - 0.44) / (n + 0.12))
    return xr.DataArray(out, dims=runoff["dis06"].dims, coords=runoff["dis06"].coords)

rows = []
for li, (river, village, lat, lon) in enumerate(locs):
    nlon, nlat = find_nearest_grid_point(d, lon, lat)
    for pname, (b, e) in PERIODS:
        mean_ = river_runoff_time_location_mean(d, nlon, nlat, b, e, "1W")
        raw = d.isel(valid_time=slice(b, e)).sel(longitude=nlon, latitude=nlat)
        wmax = river_runoff_time_location_maximum(d, nlon, nlat, b, e, "1W")
        q = transform_to_quantiles(wmax, raw)
        for method, sri in (("gamma", SRI_calculate(mean_)), ("np", sri_np(mean_))):
            v = sri.values; ok = np.isfinite(v)
            row = dict(method=method, period=pname, river=river, village=village, n_weeks=int(ok.sum()),
                       sri_min=float(np.nanmin(v)))
            for t in TH: row[f"share_lt_{t:g}"] = float((v[ok] < -t).mean())
            inten = Intensity_calc(sri, q, 0.5, 0.6915)
            dr = extract_events(inten["Drought_Intensity"] * -1, inten["SRI"] * -1, q, 4)
            peak = dr["drought_peak"].values; ms = dr["mean_drought_severity"].values + 0.5  # mean |SRI|
            row.update(n_events=len(peak), peak_ge_1=int((peak >= 1).sum()), peak_ge_1_5=int((peak >= 1.5).sum()),
                       peak_ge_2=int((peak >= 2).sum()), mean_ge_1=int((ms >= 1.0).sum()),
                       mean_ge_1_1=int((ms >= 1.1).sum()), mean_ge_1_5=int((ms >= 1.5).sum()))
            # ECA-droogteruns bij 1.0 en 1.5 (aantal starts)
            for t in (1.0, 1.5):
                isd = np.nan_to_num(v < -t).astype(bool)
                row[f"runs_{t:g}"] = int(np.count_nonzero(isd & ~np.concatenate([[False], isd[:-1]])))
            rows.append(row)
    print(li, river, village, flush=True)
df = pd.DataFrame(rows); df.to_csv(f"{OUTDIR}/sri_method_shares.csv", index=False)
for m in ("gamma", "np"):
    h = df[df.method == m]
    print(f"\n== {m} ==")
    print("aandeel weken (alle cellen samen):", {t: round(float(np.average(h[f'share_lt_{t:g}'], weights=h.n_weeks)), 4) for t in TH})
    print("SRI-minimum mediaan per cel:", round(h.sri_min.median(), 2))
    for c in ("n_events", "peak_ge_1", "peak_ge_1_5", "peak_ge_2", "mean_ge_1", "mean_ge_1_1", "mean_ge_1_5", "runs_1", "runs_1.5"):
        print(f"{c:12s} mediaan {h[c].median():6.1f}  cellen<15 {(h[c] < 15).sum():3d}  cellen<5 {(h[c] < 5).sum():3d}  totaal {h[c].sum()}")
