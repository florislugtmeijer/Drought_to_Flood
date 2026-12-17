"""Stap 4 van het onderzoek naar de maandnul (12 en 13 december 2026, akkoord Floris): een
nul die niet op het verplaatsen van floods berust.

Aanleiding: de runblok-nul bepaalt de beschikbare weken uit de waargenomen floodreeks
(script 69: reeksen uit de nul zelf worden verworpen), en zonder die regel telt de nul
de complementaire ligging van droogte en hoogwater als verband (script 70). Hier komt
de verwachting uit surrogaatreeksen van de afvoer zelf.

Surrogaat (per locatie en periode):
  1. De wekelijkse SRI (weekgemiddelde) en het weekmaximum (als quantiel) worden per
     kalenderweek omgezet in normale scores (Gringorten), dus zonder seizoensgang.
  2. Fase-randomisatie: de Fourierfasen van beide reeksen krijgen dezelfde willekeurige
     verschuiving. Dat behoudt het vermogensspectrum (de autocorrelatie, het geheugen
     van de rivier) van elke reeks en de samenhang tussen gemiddelde en maximum, en
     verbreekt elke verdere volgorde in de tijd.
  3. Per kalenderweek krijgen de surrogaatwaarden de echte waarden van die kalenderweek
     terug, op rang. Elke kalenderweek heeft daardoor precies evenveel droogteweken en
     floodweken als in de echte reeks: het seizoen blijft exact behouden.
Daarna dezelfde drempels en dezelfde telling als de hoofdtoets.

De nulhypothese is dus: een rivier met hetzelfde seizoen en hetzelfde geheugen, zonder
bijzondere volgorde van droogte en hoogwater. Geen kandidaatweken, geen maandgrenzen.
Beperking: zo'n surrogaat is symmetrisch in de tijd (stijgen en dalen gaan even snel),
een echte afvoerreeks niet. Daarom staat de omgekeerde telling erbij (hoogwater gevolgd
door het begin van een droogte): een overschot in beide richtingen wijst op snelle
wisselingen in het algemeen, een overschot alleen van droogte naar hoogwater op een
snellere stijging dan daling.

Tellingen, per niveau (SRI < -0,5 / -1 / -1,5) en voor twee flooddefinities (jaardrempel
zoals de hoofdtoets; per kalenderweek gestandaardiseerd):
  d2f       droogtes gevolgd door een floodstart in (e, e + 4]          (hoofdtoets)
  d2f_incl  idem met de laatste droogteweek erbij, [e, e + 4]
  f2d       floods gevolgd door een droogtestart in (e, e + 4]
Elke telling ook als aandeel van de events (overgangen per droogte, of per flood bij
f2d), met eigen p-waarde: een surrogaat heeft dezelfde aantallen droogte- en floodweken
per kalenderweek, maar niet hetzelfde aantal events, omdat echte droogtes vaker lang
aaneengesloten zijn. Het aandeel is daarom de maat om te lezen.

MODE=run   alle cellen in PART=a:b, NSUR surrogaten (standaard 1000)
MODE=self  zelfcontrole: surrogaten als data aangeboden, hoort rond 5% te verwerpen
SURR=iaaft verfijnde surrogaten (geheugen ook op de SRI-schaal), uitvoer met _iaaft

Uitvoer: results/2026-12-13_surrogate_null/surrogate_l<a>-<b>.csv, self_<cel>.csv

  PART=0:12 uv run --frozen python scripts/71_surrogate_null.py
"""
import os, importlib.util, time
OUT = "results/2026-12-13_surrogate_null"
os.environ["OUT"] = OUT; os.environ["VARIANT"] = "block"
spec = importlib.util.spec_from_file_location("cc", "scripts/48_coauthor_checks.py")
cc = importlib.util.module_from_spec(spec); spec.loader.exec_module(cc)
import numpy as np, pandas as pd
from scipy.stats import norm, rankdata

MODE = os.environ.get("MODE", "run")
A, B = (int(x) for x in os.environ.get("PART", "0:48").split(":"))
NSUR = int(os.environ.get("NSUR", 1000)); W = 4
SURR = os.environ.get("SURR", "phase")    # phase: fase-randomisatie op normale scores; iaaft: met verfijning op de SRI-schaal
TAGS = "_iaaft" if SURR == "iaaft" else ""
LEVELS = (("mild", 0.5), ("moderate", 1.0), ("severe", 1.5))


