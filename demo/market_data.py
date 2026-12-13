"""Daily prices from Yahoo Finance, in the shape the demo indicators expect."""
import numpy as np
import streamlit as st
import yfinance as yf
from indicators import drop_missing_prices


# Cached for an hour and shared by all sessions: reruns and other visitors
# reuse the download instead of asking Yahoo again
@st.cache_data(ttl=3600, show_spinner=False)
def load_daily(symbol: str, period: str = "1000d", name: str = None):
    """Daily bars for `symbol` as a DataFrame with date (YYYY-MM-DD), open,
    high, low, close and volume columns, plus a chart title. The title uses
    Yahoo's name for the symbol, else `name`, else the symbol. Raises on an
    unknown symbol or a failed download."""
    ticker = yf.Ticker(symbol)
    df = drop_missing_prices(ticker.history(period=period)).reset_index()
    if df.empty:
        raise ValueError(f"no prices found for {symbol}")
    df = df.rename(columns={
        'Date': 'date', 'Open': 'open', 'High': 'high',
        'Low': 'low', 'Close': 'close', 'Volume': 'volume'
    })
    df['date'] = df['date'].dt.strftime('%Y-%m-%d')
    df = df.replace({np.nan: None})
    try:
        yahoo_name = ticker.info.get('shortName')
    except Exception:  # the info endpoint is flaky; the chart does not need it
        yahoo_name = None
    return df, f"{symbol} - {yahoo_name or name or symbol}"


def yahoo_error(symbol: str, error: Exception) -> str:
    """Message for a failed Yahoo Finance download."""
    return (f"Could not load prices for {symbol} from Yahoo Finance ({error}). "
            "Yahoo sometimes refuses requests, especially from shared cloud "
            "servers; try again later, or pick the SIMULATED symbol, which "
            "needs no network.")
