"""
02 - Mapa temático: "O Brasil treme?" (A4 paisagem).

Lê os dados tratados (dados/tratados) e desenha, em Policônica SIRGAS 2000 (EPSG:5880):
  - epicentros no Brasil (cor = profundidade do foco; tamanho = magnitude);
  - sismos M >= 5 fora do Brasil (USGS), em cinza, como contexto;
  - limites de placas (Bird, 2003), com a fossa de subducção dentada;
  - coroplético com a densidade de sismos rasos por UF (unidades espaciais de referência);
  - perfil de profundidade A–A' (6,5°–11,5° S): a placa de Nazca sob o Acre.
Saídas: saida/mapa_sismos_brasil.pdf (vetorial) e .png (pré-visualização).
"""
import json
import os
import sys
import textwrap
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import PathPatch, Polygon as MplPolygon, Rectangle  # noqa: E402
from matplotlib.path import Path  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
import matplotlib.patheffects as pe  # noqa: E402

sys.path.insert(0, os.path.dirname(__file__))
import geo_utils as gu  # noqa: E402

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BRUTOS = os.path.join(RAIZ, "dados", "brutos")
TRAT = os.path.join(RAIZ, "dados", "tratados")
SAIDA = os.path.join(RAIZ, "saida")
os.makedirs(SAIDA, exist_ok=True)

# ------------------------------------------------------------------ estilo
from matplotlib import font_manager  # noqa: E402
_pasta_fontes = os.path.join(RAIZ, "fontes")
if os.path.isdir(_pasta_fontes):
    for _f in sorted(os.listdir(_pasta_fontes)):
        if _f.lower().endswith(".ttf"):
            font_manager.fontManager.addfont(os.path.join(_pasta_fontes, _f))
