"""
config.py
Caminhos do projeto e credenciais do banco (lidas do .env, que NAO DEVE ir para o Git).

Observacao: Estes sao trechos de codigo para lhe auxiliar. Nem tudo funcionaram de primeira, adaptacoes e ajustes sao necessarios.
"""

import os
from pathlib import Path

PASTA_RAIZ = Path(__file__).resolve().parents[1]
PASTA_RAW = PASTA_RAIZ / "data" / "raw"      # base BRUTA fornecida (CSV, tudo texto)
PASTA_PROCESSED = PASTA_RAIZ / "data" / "processed"  # onde voce grava as tabelas limpas
PASTA_SQL = PASTA_RAIZ / "sql"


def carregar_env():
    """Le o .env (se existir) e joga as variaveis em os.environ (sem biblioteca externa)."""
    arquivo_env = PASTA_RAIZ / ".env"
    if not arquivo_env.exists():
        return
    for linha in arquivo_env.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        os.environ.setdefault(chave.strip(), valor.strip())


carregar_env()

POSTGRES_CONFIG = {
    "host": os.environ.get("POSTGRES_HOST", "localhost"),
    "port": int(os.environ.get("POSTGRES_PORT", "5432")),
    "user": os.environ.get("POSTGRES_USER", "postgres"),
    "password": os.environ.get("POSTGRES_PASSWORD", ""),
}
POSTGRES_DATABASE = os.environ.get("POSTGRES_DATABASE", "pncp_controladoria")
