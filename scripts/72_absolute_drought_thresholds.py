"""Proef 16 december 2026 (vraag Floris): droogtes absoluut in plaats van per kalenderweek.

De droogtedrempel wordt bepaald zoals de floodwaarde: als quantiel van alle waarden van de
periode (transform_to_quantiles). Floods: weekmaximum boven quantiel norm.cdf(ST). Droogtes:
weekgemiddelde onder quantiel norm.cdf(-ST). Dit script geeft per locatie, periode en niveau
de drempels in m3/s, het aandeel droogteweken onder beide definities, de overlap, en de
maandverdeling van de droogte-eindes. De toets zelf: script 48 met DROUGHT_REF=all.

  uv run --frozen python scripts/72_absolute_drought_thresholds.py
"""
import sys, os, json, re, ast, warnings
sys.path.insert(0, "src"); warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, xarray as xr
from scipy.stats import norm
from dtf.pipeline import (find_nearest_grid_point, river_runoff_time_location_mean,
    SRI_calculate, transform_to_quantiles)

DATA = "data/efas_v5_dis06_48_locations_1995_2024.nc"
NB = "notebooks/drought_to_flood_europe_r1_published.ipynb"
OUT = os.environ.get("OUT", "results/2026-12-16_absolute_drought_po_ebro")
RIVERS = os.environ.get("RIVERS", "Po,Ebro").split(",")
LEVELS = (("mild", 0.5), ("moderate", 1.0), ("severe", 1.5))
PERIODS = (("first", (0, 5479)), ("second", (5480, 10958)))

d = xr.open_dataset(DATA).set_index(point=["latitude", "longitude"])
src = "\n".join("".join(c["source"]) for c in json.load(open(NB))["cells"])
rivers = ast.literal_eval(re.search(r'rivers\s*=\s*(\[.*?\n\])', src, re.S).group(1))
locs = [(r["river"], l["village"], l["latitude"], l["longitude"]) for r in rivers for l in r["locations"] if r["river"] in RIVERS]

def ends(mask):
    m = np.asarray(mask, bool); return np.where(m & ~np.concatenate([m[1:], [False]]))[0]

rows, mrows = [], []
for pname, (b, e) in PERIODS:
    for river, village, lat, lon in locs:
        nlon, nlat = find_nearest_grid_point(d, lon, lat)
        mean_ = river_runoff_time_location_mean(d, nlon, nlat, b, e, "1W")
        raw = d.isel(valid_time=slice(b, e)).sel(longitude=nlon, latitude=nlat)
        ref = raw["dis06"].values.flatten(); ref = ref[~np.isnan(ref)]
        sri = SRI_calculate(mean_).values
        qd = transform_to_quantiles(mean_, raw).values
        months = pd.DatetimeIndex(mean_.valid_time.values).month.values
        for lname, st in LEVELS:
            rel = np.nan_to_num(sri < -st).astype(bool); ab = qd < norm.cdf(-st)
            rows.append(dict(period=pname, river=river, village=village, level=lname,
                drought_quantile=round(norm.cdf(-st), 4), drought_threshold_m3s=round(float(np.quantile(ref, norm.cdf(-st))), 1),
                flood_quantile=round(norm.cdf(st), 4), flood_threshold_m3s=round(float(np.quantile(ref, norm.cdf(st))), 1),
                weeks=len(sri), share_weeks_sri=round(rel.mean(), 4), share_weeks_abs=round(ab.mean(), 4),
                share_abs_also_sri=round((rel & ab).sum() / max(ab.sum(), 1), 3),
                n_droughts_sri=len(ends(rel)), n_droughts_abs=len(ends(ab))))
            for kind, m in (("sri", rel), ("abs", ab)):
                c = np.bincount(months[ends(m)], minlength=13)[1:]
                mrows.append(dict(period=pname, river=river, village=village, level=lname, definition=kind,
                                  **{f"m{k+1:02d}": int(c[k]) for k in range(12)}))
os.makedirs(OUT, exist_ok=True)
pd.DataFrame(rows).to_csv(f"{OUT}/thresholds.csv", index=False)
pd.DataFrame(mrows).to_csv(f"{OUT}/drought_end_months.csv", index=False)
print(pd.DataFrame(rows).drop(columns=["drought_quantile", "flood_quantile", "weeks"]).to_string(index=False))
mm = pd.DataFrame(mrows); print(mm.groupby(["river", "level", "definition"])[[f"m{k:02d}" for k in range(1, 13)]].sum().to_string())
