# O Brasil treme?
### Mapa temático da sismicidade brasileira (1724–2026)

**Integrantes do grupo**
- Tiago Henrique (23.2.8085)
- Luis Gustavo (23.2.8084)
- Eduardo E Gandra (23.2.8118)
- Lívia Gandra (23.2.8107)

![Mapa dos sismos no Brasil, 1724–2026](saida/mapa_sismos_brasil.png)

Este é o nosso trabalho para o exercício de criação de mapa temático da disciplina **Banco de Dados Geográficos**.

📄 [Versão em PDF entregue no Moodle](saida/Mapa_Tematico_Sismos_Brasil.pdf)

---

## Por que escolhemos este tema

Quase todo mundo acredita que no Brasil não tem terremoto, e decidimos testar essa ideia com dados. O país fica no meio da placa Sul-Americana, longe das bordas onde acontecem os grandes terremotos. Mesmo assim, o Brasil tem um catálogo oficial de sismos, mantido há décadas pelo Centro de Sismologia da USP.

Esse dado combina com a proposta do exercício por três motivos:
- é pouco conhecido do público;
- é atual: os registros vão até dezembro de 2026;
- cada sismo tem localização precisa, com latitude, longitude e profundidade.

## Os dados que usamos

- **Catálogo Sísmico Brasileiro (SISBRA), versão v2024May09**, do Centro de Sismologia da USP. Traz os sismos de 1720 a 2023 com data, coordenadas, profundidade, magnitude e categoria (histórico ou instrumental).
- **Serviço de dados sismológicos (FDSN) da USP.** Com ele completamos o catálogo com os eventos de janeiro de 2024 até 4 de dezembro de 2026, que ainda são preliminares.
- **Catálogo do USGS**, o serviço geológico dos Estados Unidos. Usamos os sismos de magnitude 5 ou mais nos países vizinhos e nos oceanos, só para dar contexto.
- **Malha das unidades da federação do IBGE**, para saber em qual estado cada sismo aconteceu.
- **Países do Natural Earth e limites de placas tectônicas de Bird (2003)**, para o mapa de fundo.

Antes de usar o catálogo da USP, conferimos a integridade dos arquivos com os códigos MD5 publicados junto com ele.

## Como preparamos os dados

1. **Seleção.** Usamos a versão "limpa" do catálogo, que deixa de fora quatro tipos de registro:
   - eventos duvidosos;
   - eventos repetidos;
   - sismos dos Andes que foram apenas sentidos no Brasil;
   - localizações com erro acima de 100 km.
2. **Padronização.** Juntamos o catálogo com os eventos de 2024–2026 usando os mesmos campos. Valores que no catálogo significam "sem informação", como profundidade 0,0, viraram nulos.
3. **Junção espacial.** Com um teste de ponto-em-polígono, descobrimos em qual estado cai cada epicentro. Os que ficaram fora de todos os estados foram classificados como *mar (até 370 km da costa)*, *país vizinho* ou *oceano*.
4. **Filtro.** No mapa ficaram os **2.451 sismos com magnitude ≥ 2,5** em terra ou no mar até 370 km da costa. Abaixo desse valor, o registro depende demais de haver estações sismográficas por perto.
5. **Classes.**
   - Magnitude: 2,5–2,9 · 3,0–3,9 · 4,0–4,9 · 5,0–5,9 · ≥ 6,0.
   - Profundidade do foco: rasa (< 70 km), intermediária (70–300 km) e profunda (≥ 300 km).
6. **Profundidade ausente.** 86% dos sismos não têm a profundidade calculada.
   - A leste de 68° O, os focos com profundidade conhecida têm mediana de apenas 2 km. Por isso tratamos os sem profundidade dessa região como rasos presumidos.
   - No extremo oeste (Acre e oeste do Amazonas) há sismos de todas as profundidades. Lá deixamos como "não informada".
7. **Agregação por estado.** Contamos os sismos rasos de cada UF e calculamos a densidade por 100 mil km². Calculamos as áreas na projeção equivalente de Albers e comparamos com as áreas oficiais do IBGE: a diferença ficou abaixo de 0,01%.
8. **Contexto.** Dos sismos do USGS, usamos só os que estão fora do território brasileiro, para nenhum evento aparecer duas vezes.

