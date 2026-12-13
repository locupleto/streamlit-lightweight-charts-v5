"""StockChart demo: price with SMA overlays, Buy/Sell markers from a MACD
crossover strategy and a highlighted range, over volume, RSI, MACD and
Williams %R panes."""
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


def macd_crossovers(macd: MACDIndicator, times: list, forming_bar: bool = False,
                    warmup: int = 35) -> list[dict]:
    """Markers for a simple MACD strategy: Buy where the MACD line crosses
    above its signal line, Sell where it crosses below.

    A cross counts on the bar that closes on the new side. With live data,
    pass forming_bar=True: the last bar is still trading and could cross
    back, so it gets no signal until it closes. Bars before `warmup` are
    skipped while the averages settle."""
    hist = macd.df['MACD_hist'].tolist()
    last = len(hist) - 1 if forming_bar else len(hist)
    markers = []
    for i in range(max(warmup, 1), last):
        if hist[i - 1] is None or hist[i] is None:
            continue
        if hist[i - 1] <= 0 < hist[i]:
            markers.append({"time": times[i], "position": "belowBar", "color": "#32CD32",
                            "shape": "arrowUp", "text": "Buy", "size": 1})
        elif hist[i - 1] >= 0 > hist[i]:
            markers.append({"time": times[i], "position": "aboveBar", "color": "#f44336",
                            "shape": "arrowDown", "text": "Sell", "size": 1})
    return markers


def build_charts(df, title: str, theme, chart_style: str = "Candlestick",
                 history_bars: int = None):
    """Panes for the StockChart demo. Returns (charts config, total height).

    Live data passes the size of its history as `history_bars`: the forming
    last bar then gets no MACD signal yet, and the highlighted range stays
    on fixed bars of the history instead of moving with each new bar."""
    live = history_bars is not None
    end = history_bars if live else len(df)
    sma_20 = SMAIndicator(df, period=20, color="rgba(255, 140, 0, 0.8)")  # Orange
    sma_200 = SMAIndicator(df, period=200, color="rgba(25, 118, 210, 0.8)")  # Blue

    # Chart times (date strings, or UNIX seconds for intraday bars)
    times = _time_values(df['date'])

    # Buy/Sell markers from a MACD crossover strategy, computed from the
    # same indicator the MACD pane draws
    macd = MACDIndicator(df, height=120, theme=theme)
    macd.calculate()
    markers = macd_crossovers(macd, times, forming_bar=live)

    # A rectangle highlighting the range 150 to 100 bars back, from its
    # lowest low to its highest high
    first, last = end - 150, end - 100
    rectangles = [{
        "startTime": times[first],
        "startPrice": float(df['low'].iloc[first:last].min()),
        "endTime": times[last],
        "endPrice": float(df['high'].iloc[first:last].max()),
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
        macd,
        WilliamsRIndicator(df, height=120, theme=theme),
    ]
    for indicator in indicators:
        if indicator is not macd:  # already calculated for the markers
            indicator.calculate()
    return ([indicator.pane() for indicator in indicators],
            sum(indicator.height for indicator in indicators))
