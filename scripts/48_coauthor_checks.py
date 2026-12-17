"""Controles op de ECA naar aanleiding van de co-auteurs (15 november 2026), hoofddefinitie.

Alle varianten draaien op de hoofddefinitie van de ECA (SRI < -1, floodniveau
norm.cdf(1) = 0,8413) met de nul C' van script 37, en schrijven per variant een
csv met per locatie en periode obs, de verwachting en de p-waarde. VARIANT via
de omgeving:

  base     exact de toets van script 37 (zelfde seeds, zelfde drie passes), als
           controle: moet results/2026-10-30_eca_cprime_strict/grid.csv reproduceren
  window   U3, vraag C31: venster WINDOW weken (1, 2, 3, 6) in plaats van 4
  season   U1, vraag C32: C' met seizoensstratificatie. Elke waargenomen start
           wordt herplaatst binnen dezelfde kalendermaand (SEASON=month) of
           hetzelfde seizoen (SEASON=season, DJF/MAM/JJA/SON), binnen zijn laag
  shift    U2, vraag C33: size van de toets onder onafhankelijkheid. De
           floodreeks wordt circulair over k hele jaren verschoven ten opzichte
           van de droogtereeks (duur, clustering en seizoen van de floods blijven,
           de koppeling met de droogtes breekt), k = 1 tot 14, en C' wordt
           toegepast. Aandeel p < 0,05 hoort rond 0,05 te liggen. NSIM=2000
  edge     U6, vraag C26: de onvolledige weekbins aan de randen van de periodes
           weggelaten (periode 1: 1 en 4 dagen, periode 2: 2 en 2 dagen)
  pool     U5, vraag C27: de gammafit van de SRI per kalenderweek op week k-1,
           k en k+1 samen (drie keer zoveel waarden per fit)
  common   U4, vraag C44: drempels uit de volle 30 jaar (SRI-fit en
           floodquantiel op 1995-2024) in plaats van per periode
  block    vervolg op shift: nul met runblokken. Elke waargenomen floodstart
           neemt zijn eigen runlengte mee, blokken overlappen niet, laag naar de
           startweek als bij C'. Antwoord op de size-overschrijding van C': de
           gesimuleerde starts van C' mogen naast elkaar liggen, echte starts niet
           (diagnose 26 november, results/.../spacing_diag.py). SHIFT_NULL=block
           geeft de size-test van deze nul onder de jaarverschuiving. Sinds 2
           december: exacte plaatsing (geen weggelaten blokken), kolommen pCp_lo
           en pCp_two (tweezijdig) en de simulatieverdelingen in sims_block*.npz
  marginal U1, vraag C38, copulakant (SRI -0,5, niveau 0,6915): het marginale
           deel met een seizoensgelijke referentie. Deterministisch: aandeel
           vierweekse vensters na een droogte met piek boven 0,6915, tegen alle
           vensters en tegen vensters gewogen naar de maandverdeling van de
           droogte-eindes

SRI_METHOD=np (robuustheidscheck 27 november): de SRI niet-parametrisch per
kalenderweek (Gringorten) in plaats van de gammafit; achtervoegsel _np.

Uitvoer: results/2026-11-26_coauthor_checks/<variant>[_<param>].csv en per run
een manifest. Rooktest met LIMIT=2.

  VARIANT=base uv run --frozen python scripts/48_coauthor_checks.py
  VARIANT=window WINDOW=2 uv run --frozen python scripts/48_coauthor_checks.py

Sinds 8 december geldt WINDOW ook voor VARIANT=block (vraag C31 onder de
runblok-nul); bij WINDOW=4 (standaard) is de uitvoer gelijk aan die van daarvoor,
met dezelfde seed, en de bestandsnaam krijgt _w<W> alleen als W niet 4 is.
"""
import sys, os, json, re, ast, csv, time, hashlib, platform, warnings
sys.path.insert(0, "src"); warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, xarray as xr
from scipy.stats import norm, gamma, rankdata
from dtf.pipeline import (find_nearest_grid_point, river_runoff_time_location_mean,
    river_runoff_time_location_maximum, SRI_calculate, transform_to_quantiles,
    Intensity_calc, extract_events)

