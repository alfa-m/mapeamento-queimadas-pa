# Script que baixa os focos recentes (INPE e, se houver chave, FIRMS) e gera os dados da camada "agora" do site
"""
Atualiza a camada "agora" do mapa: focos de queimadas no Pará nas últimas 24, 48 e 72 horas.

Fontes:
  - INPE BDQueimadas, arquivos diários (todos os satélites), sem necessidade de chave.
  - NASA FIRMS (VIIRS quase em tempo real), opcional: defina a variável de ambiente FIRMS_MAP_KEY.

Saídas (na pasta --saida, normalmente docs/data):
  - focos_atuais.geojson : um ponto por "local com fogo" (pixel de ~1 km) e faixa de idade (0-24 h, 24-48 h, 48-72 h),
                           juntando as detecções de todos os satélites polares que viram aquele local
  - resumo_atual.json    : números do painel (locais com fogo, satélite de referência, municípios, TI/UC)

Por que não contar detecções brutas: o mesmo fogo aparece uma vez por satélite (o INPE já inclui os VIIRS do
NOAA-20/21 e do S-NPP, que a NASA FIRMS também publica), e o VIIRS (pixel de 375 m) gera vários pontos para
um único incêndio. Por isso o painel mostra locais únicos e, para comparar com o histórico, o satélite de referência.

Usa arquivos gerados pelos notebooks e salvos na mesma pasta:
  para.geojson, celulas.geojson, areas_protegidas.geojson (opcional), referencia_diaria.json (opcional)

Uso:  python scripts/atualizar_focos_atuais.py --saida docs/data
Roda no GitHub Actions (ver .github/workflows/atualizar-focos.yml) e também no Colab (notebook 03).
"""
import argparse
import io
import json
import os
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests
from shapely.geometry import Point, shape
from shapely.strtree import STRtree

INPE_DIARIO = "https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv/diario/Brasil/focos_diario_br_{:%Y%m%d}.csv"
FIRMS_URL = "https://firms.modaps.eosdis.nasa.gov/api/area/csv/{key}/{fonte}/{bbox}/{dias}"
FIRMS_FONTES = ["VIIRS_SNPP_NRT", "VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT"]
SAT_REFERENCIA = "AQUA_M-T"
GEOESTACIONARIOS = ("GOES", "MSG")   # resolução baixa e detecções repetidas a cada 10-15 min
FAIXAS = [(24, "0-24 h"), (48, "24-48 h"), (72, "48-72 h")]
# nomes da NASA FIRMS -> nomes do INPE (os mesmos satélites)
FIRMS_PARA_INPE = {"VIIRS_SNPP": "NPP-375", "VIIRS_NOAA20": "NOAA-20", "VIIRS_NOAA21": "NOAA-21"}
TAM_LOCAL = 0.01   # graus (~1,1 km): detecções no mesmo pixel e na mesma faixa de idade viram um "local com fogo"


def dentro(df, para):
    """Mantém só os pontos dentro do polígono do Pará (e não só do retângulo envolvente)."""
    if df.empty:
        return df
    from shapely import contains_xy
    return df[contains_xy(para, df.lon.to_numpy(), df.lat.to_numpy())]


