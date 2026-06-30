"""
AQI Dashboard
Run: streamlit run dashboard/app.py
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

import streamlit as st
from streamlit_autorefresh import st_autorefresh
import pandas as pd
import psycopg2
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta

from config.settings import DB_CONFIG

st.set_page_config(
    page_title="AirSense | India AQI Monitor",
    page_icon="🌫️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------- CUSTOM STYLING ----------
# Deliberately not using Streamlit defaults: custom font stack, card components,
# muted dark palette instead of the default light theme, and removing the
# default Streamlit chrome.
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

#MainMenu, footer, header {visibility: hidden;}

.stApp {
    background: linear-gradient(180deg, #0d1117 0%, #131a23 100%);
}

.metric-card {
    background: #161d27;
    border: 1px solid #232b38;
    border-radius: 14px;
    padding: 20px 22px;
    margin-bottom: 14px;
}

.metric-label {
    font-size: 12px;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: #8b96a5;
    font-weight: 500;
    margin-bottom: 6px;
}

.metric-value {
    font-size: 32px;
    font-weight: 700;
    color: #f0f3f7;
    font-family: 'JetBrains Mono', monospace;
}

.metric-sub {
    font-size: 13px;
    color: #6e7889;
    margin-top: 4px;
}

.aqi-badge {
    display: inline-block;
    padding: 4px 14px;
    border-radius: 20px;
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.02em;
}

.section-title {
    font-size: 15px;
    font-weight: 600;
    color: #c4cbd6;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin: 28px 0 12px 0;
    border-left: 3px solid #3b82f6;
    padding-left: 10px;
}

.app-header {
    font-size: 26px;
    font-weight: 700;
    color: #f0f3f7;
    margin-bottom: 2px;
}

.app-subheader {
    font-size: 14px;
    color: #6e7889;
    margin-bottom: 18px;
}

[data-testid="stSidebar"] {
    background: #0d1117;
    border-right: 1px solid #1e2530;
}
</style>
""", unsafe_allow_html=True)

AQI_COLORS = {
    "Good": "#22c55e",
    "Moderate": "#eab308",
    "Unhealthy for Sensitive Groups": "#f97316",
    "Unhealthy": "#ef4444",
    "Very Unhealthy": "#a855f7",
    "Hazardous": "#7f1d1d",
    "Unknown": "#475569",
}

HEALTH_ADVISORY = {
    "Good": "Air quality is satisfactory. Enjoy outdoor activities as normal.",
    "Moderate": "Acceptable air quality. Unusually sensitive individuals should consider reducing prolonged outdoor exertion.",
    "Unhealthy for Sensitive Groups": "Sensitive groups (children, elderly, asthmatics) should limit prolonged outdoor exertion.",
    "Unhealthy": "Everyone may begin to experience health effects. Limit prolonged outdoor exertion.",
    "Very Unhealthy": "Health alert: everyone may experience more serious health effects. Avoid outdoor exertion.",
    "Hazardous": "Health warning of emergency conditions. Entire population is likely affected. Stay indoors.",
    "Unknown": "No recent reading available for this station.",
}


@st.cache_data(ttl=300)
def load_latest_readings():
    conn = psycopg2.connect(**DB_CONFIG)
    query = """
        SELECT DISTINCT ON (c.city_name)
            c.city_name, c.state_name, f.extracted_at, f.overall_aqi, f.aqi_category,
            f.pm25, f.pm10, f.no2, f.so2, f.co, f.o3, f.dominant_pollutant
        FROM fact_aqi_reading f
        JOIN dim_city c ON c.city_id = f.city_id
        ORDER BY c.city_name, f.extracted_at DESC
    """
    df = pd.read_sql(query, conn)
    conn.close()
    return df


@st.cache_data(ttl=300)
def load_city_history(city_name: str, days: int = 7):
    conn = psycopg2.connect(**DB_CONFIG)
    query = """
        SELECT f.extracted_at, f.overall_aqi, f.aqi_category,
               f.pm25, f.pm10, f.no2, f.so2, f.co, f.o3
        FROM fact_aqi_reading f
        JOIN dim_city c ON c.city_id = f.city_id
        WHERE c.city_name = %s
          AND f.extracted_at >= NOW() - INTERVAL '%s days'
        ORDER BY f.extracted_at ASC
    """
    df = pd.read_sql(query, conn, params=(city_name, days))
    conn.close()
    return df