plt.rcParams.update({
    "font.family": "Fira Sans", "font.size": 7, "pdf.fonttype": 42, "svg.fonttype": "none",
    "axes.linewidth": 0.5, "text.color": "#191919",
})
TINTA = "#191919"
TINTA2 = "#5f5b54"
OCEANO = "#e6edf1"
TERRA_VIZ = "#e4e1da"
TERRA_BR = "#fbfaf7"
LIM_UF = "#cdc7bc"
LIM_BR = "#8a8478"
GRAT = "#b9b3a7"
PLACA = "#4a463f"
# rampa ordinal (um matiz, claro -> escuro), validada com validate_palette.js --ordinal
COR_PROF = {"rasa": "#f68a4f", "intermediária": "#ca4b20", "profunda": "#7b2719"}
# contexto: cinzas quentes (mais escuro = mais profundo)
CINZA_PROF = {"rasa": "#c9c4ba", "intermediária": "#9b958a", "profunda": "#5e5950"}
# coroplético: rampa sequencial azul (palette.md, passos 150/250/400/550/700)
AZUIS = ["#b6d5f8", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
TAM_MAG = {"2,5–2,9": 4.5, "3,0–3,9": 11, "4,0–4,9": 28, "5,0–5,9": 64, "≥ 6,0": 135}
HALO = [pe.withStroke(linewidth=2.2, foreground="white", alpha=0.85)]
HALO_OCEANO = [pe.withStroke(linewidth=2.0, foreground=OCEANO, alpha=0.9)]
PLACAS_PRINCIPAIS = {"NZ", "SA", "CA", "CO", "PA", "AF", "AN", "NA"}

W_MM, H_MM = 297.0, 210.0


def fx(mm):
    return mm / W_MM


def fy(mm):
    return mm / H_MM


def br(n, casas=0):
    """Número no padrão brasileiro."""
    s = f"{n:,.{casas}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def proj(lon, lat):
    return gu.policonica(np.asarray(lon, float), np.asarray(lat, float))


def grupo_prof(c):
    c = str(c)
    if c.startswith("rasa"):
        return "rasa"
    if c.startswith("intermedi"):
        return "intermediária"
    if c.startswith("profunda"):
        return "profunda"
    return "não informada"


def anel_orientado(xy, ccw=True):
    a = 0.5 * (np.dot(xy[:, 0], np.roll(xy[:, 1], -1)) - np.dot(xy[:, 1], np.roll(xy[:, 0], -1)))
    return xy if (a > 0) == ccw else xy[::-1]


def path_poligonos(polys, bbox=None):
    """Polígonos (lon/lat) -> Path projetado (anéis externos CCW, furos CW)."""
    verts, codes = [], []
    for p in polys:
        ext = p[0]
        if bbox is not None:
            lo0, lo1, la0, la1 = bbox
            if ext[:, 0].max() < lo0 or ext[:, 0].min() > lo1 or ext[:, 1].max() < la0 or ext[:, 1].min() > la1:
                continue
        for k, anel in enumerate(p):
            x, y = proj(anel[:, 0], anel[:, 1])
            xy = anel_orientado(np.column_stack([x, y]), ccw=(k == 0))
            verts.extend(xy.tolist())
            verts.append(xy[0].tolist())
            codes.extend([Path.MOVETO] + [Path.LINETO] * (len(xy) - 1) + [Path.CLOSEPOLY])
    if not verts:
        return None
    return Path(np.asarray(verts), codes)


# ------------------------------------------------------------------ dados
sis = pd.read_csv(os.path.join(TRAT, "sismos_brasil_M2.5_1720-2026.csv"))
sis["grupo"] = sis["classe_prof_mapa"].map(grupo_prof)
ctx = pd.DataFrame([f["properties"] for f in
                    gu.ler_geojson(os.path.join(TRAT, "sismos_contexto_usgs_M5_1973-2026.geojson"))["features"]])
ctx["grupo"] = ctx["classe_prof"].map(grupo_prof)
uf_geo = gu.ler_geojson(os.path.join(TRAT, "uf_sismicidade.geojson"))
paises = gu.ler_geojson(os.path.join(BRUTOS, "ne_50m_admin_0_countries.geojson"))
placas = gu.ler_geojson(os.path.join(TRAT, "limites_placas_PB2002_recorte.geojson"))
resumo = json.load(open(os.path.join(TRAT, "resumo.json"), encoding="utf-8"))
cp = resumo["mapa_por_classe_prof_mapa"]
cm = resumo["mapa_por_classe_mag"]

# ------------------------------------------------------------------ figura e mapa principal
fig = plt.figure(figsize=(W_MM / 25.4, H_MM / 25.4))
MX, MY, MW, MH = 8.0, 8.0, 205.0, 170.0
ax = fig.add_axes([fx(MX), fy(MY), fx(MW), fy(MH)])
ax.set_facecolor(OCEANO)
ax.set_xticks([])
ax.set_yticks([])
for s in ax.spines.values():
    s.set_edgecolor("#8f897d")
    s.set_linewidth(0.6)

# extensão: do Pacífico (fossa do Peru) até o Atlântico a leste de Fernando de Noronha
x_w, _ = proj(-81.9, -8.0)
x_e, _ = proj(-30.6, -8.0)
_, y_n = proj(-54.0, 7.3)
x_w, x_e, y_n = (float(np.ravel(v)[0]) for v in (x_w, x_e, y_n))
largura = x_e - x_w
altura = largura * MH / MW
y_s = y_n - altura
ax.set_xlim(x_w, x_e)
ax.set_ylim(y_s, y_n)
M_POR_MM = largura / MW          # metros (no mapa) por mm (no papel)
escala_nominal = M_POR_MM * 1000  # 1 : N

BBOX_LL = (-100, -10, -60, 20)
for ft in paises["features"]:
    p = path_poligonos(gu.poligonos(ft["geometry"]), BBOX_LL)
    if p is not None:
        ax.add_patch(PathPatch(p, facecolor=TERRA_VIZ, edgecolor="#ffffff", lw=0.45, zorder=1))

grat_lons = np.arange(-80, -29, 10)
grat_lats = np.arange(-30, 6, 10)


def graticulado(cor, lw, alpha, z, dashes=None):
    for lo in grat_lons:
        la = np.linspace(-60, 20, 200)
        x, y = proj(np.full_like(la, lo), la)
        ax.plot(x, y, color=cor, lw=lw, alpha=alpha, zorder=z, linestyle=(0, dashes) if dashes else "-")
    for la0 in grat_lats:
        lo = np.linspace(-100, -10, 300)
        x, y = proj(lo, np.full_like(lo, la0))
        ax.plot(x, y, color=cor, lw=lw, alpha=alpha, zorder=z, linestyle=(0, dashes) if dashes else "-")


graticulado("white", 0.5, 1.0, 1.5)

uf_patches = {}
for ft in uf_geo["features"]:
    p = path_poligonos(gu.poligonos(ft["geometry"]))
    uf_patches[ft["properties"]["sigla"]] = (p, ft["properties"], ft)
    ax.add_patch(PathPatch(p, facecolor=TERRA_BR, edgecolor=LIM_UF, lw=0.35, zorder=2))

# contorno nacional = arestas que pertencem a uma só UF
cont = {}
for ft in uf_geo["features"]:
    for p in gu.poligonos(ft["geometry"]):
        for anel in p:
            r = np.round(anel, 5)
            for a, b in zip(r[:-1], r[1:]):
                k = (tuple(a), tuple(b)) if tuple(a) < tuple(b) else (tuple(b), tuple(a))
                cont[k] = cont.get(k, 0) + 1
segs = []
for (a, b), n in cont.items():
    if n == 1:
        xa, ya = proj([a[0], b[0]], [a[1], b[1]])
        segs.append([(xa[0], ya[0]), (xa[1], ya[1])])
ax.add_collection(LineCollection(segs, colors=LIM_BR, linewidths=0.7, zorder=2.5, capstyle="round"))
graticulado(GRAT, 0.25, 0.6, 2.6, dashes=(2, 2))


def cruzamento(xs, ys, alvo, eixo):
    v = xs if eixo == "x" else ys
    for i in range(len(v) - 1):
        if (v[i] - alvo) * (v[i + 1] - alvo) <= 0 and v[i] != v[i + 1]:
            t = (alvo - v[i]) / (v[i + 1] - v[i])
            return (xs[i] + t * (xs[i + 1] - xs[i]), ys[i] + t * (ys[i + 1] - ys[i]))
    return None


for lo in grat_lons:
    la = np.linspace(-60, 20, 2000)
    x, y = proj(np.full_like(la, lo), la)
    for alvo, va, dy in ((y_s, "top", -0.6), (y_n, "bottom", 0.6)):
        c = cruzamento(x, y, alvo, "y")
        if c and x_w < c[0] < x_e:
            ax.annotate(f"{abs(lo)}° O", (c[0], alvo), xytext=(0, dy * 2.835), textcoords="offset points",
                        ha="center", va=va, fontsize=5.5, color=TINTA2, annotation_clip=False)
for la0 in grat_lats:
    lo = np.linspace(-100, -10, 3000)
    x, y = proj(lo, np.full_like(lo, la0))
    for alvo, ha, dx in ((x_w, "right", -0.6), (x_e, "left", 0.6)):
        c = cruzamento(x, y, alvo, "x")
        if c and y_s < c[1] < y_n:
            rot_ = "0°" if la0 == 0 else f"{abs(la0)}° S"
            ax.annotate(rot_, (alvo, c[1]), xytext=(dx * 2.835, 0), textcoords="offset points",
                        ha=ha, va="center", fontsize=5.5, color=TINTA2, rotation=90, annotation_clip=False)

# limites de placas (só placas principais + fossas)
for ft in placas["features"]:
    pr = ft["properties"]
    sub = pr.get("Type") == "subduction"
    if not sub and not {pr["PlateA"], pr["PlateB"]} <= PLACAS_PRINCIPAIS:
        continue
    ln = np.asarray(ft["geometry"]["coordinates"])
    x, y = proj(ln[:, 0], ln[:, 1])
    ax.plot(x, y, color=PLACA if sub else "#8a8478", lw=0.9 if sub else 0.6, zorder=3,
            solid_capstyle="round", linestyle="-" if sub else (0, (4, 2)))
    if sub:
        # dentes do lado da placa cavalgante (a leste, na margem andina)
        d = np.hypot(np.diff(x), np.diff(y))
        s = np.concatenate([[0], np.cumsum(d)])
        passo, larg, alt = 210e3, 70e3, 75e3
        for sv in np.arange(passo / 2, s[-1], passo):
            i = min(max(np.searchsorted(s, sv) - 1, 0), len(d) - 1)
            t = (sv - s[i]) / d[i] if d[i] else 0
            px, py = x[i] + t * (x[i + 1] - x[i]), y[i] + t * (y[i + 1] - y[i])
            tx, ty = (x[i + 1] - x[i]) / d[i], (y[i + 1] - y[i]) / d[i]
            nx, ny = ty, -tx
            if nx < 0:
                nx, ny = -nx, -ny
            tri = [(px - tx * larg / 2, py - ty * larg / 2), (px + tx * larg / 2, py + ty * larg / 2),
                   (px + nx * alt, py + ny * alt)]
            ax.add_patch(MplPolygon(tri, closed=True, facecolor=PLACA, edgecolor="none", zorder=3))

# faixa do perfil A–A'
LAT0, LAT1, LON0, LON1 = -11.5, -6.5, -81.5, -66.5
lo_b = np.concatenate([np.linspace(LON0, LON1, 60), np.full(20, LON1), np.linspace(LON1, LON0, 60), np.full(20, LON0)])
la_b = np.concatenate([np.full(60, LAT0), np.linspace(LAT0, LAT1, 20), np.full(60, LAT1), np.linspace(LAT1, LAT0, 20)])
xb, yb = proj(lo_b, la_b)
ax.plot(xb, yb, color="#3d3a35", lw=0.55, linestyle=(0, (3, 1.6)), zorder=6.5)
for lon_, txt in ((LON0, "A"), (LON1, "A’")):
    xa_, ya_ = proj([lon_], [(LAT0 + LAT1) / 2])
    ax.text(float(xa_[0]) + 1.2 * M_POR_MM, float(ya_[0]), txt, ha="left", va="center", fontsize=6.5,
            fontweight="semibold", color="#3d3a35", zorder=7, path_effects=HALO)

# sismos de contexto (USGS, fora do Brasil)
cx, cy = proj(ctx["lon"], ctx["lat"])
tam_ctx = np.where(ctx["mag"] >= 7, 14, np.where(ctx["mag"] >= 6, 5.5, 2.2))
ax.scatter(cx, cy, s=tam_ctx, c=[CINZA_PROF.get(g, "#bbbbbb") for g in ctx["grupo"]],
           linewidths=0, alpha=0.75, zorder=4)

# sismos no Brasil: maiores primeiro (os menores ficam visíveis por cima)
sis = sis.sort_values("mag", ascending=False)
bx, by = proj(sis["lon"], sis["lat"])
tam = sis["classe_mag"].map(TAM_MAG).values
cheio = (sis["grupo"] != "não informada").values
ax.scatter(bx[cheio], by[cheio], s=tam[cheio], c=[COR_PROF[g] for g in sis.loc[cheio, "grupo"]],
           edgecolors="white", linewidths=0.35, alpha=0.95, zorder=5)
ax.scatter(bx[~cheio], by[~cheio], s=tam[~cheio], facecolors="none", edgecolors=COR_PROF["intermediária"],
           linewidths=0.6, zorder=5)


# ------------------------------------------------------------------ rótulos geográficos
def rot(lon, lat, txt, **kw):
    x, y = proj([lon], [lat])
    base = dict(ha="center", va="center", fontsize=5.6, color="#8a8478", zorder=6)
    base.update(kw)
    return ax.text(float(x[0]), float(y[0]), txt, **base)


HALO_VIZ = [pe.withStroke(linewidth=1.6, foreground=TERRA_VIZ)]
for lon, lat, nome in [(-75.6, -12.9, "PERU"), (-64.4, -17.6, "BOLÍVIA"), (-58.4, -23.3, "PARAGUAI"),
                       (-64.5, -32.0, "ARGENTINA"), (-70.2, -27.5, "CHILE"), (-73.0, 3.4, "COLÔMBIA"),
                       (-65.8, 6.3, "VENEZUELA"), (-78.7, -1.4, "EQUADOR"), (-55.9, -32.6, "URUGUAI")]:
    rot(lon, lat, nome, path_effects=HALO_VIZ)
rot(-58.95, 4.9, "GUIANA", fontsize=4.6, path_effects=HALO_VIZ)
rot(-55.9, 3.95, "SURINAME", fontsize=4.6, path_effects=HALO_VIZ)
rot(-53.05, 3.3, "GUIANA\nFRANCESA", fontsize=4.3, linespacing=0.9, path_effects=HALO_VIZ)
rot(-33.6, -14.2, "OCEANO\nATLÂNTICO", fontsize=6.6, color="#7f9aad", style="italic", linespacing=1.1)
rot(-79.6, -24.0, "OCEANO\nPACÍFICO", fontsize=6.6, color="#7f9aad", style="italic", linespacing=1.1)
rot(-80.6, -15.6, "Placa de\nNazca", fontsize=6.2, color=TINTA2, style="italic", linespacing=1.0)
rot(-45.5, -4.0, "Placa Sul-Americana", fontsize=6.6, color="#a39d91", style="italic")
rot(-74.35, -18.2, "Fossa Peru–Chile", fontsize=5.6, color=PLACA, style="italic", rotation=59,
    path_effects=HALO_OCEANO)

# siglas das UFs (centroide do maior polígono, com ajustes manuais em graus)
AJUSTE = {"PE": (1.2, -0.45), "AL": (0.55, -0.3), "SE": (0.35, -0.2), "PB": (0.9, 0.05), "RN": (0.4, 0.35),
          "ES": (0.15, 0), "RJ": (0.6, -0.35), "SC": (0.3, 0), "DF": (0.0, 0.42), "GO": (-0.5, -0.6),
          "MA": (0.3, -0.6), "PI": (0.2, -0.3), "MG": (0.6, 0.2), "PA": (0.0, -0.6), "AM": (0.6, -0.4)}
for sig, (p, props, ft) in uf_patches.items():
    polys = gu.poligonos(ft["geometry"])
    maior = max(polys, key=lambda q: gu.area_km2([q]))[0]
    lo, la = maior[:, 0], maior[:, 1]
    a = lo * np.roll(la, -1) - np.roll(lo, -1) * la
    cxl = ((lo + np.roll(lo, -1)) * a).sum() / (3 * a.sum())
    cyl = ((la + np.roll(la, -1)) * a).sum() / (3 * a.sum())
    dx, dy = AJUSTE.get(sig, (0, 0))
    rot(cxl + dx, cyl + dy, sig, fontsize=5.3, color="#a39d91", fontweight="medium",
        path_effects=[pe.withStroke(linewidth=1.5, foreground=TERRA_BR)], zorder=4.5)

# ------------------------------------------------------------------ destaques
DESTAQUES = [
    # data, chave da localidade, texto, deslocamento do texto (mm), alinhamento
    ("1955-01-31", "TOMBADOR", "Serra do Tombador (MT), 1955\nM 6,3 — o maior sismo raso\nem terra do catálogo",
     (-15, -13), "right"),
    ("1955-03-01", "VITORIA", "Litoral do ES, 1955\nM 6,1 (no mar)", (5, 8.5), "left"),
    ("1980-11-20", "PACAJUS", "Pacajus (CE), 1980 · M 5,2", (-2.5, 10.5), "right"),
    ("1986-11-30", "Joao Camara", "João Câmara (RN)\n1986 · M 5,1", (5.5, 12.5), "center"),
    ("2007-12-09", "Itacarambi", "Itacarambi (MG), 2007 · M 4,8\n1ª morte causada por sismo\nno Brasil",
     (9, 4.5), "left"),
    ("2024-01-20", "Western Brazil", "Divisa AC/AM, 20/01/2024\nM 6,6 a 661 km de profundidade —\n"
     "a maior magnitude no território", (13, 14), "left"),
    ("1983-08-05", "CODAJAS", "Codajás (AM), 1983 · M 5,5", (2, 8.5), "left"),
]
for data, chave, texto, (dxmm, dymm), ha in DESTAQUES:
    r = sis[(sis["data"] == data) & sis["localidade"].str.contains(chave, case=False, na=False)]
    if r.empty:
        raise SystemExit(f"destaque não encontrado: {data} {chave}")
    r = r.sort_values("mag", ascending=False).iloc[0]
    x0, y0 = proj([r["lon"]], [r["lat"]])
    ax.annotate(texto, (float(x0[0]), float(y0[0])), xytext=(dxmm * 2.835, dymm * 2.835),
                textcoords="offset points", fontsize=5.4, color=TINTA, ha=ha, va="center", linespacing=1.05,
                path_effects=HALO, zorder=8,
                arrowprops=dict(arrowstyle="-", color="#3d3a35", lw=0.45, shrinkA=0, shrinkB=2.2))

# ------------------------------------------------------------------ escala e norte
sb_x0 = x_w + 6.0 * M_POR_MM
sb_y0 = y_s + 6.0 * M_POR_MM
seg = 250e3
for i in range(4):
    ax.add_patch(Rectangle((sb_x0 + i * seg, sb_y0), seg, 0.9 * M_POR_MM,
                           facecolor=TINTA if i % 2 == 0 else "white", edgecolor=TINTA, lw=0.4, zorder=9))
for i, lab in enumerate(["0", "250", "500", "750", "1.000 km"]):
    ax.text(sb_x0 + i * seg, sb_y0 + 2.0 * M_POR_MM, lab, fontsize=5, ha="center" if i < 4 else "left",
            va="bottom", color=TINTA, zorder=9, path_effects=HALO_OCEANO)
ax.text(sb_x0, sb_y0 - 1.6 * M_POR_MM, f"Escala 1:{br(round(escala_nominal, -5))} · exata ao longo dos paralelos",
        fontsize=4.6, color=TINTA2, va="top", zorder=9, path_effects=HALO_OCEANO)
nx0, ny0 = x_w + 10.0 * M_POR_MM, y_s + 15.0 * M_POR_MM
for lado, cor in ((-1, TINTA), (1, "white")):
    ax.add_patch(MplPolygon([(nx0, ny0 + 9 * M_POR_MM), (nx0 + lado * 2.2 * M_POR_MM, ny0),
                             (nx0, ny0 + 2.2 * M_POR_MM)], closed=True, facecolor=cor, edgecolor=TINTA,
                            lw=0.4, zorder=9))
ax.text(nx0, ny0 + 10 * M_POR_MM, "N", ha="center", va="bottom", fontsize=7, fontweight="semibold", zorder=9)

# ------------------------------------------------------------------ título
fig.text(fx(MX), fy(H_MM - 9.0), "O Brasil treme?", fontsize=19, fontweight="bold", va="baseline")
fig.text(fx(MX + 52.0), fy(H_MM - 9.0),
         "Sismos registrados no território brasileiro e na faixa marítima de até 370 km da costa, 1724–2026",
         fontsize=10.5, fontweight="medium", va="baseline", color="#3a3732")
fig.text(fx(MX), fy(H_MM - 16.4),
         f"{br(resumo['mapa_total'])} epicentros com magnitude ≥ 2,5 (cor = profundidade do foco; tamanho = "
         "magnitude). Em cinza, os sismos M ≥ 5 fora do Brasil (1973–2026) desenham o limite entre as placas "
         "de Nazca e Sul-Americana, nos Andes.", fontsize=7.4, color=TINTA2, va="baseline")
fig.text(fx(MX), fy(H_MM - 22.0),
         "Quase toda a sismicidade brasileira é rasa e de magnitude moderada, no interior da placa. Os grandes "
         "sismos sob o Acre são profundos: ocorrem na placa de Nazca, que mergulha sob o continente.",
         fontsize=7.4, color=TINTA2, va="baseline")

# ------------------------------------------------------------------ coluna da direita
CX0 = MX + MW + 6.0
CW = W_MM - CX0 - 7.0
leg = fig.add_axes([fx(CX0), fy(MY), fx(CW), fy(MH)])
leg.set_xlim(0, CW)
leg.set_ylim(0, MH)
leg.axis("off")


def titulo(y, txt, sub=None):
    leg.text(0, y, txt, fontsize=6.6, fontweight="semibold", va="top", color=TINTA)
    if sub:
        leg.text(0, y - 3.2, sub, fontsize=5.0, va="top", color=TINTA2)


# 1) profundidade
y = MH
titulo(y, "Profundidade do foco (cor)")
itens = [("rasa", "Rasa (< 70 km)¹", cp.get("rasa (< 70 km)", 0) + cp.get("rasa presumida", 0)),
         ("intermediária", "Intermediária (70–300 km)", cp.get("intermediária (70–300 km)", 0)),
         ("profunda", "Profunda (≥ 300 km)", cp.get("profunda (≥ 300 km)", 0)),
         ("nao", "Não informada (oeste de 68° O)", cp.get("não informada", 0))]
for i, (g, lab, n) in enumerate(itens):
    yy = y - 5.6 - i * 3.9
    if g == "nao":
        leg.scatter([2.0], [yy], s=26, facecolors="none", edgecolors=COR_PROF["intermediária"], linewidths=0.6)
    else:
        leg.scatter([2.0], [yy], s=26, c=COR_PROF[g], edgecolors="white", linewidths=0.35)
    leg.text(5.0, yy, lab, fontsize=5.9, va="center")
    leg.text(CW - 0.5, yy, br(n), fontsize=5.6, va="center", ha="right", color=TINTA2)
leg.text(CW - 0.5, y - 0.3, "sismos", fontsize=4.8, va="top", ha="right", color=TINTA2)

# 2) magnitude
y = 148.0
titulo(y, "Magnitude mb/mR (tamanho)")
xs = [2.5, 13.5, 25.5, 39.0, 55.0]
for (lab, sz), xx in zip(TAM_MAG.items(), xs):
    leg.scatter([xx], [y - 8.0], s=sz, c="#ece8e0", edgecolors="#6f6a61", linewidths=0.4)
    leg.text(xx, y - 13.6, lab, fontsize=5.2, ha="center", va="center")
    leg.text(xx, y - 16.4, br(cm.get(lab, 0)), fontsize=4.8, ha="center", va="center", color=TINTA2)

# 3) contexto e placas
y = 128.0
titulo(y, "Contexto")
for i, g in enumerate(["rasa", "intermediária", "profunda"]):
    leg.scatter([1.0 + i * 2.1], [y - 6.0], s=9, c=CINZA_PROF[g], linewidths=0)
leg.text(8.4, y - 6.0, "Sismos M ≥ 5 fora do Brasil, 1973–2026 (USGS);\nmais escuro = mais profundo",
         fontsize=5.5, va="center", linespacing=1.1)
yy = y - 11.6
leg.plot([0.3, 6.8], [yy, yy], color=PLACA, lw=0.9)
for xx in (1.6, 4.8):
    leg.add_patch(MplPolygon([(xx - 0.75, yy), (xx + 0.75, yy), (xx, yy + 1.2)], closed=True,
                             facecolor=PLACA, edgecolor="none"))
leg.text(8.4, yy, "Fossa de subducção (dentes na placa de cima)", fontsize=5.5, va="center")
yy -= 3.7
leg.plot([0.3, 6.8], [yy, yy], color="#8a8478", lw=0.6, linestyle=(0, (4, 2)))
leg.text(8.4, yy, "Outros limites de placas (Bird, 2003)", fontsize=5.5, va="center")
yy -= 3.7
leg.add_patch(Rectangle((0.3, yy - 1.0), 6.5, 2.0, facecolor="none", edgecolor="#3d3a35", lw=0.55,
                        linestyle=(0, (3, 1.6))))
leg.text(8.4, yy, "Faixa do perfil A–A’ (abaixo)", fontsize=5.5, va="center")

# 4) coroplético por UF
y = 104.0
titulo(y, "Sismos rasos por 100 mil km², por UF",
       "M ≥ 2,5 em terra, 1724–2026 · quebras manuais (≈ log)")
LIMITES = [0, 10, 25, 50, 100, 1e9]
ROT_CLS = ["< 10", "10 – 25", "25 – 50", "50 – 100", "≥ 100"]
dens = {props["sigla"]: props["dens_rasos_100mil_km2"] for (_, props, _) in uf_patches.values()}
classe_uf = {s: int(np.searchsorted(LIMITES, v, side="right") - 1) for s, v in dens.items()}
mini = fig.add_axes([fx(CX0), fy(MY + 66.5), fx(38.0), fy(31.0)])
mini.axis("off")
xs_all, ys_all = [], []
for sig, (p, props, _) in uf_patches.items():
    mini.add_patch(PathPatch(p, facecolor=AZUIS[classe_uf[sig]], edgecolor="white", lw=0.3))
    xs_all.append(p.vertices[:, 0])
    ys_all.append(p.vertices[:, 1])
xa = np.concatenate(xs_all)
ya = np.concatenate(ys_all)
mini.set_xlim(xa.min(), xa.max())
mini.set_ylim(ya.min(), ya.max())
mini.set_aspect("equal", adjustable="datalim")
for sig, (lon_t, lat_t) in [("CE", (-44.8, 2.4)), ("RN", (-34.6, 2.4))]:
    p = uf_patches[sig][0]
    c = p.vertices.mean(axis=0)
    tx, ty = proj([lon_t], [lat_t])
    mini.annotate(f"{sig} {br(dens[sig])}", (c[0], c[1]), xytext=(float(tx[0]), float(ty[0])), fontsize=4.7,
                  color=TINTA, ha="center", va="bottom",
                  arrowprops=dict(arrowstyle="-", lw=0.35, color="#3d3a35", shrinkA=0, shrinkB=0))
n_cls = pd.Series(list(classe_uf.values())).value_counts().to_dict()
lx0, ly0 = 44.0, 93.0
leg.text(lx0 + 21.0, ly0 + 3.6, "UFs", fontsize=4.8, ha="right", color=TINTA2, va="center")
for i, k in enumerate(range(4, -1, -1)):
    yy = ly0 - i * 4.4
    leg.add_patch(Rectangle((lx0, yy - 1.5), 3.6, 3.0, facecolor=AZUIS[k], edgecolor="white", lw=0.3))
    leg.text(lx0 + 4.6, yy, ROT_CLS[k], fontsize=5.3, va="center")
    leg.text(lx0 + 21.0, yy, str(n_cls.get(k, 0)), fontsize=5.0, va="center", ha="right", color=TINTA2)
leg.text(lx0, ly0 - 4 * 4.4 - 4.2, "Maiores: RN e CE.\nMenores: PI, AP, AM e AC\n(só sismos rasos).",
         fontsize=4.8, color=TINTA2, va="top", linespacing=1.15)

# 5) perfil A–A'
y = 62.0
titulo(y, "Perfil A–A’: a placa de Nazca sob o Acre",
       "Focos entre 6,5° S e 11,5° S, por longitude e profundidade")
perf = fig.add_axes([fx(CX0 + 7.5), fy(MY + 26.0), fx(CW - 8.0), fy(28.0)])
pc = ctx[(ctx["lat"] >= LAT0) & (ctx["lat"] <= LAT1) & (ctx["lon"] > LON0) & (ctx["lon"] < LON1)]
pb_ = sis[(sis["lat"] >= LAT0) & (sis["lat"] <= LAT1) & (sis["lon"] < LON1) & sis["prof_km"].notna()]
perf.scatter(pc["lon"], pc["prof_km"], s=4, c=[CINZA_PROF.get(g, "#bbb") for g in pc["grupo"]], linewidths=0,
             alpha=0.9, zorder=2)
perf.scatter(pb_["lon"], pb_["prof_km"], s=pb_["classe_mag"].map(TAM_MAG) * 0.55,
             c=[COR_PROF.get(g, "#999") for g in pb_["grupo"]], edgecolors="white", linewidths=0.3, zorder=3)
perf.set_xlim(LON0, LON1)
perf.set_ylim(700, -40)
perf.set_facecolor("white")
for s_ in ("top", "right"):
    perf.spines[s_].set_visible(False)
for s_ in ("left", "bottom"):
    perf.spines[s_].set_color("#c2c2c2")
    perf.spines[s_].set_linewidth(0.5)
perf.tick_params(labelsize=5, length=2, width=0.4, colors=TINTA2, pad=1.2)
perf.set_yticks([0, 200, 400, 600])
perf.set_xticks([-80, -76, -72, -68])
perf.set_xticklabels(["80° O", "76° O", "72° O", "68° O"])
perf.set_ylabel("Profundidade (km)", fontsize=5.2, color=TINTA2, labelpad=1.5)
perf.grid(axis="y", color="#e7e7e7", lw=0.4)
perf.set_axisbelow(True)
lons_t = np.arange(-76, -66, 0.02)
pa_br = [q for f in uf_geo["features"] for q in gu.poligonos(f["geometry"])]
dentro = gu.pontos_no_poligono(lons_t, np.full_like(lons_t, -9.0), pa_br)
lon_fronteira = float(lons_t[np.argmax(dentro)])
perf.axvline(lon_fronteira, color="#8a8478", lw=0.5, linestyle=(0, (3, 2)), zorder=1)
perf.text(lon_fronteira + 0.35, 335, "Brasil →", fontsize=5, va="center", color=TINTA2)
perf.text(lon_fronteira - 0.35, 335, "← Peru", fontsize=5, va="center", ha="right", color=TINTA2)
perf.text(LON0 + 0.2, -38, "A", fontsize=6, fontweight="semibold", va="top", color="#3d3a35")
perf.text(LON1 - 0.2, -38, "A’", fontsize=6, fontweight="semibold", va="top", ha="right", color="#3d3a35")
perf.annotate("fossa", (-79.6, -6), xytext=(-79.6, -36), fontsize=4.8, ha="center", va="top",
              color=PLACA, arrowprops=dict(arrowstyle="-", lw=0.4, color=PLACA))
perf.text(-77.0, 215, "placa de Nazca\nmergulhando", fontsize=4.8, color=PLACA, ha="center",
          va="center", style="italic", linespacing=1.0)
perf.text(-68.4, 545, "sismos\nprofundos\ndo Acre", fontsize=4.8, color=COR_PROF["profunda"], ha="center",
          va="center", linespacing=1.0)
pos = perf.get_position()
dist_km = 111.32 * np.cos(np.radians(9.0)) * (LON1 - LON0)
ve = (dist_km / (pos.width * W_MM)) / (740 / (pos.height * H_MM))

# 6) notas e fontes
nota1 = (f"¹ Inclui {br(cp.get('rasa presumida', 0))} sismos sem profundidade calculada a leste de 68° O, "
         f"presumidos rasos: ali, os {resumo['prof_conhecida_leste_68']['n']} focos com profundidade conhecida "
         f"têm mediana de {br(resumo['prof_conhecida_leste_68']['mediana_km'])} km. "
         + ("Perfil sem exagero vertical (escalas ≈ iguais)." if abs(ve - 1) < 0.1
            else f"Perfil com exagero vertical ≈ {br(ve, 1)}×."))
fontes = ("Fontes: Centro de Sismologia da USP — Catálogo Sísmico Brasileiro SISBRA v2024May09 (1720–2023) e "
          "serviço FDSN (jan/2024 a 04/12/2026, preliminar); USGS ComCat; IBGE (malha estadual, API de malhas "
          "v3); Natural Earth 1:50 mi; Bird (2003), PB2002. Acesso em 04/12/2026.")
proj_txt = ("Projeção Policônica · SIRGAS 2000 (EPSG:5880) · meridiano central 54° O. "
            "Processamento e mapa em Python (pandas, NumPy, Matplotlib), dez/2026.")
texto_notas = "\n".join(textwrap.fill(t_, 78) for t_ in (nota1, fontes, proj_txt))
leg.text(0, 18.6, texto_notas, fontsize=4.7, color=TINTA2, va="top", linespacing=1.2)

fig.savefig(os.path.join(SAIDA, "mapa_sismos_brasil.pdf"))
fig.savefig(os.path.join(SAIDA, "mapa_sismos_brasil.png"), dpi=220)
print("ok | UFs por classe:", n_cls, "| fronteira a 9°S:", round(lon_fronteira, 2), "| VE:", round(ve, 2),
      "| escala nominal 1:", round(escala_nominal))
