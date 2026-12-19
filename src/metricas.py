from __future__ import annotations

from pathlib import Path
import pandas as pd

from src import config


def carregar_base_analitica(pasta_processed: Path | None = None) -> pd.DataFrame:
    """Carrega a base analítica comum aos dashboards Power BI e Streamlit."""
    base_dir = pasta_processed or config.PASTA_PROCESSED
    arquivo_base = base_dir / "base_analitica.csv"
    if arquivo_base.exists():
        df = pd.read_csv(arquivo_base, dtype={"cnpj_orgao": str, "ni_fornecedor": str})
        return _normalizar_base(df)

    return _juntar_dimensoes(base_dir)


def gerar_base_analitica(pasta_processed: Path | None = None) -> pd.DataFrame:
    """Gera a tabela única que será importada pelos dois dashboards."""
    base_dir = pasta_processed or config.PASTA_PROCESSED
    df = _juntar_dimensoes(base_dir)
    pessoas_fisicas = df["tipo_pessoa"].astype("string").str.upper().eq("PF")
    nomes_expostos = pessoas_fisicas & df["nome_fornecedor"].astype("string").ne("Pessoa física")
    if nomes_expostos.any():
        raise ValueError("A base analítica contém nome de fornecedor PF não pseudonimizado.")
    base_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(base_dir / "base_analitica.csv", index=False, encoding="utf-8")
    return df


def _juntar_dimensoes(base_dir: Path) -> pd.DataFrame:
    fato = pd.read_csv(base_dir / "fato_item_contratado.csv")
    # A fato também conserva atributos da origem; para a visão analítica, as
    # dimensões são a fonte canônica desses atributos e evitam colunas _x/_y.
    atributos_dimensoes = [
        "cnpj_orgao", "nome_orgao", "poder", "ni_fornecedor", "nome_fornecedor",
        "tipo_pessoa", "porte", "modalidade_id", "nome_modalidade", "uf_sigla",
        "uf_nome", "regiao",
    ]
    fato = fato.drop(columns=atributos_dimensoes, errors="ignore")
    orgao = pd.read_csv(base_dir / "dim_orgao.csv", dtype={"cnpj_orgao": str})
    fornecedor = pd.read_csv(base_dir / "dim_fornecedor.csv", dtype={"ni_fornecedor": str})
    modalidade = pd.read_csv(base_dir / "dim_modalidade.csv")
    localidade = pd.read_csv(base_dir / "dim_localidade.csv")

    df = (
        fato.merge(orgao[["sk_orgao", "cnpj_orgao", "nome_orgao", "poder"]], on="sk_orgao", how="left")
        .merge(fornecedor[["sk_fornecedor", "ni_fornecedor", "nome_fornecedor", "tipo_pessoa", "porte"]], on="sk_fornecedor", how="left")
        .merge(modalidade[["sk_modalidade", "modalidade_id", "nome_modalidade"]], on="sk_modalidade", how="left")
        .merge(localidade[["sk_localidade", "uf_sigla", "uf_nome", "regiao"]], on="sk_localidade", how="left")
    )
    return _normalizar_base(df)


def _normalizar_base(df: pd.DataFrame) -> pd.DataFrame:
    df["data_publicacao"] = pd.to_datetime(df["data_publicacao"], errors="coerce")
    df["data_homologacao"] = pd.to_datetime(df["data_homologacao"], errors="coerce")
    df["ano_mes_publicacao"] = df["data_publicacao"].dt.to_period("M").astype(str)
    df["comparavel"] = pd.to_numeric(df["comparavel"], errors="coerce").fillna(0).astype(int)
    df["dias_ciclo"] = pd.to_numeric(df["dias_ciclo"], errors="coerce")
    return df


def calcular_kpis_principais(df: pd.DataFrame) -> dict[str, float | int | None]:
    """Calcula as 8 métricas principais exigidas no projeto sobre o recorte filtrado."""
    total_itens = len(df)
    vol_homologado = float(df["valor_total_homologado"].sum()) if total_itens > 0 else 0.0

    comp_df = df[df["comparavel"] == 1]
    qtd_comp = len(comp_df)
    est_comp = float(comp_df["valor_total_estimado"].sum()) if qtd_comp > 0 else 0.0

    if qtd_comp > 0 and est_comp > 0:
        economia_rs: float | None = float(comp_df["economia_valor"].sum())
        economia_pct: float | None = 100.0 * economia_rs / est_comp
    else:
        economia_rs = None
        economia_pct = None

    pct_comparaveis = (100.0 * qtd_comp / total_itens) if total_itens > 0 else 0.0

    top10_df = (
        df.groupby("ni_fornecedor", dropna=False, as_index=False)["valor_total_homologado"]
        .sum()
        .sort_values(["valor_total_homologado", "ni_fornecedor"], ascending=[False, True])
        .head(10)
    )
    vol_top10 = float(top10_df["valor_total_homologado"].sum()) if len(top10_df) > 0 else 0.0
    concentracao_top10_pct = (100.0 * vol_top10 / vol_homologado) if vol_homologado > 0 else 0.0

    ciclos_validos = df["dias_ciclo"].dropna()
    tempo_medio_ciclo: float | None = float(ciclos_validos.mean()) if len(ciclos_validos) > 0 else None

    return {
        "valor_estimado_comparavel": est_comp,
        "volume_homologado": vol_homologado,
        "economia_rs": economia_rs,
        "economia_pct": economia_pct,
        "pct_itens_comparaveis": pct_comparaveis,
        "concentracao_top10_pct": concentracao_top10_pct,
        "tempo_medio_ciclo": tempo_medio_ciclo,
        "qtd_itens_validos": total_itens,
    }


