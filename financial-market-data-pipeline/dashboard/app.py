"""
app.py - Streamlit Dashboard
------------------------------
Main dashboard for the Financial Market Data Pipeline.
Shows price trends, moving averages, volume, gainers/losers.

Run with: streamlit run dashboard/app.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime

from src.utils.config import config
from src.database.db_manager import DBManager
from src.monitoring.health_check import PipelineHealthChecker

# ============================================================
# PAGE CONFIG
# ============================================================
st.set_page_config(
    page_title="Financial Market Pipeline",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .metric-card {
        background: #1e2130;
        border: 1px solid #2d3250;
        border-radius: 10px;
        padding: 15px;
        margin: 5px 0;
    }
    .status-healthy { color: #00c853; font-weight: bold; }
    .status-warning { color: #ffd600; font-weight: bold; }
    .status-error   { color: #ff1744; font-weight: bold; }
    .stSelectbox > div > div { background: #1e2130; }
</style>
""", unsafe_allow_html=True)


# ============================================================
# DATA LOADING
# ============================================================
@st.cache_resource
def get_db():
    return DBManager(config.DATABASE_PATH)


@st.cache_data(ttl=300)  # Cache for 5 minutes
def load_historical(symbol=None, days=90):
    db = get_db()
    return db.get_historical_prices(symbol=symbol, days=days)


@st.cache_data(ttl=60)
def load_top_gainers():
    return get_db().get_top_gainers()


@st.cache_data(ttl=60)
def load_top_losers():
    return get_db().get_top_losers()


@st.cache_data(ttl=300)
def load_volatility():
    return get_db().get_volatility_ranking()


@st.cache_data(ttl=300)
def load_pipeline_runs():
    return get_db().get_pipeline_runs()


@st.cache_data(ttl=300)
def load_ingestion_logs():
    return get_db().get_ingestion_logs()


# ============================================================
# SIDEBAR
# ============================================================
with st.sidebar:
    st.image("https://img.icons8.com/fluency/48/combo-chart.png", width=48)
    st.title("Market Pipeline")
    st.caption("Financial Data Engineering Portfolio")
    st.divider()

    page = st.radio("Navigate", [
        "📊 Market Overview",
        "📈 Price Charts",
        "🏆 Gainers & Losers",
        "⚡ Volatility",
        "🔧 Pipeline Health"
    ])

    st.divider()
    days_filter = st.slider("History (days)", 7, 90, 30)

    if st.button("🔄 Refresh Data"):
        st.cache_data.clear()
        st.rerun()

    st.caption(f"Last refresh: {datetime.now().strftime('%H:%M:%S')}")


# ============================================================
# PAGE: Market Overview
# ============================================================
if page == "📊 Market Overview":
    st.title("📊 Market Overview")
    st.caption("Latest prices and 24h performance")

    all_symbols = config.STOCK_SYMBOLS + [c.upper() + "-USD" for c in config.CRYPTO_SYMBOLS]

    df = load_historical(days=days_filter)

    if df.empty:
        st.warning("No data available. Run `python run_pipeline.py` first to fetch data.")
        st.code("python run_pipeline.py", language="bash")
    else:
        # Latest price per symbol
        latest = df.sort_values("date").groupby("symbol").last().reset_index()

        # Summary metrics
        stocks = latest[latest["symbol"].isin(config.STOCK_SYMBOLS)]
        cryptos = latest[~latest["symbol"].isin(config.STOCK_SYMBOLS)]

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Assets Tracked", len(latest))
        with col2:
            st.metric("Stocks", len(stocks))
        with col3:
            st.metric("Cryptos", len(cryptos))
        with col4:
            avg_return = latest["daily_return_pct"].mean()
            st.metric("Avg Daily Return", f"{avg_return:.2f}%")

        st.divider()

        # Price table
        st.subheader("Latest Prices")
        display_df = latest[["symbol", "close_price", "daily_return_pct",
                               "moving_avg_7d", "volume"]].copy()
        display_df.columns = ["Symbol", "Close Price", "Daily Return %", "7D MA", "Volume"]
        display_df["Close Price"] = display_df["Close Price"].apply(lambda x: f"${x:,.2f}" if pd.notnull(x) else "N/A")
        display_df["Daily Return %"] = display_df["Daily Return %"].apply(
            lambda x: f"+{x:.2f}%" if (pd.notnull(x) and x > 0) else (f"{x:.2f}%" if pd.notnull(x) else "N/A")
        )
        display_df["7D MA"] = display_df["7D MA"].apply(lambda x: f"${x:,.2f}" if pd.notnull(x) else "N/A")
        display_df["Volume"] = display_df["Volume"].apply(lambda x: f"{x:,.0f}" if pd.notnull(x) else "N/A")

        st.dataframe(display_df, use_container_width=True, hide_index=True)