DATA = "data/efas_v5_dis06_48_locations_1995_2024.nc"
NB = "notebooks/drought_to_flood_europe_r1_published.ipynb"
OUT = os.environ.get("OUT", "results/2026-11-26_coauthor_checks")
VARIANT = os.environ.get("VARIANT", "base")
WINDOW = int(os.environ.get("WINDOW", 4))
SEASON = os.environ.get("SEASON", "month")
SHIFTS = tuple(int(x) for x in os.environ.get("SHIFTS", ",".join(str(k) for k in range(1, 15))).split(","))
SHIFT_SEASON = os.environ.get("SHIFT_SEASON", "")
SHIFT_NULL = os.environ.get("SHIFT_NULL", "")       # block: runblok-nul in de variant shift   # month of season: C' met seizoensstratificatie in de variant shift
TAG = os.environ.get("TAG", "")
REF = os.environ.get("REF", "period")   # common: drempels uit de volle 30 jaar (als variant common) in elke andere variant, 1 december
FLOOD_REF = os.environ.get("FLOOD_REF", "")      # week: floodniveau per kalenderweek (Gringorten op het weekmaximum, als de SRI), vraag Floris 9 december
DROUGHT_REF = os.environ.get("DROUGHT_REF", "")  # all: droogte absoluut, weekgemiddelde als quantiel van alle waarden van de periode (als de floodwaarde), droogte als quantiel < norm.cdf(-ST); proef 16 december, vraag Floris
SRI_METHOD = os.environ.get("SRI_METHOD", "gamma")   # np: niet-parametrische SRI (Gringorten per kalenderweek), robuustheidscheck 27 november
NSIM = int(os.environ.get("NSIM", 2000 if VARIANT == "shift" else 10000))
LIMIT = int(os.environ.get("LIMIT", 0))
STAT = os.environ.get("STAT", "trigger")          # trigger: droogtes gevolgd door een floodstart binnen W weken (hoofdtoets); precursor: floodstarts voorafgegaan door een droogte-einde binnen W weken (vraag co-auteur, W38)
LOCS = os.environ.get("LOCS", "")                 # komma-gescheiden deelnamen van locaties, voor gerichte tests
BLOCK_SEASON = os.environ.get("BLOCK_SEASON", "")   # month of season: runblok-nul met seizoensstratificatie (8 december, vraag C32)
SAMPLER = os.environ.get("SAMPLER", "mcmc")       # runblok-nul: mcmc (uniform over geldige configuraties) of seq (sequentieel met herstart)
MCMC_SWEEPS = int(os.environ.get("MCMC_SWEEPS", 200))
MCMC_INIT = os.environ.get("MCMC_INIT", "mixed")      # observed, seq of mixed
ST = float(os.environ.get("ST", 1.0)); FQ = float(os.environ.get("FQ", norm.cdf(ST)))   # hoofddefinitie; ST=0.5 FQ=0.6915 voor de ruimere
ST_COP, FQ_COP = 0.5, 0.6915                # copulakant, voor de variant marginal
PERIODS = (("first", (0, 5479)), ("second", (5480, 10958)))
FULL = (0, 10958)

d = xr.open_dataset(DATA).set_index(point=["latitude", "longitude"])
src = "\n".join("".join(c["source"]) for c in json.load(open(NB))["cells"])
rivers = ast.literal_eval(re.search(r'rivers\s*=\s*(\[.*?\n\])', src, re.S).group(1))
locs = [(r["river"], l["village"], l["latitude"], l["longitude"]) for r in rivers for l in r["locations"]]
if LIMIT: locs = locs[:LIMIT]
if LOCS: locs = [l for l in locs if any(k.lower() in l[1].lower() for k in LOCS.split(","))]
LOC_RANGE = os.environ.get("LOC_RANGE", "")          # "a:b": alleen locaties a tot b (voor parallelle delen); komt in de bestandsnaam
if LOC_RANGE:
    _a, _b = (int(x) for x in LOC_RANGE.split(":")); locs = locs[_a:_b]
os.makedirs(OUT, exist_ok=True)
tag = {"window": f"_w{WINDOW}", "block": (f"_w{WINDOW}" if WINDOW != 4 else "") + (f"_{BLOCK_SEASON}" if BLOCK_SEASON else ""), "season": f"_{SEASON}", "shift": (f"_{SHIFT_SEASON}" if SHIFT_SEASON else "") + (f"_{SHIFT_NULL}" if SHIFT_NULL else "")}.get(VARIANT, "") + (f"_sri{ST:g}" if ST != 1.0 else "") + ("_fweek" if FLOOD_REF == "week" else "") + TAG
tag += ("_common" if REF == "common" and VARIANT != "common" else "") + ("_np" if SRI_METHOD == "np" else "")
tag += ("_pre" if STAT == "precursor" else "")
tag += ("_dabs" if DROUGHT_REF == "all" else "")
tag += (f"_l{LOC_RANGE.replace(':', '-')}" if LOC_RANGE else "")
OUTCSV = f"{OUT}/{VARIANT}{tag}{'_smoke' if LIMIT else ''}.csv"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def sri_pooled(runoff):
    """Als SRI_calculate, maar de gammafit per kalenderweek op week k-1, k, k+1 samen (53 bij 52)."""
    wk = runoff.valid_time.dt.isocalendar().week.values
    wk = np.where(wk == 53, 52, wk)
    vals = runoff["dis06"].values
    out = np.full(len(vals), np.nan)
    def wk_data(k):
        k = 52 if k == 53 else (1 if k == 0 else k)
        return vals[wk == k]
    for k in range(len(vals)):
        week = int(wk[k])
        week_data = np.concatenate([wk_data(week - 1 if week > 1 else 52), wk_data(week),
                                    wk_data(week + 1 if week < 52 else 1)])
        week_data = week_data[np.isfinite(week_data)]; week_data = week_data[week_data > 0]
        if len(week_data) < 5: continue
        shape, loc, scale = gamma.fit(week_data, floc=0)
        cdf = gamma.cdf(vals[k], a=shape, loc=loc, scale=scale)
        out[k] = norm.ppf(np.clip(cdf, 1e-6, 1 - 1e-6))
    return xr.DataArray(out, dims=runoff["dis06"].dims, coords=runoff["dis06"].coords)


def sri_nonparametric(runoff):
    """Niet-parametrische SRI: per kalenderweek (53 bij 52) de Gringorten-plotpositie
    (rang - 0,44) / (n + 0,12) van de weekafvoer, omgezet met de normale quantielfunctie.
    Geen verdelingsaanname; het aandeel weken onder een drempel is dan per constructie
    nominaal. Robuustheidscheck naast de gammafit van SRI_calculate (27 november 2026)."""
    vals = runoff["dis06"].values.astype(float)
    wk = runoff.valid_time.dt.isocalendar().week.values; wk = np.where(wk == 53, 52, wk)
    out = np.full(len(vals), np.nan)
    for k in np.unique(wk):
        idx = np.where((wk == k) & np.isfinite(vals) & (vals > 0))[0]
        if len(idx) < 5: continue
        out[idx] = norm.ppf((rankdata(vals[idx]) - 0.44) / (len(idx) + 0.12))
    return xr.DataArray(out, dims=runoff["dis06"].dims, coords=runoff["dis06"].coords)


