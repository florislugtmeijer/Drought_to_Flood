"""Stap 1 van het onderzoek naar de maandgestratificeerde runblok-nul (12 december 2026,
vraag Floris): mengt de sampler, of blijven de ketens bij de waargenomen opstelling
hangen? In de productierun (script 59) starten alle ketens van de maandnul in de
waargenomen opstelling ("start seq niet mogelijk"), zodat de controle met twee
starthelften daar ontbreekt.

Twee controles, beide met de sampler uit scripts/48_coauthor_checks.py zelf
(cc.sim_block_mcmc, geen kopie):

  MODE=exact  Kleine kunstmatige gevallen waarin alle geldige opstellingen zijn uit te
              tellen. De verwachting en de verdeling van de sampler (met maandgroepen)
              naast de uitgetelde uniforme verdeling.
  MODE=long   Echte cel (CELL = "periode|dorp"), mild niveau, maandnul: 1000 ketens,
              12000 sweeps (productie: 1200). Verwachting op acht tussenpunten naast
              de productiewaarde, en aan het eind het aandeel floodstarts dat nog op
              een waargenomen startweek staat, naast wat een goed gemengde keten
              ongeveer geeft (blokken gedeeld door kandidaatweken in de eigen maand).

Uitvoer: results/2026-12-12_month_null_convergence/exact.csv en long_<cel>.csv

  MODE=exact uv run --frozen python scripts/66_month_null_convergence.py
  MODE=long CELL="first|Rio Mau" uv run --frozen python scripts/66_month_null_convergence.py
"""
import os, itertools, importlib.util, time
OUT = "results/2026-12-12_month_null_convergence"
os.environ["OUT"] = OUT; os.environ["VARIANT"] = "block"
spec = importlib.util.spec_from_file_location("cc", "scripts/48_coauthor_checks.py")
cc = importlib.util.module_from_spec(spec); spec.loader.exec_module(cc)
import numpy as np, pandas as pd
from scipy.stats import norm

MODE = os.environ.get("MODE", "exact")
CELL = os.environ.get("CELL", "first|Rio Mau")
W = 4
ST, FQ = 0.5, float(norm.cdf(0.5))
NSIM_LONG, SWEEPS_LONG = int(os.environ.get("NSIM_LONG", 1000)), int(os.environ.get("SWEEPS_LONG", 12000))


def exact_case(seed, n, n_blocks, n_dr, n_groups):
    """Een klein kunstmatig geval: uitgetelde uniforme verdeling naast de sampler."""
    rng = np.random.default_rng([66, 1, seed])
    groups = np.repeat(np.arange(n_groups), int(np.ceil(n / n_groups)))[:n]
    isd = np.zeros(n, bool); dend = np.sort(rng.choice(np.arange(2, n - W - 2), n_dr, replace=False))
    for e in dend: isd[max(0, e - 1):e + 1] = True          # droogtes van twee weken, eindigend in e
    tail_ok = np.zeros(n, bool); tail_ok[:n - W] = True
    c1 = np.where(~isd & tail_ok)[0]; c2 = np.where(isd & tail_ok)[0]
    # waargenomen opstelling: blokken zonder overlap, start buiten een droogte
    L = rng.integers(1, 3, n_blocks)
    while True:
        fst = np.sort(rng.choice(c1, n_blocks, replace=False))
        if all(fst[i] + L[i] < fst[i + 1] for i in range(n_blocks - 1)): break
    cand = [c1[groups[c1] == groups[x]] for x in fst]
    # uittellen: alle combinaties van kandidaatweken zonder overlap (blok bezet x tot en met x + L)
    counts = []
    for combo in itertools.product(*cand):
        iv = sorted((x, x + L[j]) for j, x in enumerate(combo))
        if all(iv[i][1] < iv[i + 1][0] for i in range(len(iv) - 1)):
            counts.append(cc.count(dend, np.sort(np.array(combo)), W))
    counts = np.array(counts); obs = cc.count(dend, fst, W)
    p, exp, info, split, sims = cc.sim_block_mcmc(dend, fst, L, isd, c1, c2, 20000, rng, obs, W, n, sweeps=400, init="observed", groups=groups)
    se = sims.std() / np.sqrt(len(sims))
    return dict(case=seed, weeks=n, blocks=n_blocks, droughts=n_dr, groups=n_groups, configurations=len(counts), obs=obs,
                exp_exact=round(float(counts.mean()), 4), exp_mcmc=round(exp, 4), se_mcmc=round(float(se), 4),
                z=round(float((exp - counts.mean()) / se), 2),
                p_exact=round(float(np.mean(counts >= obs)), 4), p_mcmc=round(p, 4),
                sd_exact=round(float(counts.std()), 3), sd_mcmc=round(float(sims.std()), 3))


