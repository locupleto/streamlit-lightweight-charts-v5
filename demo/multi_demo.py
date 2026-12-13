import streamlit as st
from chart_demo import HANDWRITTEN_FONTS
from indicators import PriceIndicator
from market_data import load_daily, yahoo_error

from lightweight_charts_v5 import lightweight_charts_v5_component

LARGE_US_STOCKS = [
    {"symbol": "AAPL", "name": "Apple Inc."},
    {"symbol": "MSFT", "name": "Microsoft Corporation"},
    {"symbol": "AMZN", "name": "Amazon.com Inc."},
    {"symbol": "GOOGL", "name": "Alphabet Inc."},
    {"symbol": "META", "name": "Meta Platforms Inc."},
    {"symbol": "NVDA", "name": "NVIDIA Corporation"}
]

HISTORY_OPTIONS = ["1 Month", "3 Months", "6 Months", "1 Year"]


def run_multi_chart_demo(theme, selected_theme_name, selected_history="3 Months"):
    """Run the multi-chart demo with the provided theme and one of
    HISTORY_OPTIONS (chart_demo.py puts that menu in its control row)"""
    # Parse history length
    if "Month" in selected_history:
        months = int(selected_history.split()[0])
        period = f"{months}mo"
    else:
        years = int(selected_history.split()[0])
        period = f"{years}y"

    # Wrap chart grid in fragment to prevent chart component reruns
    # from triggering full page reruns
    @st.fragment
    def render_chart_grid():
        # Create rows for the grid
        for i in range(0, len(LARGE_US_STOCKS), 2):
            cols = st.columns(2)

            # First column
            with cols[0]:
                display_chart(LARGE_US_STOCKS[i], period, theme, selected_theme_name)

            # Second column (if available)
            if i + 1 < len(LARGE_US_STOCKS):
                with cols[1]:
                    display_chart(LARGE_US_STOCKS[i + 1], period, theme, selected_theme_name)

    render_chart_grid()

def display_chart(symbol_info, period, theme, selected_theme_name):
    try:
        # Daily bars from Yahoo Finance, cached for an hour
        df, _ = load_daily(symbol_info["symbol"], period)

        # Create title
        title = f"{symbol_info['symbol']} - {symbol_info['name']}"

        # Create indicator with Area style instead of Line
        indicator = PriceIndicator(
            df=df,
            height=250,
            title=title,
            style="Area",  # Changed from "Line" to "Area"
            theme=theme
        )

        # Calculate indicator
        indicator.calculate()

        # Get chart configuration
        chart_config = indicator.pane()

        # Render chart
        lightweight_charts_v5_component(
            name=symbol_info["symbol"],
            charts=[chart_config],
            height=chart_config["height"],
            zoom_level=250,
            take_screenshot=False,
            configure_time_scale=False,
            fonts=HANDWRITTEN_FONTS if selected_theme_name == "Custom" else None,
            # The period is part of the key: another period starts a new
            # chart with the initial view. With the same key, a longer
            # history of the same symbol would keep the old view
            key=f"chart_{symbol_info['symbol']}_{period}"
        )

    except Exception as e:
        st.error(yahoo_error(symbol_info["symbol"], e))
