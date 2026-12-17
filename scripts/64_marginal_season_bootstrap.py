"""Bootstrapinterval voor het marginale deel tegen een seizoensreferentie (C38, 10 december 2026).

Het marginale deel van de copula-analyse is de kans dat de hoogste afvoer in de vier weken na
een droogte boven de drempel komt, min dezelfde kans in een willekeurig venster. Script 48
(variant marginal) rekent het empirisch uit tegen alle vensters en tegen vensters uit dezelfde
maanden als de droogte-eindes (gewogen naar hun maandverdeling). Dit script geeft daar een
95%-bootstrapinterval bij: B keer trekken uit de droogtes met teruglegging, opnieuw het aandeel
na een droogte en de maandgewichten. De referentie (aandeel per maand over alle vensters) blijft
vast, zoals de onconditionele kans in script 22. Definitie als de copula: SRI < -0,5, drempel
0,6915 (ST_COP, FQ_COP in script 48).

Uitvoer in OUT: marginal_season_ci.csv, manifest.yaml.
  uv run --frozen python scripts/64_marginal_season_bootstrap.py
"""
import os, time, platform, importlib.util
import numpy as np, pandas as pd

spec = importlib.util.spec_from_file_location("s48", "scripts/48_coauthor_checks.py")
s48 = importlib.util.module_from_spec(spec); spec.loader.exec_module(s48)

OUT = os.environ.get("OUT", "results/2026-12-10_marginal_season_bootstrap")
B = int(os.environ.get("B", 2000))
LOCS = os.environ.get("LOCS", "")


def main():
    os.makedirs(OUT, exist_ok=True)
    locs = [l for l in s48.locs if not LOCS or any(k.lower() in l[1].lower() for k in LOCS.split(","))]
    rows = []; t0 = time.time()
    for pi, (pname, (b, e)) in enumerate(s48.PERIODS):
        for li, (river, village, lat, lon) in enumerate(locs):
            sri, q, weeks = s48.chain(lat, lon, b, e, 4)
            _, _, dend, _, _ = s48.events(sri, q, weeks, s48.ST_COP, s48.FQ_COP, 4)
            qa = q.values; n = len(qa)
            peak = np.array([np.nanmax(qa[t + 1:t + 5]) if t + 1 < n else np.nan for t in range(n)])
            ok = np.isfinite(peak); exceed = peak > s48.FQ_COP
            months = pd.DatetimeIndex(weeks).month.values
            share_m = np.array([exceed[ok & (months == m)].mean() if (ok & (months == m)).any() else np.nan
                                for m in range(1, 13)])
            share_all = float(exceed[ok].mean())
            post = dend[dend + 1 < n]
            if len(post) < 5:
                rows.append({"period": pname, "river": river, "village": village, "n_droughts": len(post)}); continue
            ex_post = exceed[post].astype(float); mo_post = months[post]

            def stat(idx):
                sp = ex_post[idx].mean()
                w = np.bincount(mo_post[idx], minlength=13)[1:] / len(idx)
                return sp - share_all, sp - float(np.nansum(w * share_m))

            pt = stat(np.arange(len(post)))
            rng = np.random.default_rng([64, li, pi])
            bs = np.array([stat(rng.integers(0, len(post), len(post))) for _ in range(B)])
            lo, hi = np.percentile(bs, [2.5, 97.5], axis=0)
            rows.append({"period": pname, "river": river, "village": village, "n_droughts": len(post),
                         "marginal_all": round(pt[0], 4), "all_lo": round(lo[0], 4), "all_hi": round(hi[0], 4),
                         "marginal_season": round(pt[1], 4), "season_lo": round(lo[1], 4), "season_hi": round(hi[1], 4)})
    r = pd.DataFrame(rows); r.to_csv(f"{OUT}/marginal_season_ci.csv", index=False)
    v = r.dropna(subset=["season_lo"])
    print(f"{len(v)} locatie-periodes, {time.time() - t0:.0f} s")
    for k in ("all", "season"):
        print(f"{k:6s} mediaan {v['marginal_' + k].median():.3f}  interval boven 0: {(v[k + '_lo'] > 0).sum()}  onder 0: {(v[k + '_hi'] < 0).sum()}")
    with open(f"{OUT}/manifest.yaml", "w") as fh:
        fh.write(f"script: scripts/64_marginal_season_bootstrap.py\nB: {B}\ndefinition: SRI < -{s48.ST_COP}, flood quantile {s48.FQ_COP}\n"
                 f"python: {platform.python_version()}\nrows: {len(r)}\ninputs:\n  {s48.DATA}: {s48.sha256(s48.DATA)}\n")


if __name__ == "__main__":
    main()
