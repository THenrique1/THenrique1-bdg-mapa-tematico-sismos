"""
04 - Experimentos de representação (sugestão do professor: "verificar e experimentar com as
múltiplas formas de apresentar dados geográficos").

Desenha os MESMOS dados de 8 formas diferentes, lado a lado, com prós e contras:
  1 pontos simples · 2 símbolos proporcionais · 3 cor ordinal (profundidade) · 4 tamanho + cor
  5 mapa de calor (densidade kernel) · 6 grade hexagonal · 7 coroplético (contagem) · 8 coroplético (densidade)
Saída: saida/experimentos_formas_de_representacao.pdf e .png
"""
import os
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import PathPatch, Rectangle  # noqa: E402
from matplotlib.path import Path  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, LogNorm, PowerNorm  # noqa: E402
from scipy.ndimage import gaussian_filter  # noqa: E402

sys.path.insert(0, os.path.dirname(__file__))
import geo_utils as gu  # noqa: E402

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BRUTOS = os.path.join(RAIZ, "dados", "brutos")
TRAT = os.path.join(RAIZ, "dados", "tratados")
SAIDA = os.path.join(RAIZ, "saida")
_fontes = os.path.join(RAIZ, "fontes")
if os.path.isdir(_fontes):
    for _f in sorted(os.listdir(_fontes)):
        if _f.lower().endswith(".ttf"):
            font_manager.fontManager.addfont(os.path.join(_fontes, _f))
plt.rcParams.update({"font.family": "Fira Sans", "font.size": 6.5, "pdf.fonttype": 42})

