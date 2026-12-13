# Demo Files

This folder contains demo applications and supporting library modules for the `streamlit-lightweight-charts-v5` component.

## Runnable Demos

These files can be run directly with `streamlit run`:

| File | Command | Description |
|------|---------|-------------|
| `chart_demo.py` | `streamlit run demo/chart_demo.py` | Full-featured demo with multiple chart types, themes, indicators, and screenshot functionality. Includes StockChart, Volume Profile, Ichimoku, Wikipedia Attention, Yield Curve, and Multi-Chart demos via dropdown selector. |
| `minimal_demo.py` | `streamlit run demo/minimal_demo.py` | Simple example showing basic AAPL stock chart with minimal code. Good starting point for new users. |
| `volume_profile_demo.py` | `streamlit run demo/volume_profile_demo.py` | Volume profile overlay demo showing pivot-based horizontal volume distribution rendered as rectangles on a candlestick chart. Includes sidebar controls for bins, pivot strength, and value area. |
| `ichimoku_demo.py` | `streamlit run demo/ichimoku_demo.py` | Ichimoku Kinko Hyo overlay demo: Tenkan, Kijun, Chikou, and the kumo cloud filled between the forward-displaced Senkou spans (green/red by regime, splitting exactly at crossovers). Sidebar controls for all periods and displacement. |
| `wikipedia_attention_demo.py` | `streamlit run demo/wikipedia_attention_demo.py` | Candles with a daily Wikipedia pageviews pane underneath ("attention" or chatter indicator), spikes above a multiple of the 30-day median highlighted. Free public data from the Wikimedia pageviews API, no key needed. Preset assets plus a custom symbol/article pair. For social-media mention counts instead of pageviews, commercial APIs such as [AssetFeed](https://assetfeed.com/market-data/api) offer that (API key required). |
| `live_demo.py` | `streamlit run demo/live_demo.py` | Live intraday chart: simulated 1-minute bars refresh every second via `st.fragment(run_every=...)` while the chart keeps the user's zoom and scroll. Indicators (SMA 20/50, Ichimoku, volume profile, RSI, MACD, Williams %R) update live too. Shows the stable-`key` pattern for live data, with a toggle to compare against a full rebuild on every refresh. No network needed. Also in `chart_demo.py` as Live Demo. |
| `test_component.py` | `streamlit run demo/test_component.py` | Component test using generated data (no API calls). Useful for verifying the component works without external dependencies. |

## Library Modules (Not Runnable)

These files are **supporting modules** imported by the runnable demos. Running them directly with `streamlit run` will show an empty screen:

| File | Purpose |
|------|---------|
| `chart_themes.py` | Defines `ChartTheme` dataclass and `ChartThemes` with predefined themes (light, dark, black, custom). |
| `indicators.py` | Defines technical indicator classes: `PriceIndicator`, `VolumeIndicator`, `VolumeProfileIndicator`, `IchimokuIndicator`, `SMAIndicator`, `RSIIndicator`, `MACDIndicator`, `WilliamsRIndicator`. |
| `multi_demo.py` | Contains `run_multi_chart_demo()` function for displaying multiple stock charts in a grid layout. |
| `yield_curve.py` | Contains `get_yield_curve_config()` function for yield curve chart configuration. |

## Accessing All Features

To access all demos in one app, run the main demo:

```bash
streamlit run demo/chart_demo.py
```

Then use the **"Select Demo"** dropdown in the top-left to choose:
- **StockChart Demo** - Candlestick/Bar/Line charts with technical indicators
- **Volume Profile Demo** - Pivot-based horizontal volume distribution overlay with POC and value area
- **Ichimoku Demo** - Ichimoku Kinko Hyo overlay with regime-colored kumo cloud
- **Wikipedia Attention Demo** - Candles with a daily Wikipedia pageviews pane, spike days highlighted
- **Live Demo** - Simulated 1-minute bars with live-updating indicators; zoom and scroll survive every refresh
- **Yield Curve Demo** - Interest rate yield curve visualization
- **Multi-Chart Demo** - Grid of multiple stock area charts

## Requirements

Install demo dependencies:

```bash
pip install streamlit-lightweight-charts-v5[demo]
```

Or manually:

```bash
pip install yfinance numpy
```
