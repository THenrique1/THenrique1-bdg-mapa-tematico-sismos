"""
01 - Extração, tratamento e organização dos dados de sismos.

Entradas (pasta dados/brutos):
  sisbra_v2024May09.zip (catalogo_CLEAN_v2024May09.csv)  Catálogo Sísmico Brasileiro (USP), 1720-2023
  sismos_usp_fdsn_2024-2026.txt                     Serviço FDSN do Centro de Sismologia da USP, 2024-2026
  sismos_usgs_M5_1973-2026.csv                      USGS ComCat, M>=5 (contexto andino)
  ibge_uf.geojson / ibge_estados.json               Malha e nomes das UFs (IBGE)
  ne_50m_admin_0_countries.geojson                  Países (Natural Earth 1:50 milhões)
  PB2002_boundaries.json                            Limites de placas (Bird, 2003)

Saídas (pasta dados/tratados): GeoJSON/CSV prontos para o mapa e para o QGIS,
mais resumo.json com os números citados no texto.
"""
import json
import os
import sys
import zipfile
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import geo_utils as gu  # noqa: E402

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BRUTOS = os.path.join(RAIZ, "dados", "brutos")
TRATADOS = os.path.join(RAIZ, "dados", "tratados")
os.makedirs(TRATADOS, exist_ok=True)

MAG_MIN = 2.5            # limiar de magnitude para o mapa
FAIXA_MAR_KM = 370.4     # 200 milhas náuticas (aproximação da ZEE)
EXTENSAO = dict(lon_min=-84.0, lon_max=-28.0, lat_min=-36.0, lat_max=8.0)

# ---------------------------------------------------------------- domínios
TM_SISBRA = {-1: "sem magnitude", 0: "mb", 1: "mR", 2: "média mb/mR",
             3: "mb (área afetada)", 4: "mb (intensidade máxima)",
             5: "indireta (ML ou microssísmica)"}
CAT_SISBRA = {"A": "histórico", "B": "histórico", "C": "histórico",
              "I": "instrumental"}
CLASSES_MAG = [(2.5, 3.0, "2,5–2,9"), (3.0, 4.0, "3,0–3,9"), (4.0, 5.0, "4,0–4,9"),
               (5.0, 6.0, "5,0–5,9"), (6.0, 10.0, "≥ 6,0")]


def classe_mag(m):
    if pd.isna(m) or m < MAG_MIN:
        return "abaixo de 2,5 ou sem magnitude"
    for lo, hi, rot in CLASSES_MAG:
        if lo <= m < hi:
            return rot
    return "≥ 6,0"


def classe_prof(p):
    if pd.isna(p):
        return "não informada"
    if p < 70:
        return "rasa (< 70 km)"
    if p < 300:
        return "intermediária (70–300 km)"
    return "profunda (≥ 300 km)"


LON_LIMITE_OESTE = -68.0  # a oeste daqui (Acre e oeste do AM) há sismos rasos, intermediários e profundos


def classe_prof_mapa(prof, lon):
    """Classe usada no mapa. Sem profundidade a leste de 68° W => rasa presumida:
    no interior estável da placa os focos conhecidos são crustais (mediana 2 km)."""
    if pd.isna(prof):
        return "rasa presumida" if lon >= LON_LIMITE_OESTE else "não informada"
    return classe_prof(prof)


def num(s):
    return pd.to_numeric(pd.Series(s, dtype=str).str.strip(), errors="coerce")


# ---------------------------------------------------------------- 1. SISBRA
with zipfile.ZipFile(os.path.join(BRUTOS, "sisbra_v2024May09.zip")) as zf:
    with zf.open("sisbra_v2024May09/catalogo_CLEAN_v2024May09.csv") as fh:
        sis = pd.read_csv(fh, dtype=str, keep_default_na=False)
