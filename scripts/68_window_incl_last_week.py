"""Doorrekening (12 december 2026, akkoord Floris): wat doet de toets als een floodstart in
de laatste droogteweek ook als overgang telt?

Hoofdtoets: overgang als een flood start in (e, e + 4], e de laatste droogteweek.
Variant hier: start in [e, e + 4]. Bij het milde niveau begint de flood bij 5% van de
droogtes in de laatste droogteweek zelf (script 67).

De nul verandert niet: dezelfde sampler, dezelfde kandidaatweken, dezelfde seed als de
productierun (script 59 voor de maandnul), dus dezelfde plaatsingen. Per plaatsing
worden beide tellingen gedaan. De telling met het venster van de hoofdtoets hoort de
productiewaarde te reproduceren; dat is de controle.

  NULL=month  maandgestratificeerde runblok-nul, 5000 ketens, 1200 sweeps (als productie)
  NULL=none   runblok-nul zonder maandbeperking, 2000 ketens, 1200 sweeps
  PART=a:b    locaties a tot b (parallelle delen)

Uitvoer: results/2026-12-12_window_incl_last_week/incl_<null>_l<a>-<b>.csv

  NULL=month PART=0:6 uv run --frozen python scripts/68_window_incl_last_week.py
"""
import os, importlib.util, time
OUT = "results/2026-12-12_window_incl_last_week"
os.environ["OUT"] = OUT; os.environ["VARIANT"] = "block"
spec = importlib.util.spec_from_file_location("cc", "scripts/48_coauthor_checks.py")
cc = importlib.util.module_from_spec(spec); spec.loader.exec_module(cc)
import numpy as np, pandas as pd
from scipy.stats import norm

NULL = os.environ.get("NULL", "month")
A, B = (int(x) for x in os.environ.get("PART", "0:48").split(":"))
W = 4; ST = 0.5; FQ = float(norm.cdf(ST))
NSIM = int(os.environ.get("NSIM", 5000 if NULL == "month" else 2000)); SWEEPS = 1200

rows = []
for pi, (pname, (b, e)) in enumerate(cc.PERIODS):
    for li, (river, village, lat, lon) in list(enumerate(cc.locs))[A:B]:
        t1 = time.time()
        sri, q, weeks = cc.chain(lat, lon, b, e, W); n = len(weeks)
        isd, isf, dend, fst, runs = cc.events(sri, q, weeks, ST, FQ, W)
        if len(dend) == 0 or len(fst) == 0: continue
        obs = cc.count(dend, np.sort(fst), W); obs_incl = cc.count(dend - 1, np.sort(fst), W + 1)
        tail_ok = np.zeros(n, bool); tail_ok[:max(0, n - W)] = True
        prevf = np.concatenate([[False], isf[:-1]])
        candA = np.where(tail_ok)[0]
        c1 = np.where(~isd & ~prevf & tail_ok)[0]; c2 = np.where(isd & ~prevf & tail_ok)[0]
        rng = np.random.default_rng([48, li, pi, 9, W])          # als de productierun
        cc.sim_pass(dend, candA, np.empty(0, int), len(fst), 0, NSIM, rng, obs, W)
        groups = pd.DatetimeIndex(weeks).month.values if NULL == "month" else None
        p, exp, info, split, sims, pos = cc.sim_block_mcmc(dend, fst, runs, isd, c1, c2, NSIM, rng, obs, W, n, sweeps=SWEEPS, groups=groups, return_pos=True)
        srt = np.sort(pos, axis=1)
        s_in = np.array([cc.count(dend - 1, srt[r], W + 1) for r in range(NSIM)])
        rows.append(dict(null=NULL, period=pname, river=river, village=village, n_dr=len(dend), n_onsets=len(fst),
                         obs=obs, exp=round(exp, 2), p=round(p, 5), p_lo=round(float(np.mean(sims <= obs)), 5), sd=round(float(sims.std()), 2),
                         obs_incl=obs_incl, exp_incl=round(float(s_in.mean()), 2), p_incl=round(float(np.mean(s_in >= obs_incl)), 5),
                         p_incl_lo=round(float(np.mean(s_in <= obs_incl)), 5), sd_incl=round(float(s_in.std()), 2),
                         note=info.split("; spoor")[0], seconds=round(time.time() - t1, 1)))
        pd.DataFrame(rows).to_csv(f"{OUT}/incl_{NULL}_l{A}-{B}.csv", index=False)
        print(pname, village, obs, round(exp, 2), obs_incl, round(float(s_in.mean()), 2), flush=True)
print("klaar")
