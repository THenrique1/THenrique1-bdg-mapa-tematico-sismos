"""
Gera os estilos .qml (QGIS 3.x) com a mesma simbologia do mapa:
  qgis/estilos/sismos_brasil.qml       categorizado por classe_prof_mapa, tamanho pela magnitude
  qgis/estilos/sismos_contexto.qml     cinzas por classe de profundidade
  qgis/estilos/uf_sismicidade.qml      graduado (quebras manuais) pela densidade de sismos rasos
  qgis/estilos/limites_placas.qml      fossas de subducção x outros limites
Cada camada de símbolo é escrita nos dois formatos que o QGIS lê (<Option> e <prop>).
"""
import os
from xml.sax.saxutils import quoteattr, escape

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PASTA = os.path.join(RAIZ, "qgis", "estilos")
os.makedirs(PASTA, exist_ok=True)


def rgba(hexcor, a=255):
    h = hexcor.lstrip("#")
    return f"{int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a}"


def props_xml(props):
    opt = "".join(f'<Option type="QString" name={quoteattr(k)} value={quoteattr(v)}/>' for k, v in props.items())
    prop = "".join(f"<prop k={quoteattr(k)} v={quoteattr(v)}/>" for k, v in props.items())
    return f'<Option type="Map">{opt}</Option>{prop}'


def dd_size(expr):
    if not expr:
        return '<data_defined_properties><Option type="Map"><Option type="QString" name="name" value=""/>' \
               '<Option name="properties"/><Option type="QString" name="type" value="collection"/></Option>' \
               '</data_defined_properties>'
    return ('<data_defined_properties><Option type="Map"><Option type="QString" name="name" value=""/>'
            '<Option type="Map" name="properties"><Option type="Map" name="size">'
            '<Option type="bool" name="active" value="true"/>'
            f'<Option type="QString" name="expression" value={quoteattr(expr)}/>'
            '<Option type="int" name="type" value="3"/></Option></Option>'
            '<Option type="QString" name="type" value="collection"/></Option></data_defined_properties>')


def marcador(nome, cor, contorno, larg_contorno, alpha="1", expr=None, preenchido=True):
    props = {"angle": "0", "color": rgba(cor) if preenchido else "0,0,0,0", "name": "circle",
             "outline_color": rgba(contorno), "outline_style": "solid", "outline_width": str(larg_contorno),
             "outline_width_unit": "MM", "size": "1", "size_unit": "MM", "scale_method": "diameter",
             "joinstyle": "bevel"}
    return (f'<symbol type="marker" name="{nome}" alpha="{alpha}" clip_to_extent="1" force_rhr="0">'
            f'<layer class="SimpleMarker" enabled="1" pass="0" locked="0">{props_xml(props)}{dd_size(expr)}'
            f'</layer></symbol>')


def preenchimento(nome, cor, borda="#ffffff", larg="0.15"):
    props = {"color": rgba(cor), "style": "solid", "outline_color": rgba(borda), "outline_style": "solid",
             "outline_width": larg, "outline_width_unit": "MM", "joinstyle": "bevel"}
    return (f'<symbol type="fill" name="{nome}" alpha="1" clip_to_extent="1" force_rhr="0">'
            f'<layer class="SimpleFill" enabled="1" pass="0" locked="0">{props_xml(props)}{dd_size(None)}'
            f'</layer></symbol>')


def linha(nome, cor, larg, tracejado=False):
    props = {"line_color": rgba(cor), "line_style": "dash" if tracejado else "solid", "line_width": str(larg),
             "line_width_unit": "MM", "capstyle": "round", "joinstyle": "round"}
    return (f'<symbol type="line" name="{nome}" alpha="1" clip_to_extent="1" force_rhr="0">'
            f'<layer class="SimpleLine" enabled="1" pass="0" locked="0">{props_xml(props)}{dd_size(None)}'
            f'</layer></symbol>')


def salvar(nome, renderer, geom=0):
    xml = ("<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>\n"
           f'<qgis version="3.34.0" styleCategories="Symbology">{renderer}'
           '<blendMode>0</blendMode><featureBlendMode>0</featureBlendMode>'
           f'<layerGeometryType>{geom}</layerGeometryType>'
           '</qgis>\n')
    with open(os.path.join(PASTA, nome), "w", encoding="utf-8") as fh:
        fh.write(xml)


# diâmetros em mm iguais aos do mapa (área do círculo proporcional às classes de magnitude)
EXPR_MAG = ('CASE WHEN "mag" >= 6 THEN 4.1 WHEN "mag" >= 5 THEN 2.8 WHEN "mag" >= 4 THEN 1.87 '
            'WHEN "mag" >= 3 THEN 1.17 ELSE 0.75 END')
