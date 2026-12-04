"""
00 - Baixa os dados brutos para dados/brutos (precisa de internet).

Os arquivos que acompanham este repositório são a cópia baixada em 04/12/2026
(pelo navegador, com as mesmas URLs abaixo). Rodar este script de novo traz dados
mais novos do FDSN da USP e do USGS, então as contagens podem mudar.

Uso:  python scripts/00_baixar_dados.py
"""
import hashlib
import os
import urllib.request
import zipfile

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BRUTOS = os.path.join(RAIZ, "dados", "brutos")
os.makedirs(BRUTOS, exist_ok=True)

FIM = "2026-12-05"   # troque para pegar dados até outra data

URLS = {
    # Catálogo Sísmico Brasileiro (SISBRA), Centro de Sismologia da USP
    "sisbra_v2024May09.zip":
        "https://seiscode.iag.usp.br/CSUSP/sisbra/releases/download/v2024May09/sisbra_v2024May09.zip",
    # Serviço FDSN da USP (eventos de 2024 em diante, dados preliminares)
    "sismos_usp_fdsn_2024-2026.txt":
        "https://moho.iag.usp.br/fdsnws/event/1/query?format=text&orderby=time-asc&starttime=2024-01-01"
        f"&endtime={FIM}&minlatitude=-35&maxlatitude=7&minlongitude=-75&maxlongitude=-28",
    # USGS ComCat, M >= 5, contexto sul-americano
    "sismos_usgs_M5_1973-2026.csv":
        "https://earthquake.usgs.gov/fdsnws/event/1/query?format=csv&starttime=1973-01-01"
        f"&endtime={FIM}&minlatitude=-36&maxlatitude=8&minlongitude=-84&maxlongitude=-28&minmagnitude=5"
        "&orderby=time-asc",
    # IBGE: malha das UFs e nomes/siglas
    "ibge_uf.geojson":
        "https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR?formato=application/vnd.geo+json"
        "&qualidade=intermediaria&intrarregiao=UF",
    "ibge_estados.json": "https://servicodados.ibge.gov.br/api/v1/localidades/estados",
    # Natural Earth (países 1:50 mi) e limites de placas PB2002 (Bird, 2003), via jsDelivr/GitHub
    "ne_50m_admin_0_countries.geojson":
        "https://cdn.jsdelivr.net/gh/nvkelso/natural-earth-vector@master/geojson/ne_50m_admin_0_countries.geojson",
    "PB2002_boundaries.json":
        "https://cdn.jsdelivr.net/gh/fraxen/tectonicplates@master/GeoJSON/PB2002_boundaries.json",
}


def baixar(nome, url):
    destino = os.path.join(BRUTOS, nome)
    req = urllib.request.Request(url, headers={"User-Agent": "mapa-tematico-sismos/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, open(destino, "wb") as fh:
        fh.write(resp.read())
    print(f"{nome:40s} {os.path.getsize(destino):>10,d} bytes")


def conferir_md5_sisbra():
    """Confere os arquivos do ZIP com o md5sum.lst publicado pela USP."""
    with zipfile.ZipFile(os.path.join(BRUTOS, "sisbra_v2024May09.zip")) as z:
        lista = z.read("sisbra_v2024May09/md5sum.lst").decode().split("\n")
        ok = total = 0
        for linha in filter(None, lista):
            h, n = linha.split()
            total += 1
            ok += hashlib.md5(z.read(n)).hexdigest() == h
    print(f"MD5 do SISBRA: {ok}/{total} arquivos conferem")


if __name__ == "__main__":
    for nome, url in URLS.items():
        baixar(nome, url)
    conferir_md5_sisbra()
