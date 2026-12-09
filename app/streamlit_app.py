from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import streamlit as st
from src import config

st.set_page_config(page_title="PNCP | Controladoria", page_icon="📊", layout="wide")


def obter_chave_hmac() -> str:
    chave = os.environ.get("PNCP_HMAC_KEY", "").strip()
    if not chave:
        try:
            chave = str(st.secrets.get("PNCP_HMAC_KEY", "")).strip()
        except Exception:
            chave = ""
        if chave:
            os.environ["PNCP_HMAC_KEY"] = chave
    if not chave:
        st.error("Configure PNCP_HMAC_KEY em .env (local) ou nos Secrets (Streamlit Cloud).")
        st.stop()
    return chave


CHAVE_HMAC = obter_chave_hmac()
from src import metricas, montar_tabelas


def garantir_base_atualizada() -> int:
    manifesto_path = config.PASTA_PROCESSED / "manifesto.json"
    base_path = config.PASTA_PROCESSED / "base_analitica.csv"
    chave_id = hashlib.sha256(CHAVE_HMAC.encode("utf-8")).hexdigest()
    manifesto = {}
    if manifesto_path.exists():
        manifesto = json.loads(manifesto_path.read_text(encoding="utf-8"))
    if not base_path.exists() or manifesto.get("hmac_key_id") != chave_id:
        montar_tabelas.main()
        manifesto = json.loads(manifesto_path.read_text(encoding="utf-8"))
    if manifesto.get("hmac_key_id") != chave_id:
        raise RuntimeError("A base tratada não corresponde à chave de pseudonimização configurada.")
    return manifesto_path.stat().st_mtime_ns


@st.cache_data(show_spinner="Carregando a base analítica comum…")
def obter_base(_versao: int):
    return metricas.carregar_base_analitica()


try:
    versao_base = garantir_base_atualizada()
    df_base = obter_base(versao_base)
except Exception as erro:
    st.error(f"Não foi possível preparar a base analítica: {erro}")
    st.stop()


def moeda(valor: float | int | None) -> str:
    if valor is None:
        return "—"
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def percentual(valor: float | int | None) -> str:
    if valor is None:
        return "—"
    return f"{valor:.2f}%".replace(".", ",")


st.title("Contratações públicas federais")
st.caption("PNCP · exercício 2025 · valores homologados e economia estimada")

with st.sidebar:
    st.header("Filtros")
    regioes = sorted(df_base["regiao"].dropna().unique().tolist())
    perfis = sorted(df_base["perfil_gasto"].dropna().unique().tolist())
    modalidades = sorted(df_base["nome_modalidade"].dropna().unique().tolist())
    regiao_sel = st.multiselect("Região", regioes)
    perfil_sel = st.multiselect("Perfil do gasto", perfis)
    modalidade_sel = st.multiselect("Modalidade", modalidades)
    datas = df_base["data_publicacao"].dropna()
    if not datas.empty:
        periodo = st.date_input("Período de publicação", (datas.min().date(), datas.max().date()))
    else:
        periodo = ()

df = df_base.copy()
if regiao_sel:
    df = df[df["regiao"].isin(regiao_sel)]
if perfil_sel:
    df = df[df["perfil_gasto"].isin(perfil_sel)]
if modalidade_sel:
    df = df[df["nome_modalidade"].isin(modalidade_sel)]
if isinstance(periodo, tuple) and len(periodo) == 2:
    df = df[df["data_publicacao"].dt.date.between(periodo[0], periodo[1])]

kpis = metricas.calcular_kpis_principais(df)
st.markdown("#### Indicadores do recorte")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Volume homologado", moeda(kpis["volume_homologado"]))
c2.metric("Estimado comparável", moeda(kpis["valor_estimado_comparavel"]))
c3.metric("Economia nominal", moeda(kpis["economia_rs"]))
c4.metric("Economia percentual", percentual(kpis["economia_pct"]))
c5, c6, c7, c8 = st.columns(4)
c5.metric("Itens comparáveis", percentual(kpis["pct_itens_comparaveis"]))
c6.metric("Concentração Top 10", percentual(kpis["concentracao_top10_pct"]))
c7.metric("Ciclo médio", f'{kpis["tempo_medio_ciclo"]:.1f} dias'.replace(".", ",") if kpis["tempo_medio_ciclo"] is not None else "—")
c8.metric("Itens válidos", f'{kpis["qtd_itens_validos"]:,}'.replace(",", "."))

st.divider()
tab_resumo, tab_economia, tab_fornecedores, tab_modalidades, tab_ciclo, tab_regiao, tab_perfil = st.tabs(
    ["Visão geral", "Economia", "Fornecedores", "Modalidades", "Ciclo", "Região", "Perfil do gasto"]
)

with tab_resumo:
    left, right = st.columns(2)
    mensal = (df.dropna(subset=["data_publicacao"]).assign(mes=lambda x: x["data_publicacao"].dt.to_period("M").astype(str))
              .groupby("mes", as_index=False)["valor_total_homologado"].sum().sort_values("mes"))
    left.subheader("Volume homologado por mês")
    left.bar_chart(mensal, x="mes", y="valor_total_homologado", color="#2f6b3d")
    perfil = metricas.tabela_perfil_gasto(df)
    right.subheader("Volume por perfil de gasto")
    right.bar_chart(perfil, x="perfil_gasto", y="volume_homologado", color="#729b4b")
    st.caption("A seleção de filtros afeta todos os cartões, gráficos e tabelas.")

with tab_economia:
    st.subheader("Economia calculada apenas nos itens comparáveis")
    st.dataframe(metricas.tabela_modalidades(df), width="stretch", hide_index=True)
    st.info("Economia estimada = valor total estimado menos valor homologado. Não representa economia financeira efetivamente realizada.")

with tab_fornecedores:
    st.subheader("10 maiores fornecedores por volume homologado")
    st.dataframe(metricas.tabela_top10_fornecedores(df), width="stretch", hide_index=True)
    st.caption("Pessoas físicas são exibidas como 'Pessoa física'; o identificador é pseudonimizado com HMAC-SHA256.")

with tab_modalidades:
    mod = metricas.tabela_modalidades(df)
    left, right = st.columns([1, 1.4])
    left.bar_chart(mod, x="nome_modalidade", y="volume_homologado", color="#2f6b3d")
    right.dataframe(mod, width="stretch", hide_index=True)

with tab_ciclo:
    ciclo = metricas.tabela_ciclo_orgaos(df, min_ciclos=5)
    st.subheader("Tempo médio entre publicação e homologação")
    st.caption("Órgãos com pelo menos cinco ciclos válidos; ordenados do ciclo mais longo para o mais curto.")
    st.dataframe(ciclo, width="stretch", hide_index=True)

with tab_regiao:
    regional = metricas.tabela_regional(df)
    left, right = st.columns([1, 1.4])
    left.bar_chart(regional.head(15), x="uf_sigla", y="volume_homologado", color="#2f6b3d")
    right.dataframe(regional, width="stretch", hide_index=True)

with tab_perfil:
    perfil["participacao_pct"] = perfil["participacao_pct"].map(percentual)
    perfil["volume_homologado"] = perfil["volume_homologado"].map(moeda)
    st.dataframe(perfil, width="stretch", hide_index=True)

st.caption("Fonte: arquivos CSV fornecidos para o projeto PNCP 2025. Base unificada gerada pelo ETL em data/processed/base_analitica.csv.")