def baixa_inpe(agora, horas=72, sessao=requests):
    """Arquivos diários do INPE dos últimos dias, só o Pará (estado_id 15)."""
    partes = []
    for d in range(horas // 24 + 2):
        dia = (agora - timedelta(days=d)).date()
        r = sessao.get(INPE_DIARIO.format(dia), timeout=120)
        if r.status_code != 200:
            continue
        df = pd.read_csv(io.BytesIO(r.content))
        df = df[(df.estado_id == 15) | (df.estado.astype(str).str.upper().str.contains("PAR"))]
        partes.append(pd.DataFrame({
            "lat": df.lat.astype(float), "lon": df.lon.astype(float),
            "data_hora": pd.to_datetime(df.data_hora_gmt, utc=True),
            "satelite": df.satelite.astype(str).str.strip(),
            "municipio": df.municipio.astype(str).str.title(),
            "frp": pd.to_numeric(df.get("frp"), errors="coerce"),
            "fonte": "INPE",
        }))
    return pd.concat(partes, ignore_index=True) if partes else pd.DataFrame()


def baixa_firms(chave, para, dias=3, sessao=requests):
    """Focos VIIRS quase em tempo real da NASA FIRMS dentro do Pará."""
    minx, miny, maxx, maxy = para.bounds
    bbox = f"{minx:.2f},{miny:.2f},{maxx:.2f},{maxy:.2f}"
    partes = []
    for fonte in FIRMS_FONTES:
        r = sessao.get(FIRMS_URL.format(key=chave, fonte=fonte, bbox=bbox, dias=dias), timeout=120)
        if r.status_code != 200 or not r.text.startswith("latitude"):
            print(f"FIRMS {fonte}: sem dados ({r.status_code})")
            continue
        df = pd.read_csv(io.StringIO(r.text))
        if df.empty:
            continue
        hora = df.acq_time.astype(int).astype(str).str.zfill(4)
        partes.append(pd.DataFrame({
            "lat": df.latitude, "lon": df.longitude,
            "data_hora": pd.to_datetime(df.acq_date + " " + hora, format="%Y-%m-%d %H%M", utc=True),
            "satelite": FIRMS_PARA_INPE.get(fonte.replace("_NRT", ""), fonte.replace("_NRT", "")),
            "municipio": None, "frp": df.frp, "fonte": "NASA FIRMS",
        }))
    if not partes:
        return pd.DataFrame()
    return dentro(pd.concat(partes, ignore_index=True), para)


def limpo(v):
    """None no lugar de NaN/NA (NaN não é JSON válido e quebra o mapa no navegador)."""
    try:
        return None if pd.isna(v) else v
    except (TypeError, ValueError):
        return v


def carrega_geojson(caminho):
    if not os.path.exists(caminho):
        return None
    return json.load(open(caminho, encoding="utf-8"))["features"]


def atualiza(saida, agora=None, horas=72, chave_firms=None, sessao=requests):
    agora = agora or datetime.now(timezone.utc)
    para = shape(carrega_geojson(os.path.join(saida, "para.geojson"))[0]["geometry"])

    focos = dentro(baixa_inpe(agora, horas, sessao), para)
    if chave_firms:
        firms = baixa_firms(chave_firms, para, dias=max(1, horas // 24), sessao=sessao)
        # O INPE já publica os VIIRS: da FIRMS só entram satélites que não vieram no arquivo do INPE
        if len(firms) and len(focos):
            firms = firms[~firms.satelite.isin(set(focos.satelite))]
        focos = pd.concat([focos, firms], ignore_index=True)
    if focos.empty:
        focos = pd.DataFrame(columns=["lat", "lon", "data_hora", "satelite", "municipio", "frp", "fonte"])
    # o mesmo registro pode vir em dois arquivos diários
    focos = focos.assign(_x=focos.lon.round(3), _y=focos.lat.round(3), _t=focos.data_hora.dt.floor("min"))
    focos = focos.drop_duplicates(["satelite", "_x", "_y", "_t"]).drop(columns=["_x", "_y", "_t"])

    focos["idade_h"] = (pd.Timestamp(agora) - focos.data_hora).dt.total_seconds() / 3600
    focos = focos[(focos.idade_h >= 0) & (focos.idade_h <= horas)].copy()
    focos["faixa"] = pd.cut(focos.idade_h, [0] + [h for h, _ in FAIXAS], labels=[n for _, n in FAIXAS], include_lowest=True).astype(str)
    focos["geoestacionario"] = focos.satelite.str.upper().str.startswith(GEOESTACIONARIOS)

    # Terra Indígena / Unidade de Conservação
    focos["area_protegida"] = None
    areas = carrega_geojson(os.path.join(saida, "areas_protegidas.geojson"))
    if areas and len(focos):
        geoms = [shape(a["geometry"]) for a in areas]
        arvore = STRtree(geoms)
        for i, (x, y) in zip(focos.index, zip(focos.lon, focos.lat)):
            p = Point(x, y)
            for j in arvore.query(p):
                if geoms[j].contains(p):
                    props = areas[j]["properties"]
                    focos.at[i, "area_protegida"] = f"{props.get('tipo', '')}: {props.get('NAME', '')}"
                    break

    # Risco previsto da célula onde caiu o foco
    focos["risco_previsto"] = None
    celulas = carrega_geojson(os.path.join(saida, "celulas.geojson"))
    meta_path = os.path.join(saida, "grade_meta.json")
    if celulas and os.path.exists(meta_path) and len(focos):
        m = json.load(open(meta_path))
        lookup = {(c["properties"]["iy"], c["properties"]["ix"]): c["properties"].get("classe_risco") for c in celulas}
        ix = ((focos.lon - m["X0"]) // m["RES"]).astype(int)
        iy = ((m["Y1"] - focos.lat) // m["RES"]).astype(int)
        focos["risco_previsto"] = [lookup.get((a, b)) for a, b in zip(iy, ix)]

    # ---------- locais com fogo: um ponto por pixel de ~1 km e faixa, juntando os satélites polares ----------
    polares = focos[~focos.geoestacionario].copy()
    polares["_i"] = (polares.lat / TAM_LOCAL).round().astype(int)
    polares["_j"] = (polares.lon / TAM_LOCAL).round().astype(int)
    polares = polares.sort_values("idade_h")
    locais = (polares.groupby(["_i", "_j", "faixa"], observed=True, sort=False)
              .agg(lat=("lat", "mean"), lon=("lon", "mean"), idade_h=("idade_h", "min"), data_hora=("data_hora", "max"),
                   satelites=("satelite", lambda v: ", ".join(sorted(set(v)))), deteccoes=("satelite", "size"),
                   municipio=("municipio", lambda v: v.dropna().iloc[0] if v.notna().any() else None),
                   frp=("frp", "max"), area_protegida=("area_protegida", "first"), risco_previsto=("risco_previsto", "first"))
              .reset_index() if len(polares) else
              pd.DataFrame(columns=["_i", "_j", "faixa", "lat", "lon", "idade_h", "data_hora", "satelites", "deteccoes",
                                    "municipio", "frp", "area_protegida", "risco_previsto"]))

    # cada local conta uma vez em 72 h (a faixa mais recente)
    unicos = locais.sort_values("idade_h").drop_duplicates(["_i", "_j"])

    # ---------- resumo ----------
    ref = focos[focos.satelite.str.upper() == SAT_REFERENCIA]
    ontem = (agora - timedelta(days=1)).date()
    ref_path = os.path.join(saida, "referencia_diaria.json")
    media_hist = None
    if os.path.exists(ref_path):
        media_hist = json.load(open(ref_path)).get(str(agora.month))
    ordem = [n for _, n in FAIXAS]
    resumo = {
        "atualizado_em": agora.strftime("%Y-%m-%dT%H:%MZ"),
        "janela_horas": horas,
        "locais_com_fogo_24h": int((unicos.idade_h <= 24).sum()),
        "locais_com_fogo_72h": int(len(unicos)),
        "locais_com_fogo_por_faixa": locais.faixa.value_counts().reindex(ordem, fill_value=0).astype(int).to_dict(),
        "focos_24h_satelite_referencia": int((ref.idade_h <= 24).sum()),
        "focos_72h_satelite_referencia": int(len(ref)),
        "focos_ontem_satelite_referencia": int((ref.data_hora.dt.date == ontem).sum()),
        "media_historica_diaria_satelite_referencia_no_mes": media_hist,
        "deteccoes_72h_por_satelite": focos.satelite.value_counts().astype(int).to_dict(),
        "top_municipios_72h": unicos.municipio.dropna().value_counts().head(10).astype(int).to_dict(),
        "locais_72h_em_terra_indigena": int(unicos.area_protegida.fillna("").str.startswith("Terra").sum()),
        "locais_72h_em_unidade_conservacao": int(unicos.area_protegida.fillna("").str.startswith("Unidade").sum()),
        "locais_72h_em_celulas_risco_alto": int(unicos.risco_previsto.isin(["alto", "muito alto"]).sum()),
        "fontes": sorted(focos.fonte.unique().tolist()),
    }

    # GeoJSON enxuto: coordenadas com 3 casas (~100 m) e só as propriedades que o mapa usa
    feats = [{
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [round(float(r.lon), 3), round(float(r.lat), 3)]},
        "properties": {k: v for k, v in {
            "faixa": r.faixa, "idade_h": int(round(float(r.idade_h))), "satelites": r.satelites,
            "deteccoes": int(r.deteccoes), "municipio": limpo(r.municipio),
            "frp": None if pd.isna(r.frp) else round(float(r.frp), 1),
            "area_protegida": limpo(r.area_protegida), "risco_previsto": limpo(r.risco_previsto),
        }.items() if v is not None},
    } for r in locais.itertuples()]
    os.makedirs(saida, exist_ok=True)
    json.dump({"type": "FeatureCollection", "features": feats},
              open(os.path.join(saida, "focos_atuais.geojson"), "w", encoding="utf-8"),
              ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    json.dump(resumo, open(os.path.join(saida, "resumo_atual.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2, allow_nan=False)
    return focos, locais, resumo


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--saida", default="docs/data")
    ap.add_argument("--horas", type=int, default=72)
    a = ap.parse_args()
    _, _, r = atualiza(a.saida, horas=a.horas, chave_firms=os.environ.get("FIRMS_MAP_KEY") or None)
    print(json.dumps(r, ensure_ascii=False, indent=2))
