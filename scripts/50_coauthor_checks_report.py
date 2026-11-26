"""Samenvatting van de controles uit script 48 en 49, naast de basis (C' van 30 oktober).

Leest results/2026-11-26_coauthor_checks/*.csv en de basis
results/2026-10-30_eca_cprime_strict/grid.csv (BASE via de omgeving), en schrijft
summary.md met per variant: aantal significante cellen onder C' en onder de
Poisson-nul A, gepoolde ratio, en de vergelijking per cel met de basis.
Voor shift: het aandeel p < 0,05 (de size van de toets). Voor marginal: de
medianen van het marginale deel tegen alle vensters en tegen seizoensgelijke
vensters.

  uv run --frozen python scripts/50_coauthor_checks_report.py
"""
import os, glob
import numpy as np, pandas as pd

OUT = "results/2026-11-26_coauthor_checks"
BASE = os.environ.get("BASE", "results/2026-10-30_eca_cprime_strict/grid.csv")
REGULATED = {("Dnieper", "Krementsjoek"), ("Dnieper", "Dnipro"), ("Dnieper", "Cherson"), ("Tagus", "Vila Velha de Rodao")}


def load(path):
    g = pd.read_csv(path)
    if "sri_threshold" in g: g = g[g.sri_threshold == 1.0]
    for c in ("pA", "pCp", "expA", "expCp"):
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g["key"] = list(zip(g.period, g.river, g.village))
    g["regulated"] = [(r, v) in REGULATED for r, v in zip(g.river, g.village)]
    return g.set_index("key")


def summarise(g):
    ok = g[g.pCp.notna()]
    out = {}
    for per in ("first", "second"):
        h = ok[ok.period == per]
        out[per] = dict(sigC=int((h.pCp < 0.05).sum()), sigA=int((h.pA < 0.05).sum()), n=len(h),
                        ratioC=h.obs.sum() / h.expCp.sum(), ratioA=h.obs.sum() / h.expA.sum(),
                        n_dr=int(h.n_dr.sum()), obs=int(h.obs.sum()))
    return out


