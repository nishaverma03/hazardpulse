import json
import urllib.request
from html import escape

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

st.set_page_config(page_title="HazardPulse", page_icon="🌍", layout="wide")
st.markdown("""<style>
.stApp {background: radial-gradient(circle at top right,#16233f 0%,#0b0f19 45%); color:#e5e9f0;}
.block-container {max-width:1400px; padding-top:3rem;}
.hero, .card {border:1px solid #2b3a58; background:linear-gradient(120deg,#1a2438,#111827);}
.hero {border-radius:16px; padding:22px 28px; margin-bottom:14px;}
.hero h1 {margin:0; padding:0; color:#fff;} .muted {color:#8b97ad; font-size:.85rem;}
.card {border-top:3px solid #2dd4bf; border-radius:10px; padding:14px 18px; margin-bottom:14px;}
.value {font-size:2rem; font-weight:700; color:#fff;}
.item {border-left:3px solid #ff6b57; background:#161c2a; padding:7px 11px; margin-bottom:8px; font-size:.85rem;}
</style>""", unsafe_allow_html=True)

USGS = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson"
NASA = "https://eonet.gsfc.nasa.gov/api/v3/events/geojson?status=open&days=7"
COLORS = {"Earthquake": "#ff6b57", "Wildfires": "#ffb020", "Severe Storms": "#4aa3ff", "Volcanoes": "#b47cff"}


@st.cache_data(ttl=120, show_spinner="Loading latest events...")
def load():
    rows, failed = {}, []
    for name, url in (("USGS", USGS), ("NASA EONET", NASA)):
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                features = json.load(response)["features"]
        except OSError:
            failed.append(name)
            continue
        for f in features:
            p, point = f["properties"], f["geometry"]["coordinates"]
            while isinstance(point[0], list):
                point = point[0]
            quake = name == "USGS"
            key = f["id"] if quake else p["id"]
            when = pd.to_datetime(p["time"], unit="ms", utc=True) if quake else pd.to_datetime(p["date"], utc=True)
            if key not in rows or when > rows[key]["time"]:
                rows[key] = {"category": "Earthquake" if quake else p["categories"][0]["title"],
                             "title": p["title"], "magnitude": p["mag"] if quake else None,
                             "time": when, "lon": point[0], "lat": point[1]}
    columns = ["category", "title", "magnitude", "time", "lon", "lat"]
    return pd.DataFrame(list(rows.values()), columns=columns), failed, pd.Timestamp.now(tz="UTC")


@st.fragment(run_every=120)
def dashboard():
    events, failed, checked = load()
    st.markdown(f'<div class="hero"><h1>🌍 HazardPulse</h1><span class="muted">Global earthquakes and natural '
                f'events · checked {checked:%d %b, %H:%M} UTC</span></div>', unsafe_allow_html=True)
    if failed:
        st.warning(f"Could not reach: {', '.join(failed)}")
    if events.empty:
        return
    events["magnitude"] = pd.to_numeric(events["magnitude"])
    options = sorted(events["category"].unique())
    chosen = st.multiselect("Show categories", options, default=options)
    view = events[events["category"].isin(chosen)].copy()
    peak = view["magnitude"].max()
    cards = [("Events", len(view)), ("Earthquakes", int((view["category"] == "Earthquake").sum())),
             ("Magnitude 4.5+", int((view["magnitude"] >= 4.5).sum())),
             ("Peak magnitude", "–" if pd.isna(peak) else f"{peak:.1f}")]
    for col, (label, value) in zip(st.columns(4), cards):
        col.markdown(f'<div class="card"><div class="muted">{label}</div><div class="value">{value}</div></div>',
                     unsafe_allow_html=True)
    left, right = st.columns([3, 1])
    points = view[["lon", "lat", "title"]].copy()
    points["fill"] = view["category"].map(
        lambda c: [int(COLORS.get(c, "#50dca0")[i:i + 2], 16) for i in (1, 3, 5)])
    points["size"] = view["magnitude"].fillna(4) ** 2 * 7000
    left.pydeck_chart(pdk.Deck(
        layers=[pdk.Layer("ScatterplotLayer", data=points, get_position="[lon, lat]", get_fill_color="fill",
                          get_radius="size", radius_min_pixels=4, radius_max_pixels=20, pickable=True)],
        map_provider="carto", map_style="dark", tooltip={"text": "{title}"},
        initial_view_state=pdk.ViewState(latitude=20, longitude=10, zoom=0.4)), height=520)
    right.markdown("**Strongest earthquakes**")
    for e in view.dropna(subset=["magnitude"]).nlargest(7, "magnitude").itertuples():
        right.markdown(f'<div class="item">{escape(e.title)}<br><span class="muted">{e.time:%d %b, %H:%M} UTC'
                       '</span></div>', unsafe_allow_html=True)
    st.markdown("**Earthquake activity by hour**")
    quakes = view[view["category"] == "Earthquake"]
    st.altair_chart(alt.Chart(quakes).mark_bar(color="#2dd4bf").encode(
        x=alt.X("yearmonthdatehours(time):T", title=None), y=alt.Y("count()", title="Earthquakes")),
        use_container_width=True)
    st.caption("Sources: USGS and NASA EONET. Not an official warning system.")


dashboard()
