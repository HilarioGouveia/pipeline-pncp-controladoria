"""
banco.py - conexao e utilitarios do PostgreSQL
Mantem a conexao, a execucao de SQL e a insercao em lote.
O banco deve existir antes da carga. A transacao e controlada por carregar.py.

Observacao: Estes sao trechos de codigo para lhe auxiliar. Nem tudo funcionaram de primeira, adaptacoes e ajustes sao necessarios.
"""

import psycopg2
from src import config


def conectar():
    """Abre a conexao com o banco previamente criado."""
    cfg = dict(config.POSTGRES_CONFIG)
    cfg["dbname"] = config.POSTGRES_DATABASE
    try:
        return psycopg2.connect(**cfg)
    except psycopg2.Error as erro:
        raise RuntimeError(
            f"Nao foi possivel conectar ao PostgreSQL em {cfg['host']}:{cfg['port']}. "
            "Confira o .env, o nome do banco e se o servico esta em execucao."
        ) from erro


def executar_script(conexao, caminho):
    """Executa o arquivo SQL no banco selecionado, sem confirmar a transacao."""
    with conexao.cursor() as cursor:
        cursor.execute(caminho.read_text(encoding="utf-8"))


def executar(conexao, sql, params=None):
    with conexao.cursor() as cursor:
        cursor.execute(sql, params)


def consultar(conexao, sql, params=None):
    """SELECT -> lista de tuplas."""
    with conexao.cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def inserir_em_lote(conexao, sql_insert, linhas):
    """Insere varias linhas (executemany). O SQL usa %s."""
    if linhas:
        with conexao.cursor() as cursor:
            cursor.executemany(sql_insert, linhas)
