"""Tabel 3 voor R3: Monte Carlo-p onder de runblok-nul, drie definities, twee periodes.

Besluiten Floris (CHANGELOG-methodology.md, entry 2026-12-01):
  1   runblok-nul (Metropolis-sampler, 5000 simulaties, script 48)
  2   drie definities: SRI -0,5 / 0,6915, -1 / 0,8413, -1,5 / 0,9332
  8b  Tabel 3 toont alleen de Monte Carlo-toets; de Poisson-toets gaat naar appendix F
  9   de toets is eenzijdig (aandeel simulaties met minstens het waargenomen aantal)
  10  drempel 5%, het toetsniveau wordt in 2.4.1 gemeld
p-waardes op drie significante cijfers, onder 0,001 als "< 0.001".

Leest de drie productiebestanden van script 48 (results/2026-11-26_coauthor_checks/).
Uitvoer in results/2026-12-04_table3_three_definitions/:
  table3.csv    per locatie, periode en definitie: droogtes, waargenomen, verwacht, ratio, p
  table3.md     de tabel voor het manuscript met Engels bijschrift
  summary.md    tellingen per definitie en periode, per rivier
  manifest.yaml

Draaien vanuit de repo-root:
  PYTHONPATH=src uv run --frozen python scripts/55_table3_three_definitions.py
"""
import os, hashlib, platform
import pandas as pd

SRC = "results/2026-11-26_coauthor_checks"
# Besluit 7 december 2026: de cellen met het exacte floodniveau (script 56). FLOODLEVEL=rounded
# leest de afgeronde productieruns van 3 en 4 december, voor het reproduceren van de oude tabel.
EX = "" if os.environ.get("FLOODLEVEL", "exact") == "rounded" else "_exact"
DEFS = (("mild", 0.5, "0.6915", f"{SRC}/block_sri0.5_mcmc{EX}.csv"),
        ("moderate", 1.0, "0.8413", f"{SRC}/block_mcmc.csv"),
        ("severe", 1.5, "0.9332", f"{SRC}/block_sri1.5_fq0.9332_mcmc{EX}.csv"))
# Besluit Floris 10 december 2026 (A2): de maandgestratificeerde runblok-nul wordt de hoofdtoets
# (size 3,9 tot 4,5%, script 62). NULL=month leest de seizoensruns van script 59.
NULL = os.environ.get("NULL", "block")
if NULL == "month":
    _S = "results/2026-12-08_season_runblock"
    DEFS = (("mild", 0.5, "0.6915", f"{_S}/block_month_sri0.5_mcmc.csv"),
            ("moderate", 1.0, "0.8413", f"{_S}/block_month_mcmc.csv"),
            ("severe", 1.5, "0.9332", f"{_S}/block_month_sri1.5_mcmc.csv"))
NULL_TXT = "month-stratified run-block null" if NULL == "month" else "run-block null"
OUT = os.environ.get("OUT", "results/2026-12-07_table3_three_definitions")
ALPHA = 0.05
PLACE = {"Turijn": "Turin", "Turon": "Toruń", "Warchau": "Warsaw", "Straatsburg": "Strasbourg",
         "Krementsjoek": "Kremenchuk", "Rostov - Dov": "Rostov-on-Don", "St. Maurillle": "Saint-Maurille",
         "Pora Wesfalica": "Porta Westfalica", "Krapowice": "Krapkowice", "Scinawa": "Ścinawa",
         "Kostrzyn nad Odra": "Kostrzyn nad Odrą", "Vila Velha de Rodao": "Vila Velha de Ródão",
         "Cermede / Castelmassa": "Castelmassa", "Montelimar": "Montélimar"}
REGULATED = {("Dnieper", "Krementsjoek"), ("Dnieper", "Dnipro"), ("Dnieper", "Cherson"),
             ("Tagus", "Vila Velha de Rodao")}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def cell(p, mark):
    if pd.isna(p):
        return "n/a"
    s = "< 0.001" if p < 0.001 else f"{p:.3g}"
    return (f"**{s}**" if p < ALPHA else s) + ("†" if mark else "")


