import os
import sys

import streamlit as st
from chart_themes import ChartThemes
from yield_curve import get_yield_curve_config

from lightweight_charts_v5 import lightweight_charts_v5_component

# Add the current directory to the path so we can import multi_demo
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import ichimoku_demo  # noqa: E402
import multi_demo  # noqa: E402
import simulated  # noqa: E402
import stockchart_demo  # noqa: E402
import volume_profile_demo  # noqa: E402
import wikipedia_attention_demo as wiki  # noqa: E402
from market_data import load_daily, yahoo_error  # noqa: E402

# Symbols offered by the StockChart, Volume Profile and Ichimoku demos.
# SIMULATED turns the same demo live: simulated 1-minute bars every second.
OTHER = "Other…"
SYMBOLS = {
    "^GSPC": "S&P 500",
    simulated.SYMBOL: "live 1-minute bars",
    "AAPL": "Apple",
    "MSFT": "Microsoft",
    "NVDA": "Nvidia",
    "TSLA": "Tesla",
    "PLTR": "Palantir",
    "BTC-USD": "Bitcoin",
    OTHER: "any ticker",
}
SYMBOL_DEMOS = ("StockChart Demo", "Volume Profile Demo", "Ichimoku Demo")

# Example optional fonts from https://fonts.google.com/
HANDWRITTEN_FONTS = [
    "Delicious Handrawn",
    "Gochi Hand",
    "Just Another Hand",
    "Patrick Hand SC",
    "Dancing Script",
    "Pacifico",
    "Caveat",
    "Reenie Beanie",
    "Grape Nuts",
    "Walter Turncoat"
]

