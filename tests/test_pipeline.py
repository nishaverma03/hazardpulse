import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "dags"))
from pipeline import SITES, eonet_rows


def feature(date, coordinates):
    return {"properties": {"id": "E1", "title": "Fire", "date": date,
                           "categories": [{"title": "Wildfires"}]},
            "geometry": {"coordinates": coordinates}}


def test_keeps_only_latest_position():
    feed = {"features": [feature("2026-01-02", [20, 10]), feature("2026-01-01", [0, 0])]}
    rows = list(eonet_rows(None, feed))
    assert len(rows) == 1
    assert rows[0][6:] == (10, 20)  # (lat, lon)


def test_polygon_uses_first_point():
    feed = {"features": [feature("2026-01-01", [[[30, 40], [31, 41]]])]}
    assert list(eonet_rows(None, feed))[0][6:] == (40, 30)


def test_sites_are_valid():
    for _, lat, lon, radius in SITES:
        assert -90 <= lat <= 90 and -180 <= lon <= 180 and radius > 0
