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
    light = theme_name in ("Light", "Custom")
    normal_color = "rgba(120,123,134,0.45)" if light else "rgba(149,152,161,0.55)"
    spike_color = "#e8890c" if light else "#f5a623"
    colors = np.where(highlight & spike, spike_color, normal_color)
    records = [
        {"time": d, "value": int(v), "color": c}
        for d, v, c in zip(views["date"], views["views"], colors)
    ]
    title = "Wikipedia views"
    if highlight:
        title += f" · {int(spike.sum())} spike days above {threshold:g}× median"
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
        "title": title,
    }


def asset_label(symbol: str) -> str:
    return symbol if symbol == CUSTOM else f"{symbol} · {PRESETS[symbol]}"


def build_charts(symbol: str, article: str, period: str, theme_name: str, theme,
                 threshold: float, highlight: bool = True,
                 show_volume: bool = True) -> tuple[list[dict], int, int]:
    """Fetch prices and pageviews and return (charts, total height, bar count).

    Warns in the page and falls back to prices only when the pageviews can't
    be fetched. Raises when the prices can't.
    """
    df, name = fetch_prices(symbol, period)
    if df.empty:
        raise ValueError(f"No price data for {symbol}.")

    try:
        raw = fetch_pageviews(article, df["date"].iloc[0], df["date"].iloc[-1])
    except Exception as e:
        raw = None
        st.warning(f"Could not fetch Wikipedia pageviews ({e}). Showing prices only.")
    if raw is not None and raw.empty:
        st.warning(f'No Wikipedia article titled "{article}". Showing prices only.')
    views = None if raw is None or raw.empty else align_to_trading_days(raw, df["date"])

    price_indicator = PriceIndicator(
        df.replace({np.nan: None}), height=PRICE_HEIGHT,
        title=f"{symbol} - {name}", style="Candlestick", overlays=[], theme=theme,
    )
    price_indicator.calculate()
    charts = [price_indicator.pane()]
    total_height = PRICE_HEIGHT

    if show_volume:
        volume_indicator = VolumeIndicator(df, height=VOLUME_HEIGHT, theme=theme)
        volume_indicator.calculate()
        charts.append(volume_indicator.pane())
        total_height += VOLUME_HEIGHT

    if views is not None:
        charts.append(attention_pane(views, theme_name, highlight, threshold, theme))
        total_height += ATTENTION_HEIGHT

    return charts, total_height, len(df)


def main():
    st.set_page_config(layout="wide", page_title="Wikipedia Attention Demo")

    col0, col1, col2, col3 = st.columns(4)
    with col0:
        choice = st.selectbox("Asset", [*PRESETS, CUSTOM], format_func=asset_label)
    with col1:
        theme_name = st.selectbox("Select Theme", ["Light", "Dark", "Black"], index=1)
        theme = {
            "Light": ChartThemes.light(),
            "Dark": ChartThemes.dark(),
            "Black": ChartThemes.black(),
        }[theme_name]
    with col2:
        period = st.selectbox("Period", ["3mo", "6mo", "1y", "2y"], index=2)
    with col3:
        threshold = st.slider("Spike threshold (× 30-day median)", 1.5, 10.0, 3.0, 0.5)

    if choice == CUSTOM:
        col0, col1, _ = st.columns([1, 1, 2])
        symbol = col0.text_input("Symbol", value="F").strip().upper()
        article = col1.text_input(
            "Wikipedia article", value="Ford Motor Company",
            help="The exact article title as shown on en.wikipedia.org. "
                 "A redirect title counts almost nothing.",
        )
    else:
        symbol, article = choice, PRESETS[choice]

    try:
        charts, total_height, bars = build_charts(
            symbol, article, period, theme_name, theme, threshold)
    except Exception as e:
        st.error(f"Error fetching prices for {symbol}: {e}")
        return

    @st.fragment
    def render_chart():
        return lightweight_charts_v5_component(
            name=symbol,
            charts=charts,
            height=total_height,
            zoom_level=bars,
            key="wikipedia_attention_chart",
        )

    render_chart()

    st.caption(
        "Daily human pageviews of the asset's English Wikipedia article, from the "
        "free Wikimedia pageviews API (no key). Weekend and holiday views are "
        "added to the next trading day. Spikes: days above the threshold times "
        "the 30-day median. For social-media mention counts instead, commercial "
        "APIs such as AssetFeed (https://assetfeed.com/market-data/api) offer "
        "that, with an API key."
    )


if __name__ == "__main__":
    main()
