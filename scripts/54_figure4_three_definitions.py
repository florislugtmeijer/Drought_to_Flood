"""Figuur 4 bij drie droogtedefinities (besluit 2 en 9, december 2026).

Zes kaartjes: kolommen de drie ECA-definities (SRI < -0,5, -1, -1,5 met het
gespiegelde floodniveau), rijen de twee periodes. Per locatie een stip met als
kleur de verhouding waargenomen/verwacht onder de runblok-nul (divergerend rond 1,
logschaal, begrensd op 0,5 en 2) en een zwarte rand als de eenzijdige Monte
Carlo-p onder 0,05 ligt (meer overgangen dan verwacht). De vier gereguleerde
locaties (D-12) staan er niet op. Geen titel of uitleg in de figuur; het
bijschrift staat in caption_en.md.

Invoer: results/2026-11-26_coauthor_checks/block*_mcmc.csv (script 48,
Metropolis-sampler). Uitvoer in OUT: fig04_three_definitions.png (300 dpi) en
.pdf, caption_en.md, fig04_values.csv, manifest.yaml.

  uv run --frozen python scripts/54_figure4_three_definitions.py
"""
import os, re, ast, json, hashlib, platform
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
from matplotlib.lines import Line2D
import cartopy.crs as ccrs, cartopy.feature as cf

R = "results/2026-11-26_coauthor_checks"
# Besluit 7 december 2026: de cellen met het exacte floodniveau (script 56). FLOODLEVEL=rounded
# leest de afgeronde productieruns van 3 en 4 december, voor het reproduceren van de oude tabel.
EX = "" if os.environ.get("FLOODLEVEL", "exact") == "rounded" else "_exact"
DEFS = [("SRI < −0.5", f"{R}/block_sri0.5_mcmc{EX}.csv"),
        ("SRI < −1", f"{R}/block_mcmc.csv"),
        ("SRI < −1.5", f"{R}/block_sri1.5_fq0.9332_mcmc{EX}.csv")]
PERIODS = [("first", "Period 1 (1995–2009)"), ("second", "Period 2 (2010–2024)")]
NB = "notebooks/drought_to_flood_europe_r1_published.ipynb"
# Besluit Floris 10 december 2026 (A2): NULL=month gebruikt de maandgestratificeerde runblok-nul.
if os.environ.get("NULL", "block") == "month":
    _S = "results/2026-12-08_season_runblock"
    DEFS = [("SRI < −0.5", f"{_S}/block_month_sri0.5_mcmc.csv"),
            ("SRI < −1", f"{_S}/block_month_mcmc.csv"),
            ("SRI < −1.5", f"{_S}/block_month_sri1.5_mcmc.csv")]