# ============================================================
# PAGE: Price Charts
# ============================================================
elif page == "📈 Price Charts":
    st.title("📈 Price Charts")

    all_symbols = config.STOCK_SYMBOLS + [c.upper() + "-USD" for c in config.CRYPTO_SYMBOLS]
    selected = st.selectbox("Select Asset", all_symbols)

    df = load_historical(symbol=selected, days=days_filter)

    if df.empty:
        st.warning(f"No data for {selected}. Run the pipeline first.")
    else:
        df["date"] = pd.to_datetime(df["date"])
        latest_close = df["close_price"].iloc[-1]
        first_close = df["close_price"].iloc[0]
        period_return = (latest_close - first_close) / first_close * 100

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Current Price", f"${latest_close:,.2f}")
        with col2:
            st.metric(f"{days_filter}D Return", f"{period_return:+.2f}%")
        with col3:
            avg_vol = df["volatility_7d"].mean()
            st.metric("Avg Volatility (7D)", f"{avg_vol:.2f}%" if pd.notnull(avg_vol) else "N/A")

        # Candlestick / Line chart
        tab1, tab2 = st.tabs(["Price + Moving Averages", "Volume"])

        with tab1:
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=df["date"], y=df["close_price"],
                name="Close Price", line=dict(color="#00b4d8", width=2)
            ))
            if "moving_avg_7d" in df.columns:
                fig.add_trace(go.Scatter(
                    x=df["date"], y=df["moving_avg_7d"],
                    name="7D MA", line=dict(color="#f77f00", width=1.5, dash="dot")
                ))
            if "moving_avg_30d" in df.columns:
                fig.add_trace(go.Scatter(
                    x=df["date"], y=df["moving_avg_30d"],
                    name="30D MA", line=dict(color="#9b5de5", width=1.5, dash="dash")
                ))
            fig.update_layout(
                title=f"{selected} — Price & Moving Averages",
                template="plotly_dark",
                height=450,
                showlegend=True,
                xaxis_title="Date",
                yaxis_title="Price (USD)"
            )
            st.plotly_chart(fig, use_container_width=True)

        with tab2:
            fig2 = px.bar(
                df, x="date", y="volume",
                title=f"{selected} — Daily Volume",
                template="plotly_dark",
                color_discrete_sequence=["#48cae4"]
            )
            fig2.update_layout(height=350)
            st.plotly_chart(fig2, use_container_width=True)