def long_cell(cell):
    pname, key = cell.split("|")
    pi = [p[0] for p in cc.PERIODS].index(pname); b, e = cc.PERIODS[pi][1]
    li, (river, village, lat, lon) = next((i, l) for i, l in enumerate(cc.locs) if key.lower() in l[1].lower())
    sri, q, weeks = cc.chain(lat, lon, b, e, W); n = len(weeks)
    isd, isf, dend, fst, runs = cc.events(sri, q, weeks, ST, FQ, W)
    obs = cc.count(dend, np.sort(fst), W)
    tail_ok = np.zeros(n, bool); tail_ok[:max(0, n - W)] = True
    prevf = np.concatenate([[False], isf[:-1]])
    c1 = np.where(~isd & ~prevf & tail_ok)[0]; c2 = np.where(isd & ~prevf & tail_ok)[0]
    mon = pd.DatetimeIndex(weeks).month.values
    # verwacht aandeel op een waargenomen startweek bij goede menging: per blok het aantal
    # waargenomen starts in zijn maand en laag gedeeld door het aantal kandidaatweken daar
    lay2 = isd[fst]; exp_share = []
    for x, l2 in zip(fst, lay2):
        c = c2 if l2 else c1; cm = c[mon[c] == mon[int(x)]]
        if len(cm) == 0: cm = c
        exp_share.append(np.isin(cm, fst).sum() / len(cm))
    # eindposities opvangen via de telfunctie (de laatste NSIM aanroepen zijn de eindtoestanden)
    seen = []; orig = cc.count
    def spy(d_, rf, W_):
        seen.append(np.array(rf)); return orig(d_, rf, W_)
    cc.count = spy
    rng = np.random.default_rng([66, 2, li, pi])
    t0 = time.time()
    p, exp, info, split, sims = cc.sim_block_mcmc(dend, fst, runs, isd, c1, c2, NSIM_LONG, rng, obs, W, n, sweeps=SWEEPS_LONG, init="observed", groups=mon)
    cc.count = orig
    final = seen[-NSIM_LONG:]
    on_obs = float(np.mean([np.isin(f, fst).mean() for f in final]))
    prod = pd.read_csv("results/2026-12-08_season_runblock/block_month_sri0.5_mcmc.csv")
    pr = prod[(prod.period == pname) & (prod.village == village)].iloc[0]
    row = dict(period=pname, river=river, village=village, blocks=len(fst), obs=obs, exp_production=pr.expCp, p_production=pr.pCp,
               exp_long=round(exp, 2), se_long=round(float(sims.std() / np.sqrt(NSIM_LONG)), 2), p_long=round(p, 4), sd_long=round(float(sims.std()), 2),
               share_on_observed_week=round(on_obs, 3), share_expected_if_mixed=round(float(np.mean(exp_share)), 3),
               chains=NSIM_LONG, sweeps=SWEEPS_LONG, minutes=round((time.time() - t0) / 60, 1), trace=info.split("spoor ")[-1])
    pd.DataFrame([row]).to_csv(f"{OUT}/long_{pname}_{village.replace(' ', '_').replace('/', '')}.csv", index=False)
    print(row)


if __name__ == "__main__":
    if MODE == "exact":
        rows = [exact_case(1, 30, 3, 4, 3), exact_case(2, 36, 4, 5, 3), exact_case(3, 40, 4, 6, 4),
                exact_case(4, 32, 5, 5, 2), exact_case(5, 44, 5, 7, 4), exact_case(6, 28, 4, 5, 2)]
        df = pd.DataFrame(rows); df.to_csv(f"{OUT}/exact.csv", index=False); print(df.to_string())
    else:
        long_cell(CELL)