def week_groups(weeks):
    wk = pd.DatetimeIndex(weeks).isocalendar().week.values.astype(int); wk = np.where(wk == 53, 52, wk)
    return [np.where(wk == k)[0] for k in np.unique(wk)]


def normal_scores(v, groups):
    z = np.zeros(len(v))
    for idx in groups:
        ok = idx[np.isfinite(v[idx])]
        if len(ok): z[ok] = norm.ppf((rankdata(v[ok]) - 0.44) / (len(ok) + 0.12))
    return z


def surrogates(zx, zq, nsur, rng):
    """Fase-randomisatie met dezelfde fasen voor beide reeksen."""
    n = len(zx); fx, fq = np.fft.rfft(zx), np.fft.rfft(zq)
    ph = rng.uniform(0, 2 * np.pi, size=(nsur, len(fx))); ph[:, 0] = 0
    if n % 2 == 0: ph[:, -1] = 0
    rot = np.exp(1j * ph)
    return np.fft.irfft(fx[None, :] * rot, n=n, axis=1), np.fft.irfft(fq[None, :] * rot, n=n, axis=1)


def remap(sur, real, groups):
    """Per kalenderweek de echte waarden terugzetten op de rang van het surrogaat."""
    out = np.empty_like(sur); rows = np.arange(sur.shape[0])[:, None]
    for idx in groups:
        order = np.argsort(sur[:, idx], axis=1)
        out[rows, idx[order]] = np.sort(real[idx])[None, :]
    return out


def iaaft(sx, sq, x, zq, groups, iters):
    """Verfijning (SURR=iaaft): afwisselend het vermogensspectrum van de echte reeks opleggen
    (SRI zelf, en de normale scores van het weekmaximum) en per kalenderweek de echte
    waarden terugzetten. Zo krijgt het surrogaat ook op de schaal van de SRI het geheugen
    van de echte reeks; de eenvoudige variant behoudt het alleen op de rangschaal."""
    n = len(x); ax, aq = np.abs(np.fft.rfft(x)), np.abs(np.fft.rfft(zq))
    X, Z = remap(sx, x, groups), remap(sq, zq, groups)
    for _ in range(iters):
        fx, fz = np.fft.rfft(X, axis=1), np.fft.rfft(Z, axis=1)
        X = remap(np.fft.irfft(ax[None, :] * np.exp(1j * np.angle(fx)), n=n, axis=1), x, groups)
        Z = remap(np.fft.irfft(aq[None, :] * np.exp(1j * np.angle(fz)), n=n, axis=1), zq, groups)
    return X, Z


def runs(mask):
    """Start- en eindweken van aaneengesloten runs."""
    m = np.concatenate([[False], mask, [False]]); d = np.diff(m.astype(int))
    return np.where(d == 1)[0], np.where(d == -1)[0] - 1


def stats(isd, isf):
    ds, de = runs(isd); fs, fe = runs(isf)
    if len(de) == 0 or len(fs) == 0: return (0, 0, 0, len(de), len(fs))
    return (cc.count(de, fs, W), cc.count(de - 1, fs, W + 1), cc.count(fe, ds, W), len(de), len(fs))