def main():
    os.makedirs(OUT, exist_ok=True)
    parts = []
    for name, thr, fq, path in DEFS:
        d = pd.read_csv(path)
        assert len(d) == 96 and not d.duplicated(["period", "river", "village"]).any(), path
        d = d[["period", "river", "village", "n_dr", "obs", "expCp", "pCp"]].copy()
        d["definition"], d["order"] = name, range(96)
        parts.append(d)
    m = pd.concat(parts, ignore_index=True)
    m["ratio"] = m.obs / m.expCp
    m["regulated"] = [(r, v) in REGULATED for r, v in zip(m.river, m.village)]
    m = m.rename(columns={"n_dr": "droughts", "obs": "observed", "expCp": "expected", "pCp": "p"})
    m[["river", "village", "regulated", "period", "definition", "droughts", "observed", "expected",
       "ratio", "p"]].to_csv(f"{OUT}/table3.csv", index=False)

    # volgorde: rivier alfabetisch, locaties in de volgorde van de productierun (boven- naar benedenstrooms)
    base = parts[0][parts[0].period == "first"].sort_values(["river", "order"], kind="stable")
    w = m.pivot_table(index=["river", "village"], columns=["definition", "period"], values="p",
                      aggfunc="first", dropna=False)
    cols = [(n, per) for n, *_ in DEFS for per in ("first", "second")]
    head = "| River | Site | " + " | ".join(f"{n.capitalize()}, period {1 if per == 'first' else 2}" for n, per in cols) + " |"
    lines = [head, "|---|---|" + "---|" * len(cols)]
    for _, r in base.iterrows():
        reg = (r.river, r.village) in REGULATED
        lines.append("| " + " | ".join([r.river, PLACE.get(r.village, r.village)]
                     + [cell(w.loc[(r.river, r.village), c], reg) for c in cols]) + " |")
    caption = ("Table 3: Monte Carlo p-values of the trigger coincidence test (droughts followed by a "
               "high-flow event within four weeks) per location and period, for the mild (SRI < −0.5, "
               "0.6915 discharge quantile), moderate (SRI < −1, 0.8413) and severe (SRI < −1.5, 0.9332) "
               f"definition. The p-value is the share of 5,000 simulations under the {NULL_TXT} "
               "(Section 2.4.1) with at least the observed number of coincidences. Period 1: 1995–2009; "
               "period 2: 2010–2024. Locations are listed from upstream to downstream. Bold: p < 0.05. "
               "†: locations where the SRI detects very few droughts (Section 3.1); the test is not "
               "informative there. n/a: no droughts or no high-flow events under this definition.")
    open(f"{OUT}/table3.md", "w").write(caption + "\n\n" + "\n".join(lines) + "\n")

    S = []
    for name, thr, fq, _ in DEFS:
        for per in ("first", "second"):
            x = m[(m.definition == name) & (m.period == per)]
            t = x[x.p.notna()]
            S.append(f"- {name} (SRI −{thr:g} / {fq}), {per}: p < 0.05 in {int((t.p < ALPHA).sum())} van {len(t)} "
                     f"toetsbare cellen ({int((t[~t.regulated].p < ALPHA).sum())} van {int((~t.regulated).sum())} "
                     f"zonder de gemarkeerde locaties); gepoolde ratio {t.observed.sum() / t.expected.sum():.2f}; "
                     f"ratio < 1 in {int((t.ratio < 1).sum())}")
    S.append("- per rivier, significante locaties bij de milde definitie (periode 1, periode 2):")
    x = m[m.definition == "mild"]
    for r, g in x.groupby("river"):
        S.append(f"  - {r}: {int(((g.period == 'first') & (g.p < ALPHA)).sum())}, "
                 f"{int(((g.period == 'second') & (g.p < ALPHA)).sum())}")
    open(f"{OUT}/summary.md", "w").write("# Tabel 3, drie definities onder de runblok-nul\n\n" + "\n".join(S) + "\n")
    with open(f"{OUT}/manifest.yaml", "w") as fh:
        fh.write(f"script: scripts/55_table3_three_definitions.py\npython: {platform.python_version()}\ninputs:\n"
                 + "".join(f"  {p}: {sha256(p)}\n" for *_, p in DEFS))
    print("\n".join(S))


if __name__ == "__main__":
    main()
