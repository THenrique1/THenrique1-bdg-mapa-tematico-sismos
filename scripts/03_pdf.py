"""
03 - Monta o PDF de entrega (A4 paisagem, 2 páginas):
  página 1: fonte dos dados, extração e preparação, dicionário de dados e interpretação;
  página 2: o mapa (saida/mapa_sismos_brasil.pdf, gerado por 02_mapa.py).
Todos os números do texto vêm de dados/tratados (resumo.json e uf_sismicidade.csv).
"""
import json
import os
import pandas as pd
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.fonts import addMapping
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer, Table,
                                TableStyle, KeepTogether)

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TRAT = os.path.join(RAIZ, "dados", "tratados")
SAIDA = os.path.join(RAIZ, "saida")
FONTES = os.path.join(RAIZ, "fontes")
if not os.path.isdir(FONTES):
    FONTES = "/usr/share/fonts/truetype/google-fonts/ofl/firasans"

for nome, arq in [("Fira", "FiraSans-Regular.ttf"), ("Fira-It", "FiraSans-Italic.ttf"),
                  ("Fira-Md", "FiraSans-Medium.ttf"), ("Fira-SB", "FiraSans-SemiBold.ttf"),
                  ("Fira-SBIt", "FiraSans-SemiBoldItalic.ttf"), ("Fira-Bd", "FiraSans-Bold.ttf")]:
    pdfmetrics.registerFont(TTFont(nome, os.path.join(FONTES, arq)))
addMapping("Fira", 0, 0, "Fira")
addMapping("Fira", 0, 1, "Fira-It")
addMapping("Fira", 1, 0, "Fira-SB")
addMapping("Fira", 1, 1, "Fira-SBIt")

TINTA = colors.HexColor("#191919")
TINTA2 = colors.HexColor("#5f5b54")
LARANJA = colors.HexColor("#ca4b20")
VINHO = colors.HexColor("#7b2719")
LINHA = colors.HexColor("#d9d4ca")
FUNDO = colors.HexColor("#f4f2ed")

r = json.load(open(os.path.join(TRAT, "resumo.json"), encoding="utf-8"))
uf = pd.read_csv(os.path.join(TRAT, "uf_sismicidade.csv")).set_index("sigla")
m = pd.read_csv(os.path.join(TRAT, "sismos_brasil_M2.5_1720-2026.csv"))


def br(n, casas=0):
    s = f"{n:,.{casas}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


# ------------------------------------------------------------------ números usados no texto
N = r["mapa_total"]
n_terra = r["mapa_por_situacao"]["terra (UF)"]
n_mar = r["mapa_por_situacao"]["mar (até 370 km da costa)"]
pct_m4 = 100 * (m["mag"] < 4).mean()
rasos = m["classe_prof_mapa"].isin(["rasa (< 70 km)", "rasa presumida"])
n_m5_rasos = int(((m["mag"] >= 5) & rasos).sum())
prof = m[m["classe_prof_mapa"] == "profunda (≥ 300 km)"]
interm = m[m["classe_prof_mapa"] == "intermediária (70–300 km)"]
n_nao = r["mapa_por_classe_prof_mapa"].get("não informada", 0)
n_presum = r["mapa_por_classe_prof_mapa"].get("rasa presumida", 0)
pc = r["prof_conhecida_leste_68"]
pct_1970 = 100 * (m["ano"] >= 1970).mean()
pct_2010 = 100 * (m["ano"] >= 2010).mean()
terra = m[m["situacao"] == "terra (UF)"]
reg = terra.merge(uf[["regiao"]], left_on="uf", right_index=True)["regiao"].value_counts(normalize=True) * 100
cern = int(terra["uf"].isin(["CE", "RN"]).sum())
area_cern = 100 * uf.loc[["CE", "RN"], "area_km2"].sum() / uf["area_km2"].sum()
mar = m[m["situacao"].str.startswith("mar")]
mar_rj_sp = int(mar["uf_mais_proxima"].isin(["RJ", "SP"]).sum())
dens = uf["dens_rasos_100mil_km2"]
top5 = uf.sort_values("n_sismos", ascending=False).head(5)
n_fdsn = r["mapa_por_fonte"].get("USP-FDSN 2024–2026 (preliminar)", 0)
n_ctx = r["contexto_total"]
n_sisbra = r["registros_brutos"]["sisbra_clean"]
n_fdsn_bruto = r["registros_brutos"]["usp_fdsn"]
n_usgs = r["registros_brutos"]["usgs"]
pct_sem_prof = 100 * m["prof_km"].isna().mean()

