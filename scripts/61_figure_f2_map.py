"""Figuur F2 (Appendix F): kaart bij SRI < -1 en floodniveau 0,6915, onder de runblok-nul.

Opvolger van de F2-variant van script 44 (gestratificeerde nul C'). Dezelfde
opmaak als de R3-figuur 4 (script 54): per locatie een stip met als kleur de
verhouding waargenomen/verwacht (divergerend rond 1, logschaal, begrensd op 0,5
en 2) en een zwarte rand als de eenzijdige Monte Carlo-p onder 0,05 ligt. Twee
kaartjes, periode 1 en periode 2. De vier gereguleerde locaties (D-12) staan er
niet op.

Invoer: results/2026-12-07_sensitivity_grid_runblock/block_fq0.6915_mcmc.csv
(script 48 via 57, 5000 simulaties, Metropolis-sampler). Uitvoer in OUT:
figF2_map.png (300 dpi) en .pdf, caption_en.md, figF2_values.csv, manifest.yaml.

  uv run --frozen python scripts/61_figure_f2_map.py
"""
import os, re, ast, json, platform
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
from matplotlib.lines import Line2D
import cartopy.crs as ccrs, cartopy.feature as cf
import importlib.util

spec = importlib.util.spec_from_file_location("s54", "scripts/54_figure4_three_definitions.py")
s54 = importlib.util.module_from_spec(spec); spec.loader.exec_module(s54)

CELL = "results/2026-12-07_sensitivity_grid_runblock/block_fq0.6915_mcmc.csv"
OUT = os.environ.get("OUT", "results/2026-12-08_figure_f2_runblock")
PERIODS = [("first", "Period 1 (1995–2009)"), ("second", "Period 2 (2010–2024)")]
INK, INK2, ALPHA = s54.INK, s54.INK2, s54.ALPHA


def main():
    os.makedirs(OUT, exist_ok=True)
    src = "\n".join("".join(c["source"]) for c in json.load(open(s54.NB))["cells"])
    rivers = ast.literal_eval(re.search(r'rivers\s*=\s*(\[.*?\n\])', src, re.S).group(1))
    xy = {(r["river"], l["village"]): (l["longitude"], l["latitude"]) for r in rivers for l in r["locations"]}
    d = pd.read_csv(CELL)
    assert len(d) == 96
    d = d[~d.village.str.contains("|".join(s54.REGULATED))]
    d = d[d.pCp.notna() & (d.expCp > 0)].copy()
    d["ratio"] = d.obs / d.expCp; d["sig"] = d.pCp < ALPHA
    plt.rcParams.update({"font.size": 8, "pdf.fonttype": 42})
    fig, axes = plt.subplots(1, 2, figsize=(8.0, 3.2), subplot_kw={"projection": ccrs.PlateCarree()})
    fig.subplots_adjust(left=0.02, right=0.99, top=0.93, bottom=0.25, wspace=0.04)
    norm = TwoSlopeNorm(vmin=-1, vcenter=0, vmax=1); cmap = plt.cm.BrBG; T = ccrs.PlateCarree()
    rows = []; sc = None
    for ai, (pkey, plabel) in enumerate(PERIODS):
        ax = axes[ai]; ax.set_extent(s54.EXTENT, crs=T)
        ax.add_feature(cf.LAND.with_scale("50m"), facecolor="#ebebe8", zorder=0)
        ax.add_feature(cf.OCEAN.with_scale("50m"), facecolor="white", zorder=0)
        ax.add_feature(cf.COASTLINE.with_scale("50m"), lw=0.35, edgecolor=INK2, zorder=1)
        ax.add_feature(cf.BORDERS.with_scale("50m"), lw=0.25, edgecolor="#a5a49f", zorder=1)
        ax.add_feature(cf.RIVERS.with_scale("50m"), lw=0.35, edgecolor="#a9c3da", zorder=1)
        for s in ax.spines.values():
            s.set_linewidth(0.5); s.set_edgecolor(INK2)
        x = d[d.period == pkey]
        lon = np.array([xy[(r, v)][0] for r, v in zip(x.river, x.village)])
        lat = np.array([xy[(r, v)][1] for r, v in zip(x.river, x.village)])
        val = np.clip(np.log2(np.maximum(x.ratio.values, 1e-9)), -1, 1); ns = ~x.sig.values
        sc = ax.scatter(lon[ns], lat[ns], c=val[ns], cmap=cmap, norm=norm, s=42,
                        edgecolor="#6f6e69", linewidths=0.5, zorder=3, transform=T)
        ax.scatter(lon[~ns], lat[~ns], c=val[~ns], cmap=cmap, norm=norm, s=62,
                   edgecolor=INK, linewidths=1.6, zorder=4, transform=T)
        ax.set_title(f"({'ab'[ai]})  {plabel}", loc="left", fontsize=8, pad=3)
        for _, r in x.iterrows():
            rows.append({"period": pkey, "river": r.river, "village": r.village, "obs": r.obs,
                         "expected": r.expCp, "ratio": round(r.ratio, 3),
                         "p_one_sided": float(f"{r.pCp:.3g}"), "significant": bool(r.sig)})
    cax = fig.add_axes([0.08, 0.13, 0.42, 0.035])
    cb = fig.colorbar(sc, cax=cax, orientation="horizontal", ticks=[-1, -0.585, 0, 0.585, 1])
    cb.ax.set_xticklabels(["≤ 0.5", "0.67", "1", "1.5", "≥ 2"])
    cb.set_label("Observed / expected transitions", fontsize=8); cb.outline.set_linewidth(0.4)
    cb.ax.tick_params(labelsize=7, width=0.4)
    h = [Line2D([], [], marker="o", ls="", ms=8, mfc="white", mec=INK, mew=1.6, label="p < 0.05 (more than expected)"),
         Line2D([], [], marker="o", ls="", ms=6.5, mfc="white", mec="#6f6e69", mew=0.5, label="not significant")]
    fig.legend(handles=h, loc="lower left", bbox_to_anchor=(0.60, 0.07), frameon=False, fontsize=7.5,
               handletextpad=0.5, labelspacing=0.5)
    for ext in ("png", "pdf"):
        fig.savefig(f"{OUT}/figF2_map.{ext}", dpi=300 if ext == "png" else None, facecolor="white")
    plt.close(fig)
    v = pd.DataFrame(rows); v.to_csv(f"{OUT}/figF2_values.csv", index=False)
    print(v.groupby("period").agg(shown=("ratio", "size"), sig=("significant", "sum"),
                                  below1=("ratio", lambda s: int((s < 1).sum()))).to_string())
    print(v[v.significant].sort_values(["period", "river"]).to_string(index=False))
    cap = ("Figure F2: Ratio of observed to expected drought-to-flood transitions per location for droughts at "
           "SRI < −1 and a flood level at the 0.6915 quantile, in period 1 (a) and period 2 (b), under the "
           "run-block null (5,000 simulations; Section 2.4.1). Green: more transitions than expected; brown: "
           "fewer. A black outline marks Monte Carlo p < 0.05. The colour scale is logarithmic and capped at 0.5 "
           "and 2. The four locations where the SRI detects very few droughts are not shown.")
    open(f"{OUT}/caption_en.md", "w").write(cap + "\n")
    with open(f"{OUT}/manifest.yaml", "w") as fh:
        fh.write(f"script: scripts/61_figure_f2_map.py\npython: {platform.python_version()}\ninputs:\n")
        fh.write(f"  {CELL}: {s54.sha256(CELL)}\n  {s54.NB}: {s54.sha256(s54.NB)}\n")


if __name__ == "__main__":
    main()
