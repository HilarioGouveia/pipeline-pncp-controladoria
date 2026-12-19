from __future__ import annotations

import hashlib
import json
import os
from io import BytesIO
from pathlib import Path

import pandas as pd
import streamlit as st
import altair as alt
from src import config

st.set_page_config(page_title="PNCP | Controladoria", page_icon="📊", layout="wide")
CSS_PATH = Path(__file__).resolve().parents[1] / "assets" / "tema.css"
if CSS_PATH.exists():
    st.markdown(f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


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
ARQUIVOS_ORIGEM = ("compras.csv", "itens.csv", "resultados.csv")
COLUNAS_BASE_OBRIGATORIAS = {
    "numero_controle_pncp", "numero_item", "sk_orgao", "sk_fornecedor",
    "sk_modalidade", "sk_localidade", "data_publicacao", "data_homologacao",
    "descricao_item", "perfil_gasto", "quantidade", "valor_unitario_estimado",
    "valor_total_estimado", "valor_unitario_homologado", "valor_total_homologado",
    "comparavel", "economia_valor", "dias_ciclo", "cnpj_orgao", "nome_orgao",
    "poder", "ni_fornecedor", "nome_fornecedor", "tipo_pessoa", "porte",
    "modalidade_id", "nome_modalidade", "uf_sigla", "uf_nome", "regiao",
}


def garantir_base_atualizada() -> int:
    manifesto_path = config.PASTA_PROCESSED / "manifesto.json"
    base_path = config.PASTA_PROCESSED / "base_analitica.csv"
    chave_id = hashlib.sha256(CHAVE_HMAC.encode("utf-8")).hexdigest()
    manifesto = {}
    if manifesto_path.exists():
        manifesto = json.loads(manifesto_path.read_text(encoding="utf-8"))
    formato_hmac = montar_tabelas.FORMATO_HMAC_PF
    if (
        not base_path.exists()
        or manifesto.get("hmac_key_id") != chave_id
        or manifesto.get("hmac_pf_formato") != formato_hmac
    ):
        montar_tabelas.main()
        manifesto = json.loads(manifesto_path.read_text(encoding="utf-8"))
    if manifesto.get("hmac_key_id") != chave_id or manifesto.get("hmac_pf_formato") != formato_hmac:
        raise RuntimeError("A base tratada não corresponde à chave de pseudonimização configurada.")
    return manifesto_path.stat().st_mtime_ns


def validar_base_cloud(df: pd.DataFrame) -> pd.DataFrame:
    faltantes = COLUNAS_BASE_OBRIGATORIAS - set(df.columns)
    if faltantes:
        raise ValueError(f"Faltam colunas obrigatórias: {', '.join(sorted(faltantes))}.")
    df = metricas._normalizar_base(df)

    pessoas_fisicas = df["tipo_pessoa"].astype("string").str.upper().eq("PF")
    nomes_expostos = pessoas_fisicas & df["nome_fornecedor"].astype("string").ne("Pessoa física")
    if nomes_expostos.any():
        raise ValueError("A base contém nome de fornecedor PF não pseudonimizado.")
    ids_pf = df.loc[pessoas_fisicas, "ni_fornecedor"].fillna("").astype(str)
    ids_invalidos = ids_pf.ne("") & ~ids_pf.str.fullmatch(r"PF_[0-9a-f]{64}")
    if ids_invalidos.any():
        raise ValueError("A base deve usar HMAC-SHA256 completo nos identificadores de PF.")
    return df


def obter_base_cloud():
    base_sessao = st.session_state.get("pncp_base_cloud")
    if base_sessao is not None:
        st.success("Base analítica preparada para esta sessão.")
        return base_sessao

    base_repositorio = config.PASTA_PROCESSED / "base_analitica.csv"
    if base_repositorio.exists():
        try:
            df = pd.read_csv(
                base_repositorio,
                dtype={"cnpj_orgao": str, "ni_fornecedor": str},
            )
            df = validar_base_cloud(df)
            st.session_state["pncp_base_cloud"] = df
            st.success("Base analítica do repositório carregada para esta sessão.")
            return df
        except Exception as erro:
            st.warning(f"Não foi possível validar a base do repositório: {erro}")

    st.warning(
        "Uma base_analitica.csv válida não foi encontrada no Streamlit Cloud. "
        "Execute o ETL localmente primeiro e envie o CSV gerado para esta sessão."
    )
    st.code("uv run python -m src.carregar", language="powershell")
    st.caption(
        "O comando carrega o Star Schema no PostgreSQL e exporta "
        "data/processed/base_analitica.csv. O arquivo enviado ficará disponível apenas nesta sessão."
    )
    arquivo_base = st.file_uploader(
        "Envie data/processed/base_analitica.csv", type=["csv"], key="upload_base_analitica"
    )
    if arquivo_base is None:
        return None

    try:
        df = pd.read_csv(
            BytesIO(arquivo_base.getvalue()),
            dtype={"cnpj_orgao": str, "ni_fornecedor": str},
        )
        df = validar_base_cloud(df)

        st.session_state["pncp_base_cloud"] = df
        st.success("Base analítica carregada para esta sessão.")
        return df
    except Exception as erro:
        st.error(f"Não foi possível carregar a base analítica: {erro}")
        return None


@st.cache_data(show_spinner="Carregando a base analítica comum…")
def obter_base(_versao: int):
    return metricas.carregar_base_analitica()


try:
    manifesto_path = config.PASTA_PROCESSED / "manifesto.json"
    base_path = config.PASTA_PROCESSED / "base_analitica.csv"
    chave_id = hashlib.sha256(CHAVE_HMAC.encode("utf-8")).hexdigest()
    manifesto = json.loads(manifesto_path.read_text(encoding="utf-8")) if manifesto_path.exists() else {}
    base_local_valida = (
        base_path.exists()
        and manifesto.get("hmac_key_id") == chave_id
        and manifesto.get("hmac_pf_formato") == montar_tabelas.FORMATO_HMAC_PF
    )
    fontes_locais_disponiveis = all((config.PASTA_RAW / nome).exists() for nome in ARQUIVOS_ORIGEM)

    if base_local_valida or fontes_locais_disponiveis:
        versao_base = garantir_base_atualizada()
        df_base = obter_base(versao_base)
    else:
        df_base = obter_base_cloud()
        if df_base is None:
            st.stop()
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


st.markdown(
    """
    <section class="pncp-hero">
      <h1><span>PNCP</span> | Controladoria</h1>
      <p>Contratações públicas federais · exercício 2025 · valores homologados e economia estimada</p>
    </section>
    """,
    unsafe_allow_html=True,
)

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
    st.divider()
    st.caption("A seleção de filtros afeta todos os cartões, gráficos e tabelas.")
    st.caption(
        "Fonte: arquivos CSV fornecidos para o projeto PNCP 2025. "
        "Base unificada gerada pelo ETL em data/processed/base_analitica.csv."
    )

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

tab_resumo, tab_economia, tab_fornecedores, tab_modalidades, tab_ciclo, tab_regiao, tab_perfil = st.tabs(
    ["Visão geral", "Economia", "Fornecedores", "Modalidades", "Ciclo", "Região", "Perfil do gasto"]
)

with tab_resumo:
    left, right = st.columns(2)
    mensal = (df.dropna(subset=["data_publicacao"]).assign(mes=lambda x: x["data_publicacao"].dt.to_period("M").astype(str))
              .groupby("mes", as_index=False)["valor_total_homologado"].sum().sort_values("mes"))
    left.subheader("Volume homologado por mês")
    eixo_mensal = alt.X("mes:N", title=None, sort=None, axis=alt.Axis(labelAngle=-35))
    marca_mensal = alt.Chart(mensal).encode(
        x=eixo_mensal,
        y=alt.Y("valor_total_homologado:Q", title="Volume homologado", axis=alt.Axis(format="~s")),
        tooltip=[
            alt.Tooltip("mes:N", title="Mês"),
            alt.Tooltip("valor_total_homologado:Q", title="Volume homologado", format=",.2f"),
        ],
    )
    grafico_mensal = (
        marca_mensal.mark_area(
            color="#38BDF8",
            opacity=0.14,
            interpolate="monotone",
            line=alt.MarkConfig(color="#38BDF8", strokeWidth=3),
        )
        + marca_mensal.mark_line(color="#38BDF8", strokeWidth=3, interpolate="monotone")
        + marca_mensal.mark_point(filled=True, color="#7DD3FC", size=48, stroke="#07111F", strokeWidth=1.5)
    ).properties(height=300)
    left.altair_chart(grafico_mensal, width="stretch")
    perfil = metricas.tabela_perfil_gasto(df)
    right.subheader("Volume por perfil de gasto")
    donut_perfil = (
        alt.Chart(perfil)
        .mark_arc(innerRadius=78, outerRadius=140, cornerRadius=3, padAngle=0.025)
        .encode(
            theta=alt.Theta("volume_homologado:Q", stack=True),
            color=alt.Color(
                "perfil_gasto:N",
                title="Perfil do gasto",
                sort=alt.SortField(field="volume_homologado", order="descending"),
                scale=alt.Scale(range=["#38BDF8", "#2563EB", "#22C55E", "#8B5CF6", "#F59E0B"]),
            ),
            tooltip=[
                alt.Tooltip("perfil_gasto:N", title="Perfil do gasto"),
                alt.Tooltip("volume_homologado:Q", title="Volume homologado", format=",.2f"),
                alt.Tooltip("participacao_pct:Q", title="Participação", format=".2f"),
            ],
        )
        .properties(height=310)
    )
    right.altair_chart(donut_perfil, width="stretch")

with tab_economia:
    st.subheader("Economia calculada apenas nos itens comparáveis")
    modalidades_economia = metricas.tabela_modalidades(df)
    grafico_economia = (
        alt.Chart(modalidades_economia)
        .mark_bar(color="#22C55E", cornerRadiusEnd=5)
        .encode(
            x=alt.X("economia_nominal:Q", title="Economia nominal estimada", axis=alt.Axis(format="~s")),
            y=alt.Y(
                "nome_modalidade:N",
                title=None,
                sort=alt.SortField(field="economia_nominal", order="descending"),
            ),
            tooltip=[
                alt.Tooltip("nome_modalidade:N", title="Modalidade"),
                alt.Tooltip("economia_nominal:Q", title="Economia nominal estimada", format=",.2f"),
                alt.Tooltip("economia_pct:Q", title="Economia percentual (%)", format=".2f"),
                alt.Tooltip("qtd_itens_comparaveis:Q", title="Itens comparáveis", format=",d"),
            ],
        )
        .properties(height=320)
    )
    left, right = st.columns([1, 1.25])
    left.altair_chart(grafico_economia, width="stretch")
    right.dataframe(modalidades_economia, width="stretch", hide_index=True)
    st.info("Economia estimada = valor total estimado menos valor homologado. Não representa economia financeira efetivamente realizada.")

with tab_fornecedores:
    st.subheader("10 maiores fornecedores por volume homologado")
    top10_fornecedores = metricas.tabela_top10_fornecedores(df).copy()
    top10_fornecedores["ordem_grafico"] = range(1, len(top10_fornecedores) + 1)
    top10_fornecedores["rotulo_grafico"] = top10_fornecedores.apply(
        lambda row: (
            f"{row['ordem_grafico']:02d} · Pessoa física"
            if row["tipo_pessoa"] == "PF"
            else f"{row['ordem_grafico']:02d} · {str(row['nome_fornecedor'])[:32]}"
        ),
        axis=1,
    )
    grafico_fornecedores = (
        alt.Chart(top10_fornecedores)
        .mark_bar(color="#38BDF8", cornerRadiusEnd=5)
        .encode(
            x=alt.X("volume_homologado:Q", title="Volume homologado", axis=alt.Axis(format="~s")),
            y=alt.Y(
                "rotulo_grafico:N",
                title=None,
                sort=alt.SortField(field="volume_homologado", order="descending"),
                axis=alt.Axis(labelLimit=210),
            ),
            tooltip=[
                alt.Tooltip("nome_fornecedor:N", title="Fornecedor"),
                alt.Tooltip("tipo_pessoa:N", title="Tipo de pessoa"),
                alt.Tooltip("volume_homologado:Q", title="Volume homologado", format=",.2f"),
            ],
        )
        .properties(height=360)
    )
    left, right = st.columns([1, 1.25])
    left.altair_chart(grafico_fornecedores, width="stretch")
    right.dataframe(top10_fornecedores.drop(columns=["ordem_grafico", "rotulo_grafico"]), width="stretch", hide_index=True)
    st.caption("Pessoas físicas são exibidas como 'Pessoa física'; o identificador é pseudonimizado com HMAC-SHA256.")

with tab_modalidades:
    mod = metricas.tabela_modalidades(df)
    left, right = st.columns([1, 1.4])
    grafico_modalidades = (
        alt.Chart(mod)
        .mark_bar(cornerRadiusEnd=5, color="#38BDF8")
        .encode(
            x=alt.X("volume_homologado:Q", title="Volume homologado"),
            y=alt.Y(
                "nome_modalidade:N",
                title=None,
                sort=alt.SortField(field="volume_homologado", order="descending"),
            ),
            tooltip=[
                alt.Tooltip("nome_modalidade:N", title="Modalidade"),
                alt.Tooltip("volume_homologado:Q", title="Volume homologado", format=",.2f"),
            ],
        )
        .properties(height=280)
    )
    left.altair_chart(grafico_modalidades, width="stretch")
    right.dataframe(mod, width="stretch", hide_index=True)

with tab_ciclo:
    ciclo = metricas.tabela_ciclo_orgaos(df, min_ciclos=5)
    st.subheader("Tempo médio entre publicação e homologação")
    st.caption("Órgãos com pelo menos cinco ciclos válidos; ordenados do ciclo mais longo para o mais curto.")
    if not ciclo.empty:
        orgaos_elegiveis = ciclo["nome_orgao"].unique()
        total_ciclos_validos = int(df.loc[
            df["nome_orgao"].isin(orgaos_elegiveis), "dias_ciclo"
        ].notna().sum())
        estatisticas = pd.DataFrame([
            {
                "nome_orgao": "MÍNIMO",
                "qtd_ciclos_validos": ciclo["qtd_ciclos_validos"].min(),
                "tempo_medio_dias": ciclo["tempo_medio_dias"].min(),
            },
            {
                "nome_orgao": "MÉDIA",
                "qtd_ciclos_validos": ciclo["qtd_ciclos_validos"].mean(),
                "tempo_medio_dias": ciclo["tempo_medio_dias"].mean(),
            },
            {
                "nome_orgao": "MEDIANA",
                "qtd_ciclos_validos": ciclo["qtd_ciclos_validos"].median(),
                "tempo_medio_dias": ciclo["tempo_medio_dias"].median(),
            },
            {
                "nome_orgao": "MÁXIMO",
                "qtd_ciclos_validos": ciclo["qtd_ciclos_validos"].max(),
                "tempo_medio_dias": ciclo["tempo_medio_dias"].max(),
            },
        ])
        config_ciclo = {
            "nome_orgao": st.column_config.TextColumn("Órgão"),
            "qtd_ciclos_validos": st.column_config.NumberColumn("Qtde. de ciclos válidos", format="%.1f"),
            "tempo_medio_dias": st.column_config.NumberColumn("Tempo médio (dias)", format="%.1f"),
        }
        total_ciclos_formatado = f"{total_ciclos_validos:,}".replace(",", ".")
        st.caption(
            f"Base: {len(ciclo)} órgãos elegíveis e {total_ciclos_formatado} ciclos válidos. "
            "As estatísticas resumem a quantidade de ciclos e o tempo médio por órgão."
        )
        tabela_orgaos, painel_estatisticas = st.columns([1.7, 1])
        with tabela_orgaos:
            st.dataframe(ciclo, width="stretch", height=420, hide_index=True, column_config=config_ciclo)
        with painel_estatisticas:
            st.markdown("**Estatísticas dos órgãos**")
            st.dataframe(estatisticas, width="stretch", height=180, hide_index=True, column_config=config_ciclo)
    else:
        st.dataframe(ciclo, width="stretch", hide_index=True)

with tab_regiao:
    regional = metricas.tabela_regional(df)
    left, right = st.columns([1, 1.4])
    regional_grafico = (
        regional.groupby("regiao", as_index=False)["volume_homologado"]
        .sum()
        .sort_values("volume_homologado", ascending=False)
    )
    grafico_regional = (
        alt.Chart(regional_grafico)
        .mark_bar(color="#2563EB", cornerRadiusEnd=5)
        .encode(
            x=alt.X("volume_homologado:Q", title="Volume homologado", axis=alt.Axis(format="~s")),
            y=alt.Y(
                "regiao:N",
                title=None,
                sort=alt.SortField(field="volume_homologado", order="descending"),
            ),
            tooltip=[
                alt.Tooltip("regiao:N", title="Região"),
                alt.Tooltip("volume_homologado:Q", title="Volume homologado", format=",.2f"),
            ],
        )
        .properties(height=310)
    )
    left.altair_chart(grafico_regional, width="stretch")
    right.dataframe(regional, width="stretch", hide_index=True)

with tab_perfil:
    perfil["participacao_pct"] = perfil["participacao_pct"].map(percentual)
    perfil["volume_homologado"] = perfil["volume_homologado"].map(moeda)
    st.dataframe(perfil, width="stretch", hide_index=True)

