from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

from history import backfill, notify_failure

with DAG("quake_backfill", start_date=datetime(2025, 1, 1), schedule="@monthly",
         catchup=True, max_active_runs=1, is_paused_upon_creation=True,
         default_args={"retries": 2, "retry_delay": timedelta(minutes=1),
                       "on_failure_callback": notify_failure}):
    PythonOperator(task_id="load_month", python_callable=backfill,
                   op_args=["{{ data_interval_start | ds }}", "{{ data_interval_end | ds }}"])