### Atributos e domínios

| Atributo | Significado | Domínio |
|---|---|---|
| fonte | catálogo de origem | SISBRA (CLEAN) · FDSN-USP 2024–2026 (preliminar) |
| data e ano | quando ocorreu | 1724 a 2026 (datas antigas podem ser incompletas) |
| latitude e longitude | epicentro | graus decimais (SIRGAS 2000) |
| profundidade | profundidade do foco | km; nulo quando não informada |
| classe de profundidade | categoria usada no mapa | rasa · rasa presumida · intermediária · profunda · não informada |
| magnitude | tamanho do sismo | 2,5 a 6,6 (mb e mR, consideradas equivalentes) |
| classe de magnitude | categoria usada no mapa | 2,5–2,9 · 3,0–3,9 · 4,0–4,9 · 5,0–5,9 · ≥ 6,0 |
| período | como o sismo foi registrado | histórico (por relatos) · instrumental (por sismógrafos) |
| situação | onde fica o epicentro | terra (UF) · mar (até 370 km da costa) |
| UF | estado do epicentro | 27 siglas do IBGE |

## Formas de representação que testamos

Antes de chegar ao mapa final, desenhamos os mesmos dados de oito formas diferentes para comparar o que cada uma mostra e o que esconde:

![Oito formas de representar os mesmos dados](saida/experimentos_formas_de_representacao.png)

| # | Forma | O que mostra bem | O que esconde |
|---|---|---|---|
| 1 | Pontos simples, como no exemplo do Metallica | onde ocorreu cada sismo | todos parecem iguais e se sobrepõem |
| 2 | Símbolos proporcionais à magnitude | os sismos mais fortes | a profundidade |
| 3 | Cor pela profundidade | os sismos profundos do Acre | a diferença de magnitude |
| 4 | **Tamanho + cor** | magnitude e profundidade juntas | exige uma legenda dupla |
| 5 | Mapa de calor (kernel) | as zonas mais ativas | os eventos isolados; depende da largura de banda |
| 6 | Grade hexagonal | contagens em áreas iguais | o padrão muda com o tamanho do hexágono |
| 7 | Coroplético por contagem | usa unidades conhecidas | favorece os estados grandes (MG, MT, PA) |
| 8 | **Coroplético por densidade** | corrige pela área: RN e CE se destacam | onde, dentro do estado, os sismos ocorrem |

Escolhemos a forma 4 para o mapa principal e a forma 8 para o mapa de detalhe. Também acrescentamos um perfil vertical, porque nenhuma forma vista de cima consegue mostrar a profundidade dos sismos do Acre.

## O mapa final

- **Projeção:** Policônica SIRGAS 2000 (EPSG:5880), a mesma que o IBGE usa nos mapas do Brasil.
- **Cor:** profundidade do foco, numa escala de um só matiz que vai do claro (raso) ao escuro (profundo).
- **Tamanho:** magnitude, com círculos graduados. Os maiores ficam por baixo, para não esconder os menores.
- **Contexto em cinza:** os sismos dos Andes desenham o limite entre as placas de Nazca e Sul-Americana. A fossa de subducção aparece com triângulos do lado da placa que fica por cima.
- **Detalhe por estado:** densidade de sismos rasos por 100 mil km².
- **Perfil A–A’:** um corte de profundidade na latitude do Acre, mostrando a placa de Nazca mergulhando sob o continente.
- **Destaques:** sete eventos marcantes estão anotados no mapa.

## O que o mapa mostra

**Sim, o Brasil treme, mas pouco e quase sempre de leve.** Dos 2.451 sismos mapeados, 91% têm magnitude menor que 4. São abalos rasos, típicos da sismicidade *intraplaca*: a pressão que vem das bordas da placa se acumula e é liberada em falhas antigas da crosta.