# ------------------------------------------------------------------ estilos
base = dict(fontName="Fira", fontSize=7.9, leading=10.15, textColor=TINTA, alignment=TA_LEFT)
CORPO = ParagraphStyle("corpo", **base, spaceAfter=3.2)
ITEM = ParagraphStyle("item", **base, leftIndent=9.5, bulletIndent=0, spaceAfter=2.6, bulletFontName="Fira-SB",
                      bulletFontSize=7.9, bulletColor=VINHO)
H = ParagraphStyle("h", fontName="Fira-SB", fontSize=9.6, leading=12, textColor=VINHO, spaceBefore=5.5,
                   spaceAfter=3.0, keepWithNext=1)
NOTA = ParagraphStyle("nota", fontName="Fira", fontSize=6.7, leading=8.4, textColor=TINTA2, spaceAfter=2)
CEL = ParagraphStyle("cel", fontName="Fira", fontSize=6.6, leading=7.9, textColor=TINTA)
CELH = ParagraphStyle("celh", fontName="Fira-SB", fontSize=6.6, leading=7.9, textColor=TINTA)


def P(txt, st=CORPO):
    return Paragraph(txt, st)


def item(n, txt):
    return Paragraph(txt, ITEM, bulletText=f"{n}")


def url(t):
    return f'<font color="#5f5b54">{t}</font>'


# ------------------------------------------------------------------ conteúdo
story = []
story.append(Paragraph("1. Fonte dos dados", H))
story.append(P(
    f"<b>Catálogo Sísmico Brasileiro (SISBRA), versão v2024May09</b>: boletim revisado do Centro de Sismologia "
    f"da USP (com UnB, UFRN, ON e outras instituições), com sismos de 1720 a 31/12/2023: data e hora, "
    f"coordenadas, profundidade, erro, magnitude e seu tipo, categoria, intensidade, UF e localidade. ZIP de "
    f"2,2 MB com as versões RAW, CLEAN e SCR (CSV e XLSX). "
    + url("moho.iag.usp.br/eq/bulletin")))
story.append(P(
    f"<b>Serviço FDSN da USP</b>: consulta em texto de 01/01/2024 a 04/12/2026 no retângulo 35° S–7° N, "
    f"75°–28° O. Retornou {br(n_fdsn_bruto)} eventos, ainda preliminares. " + url("moho.iag.usp.br/fdsnws/event/1")))
story.append(P(
    f"<b>USGS ComCat</b>: {br(n_usgs)} sismos M ≥ 5 de 1973 a 2026 na área do mapa (36° S–8° N, 84°–28° O), "
    f"usados só como contexto. "
    + url("earthquake.usgs.gov/fdsnws/event/1")))
story.append(P(
    "<b>Bases cartográficas</b>: malha das 27 UFs e lista de nomes e siglas do IBGE (APIs de malhas v3 e de "
    "localidades, " + url("servicodados.ibge.gov.br") + "); países do Natural Earth (escala 1:50 milhões); "
    "limites de placas do modelo PB2002 (Bird, 2003). Todos os dados foram acessados em 04/12/2026."))

story.append(Paragraph("2. Extração e preparação", H))
story.append(item("1", "<b>Download e integridade.</b> Os arquivos foram baixados pelo navegador. Os 13 arquivos "
                       "do ZIP do SISBRA conferem com o MD5 publicado pela USP (md5sum.lst)."))
story.append(item("2", f"<b>Seleção.</b> Usou-se a versão CLEAN do SISBRA. Ela exclui eventos duvidosos (cat. D), "
                       f"repetidos (R), sismos andinos apenas sentidos no Brasil (E) e eventos com erro de "
                       f"localização acima de 100 km, segundo o código <i>converter.py</i> da USP. Restaram "
                       f"{br(n_sisbra)} eventos; 1 sem coordenadas foi descartado."))
story.append(item("3", "<b>Integração e padronização.</b> Os eventos FDSN de 2024–2026 (todos do tipo "
                       "<i>earthquake</i>) foram unidos ao SISBRA com os mesmos campos (ver dicionário). No "
                       "SISBRA, profundidade 0,0 e magnitude com tipo –1 significam “sem informação” e viraram "
                       "nulos."))
story.append(item("4", "<b>Junção espacial (ponto-em-polígono).</b> Cada epicentro recebeu a UF da malha do IBGE "
                       "onde cai. Os demais foram classificados em: <i>terra (UF)</i>, <i>mar (até 370 km da "
                       "costa ≈ 200 milhas náuticas)</i>, <i>país vizinho</i> ou <i>oceano além de 370 km</i>, "
                       "pela distância geodésica até a costa e pelos polígonos dos países."))