def cell(li, pi, rng, nsur, pseudo=None):
    river, village, lat, lon = cc.locs[li]; pname, (b, e) = cc.PERIODS[pi]
    sri, q, weeks = cc.chain(lat, lon, b, e, W)
    x = np.nan_to_num(sri.values.astype(float)); qv = np.nan_to_num(q.values.astype(float)); n = len(x)
    groups = week_groups(weeks)
    zx, zq = normal_scores(x, groups), normal_scores(qv, groups)
    # controle: de runs van de maskers zijn de events van de hoofdtoets
    isd0, isf0, dend0, fst0, _ = cc.events(sri, q, weeks, 1.0, float(norm.cdf(1.0)), W)
    assert np.array_equal(runs(x < -1.0)[1], np.sort(dend0)) and np.array_equal(runs(qv > norm.cdf(1.0))[0], np.sort(fst0)), "events wijken af"
    if pseudo is not None:
        # zelfcontrole: een surrogaat als data
        sx, sq = surrogates(zx, zq, 1, rng)
        if SURR == "iaaft":
            Xp, Zp = iaaft(sx, sq, x, zq, groups, 20); x = Xp[0]; qv = remap(Zp, qv, groups)[0]
        else:
            x = remap(sx, x, groups)[0]; qv = remap(sq, qv, groups)[0]
        zx, zq = normal_scores(x, groups), normal_scores(qv, groups)
    sx, sq = surrogates(zx, zq, nsur, rng)
    if SURR == "iaaft":
        X, Zq = iaaft(sx, sq, x, zq, groups, 20); Q = remap(Zq, qv, groups)
    else:
        X = remap(sx, x, groups); Q = remap(sq, qv, groups); Zq = remap(sq, zq, groups)
    r1 = lambda v: float(np.corrcoef(v[:-1], v[1:])[0, 1])
    out = []
    for lv, st in LEVELS:
        fq = float(norm.cdf(st))
        for fdef, real_f, sur_f in (("annual", qv > fq, Q > fq), ("week", zq > st, Zq > st)):
            o = stats(x < -st, real_f)
            S = np.array([stats(X[s] < -st, sur_f[s]) for s in range(nsur)])
            row = dict(period=pname, river=river, village=village, level=lv, flood_def=fdef, n_droughts=o[3], n_onsets=o[4],
                       sur_droughts=round(float(S[:, 3].mean()), 1), sur_onsets=round(float(S[:, 4].mean()), 1),
                       r1_sri=round(r1(x), 3), r1_sri_sur=round(float(np.mean([r1(X[s]) for s in range(min(nsur, 100))])), 3))
            for k, name in enumerate(("d2f", "d2f_incl", "f2d")):
                row.update({f"{name}_obs": int(o[k]), f"{name}_exp": round(float(S[:, k].mean()), 2), f"{name}_sd": round(float(S[:, k].std()), 2),
                            f"{name}_p": round(float(np.mean(S[:, k] >= o[k])), 4), f"{name}_p_lo": round(float(np.mean(S[:, k] <= o[k])), 4)})
                # als aandeel van de events (droogtes bij d2f, floods bij f2d): het surrogaat heeft
                # niet hetzelfde aantal events als de echte reeks, dus het aandeel is de eerlijke maat
                den = 4 if name == "f2d" else 3
                sh_o = o[k] / max(o[den], 1); sh_s = S[:, k] / np.maximum(S[:, den], 1)
                row.update({f"{name}_share": round(float(sh_o), 4), f"{name}_share_exp": round(float(sh_s.mean()), 4), f"{name}_share_sd": round(float(sh_s.std()), 4),
                            f"{name}_share_p": round(float(np.mean(sh_s >= sh_o)), 4), f"{name}_share_p_lo": round(float(np.mean(sh_s <= sh_o)), 4)})
            out.append(row)
    return out


if __name__ == "__main__":
    if MODE == "self":
        CELLS = [c.split("|") for c in os.environ.get("CELLS", "first|Rio Mau,second|Piacenza,first|Mainz,second|Dresden").split(",")]
        rows = []
        for pname, key in CELLS:
            pi = [p[0] for p in cc.PERIODS].index(pname); li = next(i for i, l in enumerate(cc.locs) if key.lower() in l[1].lower())
            rng = np.random.default_rng([71, 9, li, pi])
            for rep in range(int(os.environ.get("REPS", 100))):
                for r in cell(li, pi, rng, int(os.environ.get("NSUR", 300)), pseudo=True):
                    r["rep"] = rep; rows.append(r)
            pd.DataFrame(rows).to_csv(f"{OUT}/self_check{TAGS}.csv", index=False); print(pname, key, flush=True)
    else:
        rows = []; t0 = time.time()
        for pi in range(2):
            for li in range(A, B):
                rows += cell(li, pi, np.random.default_rng([71, li, pi]), NSUR)
                pd.DataFrame(rows).to_csv(f"{OUT}/surrogate{TAGS}_l{A}-{B}.csv", index=False)
                print(cc.PERIODS[pi][0], cc.locs[li][1], round((time.time() - t0) / 60, 1), flush=True)
    print("klaar")
