FROM apache/airflow:2.10.5-python3.12
# dbt gets its own environment to avoid clashing with Airflow's packages
RUN python -m venv /home/airflow/dbtenv && PIP_USER=false /home/airflow/dbtenv/bin/pip install --no-cache-dir dbt-postgres==1.9.0