def main():
    base = load(BASE); L = ["# Controles naar aanleiding van de co-auteurs, 26 november 2026\n",
                            "Hoofddefinitie SRI < −1, floodniveau 0,8413, venster 4 weken, nul C′ (10.000 simulaties per cel). "
                            "Basis: `results/2026-10-30_eca_cprime_strict/grid.csv`.\n"]
    sb = summarise(base)
    L.append("## Overzicht per variant\n")
    L.append("| variant | sig C′ p1 | sig C′ p2 | ratio C′ p1 | ratio C′ p2 | sig Poisson p1 | sig Poisson p2 | droogtes p1+p2 | cellen anders dan basis (C′, 5%) |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    L.append(f"| basis (script 37) | {sb['first']['sigC']} | {sb['second']['sigC']} | {sb['first']['ratioC']:.3f} | {sb['second']['ratioC']:.3f} | "
             f"{sb['first']['sigA']} | {sb['second']['sigA']} | {sb['first']['n_dr'] + sb['second']['n_dr']} | – |")
    order = ["block", "window_w1", "window_w2", "window_w3", "window_w6", "season_month", "season_season", "edge", "pool", "common"]
    details = []
    for name in order:
        path = f"{OUT}/{name}.csv"
        if not os.path.exists(path): L.append(f"| {name} | ontbreekt | | | | | | | |"); continue
        g = load(path); s = summarise(g)
        both = g.join(base[["pCp"]], rsuffix="_base", how="inner")
        both = both[both.pCp.notna() & both.pCp_base.notna()]
        flip = both[(both.pCp < 0.05) != (both.pCp_base < 0.05)]
        L.append(f"| {name} | {s['first']['sigC']} | {s['second']['sigC']} | {s['first']['ratioC']:.3f} | {s['second']['ratioC']:.3f} | "
                 f"{s['first']['sigA']} | {s['second']['sigA']} | {s['first']['n_dr'] + s['second']['n_dr']} | {len(flip)} |")
        if len(flip):
            lost = flip[flip.pCp_base < 0.05]; gained = flip[flip.pCp >= 0.05]
            details.append(f"- **{name}**: verliest significantie bij " + (", ".join(f"{k[1]} {k[2]} ({k[0][0]})" for k in lost.index) or "geen")
                           + "; wint bij " + (", ".join(f"{k[1]} {k[2]} ({k[0][0]})" for k in flip[flip.pCp_base >= 0.05].index) or "geen"))
        notes = g[g.note.astype(str).str.contains("past niet|terugval|groep", na=False)]
        if len(notes): details.append(f"  {name}: {len(notes)} cellen met een melding over de kandidaten (zie csv)")
    L.append("\nSig = aantal locaties met p < 0,05 van 48 (toetsbare cellen); ratio = som obs / som verwachting over de 48 locaties.\n")
    L += details
    # per-cel vergelijking seizoen tegen basis
    for name in ("season_month", "season_season"):
        path = f"{OUT}/{name}.csv"
        if os.path.exists(path):
            g = load(path); both = g.join(base[["pCp", "expCp"]], rsuffix="_base", how="inner")
            both = both[both.pCp.notna() & both.pCp_base.notna()]
            d = both.expCp - both.expCp_base
            L.append(f"\n**{name}**: verwachting per cel mediaan {d.median():+.2f} matches tegenover de basis "
                     f"(kwartielen {d.quantile(.25):+.2f} en {d.quantile(.75):+.2f}); p-waarde hoger dan de basis in "
                     f"{int((both.pCp > both.pCp_base).sum())} van {len(both)} cellen.")
    # shift: size
    path = f"{OUT}/shift.csv"
    if os.path.exists(path):
        s = pd.read_csv(path); s = s[s.note == "ok"].copy()
        s["pCp"] = pd.to_numeric(s.pCp); s["pA"] = pd.to_numeric(s.pA)
        L.append("\n## Size van de toets onder onafhankelijkheid (shift, U2)\n")
        L.append(f"- {len(s)} toetsen (48 locaties × 2 periodes × {s.shift_years.nunique()} verschuivingen), 2.000 simulaties per toets")
        L.append(f"- aandeel p < 0,05 onder C′: **{(s.pCp < 0.05).mean():.3f}** (nominaal 0,05); onder de uniforme nul A: {(s.pA < 0.05).mean():.3f}")
        L.append(f"- aandeel p < 0,01 onder C′: {(s.pCp < 0.01).mean():.3f}; p < 0,10: {(s.pCp < 0.10).mean():.3f}")
        L.append(f"- gepoolde ratio obs/exp onder C′ over alle verschoven toetsen: {s.obs.sum() / s.expCp.sum():.3f} (onafhankelijkheid: 1)")
        per = s.groupby("shift_years").apply(lambda h: pd.Series({"sizeC": (h.pCp < 0.05).mean(), "sizeA": (h.pA < 0.05).mean(), "ratioC": h.obs.sum() / h.expCp.sum()}))
        L.append("\n| verschuiving (jaren) | size C′ | size A | ratio C′ |\n|---|---|---|---|")
        for k, r in per.iterrows(): L.append(f"| {k} | {r.sizeC:.3f} | {r.sizeA:.3f} | {r.ratioC:.3f} |")
    parts = sorted(glob.glob(f"{OUT}/shift_month_*.csv"))
    if parts:
        s = pd.concat([pd.read_csv(x) for x in parts]); s = s[s.note.astype(str).str.startswith("ok") | (s.note.astype(str) == "ok")].copy()
        s = s[s.pCp.notna()]; s["pCp"] = pd.to_numeric(s.pCp); s["pA"] = pd.to_numeric(s.pA)
        L.append("\n### Dezelfde size-test met de seizoensgestratificeerde C′ (per kalendermaand)\n")
        L.append(f"- {len(s)} toetsen; aandeel p < 0,05 onder gestratificeerd C′: **{(s.pCp < 0.05).mean():.3f}** (nominaal 0,05); "
                 f"p < 0,01: {(s.pCp < 0.01).mean():.3f}; p < 0,10: {(s.pCp < 0.10).mean():.3f}")
        L.append(f"- gepoolde ratio obs/exp over alle verschoven toetsen: {s.obs.sum() / s.expCp.sum():.3f} (onafhankelijkheid: 1)")
        per = s.groupby("shift_years").apply(lambda h: pd.Series({"size": (h.pCp < 0.05).mean(), "ratio": h.obs.sum() / h.expCp.sum()}))
        L.append("\n| verschuiving (jaren) | size gestratificeerd C′ | ratio |\n|---|---|---|")
        for k, r in per.iterrows(): L.append(f"| {k} | {r['size']:.3f} | {r['ratio']:.3f} |")
        fb = s[s.note.astype(str).str.contains("laag", na=False)]
        L.append(f"\n- toetsen met terugval naar de hele laag (te weinig kandidaten in een maand): {len(fb)}")
    parts = sorted(glob.glob(f"{OUT}/shift_block_*.csv"))
    if parts:
        s = pd.concat([pd.read_csv(x) for x in parts]); s = s[s.pCp.notna()].copy()
        s["pCp"] = pd.to_numeric(s.pCp, errors="coerce"); s = s[s.pCp.notna()]; s["pA"] = pd.to_numeric(s.pA)
        L.append("\n### Dezelfde size-test met de runblok-nul (block)\n")
        L.append(f"- {len(s)} toetsen; aandeel p < 0,05 onder de runblok-nul: **{(s.pCp < 0.05).mean():.3f}** (nominaal 0,05); "
                 f"p < 0,01: {(s.pCp < 0.01).mean():.3f}; p < 0,10: {(s.pCp < 0.10).mean():.3f}")
        L.append(f"- gepoolde ratio obs/exp over alle verschoven toetsen: {s.obs.sum() / s.expCp.sum():.3f} (onafhankelijkheid: 1)")
        per = s.groupby("shift_years").apply(lambda h: pd.Series({"size": (h.pCp < 0.05).mean(), "ratio": h.obs.sum() / h.expCp.sum()}))
        L.append("\n| verschuiving (jaren) | size runblok-nul | ratio |\n|---|---|---|")
        for k, r in per.iterrows(): L.append(f"| {k} | {r['size']:.3f} | {r['ratio']:.3f} |")
        fb = s[s.note.astype(str).str.contains("mislukte", na=False)]
        L.append(f"\n- toetsen met mislukte plaatsingen: {len(fb)}")
    # marginal
    path = f"{OUT}/marginal.csv"
    if os.path.exists(path):
        m = pd.read_csv(path)
        L.append("\n## Marginaal deel met seizoensgelijke referentie (U1, C38; copulakant SRI −0,5, niveau 0,6915)\n")
        L.append(f"- {len(m)} cellen; aandeel vensters na een droogte met piek > 0,6915: mediaan {m.share_post.median():.3f}")
        L.append(f"- tegen alle vensters: marginaal deel mediaan {m.marginal_all.median():+.3f}, positief in {int((m.marginal_all > 0).sum())} cellen")
        L.append(f"- tegen seizoensgelijke vensters: mediaan {m.marginal_season.median():+.3f}, positief in {int((m.marginal_season > 0).sum())} cellen")
        L.append(f"- verschil tussen de twee referenties per cel: mediaan {(m.share_season_matched - m.share_all).median():+.3f}")
    # period change
    path = f"{OUT}/period_change_summary.md"
    if os.path.exists(path): L.append("\n" + open(path).read())
    open(f"{OUT}/summary.md", "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