n_sisbra_bruto = len(sis)
s = pd.DataFrame()
s["id"] = ["SISBRA-%04d" % (i + 1) for i in range(len(sis))]
s["fonte"] = "SISBRA v2024May09 (CLEAN)"
s["ano"] = num(sis["year"]).astype("Int64")
mm, dd = sis["mm"].str.strip(), sis["dd"].str.strip()
s["data"] = [f"{a}" + (f"-{m}" if m else "") + (f"-{d}" if (m and d) else "")
             for a, m, d in zip(sis["year"].str.strip(), mm, dd)]
hh, mi, ss = sis["hh"].str.strip(), sis["min"].str.strip(), sis["ss.s"].str.strip()
s["hora"] = [(f"{h}:{m or '00'}" + (f":{x}" if x else "")) if h else ""
             for h, m, x in zip(hh, mi, ss)]
s["fuso"] = np.where(sis["L"].str.strip() == "L", "local", "UTC")
s["lat"] = num(sis["latit"])
s["lon"] = num(sis["longit"])
prof = num(sis["depth"])
s["prof_km"] = prof.where(prof > 0)                 # 0.0 = sem informação (README do SISBRA)
s["erro_km"] = num(sis["err(km)"])
tm = num(sis["tm"]).astype("Int64")
mag = num(sis["mag"])
s["mag"] = mag.where(tm != -1)                       # tm = -1: sem magnitude
s["tipo_mag"] = tm.map(TM_SISBRA)
s["periodo"] = sis["CAT"].str.strip().map(CAT_SISBRA)
s["categoria"] = sis["CAT"].str.strip()
s["intensidade_max"] = sis["Io"].str.strip()
s["uf_catalogo"] = sis["ST"].str.strip()
s["localidade"] = sis["Localities"].str.strip()
s["obs"] = sis["(source) comments"].str.strip()

# ---------------------------------------------------------------- 2. USP-FDSN
fd = pd.read_csv(os.path.join(BRUTOS, "sismos_usp_fdsn_2024-2026.txt"), sep="|",
                 dtype=str, keep_default_na=False)
fd.columns = [c.strip("#") for c in fd.columns]
n_fdsn_bruto = len(fd)
f = pd.DataFrame()
f["id"] = fd["EventID"]
f["fonte"] = "USP-FDSN 2024–2026 (preliminar)"
f["ano"] = fd["Time"].str[:4].astype(int).astype("Int64")
f["data"] = fd["Time"].str[:10]
f["hora"] = fd["Time"].str[11:19]
f["fuso"] = "UTC"
f["lat"] = num(fd["Latitude"])
f["lon"] = num(fd["Longitude"])
f["prof_km"] = num(fd["Depth/km"])
f["erro_km"] = np.nan
f["mag"] = num(fd["Magnitude"]).round(1)
f["tipo_mag"] = fd["MagType"]
f["periodo"] = "instrumental"
f["categoria"] = "I"
f["intensidade_max"] = ""
f["uf_catalogo"] = ""
f["localidade"] = fd["EventLocationName"]
f["obs"] = "tipo: " + fd["EventType"]
f = f[fd["EventType"].str.lower().eq("earthquake").values]

todos = pd.concat([s, f], ignore_index=True)
todos = todos[todos["lat"].notna() & todos["lon"].notna()].reset_index(drop=True)
n_sem_coord = (n_sisbra_bruto + n_fdsn_bruto) - len(todos)

# ---------------------------------------------------------------- 3. Malhas
uf_geo = gu.ler_geojson(os.path.join(BRUTOS, "ibge_uf.geojson"))
estados = {str(e["id"]): e for e in gu.ler_geojson(os.path.join(BRUTOS, "ibge_estados.json"))}
ufs = []
for feat in uf_geo["features"]:
    cod = feat["properties"]["codarea"]
    polys = gu.poligonos(feat["geometry"])
    e = estados[cod]
    ufs.append(dict(cod=cod, sigla=e["sigla"], nome=e["nome"], regiao=e["regiao"]["nome"],
                    polys=polys, area_km2=gu.area_km2(polys)))
vert = np.vstack([anel for u in ufs for p in u["polys"] for anel in p])
vert_uf = np.concatenate([[u["sigla"]] * len(anel) for u in ufs for p in u["polys"] for anel in p])

