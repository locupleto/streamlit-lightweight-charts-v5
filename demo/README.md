# Demo Files

This folder contains demo applications and supporting library modules for the `streamlit-lightweight-charts-v5` component.

## Runnable Demos

There are two entry points:

| File | Command | Description |
|------|---------|-------------|
| `minimal_demo.py` | `streamlit run demo/minimal_demo.py` | Simple example showing a basic AAPL stock chart with minimal code. Good starting point for new users. |
| `chart_demo.py` | `streamlit run demo/chart_demo.py` | Every other example: StockChart, Volume Profile, Ichimoku, Wikipedia Attention, Yield Curve and Multi-Chart demos via the **Select Demo** dropdown, with themes and screenshots. |

In `chart_demo.py`, the StockChart, Volume Profile and Ichimoku demos take a
**Symbol**: a preset ticker, any Yahoo Finance ticker (**Other…**), or
**SIMULATED**. SIMULATED turns the demo live: simulated 1-minute bars refresh
every second via `st.fragment(run_every=...)` while the chart keeps the user's
zoom and scroll, with all the demo's indicators updating too. It needs no
network, and shows the stable-`key` pattern for live data.

## Modules (Not Runnable)

These files are imported by `chart_demo.py`. Running them directly with
`streamlit run` shows an empty screen:

| File | Purpose |
|------|---------|
| `stockchart_demo.py` | StockChart demo panes: SMA overlays, Buy/Sell markers from a MACD crossover strategy (`macd_crossovers()`), a highlighted range, volume, RSI, MACD and Williams %R. |
| `volume_profile_demo.py` | Volume Profile demo panes and its sidebar settings (bins, pivot strength, value area). |
| `ichimoku_demo.py` | Ichimoku demo panes (Tenkan, Kijun, Chikou, regime-coloured kumo cloud) and its sidebar settings. |
| `wikipedia_attention_demo.py` | Candles with a daily Wikipedia pageviews pane, spike days highlighted, from the free Wikimedia pageviews API (no key). For social-media mention counts instead, commercial APIs such as [AssetFeed](https://assetfeed.com/market-data/api) offer that (API key required). |
| `multi_demo.py` | `run_multi_chart_demo()`: several stock charts in a grid. |
| `yield_curve.py` | `get_yield_curve_config()`: yield curve chart configuration. |
| `simulated.py` | The SIMULATED symbol: a simulated market of 1-minute bars kept in session state. |
| `market_data.py` | `load_daily()`: daily prices from Yahoo Finance in the shape the indicators expect. |
| `chart_themes.py` | `ChartTheme` dataclass and `ChartThemes` with predefined themes (light, dark, black, custom). |
| `indicators.py` | Indicator classes: `PriceIndicator`, `VolumeIndicator`, `VolumeProfileIndicator`, `IchimokuIndicator`, `SMAIndicator`, `RSIIndicator`, `MACDIndicator`, `WilliamsRIndicator`. |

## Hosting the demo

`requirements.txt` in this folder lets `chart_demo.py` run on a hosting
service such as [Streamlit Community Cloud](https://streamlit.io/cloud):
deploy the repository with `demo/chart_demo.py` as the main file. It runs
there at [app-lightweight-charts-v5.streamlit.app](https://app-lightweight-charts-v5.streamlit.app/). It installs
the released component from PyPI, because the repository does not contain
the built frontend. Yahoo Finance downloads are cached for an hour and shared
by all visitors; if Yahoo refuses requests from the server, the demos say so,
and the SIMULATED symbol, the yield curve and the Wikipedia pageviews still
work.

## Requirements

Install demo dependencies:

```bash
pip install streamlit-lightweight-charts-v5[demo]
```

Or manually:

```bash
pip install yfinance numpy
```