def chain(lat, lon, b, e, W):
    """De keten tot en met de weekmaskers; varianten edge, pool en common grijpen hier in."""
    nlon, nlat = find_nearest_grid_point(d, lon, lat)
    mean_ = river_runoff_time_location_mean(d, nlon, nlat, b, e, "1W")
    raw = d.isel(valid_time=slice(b, e)).sel(longitude=nlon, latitude=nlat)
    wmax = river_runoff_time_location_maximum(d, nlon, nlat, b, e, "1W")
    if VARIANT == "common" or REF == "common":
        mean_full = river_runoff_time_location_mean(d, nlon, nlat, FULL[0], FULL[1], "1W")
        raw_full = d.isel(valid_time=slice(*FULL)).sel(longitude=nlon, latitude=nlat)
        sri = SRI_calculate(mean_, reference=mean_full)
        q = transform_to_quantiles(wmax, raw_full)
    elif VARIANT == "pool":
        sri = sri_pooled(mean_)
        q = transform_to_quantiles(wmax, raw)
    else:
        sri = sri_nonparametric(mean_) if SRI_METHOD == "np" else SRI_calculate(mean_)
        q = transform_to_quantiles(wmax, raw)
        if DROUGHT_REF == "all":
            # 16 december (proef): de droogte-index zonder seizoenscorrectie. Het weekgemiddelde als
            # quantiel van alle waarden van de periode (transform_to_quantiles, dezelfde referentie als
            # de floodwaarde), op de normale schaal gezet zodat SRI < -ST gelijk is aan quantiel < norm.cdf(-ST)
            qd = transform_to_quantiles(mean_, raw).values
            sri = sri.copy(data=norm.ppf(np.clip(qd, 1e-6, 1 - 1e-6)))
        if FLOOD_REF == "week":
            # 9 december: het weekmaximum gestandaardiseerd per kalenderweek (Gringorten), als
            # kans; een flood is dan hoog voor de tijd van het jaar, zonder seizoensgang in de frequentie
            q = q.copy(data=norm.cdf(sri_nonparametric(wmax).values))
    if VARIANT == "edge":
        ndays = raw["dis06"].resample(valid_time="1W").count().values
        full = np.where(ndays == 7)[0]
        i0, i1 = int(full[0]), int(full[-1]) + 1
        sri = sri.isel(valid_time=slice(i0, i1)); q = q.isel(valid_time=slice(i0, i1))
    weeks = sri.valid_time.values.astype("datetime64[ns]")
    return sri, q, weeks


def events(sri, q, weeks, st, fq, W):
    inten = Intensity_calc(sri, q, st, fq)
    fl = extract_events(inten["Flood_Intensity"], inten["SRI"], q, W)
    dr = extract_events(inten["Drought_Intensity"] * -1, inten["SRI"] * -1, q, W)
    isd = np.nan_to_num(sri.values < -st).astype(bool)
    isf = (q.values > fq)
    dend = np.searchsorted(weeks, np.asarray(dr["end_time"].values, dtype="datetime64[ns]"))
    fst = np.searchsorted(weeks, np.asarray(fl["start_time"].values, dtype="datetime64[ns]"))
    fend = np.searchsorted(weeks, np.asarray(fl["end_time"].values, dtype="datetime64[ns]"))
    return isd, isf, dend, fst, fend - fst + 1


def count(dend, rf_sorted, W):
    """Aantal coincidenties. trigger: droogte-eindes e met minstens een floodstart s in
    (e, e + W]. precursor: floodstarts s met minstens een droogte-einde e in [s - W, s)."""
    if STAT == "precursor":
        d = np.sort(dend)
        return int(np.count_nonzero(np.searchsorted(d, rf_sorted - 1, side="right")
                                    - np.searchsorted(d, rf_sorted - W - 1, side="right")))
    return int(np.count_nonzero(np.searchsorted(rf_sorted, dend + W, side="right")
                                - np.searchsorted(rf_sorted, dend, side="right")))


def sim_pass(dend, cand1, cand2, k1, k2, nsim, rng, obs, W, isd=None, prevf=None, startrule=False):
    """Identiek aan script 36 en 37."""
    sims = np.empty(nsim, dtype=int); hi = dend + W
    for s in range(nsim):
        parts = []
        if k1: parts.append(rng.choice(cand1, size=k1, replace=False))
        if k2: parts.append(rng.choice(cand2, size=k2, replace=False))
        rf = np.sort(np.concatenate(parts)) if parts else np.empty(0, int)
        sims[s] = count(dend, rf, W)
        if s == 0 and isd is not None:
            if k1 and isd[parts[0]].any(): raise RuntimeError("zelfcontrole: laag-1-start op droogteweek")
            if k2 and not isd[parts[-1]].all(): raise RuntimeError("zelfcontrole: laag-2-start niet op droogteweek")
            if startrule and prevf is not None and prevf[rf].any(): raise RuntimeError("zelfcontrole: start met floodweek als voorganger")
            if len(rf) != k1 + k2 or len(np.unique(rf)) != len(rf): raise RuntimeError("zelfcontrole: aantal of dubbele starts")
    return float(np.mean(sims >= obs)), float(sims.mean())


