import json
import os

import psycopg2
import requests

DSN = "host=db dbname=hazard user=hazard password=hazard"
USGS = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson"
EONET = "https://eonet.gsfc.nasa.gov/api/v3/events/geojson?status=open&days=7"

# (name, latitude, longitude, radius_km) - edit to your own places
SITES = [
    ("Tokyo", 35.68, 139.69, 500),
    ("San Francisco", 37.77, -122.42, 500),
    ("Santiago", -33.45, -70.67, 500),
    ("Istanbul", 41.01, 28.98, 500),
    ("Jakarta", -6.21, 106.85, 500),
]

SCHEMA = """
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE TABLE IF NOT EXISTS raw_feeds (
  source text, fetched_at timestamptz DEFAULT now(), payload jsonb);
CREATE TABLE IF NOT EXISTS events (
  event_id text PRIMARY KEY, source text, category text, title text,
  magnitude real, event_time timestamptz, lat double precision, lon double precision);
CREATE TABLE IF NOT EXISTS sites (
  name text PRIMARY KEY, lat double precision, lon double precision, radius_km real);
CREATE TABLE IF NOT EXISTS alerts (
  event_id text, site text, sent_at timestamptz DEFAULT now(),
  PRIMARY KEY (event_id, site));
"""

UPSERT = """
INSERT INTO events VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
ON CONFLICT (event_id) DO UPDATE SET
  category=EXCLUDED.category, title=EXCLUDED.title, magnitude=EXCLUDED.magnitude,
  event_time=EXCLUDED.event_time, lat=EXCLUDED.lat, lon=EXCLUDED.lon
"""


def usgs_rows(cur, feed):
    for f in feed["features"]:
        p = f["properties"]
        lon, lat = f["geometry"]["coordinates"][:2]
        ids = [i for i in (p.get("ids") or "").split(",") if i]
        # USGS can rename an event: move alert history and drop the old row
        old = [i for i in ids if i != f["id"]]
        if old:
            cur.execute("""INSERT INTO alerts SELECT %s, site, sent_at FROM alerts
                           WHERE event_id = ANY(%s) ON CONFLICT DO NOTHING""", (f["id"], old))
            cur.execute("DELETE FROM events WHERE event_id = ANY(%s)", (old,))
        cur.execute("SELECT to_timestamp(%s)", (p["time"] / 1000,))
        yield (f["id"], "usgs", "Earthquake", p.get("title"), p.get("mag"),
               cur.fetchone()[0], lat, lon)


def eonet_rows(cur, feed):
    latest = {}
    for f in feed["features"]:
        p, g = f["properties"], f["geometry"]
        point = g["coordinates"]
        while isinstance(point[0], list):  # polygon: use its first point
            point = point[0]
        row = (p["id"], "eonet", p["categories"][0]["title"], p["title"], None,
               p["date"], point[1], point[0])
        if p["id"] not in latest or p["date"] > latest[p["id"]][5]:
            latest[p["id"]] = row
    yield from latest.values()


def extract_load():
    conn = psycopg2.connect(DSN)
    with conn, conn.cursor() as cur:
        cur.execute(SCHEMA)
        for s in SITES:
            cur.execute("""INSERT INTO sites VALUES (%s,%s,%s,%s) ON CONFLICT (name)
              DO UPDATE SET lat=EXCLUDED.lat, lon=EXCLUDED.lon, radius_km=EXCLUDED.radius_km""", s)
        for source, url, parse in (("usgs", USGS, usgs_rows), ("eonet", EONET, eonet_rows)):
            response = requests.get(url, timeout=60)
            response.raise_for_status()
            feed = response.json()
            cur.execute("INSERT INTO raw_feeds (source, payload) VALUES (%s,%s)",
                        (source, json.dumps(feed)))
            for row in list(parse(cur, feed)):
                cur.execute(UPSERT, row)
        cur.execute("DELETE FROM raw_feeds WHERE fetched_at < now() - interval '7 days'")
    conn.close()


def send_alerts():
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    conn = psycopg2.connect(DSN)
    with conn, conn.cursor() as cur:
        cur.execute("""
          SELECT e.event_id, s.name, e.title,
                 ST_Distance(ST_MakePoint(e.lon,e.lat)::geography,
                             ST_MakePoint(s.lon,s.lat)::geography)/1000
          FROM events e JOIN sites s ON ST_DWithin(
                 ST_MakePoint(e.lon,e.lat)::geography,
                 ST_MakePoint(s.lon,s.lat)::geography, s.radius_km*1000)
          WHERE NOT EXISTS (SELECT 1 FROM alerts a
                            WHERE a.event_id=e.event_id AND a.site=s.name)""")
        pending = cur.fetchall()
    for event_id, site, title, km in pending:
        text = f"{title} ({km:.0f} km from {site})"
        if token and chat:
            requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          data={"chat_id": chat, "text": text}, timeout=30).raise_for_status()
        print(text)
        with conn, conn.cursor() as cur:
            cur.execute("INSERT INTO alerts VALUES (%s,%s) ON CONFLICT DO NOTHING", (event_id, site))
    conn.close()