**Onde treme mais.** Em números absolutos lideram:
- Minas Gerais: 405 sismos;
- Mato Grosso: 243;
- Pará: 230;
- Ceará: 221;
- Rio Grande do Norte: 206.

Quando dividimos pela área, o Nordeste setentrional se destaca. Ceará e Rio Grande do Norte somam 19% dos sismos em terra, em só 2,4% do território. O RN chega a 390 sismos rasos por 100 mil km², 2,6 vezes o Ceará e mais de 5 vezes Minas Gerais. O Sul concentra só 3% dos eventos em terra. No mar, a maioria está em frente ao Rio de Janeiro e a São Paulo.

**Os maiores são profundos, e não são "brasileiros".** As maiores magnitudes do território estão na divisa entre Acre e Amazonas. São 45 sismos entre 356 e 661 km de profundidade, com magnitude de até 6,6 (20/01/2024). Eles não acontecem na placa Sul-Americana, mas dentro da placa de Nazca, que mergulha sob o continente a partir da fossa Peru–Chile.

O perfil mostra como isso funciona:
- os focos descem até cerca de 175 km sob o Peru;
- entre 175 e 500 km quase não há sismos;
- eles reaparecem por volta de 600 km sob o Acre.

Por serem tão profundos, esses sismos raramente são sentidos.

**Mesmo assim, há sismos rasos fortes:**
- **Serra do Tombador (MT), 31/01/1955, magnitude 6,3:** o maior sismo raso em terra do catálogo.
- **Mar em frente ao Espírito Santo, 01/03/1955, magnitude 6,1.**
- **Itacarambi (MG), 2007, magnitude 4,8:** causou a primeira morte registrada por sismo no país. Mostra que uma magnitude moderada também pode fazer estrago quando o foco é raso e as casas são frágeis.

Para comparar: desde 1724, o catálogo soma 22 sismos rasos de magnitude ≥ 5 no território e na faixa marítima. Só entre 1973 e 2026, a região dos Andes e dos oceanos que aparece no mapa teve 6.213.

## Limitações

- **O mapa mostra onde houve registro, e não só onde houve sismo.** 93% dos eventos são posteriores a 1970 e 52% a 2010, por causa da expansão das redes sismográficas. Os sismos históricos foram localizados por relatos e aparecem onde já havia população.
- **As magnitudes vêm de métodos diferentes.** O catálogo considera as escalas mb e mR equivalentes.
- **Os eventos de 2024 a 2026 ainda são preliminares.**
- **A faixa de 370 km é só uma aproximação da Zona Econômica Exclusiva.** Medimos a partir da linha de costa, e não das linhas de base oficiais.

## Ferramentas

- **Processamento e mapa:** fizemos em Python, com pandas, NumPy e Matplotlib. Implementamos as projeções, o teste de ponto-em-polígono e o cálculo de áreas, e validamos os resultados com os valores oficiais do IBGE.
- **QGIS:** os dados tratados estão em GeoJSON. Deixamos estilos prontos para abrir as camadas no QGIS com a mesma simbologia do mapa.

## Referências

- Centro de Sismologia da USP. *Boletim Sísmico Brasileiro — SISBRA v2024May09*. https://moho.iag.usp.br/eq/bulletin/
- Assumpção, M. et al. (2014). Intraplate seismicity in Brazil. In: Talwani, P. (ed.), *Intraplate Earthquakes*. Cambridge University Press.
- Bianchi, M. B. et al. (2018). The Brazilian Seismographic Network (RSBR): improving seismic monitoring in Brazil. *Seismological Research Letters*, 89(2A), 452–457.
- Bird, P. (2003). An updated digital model of plate boundaries. *Geochemistry, Geophysics, Geosystems*, 4(3), 1027.
- U.S. Geological Survey. *ANSS Comprehensive Earthquake Catalog (ComCat)*.
- IBGE. *Malhas territoriais e API de localidades*.
- Natural Earth. *Admin 0 – Countries, 1:50m*.
- Snyder, J. P. (1987). *Map Projections: A Working Manual*. USGS Professional Paper 1395.
- Fonte tipográfica Fira Sans (SIL Open Font License 1.1).
