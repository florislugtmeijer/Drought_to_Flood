"""Gevoeligheidsraster van de ECA onder de runblok-nul: figuur F1 en tabel F1 (R3).

Opvolger van script 43, dat het raster onder de gestratificeerde nul C' rapporteerde.
Sinds R3 (besluit Floris, 26 november 2026) is de runblok-nul de nul van Tabel 4, dus
ook de appendix volgt die. Het raster komt uit scripts/57_run_sensitivity_grid_block.sh:
5 droogtedrempels (SRI 0,25 tot 1,5) x 7 floodniveaus (0,60, Phi(0,5), 0,80, Phi(1),
0,90, Phi(1,5), 0,95), 48 locaties x 2 periodes, venster 4 weken, 5000 simulaties en
1200 sweeps per locatie-periode. De drie gespiegelde cellen zijn de productieruns van
Tabel 4 (dezelfde bestanden als script 55 leest).

Per rastercel en periode:
  ratio    gepoold over de toetsbare locaties: som waargenomen gedeeld door som verwacht
           (verwacht = gemiddelde van de nulverdeling per locatie)
  n_sig    locaties met eenzijdige p < 0,05 (bovenstaart), van het aantal toetsbare
  n_low    locaties met p onder (minder samenvallingen dan verwacht) < 0,05

Uitvoer in results/2026-12-08_sensitivity_grid_runblock_report/:
  sensitivity_runblock.csv, figF1_sensitivity_runblock.png/.pdf,
  table_F1.md (Engels bijschrift), caption_F1_en.md, manifest.yaml

Draaien vanuit de repo-root:
  uv run --frozen python scripts/60_sensitivity_grid_runblock_report.py
"""
import os, glob, hashlib, platform
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

GRID = "results/2026-12-07_sensitivity_grid_runblock"
PROD = "results/2026-11-26_coauthor_checks"
OUT = os.environ.get("OUT", "results/2026-12-08_sensitivity_grid_runblock_report")
ALPHA = 0.05
LEVELS = {(0.5, 0.6915): "mild", (1.0, 0.8413): "moderate", (1.5, 0.9332): "severe"}
INK, INK2 = "#0b0b0b", "#52514e"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def fq(q):
    return f"{q:.4f}" if round(q, 4) in (0.6915, 0.8413, 0.9332) else f"{q:.2f}"