def sim_season(dend, fst, isd, candC1, candC2, groups, nsim, rng, obs, W):
    """C' met stratificatie: elke start blijft in zijn laag en in zijn maand of seizoen.

    groups: array met per week het groepsnummer (maand 1-12 of seizoen 0-3).
    Geeft ook de melding terug voor groepen waar de kandidaten niet volstaan.
    """
    k2mask = isd[fst]
    plan = []; notes = []
    for layer, cand, starts in ((1, candC1, fst[~k2mask]), (2, candC2, fst[k2mask])):
        cg = groups[cand]
        for g in np.unique(groups[starts]):
            k = int((groups[starts] == g).sum()); pool = cand[cg == g]
            if k > len(pool):
                notes.append(f"laag {layer} groep {g}: {k} starts, {len(pool)} kandidaten")
                pool = cand  # terugval: hele laag
            plan.append((pool, k))
    sims = np.empty(nsim, dtype=int); hi = dend + W
    for s in range(nsim):
        rf = np.sort(np.concatenate([rng.choice(pool, size=k, replace=False) for pool, k in plan]))
        sims[s] = count(dend, rf, W)
    return float(np.mean(sims >= obs)), float(sims.mean()), "; ".join(notes)


def sim_block(dend, fst, runs, isd, candC1, candC2, nsim, rng, obs, W, n):
    """Runblok-nul: elke start krijgt zijn eigen runlengte, blokken overlappen niet,
    laag (droogte- of niet-droogteweek) naar de startweek als bij C'. Plaatsing
    sequentieel in willekeurige volgorde.

    Reparatie 2 december 2026 (voorwaarde bij besluit 1): tot dan werd een blok na
    300 mislukte willekeurige pogingen weggelaten, waardoor een simulatie minder
    starts had dan de waarneming (bij SRI -0,5 in elke cel, mediaan 0,3 blokken per
    simulatie, maximaal 5). Nu: eerst 30 willekeurige pogingen, daarna de exacte
    verzameling vrije posities (cumulatieve som van de bezetting); is die leeg, dan
    begint de hele simulatie opnieuw. Elke simulatie telt daardoor precies zoveel
    starts als de waarneming. Teruggegeven: p (bovenstaart), verwachting, aantal
    herstarts en de volledige simulatieverdeling (voor de tweezijdige toets)."""
    sims = np.empty(nsim, dtype=int); hi = dend + W; restarts = 0
    layer = [candC2 if isd[x] else candC1 for x in fst]
    L = [int(r) for r in runs]
    s = 0
    while s < nsim:
        occ = np.zeros(n + max(L) + 70, bool); chosen = []; complete = True
        for j in rng.permutation(len(fst)):
            cand = layer[j]; Lj = L[j]; ok = False
            for _ in range(30):
                x = int(cand[rng.integers(len(cand))])
                if not occ[x:x + Lj + 1].any():
                    ok = True; break
            if not ok:
                c = np.concatenate([[0], np.cumsum(occ)])
                feas = cand[c[cand + Lj + 1] - c[cand] == 0]
                if len(feas) == 0:
                    complete = False; break
                x = int(feas[rng.integers(len(feas))])
            occ[x:x + Lj + 1] = True; chosen.append(x)
        if not complete:
            restarts += 1
            if restarts > 50 * nsim: raise RuntimeError("runblok-nul: te veel herstarts")
            continue
        rf = np.sort(np.array(chosen, dtype=int))
        if len(rf) != len(fst): raise RuntimeError("zelfcontrole: aantal blokken")
        sims[s] = count(dend, rf, W)
        s += 1
    return float(np.mean(sims >= obs)), float(sims.mean()), restarts, sims


def _place_longest_first(fst, L, cand, isd, nsim, n, rng, depth=0):
    """Startconfiguratie voor de mcmc-ketens, los van de waarneming: blokken in
    volgorde van afnemende lengte, elk uniform op een vrije plek in zijn laag
    (30 willekeurige pogingen, daarna de exacte vrije verzameling per keten).
    Ketens waarin een blok nergens meer past worden opnieuw geplaatst. Geldig per
    constructie; de verdeling ervan doet er niet toe, want de ketens brengen hem
    naar de uniforme verdeling. Levert pos (nsim, nF) en occ."""
    if depth > 200: raise RuntimeError("mcmc-start: blok past nergens, ook na herplaatsing")
    nF = len(fst); pos = np.empty((nsim, nF), int); occ = np.zeros((nsim, n + int(L.max()) + 70), bool)
    bad = np.zeros(nsim, bool)
    for j in np.argsort(-L, kind="stable"):
        idx = np.arange(L[j] + 1); todo = ~bad; cur = np.zeros(nsim, int)
        for _ in range(30):
            if not todo.any(): break
            t = np.where(todo)[0]
            x = cand[j][rng.integers(len(cand[j]), size=len(t))]
            ok = ~occ[t[:, None], x[:, None] + idx].any(axis=1)
            cur[t[ok]] = x[ok]; todo[t[ok]] = False
        for r in np.where(todo)[0]:
            c = np.concatenate([[0], np.cumsum(occ[r])])
            feas = cand[j][c[cand[j] + L[j] + 1] - c[cand[j]] == 0]
            if len(feas) == 0: bad[r] = True; todo[r] = False; continue
            cur[r] = feas[rng.integers(len(feas))]
        good = ~bad
        occ[np.where(good)[0][:, None], cur[good][:, None] + idx] = True; pos[good, j] = cur[good]
    if bad.any():
        p2, o2 = _place_longest_first(fst, L, cand, isd, int(bad.sum()), n, rng, depth + 1)
        pos[bad] = p2; occ[bad] = o2
    return pos, occ


