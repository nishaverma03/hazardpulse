import pandas as pd
import psycopg2
import streamlit as st

st.title("HazardPulse")


def query(sql):
    conn = psycopg2.connect("host=db dbname=hazard user=hazard password=hazard")
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            return pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
    finally:
        conn.close()


try:
    events = query("SELECT * FROM analytics.stg_events ORDER BY event_time DESC")
    risk = query("SELECT * FROM analytics.site_risk ORDER BY nearby_events DESC")
except psycopg2.Error:
    st.info("No data yet. Wait for the first Airflow run, then refresh.")
    st.stop()

st.metric("Events stored", len(events))
st.map(events, latitude="lat", longitude="lon")
st.subheader("Risk by site")
st.dataframe(risk, hide_index=True)
st.subheader("Latest events")
st.dataframe(events[["event_time", "category", "title"]].head(50), hide_index=True)
