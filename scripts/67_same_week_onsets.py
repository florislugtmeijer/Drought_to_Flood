"""Bij stap 0 van het onderzoek naar de maandnul (12 december 2026): hoeveel droogtes
eindigen terwijl de flood al begonnen is?

De ECA telt een overgang als een flood start in (e, e + W], met e de laatste
droogteweek. Een flood die in de laatste droogteweek zelf start (weekmaximum boven
de flooddrempel terwijl het weekgemiddelde nog onder de droogtedrempel ligt), of die
dan al loopt, valt buiten dat venster. De copulakant telt zulke gevallen wel: daar
gaat het om de piek in de vier weken na de droogte. Dit script telt ze, per locatie
en periode, voor het milde en het matige niveau. Rekent niets aan de toets.

Uitvoer: results/2026-12-12_month_null_diagnostics/same_week_onsets.csv

  uv run --frozen python scripts/67_same_week_onsets.py
"""
import os, importlib.util
OUT = "results/2026-12-12_month_null_diagnostics"
os.environ["OUT"] = OUT; os.environ["VARIANT"] = "block"
spec = importlib.util.spec_from_file_location("cc", "scripts/48_coauthor_checks.py")
cc = importlib.util.module_from_spec(spec); spec.loader.exec_module(cc)
import numpy as np, pandas as pd
from scipy.stats import norm

W = 4
rows = []
for pname, (b, e) in cc.PERIODS:
    for river, village, lat, lon in cc.locs:
        sri, q, weeks = cc.chain(lat, lon, b, e, W); n = len(weeks)
        for lv, st in (("mild", 0.5), ("moderate", 1.0)):
            isd, isf, dend, fst, runs = cc.events(sri, q, weeks, st, float(norm.cdf(st)), W)
            if len(dend) == 0 or len(fst) == 0: continue
            fs = np.sort(fst)
            def has(lo, hi):
                return np.array([np.searchsorted(fs, x + hi, side="right") - np.searchsorted(fs, x + lo, side="left") > 0 for x in dend])
            after = has(1, W)            # de overgang zoals de ECA hem telt
            same = has(0, 0)             # floodstart in de laatste droogteweek
            running = isf[dend]          # floodweek in de laatste droogteweek (start daar of eerder)
            rows.append(dict(level=lv, period=pname, river=river, village=village, n_droughts=len(dend), n_onsets=len(fst),
                             onsets_in_drought_week=int(isd[fst].sum()), onsets_in_last_drought_week=int(np.isin(fst, dend).sum()),
                             drought_weeks=int(isd.sum()),
                             transitions=int(after.sum()), onset_in_last_week=int(same.sum()), onset_in_last_week_only=int((same & ~after).sum()),
                             flood_running_at_end=int(running.sum()), flood_running_at_end_only=int((running & ~after).sum()),
                             transitions_incl_same_week=int((after | same).sum()), transitions_incl_running=int((after | running).sum())))
d = pd.DataFrame(rows); d.to_csv(f"{OUT}/same_week_onsets.csv", index=False)
print(d.groupby(["level", "period"]).sum(numeric_only=True).to_string())