def main():
    # Set up Streamlit page
    # The title shows in the browser tab, search results and link previews
    st.set_page_config(page_title="Lightweight Charts v5 for Streamlit",
                       page_icon="📈", layout="wide")

    # What this is, for visitors (and search engines) arriving at the hosted demo
    st.header("Lightweight Charts v5 for Streamlit", anchor=False)
    st.markdown(
        "TradingView's Lightweight Charts v5 as a Streamlit component: multi-pane "
        "charts, indicators, markers and live updates that keep the user's zoom. "
        "Pick a demo below, or the SIMULATED symbol to watch a chart update live. "
        "[GitHub](https://github.com/locupleto/streamlit-lightweight-charts-v5) · "
        "`pip install streamlit-lightweight-charts-v5`"
    )

    # Styling options + screenShot-button
    col0, col1, col2, col3, col4 = st.columns([1, 1, 1, 1, 1])

    with col0:
        demo_type = st.selectbox(
            "Select Demo",
            options=["StockChart Demo", "Volume Profile Demo", "Ichimoku Demo",
                     "Wikipedia Attention Demo", "Yield Curve Demo",
                     "Multi-Chart Demo"],
            index=0
        )

    with col1:
        theme_options = {
            "Light": ChartThemes.light(),
            "Dark": ChartThemes.dark(),
            "Black": ChartThemes.black(),
            "Custom": ChartThemes.custom(),
        }
        selected_theme = st.selectbox(
            "Select Theme",
            options=list(theme_options.keys()),
            key="theme_selector"
        )
        theme = theme_options[selected_theme]

    with col2:
        if demo_type in SYMBOL_DEMOS:
            choice = st.selectbox(
                "Symbol", list(SYMBOLS), key="symbol_choice",
                format_func=lambda s: s if s in (OTHER, simulated.SYMBOL)
                else f"{s} - {SYMBOLS[s]}")
            symbol = (st.text_input("Ticker", placeholder="e.g. KO").strip().upper()
                      if choice == OTHER else choice)
        elif demo_type == "Wikipedia Attention Demo":
            symbol = st.selectbox("Symbol", list(wiki.PRESETS),
                                  format_func=wiki.asset_label)
        elif demo_type == "Multi-Chart Demo":
            history = st.selectbox("History Length", multi_demo.HISTORY_OPTIONS, index=1)
    live = demo_type in SYMBOL_DEMOS and symbol == simulated.SYMBOL

    with col3:
        if demo_type == "StockChart Demo":
            chart_style = st.selectbox(
                "Select Price Chart Style",
                options=["Candlestick", "Bar", "Line"],
                index=0,
                key="chart_style_selector"
            )
        elif demo_type == "Wikipedia Attention Demo":
            spike_threshold = st.slider(
                "Spike threshold (× 30-day median)", 1.5, 10.0, 3.0, 0.5)

    # A live chart redraws every second, so it gets a refresh control
    # instead of the screenshot button; the multi-chart grid has neither
    take_screenshot = False
    with col4:
        if live:
            interval = st.select_slider(
                "Refresh every", simulated.REFRESH_OPTIONS, value=1.0,
                format_func=lambda s: f"{s:g} s")
        elif demo_type != "Multi-Chart Demo":
            st.write('')
            st.write('')
            take_screenshot = st.button("Save Screenshot", key="screenshot_button")

    fonts = HANDWRITTEN_FONTS if selected_theme == "Custom" else None

    if demo_type in SYMBOL_DEMOS:
        if not symbol:
            st.info("Type a Yahoo Finance ticker, e.g. KO or ^IXIC.")
            return
        # Each demo builds its panes from a DataFrame of bars; the sidebar
        # settings are read here, outside the live fragment
        if demo_type == "StockChart Demo":
            module = stockchart_demo
            def build(df, title):
                # Live bars: no MACD signal on the forming bar, and the
                # highlighted range stays on fixed bars of the history
                return stockchart_demo.build_charts(
                    df, title, theme, chart_style,
                    history_bars=simulated.HISTORY_BARS if live else None)
        else:
            module = (volume_profile_demo if demo_type == "Volume Profile Demo"
                      else ichimoku_demo)
            options = module.settings()
            def build(df, title):
                return module.build_charts(df, title, theme, options)

        if live:
            # Rerun only the chart, every interval. The stable key keeps the
            # chart instance, so each refresh updates it in place and the
            # user's zoom and scroll survive
            @st.fragment(run_every=interval)
            def live_chart():
                simulated.advance()
                charts, height = build(simulated.dataframe(), simulated.TITLE)
                simulated.show_clock_times(charts)
                lightweight_charts_v5_component(
                    name=symbol, charts=charts, height=height,
                    zoom_level=module.ZOOM_LEVEL, fonts=fonts,
                    key=f"chart_{demo_type}_live")

            live_chart()
            return

        try:
            df, title = load_daily(symbol, name=SYMBOLS.get(symbol))
            charts_config, total_height = build(df, title)
        except Exception as e:
            st.error(yahoo_error(symbol, e))
            return

        # Wrap chart in fragment to prevent component reruns from triggering page reruns
        @st.fragment
        def render_chart():
            return lightweight_charts_v5_component(
                name=symbol,
                charts=charts_config,
                height=total_height,
                zoom_level=module.ZOOM_LEVEL,
                take_screenshot=take_screenshot,
                fonts=fonts,
                key=f"chart_{demo_type}"
            )

        result = render_chart()

        # Handle screenshot data if such is returned from the component
        if take_screenshot:
            handle_screenshot(result)

    elif demo_type == "Wikipedia Attention Demo":
        # Candles + volume + daily Wikipedia pageviews of the asset's article
        try:
            charts_config, total_height, bars = wiki.build_charts(
                symbol, wiki.PRESETS[symbol], "1y", selected_theme, theme,
                spike_threshold,
            )
        except Exception as e:
            st.error(yahoo_error(symbol, e))
            return

        @st.fragment
        def render_wikipedia_attention():
            return lightweight_charts_v5_component(
                name=symbol,
                charts=charts_config,
                height=total_height,
                zoom_level=bars,
                take_screenshot=take_screenshot,
                fonts=fonts,
                key=f"chart_{demo_type}"
            )

        result = render_wikipedia_attention()

        if take_screenshot:
            handle_screenshot(result)

    elif demo_type == "Yield Curve Demo":
        # Get yield curve configuration
        charts_config = [get_yield_curve_config(theme.to_dict())]
        total_height = 400
        symbol = "Yield Curve"

        # Wrap chart in fragment to prevent component reruns from triggering page reruns
        @st.fragment
        def render_yield_curve():
            return lightweight_charts_v5_component(
                name=symbol,
                charts=charts_config,
                height=total_height,
                zoom_level=200,
                take_screenshot=take_screenshot,
                fonts=HANDWRITTEN_FONTS if selected_theme == "Custom" else None,
                key=f"chart_{demo_type}"
            )

        result = render_yield_curve()

        # Handle screenshot data if such is returned from the component
        if take_screenshot:
            handle_screenshot(result)

    elif demo_type == "Multi-Chart Demo":
        multi_demo.run_multi_chart_demo(theme, selected_theme, history)

def handle_screenshot(result):
    """Handle screenshot data returned from the component"""
    if result is None:
        st.info("Waiting for screenshot data...")
    elif isinstance(result, dict):
        if result.get('type') == 'screenshot' and 'data' in result:
            import base64
            import os
            from datetime import datetime
            from io import BytesIO
            from pathlib import Path

            from PIL import Image

            try:
                # Get the base64 string from the data URL
                img_data = result['data'].split(',')[1]
                # Convert to bytes
                img_bytes = base64.b64decode(img_data)
                # Create image from bytes
                img = Image.open(BytesIO(img_bytes))

                # Create a platform-independent path
                home_dir = str(Path.home())
                desktop_dir = os.path.join(home_dir, "Desktop")
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"chart_screenshot_{timestamp}.png"

                # Use desktop if it exists, otherwise use home directory
                if os.path.exists(desktop_dir):
                    save_path = os.path.join(desktop_dir, filename)
                else:
                    save_path = os.path.join(home_dir, filename)

                # Save to the determined path
                img.save(save_path)
                st.success(f"Screenshot saved to: {save_path}")
            except Exception as e:
                st.error(f"Error saving screenshot: {str(e)}")
        else:
            st.warning("Invalid screenshot data format")
    else:
        st.warning(f"Unexpected result type: {type(result)}")
        if hasattr(result, '__dict__'):
            st.write("Debug - Result attributes:", result.__dict__)

if __name__ == "__main__":
    main()
