"""
Funções geográficas usadas no trabalho (sem depender de GDAL/geopandas):

- leitura de GeoJSON e conversão de geometrias em listas de anéis;
- projeções cartográficas no elipsoide GRS80 (SIRGAS 2000):
    * Policônica (EPSG:5880, "SIRGAS 2000 / Brazil Polyconic"), usada no mapa;
    * Cônica Equivalente de Albers com os parâmetros do IBGE
      (paralelos-padrão -2° e -22°, origem -12°, meridiano central -54°),
      usada para calcular áreas;
- teste ponto-em-polígono (com furos) e distância geodésica (haversine).

Fórmulas: Snyder, J. P. (1987). Map Projections: A Working Manual.
USGS Professional Paper 1395.
"""
import json
import numpy as np
from matplotlib.path import Path

# --- Elipsoide GRS80 (SIRGAS 2000) -------------------------------------------
A = 6378137.0
F = 1 / 298.257222101
E2 = F * (2 - F)
E = np.sqrt(E2)
R_MEDIO_KM = 6371.0088


def ler_geojson(caminho):
    with open(caminho, encoding="utf-8") as fh:
        return json.load(fh)


def poligonos(geom):
    """Devolve lista de polígonos; cada polígono = [anel_externo, furo1, ...],
    cada anel = array Nx2 (lon, lat)."""
    t = geom["type"]
    if t == "Polygon":
        polys = [geom["coordinates"]]
    elif t == "MultiPolygon":
        polys = geom["coordinates"]
    else:
        return []
    return [[np.asarray(anel, dtype=float) for anel in p] for p in polys]


def linhas(geom):
    t = geom["type"]
    if t == "LineString":
        return [np.asarray(geom["coordinates"], dtype=float)]
    if t == "MultiLineString":
        return [np.asarray(c, dtype=float) for c in geom["coordinates"]]
    return []


# --- Ponto-em-polígono --------------------------------------------------------
def pontos_no_poligono(lon, lat, polys):
    """True para os pontos dentro de algum polígono (respeitando furos)."""
    pts = np.column_stack([lon, lat])
    dentro = np.zeros(len(pts), dtype=bool)
    for p in polys:
        ext = Path(p[0]).contains_points(pts)
        for furo in p[1:]:
            ext &= ~Path(furo).contains_points(pts)
        dentro |= ext
    return dentro


# --- Distância ------------------------------------------------------------------
def haversine_km(lon1, lat1, lon2, lat2):
    lon1, lat1, lon2, lat2 = map(np.radians, (lon1, lat1, lon2, lat2))
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * R_MEDIO_KM * np.arcsin(np.sqrt(a))


def distancia_minima_km(lon, lat, vert_lon, vert_lat, bloco=200):
    """Menor distância (km) de cada ponto a um conjunto de vértices."""
    lon = np.asarray(lon, float)
    lat = np.asarray(lat, float)
    out = np.empty(len(lon))
    for i in range(0, len(lon), bloco):
        d = haversine_km(lon[i:i + bloco, None], lat[i:i + bloco, None],
                         vert_lon[None, :], vert_lat[None, :])
        out[i:i + bloco] = d.min(axis=1)
    return out


# --- Projeção Policônica (EPSG:5880) -----------------------------------------
def _arco_meridiano(phi):
    e2, e4, e6 = E2, E2 ** 2, E2 ** 3
    return A * ((1 - e2 / 4 - 3 * e4 / 64 - 5 * e6 / 256) * phi
                - (3 * e2 / 8 + 3 * e4 / 32 + 45 * e6 / 1024) * np.sin(2 * phi)
                + (15 * e4 / 256 + 45 * e6 / 1024) * np.sin(4 * phi)
                - (35 * e6 / 3072) * np.sin(6 * phi))


def policonica(lon, lat, lon0=-54.0, lat0=0.0, x0=5_000_000.0, y0=10_000_000.0):
    """SIRGAS 2000 / Brazil Polyconic (EPSG:5880). Entrada em graus; saída em metros."""
    lon = np.asarray(lon, float)
    lat = np.asarray(lat, float)
    phi = np.radians(lat)
    dlam = np.radians(lon - lon0)
    M0 = _arco_meridiano(np.radians(lat0))
    x = np.empty_like(phi)
    y = np.empty_like(phi)
    eq = np.abs(phi) < 1e-12
    # no equador
    x[eq] = A * dlam[eq]
    y[eq] = -M0
    ph = phi[~eq]
    N = A / np.sqrt(1 - E2 * np.sin(ph) ** 2)
    Ee = dlam[~eq] * np.sin(ph)
    cot = 1 / np.tan(ph)
    x[~eq] = N * cot * np.sin(Ee)
    y[~eq] = _arco_meridiano(ph) - M0 + N * cot * (1 - np.cos(Ee))
    return x + x0, y + y0


# --- Projeção Cônica Equivalente de Albers (parâmetros IBGE) -----------------
def _q(phi):
    s = np.sin(phi)
    return (1 - E2) * (s / (1 - E2 * s ** 2)
                       - (1 / (2 * E)) * np.log((1 - E * s) / (1 + E * s)))


def _m(phi):
    return np.cos(phi) / np.sqrt(1 - E2 * np.sin(phi) ** 2)


def albers(lon, lat, lat1=-2.0, lat2=-22.0, lat0=-12.0, lon0=-54.0):
    """Cônica Equivalente de Albers no GRS80. Saída em metros."""
    p1, p2, p0 = np.radians([lat1, lat2, lat0])
    m1, m2 = _m(p1), _m(p2)
    q1, q2, q0 = _q(p1), _q(p2), _q(p0)
    n = (m1 ** 2 - m2 ** 2) / (q2 - q1)
    C = m1 ** 2 + n * q1
    rho0 = A * np.sqrt(C - n * q0) / n
    phi = np.radians(np.asarray(lat, float))
    rho = A * np.sqrt(C - n * _q(phi)) / n
    theta = n * np.radians(np.asarray(lon, float) - lon0)
    return rho * np.sin(theta), rho0 - rho * np.cos(theta)


def area_km2(polys):
    """Área (km²) de um conjunto de polígonos, na projeção de Albers (equivalente)."""
    total = 0.0
    for p in polys:
        for k, anel in enumerate(p):
            x, y = albers(anel[:, 0], anel[:, 1])
            a = 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
            total += a if k == 0 else -a
    return total / 1e6