story.append(item("5", f"<b>Filtro e classes.</b> Entraram no mapa os {br(N)} eventos em terra ou no mar até "
                       "370 km com M ≥ 2,5. Abaixo desse limiar, a detecção depende demais da rede de "
                       "estações, e é o mesmo corte da versão SCR_mag2.5 do próprio catálogo. Classes de "
                       "magnitude: 2,5–2,9 · 3,0–3,9 · 4,0–4,9 · 5,0–5,9 · ≥ 6,0. Profundidade: rasa (&lt; 70 km), "
                       "intermediária (70–300 km) e profunda (≥ 300 km)."))
story.append(item("6", f"<b>Profundidade ausente.</b> {br(pct_sem_prof)}% dos eventos não têm profundidade "
                       f"calculada. A leste de 68° O, os {pc['n']} focos com profundidade conhecida têm mediana "
                       f"de {br(pc['mediana_km'])} km (máximo de {br(pc['max_km'])} km). Por isso, os "
                       f"{br(n_presum)} sem profundidade dessa região viraram <i>rasa presumida</i>. A oeste de "
                       f"68° O (Acre e oeste do AM), onde há sismos de todas as profundidades, {n_nao} ficaram "
                       f"como <i>não informada</i>."))
story.append(item("7", "<b>Agregação por UF.</b> Foram contados os sismos rasos e calculada a densidade por 100 mil km². "
                       "Áreas medidas na cônica equivalente de Albers (parâmetros do IBGE); elas conferem com as "
                       "oficiais: diferença &lt; 0,01% em MG, AM, SP, GO e CE e de –0,16% no país (generalização "
                       "da malha)."))
story.append(item("8", f"<b>Contexto.</b> Dos sismos do USGS, ficaram só os {br(n_ctx)} fora do território e da "
                       "faixa marítima. Assim, nenhum evento aparece duas vezes no mapa."))
story.append(item("9", "<b>Representação.</b> Antes da versão final, os dados foram testados em 8 formas "
                       "(painel comparativo no GitHub). Ficaram: Policônica SIRGAS 2000 (EPSG:5880), a projeção "
                       "usual do IBGE; cor ordinal de um só matiz para a profundidade; círculos graduados para a "
                       "magnitude; coroplético de densidade por UF; perfil A–A’."))

# dicionário de dados
linhas = [
    ["Atributo", "Tipo", "Domínio / valores"],
    ["fonte", "texto", "SISBRA v2024May09 (CLEAN); USP-FDSN 2024–2026 (preliminar)"],
    ["data · ano", "texto · inteiro", "1724–2026 (datas históricas podem ser parciais)"],
    ["lat · lon", "real", "graus decimais (SIRGAS 2000 ≈ WGS 84)"],
    ["prof_km", "real", "km; nulo = sem informação"],
    ["classe_prof_mapa", "texto", "rasa · rasa presumida · intermediária · profunda · não informada"],
    ["mag · tipo_mag", "real · texto", "2,5 a 6,6; mb, mR, média mb/mR, área afetada, intensidade, MLv…"],
    ["classe_mag", "texto", "2,5–2,9 · 3,0–3,9 · 4,0–4,9 · 5,0–5,9 · ≥ 6,0"],
    ["periodo", "texto", "histórico (categorias A, B, C) · instrumental (I e FDSN)"],
    ["situacao", "texto", "terra (UF) · mar (até 370 km da costa)"],
    ["uf · dist_costa_km", "texto · real", "27 siglas do IBGE (nulo no mar) · distância à costa (km)"],
]
dados_tab = [[Paragraph(c, CELH if i == 0 else CEL) for c in row] for i, row in enumerate(linhas)]
tab = Table(dados_tab, colWidths=[24 * mm, 15.5 * mm, 46.5 * mm], repeatRows=1)
tab.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), FUNDO),
    ("LINEBELOW", (0, 0), (-1, 0), 0.5, LINHA),
    ("LINEBELOW", (0, 1), (-1, -1), 0.25, LINHA),
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("LEFTPADDING", (0, 0), (-1, -1), 2.2), ("RIGHTPADDING", (0, 0), (-1, -1), 2.2),
    ("TOPPADDING", (0, 0), (-1, -1), 1.4), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6),
]))
story.append(KeepTogether([
    Paragraph("3. Dicionário de dados (camada de sismos)", H),
    tab,
    Spacer(1, 2.5),
    P("Camadas geradas (GeoJSON/CSV): sismos, UFs com contagens e densidade, contexto e limites de placas.",
      NOTA),
]))

