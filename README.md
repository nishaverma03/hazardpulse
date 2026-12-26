# 🌍 HazardPulse

![CI](https://github.com/nishaverma03/hazardpulse/actions/workflows/ci.yml/badge.svg)

A data pipeline that monitors earthquakes and selected natural events worldwide and flags those near monitored cities.

## Architecture

```mermaid
flowchart LR
    A[USGS earthquakes] --> C[Airflow: every 10 min]
    B[NASA EONET] --> C
    C --> D[(PostgreSQL + PostGIS)]
    D --> E[dbt models, tests, snapshot]
    E --> F[Streamlit dashboard]
    D --> G[Alert matching / optional Telegram]
```

## Engineering highlights

- **Common event model** for two sources with different formats.
- **Safe reruns:** events are upserted and each event-site alert is recorded once.
- **Raw data retained** for 7 days.
- **Geospatial matching** with PostGIS `ST_DWithin`.
- **Change history** of revised events using a dbt snapshot.
- **Quality and CI:** dbt tests, unit tests and GitHub Actions.

## Tech stack

Python · Apache Airflow · PostgreSQL/PostGIS · dbt · Streamlit · Docker Compose · GitHub Actions

## Run it

```bash
docker compose up --build -d
```

| Service | Address |
|---|---|
| Dashboard | http://localhost:8501 |
| Airflow (user `admin`) | http://localhost:8080 |

Airflow password:

```bash
docker compose exec airflow cat /opt/airflow/standalone_admin_password.txt
```

Telegram alerts are optional: copy `.env.example` to `.env` and fill it in.

## Limitations and next steps

- Coverage depends on the two sources; floods and droughts are not well covered.
- Database passwords are for local development only.
- This is a portfolio project, not an official warning system.
- Planned: a third source (GDACS), failure alerts and cloud deployment.