def files():
    out = {}
    for p in sorted(glob.glob(f"{GRID}/block*_fq*_mcmc.csv")):
        name = os.path.basename(p)
        st = float(name.split("_sri")[1].split("_")[0]) if "_sri" in name else 1.0
        q = float(name.split("_fq")[1].split("_")[0])
        out[(st, q)] = p
    out[(0.5, 0.6915)] = f"{PROD}/block_sri0.5_mcmc_exact.csv"
    out[(1.0, 0.8413)] = f"{PROD}/block_mcmc.csv"
    out[(1.5, 0.9332)] = f"{PROD}/block_sri1.5_fq0.9332_mcmc_exact.csv"
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    F = files()
    assert len(F) == 35, len(F)
    rows = []
    for (st, q), p in sorted(F.items()):
        g = pd.read_csv(p)
        assert len(g) == 96 and not g.duplicated(["period", "river", "village"]).any(), p
        for per, grp in g.groupby("period"):
            ok = grp[grp.pCp.notna()]
            rows.append({"sri_threshold": st, "flood_quantile": q, "period": per,
                         "level": LEVELS.get((st, q), ""),
                         "n_testable": len(ok), "n_sig": int((ok.pCp < ALPHA).sum()),
                         "n_low": int((ok.pCp_lo < ALPHA).sum()),
                         "observed": int(ok.obs.sum()), "expected": float(ok.expCp.sum()),
                         "ratio": float(ok.obs.sum() / ok.expCp.sum()) if ok.expCp.sum() else np.nan,
                         "n_droughts_median": float(grp.n_dr.median()),
                         "n_flood_starts_median": float(grp.n_fl_starts.median())})
    t = pd.DataFrame(rows)
    t.to_csv(f"{OUT}/sensitivity_runblock.csv", index=False)
    THRS = sorted(t.sri_threshold.unique()); FQS = sorted(t.flood_quantile.unique())
    cell = lambda s, q, p: t[(t.sri_threshold == s) & (t.flood_quantile == q) & (t.period == p)].iloc[0]

    plt.rcParams.update({"font.size": 8, "axes.edgecolor": INK2, "axes.labelcolor": INK,
                         "xtick.color": INK2, "ytick.color": INK2, "text.color": INK, "pdf.fonttype": 42})
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.9), constrained_layout=True)
    vmin, vmax = 0.4, 1.6
    for ax, p, titel in zip(axes, ("first", "second"), ("(a) Period 1, 1995–2009", "(b) Period 2, 2010–2024")):
        M = np.array([[cell(s, q, p).ratio for s in THRS] for q in FQS])
        im = ax.imshow(M, cmap="RdBu_r", vmin=vmin, vmax=vmax, origin="lower", aspect="auto")
        for i, q in enumerate(FQS):
            for j, s in enumerate(THRS):
                r = cell(s, q, p)
                kl = "white" if abs(r.ratio - 1) > 0.35 else INK
                ax.text(j, i + 0.14, f"{r.ratio:.2f}", ha="center", va="center", fontsize=7.5, color=kl)
                ax.text(j, i - 0.22, f"{r.n_sig}/{r.n_testable}", ha="center", va="center", fontsize=6, color=kl)
                if (s, round(q, 4)) in LEVELS:
                    ax.add_patch(plt.Rectangle((j - .5, i - .5), 1, 1, fill=False, edgecolor=INK, lw=1.6))
        ax.set_xticks(range(len(THRS))); ax.set_xticklabels([f"{s:g}" for s in THRS])
        ax.set_yticks(range(len(FQS))); ax.set_yticklabels([fq(q) for q in FQS])
        ax.set_xlabel("Drought threshold (SRI < −x)")
        if p == "first":
            ax.set_ylabel("Flood threshold (discharge quantile)")
        ax.set_title(titel, loc="left", fontsize=8.5)
        for s_ in ("top", "right"):
            ax.spines[s_].set_visible(False)
    cb = fig.colorbar(im, ax=axes, shrink=0.9, pad=0.02)
    cb.set_label("Observed / expected coincidences, pooled over 48 locations", fontsize=7.5)
    cb.outline.set_linewidth(0.4)
    for ext in ("png", "pdf"):
        fig.savefig(f"{OUT}/figF1_sensitivity_runblock.{ext}", dpi=300 if ext == "png" else None,
                    bbox_inches="tight", facecolor="white")
    plt.close(fig)

    caption = ("Figure F1: Sensitivity of the trigger coincidence test to the drought threshold (SRI, "
               "horizontal) and the flood threshold (discharge quantile, vertical), with a four-week "
               "window, in period 1 (a) and period 2 (b). Colour and upper number: ratio of observed "
               "to expected drought-to-flood coincidences, pooled over the 48 locations, where the "
               "expectation is the mean of the Monte Carlo null distribution under the run-block null "
               "(Section 2.4.1, 5,000 simulations per location). Lower number: locations with p < 0.05 "
               "out of the locations where the test is defined. The framed cells are the mild, moderate "
               "and severe level of the main analysis (Table 2). The pooled ratio is a point estimate; "
               "no pooled significance test is reported.")
    open(f"{OUT}/caption_F1_en.md", "w").write(caption + "\n")
    lines = [caption.replace("Figure F1:", "Table F1:", 1).replace("Colour and upper number", "Ratio"
             ).replace("Lower number", "More (p < 0.05)").replace(
             "no pooled significance test is reported.",
             "no pooled significance test is reported. Fewer (p < 0.05): locations with fewer coincidences "
             "than expected (one-sided test in the other direction). Events: median number of droughts and "
             "of flood onsets per location in the period, which bounds the number of possible coincidences."),
             "",
             "| Flood threshold | SRI threshold | P1: ratio | P1: more (p < 0.05) | P1: fewer (p < 0.05) | P1: events (droughts / flood onsets) "
             "| P2: ratio | P2: more (p < 0.05) | P2: fewer (p < 0.05) | P2: events (droughts / flood onsets) |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    ev = lambda r: f"{r.n_droughts_median:g} / {r.n_flood_starts_median:g}"
    for q in reversed(FQS):
        for s in THRS:
            a, b = cell(s, q, "first"), cell(s, q, "second")
            mark = " (" + LEVELS[(s, round(q, 4))] + ")" if (s, round(q, 4)) in LEVELS else ""
            lines.append(f"| {fq(q)} | {s:g}{mark} | {a.ratio:.2f} | {a.n_sig}/{a.n_testable} | {a.n_low}/{a.n_testable} | {ev(a)} "
                         f"| {b.ratio:.2f} | {b.n_sig}/{b.n_testable} | {b.n_low}/{b.n_testable} | {ev(b)} |")
    open(f"{OUT}/table_F1.md", "w").write("\n".join(lines) + "\n")
    with open(f"{OUT}/manifest.yaml", "w") as fh:
        fh.write(f"script: scripts/60_sensitivity_grid_runblock_report.py\npython: {platform.python_version()}\ninputs:\n")
        for k, p in sorted(F.items()):
            fh.write(f"  {p}: {sha256(p)}\n")
    for (s, q), name in LEVELS.items():
        for p in ("first", "second"):
            r = cell(s, q, p)
            print(f"{name:9s} {p:6s} ratio {r.ratio:.3f}  sig {r.n_sig}/{r.n_testable}  laag {r.n_low}")


if __name__ == "__main__":
    main()
