"""Variant naast de runblok-nul (12 december 2026, onderzoek naar de maandnul): wat geeft de
toets als de beschikbare weken niet van de waargenomen floodreeks afhangen?

Hoofdtoets (script 48, VARIANT=block): een floodblok mag starten in een week die niet op
een WAARGENOMEN floodweek volgt (en binnen zijn laag: buiten of in een droogteweek).
Daardoor hangt de verzameling beschikbare weken af van waar de floods in werkelijkheid
lagen. In natte maanden blijven dan vooral de waargenomen startweken en de weken vlak na
een droogte over (script 65), en reeksen die uit de nul zelf zijn getrokken worden door
dezelfde toets verworpen (script 69, m = 0).

Variant hier: dezelfde blokken, dezelfde lagen (start buiten een droogte blijft buiten,
start in een droogteweek blijft erin), dezelfde sampler, geen overlap, maar ELKE week
van de laag is beschikbaar. De nul is dan een echte permutatienul: de beschikbare weken
zijn voor elke plaatsing gelijk. Dit is een verkenning, geen besluit; de hoofdtoets
blijft ongewijzigd.

  LEVEL=0.5|1.0|1.5  NULL=month|none  FLOOD_REF=week (optioneel)  PART=a:b  NSIM (standaard 2000)  sweeps 1200

Uitvoer: results/2026-12-12_block_null_free_candidates/free_<null>_sri<level>[_fweek]_l<a>-<b>.csv

  LEVEL=0.5 NULL=month PART=0:6 uv run --frozen python scripts/70_block_null_free_candidates.py
"""
import os, importlib.util, time
OUT = "results/2026-12-12_block_null_free_candidates"
os.environ["OUT"] = OUT; os.environ["VARIANT"] = "block"
spec = importlib.util.spec_from_file_location("cc", "scripts/48_coauthor_checks.py")
cc = importlib.util.module_from_spec(spec); spec.loader.exec_module(cc)
import numpy as np, pandas as pd
from scipy.stats import norm

NULL = os.environ.get("NULL", "month"); ST = float(os.environ.get("LEVEL", 0.5)); FQ = float(norm.cdf(ST))
A, B = (int(x) for x in os.environ.get("PART", "0:48").split(":"))
NSIM = int(os.environ.get("NSIM", 2000)); SWEEPS = 1200; W = 4
FW = "_fweek" if os.environ.get("FLOOD_REF") == "week" else ""    # FLOOD_REF=week: floods per kalenderweek gestandaardiseerd (script 48)

rows = []
for pi, (pname, (b, e)) in enumerate(cc.PERIODS):
    for li, (river, village, lat, lon) in list(enumerate(cc.locs))[A:B]:
        t1 = time.time()
        sri, q, weeks = cc.chain(lat, lon, b, e, W); n = len(weeks)
        isd, isf, dend, fst, runs = cc.events(sri, q, weeks, ST, FQ, W)
        if len(dend) == 0 or len(fst) == 0: continue
        obs = cc.count(dend, np.sort(fst), W)
        tail_ok = np.zeros(n, bool); tail_ok[:max(0, n - W)] = True
        c1 = np.where(~isd & tail_ok)[0]; c2 = np.where(isd & tail_ok)[0]      # zonder de regel "niet na een waargenomen floodweek"
        rng = np.random.default_rng([70, li, pi, int(ST * 10), 1 if NULL == "month" else 0])
        groups = pd.DatetimeIndex(weeks).month.values if NULL == "month" else None
        try:
            p, exp, info, split, sims = cc.sim_block_mcmc(dend, fst, runs, isd, c1, c2, NSIM, rng, obs, W, n, sweeps=SWEEPS, groups=groups)
        except RuntimeError as err:
            rows.append(dict(null=NULL, level=ST, period=pname, river=river, village=village, n_dr=len(dend), n_onsets=len(fst), obs=obs, note=str(err)))
            continue
        rows.append(dict(null=NULL, level=ST, period=pname, river=river, village=village, n_dr=len(dend), n_onsets=len(fst),
                         n_cand1=len(c1), n_cand2=len(c2), obs=obs, exp=round(exp, 2), sd=round(float(sims.std()), 2),
                         p=round(p, 5), p_lo=round(float(np.mean(sims <= obs)), 5),
                         note=info.split("; spoor")[0], trace=info.split("spoor ")[-1], seconds=round(time.time() - t1, 1)))
        pd.DataFrame(rows).to_csv(f"{OUT}/free_{NULL}_sri{ST:g}{FW}_l{A}-{B}.csv", index=False)
        print(pname, village, obs, round(exp, 2), round(p, 4), flush=True)
print("klaar")
