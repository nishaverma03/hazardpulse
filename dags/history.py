"""Historical earthquakes (M4.5+), loaded one month at a time."""
import os

import psycopg2
import requests

from pipeline import DSN

API = "https://earthquake.usgs.gov/fdsnws/event/1/query"
TABLE = """CREATE TABLE IF NOT EXISTS quake_history (
  event_id text PRIMARY KEY, magnitude real, event_time timestamptz,
  lat double precision, lon double precision, loaded_at timestamptz DEFAULT now())"""


def ensure_table(conn):
    with conn, conn.cursor() as cur:
        cur.execute(TABLE)


def load_quakes(conn, features):
    """Idempotent: loading the same month again creates no duplicates."""
    with conn, conn.cursor() as cur:
        for f in features:
            lon, lat = f["geometry"]["coordinates"][:2]
            p = f["properties"]
            cur.execute("""INSERT INTO quake_history (event_id, magnitude, event_time, lat, lon)
              VALUES (%s,%s,to_timestamp(%s),%s,%s) ON CONFLICT (event_id) DO UPDATE SET
              magnitude=EXCLUDED.magnitude, lat=EXCLUDED.lat, lon=EXCLUDED.lon, loaded_at=now()""",
                        (f["id"], p["mag"], p["time"] / 1000, lat, lon))


def backfill(start, end):
    response = requests.get(API, params={"format": "geojson", "minmagnitude": 4.5,
                                         "starttime": start, "endtime": end}, timeout=120)
    response.raise_for_status()
    conn = psycopg2.connect(DSN)
    ensure_table(conn)
    load_quakes(conn, response.json()["features"])
    conn.close()


def notify_failure(context):
    ti = context["task_instance"]
    text = f"HazardPulse task failed: {ti.dag_id}.{ti.task_id}"
    print(text)
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if token and chat:
        requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                      data={"chat_id": chat, "text": text}, timeout=30)