# ============================================================
# PAGE: Gainers & Losers
# ============================================================
elif page == "🏆 Gainers & Losers":
    st.title("🏆 Top Gainers & Losers (24H)")

    gainers = load_top_gainers()
    losers = load_top_losers()

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("🟢 Top Gainers")
        if gainers.empty:
            st.info("No data. Run the pipeline first.")
        else:
            for _, row in gainers.iterrows():
                pct = row.get("price_change_pct_24h", 0) or 0
                st.markdown(f"""
                **{row['symbol']}** — ${row['price']:,.2f}
                <span style='color:#00c853'>▲ {pct:.2f}%</span>
                """, unsafe_allow_html=True)

    with col2:
        st.subheader("🔴 Top Losers")
        if losers.empty:
            st.info("No data. Run the pipeline first.")
        else:
            for _, row in losers.iterrows():
                pct = row.get("price_change_pct_24h", 0) or 0
                st.markdown(f"""
                **{row['symbol']}** — ${row['price']:,.2f}
                <span style='color:#ff1744'>▼ {abs(pct):.2f}%</span>
                """, unsafe_allow_html=True)

    st.divider()

    # Bar chart comparison
    df_hist = load_historical(days=days_filter)
    if not df_hist.empty:
        avg_returns = df_hist.groupby("symbol")["daily_return_pct"].mean().reset_index()
        avg_returns = avg_returns.sort_values("daily_return_pct", ascending=True)
        avg_returns["color"] = avg_returns["daily_return_pct"].apply(
            lambda x: "#00c853" if x >= 0 else "#ff1744"
        )

        fig = px.bar(
            avg_returns, x="daily_return_pct", y="symbol",
            orientation="h",
            title=f"Average Daily Return % — Last {days_filter} Days",
            template="plotly_dark",
            color="daily_return_pct",
            color_continuous_scale=["#ff1744", "#ffffff", "#00c853"],
            color_continuous_midpoint=0
        )
        fig.update_layout(height=400, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)


# ============================================================
# PAGE: Volatility
# ============================================================
elif page == "⚡ Volatility":
    st.title("⚡ Volatility Analysis")

    vol_df = load_volatility()

    if vol_df.empty:
        st.warning("No volatility data. Run the pipeline first.")
    else:
        st.subheader("7-Day Volatility Ranking")
        fig = px.bar(
            vol_df.sort_values("avg_volatility", ascending=False),
            x="symbol", y="avg_volatility",
            title="Average 7-Day Volatility by Asset",
            template="plotly_dark",
            color="avg_volatility",
            color_continuous_scale="RdYlGn_r"
        )
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)

        st.subheader("Volatility vs Average Return")
        fig2 = px.scatter(
            vol_df, x="avg_volatility", y="avg_daily_return",
            text="symbol",
            title="Risk-Return Scatter",
            template="plotly_dark",
            color="avg_volatility",
            color_continuous_scale="RdYlGn_r"
        )
        fig2.update_traces(textposition="top center")
        fig2.update_layout(height=400)
        st.plotly_chart(fig2, use_container_width=True)

        st.subheader("Volatility Data Table")
        st.dataframe(vol_df, use_container_width=True, hide_index=True)


# ============================================================
# PAGE: Pipeline Health
# ============================================================
elif page == "🔧 Pipeline Health":
    st.title("🔧 Pipeline Health & Monitoring")

    # Run health check
    db = get_db()
    checker = PipelineHealthChecker(db)
    health = checker.full_health_report()

    status = health["overall_status"]
    status_color = {"healthy": "status-healthy", "warning": "status-warning", "error": "status-error"}.get(status, "")
    st.markdown(f"**Overall Status:** <span class='{status_color}'>{status.upper()}</span>", unsafe_allow_html=True)

    st.divider()
    col1, col2, col3 = st.columns(3)

    with col1:
        freshness = health.get("freshness", {})
        st.subheader("📅 Freshness")
        st.write(freshness.get("message", "Unknown"))

    with col2:
        coverage = health.get("symbol_coverage", {})
        st.subheader("🎯 Coverage")
        st.write(f"Covered: {len(coverage.get('covered', []))} symbols")
        if coverage.get("missing"):
            st.warning(f"Missing: {', '.join(coverage['missing'])}")

    with col3:
        errors = health.get("ingestion_errors", {})
        st.subheader("✅ Ingestion")
        st.write(f"Success rate: {errors.get('success_rate_pct', 0):.1f}%")

    st.divider()

    # Pipeline runs table
    st.subheader("Recent Pipeline Runs")
    runs_df = load_pipeline_runs()
    if not runs_df.empty:
        st.dataframe(runs_df, use_container_width=True, hide_index=True)
    else:
        st.info("No pipeline runs recorded yet.")

    st.subheader("API Ingestion Logs (last 50)")
    logs_df = load_ingestion_logs()
    if not logs_df.empty:
        st.dataframe(logs_df, use_container_width=True, hide_index=True)
    else:
        st.info("No ingestion logs recorded yet.")
