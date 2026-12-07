"""Productieruns van de runblok-nul met het exacte floodniveau (besluit Floris, 7 december 2026).

De productieruns bij SRI < -0,5 en < -1,5 gebruikten het floodniveau afgerond op vier
decimalen (0,6915 en 0,9332) in plaats van exact norm.cdf(0,5) en norm.cdf(1,5), zoals
de rest van de code (script 09, 36, 46; de run bij -1 was al exact). Dat verschuift in
17 locaties één floodweek. Die 34 cellen (beide periodes) zijn herberekend met het
exacte niveau: block_sri0.5_exactfq_mcmc.csv (12 cellen) en
block_sri1.5_exactfq_mcmc.csv (22 cellen), script 48 met LOCS.

Dit script vervangt die cellen in de productiebestanden en schrijft het resultaat
onder een nieuwe naam; de afgeronde productiebestanden blijven staan als baseline.

  uv run --frozen python scripts/56_merge_exact_floodlevel.py

Uitvoer in results/2026-11-26_coauthor_checks/: block_sri0.5_mcmc_exact.csv,
block_sri1.5_fq0.9332_mcmc_exact.csv en merge_exact_floodlevel.md (welke cellen,
wat er verschilt, sha256 van in- en uitvoer).
"""
import hashlib
import pandas as pd

SRC = "results/2026-11-26_coauthor_checks"
SETS = (("block_sri0.5_mcmc.csv", "block_sri0.5_exactfq_mcmc.csv", "block_sri0.5_mcmc_exact.csv"),
        ("block_sri1.5_fq0.9332_mcmc.csv", "block_sri1.5_exactfq_mcmc.csv", "block_sri1.5_fq0.9332_mcmc_exact.csv"))
KEY = ["period", "river", "village"]


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    log = ["# Exact floodniveau: 34 cellen vervangen in de productieruns\n"]
    for prod, exact, out in SETS:
        P = pd.read_csv(f"{SRC}/{prod}"); E = pd.read_csv(f"{SRC}/{exact}")
        assert list(P.columns) == list(E.columns)
        assert not P.duplicated(KEY).any() and not E.duplicated(KEY).any()
        P = P.set_index(KEY, drop=False); E = E.set_index(KEY, drop=False)
        assert E.index.isin(P.index).all()
        M = P.copy(); M.loc[E.index] = E
        assert len(M) == len(P)
        M.to_csv(f"{SRC}/{out}", index=False)
        log.append(f"\n## {out}\n\n- productie: {prod} ({sha(f'{SRC}/{prod}')})\n- exact: {exact} ({sha(f'{SRC}/{exact}')})\n"
                   f"- uitvoer: {sha(f'{SRC}/{out}')}\n- vervangen cellen: {len(E)} van {len(P)}\n"
                   f"- waargenomen totaal: {int(P.obs.sum())} -> {int(M.obs.sum())}; verwacht totaal: {P.expCp.sum():.1f} -> {M.expCp.sum():.1f}\n")
        for per in ("first", "second"):
            a, b = P[P.period == per], M[M.period == per]
            log.append(f"- {per}: gepoolde ratio {a.obs.sum() / a.expCp.sum():.4f} -> {b.obs.sum() / b.expCp.sum():.4f}; "
                       f"p < 0,05 in {int((a.pCp < 0.05).sum())} -> {int((b.pCp < 0.05).sum())}\n")
        log.append("\n| periode | rivier | locatie | obs | p | verwacht | floodstarts |\n|---|---|---|---|---|---|---|\n")
        for k in E.index:
            o, n = P.loc[k], E.loc[k]
            log.append(f"| {k[0]} | {k[1]} | {k[2]} | {int(o.obs)} -> {int(n.obs)} | {o.pCp:.4f} -> {n.pCp:.4f} | "
                       f"{o.expCp:.2f} -> {n.expCp:.2f} | {int(o.n_fl_starts)} -> {int(n.n_fl_starts)} |\n")
    open(f"{SRC}/merge_exact_floodlevel.md", "w").write("".join(log))
    print("".join(log))


if __name__ == "__main__":
    main()
