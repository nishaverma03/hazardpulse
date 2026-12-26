# HazardPulse

![CI](https://github.com/nishaverma03/hazardpulse/actions/workflows/ci.yml/badge.svg)

I wanted one place to see whether an earthquake, wildfire or storm is happening near cities I care about. HazardPulse collects that data every 10 minutes and shows it on a map.

## How it works

```mermaid
flowchart LR
    A[USGS] --> C[Airflow]
    B[NASA EONET] --> C
    C --> D[(PostGIS)]
    D --> E[dbt]
    E --> F[Streamlit]
    D --> G[Alerts]
```

1. Airflow pulls earthquakes from USGS and other natural events from NASA.
2. The two formats are converted into one `events` table in PostgreSQL.
3. PostGIS finds events within 500 km of each monitored city.
4. dbt builds the tables, tests them and keeps a history of revised events.
5. A Streamlit dashboard shows the map, charts and pipeline health.

## Things I had to think about

- The pipeline runs again and again, so it must not create duplicate events or alerts.
- USGS can change an earthquake's ID, which could trigger the same alert twice.
- A dashboard can look fine while the data is old, so it shows when data was last loaded.

While setting it up on Windows, my C drive filled up and Docker's storage became read-only. Moving Docker's data to D and downloading the damaged database image again fixed it.

## Running it

You need Docker Desktop.

```bash
docker compose up --build -d
```

The dashboard is at http://localhost:8501 and Airflow is at http://localhost:8080. The Airflow username is `admin`, and this prints the password:

```bash
docker compose exec airflow cat /opt/airflow/standalone_admin_password.txt
```

For Telegram alerts, copy `.env.example` to `.env` and add your bot details.

## What it doesn't do yet

It only covers what USGS and NASA publish, so floods and droughts are mostly missing. It runs locally and isn't a real warning system. Next I'd like to add GDACS as a third source and deploy it to the cloud.