# ---------- SIDEBAR ----------
with st.sidebar:
    st.markdown("### 🌫️ AirSense")
    st.caption("India Air Quality Monitor")
    st.divider()

    auto_refresh = st.toggle("Auto-refresh", value=True)
    refresh_minutes = st.selectbox("Every", [1, 5, 10, 15], index=1, disabled=not auto_refresh)

    if auto_refresh:
        st_autorefresh(interval=refresh_minutes * 60 * 1000, key="auto_refresh_timer")
        st.cache_data.clear()  # ensure each auto-refresh tick pulls fresh rows, not the 5-min cache

    try:
        latest = load_latest_readings()
    except Exception as e:
        st.error(f"Could not connect to database. Run the pipeline at least once first.\n\n{e}")
        st.stop()

    if latest.empty:
        st.warning("No data yet. Run `python run_pipeline.py` first.")
        st.stop()

    city_list = sorted(latest["city_name"].unique())
    selected_city = st.selectbox("Select City", city_list, index=city_list.index("Delhi") if "Delhi" in city_list else 0)

    days_range = st.radio("Trend window", [3, 7, 14], index=1, horizontal=True)

    st.divider()
    status = f"Auto-refreshing every {refresh_minutes} min" if auto_refresh else "Auto-refresh off"
    st.caption(f"{status} · Last data: {latest['extracted_at'].max().strftime('%d %b, %I:%M %p')}")
    if st.button("🔄 Refresh now"):
        st.cache_data.clear()
        st.rerun()


# ---------- HEADER ----------
st.markdown('<div class="app-header">Air Quality Overview</div>', unsafe_allow_html=True)
st.markdown(f'<div class="app-subheader">Live readings across {len(city_list)} Indian cities · Updated hourly</div>', unsafe_allow_html=True)

city_row = latest[latest["city_name"] == selected_city].iloc[0]
category = city_row["aqi_category"]
color = AQI_COLORS.get(category, "#475569")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-label">{selected_city} — Current AQI</div>
        <div class="metric-value" style="color:{color}">{int(city_row['overall_aqi'])}</div>
        <span class="aqi-badge" style="background:{color}22; color:{color};">{category}</span>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-label">PM2.5</div>
        <div class="metric-value">{city_row['pm25'] if pd.notna(city_row['pm25']) else '—'}</div>
        <div class="metric-sub">µg/m³</div>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-label">PM10</div>
        <div class="metric-value">{city_row['pm10'] if pd.notna(city_row['pm10']) else '—'}</div>
        <div class="metric-sub">µg/m³</div>
    </div>
    """, unsafe_allow_html=True)

with col4:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-label">Dominant Pollutant</div>
        <div class="metric-value" style="font-size:24px;">{(city_row['dominant_pollutant'] or '—').upper()}</div>
        <div class="metric-sub">primary contributor</div>
    </div>
    """, unsafe_allow_html=True)

st.info(f"**Health Advisory:** {HEALTH_ADVISORY.get(category, '')}")

# ---------- TREND ----------
st.markdown('<div class="section-title">AQI Trend</div>', unsafe_allow_html=True)
history = load_city_history(selected_city, days_range)

if not history.empty:
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=history["extracted_at"], y=history["overall_aqi"],
        mode="lines+markers", line=dict(color="#3b82f6", width=2),
        marker=dict(size=5), fill="tozeroy", fillcolor="rgba(59,130,246,0.08)",
        name="AQI",
    ))
    fig.update_layout(
        template="plotly_dark",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=10, b=10),
        height=320,
        xaxis_title=None, yaxis_title="AQI",
        font=dict(family="Inter", color="#c4cbd6"),
    )
    st.plotly_chart(fig, use_container_width=True)
else:
    st.caption("Not enough history yet — run the pipeline a few more times to build a trend.")

# ---------- POLLUTANT BREAKDOWN ----------
left, right = st.columns([1, 1])

with left:
    st.markdown('<div class="section-title">Pollutant Breakdown</div>', unsafe_allow_html=True)
    pollutant_data = {
        "Pollutant": ["PM2.5", "PM10", "NO2", "SO2", "CO", "O3"],
        "Level": [city_row[k] for k in ["pm25", "pm10", "no2", "so2", "co", "o3"]],
    }
    pdf = pd.DataFrame(pollutant_data).dropna()
    fig2 = px.bar(pdf, x="Level", y="Pollutant", orientation="h", color="Level",
                  color_continuous_scale=["#22c55e", "#eab308", "#ef4444"])
    fig2.update_layout(
        template="plotly_dark", plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=10, b=10), height=300, showlegend=False,
        coloraxis_showscale=False, font=dict(family="Inter", color="#c4cbd6"),
    )
    st.plotly_chart(fig2, use_container_width=True)

with right:
    st.markdown('<div class="section-title">All Cities — Current AQI</div>', unsafe_allow_html=True)
    rank_df = latest[["city_name", "overall_aqi", "aqi_category"]].sort_values("overall_aqi", ascending=False)
    rank_df["color"] = rank_df["aqi_category"].map(AQI_COLORS)
    fig3 = px.bar(rank_df, x="overall_aqi", y="city_name", orientation="h",
                  color="aqi_category", color_discrete_map=AQI_COLORS)
    fig3.update_layout(
        template="plotly_dark", plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=10, b=10), height=300,
        legend_title=None, yaxis_title=None, xaxis_title="AQI",
        font=dict(family="Inter", color="#c4cbd6"),
    )
    st.plotly_chart(fig3, use_container_width=True)

st.markdown("---")
st.caption("Data source: World Air Quality Index (WAQI) Project · Pipeline built with PySpark, PostgreSQL & Streamlit")
