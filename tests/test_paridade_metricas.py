import pandas as pd
import pytest

from src import config, metricas


@pytest.mark.skipif(
    not (config.PASTA_PROCESSED / "fato_item_contratado.csv").exists(),
    reason="Arquivos processados ainda nao foram gerados em data/processed/",
)
def test_paridade_kpis_com_prova_real():
    df = metricas.carregar_base_analitica()
    kpis = metricas.calcular_kpis_principais(df)

    assert kpis["qtd_itens_validos"] == 6126
    assert round(kpis["volume_homologado"], 2) == 8044498805.74
    assert round(kpis["valor_estimado_comparavel"], 2) == 6867663469.91
    assert round(kpis["economia_rs"], 2) == 992861686.95
    assert round(kpis["economia_pct"], 2) == 14.46
    assert round(kpis["tempo_medio_ciclo"], 1) == 48.1


def test_regra_minimo_5_ciclos_por_orgao():
    df = pd.DataFrame(
        [
            *[{"nome_orgao": "ORGAO A", "dias_ciclo": 10.0} for _ in range(5)],
            *[{"nome_orgao": "ORGAO B", "dias_ciclo": 50.0} for _ in range(4)],
        ]
    )

    ranking = metricas.tabela_ciclo_orgaos(df, min_ciclos=5)
    assert ranking["nome_orgao"].tolist() == ["ORGAO A"]
    assert ranking.iloc[0]["tempo_medio_dias"] == 10.0