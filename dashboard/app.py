import json
import time
import urllib.request
from html import escape

import altair as alt
import pandas as pd
import psycopg2
import pydeck as pdk
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="HazardPulse", page_icon="🌍", layout="wide")

st.markdown("""<style>
.block-container {padding-top: 3rem; max-width: 1500px;}
.top {display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid #263044; padding-bottom:14px; margin-bottom:18px;}
.brand {font-size:1.7rem; font-weight:700;} .sub {color:#8b97ad; font-size:.85rem;}
.pill {border-radius:20px; padding:5px 14px; font-size:.8rem; font-weight:600;}
.live {background:#0f3b2c; color:#4ade80;} .stale {background:#43320c; color:#fbbf24;}
.card {background:#161c2a; border:1px solid #263044; border-radius:10px; padding:14px 18px;}
.label {color:#8b97ad; font-size:.75rem; text-transform:uppercase; letter-spacing:.08em;}
.value {font-size:1.9rem; font-weight:700;}
.item {border-left:3px solid; padding:6px 10px; margin-bottom:8px; background:#161c2a; font-size:.85rem;}
.stApp {background: radial-gradient(circle at top right, #16233f 0%, #0b0f19 45%);}
.top {background: linear-gradient(110deg,#17233d,#111827); border:1px solid #2b3a58; border-radius:16px; padding:22px 26px;}
.brand {font-size:2.3rem; letter-spacing:-.02em;}
.card {background: linear-gradient(160deg,#1a2438,#121826); border-top:3px solid #2dd4bf; min-height:105px;}
.stTabs [data-baseweb="tab"] p {font-size:1rem; font-weight:600;}
header[data-testid="stHeader"] {background:transparent;}
.stApp {background: radial-gradient(circle at 10% 0%,#3b0764 0%,transparent 40%), radial-gradient(circle at 90% 10%,#083344 0%,transparent 45%), #05060f;}
.top {border:1px solid #7c3aed; box-shadow:0 0 45px rgba(124,58,237,.35);}
.brand {font-size:3.2rem; font-weight:900; background:linear-gradient(90deg,#22d3ee,#a78bfa,#fb7185); -webkit-background-clip:text; -webkit-text-fill-color:transparent;}
.card {border:1px solid rgba(34,211,238,.35); border-top:3px solid #22d3ee; box-shadow:0 0 24px rgba(34,211,238,.18); transition:transform .2s;}
.card:hover {transform:translateY(-4px); box-shadow:0 0 34px rgba(167,139,250,.5);}
.value {font-size:2.5rem; font-weight:900;}
.item {border-radius:8px; border-left-width:4px;}
.pill {animation:pulse 1.6s infinite;}
@keyframes pulse {50% {box-shadow:0 0 18px currentColor;}}
</style>""", unsafe_allow_html=True)

st.session_state.loaded_at = time.time()


@st.fragment(run_every=60)
def auto_refresh():
    if time.time() - st.session_state.loaded_at >= 55:
        st.rerun()


auto_refresh()

COLORS = {"Earthquake": "#ff6b57", "Wildfires": "#ffb020", "Severe Storms": "#4aa3ff", "Volcanoes": "#b47cff"}


def rgb(hex_color):
    return [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]


@st.cache_data(ttl=60)
def query(sql):
    conn = psycopg2.connect("host=db dbname=hazard user=hazard password=hazard")
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            return pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
    finally:
        conn.close()


try:
    events = query("SELECT * FROM analytics.stg_events")
    risk = query("SELECT * FROM analytics.site_risk")
    sites = query("SELECT * FROM sites")
    loads = query("SELECT source, max(fetched_at) AS last_load, count(*) AS snapshots FROM raw_feeds GROUP BY source")
except psycopg2.Error:
    st.info("Waiting for the first pipeline run. Refresh in a minute.")
    st.stop()

