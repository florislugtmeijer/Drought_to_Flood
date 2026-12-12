"""Stap 0 van het onderzoek naar de maandgestratificeerde runblok-nul (12 december 2026,
vraag Floris: is de maandbeperking te streng, en zit er een fout in die we missen?).

Rekent niets opnieuw aan de toets. Bouwt per locatie, periode en niveau dezelfde
events en kandidaatweken op als scripts/48_coauthor_checks.py (VARIANT=block) en
telt de bewegingsruimte van de nul:

  - blokken (floodstarts) en kandidaatweken, over de hele periode en per kalendermaand
  - per blok het aantal kandidaatweken in zijn eigen maand, gedeeld door het aantal
    blokken dat die maand deelt (kandidaten per blok)
  - het aandeel kandidaatweken dat binnen het venster na een droogte-einde ligt
    (trefweek), over de hele periode en in de eigen maand, naast het aandeel van de
    waargenomen floodstarts dat in een trefweek ligt
  - de kalenderverdeling van droogte-eindes en floodstarts (aandeel per maand)
  - de spreiding van de bewaarde simulatieverdelingen met en zonder maandbeperking

Uitvoer: results/2026-12-12_month_null_diagnostics/cells.csv, months.csv, manifest.yaml

  uv run --frozen python scripts/65_month_null_diagnostics.py
"""
import os, sys, importlib.util, glob, platform, subprocess
OUT = "results/2026-12-12_month_null_diagnostics"
os.environ["OUT"] = OUT; os.environ["VARIANT"] = "block"
spec = importlib.util.spec_from_file_location("cc", "scripts/48_coauthor_checks.py")
cc = importlib.util.module_from_spec(spec); spec.loader.exec_module(cc)
import numpy as np, pandas as pd
from scipy.stats import norm

W = 4
LEVELS = (("mild", 0.5), ("moderate", 1.0), ("severe", 1.5))
SIMS = {
    "mild": (["results/2026-11-26_coauthor_checks/sims_block_sri0.5_exactfq_mcmc.npz"], "results/2026-12-08_season_runblock/sims_block_month_sri0.5_mcmc.npz"),
    "moderate": (["results/2026-11-26_coauthor_checks/sims_block_mcmc.npz"], "results/2026-12-08_season_runblock/sims_block_month_mcmc.npz"),
    "severe": (["results/2026-11-26_coauthor_checks/sims_block_sri1.5_exactfq_mcmc.npz"], "results/2026-12-08_season_runblock/sims_block_month_sri1.5_mcmc.npz"),
}


def load_sims(paths):
    out = {}
    for p in ([paths] if isinstance(paths, str) else paths):
        if os.path.exists(p):
            z = np.load(p); out.update({k: z[k] for k in z.files})
    return out


def main():
    cells, months_rows = [], []
    sims = {lv: (load_sims(a), load_sims(b)) for lv, (a, b) in SIMS.items()}
    for pi, (pname, (b, e)) in enumerate(cc.PERIODS):
        for river, village, lat, lon in cc.locs:
            sri, q, weeks = cc.chain(lat, lon, b, e, W)
            n = len(weeks); mon = pd.DatetimeIndex(weeks).month.values
            for lv, st in LEVELS:
                fq = float(norm.cdf(st))
                isd, isf, dend, fst, runs = cc.events(sri, q, weeks, st, fq, W)
                if len(dend) == 0 or len(fst) == 0: continue
                obs = cc.count(dend, np.sort(fst), W)
                tail_ok = np.zeros(n, bool); tail_ok[:max(0, n - W)] = True
                prevf = np.concatenate([[False], isf[:-1]])
                c1 = ~isd & ~prevf & tail_ok; c2 = isd & ~prevf & tail_ok
                # trefweek: week x met een droogte-einde e waarvoor e < x <= e + W
                hit = np.zeros(n + W + 1, bool)
                for d_ in dend: hit[d_ + 1:d_ + W + 1] = True
                hit = hit[:n]
                lay2 = isd[fst]                       # blok hoort bij laag 2 (start in droogteweek)
                per_block_cand, per_block_ratio, per_block_hit_m, per_block_hit_g = [], [], [], []
                for x, l2 in zip(fst, lay2):
                    c = c2 if l2 else c1
                    cm = c & (mon == mon[int(x)])
                    nb = int(np.sum((mon[fst] == mon[int(x)]) & (lay2 == l2)))
                    if cm.sum() == 0: cm = c; nb = int(np.sum(lay2 == l2))
                    per_block_cand.append(int(cm.sum())); per_block_ratio.append(cm.sum() / nb)
                    per_block_hit_m.append(hit[cm].mean()); per_block_hit_g.append(hit[c].mean())
                key = f"{pname}|{river}|{village}"
                so, sm = sims[lv][0].get(key), sims[lv][1].get(key)
                cells.append(dict(level=lv, period=pname, river=river, village=village, n_dr=len(dend), n_blocks=len(fst),
                                  n_cand=int(c1.sum() + c2.sum()), cand_per_block_all=round((c1.sum() + c2.sum()) / len(fst), 2),
                                  cand_in_month_median=float(np.median(per_block_cand)),
                                  cand_per_block_month=round(float(np.mean(per_block_ratio)), 2),
                                  share_blocks_ratio_below_1p5=round(float(np.mean(np.array(per_block_ratio) < 1.5)), 3),
                                  onsets_in_hit=round(float(hit[fst].mean()), 3),
                                  cand_in_hit_all=round(float(np.mean(per_block_hit_g)), 3),
                                  cand_in_hit_month=round(float(np.mean(per_block_hit_m)), 3),
                                  obs=obs,
                                  exp_all=round(float(so.mean()), 2) if so is not None else np.nan,
                                  sd_all=round(float(so.std()), 2) if so is not None else np.nan,
                                  exp_month=round(float(sm.mean()), 2) if sm is not None else np.nan,
                                  sd_month=round(float(sm.std()), 2) if sm is not None else np.nan))
                for m in range(1, 13):
                    months_rows.append(dict(level=lv, period=pname, river=river, village=village, month=m,
                                            weeks=int((mon == m).sum()), drought_weeks=int(isd[mon == m].sum()), flood_weeks=int(isf[mon == m].sum()),
                                            drought_ends=int((mon[dend] == m).sum()), flood_onsets=int((mon[fst] == m).sum()),
                                            cand=int((c1 | c2)[mon == m].sum()), cand_hit=int(((c1 | c2) & hit)[mon == m].sum()),
                                            onsets_hit=int(hit[fst][mon[fst] == m].sum())))
    pd.DataFrame(cells).to_csv(f"{OUT}/cells.csv", index=False)
    pd.DataFrame(months_rows).to_csv(f"{OUT}/months.csv", index=False)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    with open(f"{OUT}/manifest.yaml", "w") as fh:
        fh.write(f"script: scripts/65_month_null_diagnostics.py\nrun_date: 2026-12-12\ngit_commit: {commit}\nwindow: {W}\n"
                 f"levels: SRI < -0.5 / -1 / -1.5, flood quantile norm.cdf(level)\npython: {platform.python_version()}\n"
                 f"inputs:\n  {cc.DATA}: {cc.sha256(cc.DATA)}\n" + "".join(f"  {p}: {cc.sha256(p)}\n" for lv in SIMS for p in SIMS[lv][0] + [SIMS[lv][1]] if os.path.exists(p)))
    print("klaar", len(cells), "cellen")


if __name__ == "__main__":
    main()
