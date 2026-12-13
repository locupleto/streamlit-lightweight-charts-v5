"""Candles with a daily Wikipedia attention pane.

Shows how often people read an asset's Wikipedia article each day, under its
price chart. The pageviews come from the free Wikimedia REST API: no key, no
sign-up, daily data since July 2015. Fetched live, cached for an hour, nothing
stored.
"""

from urllib.parse import quote

import numpy as np
import pandas as pd
import requests
import streamlit as st
import yfinance as yf
from chart_themes import ChartThemes
from indicators import PriceIndicator, VolumeIndicator, drop_missing_prices

from lightweight_charts_v5 import lightweight_charts_v5_component

# The pageviews API needs an exact article title, not a ticker. It also counts
# only that title: views of a redirect such as "NVIDIA" are not added to
# "Nvidia", so a near-miss title silently returns tiny numbers.
PRESETS = {
    "NVDA": "Nvidia",
    "AAPL": "Apple Inc.",
    "MSFT": "Microsoft",
    "AMZN": "Amazon (company)",
    "GOOGL": "Alphabet Inc.",
    "META": "Meta Platforms",
    "TSLA": "Tesla, Inc.",
    "GME": "GameStop",
    "BTC-USD": "Bitcoin",
    "ETH-USD": "Ethereum",
}
CUSTOM = "Custom..."

PAGEVIEWS_URL = (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
    "en.wikipedia/all-access/user/{article}/daily/{start}/{end}"
)
# Wikimedia asks API clients to identify themselves.
USER_AGENT = (
    "streamlit-lightweight-charts-v5-demo "
    "(https://github.com/locupleto/streamlit-lightweight-charts-v5)"
)

PRICE_HEIGHT, VOLUME_HEIGHT, ATTENTION_HEIGHT = 460, 110, 150


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_prices(symbol: str, period: str) -> tuple[pd.DataFrame, str]:
    ticker = yf.Ticker(symbol)
    df = drop_missing_prices(ticker.history(period=period)).reset_index()
    df = df.rename(columns={
        "Date": "date", "Open": "open", "High": "high",
        "Low": "low", "Close": "close", "Volume": "volume",
    })
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    name = ticker.info.get("shortName", symbol)
    return df[["date", "open", "high", "low", "close", "volume"]], name


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_pageviews(article: str, start: str, end: str) -> pd.DataFrame:
    """Daily human pageviews of one English Wikipedia article (dates YYYY-MM-DD)."""
    url = PAGEVIEWS_URL.format(
        article=quote(article.strip().replace(" ", "_"), safe=""),
        start=start.replace("-", ""),
        end=end.replace("-", ""),
    )
    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=15)
    if resp.status_code == 404:
        return pd.DataFrame(columns=["date", "views"])
    resp.raise_for_status()
    items = resp.json().get("items", [])
    return pd.DataFrame({
        "date": [pd.to_datetime(i["timestamp"][:8]).strftime("%Y-%m-%d") for i in items],
        "views": [i["views"] for i in items],
    })


def align_to_trading_days(views: pd.DataFrame, trading_days: pd.Series) -> pd.DataFrame:
    """Add each day's views to the next trading day.

    Wikipedia counts every calendar day; the market does not trade at weekends
    or on holidays. Without this, those days would open gaps in the candles.
    """
    days = trading_days.to_numpy()
    idx = np.searchsorted(days, views["date"].to_numpy(), side="left")
    keep = idx < len(days)  # views after the last trading day have no bar yet
    folded = pd.DataFrame({"date": days[idx[keep]], "views": views["views"].to_numpy()[keep]})
    return folded.groupby("date", as_index=False)["views"].sum()


def attention_pane(views: pd.DataFrame, theme_name: str, highlight: bool,
                   threshold: float, theme) -> dict:
    baseline = views["views"].rolling(31, min_periods=1).median()
    spike = views["views"] > threshold * baseline
    normal_color = "rgba(120,123,134,0.45)" if theme_name == "Light" else "rgba(149,152,161,0.55)"
    spike_color = "#e8890c" if theme_name == "Light" else "#f5a623"
    colors = np.where(highlight & spike, spike_color, normal_color)
    records = [
        {"time": d, "value": int(v), "color": c}
        for d, v, c in zip(views["date"], views["views"], colors)
    ]
    return {
        "chart": {**theme.to_dict(), "height": ATTENTION_HEIGHT},
        "series": [{
            "type": "Histogram",
            "data": records,
            "options": {
                "color": normal_color,
                "priceFormat": {"type": "volume"},
                "priceLineVisible": False,
            },
        }],
        "height": ATTENTION_HEIGHT,
        "title": "Wikipedia views",
    }