def _make_room(j, r, pos, occ, L, cand, bmask, rng):
    """Plaatst blok j in keten r op een toegestane week van zijn eigen verzameling door
    de blokken die daar liggen elk binnen hun eigen toegestane weken te verschuiven.
    Probeert de kandidaatweken van j in willekeurige volgorde. Laat occ en pos alleen
    veranderd achter als het lukt. Blok j staat bij aanroep niet in occ[r]."""
    nF = pos.shape[1]; Lj = int(L[j])
    for x in rng.permutation(cand[j]):
        x = int(x)
        lo_, hi_ = x, x + Lj
        blockers = [k for k in range(nF) if k != j and pos[r, k] <= hi_ and pos[r, k] + L[k] >= lo_]
        if len(blockers) > 3: continue
        o = occ[r].copy()
        for k in blockers: o[pos[r, k]:pos[r, k] + L[k] + 1] = False
        o[x:x + Lj + 1] = True
        new_pos = {}
        for k in blockers:
            c = np.concatenate([[0], np.cumsum(o)])
            ck = cand[k]; feas = ck[c[ck + L[k] + 1] - c[ck] == 0]
            if len(feas) == 0: break
            y = int(feas[rng.integers(len(feas))]); o[y:y + L[k] + 1] = True; new_pos[k] = y
        else:
            occ[r] = o; pos[r, j] = x
            for k, y in new_pos.items(): pos[r, k] = y
            return True
    return False


