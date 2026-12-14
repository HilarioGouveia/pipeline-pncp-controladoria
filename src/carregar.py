"""
carregar.py - CARGA NO POSTGRESQL
Necessario completar os trechos com ____

Passos:
1) cria as tabelas no banco previamente criado (executa o sql/01_criar_banco.sql)
2) carrega as 4 DIMENSOES
3) carrega a FATO
4) confere as contagens

Usar apenas o que o kit ja traz: src/config.py e src/banco.py (conectar, executar_script, inserir_em_lote, consultar).
O sql/01_criar_banco.sql e o SEU script: crie esse arquivo antes de rodar a carga.
Crie o banco pncp_controladoria previamente no pgAdmin. O SQL deve criar apenas as tabelas e restricoes.
Use CREATE TABLE IF NOT EXISTS ou recriacao controlada. Nao inclua COMMIT no arquivo SQL.
A coluna sk_fato deve ser gerada pelo banco (IDENTITY), pois nao vem no CSV.
Atencao: a prova real inclui 3 totais homologados arredondados a R$ 0,00.
Use CHECK (valor_total_homologado >= 0); precos unitarios e quantidade continuam > 0.
Dica: veja a carga em lote do 1_extrair.py do Desafio Transparencia (banco.inserir_em_lote).

COMO RODAR (executa tambem a transformacao): python -m src.carregar

Observacao: Estes sao trechos de codigo para lhe auxiliar. Nem tudo funcionaram de primeira, adaptacoes e ajustes sao necessarios.
"""

import pandas as pd
from src import banco, config, exportar_base_analitica, montar_tabelas


def ler(nome, **opcoes):
    """PRONTA. Le um CSV de data/processed. Campo vazio vira NaN (que mais abaixo vira None = NULL no banco)."""
    return pd.read_csv(config.PASTA_PROCESSED / f"{nome}.csv", keep_default_na=False, na_values=[""], **opcoes)


def tuplas(tabela, colunas):
    """PRONTA. Transforma o DataFrame em uma lista de tuplas simples, que e o que o banco entende.
    Valor vazio (NaN) vira None, que o banco grava como NULL."""
    dados = tabela[colunas].astype(object)
    dados = dados.where(dados.notna(), None)
    return [tuple(linha) for linha in dados.itertuples(index=False, name=None)]


def inserir(con, tabela, colunas, dados):
    """Monta o INSERT INTO ... VALUES (%s, %s, ...) e envia todas as linhas de uma vez."""
    marcadores = ", ".join(["%s"] * len(colunas))
    sql = f"INSERT INTO {tabela} ({', '.join(colunas)}) VALUES ({marcadores})"
    banco.inserir_em_lote(con, sql, tuplas(dados, colunas))
    print(f"   {tabela}: {len(dados)} linhas")


def main():
    montar_tabelas.main()
    con = banco.conectar()
    try:
        # 1) Cria as tabelas no banco previamente configurado.
        # COMPLETE: execute o arquivo SQL de criacao: banco.executar_script(conexao, caminho_do_arquivo)
        banco.executar_script(con, config.PASTA_SQL / "01_criar_banco.sql")
        # PRONTO: Full Load. Limpa todas as tabelas relacionadas na mesma transacao.
        banco.executar(con, "TRUNCATE TABLE fato_item_contratado, dim_orgao, dim_fornecedor, dim_modalidade, dim_localidade RESTART IDENTITY")
        carregar_tabelas(con)
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

    # Exporta a mesma base detalhada dos dashboards diretamente do Star Schema.
    exportar_base_analitica.main()


def carregar_tabelas(con):
    # 2) Dimensoes PRIMEIRO: a fato tem chave estrangeira para elas, entao elas precisam existir antes.
    print("Carga:")
    for nome, colunas in [("dim_orgao", ["sk_orgao", "cnpj_orgao", "nome_orgao", "poder"]),
                          ("dim_fornecedor", ["sk_fornecedor", "ni_fornecedor", "nome_fornecedor", "tipo_pessoa", "porte"]),
                          ("dim_modalidade", ["sk_modalidade", "modalidade_id", "nome_modalidade"]),
                          ("dim_localidade", ["sk_localidade", "uf_sigla", "uf_nome", "regiao"])]:
        # dtype=str: o CNPJ nao pode perder o zero da esquerda ao ser lido
        dados = ler(nome, dtype=str)
        for coluna in colunas:
            if coluna.startswith("sk_") or coluna == "modalidade_id":
                dados[coluna] = pd.to_numeric(dados[coluna], errors="raise").astype("Int64")
        inserir(con, nome, colunas, dados)

    # 3) Fato (depois das dimensoes)
    fato = ler("fato_item_contratado")
    # dias_ciclo vem como 48.0 (decimal) porque tem vazios; o banco quer inteiro. COMPLETE: converta para o tipo "Int64"
    fato["dias_ciclo"] = fato["dias_ciclo"].astype("Int64")
    colunas = ["numero_controle_pncp", "numero_item", "sk_orgao", "sk_fornecedor", "sk_modalidade", "sk_localidade",
               "data_publicacao", "data_homologacao", "descricao_item", "perfil_gasto", "quantidade",
               "valor_unitario_estimado", "valor_total_estimado", "valor_unitario_homologado", "valor_total_homologado",
               "comparavel", "economia_valor", "dias_ciclo"]
    # COMPLETE: o nome da tabela da fato
    inserir(con, "fato_item_contratado", colunas, fato)

    # 4) Conferencia: o que esta no banco tem que bater com a prova real (anexo 8 do enunciado)
    print("Conferencia:")
    for tabela, esperado in [("fato_item_contratado", 6126), ("dim_orgao", 363), ("dim_fornecedor", 2652),
                             ("dim_modalidade", 7), ("dim_localidade", 27)]:
        # COMPLETE: conte as linhas da tabela com SELECT COUNT(*)
        n = banco.consultar(con, f"SELECT COUNT(*) FROM {tabela}")[0][0]
        desconhecidos = 0
        if tabela != "fato_item_contratado":
            sk = "sk_" + tabela.removeprefix("dim_")
            desconhecidos = banco.consultar(con, f"SELECT COUNT(*) FROM {tabela} WHERE {sk} = -1")[0][0]
        print(f"   {tabela}: {n} (referencia {esperado}; desconhecidos {desconhecidos}) -> {'OK' if n - desconhecidos == esperado else 'CONFERIR'}")


if __name__ == "__main__":
    main()
