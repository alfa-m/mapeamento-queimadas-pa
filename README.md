# Mapeamento de focos de incêndio no Pará

**Capstone · Future Tech Leaders Brasil · Space Tech Bootcamp 2026**

Mostra **o que está queimando agora**, **o histórico** e **o risco previsto para o próximo mês** nos focos de incêndio do Pará. Usa dados abertos de satélite (INPE, NASA, MapBiomas, ERA5-Land, MODIS e Sentinel-2), Machine Learning (LightGBM) e visão computacional (U-Net no Sentinel-2 para fogo ativo e cicatrizes recentes).

**Mapa web:** `https://alfa-m.github.io/mapeamento-queimadas-pa/`

## Resultados: o que os dados contam

### 1. O problema

O Pará está entre os estados com mais focos de calor do Brasil todos os anos. Os dados são públicos, mas chegam como milhões de pontos soltos, que mostram o que já queimou e não dizem onde vai queimar. A pergunta deste projeto é: **dá para apontar, com um mês de antecedência, onde o fogo vai aparecer no Pará?**

### 2. Os dados

- **1.026.362 focos do INPE** (satélite de referência) no Pará entre jan/2003 e nov/2026, somados numa grade de **10.497 células de ~11 km**.
- **5,8 milhões de focos VIIRS** (NASA FIRMS, 375 m) para checar o INPE. As duas séries mensais andam juntas
  (**correlação de Spearman de 0,99**). O VIIRS vê cerca de 7 vezes mais focos porque o pixel dele é menor.
- Para cada célula e mês: clima (ERA5-Land e CHIRPS), vegetação (NDVI MODIS), uso do solo (MapBiomas), desmatamento (PRODES 2008–2025 e DETER), estradas (OpenStreetMap) e áreas protegidas (WDPA, que reúne os dados da FUNAI e do CNUC). São **51 variáveis** em **1,6 milhão de linhas** célula × mês.

![INPE x VIIRS](docs/img/inpe_x_viirs.png)

### 3. O que foi encontrado

**O fogo tem época.** De agosto a novembro saem **83% de todos os focos** do ano. De fevereiro a maio quase não há fogo.

**Há anos muito piores que outros.** Os picos foram 2004 (74.208 focos), 2005, 2007, 2010 e 2024 (56.061). Os anos de 2023 e 2024 foram de seca extrema e serviram de teste para o modelo.
Em 2026 o fogo voltou com força fora de época: outubro (12.455) foi o maior outubro da série e novembro (14.582), o segundo maior novembro, e o ano já soma **38.756 focos** de janeiro a novembro, 147% a mais que no mesmo período de 2025 (15.660).

![Focos por ano e por mês](docs/img/focos_por_ano_e_mes.png)

**O fogo também tem endereço.** Ele se concentra no sul do estado (região do Xingu e da BR-163) e no nordeste. Os municípios com mais focos por ano (média desde 2012) são **São Félix do Xingu (3.301)**, **Altamira (3.154)** e **Novo Progresso (1.867)**.

![Média anual de focos por célula](docs/img/mapa_historico.png)

### 4. A previsão: onde o fogo deve aparecer no mês que vem

Um modelo **LightGBM** estima, para cada célula, a probabilidade de haver pelo menos um foco no mês seguinte. Ele foi treinado com 2012–2021, ajustado em 2022 e testado em **2023–2024**, dois anos que ele nunca viu.

| Teste 2023–2024 | LightGBM | Baseline (média histórica do mês) |
|---|---|---|
| PR-AUC | **0,681** | 0,583 |
| ROC-AUC | **0,948** | 0,910 |
| Recall | **0,71** | – |
| Precisão | 0,57 | – |
| F1 | 0,63 | – |

Em palavras: **de cada 10 células que tiveram fogo, o modelo tinha apontado 7 no mês anterior**, e mais da metade dos alertas se confirmou. O ganho sobre a média histórica apareceu nos dois anos de teste (PR-AUC 0,695 contra 0,580 em 2023; 0,668 contra 0,572 em 2024).Um segundo modelo (LightGBM Poisson) estima quantos focos esperar e erra menos que a média histórica (MAE de 0,38 contra 0,44 focos por célula e mês).

