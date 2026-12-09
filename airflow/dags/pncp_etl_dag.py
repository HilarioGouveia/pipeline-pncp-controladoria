from datetime import datetime, timedelta
import os
from pathlib import Path

from airflow import DAG
from airflow.operators.bash import BashOperator

PROJECT_DIR = os.environ.get("PNCP_PROJECT_DIR", str(Path(__file__).resolve().parents[2]))

default_args = {
    "owner": "controladoria_pncp",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="pncp_controladoria_etl",
    default_args=default_args,
    description="Executa o pipeline ETL PNCP 2025 e carrega o Star Schema no PostgreSQL",
    schedule=None,
    start_date=datetime(2025, 1, 1),
    catchup=False,
    tags=["pncp", "etl", "controladoria"],
) as dag:
    executar_etl_pncp = BashOperator(
        task_id="executar_python_m_src_carregar",
        bash_command=f"cd {PROJECT_DIR} && python -m src.carregar",
        env={
            **os.environ,
            "PYTHONPATH": PROJECT_DIR,
        },
    )