def tabela_top10_fornecedores(df: pd.DataFrame) -> pd.DataFrame:
    vol_total = float(df["valor_total_homologado"].sum())
    grp = (
        df.groupby(["ni_fornecedor", "nome_fornecedor", "tipo_pessoa"], dropna=False, as_index=False)
        .agg(
            qtd_itens=("numero_item", "count"),
            volume_homologado=("valor_total_homologado", "sum"),
        )
        .sort_values(["volume_homologado", "ni_fornecedor"], ascending=[False, True])
        .head(10)
        .reset_index(drop=True)
    )
    grp["participacao_pct"] = (100.0 * grp["volume_homologado"] / vol_total) if vol_total > 0 else 0.0
    return grp


def tabela_modalidades(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (mod_id, nome_mod), g in df.groupby(["modalidade_id", "nome_modalidade"], dropna=False):
        vol = float(g["valor_total_homologado"].sum())
        cg = g[g["comparavel"] == 1]
        est_c = float(cg["valor_total_estimado"].sum())
        ec_rs = float(cg["economia_valor"].sum())
        ec_pct = (100.0 * ec_rs / est_c) if (len(cg) > 0 and est_c > 0) else None
        rows.append(
            {
                "modalidade_id": mod_id,
                "nome_modalidade": nome_mod,
                "qtd_itens": len(g),
                "qtd_itens_comparaveis": len(cg),
                "volume_homologado": vol,
                "economia_nominal": ec_rs if len(cg) > 0 else None,
                "economia_pct": ec_pct,
            }
        )
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    return out.sort_values("volume_homologado", ascending=False).reset_index(drop=True)


def tabela_ciclo_orgaos(df: pd.DataFrame, min_ciclos: int = 5) -> pd.DataFrame:
    validos = df[df["dias_ciclo"].notna()]
    grp = (
        validos.groupby("nome_orgao", dropna=False, as_index=False)
        .agg(
            qtd_ciclos_validos=("dias_ciclo", "count"),
            tempo_medio_dias=("dias_ciclo", "mean"),
        )
    )
    grp = grp[grp["qtd_ciclos_validos"] >= min_ciclos]
    return grp.sort_values(["tempo_medio_dias", "nome_orgao"], ascending=[False, True]).reset_index(drop=True)


def tabela_regional(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (regiao, uf_sigla, uf_nome), g in df.groupby(["regiao", "uf_sigla", "uf_nome"], dropna=False):
        vol = float(g["valor_total_homologado"].sum())
        cg = g[g["comparavel"] == 1]
        est_c = float(cg["valor_total_estimado"].sum())
        ec_rs = float(cg["economia_valor"].sum())
        ec_pct = (100.0 * ec_rs / est_c) if (len(cg) > 0 and est_c > 0) else None
        rows.append(
            {
                "regiao": regiao,
                "uf_sigla": uf_sigla,
                "uf_nome": uf_nome,
                "qtd_itens": len(g),
                "volume_homologado": vol,
                "economia_pct": ec_pct,
            }
        )
    return pd.DataFrame(rows).sort_values("volume_homologado", ascending=False).reset_index(drop=True)


def tabela_perfil_gasto(df: pd.DataFrame) -> pd.DataFrame:
    vol_total = float(df["valor_total_homologado"].sum())
    grp = (
        df.groupby("perfil_gasto", dropna=False, as_index=False)
        .agg(
            qtd_itens=("numero_item", "count"),
            volume_homologado=("valor_total_homologado", "sum"),
        )
        .sort_values("volume_homologado", ascending=False)
        .reset_index(drop=True)
    )
    grp["participacao_pct"] = (100.0 * grp["volume_homologado"] / vol_total) if vol_total > 0 else 0.0
    return grp
