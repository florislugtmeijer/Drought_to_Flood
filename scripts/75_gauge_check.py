"""Meetreeksen naast EFAS, stap 2: dezelfde toets als script 48 op gauge.nc en efas_masked.nc.

Script 48 blijft ongewijzigd (een andere sessie werkt erin). Dit script leest de bron van 48
en voert die uit met drie aanpassingen, allemaal nodig omdat meetreeksen gaten hebben:

  1. DATA uit de omgeving (GAUGE_DATA) in plaats van het vaste EFAS-bestand.
  2. transform_to_quantiles geeft NaN voor een week zonder enige meting. In de pipeline wordt
     een NaN-weekmaximum via searchsorted quantiel 1, dus een flood; dat mag hier niet.
  3. Kandidaatweken voor de nul alleen waar SRI en floodquantiel bestaan (tail_ok &= finite),
     zodat de nul geen starts in een meetgat legt.

Op een reeks zonder gaten zijn 2 en 3 zonder effect; draaien op het volle EFAS-bestand geeft
dan exact de uitkomst van script 48 (gecontroleerd met MODE=selftest).

MODE=test     de toets van 48 (VARIANT, BLOCK_SEASON, ST, FQ, NSIM, ... uit de omgeving)
MODE=agree    overeenkomst van events tussen gauge.nc en efas_masked.nc per locatie en periode:
              aandeel droogte-eindes en floodstarts in de ene reeks met een gelijk event binnen
              een week in de andere, en de correlatie van de weekwaarden (SRI, floodquantiel)
MODE=selftest de gepatchte bron op de volle EFAS-data voor een locatie, naast script 48

Draaien vanuit de repo-root, met src/ op het pad:
  GAUGE_DATA=results/2026-12-16_gauge_check/gauge.nc OUT=... VARIANT=block BLOCK_SEASON=month \
    ST=0.5 FQ=0.6915 PYTHONPATH=src .venv/bin/python scripts/75_gauge_check.py
"""
import os, sys
import numpy as np

SRC48 = "scripts/48_coauthor_checks.py"
MODE = os.environ.get("MODE", "test")


def patched_source(data_path):
    src = open(SRC48).read()
    subs = [
        ('DATA = "data/efas_v5_dis06_48_locations_1995_2024.nc"', f'DATA = {data_path!r}'),
        ("            tail_ok = np.zeros(n, bool); tail_ok[:max(0, n - W)] = True\n",
         "            tail_ok = np.zeros(n, bool); tail_ok[:max(0, n - W)] = True\n"
         "            tail_ok &= np.isfinite(sri.values) & np.isfinite(q.values)\n"),
        ('if __name__ == "__main__":\n    main()', ""),
    ]
    for a, b in subs:
        if src.count(a) != 1:
            raise SystemExit(f"patch niet eenduidig ({src.count(a)}x): {a[:60]!r}")
        src = src.replace(a, b)
    return src


def load48(data_path):
    ns = {"__name__": "s48", "__file__": SRC48}
    exec(compile(patched_source(data_path), SRC48 + " (75-patch)", "exec"), ns)
    tq = ns["transform_to_quantiles"]

    def tq_masked(wmax, ref):
        q = tq(wmax, ref)
        return q.where(np.isfinite(wmax["dis06"].values))
    ns["transform_to_quantiles"] = tq_masked
    return ns


def agree():
    import csv
    W = 4; ST = float(os.environ.get("ST", 0.5)); FQ = float(os.environ.get("FQ", 0.6915))
    out = os.environ["OUT"]
    g = load48(os.environ.get("GAUGE_DATA", f"{out}/gauge.nc"))
    e = load48(os.environ.get("EFAS_DATA", f"{out}/efas_masked.nc"))
    rows = []
    for pname, (b, en) in g["PERIODS"]:
        for river, village, lat, lon in g["locs"]:
            res = {}
            for k, ns in (("gauge", g), ("efas", e)):
                sri, q, weeks = ns["chain"](lat, lon, b, en, W)
                isd, isf, dend, fst, _ = ns["events"](sri, q, weeks, ST, FQ, W)
                obs = ns["count"](dend, np.sort(fst), W)
                res[k] = dict(sri=sri.values, q=q.values, dend=dend, fst=fst, isd=isd, isf=isf, obs=obs)
            G, E = res["gauge"], res["efas"]
            ok = np.isfinite(G["sri"]) & np.isfinite(E["sri"])
            okq = np.isfinite(G["q"]) & np.isfinite(E["q"])

            def hit(a, b):  # aandeel van a met een event in b binnen een week
                if len(a) == 0: return np.nan
                return float(np.mean([np.any(np.abs(b - x) <= 1) for x in a]))
            rows.append({"period": pname, "river": river, "village": village, "weeks_valid": int(ok.sum()),
                         "r_sri": round(float(np.corrcoef(G["sri"][ok], E["sri"][ok])[0, 1]), 3),
                         "r_floodq": round(float(np.corrcoef(G["q"][okq], E["q"][okq])[0, 1]), 3),
                         "drought_weeks_both": int((G["isd"] & E["isd"]).sum()),
                         "drought_weeks_gauge": int(G["isd"].sum()), "drought_weeks_efas": int(E["isd"].sum()),
                         "flood_weeks_gauge": int(G["isf"].sum()), "flood_weeks_efas": int(E["isf"].sum()),
                         "n_dr_gauge": len(G["dend"]), "n_dr_efas": len(E["dend"]),
                         "n_fl_gauge": len(G["fst"]), "n_fl_efas": len(E["fst"]),
                         "dr_end_matched_g_in_e": round(hit(G["dend"], E["dend"]), 3),
                         "dr_end_matched_e_in_g": round(hit(E["dend"], G["dend"]), 3),
                         "fl_start_matched_g_in_e": round(hit(G["fst"], E["fst"]), 3),
                         "fl_start_matched_e_in_g": round(hit(E["fst"], G["fst"]), 3),
                         "obs_gauge": G["obs"], "obs_efas": E["obs"]})
            print(rows[-1], flush=True)
    with open(f"{out}/agreement.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


if __name__ == "__main__":
    sys.path.insert(0, "src")
    if MODE == "agree":
        agree()
    elif MODE == "selftest":
        os.environ.setdefault("OUT", "/tmp/75_selftest")
        ns = load48("data/efas_v5_dis06_48_locations_1995_2024.nc"); ns["main"]()
    else:
        ns = load48(os.environ["GAUGE_DATA"]); ns["main"]()
