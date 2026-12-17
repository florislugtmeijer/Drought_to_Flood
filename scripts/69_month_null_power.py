"""Stap 2 van het onderzoek naar de maandgestratificeerde runblok-nul (12 december 2026,
akkoord Floris): vindt de toets een verband binnen het seizoen als het er is?

Opzet per cel (locatie en periode, mild niveau):

  1. Basisreeksen zonder verband. REPS trekkingen uit de maandnul zelf (droogtes vast,
     floods als blokken herplaatst binnen hun kalendermaand; sampler uit script 48,
     1500 sweeps). Elke trekking is een floodreeks waarin het seizoen en de
     blokstructuur kloppen en er per constructie geen verband binnen het seizoen is.
  2. Een bekend verband inbouwen. Een floodblok dat niet in het venster na een
     droogte begint, wordt binnen zijn eigen kalendermaand verplaatst naar een week
     in het venster (e, e + 4] van een droogte die nog geen overgang had. Zo komen er
     m overgangen bij, met m = 0, 3%, 6% en 12% van het aantal in de basisreeks.
  3. De toets precies zoals op echte data: floodweken, kandidaatweken en lagen opnieuw
     afgeleid uit de (verplaatste) floodreeks, daarna de maandnul (NT ketens, SW
     sweeps, start in de aangeboden opstelling).

Uitkomsten: bij m = 0 het aandeel p < 0,05 (de size in de echte configuratie, met
droogtes en floods die elkaar uitsluiten); bij m > 0 het onderscheidend vermogen; en
het deel van het ingebouwde overschot dat de toets terugziet als waargenomen min
verwacht (bij 1 gaat er niets verloren, lager betekent dat de nul een deel opneemt).

Uitvoer: results/2026-12-12_month_null_power/power_<periode>_<dorp>.csv

  CELL="first|Rio Mau" uv run --frozen python scripts/69_month_null_power.py
"""
import os, importlib.util, time
OUT = "results/2026-12-12_month_null_power"
os.environ["OUT"] = OUT; os.environ["VARIANT"] = "block"
spec = importlib.util.spec_from_file_location("cc", "scripts/48_coauthor_checks.py")
cc = importlib.util.module_from_spec(spec); spec.loader.exec_module(cc)
import numpy as np, pandas as pd
from scipy.stats import norm

CELL = os.environ.get("CELL", "first|Rio Mau")
REPS = int(os.environ.get("REPS", 100)); NT = int(os.environ.get("NT", 500)); SW = int(os.environ.get("SW", 300))
FRACS = (0.0, 0.03, 0.06, 0.12)
W = 4; ST = 0.5; FQ = float(norm.cdf(ST))


def flood_mask(fst, L, n):
    isf = np.zeros(n + int(L.max()) + 2, bool)
    for x, l in zip(fst, L): isf[x:x + l] = True
    return isf[:n]


def plant(fst, L, dend, isd, mon, n, m, rng):
    """Verplaats tot m blokken naar het venster van een droogte zonder overgang, binnen de
    kalendermaand van het blok. Geeft de nieuwe starts en het aantal verplaatsingen."""
    fst = fst.copy(); moved = 0
    PAD = n + int(L.max()) + 8
    occ = np.zeros(PAD, bool)
    for x, l in zip(fst, L): occ[x:x + l + 1] = True
    while moved < m:
        fs = np.sort(fst)
        has = (np.searchsorted(fs, dend + W, side="right") - np.searchsorted(fs, dend, side="right")) > 0
        hitw = np.zeros(n + W + 1, bool)
        for e in dend: hitw[e + 1:e + W + 1] = True
        free_dr = dend[~has]
        blocks = [j for j in rng.permutation(len(fst)) if not isd[fst[j]] and not hitw[fst[j]]]
        done = False
        for j in blocks:
            occ[fst[j]:fst[j] + L[j] + 1] = False
            for e in rng.permutation(free_dr):
                xs = [x for x in range(e + 1, e + W + 1) if x <= n - 1 - W and mon[x] == mon[fst[j]] and not isd[x]
                      and not occ[x:x + L[j] + 1].any() and not occ[x - 1]]
                if xs:
                    fst[j] = int(xs[rng.integers(len(xs))]); done = True; break
            occ[fst[j]:fst[j] + L[j] + 1] = True
            if done: break
        if not done: break
        moved += 1
    return fst, moved


def main():
    pname, key = CELL.split("|")
    pi = [p[0] for p in cc.PERIODS].index(pname); b, e = cc.PERIODS[pi][1]
    li, (river, village, lat, lon) = next((i, l) for i, l in enumerate(cc.locs) if key.lower() in l[1].lower())
    sri, q, weeks = cc.chain(lat, lon, b, e, W); n = len(weeks)
    isd, isf, dend, fst, runs = cc.events(sri, q, weeks, ST, FQ, W)
    L = np.asarray(runs, int); mon = pd.DatetimeIndex(weeks).month.values
    tail_ok = np.zeros(n, bool); tail_ok[:max(0, n - W)] = True
    prevf = np.concatenate([[False], isf[:-1]])
    c1 = np.where(~isd & ~prevf & tail_ok)[0]; c2 = np.where(isd & ~prevf & tail_ok)[0]
    rng = np.random.default_rng([69, li, pi])
    obs0 = cc.count(dend, np.sort(fst), W)
    _, exp0, info0, _, _, pos = cc.sim_block_mcmc(dend, fst, runs, isd, c1, c2, REPS, rng, obs0, W, n, sweeps=1500, init="observed", groups=mon, return_pos=True)
    rows = []; t0 = time.time()
    for r in range(REPS):
        base = pos[r].astype(int); obs_base = cc.count(dend, np.sort(base), W)
        for f in FRACS:
            m = 0 if f == 0 else max(1, int(round(f * obs_base)))
            f_new, moved = plant(base, L, dend, isd, mon, n, m, rng)
            obs = cc.count(dend, np.sort(f_new), W)
            isf_r = flood_mask(f_new, L, n); prevf_r = np.concatenate([[False], isf_r[:-1]])
            c1_r = np.where(~isd & ~prevf_r & tail_ok)[0]; c2_r = np.where(isd & ~prevf_r & tail_ok)[0]
            p, exp, info, _, sims = cc.sim_block_mcmc(dend, f_new, L, isd, c1_r, c2_r, NT, rng, obs, W, n, sweeps=SW, init="observed", groups=mon)
            rows.append(dict(period=pname, river=river, village=village, rep=r, frac=f, target=m, moved=moved, obs_base=obs_base,
                             obs=obs, exp=round(exp, 2), sd=round(float(sims.std()), 2), p=round(p, 4),
                             p_lo=round(float(np.mean(sims <= obs)), 4)))
        if r % 10 == 9 or r == REPS - 1:
            pd.DataFrame(rows).to_csv(f"{OUT}/power_{pname}_{village.replace(' ', '_').replace('/', '')}.csv", index=False)
            print(r + 1, round((time.time() - t0) / 60, 1), "min", flush=True)
    print("klaar", CELL)


if __name__ == "__main__":
    main()
