"""U4, vraag C44 van een co-auteur: is de droogte-naar-flood-koppeling veranderd tussen de periodes?

De tekst zegt nu alleen dat het aantal significante locaties gelijk is. Dit
script toetst het verschil per locatie en gepoold, op de hoofddefinitie
(SRI < -1, floodniveau 0,8413) uit de C'-run van 30 oktober, en op de variant
met drempels uit de volle 30 jaar (script 48, VARIANT=common).

Per locatie twee toetsen:
  1. Fisher exact op de 2x2-tabel droogtes gevolgd / niet gevolgd maal periode:
     is het aandeel droogtes dat door een flood wordt gevolgd veranderd?
  2. verschil van de ratio's obs/exp onder C' tussen de periodes, met een
     normale benadering van de standaardfout (binomiaal per droogte,
     se = sqrt(n p (1-p)) / exp). Benadering, geen exacte toets; de
     nulverdelingen van de simulaties zijn niet bewaard.
Gepoold over de 44 locaties zonder reguleringsmarkering: dezelfde twee toetsen
op de sommen.

Uitvoer in results/2026-11-26_coauthor_checks/: period_change_<bron>.csv en
period_change_summary.md.

  uv run --frozen python scripts/49_period_change_test.py
"""
import os
import numpy as np, pandas as pd
from scipy.stats import fisher_exact, norm

OUT = "results/2026-11-26_coauthor_checks"
SOURCES = {"main": os.environ.get("MAIN", "results/2026-10-30_eca_cprime_strict/grid.csv"),
           "common": os.environ.get("COMMON", f"{OUT}/common.csv")}
REGULATED = {("Dnieper", "Krementsjoek"), ("Dnieper", "Dnipro"), ("Dnieper", "Cherson"), ("Tagus", "Vila Velha de Rodao")}


def tests(n1, o1, e1, n2, o2, e2):
    p_f = fisher_exact([[o1, n1 - o1], [o2, n2 - o2]])[1]
    r1, r2 = o1 / e1, o2 / e2
    p1, p2 = o1 / n1, o2 / n2
    se = np.sqrt(n1 * p1 * (1 - p1) / e1 ** 2 + n2 * p2 * (1 - p2) / e2 ** 2)
    z = (r1 - r2) / se if se > 0 else np.nan
    return p_f, r1, r2, r1 - r2, 2 * norm.sf(abs(z)) if np.isfinite(z) else np.nan


def main():
    os.makedirs(OUT, exist_ok=True); lines = ["# Verandering tussen de periodes (U4, C44)\n"]
    for name, path in SOURCES.items():
        if not os.path.exists(path):
            lines.append(f"- {name}: {path} ontbreekt nog\n"); continue
        g = pd.read_csv(path)
        if "sri_threshold" in g: g = g[(g.sri_threshold == 1.0)]
        g = g[g.pCp.notna() & (g.pCp != "")].copy(); g["pCp"] = g.pCp.astype(float)
        a = g[g.period == "first"].set_index(["river", "village"]); b = g[g.period == "second"].set_index(["river", "village"])
        rows = []
        for key in a.index.intersection(b.index):
            x, y = a.loc[key], b.loc[key]
            if min(x.n_dr, y.n_dr) == 0: continue
            pf, r1, r2, dr, pz = tests(int(x.n_dr), int(x.obs), float(x.expCp), int(y.n_dr), int(y.obs), float(y.expCp))
            rows.append({"river": key[0], "village": key[1], "regulated": key in REGULATED,
                         "n1": int(x.n_dr), "obs1": int(x.obs), "share1": round(x.obs / x.n_dr, 3), "ratio1": round(r1, 3), "p1": x.pCp,
                         "n2": int(y.n_dr), "obs2": int(y.obs), "share2": round(y.obs / y.n_dr, 3), "ratio2": round(r2, 3), "p2": y.pCp,
                         "p_fisher_share": round(pf, 4), "ratio_diff": round(dr, 3), "p_ratio_diff_approx": round(pz, 4)})
        t = pd.DataFrame(rows).sort_values(["river", "village"]); t.to_csv(f"{OUT}/period_change_{name}.csv", index=False)
        free = t[~t.regulated]
        n1, o1, e1 = free.n1.sum(), free.obs1.sum(), (free.obs1 / free.ratio1).sum()
        n2, o2, e2 = free.n2.sum(), free.obs2.sum(), (free.obs2 / free.ratio2).sum()
        pf, r1, r2, dr, pz = tests(n1, o1, e1, n2, o2, e2)
        sig_f = int((free.p_fisher_share < 0.05).sum()); sig_z = int((free.p_ratio_diff_approx < 0.05).sum())
        up = int((free.ratio_diff < 0).sum())
        lines.append(f"## Bron {name}: {path}\n")
        lines.append(f"- {len(free)} locaties zonder reguleringsmarkering; verwacht bij toeval 5 procent, dus {0.05*len(free):.1f} significant")
        lines.append(f"- Fisher op het aandeel gevolgde droogtes: {sig_f} locaties met p < 0,05")
        lines.append(f"- verschil van de ratio's onder C' (benadering): {sig_z} locaties met p < 0,05; ratio hoger in periode 2 bij {up} van {len(free)}")
        lines.append(f"- gepoold: aandeel gevolgd {o1/n1:.3f} ({o1} van {n1}) tegen {o2/n2:.3f} ({o2} van {n2}), Fisher p = {pf:.3g}; "
                     f"ratio {r1:.3f} tegen {r2:.3f}, verschil {dr:+.3f}, p = {pz:.3g}")
        lines.append(f"- mediaan ratio per locatie: {free.ratio1.median():.2f} tegen {free.ratio2.median():.2f}\n")
        sig = free[(free.p_fisher_share < 0.05) | (free.p_ratio_diff_approx < 0.05)]
        if len(sig):
            lines.append("| rivier | locatie | aandeel 1 | aandeel 2 | ratio 1 | ratio 2 | p Fisher | p ratio |\n|---|---|---|---|---|---|---|---|")
            for _, r in sig.iterrows():
                lines.append(f"| {r.river} | {r.village} | {r.share1} | {r.share2} | {r.ratio1} | {r.ratio2} | {r.p_fisher_share} | {r.p_ratio_diff_approx} |")
            lines.append("")
    open(f"{OUT}/period_change_summary.md", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
