from datetime import datetime, timedelta

import psycopg2
from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator

from history import ensure_table, notify_failure
from pipeline import DSN, extract_load, send_alerts


def load_all():
    conn = psycopg2.connect(DSN)
    ensure_table(conn)
    conn.close()
    extract_load()


with DAG("hazardpulse", start_date=datetime(2026, 1, 1), schedule="*/10 * * * *",
         catchup=False, max_active_runs=1, is_paused_upon_creation=False,
         default_args={"retries": 2, "retry_delay": timedelta(minutes=1),
                       "on_failure_callback": notify_failure}):
    load = PythonOperator(task_id="extract_load", python_callable=load_all)
    alert = PythonOperator(task_id="send_alerts", python_callable=send_alerts)
    model = BashOperator(
        task_id="dbt_build",
        bash_command="cd /opt/airflow/dbt && /home/airflow/dbtenv/bin/dbt build "
                     "--profiles-dir . --target-path /tmp/target --log-path /tmp/logs")
    load >> [alert, model]