EXPR_MAG_CTX = 'CASE WHEN "mag" >= 7 THEN 1.3 WHEN "mag" >= 6 THEN 0.83 ELSE 0.52 END'

# 1) sismos do Brasil
cats = [("rasa (< 70 km)", "Rasa (< 70 km)", "#f68a4f", True),
        ("rasa presumida", "Rasa presumida (sem profundidade, a leste de 68° O)", "#f68a4f", True),
        ("intermediária (70–300 km)", "Intermediária (70–300 km)", "#ca4b20", True),
        ("profunda (≥ 300 km)", "Profunda (≥ 300 km)", "#7b2719", True),
        ("não informada", "Não informada (oeste de 68° O)", "#ca4b20", False)]
cat_xml = "".join(f'<category symbol="{i}" value={quoteattr(v)} label={quoteattr(lab)} render="true"/>'
                  for i, (v, lab, _, _) in enumerate(cats))
sym_xml = "".join(marcador(str(i), cor, "#ffffff" if cheio else cor, 0.12 if cheio else 0.2, "0.95",
                           EXPR_MAG, cheio) for i, (_, _, cor, cheio) in enumerate(cats))
salvar("sismos_brasil.qml",
       '<renderer-v2 type="categorizedSymbol" attr="classe_prof_mapa" symbollevels="0" enableorderby="1" '
       f'forceraster="0"><categories>{cat_xml}</categories><symbols>{sym_xml}</symbols>'
       '<orderby><orderByClause asc="0" nullsFirst="0">"mag"</orderByClause></orderby></renderer-v2>')

# 2) contexto (USGS)
cats = [("rasa (< 70 km)", "Rasa", "#c9c4ba"), ("intermediária (70–300 km)", "Intermediária", "#9b958a"),
        ("profunda (≥ 300 km)", "Profunda", "#5e5950")]
cat_xml = "".join(f'<category symbol="{i}" value={quoteattr(v)} label={quoteattr(lab)} render="true"/>'
                  for i, (v, lab, _) in enumerate(cats))
sym_xml = "".join(marcador(str(i), cor, cor, 0, "0.75", EXPR_MAG_CTX) for i, (_, _, cor) in enumerate(cats))
salvar("sismos_contexto.qml",
       '<renderer-v2 type="categorizedSymbol" attr="classe_prof" symbollevels="0" enableorderby="0" '
       f'forceraster="0"><categories>{cat_xml}</categories><symbols>{sym_xml}</symbols></renderer-v2>')

# 3) UFs (graduado, quebras manuais)
faixas = [(0, 10, "< 10", "#b6d5f8"), (10, 25, "10 – 25", "#84b9f3"), (25, 50, "25 – 50", "#338ced"),
          (50, 100, "50 – 100", "#1b64be"), (100, 1000, "≥ 100", "#0e3d7e")]
rng = "".join(f'<range lower="{lo:.6f}" upper="{hi:.6f}" symbol="{i}" label={quoteattr(lab)} render="true"/>'
              for i, (lo, hi, lab, _) in enumerate(faixas))
sym_xml = "".join(preenchimento(str(i), cor) for i, (_, _, _, cor) in enumerate(faixas))
salvar("uf_sismicidade.qml",
       '<renderer-v2 type="graduatedSymbol" attr="dens_rasos_100mil_km2" graduatedMethod="GraduatedColor" '
       f'symbollevels="0" enableorderby="0" forceraster="0"><ranges>{rng}</ranges><symbols>{sym_xml}</symbols>'
       '<mode name="manual"/></renderer-v2>', geom=2)

# 4) limites de placas
cats = [("subduction", "Fossa de subducção", "#4a463f", 0.45, False),
        ("", "Outros limites de placas", "#8a8478", 0.3, True)]
cat_xml = "".join(f'<category symbol="{i}" value={quoteattr(v)} label={quoteattr(lab)} render="true"/>'
                  for i, (v, lab, _, _, _) in enumerate(cats))
sym_xml = "".join(linha(str(i), cor, w, t) for i, (_, _, cor, w, t) in enumerate(cats))
salvar("limites_placas.qml",
       '<renderer-v2 type="categorizedSymbol" attr="Type" symbollevels="0" enableorderby="0" '
       f'forceraster="0"><categories>{cat_xml}</categories><symbols>{sym_xml}</symbols></renderer-v2>', geom=1)

print("estilos gerados em", PASTA, sorted(os.listdir(PASTA)))
_ = escape  # (mantido para quem quiser editar rótulos com caracteres especiais)
