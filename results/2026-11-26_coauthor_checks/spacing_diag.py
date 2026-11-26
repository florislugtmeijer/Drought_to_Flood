"""Diagnose: hangt de verwachting onder C' af van de afstand tussen starts? (ad hoc, 26 nov)"""
import sys, os, json, re, ast, warnings
sys.path.insert(0, "src"); warnings.filterwarnings("ignore")
import numpy as np, xarray as xr
from scipy.stats import norm
from dtf.pipeline import (find_nearest_grid_point, river_runoff_time_location_mean,
    river_runoff_time_location_maximum, SRI_calculate, transform_to_quantiles, Intensity_calc, extract_events)
ST, FQ, W, NS = 1.0, float(norm.cdf(1.0)), 4, 3000
d = xr.open_dataset("data/efas_v5_dis06_48_locations_1995_2024.nc").set_index(point=["latitude", "longitude"])
src = "\n".join("".join(c["source"]) for c in json.load(open("notebooks/drought_to_flood_europe_r1_published.ipynb"))["cells"])
rivers = ast.literal_eval(re.search(r'rivers\s*=\s*(\[.*?\n\])', src, re.S).group(1))
locs = {(r["river"], l["village"]): (l["latitude"], l["longitude"]) for r in rivers for l in r["locations"]}
PICK = [("Po", "Piacenza"), ("Ebro", "Haro"), ("Tagus", "Toledo"), ("Oder", "Krapowice"), ("Rhine", "Mainz"), ("Seine", "Paris"), ("Loire", "Decize"), ("Weser", "Bremen")]
PER = {"first": (0, 5479), "second": (5480, 10958)}
def count(dend, rf, W): rf = np.sort(rf); return int(np.count_nonzero(np.searchsorted(rf, dend + W, side="right") - np.searchsorted(rf, dend, side="right")))
rng = np.random.default_rng(1)
tot = np.zeros(5)
print("locatie periode | obs | expC' | exp C' zonder buren | exp runblokken | exp A | k1 k2 | mediane run")
for (river, village) in PICK:
    lat, lon = locs[(river, village)]
    for pname, (b, e) in PER.items():
        nlon, nlat = find_nearest_grid_point(d, lon, lat)
        mean_ = river_runoff_time_location_mean(d, nlon, nlat, b, e, "1W"); sri = SRI_calculate(mean_)
        raw = d.isel(valid_time=slice(b, e)).sel(longitude=nlon, latitude=nlat)
        q = transform_to_quantiles(river_runoff_time_location_maximum(d, nlon, nlat, b, e, "1W"), raw)
        weeks = mean_.valid_time.values.astype("datetime64[ns]"); n = len(weeks)
        inten = Intensity_calc(sri, q, ST, FQ)
        fl = extract_events(inten["Flood_Intensity"], inten["SRI"], q, W); dr = extract_events(inten["Drought_Intensity"] * -1, inten["SRI"] * -1, q, W)
        isd = np.nan_to_num(sri.values < -ST).astype(bool); isf = q.values > FQ
        dend = np.searchsorted(weeks, np.asarray(dr["end_time"].values, dtype="datetime64[ns]"))
        fst = np.searchsorted(weeks, np.asarray(fl["start_time"].values, dtype="datetime64[ns]"))
        fend = np.searchsorted(weeks, np.asarray(fl["end_time"].values, dtype="datetime64[ns]"))
        runs = fend - fst + 1
        obs = count(dend, fst, W); k2 = int(isd[fst].sum()); k1 = len(fst) - k2
        tail = np.zeros(n, bool); tail[:n - W] = True; prevf = np.concatenate([[False], isf[:-1]])
        c1 = np.where(~isd & ~prevf & tail)[0]; c2 = np.where(isd & ~prevf & tail)[0]; cA = np.where(tail)[0]
        def sim(place):
            s = np.empty(NS, int)
            for i in range(NS): s[i] = count(dend, place(), W)
            return s.mean()
        eC = sim(lambda: np.concatenate([rng.choice(c1, k1, replace=False), rng.choice(c2, k2, replace=False) if k2 else np.empty(0, int)]))
        eA = sim(lambda: rng.choice(cA, k1 + k2, replace=False))
        def nogap():
            # C' maar zonder aangrenzende starts (minimale afstand 2 weken): sequentieel met verwerping
            chosen = []
            for cand, k in ((c1, k1), (c2, k2)):
                pool = cand.copy()
                for _ in range(k):
                    if len(pool) == 0: break
                    x = rng.choice(pool); chosen.append(x); pool = pool[np.abs(pool - x) > 1]
            return np.array(chosen)
        eG = sim(nogap)
        def blocks():
            # elke start neemt zijn eigen runlengte mee; blokken overlappen niet; laag 1 over niet-droogte, laag 2 over droogteweken
            chosen = []; occ = np.zeros(n + 60, bool)
            order = rng.permutation(len(fst))
            for j in order:
                cand = c2 if isd[fst[j]] else c1; L = int(runs[j])
                for _ in range(200):
                    x = rng.choice(cand)
                    if not occ[x:x + L + 1].any():
                        occ[x:x + L + 1] = True; chosen.append(x); break
            return np.array(chosen)
        eB = sim(blocks)
        tot += [obs, eC, eG, eB, eA]
        print(f"{river} {village[:10]:10} {pname[:5]} | {obs:3} | {eC:6.1f} | {eG:6.1f} | {eB:6.1f} | {eA:6.1f} | {k1} {k2} | {np.median(runs):.0f}")
print(f"som: obs {tot[0]:.0f} | C' {tot[1]:.0f} (ratio {tot[0]/tot[1]:.3f}) | zonder buren {tot[2]:.0f} ({tot[0]/tot[2]:.3f}) | runblokken {tot[3]:.0f} ({tot[0]/tot[3]:.3f}) | A {tot[4]:.0f} ({tot[0]/tot[4]:.3f})")