paises = gu.ler_geojson(os.path.join(BRUTOS, "ne_50m_admin_0_countries.geojson"))
paises_sa = [ft for ft in paises["features"] if ft["properties"]["ADM0_A3"] != "BRA"]


def juncao_espacial(df):
    """Atribui a cada epicentro a UF (ponto-em-polígono) ou a situação fora do território."""
    lon, lat = df["lon"].values, df["lat"].values
    uf = np.full(len(df), "", dtype=object)
    for u in ufs:
        livre = uf == ""
        if not livre.any():
            break
        dentro = gu.pontos_no_poligono(lon[livre], lat[livre], u["polys"])
        idx = np.where(livre)[0][dentro]
        uf[idx] = u["sigla"]
    em_terra = uf != ""
    pais = np.full(len(df), "", dtype=object)
    fora = np.where(~em_terra)[0]
    for ft in paises_sa:
        if len(fora) == 0:
            break
        dentro = gu.pontos_no_poligono(lon[fora], lat[fora], gu.poligonos(ft["geometry"]))
        pais[fora[dentro]] = ft["properties"].get("NAME_PT") or ft["properties"]["NAME"]
        fora = fora[~dentro]
    # distância à costa/fronteira do Brasil para os pontos no mar
    dist = np.full(len(df), np.nan)
    uf_prox = np.full(len(df), "", dtype=object)
    mar = np.where((~em_terra) & (pais == ""))[0]
    if len(mar):
        for i0 in range(0, len(mar), 200):
            bloco = mar[i0:i0 + 200]
            d = gu.haversine_km(lon[bloco, None], lat[bloco, None], vert[None, :, 0], vert[None, :, 1])
            dist[bloco] = d.min(axis=1)
            uf_prox[bloco] = vert_uf[d.argmin(axis=1)]
    situacao = np.where(em_terra, "terra (UF)",
                        np.where(pais != "", "país vizinho",
                                 np.where(dist <= FAIXA_MAR_KM, "mar (até 370 km da costa)",
                                          "oceano (além de 370 km)")))
    return uf, pais, dist, uf_prox, situacao


(todos["uf"], todos["pais"], todos["dist_costa_km"], todos["uf_mais_proxima"],
 todos["situacao"]) = juncao_espacial(todos)
todos["classe_prof"] = todos["prof_km"].map(classe_prof)
todos["classe_prof_mapa"] = [classe_prof_mapa(p, lo) for p, lo in zip(todos["prof_km"], todos["lon"])]
todos["classe_mag"] = todos["mag"].map(classe_mag)

# ---------------------------------------------------------------- 4. Camada principal
brasil = todos[todos["situacao"].isin(["terra (UF)", "mar (até 370 km da costa)"])].copy()
mapa = brasil[brasil["mag"] >= MAG_MIN].copy()
mapa = mapa.sort_values("mag").reset_index(drop=True)   # menores primeiro (desenho)

# ---------------------------------------------------------------- 5. Contexto USGS
us = pd.read_csv(os.path.join(BRUTOS, "sismos_usgs_M5_1973-2026.csv"))
n_usgs_bruto = len(us)
us = us[us["type"].eq("earthquake")].copy()
c = pd.DataFrame({"id": us["id"], "fonte": "USGS ComCat", "data": us["time"].str[:10],
                  "ano": us["time"].str[:4].astype(int), "lat": us["latitude"], "lon": us["longitude"],
                  "prof_km": us["depth"], "mag": us["mag"], "tipo_mag": us["magType"],
                  "localidade": us["place"]})
(c["uf"], c["pais"], c["dist_costa_km"], c["uf_mais_proxima"], c["situacao"]) = juncao_espacial(c)
contexto = c[c["situacao"].isin(["país vizinho", "oceano (além de 370 km)"])].copy()
contexto["classe_prof"] = contexto["prof_km"].map(classe_prof)
contexto = contexto.sort_values("prof_km").reset_index(drop=True)