story.append(Paragraph("4. O que o mapa mostra", H))
story.append(P(
    f"<b>Sim, o Brasil treme, mas pouco e quase sempre de leve.</b> O país fica no interior da placa "
    f"Sul-Americana, longe das bordas, onde se concentram os grandes terremotos. Dos {br(N)} sismos mapeados, "
    f"{br(pct_m4)}% têm magnitude menor que 4. São abalos rasos, típicos da sismicidade "
    f"<i>intraplaca</i>: a pressão vinda das bordas se acumula e é liberada em falhas antigas da crosta."))
story.append(P(
    f"<b>Onde treme mais.</b> Em números absolutos, lideram "
    + ", ".join(f"{s} ({int(v)})" for s, v in top5["n_sismos"].items())
    + f". Por área, o destaque é o Nordeste setentrional: CE e RN somam {cern} sismos "
    f"({br(100 * cern / n_terra)}% dos registrados em terra) em só {br(area_cern, 1)}% do território. O RN tem "
    f"{br(dens['RN'])} sismos rasos por 100 mil km², {br(dens['RN'] / dens['CE'], 1)} vezes o CE "
    f"({br(dens['CE'])}) e mais de 5 vezes MG ({br(dens['MG'])}). Também há faixas ativas em MG, no eixo "
    f"MT–GO–TO e no PA. O Sul reúne só {br(reg.get('Sul', 0))}% dos eventos em terra. No mar, {mar_rj_sp} "
    f"dos {n_mar} eventos estão em frente a RJ e SP, na margem continental do Sudeste."))
story.append(P(
    f"<b>Os maiores são profundos, e não são “brasileiros”.</b> As maiores magnitudes do território estão na "
    f"divisa AC/AM: {len(prof)} sismos entre {br(prof['prof_km'].min())} e {br(prof['prof_km'].max())} km de "
    f"profundidade, até M {br(prof['mag'].max(), 1)} (20/01/2024). Eles acontecem dentro da placa de Nazca, que "
    f"mergulha sob a América do Sul a partir da fossa Peru–Chile. O perfil A–A’ mostra os focos descendo "
    f"até cerca de 175 km sob o Peru; entre 175 e 500 km quase não há sismos, e eles reaparecem por volta de "
    f"600 km sob o Acre. Por serem tão profundos, raramente são sentidos e não causam danos."))
story.append(P(
    f"<b>Mesmo assim, há sismos rasos fortes.</b> O maior sismo raso em terra foi o da Serra do Tombador (MT), em "
    f"31/01/1955, com M 6,3. Em seguida vem o do mar em frente ao ES, em 01/03/1955, com M 6,1. Desde 1724, o "
    f"catálogo soma {n_m5_rasos} sismos rasos M ≥ 5 no território e na faixa marítima. Para comparar, só entre "
    f"1973 e 2026 a área andina e oceânica do mapa teve {br(n_ctx)} sismos M ≥ 5. Magnitude moderada também "
    f"pode fazer estrago quando o foco é raso e as casas são frágeis: em Itacarambi (MG), em 2007, um sismo "
    f"M 4,8 causou a primeira morte registrada por sismo no país."))
story.append(P(
    f"<b>Cuidados de leitura.</b> O mapa mostra onde houve <i>registro</i>, e não só onde houve sismo. "
    f"{br(pct_1970)}% dos eventos são posteriores a 1970 e {br(pct_2010)}% a 2010, reflexo da expansão das "
    f"redes sismográficas (como a RSBR). Os sismos históricos foram localizados "
    f"por relatos e aparecem onde já havia população. As magnitudes vêm de métodos diferentes (mb, mR, área "
    f"afetada, intensidade), e os {n_fdsn} eventos de 2024–2026 ainda são preliminares."))
story.append(Spacer(1, 2))
story.append(P(
    "Processamento em Python (pandas, NumPy, Matplotlib); dados em GeoJSON, com estilos para o QGIS. "
    "Repositório: <b>github.com/THenrique1/THenrique1-bdg-mapa-tematico-sismos</b>",
    NOTA))


# ------------------------------------------------------------------ página
LARG, ALT = landscape(A4)
MARG = 10 * mm
TOPO = 31 * mm      # faixa do título e números-chave
GUT = 6.5 * mm
col_w = (LARG - 2 * MARG - 2 * GUT) / 3
col_h = ALT - 2 * MARG - TOPO