![Curvas do modelo no teste](docs/img/modelo_teste.png)

**Por que LightGBM?** Na validação cruzada temporal (2017–2022), ele empatou com o Random Forest (PR-AUC média 0,612 contra 0,607) e ficou à frente da Regressão Logística (0,577) e da climatologia (0,537). Foi escolhido por treinar em cerca de 1 a 2 minutos por ano de validação, contra cerca de 4,5 minutos do Random Forest.

**O que o modelo aprendeu (SHAP).** O que mais pesa é o histórico do lugar (há quantos meses a célula não queima e quanto ela costuma queimar naquele mês), a época do ano, o fogo na vizinhança, a cobertura de floresta e a chuva. O desmatamento recente (PRODES e DETER) teve importância baixa. Uma hipótese é que o histórico de fogo da célula já carregue essa informação.

![Importância SHAP](docs/img/shap.png)

**Previsão para novembro de 2026:** cerca de **9.900 focos** no Pará (satélite de referência). Os municípios com mais focos esperados são **Portel (592)**, **Uruará (527)** e **Pacajá (513)**. As células de risco alto ou muito alto são 19% do estado.

![Risco previsto para nov/2026](docs/img/previsao_2026_11.png)

### 5. Novembro de 2026: previsto x observado

Novembro terminou com **14.582 focos** no Pará (INPE, satélite de referência). É o segundo maior novembro desde 2003, atrás só de 2004 (15.953), e fica 80% acima da média de novembro de 2003–2025 (8.115).

| Novembro de 2026 | Previsto | Observado |
|---|---|---|
| **Pará** | ~9.900 | **14.582** |
| Portel | 592 (1º da previsão) | 1.250 |
| Almeirim | 358 (6º) | 1.231 |
| Pacajá | 513 (3º) | 792 |
| Prainha | 395 (4º) | 726 |
| Uruará | 527 (2º) | 645 |

**O modelo acertou onde, mas errou quanto.** Os 5 municípios com mais focos em novembro estavam todos entre os 6 primeiros da previsão. Já o total ficou 32% abaixo do observado: o modelo previu um novembro acima da média (~9.900 contra 8.115), mas não um mês tão extremo. Uma hipótese é que a seca de 2026 esteja fora do que o modelo viu no treino (2012–2021), e por isso a contagem esperada deve ser lida como um piso em anos extremos.

![Previsto x observado em nov/2026](docs/img/novembro_2026_previsto_x_observado.png)

*Fonte do observado:* totais do INPE (Programa Queimadas) publicados pela Agência Brasil em 01/12/2026. Os notebooks ainda não foram rodados de novo com novembro: a avaliação por célula e a previsão de dezembro ficam para a próxima execução dos notebooks 01 a 03.

### 6. Agora: a previsão bate com o que está queimando?

O mapa web mostra os focos das últimas 72 horas (todos os satélites do INPE), atualizados a cada 6 horas pelo GitHub Actions. Na execução de 29/11/2026, por exemplo:

- **3.001 locais com fogo em 24 h** e 7.194 em 72 h (pixels de ~1 km, juntando os satélites polares);
- **79% desses locais** estavam em células que o modelo classificou como risco alto ou muito alto, que cobrem só 19% do estado;
- **8 dos 10 municípios** com mais fogo nas 72 h estavam no top 10 da previsão de novembro (Almeirim, Uruará, Prainha, Portel, Pacajá, Mojuí dos Campos, Placas e Santarém).

É uma checagem de 3 dias, não uma avaliação formal, mas vai na direção do resultado do teste.

### 7. Visão computacional: ver o fogo a 20 m

Os focos têm pixels de 375 m a 1 km. Para ver a forma do fogo, uma **U-Net** classifica cada pixel de 20 m de imagens **Sentinel-2** em fogo ativo, cicatriz recente ou fundo. Ela foi treinada com 587 recortes (2019–2022) e testada em 154 recortes de 2024, em regiões que nunca viu.