# ---------------------------------------------------------------- 6. Agregação por UF
linhas = []
for u in ufs:
    sub = mapa[(mapa["uf"] == u["sigla"])]
    rasos = sub[sub["classe_prof_mapa"].isin(["rasa (< 70 km)", "rasa presumida"])]
    top = sub.sort_values("mag", ascending=False).head(1)
    linhas.append(dict(
        cod_uf=u["cod"], sigla=u["sigla"], nome=u["nome"], regiao=u["regiao"],
        area_km2=round(u["area_km2"], 1),
        n_sismos=len(sub), n_rasos=len(rasos),
        n_intermediarios=int((sub["classe_prof_mapa"] == "intermediária (70–300 km)").sum()),
        n_profundos=int((sub["classe_prof_mapa"] == "profunda (≥ 300 km)").sum()),
        n_prof_nao_inf=int((sub["classe_prof_mapa"] == "não informada").sum()),
        n_m4=int((sub["mag"] >= 4).sum()),
        n_historicos=int((sub["periodo"] == "histórico").sum()),
        dens_100mil_km2=round(len(sub) / u["area_km2"] * 1e5, 2),
        dens_rasos_100mil_km2=round(len(rasos) / u["area_km2"] * 1e5, 2),
        mag_max=float(top["mag"].iloc[0]) if len(top) else np.nan,
        data_mag_max=top["data"].iloc[0] if len(top) else "",
        local_mag_max=top["localidade"].iloc[0] if len(top) else ""))
uf_tab = pd.DataFrame(linhas).sort_values("n_sismos", ascending=False).reset_index(drop=True)

# ---------------------------------------------------------------- 7. Exportação
COLS = ["id", "fonte", "data", "hora", "fuso", "ano", "lat", "lon", "prof_km", "classe_prof",
        "classe_prof_mapa", "mag", "tipo_mag", "classe_mag", "periodo", "categoria", "erro_km", "situacao", "uf",
        "uf_mais_proxima", "dist_costa_km", "localidade", "obs"]


def para_geojson(df, cols, caminho):
    feats = []
    for r in df[cols].itertuples(index=False):
        props = {}
        for k, v in zip(cols, r):
            if isinstance(v, (float, np.floating)):
                props[k] = None if np.isnan(v) else round(float(v), 4)
            elif isinstance(v, (np.integer,)):
                props[k] = int(v)
            elif v is pd.NA:
                props[k] = None
            else:
                props[k] = v
        feats.append({"type": "Feature", "properties": props,
                      "geometry": {"type": "Point", "coordinates": [props["lon"], props["lat"]]}})
    fc = {"type": "FeatureCollection",
          "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
          "features": feats}
    with open(caminho, "w", encoding="utf-8") as fh:
        json.dump(fc, fh, ensure_ascii=False)


para_geojson(mapa, COLS, os.path.join(TRATADOS, "sismos_brasil_M2.5_1720-2026.geojson"))
mapa[COLS].to_csv(os.path.join(TRATADOS, "sismos_brasil_M2.5_1720-2026.csv"), index=False)
brasil[COLS].to_csv(os.path.join(TRATADOS, "sismos_brasil_todos_1720-2026.csv"), index=False)
ccols = ["id", "fonte", "data", "ano", "lat", "lon", "prof_km", "classe_prof", "mag", "tipo_mag",
         "situacao", "pais", "localidade"]
para_geojson(contexto, ccols, os.path.join(TRATADOS, "sismos_contexto_usgs_M5_1973-2026.geojson"))
uf_tab.to_csv(os.path.join(TRATADOS, "uf_sismicidade.csv"), index=False)

# UFs como polígonos com os atributos agregados
feats = []
for u in ufs:
    r = uf_tab[uf_tab["sigla"] == u["sigla"]].iloc[0].to_dict()
    r = {k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in r.items()}
    geom = {"type": "MultiPolygon", "coordinates": [[a.round(5).tolist() for a in p] for p in u["polys"]]}
    feats.append({"type": "Feature", "properties": r, "geometry": geom})
