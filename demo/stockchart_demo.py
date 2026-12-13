"""StockChart demo: price with SMA overlays, Buy/Sell markers and a
highlighted range, over volume, RSI, MACD and Williams %R panes."""
from indicators import (
    MACDIndicator,
    PriceIndicator,
    RSIIndicator,
    SMAIndicator,
    VolumeIndicator,
    WilliamsRIndicator,
    _time_values,
)

ZOOM_LEVEL = 150


def build_charts(df, title: str, theme, chart_style: str = "Candlestick"):
    """Panes for the StockChart demo. Returns (charts config, total height)."""
    sma_20 = SMAIndicator(df, period=20, color="rgba(255, 140, 0, 0.8)")  # Orange
    sma_200 = SMAIndicator(df, period=200, color="rgba(25, 118, 210, 0.8)")  # Blue

    # Chart times (date strings, or UNIX seconds for intraday bars)
    times = _time_values(df['date'])

    # Markers for significant points, e.g. Buy/Sell from a strategy
    markers = [
        {"time": times[-30], "position": "belowBar", "color": "#32CD32",
         "shape": "arrowUp", "text": "Buy", "size": 2},
        {"time": times[-15], "position": "aboveBar", "color": "#f44336",
         "shape": "arrowDown", "text": "Sell", "size": 2},
    ]

    # A rectangle highlighting the range 150 to 100 bars back, from its
    # lowest low to its highest high
    start, end = -150, -100
    rectangles = [{
        "startTime": times[start],
        "startPrice": float(df['low'].iloc[start:end].min()),
        "endTime": times[end],
        "endPrice": float(df['high'].iloc[start:end].max()),
        "fillColor": "rgba(255, 255, 0, 0.5)",  # Yellow with 50% opacity
        "borderColor": "rgba(255, 255, 0, 0.0)",
        "borderWidth": 0,
        "opacity": 0.5,
        "zOrder": "bottom",  # Behind the price series
    }]

    indicators = [
        PriceIndicator(df, height=500, title=title, style=chart_style,
                       overlays=[sma_20, sma_200], markers=markers,
                       rectangles=rectangles, theme=theme),
        VolumeIndicator(df, height=120, theme=theme),
        RSIIndicator(df, height=120, theme=theme),
        MACDIndicator(df, height=120, theme=theme),
        WilliamsRIndicator(df, height=120, theme=theme),
    ]
    for indicator in indicators:
        indicator.calculate()
    return ([indicator.pane() for indicator in indicators],
            sum(indicator.height for indicator in indicators))