| Teste 2024 (rótulos automáticos) | IoU | F1 |
|---|---|---|
| Cicatriz recente | **0,833** | 0,909 |
| Fogo ativo | **0,763** | 0,866 |

Comparando com os focos do mesmo dia, **80% dos focos do INPE** caem a até 1 km de fogo ou cicatriz marcados pela U-Net, e 70% dos pixels de fogo da U-Net estão a até 750 m de um foco VIIRS.

![Exemplos da U-Net no teste](docs/img/unet_exemplos_teste.png)

### 8. Limitações

- **Foco não é incêndio.** Um foco é um pixel quente visto pelo satélite. Um incêndio grande gera vários focos, e nuvens escondem focos.
- **A previsão é de um mês e por célula de ~11 km.** Ela diz onde o fogo é provável, não quando nem quem acende. O recall de 0,71 significa que 3 em cada 10 células com fogo não foram apontadas.
- **A contagem prevista subestima anos extremos.** Em novembro de 2026 o modelo previu ~9.900 focos e o INPE registrou 14.582.
- **Os rótulos da U-Net são automáticos** (índices SWIR + VIIRS). A revisão manual de uma amostra ainda não foi feita, então as métricas medem a concordância com esses rótulos, não com a verdade de campo.
- **Nuvens confundem a U-Net.** Na cena de demonstração de 21/11/2026, parte do "fogo ativo" está dentro de nuvens, onde não pode haver fogo visível. A camada do Sentinel-2 no mapa deve ser lida como experimental.
- **Algumas fontes têm cobertura limitada.** O PRODES por célula cobre 2008–2025 e o MapBiomas usado vai até 2023 (os anos seguintes repetem 2023). As áreas protegidas vêm do WDPA porque os servidores da FUNAI e do MMA não responderam.

![U-Net na cena de 21/11/2026](docs/img/unet_cena_2026_11_21.png)

## Estrutura

```
mapeamento-queimadas-pa/
├── notebooks/
│   ├── 01_dados_e_eda.ipynb                     # grade de 0,1°, focos INPE, EDA, SARIMA, clima, NDVI, uso do solo, PRODES/DETER, estradas, TI/UC, FIRMS
│   ├── 02_modelo.ipynb                          # features, validação temporal, LightGBM, SHAP, previsão, base célula × mês
│   ├── 03_visao_atual_e_mapa.ipynb              # focos das últimas 72 h, mapa interativo, dados do site
│   └── 04_visao_computacional_sentinel2.ipynb   # U-Net 3 classes no Sentinel-2: fogo ativo, cicatriz recente, fundo (GPU)
├── scripts/
│   ├── atualizar_focos_atuais.py                # baixa os focos recentes (INPE + NASA FIRMS opcional)
│   └── requirements-atualizacao.txt
├── docs/                                        # site do GitHub Pages
│   ├── index.html                               # mapa web (MapLibre GL)
│   ├── img/                                     # figuras dos resultados (saídas dos notebooks)
│   └── data/                                    # gerado pelos notebooks e pelo GitHub Actions
├── .github/workflows/atualizar-focos.yml        # atualiza docs/data a cada 6 h
└── requirements.txt
```

## Como rodar (Google Colab)

