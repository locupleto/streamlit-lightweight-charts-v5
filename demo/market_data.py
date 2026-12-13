"""Daily prices from Yahoo Finance, in the shape the demo indicators expect."""
import numpy as np
import yfinance as yf
from indicators import drop_missing_prices


def load_daily(symbol: str, period: str = "1000d"):
    """Daily bars for `symbol` as a DataFrame with date (YYYY-MM-DD), open,
    high, low, close and volume columns, plus a chart title. Raises on an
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
        name = ticker.info.get('shortName')
    except Exception:  # the info endpoint is flaky; the chart does not need it
        name = None
    return df, f"{symbol} - {name or symbol}"