events["event_time"] = pd.to_datetime(events["event_time"], utc=True)
events["magnitude"] = pd.to_numeric(events["magnitude"])
last = pd.to_datetime(loads["last_load"], utc=True).min()
age = int((pd.Timestamp.now(tz="UTC") - last).total_seconds() // 60)
status, text = ("live", "● LIVE") if age <= 25 else ("stale", "● DATA DELAYED")

st.markdown(f"""<div class="top"><div><div class="brand">🌍 HazardPulse</div>
<div class="sub">Global hazard intelligence · oldest source updated {age} min ago</div></div>
<span class="pill {status}">{text}</span></div>""", unsafe_allow_html=True)

with st.sidebar:
    st.subheader("Filters")
    options = sorted(events["category"].unique())
    chosen = st.multiselect("Category", options, default=options)
    min_mag = st.slider("Minimum earthquake magnitude", 2.5, 8.0, 2.5, 0.1)
    zones = st.toggle("Show monitored zones", True)
    st.caption("USGS · NASA EONET")

is_quake = events["category"] == "Earthquake"
view = events[events["category"].isin(chosen) & (~is_quake | (events["magnitude"] >= min_mag))].copy()
view["color"] = view["category"].map(lambda c: COLORS.get(c, "#50dca0"))
top_mag = view["magnitude"].max()

for col, (label, value) in zip(st.columns(4), [
        ("Events tracked", len(view)),
        ("Magnitude 4.5+", int((view["magnitude"] >= 4.5).sum())),
        ("Peak magnitude", "–" if pd.isna(top_mag) else f"{top_mag:.1f}"),
        ("Sites affected", f"{int((risk['nearby_events'] > 0).sum())} of {len(risk)}")]):
    col.markdown(f'<div class="card"><div class="label">{label}</div><div class="value">{value}</div></div>',
                 unsafe_allow_html=True)

st.write("")
globe, overview, live, analytics, health = st.tabs(["🌐 3D globe", "🗺️ Global map", "⚡ Live now", "📊 Analytics", "🩺 Pipeline health"])

with overview:
    left, right = st.columns([3, 1])
    with left:
        points = view[["lat", "lon", "title", "category"]].copy()
        points["fill"] = view["color"].map(rgb)
        points["size"] = view["magnitude"].fillna(4) ** 2 * 6000
        points["height"] = view["magnitude"].fillna(3) ** 3
        layers = [
            pdk.Layer("ScatterplotLayer", data=points, get_position="[lon, lat]", get_fill_color="fill",
                      get_radius="size", radius_min_pixels=8, radius_max_pixels=30, opacity=0.25),
            pdk.Layer("ColumnLayer", data=points, get_position="[lon, lat]", get_fill_color="fill",
                      get_elevation="height", elevation_scale=12000, radius=170000,
                      extruded=True, pickable=True)]
        if zones:
            rings = sites.assign(radius=sites["radius_km"] * 1000, title=sites["name"], category="Monitored site")
            layers.insert(0, pdk.Layer("ScatterplotLayer", data=rings, get_position="[lon, lat]",
                                       get_radius="radius", radius_min_pixels=9, filled=True,
                                       get_fill_color=[45, 212, 191, 40], stroked=True,
                                       get_line_color=[45, 212, 191], line_width_min_pixels=2, pickable=True))
        if zones:
            layers.append(pdk.Layer("TextLayer", data=sites, get_position="[lon, lat]", get_text="name",
                                    get_size=13, get_color=[94, 234, 212], get_pixel_offset=[0, 22]))
        st.pydeck_chart(pdk.Deck(layers=layers, map_provider="carto", map_style="dark",
                                 initial_view_state=pdk.ViewState(latitude=15, longitude=10, zoom=0.5, pitch=50, bearing=-8),
                                 tooltip={"text": "{title}\n{category}"}), height=620)
        st.caption("◯ Teal ring: 500 km monitored zone · 🔴 Earthquake · 🟠 Wildfire · 🔵 Storm · refreshes every minute")
    with right:
        st.markdown("**Priority feed**")
        order = view.sort_values(["magnitude", "event_time"], ascending=False, na_position="last")
        for e in order.head(7).itertuples():
            st.markdown(f'<div class="item" style="border-color:{e.color}">{escape(str(e.title))}<br>'
                        f'<span class="sub">{e.event_time:%d %b, %H:%M} UTC</span></div>',
                        unsafe_allow_html=True)

with analytics:
    a, b = st.columns(2)
    scale = alt.Scale(domain=list(COLORS), range=list(COLORS.values()))
    with a:
        st.markdown("**Category mix**")
        st.altair_chart(alt.Chart(view).mark_arc(innerRadius=70).encode(
            theta="count()", color=alt.Color("category:N", scale=scale, title=None),
            tooltip=["category:N", "count()"]), use_container_width=True)
    with b:
        st.markdown("**Earthquake magnitude distribution**")
        st.altair_chart(alt.Chart(view[view["category"] == "Earthquake"]).mark_bar(color="#ff6b57").encode(
            x=alt.X("magnitude:Q", bin=alt.Bin(step=0.5), title="Magnitude"),
            y=alt.Y("count()", title="Events")), use_container_width=True)
    st.markdown("**Site exposure** (all stored events)")
    table = risk.sort_values("nearby_events", ascending=False)
    st.dataframe(pd.DataFrame({
        "Site": table["site"],
        "Status": table["nearby_events"].map(lambda n: "⚠️ Activity nearby" if n else "✅ Clear"),
        "Nearby events": table["nearby_events"],
        "Max magnitude": table["max_magnitude"].map(lambda m: "–" if pd.isna(m) else f"{m:.1f}")}),
        hide_index=True, use_container_width=True)

with health:
    st.markdown("**Source freshness**")
    st.dataframe(loads, hide_index=True, use_container_width=True, column_config={
        "source": "Source", "snapshots": "Raw snapshots kept (7 days)",
        "last_load": st.column_config.DatetimeColumn("Last successful load (UTC)",
                                                     format="DD MMM, HH:mm", timezone="UTC")})
    st.markdown("**Data quality checks**")
    checks = {
        "Event IDs are unique": not events["event_id"].duplicated().any(),
        "Coordinates are present": bool(events[["lat", "lon"]].notna().all().all()),
        "Earthquakes have a magnitude": bool(events.loc[is_quake, "magnitude"].notna().all()),
        "Sources loaded in the last 25 minutes": age <= 25}
    for col, (name, ok) in zip(st.columns(len(checks)), checks.items()):
        col.markdown(f'<div class="card"><div class="label">{name}</div><div class="value">'
                     f'{"✅ Pass" if ok else "❌ Fail"}</div></div>', unsafe_allow_html=True)

    st.markdown("**Records received per load** (last 24 hours)")
    volume = query("""SELECT fetched_at, source, jsonb_array_length(payload->'features') AS records
                      FROM raw_feeds WHERE fetched_at > now() - interval '24 hours'""")
    st.altair_chart(alt.Chart(volume).mark_line(point=True).encode(
        x=alt.X("fetched_at:T", title=None), y=alt.Y("records:Q", title="Records"),
        color=alt.Color("source:N", title=None)), use_container_width=True)

    st.markdown("**Alert log**")
    log = query("""SELECT a.sent_at, a.site, e.title FROM alerts a
                   JOIN events e USING (event_id) ORDER BY a.sent_at DESC LIMIT 20""")
    st.dataframe(log, hide_index=True, use_container_width=True,
                 column_config={"sent_at": "Processed at", "site": "Site", "title": "Event"})
    st.caption("USGS + NASA EONET → Airflow → PostgreSQL/PostGIS → dbt → Streamlit")


@st.fragment(run_every=30)
def live_section():
    url = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_hour.geojson"
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            features = json.load(response)["features"]
    except OSError:
        st.warning("Can't reach USGS right now. Trying again in 30 seconds.")
        return
    now = pd.Timestamp.now(tz="UTC")
    rows = sorted((f["properties"] for f in features if f["properties"]["mag"] is not None),
                  key=lambda p: p["time"], reverse=True)
    st.caption(f"Direct from USGS, separate from the stored pipeline data · checked {now:%H:%M:%S} UTC")
    a, b, c = st.columns(3)
    ago = lambda p: max(int((now.timestamp() - p["time"] / 1000) // 60), 0)
    for col, label, value in ((a, "Quakes in the past hour", len(rows)),
                              (b, "Strongest", f"{max(p['mag'] for p in rows):.1f}" if rows else "–"),
                              (c, "Most recent", f"{ago(rows[0])} min ago" if rows else "–")):
        col.markdown(f'<div class="card"><div class="label">{label}</div><div class="value">{value}</div></div>',
                     unsafe_allow_html=True)
    st.write("")
    points = pd.DataFrame([{"lon": f["geometry"]["coordinates"][0], "lat": f["geometry"]["coordinates"][1],
                            "title": f["properties"]["title"], "size": max(f["properties"]["mag"], 1) ** 2 * 20000}
                           for f in features if f["properties"]["mag"] is not None],
                          columns=["lon", "lat", "title", "size"])
    st.pydeck_chart(pdk.Deck(
        layers=[pdk.Layer("ScatterplotLayer", data=points, get_position="[lon, lat]", get_radius="size",
                          radius_min_pixels=6, get_fill_color=[45, 212, 191, 180], pickable=True)],
        map_provider="carto", map_style="dark", tooltip={"text": "{title}"},
        initial_view_state=pdk.ViewState(latitude=25, longitude=-60, zoom=0.5)), height=380)
    for p in rows[:12]:
        color = "#ff6b57" if p["mag"] >= 4.5 else "#ffb020" if p["mag"] >= 2.5 else "#2dd4bf"
        st.markdown(f'<div class="item" style="border-color:{color}"><b>M {p["mag"]:.1f}</b> · '
                    f'{escape(str(p["place"]))} <span class="sub">· {ago(p)} min ago</span></div>',
                    unsafe_allow_html=True)


with live:
    live_section()


GLOBE = """<div id="g" style="border:1px solid #334155;border-radius:18px;overflow:hidden;background:#02030a"></div>
<script src="https://cdn.jsdelivr.net/npm/globe.gl@2.32.0/dist/globe.gl.min.js"></script>
<script>
const data = __DATA__;
const el = document.getElementById('g');
const img = 'https://cdn.jsdelivr.net/npm/three-globe@2.31.0/example/img/';
const world = Globe()(el).width(el.clientWidth).height(640)
  .globeImageUrl(img + 'earth-night.jpg').bumpImageUrl(img + 'earth-topology.png')
  .backgroundImageUrl(img + 'night-sky.png').atmosphereColor('#22d3ee').atmosphereAltitude(0.22)
  .pointsData(data).pointLat('lat').pointLng('lon').pointColor('color').pointRadius(0.5)
  .pointAltitude(d => Math.pow(d.mag, 3) / 600).pointLabel('label')
  .ringsData(data.filter(d => d.mag >= 4.5)).ringLat('lat').ringLng('lon')
  .ringColor(d => () => d.color).ringMaxRadius(6).ringPropagationSpeed(2).ringRepeatPeriod(900);
world.controls().autoRotate = true;
world.controls().autoRotateSpeed = 0.7;
world.pointOfView({lat: 20, lng: -100, altitude: 2.2});
window.addEventListener('resize', () => world.width(el.clientWidth));
</script>"""

with globe:
    spots = [{"lat": e.lat, "lon": e.lon, "color": e.color,
              "mag": 3.0 if pd.isna(e.magnitude) else float(e.magnitude), "label": escape(str(e.title))}
             for e in view.itertuples()]
    components.html(GLOBE.replace("__DATA__", json.dumps(spots).replace("</", "<\\/")), height=660)
    st.caption("Drag to rotate · scroll to zoom · hover for details · taller means stronger · rings mark M4.5+")
