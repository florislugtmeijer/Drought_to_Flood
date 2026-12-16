"""Proef 16 december 2026: ECA met absolute droogtes (script 48, DROUGHT_REF=all) naast de
SRI-definitie, Po en Ebro, drie niveaus, runblok-nul met en zonder maandrestrictie.
Schrijft comparison.csv en pooled.csv in OUT.

  uv run --frozen python scripts/73_absolute_drought_report.py
"""
import os
import pandas as pd

OUT = os.environ.get("OUT", "results/2026-12-16_absolute_drought_po_ebro")
S1, S2 = "results/2026-11-26_coauthor_checks", "results/2026-12-08_season_runblock"
T = {"mild": "_sri0.5", "moderate": "", "severe": "_sri1.5"}
SRI = {("none", "mild"): f"{S1}/block_sri0.5_mcmc_exact.csv", ("none", "moderate"): f"{S1}/block_mcmc.csv",
       ("none", "severe"): f"{S1}/block_sri1.5_fq0.9332_mcmc_exact.csv",
       **{("month", l): f"{S2}/block_month{t}_mcmc.csv" for l, t in T.items()}}
ABS = {(n, l): f"{OUT}/block{'_month' if n == 'month' else ''}{t}_mcmc_dabs.csv" for n in ("none", "month") for l, t in T.items()}

fr = []
for kind, files in (("sri", SRI), ("abs", ABS)):
    for (null, level), p in files.items():
        x = pd.read_csv(p); x = x[x.river.isin(["Po", "Ebro"])]
        x = x[["period", "river", "village", "n_dr", "n_fl_starts", "obs", "expCp", "pCp", "pCp_lo", "note"]].copy()
        x["definition"], x["null"], x["level"] = kind, null, level
        fr.append(x)
a = pd.concat(fr); a["ratio"] = (a.obs / a.expCp).round(3)
assert len(a) == 2 * 2 * 3 * 12, len(a)
a.to_csv(f"{OUT}/comparison.csv", index=False)
g = a.groupby(["river", "level", "null", "definition", "period"], sort=False)
p = g.agg(n_dr=("n_dr", "sum"), obs=("obs", "sum"), exp=("expCp", "sum"),
          sig_more=("pCp", lambda s: int((s < 0.05).sum())), sig_fewer=("pCp_lo", lambda s: int((s < 0.05).sum())),
          untestable=("pCp", lambda s: int(s.isna().sum()))).reset_index()
p["ratio"] = (p.obs / p.exp).round(2)
p.to_csv(f"{OUT}/pooled.csv", index=False)
print(p.to_string(index=False))
print(a[a.note.str.contains("niet|losgelaten|past", na=False)][["definition", "null", "level", "period", "village", "note"]].to_string(index=False))