with open(os.path.join(TRATADOS, "uf_sismicidade.geojson"), "w", encoding="utf-8") as fh:
    json.dump({"type": "FeatureCollection", "features": feats}, fh, ensure_ascii=False)

# Limites de placas recortados para a extensão do mapa
pb = gu.ler_geojson(os.path.join(BRUTOS, "PB2002_boundaries.json"))
pb_feats = []
for ft in pb["features"]:
    for ln in gu.linhas(ft["geometry"]):
        ok = ((ln[:, 0] > EXTENSAO["lon_min"] - 5) & (ln[:, 0] < EXTENSAO["lon_max"] + 5) &
              (ln[:, 1] > EXTENSAO["lat_min"] - 5) & (ln[:, 1] < EXTENSAO["lat_max"] + 5))
        if ok.any():
            pb_feats.append({"type": "Feature", "properties": ft["properties"],
                             "geometry": {"type": "LineString", "coordinates": ln.tolist()}})
with open(os.path.join(TRATADOS, "limites_placas_PB2002_recorte.geojson"), "w", encoding="utf-8") as fh:
    json.dump({"type": "FeatureCollection", "features": pb_feats}, fh, ensure_ascii=False)

# ---------------------------------------------------------------- 8. Resumo
def contagem(serie):
    return {str(k): int(v) for k, v in serie.value_counts().items()}


terra = mapa[mapa["situacao"] == "terra (UF)"]
reg = terra.merge(uf_tab[["sigla", "regiao"]], left_on="uf", right_on="sigla")
resumo = dict(
    registros_brutos=dict(sisbra_clean=n_sisbra_bruto, usp_fdsn=n_fdsn_bruto, usgs=n_usgs_bruto),
    sem_coordenadas=int(n_sem_coord),
    situacao_todos=contagem(todos["situacao"]),
    brasil_total=len(brasil),
    brasil_sem_magnitude=int(brasil["mag"].isna().sum()),
    brasil_abaixo_limiar=int((brasil["mag"] < MAG_MIN).sum()),
    mapa_total=len(mapa),
    mapa_por_fonte=contagem(mapa["fonte"]),
    mapa_por_periodo=contagem(mapa["periodo"]),
    mapa_por_situacao=contagem(mapa["situacao"]),
    mapa_por_classe_mag=contagem(mapa["classe_mag"]),
    mapa_por_classe_prof=contagem(mapa["classe_prof"]),
    mapa_por_classe_prof_mapa=contagem(mapa["classe_prof_mapa"]),
    prof_conhecida_leste_68=dict(
        n=int(((mapa["lon"] >= LON_LIMITE_OESTE) & mapa["prof_km"].notna()).sum()),
        mediana_km=float(mapa.loc[(mapa["lon"] >= LON_LIMITE_OESTE), "prof_km"].median()),
        p90_km=float(mapa.loc[(mapa["lon"] >= LON_LIMITE_OESTE), "prof_km"].quantile(0.9)),
        max_km=float(mapa.loc[(mapa["lon"] >= LON_LIMITE_OESTE), "prof_km"].max())),
    mapa_ano_min=int(mapa["ano"].min()), mapa_ano_max=int(mapa["ano"].max()),
    terra_por_regiao=contagem(reg["regiao"]),
    contexto_total=len(contexto),
    contexto_por_classe_prof=contagem(contexto["classe_prof"]),
    maiores=mapa.sort_values("mag", ascending=False).head(15)[
        ["data", "mag", "prof_km", "uf", "situacao", "localidade", "fonte"]].to_dict("records"),
)
with open(os.path.join(TRATADOS, "resumo.json"), "w", encoding="utf-8") as fh:
    json.dump(resumo, fh, ensure_ascii=False, indent=1, default=lambda o: None if pd.isna(o) else str(o))

print(json.dumps({k: v for k, v in resumo.items() if k != "maiores"}, ensure_ascii=False, indent=1))
print(uf_tab.to_string())
