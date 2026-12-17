"""Meetreeksen naast de EFAS-reanalyse: Po, Ebro, Taag en Maas (16 december 2026).

Vraag van een co-auteur (C56) en Reviewer 4 (R4-02): kloppen de droogte-flood-overgangen ook in
gemeten afvoer? Floris, 16 december: Po, Ebro en twee andere kanshebbers (Taag, Maas).

Stap 1 (dit script): de daggemiddelde afvoer van zeven meetstations naast de zeven
EFAS-locaties zetten, in hetzelfde formaat als data/efas_v5_dis06_48_locations_1995_2024.nc,
zodat script 48 er ongewijzigd op kan draaien (script 75). Twee bestanden:

  gauge.nc        de meetreeks per station, gaten tot en met 15 dagen lineair gevuld,
                  langere gaten en de dagen na het laatste meetjaar NaN
  efas_masked.nc  de EFAS-reeks op hetzelfde rasterpunt, NaN op precies dezelfde dagen

De coordinaten van elk punt zijn die van het EFAS-rasterpunt van de locatie, zodat
find_nearest_grid_point in script 48 hetzelfde punt kiest.

Bronnen (ruwe downloads, niet in de repo; de gebruikte reeksen staan in
data/raw/gauges/, een CSV per station):
  ARPAE Emilia-Romagna, open data REST-API, meteo_opendata_stazioni_annali_portata_media_giornaliera
    (CC BY 4.0). reftime is het einde van de dag: waarde voor dag D staat op D+1 00:00 GMT.
  CEDEX, Anuario de Aforos 2021-2022, afliq.csv voor EBRO en TAJO (daggemiddelde, tot 30-09-2022).
  Rijkswaterstaat, ddapi20 Waterwebservices, Grootheid Q, maastricht.sintpieter.

Draaien vanuit de repo-root:
  .venv/bin/python scripts/74_gauge_series.py <map met de ruwe downloads>
"""
import hashlib, json, os, sys
import numpy as np, pandas as pd, xarray as xr

RAW = sys.argv[1]
DATA = "data/efas_v5_dis06_48_locations_1995_2024.nc"
OUT = "results/2026-12-16_gauge_check"
GDIR = "data/raw/gauges"
MAXFILL = 15   # dagen: kortere gaten lineair vullen

# locatie (village in de notebook) -> (bron, stations-id, stationsnaam, afstand tot de locatie)
STATIONS = {
    "Piacenza": ("arpae", "11278", "Piacenza (ARPAE 11278)", "0 km"),
    "Cermede / Castelmassa": ("arpae", "11281", "Pontelagoscuro (ARPAE 11281)", "about 35 km downstream"),
    "Tudela": ("cedex:EBRO", 9002, "Castejón (CEDEX 9002)", "15 km upstream"),
    "Zaragoza": ("cedex:EBRO", 9011, "Zaragoza (CEDEX 9011)", "0 km"),
    "Toledo": ("cedex:TAJO", 3012, "La Portusa (CEDEX 3012)", "13 km downstream"),
    "La Bazagona": ("cedex:TAJO", 3184, "La Bazagona (CEDEX 3184)", "2 km"),
    "Maastricht": ("rws", "maastricht.sintpieter", "Maastricht Sint Pieter (RWS)", "2 km"),
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load(src, sid):
    if src == "arpae":
        name = {"11278": "piacenza", "11281": "pontelagoscuro"}[sid]
        rows = json.load(open(f"{RAW}/po/{name}.json"))
        s = pd.Series({pd.to_datetime(t) - pd.Timedelta(days=1): v for t, v in rows})
        s.index = s.index.tz_localize(None).normalize()
        return s, f"{RAW}/po/{name}.json"
    if src.startswith("cedex"):
        basin = src.split(":")[1]
        path = f"{RAW}/{basin}_afliq.csv"
        a = pd.read_csv(path, sep=";", usecols=["indroea", "fecha", "caudal"])
        a = a[a.indroea == sid]
        s = pd.Series(a.caudal.values, index=pd.to_datetime(a.fecha, dayfirst=True)).dropna()
        return s, path
    if src == "rws":
        path = f"{RAW}/meuse/sintpieter.json"
        d = json.load(open(path))
        t = pd.to_datetime(list(d.keys()), utc=True).tz_convert("Europe/Amsterdam").tz_localize(None)
        s = pd.Series(list(d.values()), index=t).sort_index()
        s = s[(s > 0) & (s < 1e5)]
        return s.resample("1D").mean().dropna(), path
    raise ValueError(src)


def main():
    os.makedirs(OUT, exist_ok=True); os.makedirs(GDIR, exist_ok=True)
    d = xr.open_dataset(DATA)
    times = pd.DatetimeIndex(d.valid_time.values)
    days = times.normalize()
    gauge, efas, meta, inputs = [], [], [], {}
    for village, (src, sid, sname, dist) in STATIONS.items():
        k = int(np.where(d.village.values == village)[0][0])
        s, path = load(src, sid)
        inputs[path] = sha256(path)
        s = s[~s.index.duplicated()].reindex(pd.date_range("1995-01-01", "2024-12-31"))
        s = s.where(s > 0)   # 0 m3/s is een meetfout (Piacenza, 16-20 januari 2010: vijf dagen)
        filled = s.interpolate(limit=MAXFILL, limit_area="inside")
        filled.to_frame("discharge_m3s").rename_axis("date").to_csv(f"{GDIR}/{village.split(' / ')[-1].lower().replace(' ', '_')}_{src.split(':')[0]}_{sid}.csv")
        g = filled.reindex(days).values.astype("float32")
        e = d.dis06.isel(point=k).values.astype("float32").copy()
        mask = ~np.isfinite(g)
        e[mask] = np.nan
        gauge.append(g); efas.append(e)
        ok = ~mask
        r = np.corrcoef(np.log(g[ok]), np.log(e[ok]))[0, 1]
        last = s.last_valid_index()
        meta.append({"village": village, "river": str(d.river.values[k]), "station": sname, "distance": dist,
                     "days_used": int(ok.sum()), "days_missing": int(mask.sum()),
                     "gaps_filled_days": int(s.isna().sum() - filled.isna().sum()),
                     "last_date": str(last.date()), "mean_gauge": round(float(np.nanmean(g)), 1),
                     "mean_efas": round(float(np.nanmean(e)), 1),
                     "ratio_mean_efas_gauge": round(float(np.nanmean(e) / np.nanmean(g)), 3),
                     "r_log_daily": round(float(r), 3)})
        print(meta[-1])
    pts = [int(np.where(d.village.values == v)[0][0]) for v in STATIONS]
    base = d.isel(point=pts)
    for name, arr in (("gauge", gauge), ("efas_masked", efas)):
        ds = base.copy()
        ds["dis06"] = (("point", "valid_time"), np.vstack(arr))
        ds.to_netcdf(f"{OUT}/{name}.nc")
    pd.DataFrame(meta).to_csv(f"{OUT}/stations.csv", index=False)
    with open(f"{OUT}/manifest_series.yaml", "w") as fh:
        fh.write("script: scripts/74_gauge_series.py\n"
                 f"max_fill_days: {MAXFILL}\ninputs:\n  {DATA}: {sha256(DATA)}\n"
                 + "".join(f"  {k}: {v}\n" for k, v in inputs.items()))


if __name__ == "__main__":
    main()
