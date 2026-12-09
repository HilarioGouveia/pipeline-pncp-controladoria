from datetime import date
import pandas as pd


def test_selecao_vencedor_ignora_cancelado_e_desempata():
    resultados = pd.DataFrame(
        [
            {"numero_controle_pncp": "C1", "numero_item": 1, "data_cancelamento": "2025-02-01", "ordem_classificacao_srp": "1", "sequencial_resultado": "1", "fornecedor": "CANCELADO"},
            {"numero_controle_pncp": "C1", "numero_item": 1, "data_cancelamento": "", "ordem_classificacao_srp": "", "sequencial_resultado": "10", "fornecedor": "EMPATE_MAIOR_SEQ"},
            {"numero_controle_pncp": "C1", "numero_item": 1, "data_cancelamento": "", "ordem_classificacao_srp": "1", "sequencial_resultado": "2", "fornecedor": "VENCEDOR_ESPERADO"},
            {"numero_controle_pncp": "C1", "numero_item": 1, "data_cancelamento": "", "ordem_classificacao_srp": "2", "sequencial_resultado": "1", "fornecedor": "SEGUNDO_COLOCADO"},
        ]
    )

    ativos = resultados[resultados["data_cancelamento"].str.strip() == ""].copy()
    ativos["ordem"] = pd.to_numeric(ativos["ordem_classificacao_srp"], errors="coerce").fillna(1)
    ativos["sequencial"] = pd.to_numeric(ativos["sequencial_resultado"], errors="coerce").fillna(1)
    vencedores = (
        ativos.sort_values(["numero_controle_pncp", "numero_item", "ordem", "sequencial"])
        .drop_duplicates(["numero_controle_pncp", "numero_item"])
    )

    assert len(vencedores) == 1
    assert vencedores.iloc[0]["fornecedor"] == "VENCEDOR_ESPERADO"


def test_comparabilidade_e_economia_regras():
    df = pd.DataFrame(
        [
            {"modalidade_id": 6, "valor_total_estimado": 1000.0, "valor_total_homologado": 800.0},   # comparavel (0.8)
            {"modalidade_id": 6, "valor_total_estimado": 1000.0, "valor_total_homologado": 1200.0},  # comparavel negativo (1.2)
            {"modalidade_id": 12, "valor_total_estimado": 1000.0, "valor_total_homologado": 900.0},  # credenciamento = 0
            {"modalidade_id": 6, "valor_total_estimado": 1000.0, "valor_total_homologado": 50.0},    # razao 0.05 < 0.1 = 0
            {"modalidade_id": 6, "valor_total_estimado": 1000.0, "valor_total_homologado": 15000.0}, # razao 15 > 10 = 0
        ]
    )

    razao = df["valor_total_homologado"] / df["valor_total_estimado"]
    df["comparavel"] = ((df["modalidade_id"] != 12) & razao.between(0.1, 10, inclusive="both")).astype(int)
    df["economia_valor"] = (df["valor_total_estimado"] - df["valor_total_homologado"]).where(df["comparavel"] == 1)

    assert df["comparavel"].tolist() == [1, 1, 0, 0, 0]
    assert df["economia_valor"].iloc[0] == 200.0
    assert df["economia_valor"].iloc[1] == -200.0
    assert df["economia_valor"].iloc[2:].isna().all()


def test_cronologia_invertida_e_perfil_gasto():
    df = pd.DataFrame(
        [
            {"data_publicacao": date(2025, 5, 10), "data_resultado": date(2025, 5, 5), "descricao_item": "MANUTENCAO DE OBRAS CIVIS", "objeto_compra": "", "material_ou_servico": "Serviço"},
            {"data_publicacao": date(2025, 5, 10), "data_resultado": date(2025, 5, 10), "descricao_item": "MANOBRA DE EQUIPAMENTO", "objeto_compra": "", "material_ou_servico": "Serviço"},
            {"data_publicacao": date(2025, 5, 10), "data_resultado": date(2025, 5, 20), "descricao_item": "COMPUTADOR DESKTOP", "objeto_compra": "", "material_ou_servico": "Material"},
        ]
    )

    df["data_homologacao"] = df["data_resultado"]
    antes = df["data_homologacao"] < df["data_publicacao"]
    df.loc[antes, "data_homologacao"] = None
    df["dias_ciclo"] = [
        (h - p).days if pd.notna(h) and pd.notna(p) else None
        for h, p in zip(df["data_homologacao"], df["data_publicacao"])
    ]

    texto = df["descricao_item"].fillna("") + " " + df["objeto_compra"].fillna("").str.upper()
    eh_obra = texto.str.contains(r"\b(?:OBRAS?|CONSTRUÇÃO|CONSTRUCAO|REFORMA|ENGENHARIA)\b", regex=True)
    df["perfil_gasto"] = "Bens"
    df.loc[df["material_ou_servico"].str.upper().str.startswith("SERVI"), "perfil_gasto"] = "Serviços"
    df.loc[eh_obra, "perfil_gasto"] = "Obras e engenharia"

    assert pd.isna(df.loc[0, "data_homologacao"])
    assert pd.isna(df.loc[0, "dias_ciclo"])
    assert df.loc[1, "dias_ciclo"] == 0
    assert df.loc[2, "dias_ciclo"] == 10
    # "MANOBRA" nao deve ativar \bOBRA\b
    assert df["perfil_gasto"].tolist() == ["Obras e engenharia", "Serviços", "Bens"]