OUT = os.environ.get("OUT", "results/2026-12-07_figure4_three_definitions")
REGULATED = ("Krementsjoek", "Dnipro", "Cherson", "Vila Velha")
EXTENT = (-10.5, 31.5, 36, 56.5); ALPHA = 0.05
INK, INK2 = "#0b0b0b", "#52514e"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def main():
    os.makedirs(OUT, exist_ok=True)
    src = "\n".join("".join(c["source"]) for c in json.load(open(NB))["cells"])
    rivers = ast.literal_eval(re.search(r'rivers\s*=\s*(\[.*?\n\])', src, re.S).group(1))
    xy = {(r["river"], l["village"]): (l["longitude"], l["latitude"]) for r in rivers for l in r["locations"]}
    plt.rcParams.update({"font.size": 8, "pdf.fonttype": 42})
    fig, axes = plt.subplots(2, 3, figsize=(10.2, 5.0), subplot_kw={"projection": ccrs.PlateCarree()})
    fig.subplots_adjust(left=0.035, right=0.995, top=0.95, bottom=0.17, wspace=0.03, hspace=0.12)
    norm = TwoSlopeNorm(vmin=-1, vcenter=0, vmax=1); cmap = plt.cm.BrBG
    T = ccrs.PlateCarree(); rows = []; sc = None
    for ci, (dlabel, path) in enumerate(DEFS):
        d = pd.read_csv(path)
        d = d[~d.village.str.contains("|".join(REGULATED))]
        d = d[d.pCp.notna() & (d.expCp > 0)].copy()
        d["ratio"] = d.obs / d.expCp
        d["sig"] = d.pCp < ALPHA
        for ri, (pkey, plabel) in enumerate(PERIODS):
            ax = axes[ri, ci]; ax.set_extent(EXTENT, crs=T)
            ax.add_feature(cf.LAND.with_scale("50m"), facecolor="#ebebe8", zorder=0)
            ax.add_feature(cf.OCEAN.with_scale("50m"), facecolor="white", zorder=0)
            ax.add_feature(cf.COASTLINE.with_scale("50m"), lw=0.35, edgecolor=INK2, zorder=1)
            ax.add_feature(cf.BORDERS.with_scale("50m"), lw=0.25, edgecolor="#a5a49f", zorder=1)
            ax.add_feature(cf.RIVERS.with_scale("50m"), lw=0.35, edgecolor="#a9c3da", zorder=1)
            for s in ax.spines.values():
                s.set_linewidth(0.5); s.set_edgecolor(INK2)
            x = d[d.period == pkey]
            lon = [xy[(r, v)][0] for r, v in zip(x.river, x.village)]
            lat = [xy[(r, v)][1] for r, v in zip(x.river, x.village)]
            val = np.clip(np.log2(np.maximum(x.ratio.values, 1e-9)), -1, 1)
            ns = ~x.sig.values
            sc = ax.scatter(np.array(lon)[ns], np.array(lat)[ns], c=val[ns], cmap=cmap, norm=norm, s=42,
                            edgecolor="#6f6e69", linewidths=0.5, zorder=3, transform=T)
            ax.scatter(np.array(lon)[~ns], np.array(lat)[~ns], c=val[~ns], cmap=cmap, norm=norm, s=62,
                       edgecolor=INK, linewidths=1.6, zorder=4, transform=T)
            ax.set_title(f"({'abcdef'[ri * 3 + ci]})  {dlabel}, {plabel}", loc="left", fontsize=8, pad=3)
            for _, r in x.iterrows():
                rows.append({"definition": dlabel, "period": pkey, "river": r.river, "village": r.village,
                             "obs": r.obs, "expected": r.expCp, "ratio": round(r.ratio, 3),
                             "p_one_sided": float(f"{r.pCp:.3g}"), "significant": bool(r.sig)})
    cax = fig.add_axes([0.20, 0.085, 0.36, 0.022])
    cb = fig.colorbar(sc, cax=cax, orientation="horizontal", ticks=[-1, -0.585, 0, 0.585, 1])
    cb.ax.set_xticklabels(["≤ 0.5", "0.67", "1", "1.5", "≥ 2"])
    cb.set_label("Observed / expected transitions", fontsize=8); cb.outline.set_linewidth(0.4)
    cb.ax.tick_params(labelsize=7, width=0.4)
    h = [Line2D([], [], marker="o", ls="", ms=8, mfc="white", mec=INK, mew=1.6, label="p < 0.05 (more than expected)"),
         Line2D([], [], marker="o", ls="", ms=6.5, mfc="white", mec="#6f6e69", mew=0.5, label="not significant")]
    fig.legend(handles=h, loc="lower left", bbox_to_anchor=(0.62, 0.045), frameon=False, fontsize=7.5,
               handletextpad=0.5, labelspacing=0.5)
    for ext in ("png", "pdf"):
        fig.savefig(f"{OUT}/fig04_three_definitions.{ext}", dpi=300 if ext == "png" else None, facecolor="white")
    plt.close(fig)
    v = pd.DataFrame(rows); v.to_csv(f"{OUT}/fig04_values.csv", index=False)
    n = v.groupby(["definition", "period"], sort=False).agg(shown=("ratio", "size"), sig=("significant", "sum"),
                                                              below1=("ratio", lambda s: int((s < 1).sum())))
    print(n.to_string())
    full = ("Figure 4: Ratio of observed to expected drought-to-flood transitions per location, for the three "
            "drought levels (columns; Table 2) and two periods (rows). The expectation is the mean of the Monte "
            "Carlo null distribution (Section 2.4.1). Green: more transitions than expected; brown: fewer. A black "
            "outline marks locations where droughts are followed by floods more often than expected (Monte Carlo "
            "p < 0.05, Table 3). The colour scale is logarithmic and capped at 0.5 and 2. The four locations where "
            "the SRI detects very few droughts (Table 3, †) are not shown.")
    short = ("Figure 4: Observed over expected drought-to-flood transitions per location for the three drought "
             "levels (columns) and two periods (rows). Black outline: more transitions than expected "
             "(Monte Carlo p < 0.05). Locations where the SRI detects very few droughts are not shown.")
    open(f"{OUT}/caption_en.md", "w").write("Full:\n\n" + full + "\n\nCompact:\n\n" + short + "\n")
    with open(f"{OUT}/manifest.yaml", "w") as fh:
        fh.write(f"script: scripts/54_figure4_three_definitions.py\npython: {platform.python_version()}\ninputs:\n")
        for _, pth in DEFS: fh.write(f"  {pth}: {sha256(pth)}\n")
        fh.write(f"  {NB}: {sha256(NB)}\n")


if __name__ == "__main__":
    main()