def main():
    st.set_page_config(layout="wide", page_title="Wikipedia Attention Demo")

    # --- Sidebar controls ---
    st.sidebar.header("Chart Settings")
    choice = st.sidebar.selectbox(
        "Asset", [*PRESETS, CUSTOM],
        format_func=lambda s: s if s == CUSTOM else f"{s} · {PRESETS[s]}",
    )
    if choice == CUSTOM:
        symbol = st.sidebar.text_input("Symbol", value="F").strip().upper()
        article = st.sidebar.text_input("Wikipedia article", value="Ford Motor Company")
        st.sidebar.caption(
            "Use the exact article title as shown on en.wikipedia.org. "
            "A redirect title counts almost nothing."
        )
    else:
        symbol, article = choice, PRESETS[choice]
    period = st.sidebar.selectbox("Period", ["3mo", "6mo", "1y", "2y"], index=1)
    theme_name = st.sidebar.selectbox("Theme", ["Light", "Dark", "Black"], index=1)
    theme = {
        "Light": ChartThemes.light(),
        "Dark": ChartThemes.dark(),
        "Black": ChartThemes.black(),
    }[theme_name]

    st.sidebar.header("Attention Pane")
    show_volume = st.sidebar.checkbox("Show volume pane", value=True)
    highlight = st.sidebar.checkbox("Highlight spikes", value=True)
    threshold = st.sidebar.slider("Spike threshold (× 30-day median)", 1.5, 10.0, 3.0, 0.5)
    st.sidebar.caption(
        "Weekend and holiday views are added to the next trading day so the "
        "bars line up with the candles."
    )

    st.title("Wikipedia Attention Demo")
    st.caption(
        "Daily candles with a pane of how many people read the asset's Wikipedia "
        "article each day. Free public data from the Wikimedia pageviews API: "
        "no key, no sign-up."
    )

    # --- Fetch data ---
    try:
        df, name = fetch_prices(symbol, period)
    except Exception as e:
        st.error(f"Error fetching prices for {symbol}: {e}")
        return
    if df.empty:
        st.error(f"No price data for {symbol}.")
        return

    try:
        raw = fetch_pageviews(article, df["date"].iloc[0], df["date"].iloc[-1])
    except Exception as e:
        raw = None
        st.warning(f"Could not fetch Wikipedia pageviews ({e}). Showing prices only.")
    if raw is not None and raw.empty:
        st.warning(f'No Wikipedia article titled "{article}". Showing prices only.')
    views = None if raw is None or raw.empty else align_to_trading_days(raw, df["date"])

    # --- Headline figures ---
    first, last = df["close"].iloc[0], df["close"].iloc[-1]
    cols = st.columns(4)
    cols[0].metric("Close", f"{last:,.2f}", f"{(last / first - 1) * 100:+.1f}% over period")
    if views is not None:
        baseline = views["views"].rolling(31, min_periods=1).median()
        peak = views.loc[views["views"].idxmax()]
        cols[1].metric("Median daily pageviews", f"{int(views['views'].median()):,}")
        cols[2].metric(f"Peak, {peak['date']}", f"{int(peak['views']):,}")
        cols[3].metric(f"Spike days above {threshold:.1f}×",
                       int((views["views"] > threshold * baseline).sum()))

    # --- Build chart panes ---
    price_indicator = PriceIndicator(
        df.replace({np.nan: None}), height=PRICE_HEIGHT,
        title=f"{symbol} - {name}", style="Candlestick", overlays=[], theme=theme,
    )
    price_indicator.calculate()
    charts_config = [price_indicator.pane()]
    total_height = PRICE_HEIGHT

    if show_volume:
        volume_indicator = VolumeIndicator(df, height=VOLUME_HEIGHT, theme=theme)
        volume_indicator.calculate()
        charts_config.append(volume_indicator.pane())
        total_height += VOLUME_HEIGHT

    if views is not None:
        charts_config.append(attention_pane(views, theme_name, highlight, threshold, theme))
        total_height += ATTENTION_HEIGHT

    # --- Render ---
    @st.fragment
    def render_chart():
        return lightweight_charts_v5_component(
            name=symbol,
            charts=charts_config,
            height=total_height,
            zoom_level=len(df),
            key="wikipedia_attention_chart",
        )

    render_chart()

    st.info(
        "Source: wikimedia.org/api/rest_v1/metrics/pageviews, human traffic only "
        "(bots excluded), daily since July 2015. Fetched live and cached for an "
        "hour with st.cache_data; nothing is stored. Pageviews measure attention, "
        "not chatter: for daily counts of social-media mentions, commercial APIs "
        "such as AssetFeed (https://assetfeed.com/market-data/api) offer that, "
        "with an API key."
    )


if __name__ == "__main__":
    main()
