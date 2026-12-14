"""Exporta a base detalhada dos dashboards a partir do Star Schema PostgreSQL."""

from __future__ import annotations

import os
import tempfile

import pandas as pd

from src import banco, config, metricas


def main() -> None:
    sql_path = config.PASTA_SQL / "03_base_analitica.sql"
    conexao = banco.conectar()
    try:
        with conexao.cursor() as cursor:
            cursor.execute(sql_path.read_text(encoding="utf-8"))
            dados = cursor.fetchall()
            colunas = [coluna.name for coluna in cursor.description]
    finally:
        conexao.close()

    df = pd.DataFrame.from_records(dados, columns=colunas)
    pessoas_fisicas = df["tipo_pessoa"].astype("string").str.upper().eq("PF")
    nomes_expostos = pessoas_fisicas & df["nome_fornecedor"].astype("string").ne("Pessoa física")
    if nomes_expostos.any():
        raise ValueError("A base do PostgreSQL contém nome de fornecedor PF não pseudonimizado.")

    if not os.environ.get("PNCP_HMAC_KEY", "").strip():
        raise RuntimeError("Configure PNCP_HMAC_KEY antes de exportar a base analítica.")

    df = metricas._normalizar_base(df)
    destino = config.PASTA_PROCESSED / "base_analitica.csv"
    destino.parent.mkdir(parents=True, exist_ok=True)
    arquivo_temporario = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            suffix=".csv",
            prefix="base_analitica-",
            dir=destino.parent,
            delete=False,
        ) as temporario:
            arquivo_temporario = temporario.name
            df.to_csv(temporario, index=False)
        os.replace(arquivo_temporario, destino)
    finally:
        if arquivo_temporario and os.path.exists(arquivo_temporario):
            os.unlink(arquivo_temporario)

    print(f"Base analítica exportada do PostgreSQL: {len(df)} linhas -> {destino}")


if __name__ == "__main__":
    main()