def sim_block_mcmc(dend, fst, runs, isd, candC1, candC2, nsim, rng, obs, W, n, sweeps=MCMC_SWEEPS, init=None, note_extra="", groups=None, return_pos=False):
    """Runblok-nul, exacte sampler (2 december 2026). Doelverdeling: uniform over alle
    configuraties van len(fst) blokken met de waargenomen runlengtes, elk blok met zijn
    start in de toegestane weken van zijn laag (candC1 of candC2), zonder overlap.
    Sampler: nsim onafhankelijke Metropolis-ketens. Start (MCMC_INIT): "observed", alle
    ketens in de waargenomen configuratie; "seq", elke keten in een eigen willekeurige
    plaatsing langste-blok-eerst; "mixed" (standaard), de ene helft zo, de andere helft
    zo, zodat het verschil tussen de helften de convergentie meet. Per sweep krijgt elk
    blok, in willekeurige volgorde, een voorstel: met kans 1/2 uniform uit zijn
    kandidaatweken, anders een verschuiving van 1 tot 3 weken (symmetrisch, alleen
    naar een kandidaatweek). Het voorstel wordt aangenomen als het blok op de nieuwe
    plek met geen ander blok overlapt. Beide voorstellen zijn symmetrisch, dus de
    stationaire verdeling is uniform over de geldige configuraties. Vervangt de
    sequentiële plaatsing met herstart, die in drukke cellen (Oder Krapowice: 1
    geslaagde op 300.000 pogingen) niet af komt. Teruggegeven: p (bovenstaart),
    verwachting, acceptatiekans, verschil in verwachting tussen de twee starthelften,
    simulatieverdeling."""
    init = init or MCMC_INIT
    nF = len(fst); L = np.asarray(runs, int)
    cand = [candC2 if isd[x] else candC1 for x in fst]
    n_free = 0
    if groups is not None:
        # seizoensvariant (8 december, vraag C32): elk blok blijft in de kalendermaand
        # van zijn waargenomen start, binnen zijn laag; zonder kandidaat in die maand
        # (start in de laatste W weken) blijft de hele laag over
        g = np.asarray(groups); new_cand = []
        for c, x in zip(cand, fst):
            c2 = c[g[c] == g[int(x)]]
            if len(c2) == 0: c2 = c; n_free += 1
            new_cand.append(c2)
        cand = new_cand
    PAD = n + int(L.max()) + 70   # marge achter de reeks: lange runs (gereguleerde cellen) mogen niet buiten de array vallen
    cmask = np.zeros((2, PAD), bool); cmask[0, candC1] = True; cmask[1, candC2] = True
    lay = np.array([1 if isd[x] else 0 for x in fst])
    bmask = np.zeros((nF, PAD), bool)
    for j in range(nF): bmask[j, cand[j]] = True   # zonder groups gelijk aan cmask[lay[j]]
    rows = np.arange(nsim)[:, None]
    n_room = 0; n_wide = 0
    n_obs = {"observed": nsim, "seq": 0, "mixed": nsim // 2}[init]
    pos = np.empty((nsim, nF), int); occ = np.zeros((nsim, PAD), bool)
    if n_obs:
        pos[:n_obs] = np.asarray(fst, int)
        for j in range(nF):
            occ[np.arange(n_obs)[:, None], pos[:n_obs, j][:, None] + np.arange(L[j] + 1)] = True
        # een waargenomen start kan buiten de kandidaatverzameling liggen (laatste W
        # weken); zulke blokken krijgen eerst een geldige plek
        for j in range(nF):
            if bmask[j, int(fst[j])]: continue
            idx = np.arange(L[j] + 1); r0 = np.arange(n_obs)
            occ[r0[:, None], pos[:n_obs, j][:, None] + idx] = False
            todo = np.ones(n_obs, bool); cur = pos[:n_obs, j].copy()
            for _ in range(10000):
                if not todo.any(): break
                t = np.where(todo)[0]; x = cand[j][rng.integers(len(cand[j]), size=len(t))]
                ok = ~occ[t[:, None], x[:, None] + idx].any(axis=1); cur[t[ok]] = x[ok]; todo[t[ok]] = False
            occ[r0[todo == False][:, None], cur[todo == False][:, None] + idx] = True; pos[r0[todo == False], j] = cur[todo == False]
            if todo.any():
                # 8 december 2026, besluit Floris (seizoensvariant, mild niveau): een blok
                # dat in de laatste W weken start (eind december van het laatste jaar)
                # vindt in de waargenomen opstelling soms geen vrije week in zijn maand.
                # Stap 1: ruimte maken. Een ander blok schuift binnen zijn eigen
                # toegestane weken op, zodat dit blok een plek in zijn maand krijgt. Dit
                # verandert alleen het startpunt van de keten, niet de nulverdeling.
                # Stap 2 (vangnet): lukt dat niet, dan krijgt dit ene blok de hele laag,
                # zoals een blok zonder kandidaat in zijn maand (n_free). Geen blok valt af.
                for r in np.where(todo)[0]:
                    placed = _make_room(j, r, pos, occ, L, cand, bmask, rng)
                    if placed: todo[r] = False; n_room += 1
                if todo.any():
                    c_wide = candC2 if isd[int(fst[j])] else candC1
                    cand[j] = c_wide; bmask[j] = False; bmask[j, c_wide] = True; n_wide += 1
                    for r in np.where(todo)[0]:
                        c = np.concatenate([[0], np.cumsum(occ[r])])
                        feas = c_wide[c[c_wide + L[j] + 1] - c[c_wide] == 0]
                        if len(feas) == 0: raise RuntimeError("mcmc: startblok ook in de hele laag niet te plaatsen")
                        x = int(feas[rng.integers(len(feas))]); occ[r, x:x + L[j] + 1] = True; pos[r, j] = x
    if n_obs < nsim:
        try:
            p2, o2 = _place_longest_first(fst, L, cand, isd, nsim - n_obs, n, rng)
            pos[n_obs:] = p2; occ[n_obs:] = o2
        except RuntimeError:
            # te volle cel: alle ketens starten in de waargenomen configuratie
            return sim_block_mcmc(dend, fst, runs, isd, candC1, candC2, nsim, rng, obs, W, n, sweeps, init="observed", note_extra="start seq niet mogelijk", groups=groups, return_pos=return_pos)
    accepted = 0; proposed = 0
    hi = dend + W
    def mean_k():
        srt = np.sort(pos, axis=1)
        return float(np.mean([count(dend, srt[r], W) for r in range(nsim)]))
    checkpoints = {}
    every = max(1, sweeps // 8)
    for sw in range(sweeps):
        if sw % every == 0: checkpoints[sw] = mean_k()
        for j in rng.permutation(nF):
            idx = np.arange(L[j] + 1); old = pos[:, j]
            occ[rows, old[:, None] + idx] = False
            glob = rng.random(nsim) < 0.5
            x_g = cand[j][rng.integers(len(cand[j]), size=nsim)]
            shift = rng.integers(1, 4, size=nsim) * rng.choice([-1, 1], size=nsim)
            x_l = np.clip(old + shift, 0, n - 1)
            x = np.where(glob, x_g, x_l)
            valid = bmask[j, x] & (x <= n - 1 - W)
            conflict = occ[rows, x[:, None] + idx].any(axis=1) | ~valid
            new = np.where(conflict, old, x)
            occ[rows, new[:, None] + idx] = True
            pos[:, j] = new
            accepted += int((~conflict).sum()); proposed += nsim
    for j in range(nF):
        if not bmask[j, pos[:, j]].all(): raise RuntimeError("zelfcontrole mcmc: start buiten kandidaatverzameling")
    if int(occ.sum()) != nsim * int((L + 1).sum()): raise RuntimeError("zelfcontrole mcmc: overlap")
    sims = np.empty(nsim, int)
    srt = np.sort(pos, axis=1)
    for s_ in range(nsim):
        sims[s_] = count(dend, srt[s_], W)
    split = float(sims[:n_obs].mean() - sims[n_obs:].mean()) if 0 < n_obs < nsim else float("nan")
    trace = " ".join(f"{k}:{v:.2f}" for k, v in checkpoints.items()) + f" {sweeps}:{sims.mean():.2f}"
    info = (f"{n_free} blokken zonder maandkandidaat; " if n_free else "") + (f"eindblok via ruimte maken geplaatst in {n_room} ketens; " if n_room else "") + (f"{n_wide} eindblok(ken) met de hele laag; " if n_wide else "") + f"acceptatie {accepted / max(proposed, 1):.2f}, {sweeps} sweeps, start {init}" + (f", helften {split:+.2f}" if np.isfinite(split) else "") + (f", {note_extra}" if note_extra else "") + f"; spoor {trace}"
    if return_pos:   # 12 december 2026: eindposities per blok erbij, voor scripts 68 en 69; standaard uit, uitvoer ongewijzigd
        return float(np.mean(sims >= obs)), float(sims.mean()), info, split, sims, pos
    return float(np.mean(sims >= obs)), float(sims.mean()), info, split, sims


def two_sided(sims, obs):
    """p onder (sims <= obs) en tweezijdig als 2 * min(p_boven, p_onder), begrensd op 1."""
    lo = float(np.mean(sims <= obs)); hi = float(np.mean(sims >= obs))
    return lo, min(1.0, 2.0 * min(lo, hi))


def main():
    t0 = time.time()
    f = open(OUTCSV, "w", newline=""); w = csv.writer(f)
    if VARIANT == "marginal":
        w.writerow(["period", "river", "village", "n_droughts", "share_post", "share_all", "share_season_matched",
                    "marginal_all", "marginal_season"])
    elif VARIANT == "shift":
        w.writerow(["period", "river", "village", "shift_years", "n_dr", "n_fl_starts", "obs", "pA", "expA", "pCp", "expCp", "note"])
    else:
        w.writerow(["variant", "param", "period", "river", "village", "n_dr", "n_fl_starts", "k_layer1", "k_layer2",
                    "obs", "pA", "expA", "pCp", "expCp", "pCp_lo", "pCp_two", "n_cand_Cp1", "n_cand_Cp2", "note", "seconds"])
    W = WINDOW if VARIANT in ("window", "block") else 4   # block: venster via WINDOW sinds 8 december (vraag C31), standaard 4
    rows = 0; allsims = {}
    for pi, (pname, (b, e)) in enumerate(PERIODS):
        for li, (river, village, lat, lon) in enumerate(locs, start=_a if LOC_RANGE else 0):
            t1 = time.time()
            if VARIANT == "marginal":
                sri, q, weeks = chain(lat, lon, b, e, 4)
                isd, isf, dend, fst, _ = events(sri, q, weeks, ST_COP, FQ_COP, 4)
                qa = q.values; n = len(qa)
                # piek in (t, t+4] boven het niveau, per venster t
                peak = np.array([np.nanmax(qa[t + 1:t + 5]) if t + 1 < n else np.nan for t in range(n)])
                ok = np.isfinite(peak)
                exceed = (peak > FQ_COP)
                post = dend[dend + 1 < n]
                share_post = float(exceed[post].mean()) if len(post) else np.nan
                share_all = float(exceed[ok].mean())
                months = pd.DatetimeIndex(weeks).month.values
                wmon = np.bincount(months[post], minlength=13)[1:] / max(len(post), 1)
                share_m = np.array([exceed[ok & (months == m)].mean() if (ok & (months == m)).any() else np.nan for m in range(1, 13)])
                share_season = float(np.nansum(wmon * share_m))
                w.writerow([pname, river, village, len(post), round(share_post, 4), round(share_all, 4),
                            round(share_season, 4), round(share_post - share_all, 4), round(share_post - share_season, 4)])
                f.flush(); rows += 1; continue

            sri, q, weeks = chain(lat, lon, b, e, W)
            n = len(weeks)
            if VARIANT == "shift":
                isd, _, dend, _, _ = events(sri, q, weeks, ST, FQ, W)
                for k in SHIFTS:
                    sh = int(round(k * 365.25 / 7))
                    q_sh = q.copy(data=np.roll(q.values, sh))
                    _, isf, _, fst, runs = events(sri, q_sh, weeks, ST, FQ, W)
                    rng = np.random.default_rng([48, li, pi, 7, k])
                    groups = None
                    if SHIFT_SEASON:
                        months = pd.DatetimeIndex(weeks).month.values
                        groups = months if SHIFT_SEASON == "month" else (months % 12) // 3
                    res = one_test(dend, fst, isd, isf, n, W, rng, groups=groups, runs=runs if SHIFT_NULL == "block" else None)
                    w.writerow([pname, river, village, k, len(dend), len(fst)] + res)
                    f.flush(); rows += 1
                continue

            isd, isf, dend, fst, runs = events(sri, q, weeks, ST, FQ, W)
            obs_sorted = np.sort(fst); obs = count(dend, obs_sorted, W)
            k2 = int(isd[fst].sum()); k1 = len(fst) - k2
            tail_ok = np.zeros(n, bool); tail_ok[:max(0, n - W)] = True
            prevf = np.concatenate([[False], isf[:-1]])
            candA = np.where(tail_ok)[0]
            candC1 = np.where(~isd & ~prevf & tail_ok)[0]; candC2 = np.where(isd & ~prevf & tail_ok)[0]
            row = [VARIANT, {"window": W, "season": SEASON}.get(VARIANT, ""), pname, river, village,
                   len(dend), len(fst), k1, k2, obs]
            note = []
            if len(dend) == 0 or len(fst) == 0: note.append("niet toetsbaar")
            if k2 > len(candC2): note.append(f"laag 2 past niet ({k2} > {len(candC2)})")
            if k1 > len(candC1): note.append(f"laag 1 past niet ({k1} > {len(candC1)})")
            if note:
                w.writerow(row + [""] * 6 + [len(candC1), len(candC2), "; ".join(note), round(time.time() - t1, 1)])
                f.flush(); rows += 1; continue
            if VARIANT == "base":
                # zelfde randomstroom als script 37: seed, pass A, pass B', pass C'
                rng = np.random.default_rng([46, li, int(ST * 100), int(FQ * 10000), pi])
                candB1 = np.where(~isd & tail_ok)[0]; candB2 = np.where(isd & tail_ok)[0]
                pA, eA = sim_pass(dend, candA, np.empty(0, int), len(fst), 0, NSIM, rng, obs, W)
                sim_pass(dend, candB1, candB2, k1, k2, NSIM, rng, obs, W, isd=isd)
                pC, eC = sim_pass(dend, candC1, candC2, k1, k2, NSIM, rng, obs, W, isd=isd, prevf=prevf, startrule=True)
            elif VARIANT == "block":
                rng = np.random.default_rng([48, li, pi, 9, W])
                pA, eA = sim_pass(dend, candA, np.empty(0, int), len(fst), 0, NSIM, rng, obs, W)
                if SAMPLER == "mcmc":
                    groups = None
                    if BLOCK_SEASON:
                        months = pd.DatetimeIndex(weeks).month.values
                        groups = months if BLOCK_SEASON == "month" else (months % 12) // 3
                    pC, eC, info, split, sims = sim_block_mcmc(dend, fst, runs, isd, candC1, candC2, NSIM, rng, obs, W, n, groups=groups)
                    note.append(info)
                else:
                    pC, eC, restarts, sims = sim_block(dend, fst, runs, isd, candC1, candC2, NSIM, rng, obs, W, n)
                    if restarts: note.append(f"{restarts} herstarts")
                pC_lo, pC_two = two_sided(sims, obs)
                allsims[f"{pname}|{river}|{village}"] = sims
            elif VARIANT == "season":
                rng = np.random.default_rng([48, li, pi, 5, 12 if SEASON == "month" else 4])
                months = pd.DatetimeIndex(weeks).month.values
                groups = months if SEASON == "month" else (months % 12) // 3
                pA, eA = sim_pass(dend, candA, np.empty(0, int), len(fst), 0, NSIM, rng, obs, W)
                pC, eC, msg = sim_season(dend, fst, isd, candC1, candC2, groups, NSIM, rng, obs, W)
                if msg: note.append(msg)
            else:
                rng = np.random.default_rng([48, li, pi, {"window": 1, "edge": 2, "pool": 3, "common": 4}[VARIANT], W])
                pA, eA = sim_pass(dend, candA, np.empty(0, int), len(fst), 0, NSIM, rng, obs, W)
                pC, eC = sim_pass(dend, candC1, candC2, k1, k2, NSIM, rng, obs, W, isd=isd, prevf=prevf, startrule=True)
            w.writerow(row + [round(pA, 5), round(eA, 2), round(pC, 5), round(eC, 2),
                              round(pC_lo, 5) if VARIANT == "block" else "", round(pC_two, 5) if VARIANT == "block" else "",
                              len(candC1), len(candC2), "; ".join(note) or "ok", round(time.time() - t1, 1)])
            f.flush(); rows += 1
            if rows % 24 == 0 or (li == len(locs) - 1 and pi == 1):
                el = time.time() - t0
                print(f"[{rows}] {VARIANT}{tag} {pname} {river} {village[:14]} pC'={pC:.4f} ({el/60:.1f} min)", flush=True)
    f.close()
    if allsims:
        np.savez_compressed(f"{OUT}/sims_{VARIANT}{tag}{'_smoke' if LIMIT else ''}.npz", **allsims)
    with open(f"{OUT}/manifest_{VARIANT}{tag}{'_smoke' if LIMIT else ''}.yaml", "w") as fh:
        fh.write(f"script: scripts/48_coauthor_checks.py\nvariant: {VARIANT}\nparam: {tag or '-'}\nwindow: {W}\n"
                 f"nsim: {NSIM}\nsampler: {SAMPLER if VARIANT == 'block' or SHIFT_NULL == 'block' else '-'}\nmcmc_sweeps: {MCMC_SWEEPS}\nmcmc_init: {MCMC_INIT}\nstatistic: {STAT}\ndefinition: SRI < -{ST:g}, flood quantile {FQ:.4f}\nsri_method: {SRI_METHOD}\ndrought_ref: {DROUGHT_REF or 'sri per calendar week'}\nflood_ref: {FLOOD_REF or 'all days'}\nreference: {REF}\nrows: {rows}\n"
                 f"run_minutes: {(time.time() - t0) / 60:.1f}\npython: {platform.python_version()}\n"
                 f"inputs:\n  {DATA}: {sha256(DATA)}\n")
    print("klaar:", OUTCSV, f"({(time.time() - t0) / 60:.1f} min)")


def one_test(dend, fst, isd, isf, n, W, rng, groups=None, runs=None):
    """Een C'-toets (met A ernaast) voor gegeven events; gebruikt door de variant shift.
    Met groups (maand of seizoen per week) is C' seizoensgestratificeerd, als in sim_season."""
    obs = count(dend, np.sort(fst), W)
    k2 = int(isd[fst].sum()); k1 = len(fst) - k2
    tail_ok = np.zeros(n, bool); tail_ok[:max(0, n - W)] = True
    prevf = np.concatenate([[False], isf[:-1]])
    candA = np.where(tail_ok)[0]
    candC1 = np.where(~isd & ~prevf & tail_ok)[0]; candC2 = np.where(isd & ~prevf & tail_ok)[0]
    if len(dend) == 0 or len(fst) == 0 or k2 > len(candC2) or k1 > len(candC1):
        return [obs, "", "", "", "", "niet toetsbaar"]
    pA, eA = sim_pass(dend, candA, np.empty(0, int), len(fst), 0, NSIM, rng, obs, W)
    if runs is not None:
        if SAMPLER == "mcmc":
            # 9 december: groups (SHIFT_SEASON) ook naar de runblok-sampler, voor de size van de maandnul
            pC, eC, info, split, _ = sim_block_mcmc(dend, fst, runs, isd, candC1, candC2, NSIM, rng, obs, W, n, groups=groups)
            return [obs, round(pA, 5), round(eA, 2), round(pC, 5), round(eC, 2), info.split(";")[0]]
        pC, eC, restarts, _ = sim_block(dend, fst, runs, isd, candC1, candC2, NSIM, rng, obs, W, n)
        return [obs, round(pA, 5), round(eA, 2), round(pC, 5), round(eC, 2), f"{restarts} herstarts" if restarts else "ok"]
    if groups is not None:
        pC, eC, msg = sim_season(dend, fst, isd, candC1, candC2, groups, NSIM, rng, obs, W)
        return [obs, round(pA, 5), round(eA, 2), round(pC, 5), round(eC, 2), msg or "ok"]
    pC, eC = sim_pass(dend, candC1, candC2, k1, k2, NSIM, rng, obs, W, isd=isd, prevf=prevf, startrule=True)
    return [obs, round(pA, 5), round(eA, 2), round(pC, 5), round(eC, 2), "ok"]


if __name__ == "__main__":
    main()
