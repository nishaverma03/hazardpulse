import os
import sys
from pathlib import Path

import psycopg2
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "dags"))
from history import ensure_table, load_quakes


@pytest.mark.skipif(not os.getenv("TEST_DSN"), reason="needs a database")
def test_reload_is_idempotent_and_applies_revisions():
    conn = psycopg2.connect(os.environ["TEST_DSN"])
    ensure_table(conn)
    quake = {"id": "t1", "properties": {"mag": 5.0, "time": 0},
             "geometry": {"coordinates": [10, 20, 5]}}
    load_quakes(conn, [quake])
    quake["properties"]["mag"] = 5.4
    load_quakes(conn, [quake])
    with conn.cursor() as cur:
        cur.execute("SELECT count(*), max(magnitude) FROM quake_history WHERE event_id='t1'")
        count, magnitude = cur.fetchone()
    assert count == 1 and round(magnitude, 1) == 5.4
    conn.close()
