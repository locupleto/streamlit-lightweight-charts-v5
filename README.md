# Streamlit Lightweight Charts v5

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://app-lightweight-charts-v5.streamlit.app/)

A Streamlit component that integrates TradingView's Lightweight Charts v5 library, providing interactive financial charts with multi-pane support for technical analysis.

**[Try the live demo](https://app-lightweight-charts-v5.streamlit.app/)**: every example below, in your browser. Pick the SIMULATED symbol to watch a chart update live.

## Overview

Streamlit Lightweight Charts v5 is built around version 5 of the TradingView Lightweight Charts library, which introduces powerful multi-pane capabilities perfect for technical analysis. This component allows you to create great looking financial charts with multiple indicators stacked vertically, similar to popular trading platforms.

Key features:

- Live and intraday data: with a stable `key`, new data updates the chart in place, keeping the user's zoom and scroll position
- Multi-pane chart layouts for price and indicators
- Customizable themes and styles
- Add your own favourite standalone technical indicators (RSI, MACD, Williams %R etc.)
- Use overlay indicators (Moving Averages, AVWAP, Pivot Points...)
- Support for drawing Rectangles for e.g. Support / Resistance areas from code
- Volume Profile overlay with pivot-based horizontal volume distribution
- Ichimoku Cloud overlay with regime-colored kumo fill between the Senkou spans
- Extra indicator panes from external data, e.g. daily Wikipedia pageviews as an attention pane
- Yield curve charts on a maturity axis (1M ... 30Y)
- Supports Screenshots

![Live intraday chart](https://github.com/locupleto/streamlit-lightweight-charts-v5/raw/main/Live_demo.gif)

![Screenshot](https://github.com/locupleto/streamlit-lightweight-charts-v5/raw/main/Screenshot_1.png?v=5)

![Screenshot](https://github.com/locupleto/streamlit-lightweight-charts-v5/raw/main/Screenshot_2.png?v=5)

![Yield Curve](https://github.com/locupleto/streamlit-lightweight-charts-v5/raw/main/Screenshot_3.png?v=5)

![Ichimoku Cloud](https://github.com/locupleto/streamlit-lightweight-charts-v5/raw/main/Screenshot_5.png?v=5)

![Wikipedia Attention](https://github.com/locupleto/streamlit-lightweight-charts-v5/raw/main/Screenshot_6.png?v=5)

## Installation

```bash
python3 -m venv venv
source venv/bin/activate
pip install streamlit-lightweight-charts-v5
pip install yfinance>=1.0  # Required: v1.0+ to avoid rate limiting
```

**Note:** yfinance 1.0 or higher is required to avoid running into Yahoo Finance API rate limiting issues when running the demos.

## Quick Start

```python
import streamlit as st
from lightweight_charts_v5 import lightweight_charts_v5_component
import yfinance as yf

# Load stock data
ticker = "AAPL"
data = yf.download(ticker, period="100d", interval="1d", auto_adjust=False,
                   multi_level_index=False)  # flat Open/Close columns

# Convert data to Lightweight Charts format, ensuring values are proper floats
chart_data = [
    {"time": str(date.date()), "value": float(row["Close"])}
    for date, row in data.iterrows()
]

# Streamlit app
st.title(f"{ticker} Stock Price Line Chart")

# Render the chart
lightweight_charts_v5_component(
    name=f"{ticker} Chart",
    charts=[{
        "chart": {"layout": {"background": {"color": "#FFFFFF"}}},
        "series": [{
            "type": "Line",
            "data": chart_data,
            "options": {"color": "#2962FF"}
        }],
        "height": 400
    }],
    height=400
)
```

For a single series in a single pane, `data=` is a shortcut for the same
`charts=` structure: records with `open`/`high`/`low`/`close` keys are drawn
as candlesticks, records with a `value` key as a line, in a pane `height`
pixels tall. `charts=` takes precedence when both are given.

```python
lightweight_charts_v5_component(name=f"{ticker} Chart", data=chart_data, height=400)
```

Pass `configure_time_scale=True` to show clock times on the time axis and
keep a right-hand margin (useful for intraday data and small multi-chart
layouts; it can interfere with screenshots).

## Live and intraday data

To refresh a chart with new data, rerun just the chart in an
[`st.fragment`](https://docs.streamlit.io/develop/api-reference/execution-flow/st.fragment)
and give the component a stable `key`. Each run passes the full series as
usual; the component compares it with what it drew and updates the chart in
place, so the user's zoom and scroll position survive the refresh:

```python
import streamlit as st
from lightweight_charts_v5 import lightweight_charts_v5_component

@st.fragment(run_every=1.0)  # rerun only this function, every second
def live_chart():
    bars = load_latest_bars()  # your data: [{"time": unix_seconds, "open": ..., ...}, ...]
    lightweight_charts_v5_component(
        name="Live",
        charts=[{
            "chart": {"timeScale": {"timeVisible": True}},  # clock times on the axis
            "series": [{"type": "Candlestick", "data": bars, "options": {}}],
            "height": 400,
        }],
        height=400,
        key="live_chart",  # the same key on every run: update in place
    )

live_chart()
```

- **The `key` is what keeps the chart.** Without one, Streamlit creates a new
  chart whenever the arguments change, which resets the view.
- **New and revised bars are cheapest.** Appending bars and revising the last
  one (a forming candle) uses lightweight-charts' `update()`. Any other change,
  such as a rolling window that drops the oldest bar or a corrected history,
  replaces that series' data.
- **The view follows the newest bar** while it is in view (with
  `shiftVisibleRangeOnNewBar`, on by default); otherwise the same bars stay in
  view. Data covering a different time span, such as another symbol, gets the
  initial `zoom_level` view. Data that overlaps the old (more or less
  history of the same series) keeps the view; to start over with the initial
  view, change the `key`, e.g. include the period in it.
- Markers, rectangles, the Ichimoku cloud and pane titles update with the data.
  Changing the layout (panes, series types, options, theme) rebuilds the chart.

For a complete example, run `chart_demo.py` and pick the **SIMULATED** symbol:
the StockChart, Volume Profile and Ichimoku demos then run on simulated
1-minute bars, refreshed every second, with all their indicators.

## Demos

The repository includes a `demo/` directory with example applications. There are two main entry points:

- `minimal_demo.py`: A minimal single-chart example using Yahoo Finance stock data — the best place to start
- `chart_demo.py`: Every other example. A **"Select Demo"** dropdown switches between six demos:
  - **StockChart**: candlesticks with technical indicators, Buy/Sell markers from a MACD crossover strategy and a highlighted range
  - **Volume Profile**: pivot-based horizontal volume distribution
  - **Ichimoku Cloud**: regime-colored kumo fill
  - **Wikipedia Attention**: daily Wikipedia pageviews as an indicator pane
  - **Yield Curve**: two curves on a maturity axis
  - **Multi-Chart**: a grid of charts

  The StockChart, Volume Profile and Ichimoku demos take a **Symbol**: a preset,
  any Yahoo Finance ticker (Other…), or **SIMULATED**, which turns the demo live
  with simulated 1-minute bars updated in place every second (no network needed).

All of `chart_demo.py` runs online at
[app-lightweight-charts-v5.streamlit.app](https://app-lightweight-charts-v5.streamlit.app/).

```bash
streamlit run demo/minimal_demo.py   # Minimal example
streamlit run demo/chart_demo.py     # Full demo with dropdown selector
```

The other files in `demo/` are modules imported by `chart_demo.py`, one per
demo plus the shared themes, indicators and data, and are not meant to be run
directly.

See the [demo directory](https://github.com/locupleto/streamlit-lightweight-charts-v5/tree/main/demo) and its README for full details.

## License

This project is licensed under the MIT License.
