"""Copulakant onder referentie per periode tegen 30 jaar: aantal events, categorie-aantallen,
Kendall's tau en Hoeffding's D (permutatie-p) per cel. Zonder de copulafit-permutatie."""
import sys, json, re, ast, warnings, multiprocessing as mp
sys.path.insert(0, "src"); warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, xarray as xr
from scipy import stats
from dtf.pipeline import (find_nearest_grid_point, river_runoff_time_location_mean,
    river_runoff_time_location_maximum, SRI_calculate, transform_to_quantiles, Intensity_calc, extract_events)
from dtf.copula import flood_peak_after_drought, mean_severity_per_week
DATA = "data/efas_v5_dis06_48_locations_1995_2024.nc"; OUT = sys.argv[1] if len(sys.argv) > 1 else "results/2026-11-26_coauthor_checks"
PERIODS = (("first", (0, 5479)), ("second", (5480, 10958))); FULL = (0, 10958); B = 1000

def hoeffding_d(a, c):
    n = len(a); R = stats.rankdata(a); S = stats.rankdata(c)
    lt_a = a[None, :] < a[:, None]; lt_c = c[None, :] < c[:, None]; eq_a = a[None, :] == a[:, None]; eq_c = c[None, :] == c[:, None]
    Q = 1 + (lt_a & lt_c).sum(1) + 0.25 * (eq_a & eq_c).sum(1) - 0.25 + 0.5 * (eq_a & lt_c).sum(1) + 0.5 * (lt_a & eq_c).sum(1)
    D1 = np.sum((Q - 1) * (Q - 2)); D2 = np.sum((R - 1) * (R - 2) * (S - 1) * (S - 2)); D3 = np.sum((R - 2) * (S - 2) * (Q - 1))
    return float(30.0 * ((n - 2) * (n - 3) * D1 + D2 - 2 * (n - 2) * D3) / (n * (n - 1) * (n - 2) * (n - 3) * (n - 4)))

def cell(job):
    li, river, village, lat, lon = job
    d = xr.open_dataset(DATA).set_index(point=["latitude", "longitude"])
    nlon, nlat = find_nearest_grid_point(d, lon, lat)
    mean_full = river_runoff_time_location_mean(d, nlon, nlat, FULL[0], FULL[1], "1W")
    rows = []
    for pname, (b, e) in PERIODS:
        mean_w = river_runoff_time_location_mean(d, nlon, nlat, b, e, "1W")
        max_w = river_runoff_time_location_maximum(d, nlon, nlat, b, e, "1W")
        for ref in ("period", "common"):
            sri = SRI_calculate(mean_w) if ref == "period" else SRI_calculate(mean_w, reference=mean_full)
            q = transform_to_quantiles(max_w, mean_w if ref == "period" else mean_full)
            it = Intensity_calc(sri, q, 0.5)
            dr = extract_events(it["Drought_Intensity"] * -1, it["SRI"] * -1, q, 4)
            d2 = flood_peak_after_drought(q, dr["end_time"].values, 4)
            sev = mean_severity_per_week(dr["max_intensity"].values, dr["duration_weeks"].values)
            share_all = float((q.values > 0.6915).mean())
            for pair, d1, kmaj in (("drought_peak", np.asarray(dr["drought_peak"].values, float), 1.5),
                                   ("mean_drought_severity", np.asarray(sev, float), 0.5)):   # mean |SRI| >= 1.0 <=> severity >= 0.5
                m = np.isfinite(d1) & np.isfinite(d2); a0, c0 = d1[m], d2[m]; n = len(a0)
                row = dict(river=river, village=village, period=pname, ref=ref, pair=pair, n=n,
                           k_major=int((a0 >= kmaj).sum()), share_post=float((c0 > 0.6915).mean()) if n else np.nan,
                           share_all=share_all)
                if n >= 15:
                    tau, tau_p = stats.kendalltau(a0, c0); hd = hoeffding_d(a0, c0)
                    rng = np.random.default_rng([25, li, int(pname == "second"), int(ref == "common"), int(pair == "drought_peak")])
                    ge = sum(hoeffding_d(a0, c0[rng.permutation(n)]) >= hd for _ in range(B))
                    row.update(tau=tau, tau_p=tau_p, hoeffd=hd, hoeffd_p=(ge + 1) / (B + 1))
                rows.append(row)
    print(li, river, village, flush=True)
    return rows

if __name__ == "__main__":
    src = "\n".join("".join(c["source"]) for c in json.load(open("notebooks/drought_to_flood_europe_r1_published.ipynb"))["cells"])
    rivers = ast.literal_eval(re.search(r'rivers\s*=\s*(\[.*?\n\])', src, re.S).group(1))
    jobs = [(i, r["river"], l["village"], l["latitude"], l["longitude"]) for i, (r, l) in enumerate((r, l) for r in rivers for l in r["locations"])]
    with mp.Pool(6) as pool: res = pool.map(cell, jobs)
    df = pd.DataFrame([x for rows in res for x in rows]); df.to_csv(f"{OUT}/copula_reference_check.csv", index=False); print("klaar")