INTEGRANTES = ["Tiago Henrique (23.2.8085)", "Luis Gustavo (23.2.8084)", "Eduardo E Gandra (23.2.8118)",
               "Lívia Gandra (23.2.8107)"]


def cabecalho(canv, doc):
    canv.saveState()
    canv.setFillColor(TINTA)
    canv.setFont("Fira-Bd", 22)
    canv.drawString(MARG, ALT - MARG - 9 * mm, "O Brasil treme?")
    canv.setFont("Fira-Md", 11.5)
    canv.setFillColor(colors.HexColor("#3a3732"))
    canv.drawString(MARG + 62 * mm, ALT - MARG - 9 * mm,
                    "Mapa temático da sismicidade brasileira, 1724–2026: fontes, métodos e interpretação")
    # integrantes do grupo (esquerda) e identificação da disciplina (direita)
    y_l2 = ALT - MARG - 15.5 * mm
    canv.setFont("Fira-SB", 8)
    canv.setFillColor(TINTA)
    canv.drawString(MARG, y_l2, "Grupo:")
    x_g = MARG + pdfmetrics.stringWidth("Grupo:", "Fira-SB", 8) + 3
    canv.setFont("Fira", 8)
    canv.drawString(x_g, y_l2, " · ".join(INTEGRANTES))
    canv.setFillColor(TINTA2)
    canv.drawRightString(LARG - MARG, y_l2, "Exercício de mapa temático · Banco de Dados Geográficos · dez. 2026")
    canv.setStrokeColor(LINHA)
    canv.setLineWidth(0.6)
    # faixa de números-chave
    chave = [(br(N), "sismos M ≥ 2,5 mapeados"), (f"{br(pct_m4)}%", "com magnitude < 4"),
             (f"{len(prof)}", "focos profundos (≥ 300 km)"), (br(dens["RN"]), "sismos/100 mil km² no RN")]
    x = MARG
    for v, t in chave:
        canv.setFont("Fira-SB", 10.5)
        canv.setFillColor(LARANJA if v != str(len(prof)) else VINHO)
        canv.drawString(x, ALT - MARG - 22.6 * mm, v)
        w = pdfmetrics.stringWidth(v, "Fira-SB", 10.5)
        canv.setFont("Fira", 7.6)
        canv.setFillColor(TINTA2)
        canv.drawString(x + w + 2.2, ALT - MARG - 22.6 * mm, t)
        x += w + 2.2 + pdfmetrics.stringWidth(t, "Fira", 7.6) + 9 * mm
    canv.setStrokeColor(LINHA)
    canv.setLineWidth(0.6)
    canv.line(MARG, ALT - MARG - 26.5 * mm, LARG - MARG, ALT - MARG - 26.5 * mm)
    # rodapé
    canv.setFont("Fira", 6.6)
    canv.setFillColor(TINTA2)
    canv.drawRightString(LARG - MARG, MARG - 3.5 * mm, "1 / 2")
    canv.restoreState()


frames = [Frame(MARG + i * (col_w + GUT), MARG, col_w, col_h, id=f"c{i}", leftPadding=0, rightPadding=0,
                topPadding=0, bottomPadding=0) for i in range(3)]
saida_p1 = os.path.join(SAIDA, "pagina1_texto.pdf")
doc = BaseDocTemplate(saida_p1, pagesize=(LARG, ALT), leftMargin=MARG, rightMargin=MARG, topMargin=MARG,
                      bottomMargin=MARG, title="O Brasil treme? — texto", author="", subject="Mapa temático")
doc.addPageTemplates([PageTemplate(id="p1", frames=frames, onPage=cabecalho)])
doc.build(story)

n_pag = len(PdfReader(saida_p1).pages)
if n_pag != 1:
    raise SystemExit(f"ATENÇÃO: o texto ocupou {n_pag} páginas; precisa caber em 1.")

# ------------------------------------------------------------------ junta com o mapa
w = PdfWriter()
w.add_page(PdfReader(saida_p1).pages[0])
w.add_page(PdfReader(os.path.join(SAIDA, "mapa_sismos_brasil.pdf")).pages[0])
w.add_metadata({"/Title": "O Brasil treme? Mapa temático da sismicidade brasileira (1724–2026)",
                "/Subject": "Exercício de criação de mapa temático — Banco de Dados Geográficos",
                "/Keywords": "sismos, terremotos, Brasil, SISBRA, USP, mapa temático, QGIS, SIG"})
final = os.path.join(SAIDA, "Mapa_Tematico_Sismos_Brasil.pdf")
with open(final, "wb") as fh:
    w.write(fh)
print("ok ->", final)