| Notebook | Abrir no Colab | Tempo aprox. |
|---|---|---|
| 01 · Dados e EDA | [![Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/alfa-m/mapeamento-queimadas-pa/blob/main/notebooks/01_dados_e_eda.ipynb) | 40–70 min |
| 02 · Modelo | [![Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/alfa-m/mapeamento-queimadas-pa/blob/main/notebooks/02_modelo.ipynb) | 15–30 min |
| 03 · Visão atual e mapa | [![Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/alfa-m/mapeamento-queimadas-pa/blob/main/notebooks/03_visao_atual_e_mapa.ipynb) | 2–5 min |
| 04 · Visão computacional (GPU) | [![Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/alfa-m/mapeamento-queimadas-pa/blob/main/notebooks/04_visao_computacional_sentinel2.ipynb) | 60–90 min |

1. **Earth Engine:** registre um projeto do Google Cloud para uso não comercial em https://code.earthengine.google.com/register e defina o ID em `GEE_PROJECT` (ver [Configuração](#configuração)). Os notebooks 01 e 04 usam esse ID.
2. Rode os notebooks **na ordem**. Eles salvam tudo no seu Google Drive, em `MyDrive/focos_para/`.
3. **NASA FIRMS (opcional):** peça uma chave em https://firms.modaps.eosdis.nasa.gov/api/map_key/ e salve nos *Secrets* do Colab como `FIRMS_MAP_KEY`.
4. No notebook 04, use **Ambiente de execução → Alterar o tipo → GPU T4**.

## Configuração

Os caminhos e IDs vêm de variáveis de ambiente. Se uma variável não estiver definida, vale o padrão da tabela. No Colab, defina numa célula antes da célula **CONFIGURAÇÃO**, por exemplo `%env GEE_PROJECT=meu-projeto`, ou edite o padrão direto na célula.

| Variável | Notebooks | Padrão | Para que serve |
|---|---|---|---|
| `GEE_PROJECT` | 01, 04 | `seu-projeto-gee` | ID do projeto do Google Cloud registrado no Earth Engine |
| `DATA_DIR` | 01–04 | `/content/drive/MyDrive/focos_para` (Colab com Drive), `focos_para` (fora do Colab) | pasta onde os dados, modelos e o site são salvos |
| `USAR_DRIVE` | 01–04 | `1` | `0` não monta o Google Drive e usa `/content/focos_para` |
| `MAPBIOMAS_ASSET` | 01 | coleção 9 do MapBiomas | asset do MapBiomas no Earth Engine (troque se sair coleção nova) |
| `FIRMS_MAP_KEY` | 01, 03 | sem chave | chave da NASA FIRMS (opcional; também lida dos *Secrets* do Colab) |
| `PUBLICAR_HF` | 02, 04 | `0` | `1` publica a base (02) ou os pesos da U-Net (04) no Hugging Face |
| `HF_TOKEN` | 02, 04 | sem token | token de escrita do Hugging Face (ou nos *Secrets* do Colab) |
| `HF_DATASET_REPO` | 02 | `focos-incendio-para-celula-mes` | nome do dataset no Hugging Face |
| `HF_MODEL_REPO` | 04 | `unet-sentinel2-fogo-para` | nome do repositório do modelo no Hugging Face |

## Publicar o mapa (GitHub Pages)

1. Copie o conteúdo de `MyDrive/focos_para/site/data/` (ou do `site.zip` baixado no notebook 03) para `docs/data/`.
2. No GitHub: **Settings → Pages → Branch `main`, pasta `/docs`**.
3. Para a atualização automática: **Settings → Actions → General → Workflow permissions → Read and write**. Se tiver a chave do FIRMS, crie o secret `FIRMS_MAP_KEY` em **Settings → Secrets and variables → Actions**.
4. O workflow `atualizar-focos.yml` roda a cada 6 horas (ou manualmente na aba **Actions**).

## Dados

| Dado | Fonte | Uso |
|---|---|---|
| Focos de queimadas (satélite de referência e todos os satélites) | [INPE BDQueimadas](https://terrabrasilis.dpi.inpe.br/queimadas/portal/) | alvo do modelo, histórico, visão atual |
| Focos VIIRS 375 m (histórico e quase em tempo real) | [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/) | validação cruzada, feature, guia da U-Net, visão atual |
| Desmatamento | INPE PRODES (2008–2025) e DETER (TerraBrasilis) | desmatamento anual e alertas mensais |
| Clima mensal | ERA5-Land (`ECMWF/ERA5_LAND/MONTHLY_AGGR`) e CHIRPS (`UCSB-CHG/CHIRPS/PENTAD`) | chuva, temperatura, umidade, vento, solo, déficit hídrico |
| NDVI | MODIS `MOD13Q1` (250 m) | estado da vegetação |
| Uso e cobertura | MapBiomas Coleção 9 | % floresta, pastagem, agricultura, perda de floresta |
| Imagens | Sentinel-2 MSI L2A + Cloud Score+ | entrada da U-Net |
| Áreas protegidas | WDPA, que reúne os dados da FUNAI (Terras Indígenas) e do MMA/ICMBio (CNUC); os servidores da FUNAI e do MMA são tentados primeiro | % da célula, focos em TI/UC |
| Estradas | OpenStreetMap (Geofabrik) | distância e densidade de estradas |
| Limites | IBGE | estado e municípios |

Todos os dados são públicos. O notebook 02 gera a base processada (célula × mês) com dicionário de dados, pronta para o Zenodo ou o Hugging Face.

## Métodos (resumo)

- **Grade:** células de 0,1° (~11 km) alinhadas ao ERA5-Land.
- **Modelo de risco:** LightGBM prevê a probabilidade de ≥ 1 foco no mês seguinte (e um LightGBM Poisson, a contagem). Comparado com climatologia, Regressão Logística e Random Forest. Período 2012–2024: treino 2012–2021, validação 2022, teste 2023–2024, com validação cruzada *rolling origin*. Métricas: PR-AUC, ROC-AUC, precisão, recall, F1, MAE e RMSE. Interpretação com SHAP.
- **Série temporal:** SARIMA do total mensal do estado contra o baseline "mesmo mês do ano anterior".
- **Visão computacional:** U-Net (encoder ResNet-34) classifica cada pixel de 20 m de recortes Sentinel-2 em fogo ativo, cicatriz recente ou fundo. Rótulos gerados por índices SWIR (regra de Murphy et al. 2016 adaptada + dNBR) combinados com focos VIIRS do mesmo dia (anotação automática; revisão manual de uma amostra é opcional). Avaliação por IoU e F1 em regiões (blocos de 1°) e datas fora do treino, e comparação com o FIRMS e o INPE. O resultado vira uma camada de 10–20 m no mapa.

## Reprodutibilidade

As sementes aleatórias são fixas (`SEED = 42`). Os períodos e parâmetros ficam na célula **CONFIGURAÇÃO** de cada notebook.
Os modelos treinados são salvos em `MyDrive/focos_para/modelos/`.

## Trabalhos futuros

- Revisão manual de uma amostra dos rótulos da U-Net e máscara de nuvem mais rígida na camada do mapa.
- Detecção de fogo ativo com **GOES-19** (a cada 10 min, ~2 km) e modelos de séries temporais de imagens (ConvLSTM).
- Sentinel-1 (radar) para mapear cicatrizes sob nuvens.

## Referências

- Aragão, L. E. O. C. et al. (2018). 21st Century drought-related fires counteract the decline of Amazon deforestation carbon emissions. *Nature Communications*, 9, 536.
- Fonseca, M. G. et al. (2019). Effects of climate and land-use change scenarios on fire probability during the 21st century in the Brazilian Amazon. *Global Change Biology*, 25(9). doi:10.1111/gcb.14709
- Pereira, G. H. A. et al. (2021). Active fire detection in Landsat-8 imagery: a large-scale dataset and a deep-learning study. *ISPRS Journal of Photogrammetry and Remote Sensing*, 178.
- Jain, P. et al. (2020). A review of machine learning applications in wildfire science and management. *Environmental Reviews*, 28(4).
- Murphy, S. W. et al. (2016). HOTMAP: Global hot target detection at moderate spatial resolution. *Remote Sensing of Environment*, 177.
- Ronneberger, O., Fischer, P., Brox, T. (2015). U-Net: Convolutional Networks for Biomedical Image Segmentation. *MICCAI*.
- Schroeder, W. et al. (2014). The New VIIRS 375 m active fire detection data product. *Remote Sensing of Environment*, 143, 85–96.

## Licença

Os dados seguem as licenças das fontes originais.