TINTA, TINTA2 = "#191919", "#5f5b54"
OCEANO, TERRA_VIZ, TERRA_BR, LIM_UF = "#e6edf1", "#e4e1da", "#fbfaf7", "#cdc7bc"
COR_PROF = {"rasa": "#f68a4f", "intermediária": "#ca4b20", "profunda": "#7b2719"}
AZUIS = ["#b6d5f8", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
TAM_MAG = {"2,5–2,9": 4.5, "3,0–3,9": 11, "4,0–4,9": 28, "5,0–5,9": 64, "≥ 6,0": 135}
LARANJAS = LinearSegmentedColormap.from_list("laranjas", ["#fde3d2", "#f68a4f", "#ca4b20", "#7b2719"])
W_MM, H_MM = 297.0, 210.0


def proj(lon, lat):
    return gu.policonica(np.asarray(lon, float), np.asarray(lat, float))


def grupo(c):
    c = str(c)
    return ("rasa" if c.startswith("rasa") else "intermediária" if c.startswith("interm")
            else "profunda" if c.startswith("profunda") else "não informada")


def path_poligonos(polys, bbox=None):
    verts, codes = [], []
    for p in polys:
        ext = p[0]
        if bbox and (ext[:, 0].max() < bbox[0] or ext[:, 0].min() > bbox[1]
                     or ext[:, 1].max() < bbox[2] or ext[:, 1].min() > bbox[3]):
            continue
        for k, anel in enumerate(p):
            x, y = proj(anel[:, 0], anel[:, 1])
            xy = np.column_stack([x, y])
            a = 0.5 * (np.dot(xy[:, 0], np.roll(xy[:, 1], -1)) - np.dot(xy[:, 1], np.roll(xy[:, 0], -1)))
            if (a > 0) != (k == 0):
                xy = xy[::-1]
            verts += xy.tolist() + [xy[0].tolist()]
            codes += [Path.MOVETO] + [Path.LINETO] * (len(xy) - 1) + [Path.CLOSEPOLY]
    return Path(np.asarray(verts), codes) if verts else None


# ------------------------------------------------------------------ dados
sis = pd.read_csv(os.path.join(TRAT, "sismos_brasil_M2.5_1720-2026.csv"))
sis["grupo"] = sis["classe_prof_mapa"].map(grupo)
sis = sis.sort_values("mag", ascending=False)
sx, sy = proj(sis["lon"], sis["lat"])
rasos = sis["grupo"].eq("rasa").values
uf_geo = gu.ler_geojson(os.path.join(TRAT, "uf_sismicidade.geojson"))
paises = gu.ler_geojson(os.path.join(BRUTOS, "ne_50m_admin_0_countries.geojson"))
uf_paths = [(path_poligonos(gu.poligonos(f["geometry"])), f["properties"]) for f in uf_geo["features"]]
viz_paths = [p for p in (path_poligonos(gu.poligonos(f["geometry"]), (-90, -20, -60, 15))
                         for f in paises["features"] if f["properties"]["ADM0_A3"] != "BRA") if p is not None]
X0, X1 = proj([-74.6], [-8])[0][0], proj([-33.4], [-8])[0][0]
Y1 = proj([-54], [5.9])[1][0]
Y0 = Y1 - (X1 - X0)


def base(ax, ufs_brancas=True):
    ax.set_facecolor(OCEANO)
    for p in viz_paths:
        ax.add_patch(PathPatch(p, facecolor=TERRA_VIZ, edgecolor="white", lw=0.3, zorder=1))
    if ufs_brancas:
        for p, _ in uf_paths:
            ax.add_patch(PathPatch(p, facecolor=TERRA_BR, edgecolor=LIM_UF, lw=0.25, zorder=2))
    ax.set_xlim(X0, X1)
    ax.set_ylim(Y0, Y1)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_edgecolor("#b9b3a7")
        s.set_linewidth(0.4)


def contorno_ufs(ax, cor=LIM_UF, lw=0.25, z=6):
    for p, _ in uf_paths:
        ax.add_patch(PathPatch(p, facecolor="none", edgecolor=cor, lw=lw, zorder=z))


def coropletico(ax, campo, limites):
    base(ax, ufs_brancas=False)
    for p, pr in uf_paths:
        k = int(np.searchsorted(limites, pr[campo], side="right") - 1)
        ax.add_patch(PathPatch(p, facecolor=AZUIS[k], edgecolor="white", lw=0.3, zorder=2))


def legenda_cls(ax, rotulos, cores, titulo):
    ax.text(0.03, 0.30, titulo, transform=ax.transAxes, fontsize=4.6, color=TINTA2, va="bottom")
    for i, (r, c) in enumerate(zip(rotulos, cores)):
        y = 0.24 - i * 0.052
        ax.add_patch(Rectangle((0.03, y), 0.035, 0.038, transform=ax.transAxes, facecolor=c, edgecolor="white",
                               lw=0.3, zorder=7))
        ax.text(0.075, y + 0.019, r, transform=ax.transAxes, fontsize=4.6, va="center", zorder=7)


# ------------------------------------------------------------------ figura
fig = plt.figure(figsize=(W_MM / 25.4, H_MM / 25.4))
fig.text(8 / W_MM, 1 - 10 / H_MM, "Formas de representação testadas", fontsize=15, fontweight="bold",
         va="baseline")
fig.text((8 + 99) / W_MM, 1 - 10 / H_MM,
         "mesmos dados: " + f"{len(sis):,}".replace(",", ".") + " sismos com M ≥ 2,5 no Brasil, 1724–2026",
         fontsize=9.5, fontweight="medium", color="#3a3732", va="baseline")
fig.text(8 / W_MM, 1 - 16 / H_MM,
         "A versão final (página 2 do PDF) usa a forma 4 no mapa principal e a forma 8 no detalhe por UF, e "
         "acrescenta um perfil vertical para mostrar a profundidade dos focos no Acre.",
         fontsize=7.2, color=TINTA2, va="baseline")

PAINEIS = [
    ("1  Pontos simples", "como no exemplo do Metallica",
     "+ mostra onde ocorreu cada sismo\n− todos parecem iguais; os pontos se\n  sobrepõem no RN/CE e em MG"),
    ("2  Símbolos proporcionais", "tamanho = magnitude",
     "+ destaca os sismos mais fortes\n− não mostra a profundidade: o Acre parece\n  só mais uma zona ativa"),
    ("3  Cor ordinal", "cor = profundidade do foco",
     "+ separa os sismos profundos do Acre\n− sem tamanho, M 2,5 e M 6,6 têm o mesmo\n  peso visual"),
    ("4  Tamanho + cor · escolhida", "magnitude e profundidade juntas",
     "+ duas variáveis no mesmo símbolo\n− pede legenda dupla e ordem de desenho\n  (grandes por baixo, pequenos por cima)"),
    ("5  Mapa de calor (kernel)", "sismos rasos · σ = 60 km · transparente abaixo de 1,5",
     "+ evidencia as zonas sísmicas sem sobreposição\n− suaviza e some com eventos isolados; o\n  resultado depende da largura de banda"),
    ("6  Grade hexagonal", "sismos rasos · hexágonos de ~110 km",
     "+ unidades de área iguais em todo o país\n− malha arbitrária: outro tamanho de hexágono\n  muda o padrão (problema da unidade de área)"),
    ("7  Coroplético: contagem por UF", "sismos rasos por UF",
     "+ usa unidades conhecidas (malha do IBGE)\n− favorece UFs grandes: MG, MT e PA lideram\n  também por serem extensas"),
    ("8  Coroplético: densidade · escolhida", "sismos rasos por 100 mil km²",
     "+ normaliza pela área: RN e CE se destacam\n− uma só cor por UF esconde onde, dentro\n  dela, os sismos ocorrem"),
]
ML, MR_, GAP_X = 8.0, 8.0, 5.0
CW = (W_MM - ML - MR_ - 3 * GAP_X) / 4
MAPA_H = 62.0
LINHA_Y = [H_MM - 24.0, H_MM - 24.0 - 92.0]      # topo de cada linha (mm)
eixos = []
for i, (tit, sub, txt) in enumerate(PAINEIS):
    lin, col = divmod(i, 4)
    x = ML + col * (CW + GAP_X)
    topo = LINHA_Y[lin]
    fig.text(x / W_MM, (topo - 3.0) / H_MM, tit, fontsize=7.6, fontweight="semibold", va="baseline",
             color="#7b2719" if "escolhida" in tit else TINTA)
    fig.text(x / W_MM, (topo - 6.6) / H_MM, sub, fontsize=5.8, color=TINTA2, va="baseline")
    ax = fig.add_axes([x / W_MM, (topo - 8.5 - MAPA_H) / H_MM, CW / W_MM, MAPA_H / H_MM])
    fig.text(x / W_MM, (topo - 8.5 - MAPA_H - 3.6) / H_MM, txt, fontsize=5.9, va="top", linespacing=1.25,
             color=TINTA)
    eixos.append(ax)

# 1 pontos simples
ax = eixos[0]
base(ax)
ax.scatter(sx, sy, s=2.2, c="#ca4b20", linewidths=0, alpha=0.65, zorder=5)

# 2 símbolos proporcionais
ax = eixos[1]
base(ax)
ax.scatter(sx, sy, s=sis["classe_mag"].map(TAM_MAG) * 0.8, c="#f68a4f", edgecolors="white", linewidths=0.25,
           alpha=0.9, zorder=5)

# 3 cor ordinal (tamanho fixo)
ax = eixos[2]
base(ax)
cheio = sis["grupo"].ne("não informada").values
ax.scatter(sx[cheio], sy[cheio], s=5, c=[COR_PROF[g] for g in sis.loc[cheio, "grupo"]], edgecolors="white",
           linewidths=0.2, zorder=5)
ax.scatter(sx[~cheio], sy[~cheio], s=5, facecolors="none", edgecolors="#ca4b20", linewidths=0.4, zorder=5)

# 4 tamanho + cor
ax = eixos[3]
base(ax)
tam = sis["classe_mag"].map(TAM_MAG).values * 0.8
ax.scatter(sx[cheio], sy[cheio], s=tam[cheio], c=[COR_PROF[g] for g in sis.loc[cheio, "grupo"]],
           edgecolors="white", linewidths=0.25, alpha=0.95, zorder=5)
ax.scatter(sx[~cheio], sy[~cheio], s=tam[~cheio], facecolors="none", edgecolors="#ca4b20", linewidths=0.4, zorder=5)

# 5 densidade kernel (grade de 10 km, núcleo gaussiano de 60 km)
ax = eixos[4]
base(ax)
CEL = 10e3
nx, ny = int((X1 - X0) / CEL), int((Y1 - Y0) / CEL)
H, _, _ = np.histogram2d(sx[rasos], sy[rasos], bins=[nx, ny], range=[[X0, X1], [Y0, Y1]])
dens = gaussian_filter(H.T, sigma=6.0, mode="constant") * 100.0     # sismos por 10 mil km²
gx = X0 + (np.arange(nx) + 0.5) * CEL
gy = Y0 + (np.arange(ny) + 0.5) * CEL
GX, GY = np.meshgrid(gx, gy)
dentro = np.zeros(GX.size, dtype=bool)
pts = np.column_stack([GX.ravel(), GY.ravel()])
for p, _ in uf_paths:
    dentro |= p.contains_points(pts)
LIMIAR = 1.5   # abaixo disso (≈ metade da média nacional) fica transparente
dens_m = np.where(dentro.reshape(GX.shape) & (dens >= LIMIAR), dens, np.nan)
im = ax.imshow(dens_m, origin="lower", extent=[X0, X1, Y0, Y1], cmap=LARANJAS,
               norm=PowerNorm(0.5, vmin=LIMIAR, vmax=float(np.nanmax(dens_m))), zorder=3, interpolation="bilinear")
contorno_ufs(ax, "#ffffff", 0.3)
cax = fig.add_axes([ax.get_position().x0 + 0.006, ax.get_position().y0 + 0.012, 0.055, 0.006])
cb = fig.colorbar(im, cax=cax, orientation="horizontal")
cb.ax.tick_params(labelsize=4.2, length=1.5, pad=0.8)
cb.outline.set_linewidth(0.3)
cb.set_ticks([2, 10, 30, 60])
cb.set_ticklabels(["2", "10", "30", "60"])
ax.text(0.03, 0.115, "sismos por 10 mil km²", transform=ax.transAxes, fontsize=4.3, color=TINTA2, zorder=8)

# 6 grade hexagonal (~110 km)
ax = eixos[5]
base(ax)
hb = ax.hexbin(sx[rasos], sy[rasos], gridsize=int((X1 - X0) / 110e3), extent=(X0, X1, Y0, Y1), mincnt=1,
               bins="log", cmap=LARANJAS, linewidths=0.15, edgecolors="white", zorder=4)
contorno_ufs(ax, "#8a8478", 0.2)
cax = fig.add_axes([ax.get_position().x0 + 0.006, ax.get_position().y0 + 0.012, 0.055, 0.006])
cb = fig.colorbar(hb, cax=cax, orientation="horizontal")
cb.ax.tick_params(labelsize=4.2, length=1.5, pad=0.8)
cb.outline.set_linewidth(0.3)
cb.set_ticks([1, 10, 50])
cb.set_ticklabels(["1", "10", "50"])
ax.text(0.03, 0.115, "sismos por hexágono", transform=ax.transAxes, fontsize=4.3, color=TINTA2, zorder=8)

# 7 coroplético por contagem
LIM_N = [0, 10, 30, 100, 200, 1e9]
coropletico(eixos[6], "n_rasos", LIM_N)
legenda_cls(eixos[6], ["< 10", "10–29", "30–99", "100–199", "≥ 200"], AZUIS, "sismos")

# 8 coroplético por densidade (o usado no mapa final)
LIM_D = [0, 10, 25, 50, 100, 1e9]
coropletico(eixos[7], "dens_rasos_100mil_km2", LIM_D)
legenda_cls(eixos[7], ["< 10", "10–25", "25–50", "50–100", "≥ 100"], AZUIS, "por 100 mil km²")

fig.text(8 / W_MM, 5.0 / H_MM,
         "Fontes: Centro de Sismologia da USP (SISBRA v2024May09 e FDSN 2024–2026); IBGE (malha estadual); "
         "Natural Earth. Projeção Policônica SIRGAS 2000 (EPSG:5880). As formas 5 e 6 usam só os sismos rasos "
         "(sem os focos profundos do Acre).", fontsize=5.4, color=TINTA2, va="baseline")
fig.savefig(os.path.join(SAIDA, "experimentos_formas_de_representacao.pdf"))
fig.savefig(os.path.join(SAIDA, "experimentos_formas_de_representacao.png"), dpi=200)
print("ok | densidade kernel máx.:", round(float(np.nanmax(dens_m)), 1), "sismos/10 mil km² | hexágonos:",
      int((hb.get_array() > 0).sum()))
