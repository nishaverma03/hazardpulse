# HazardPulse
Alerts you about earthquakes and natural events near monitored places.

USGS + NASA EONET -> Airflow -> PostgreSQL/PostGIS -> dbt -> Streamlit + Telegram

## Run
    docker compose up --build

- Dashboard: http://localhost:8501
- Airflow: http://localhost:8080 (user: admin)
- Password: docker compose exec airflow cat /opt/airflow/standalone_admin_password.txt

Portfolio prototype with local-only passwords. Not an official warning system.
