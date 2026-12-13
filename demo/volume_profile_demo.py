"""Volume Profile demo: a pivot-based horizontal volume distribution drawn
as rectangles on the candles, with its point of control and value area."""
import streamlit as st
from indicators import PriceIndicator, VolumeIndicator, VolumeProfileIndicator

ZOOM_LEVEL = 150


def settings() -> dict:
    """Volume profile controls in the sidebar."""
    st.sidebar.header("Volume Profile Settings")
    return {
        "num_bins": st.sidebar.slider("Price Bins", 10, 80, 40),
        "left_strength": st.sidebar.slider("Pivot Left Strength", 5, 50, 20),
        "right_strength": st.sidebar.slider("Pivot Right Strength", 5, 50, 20),
        "profile_bar_count": st.sidebar.slider("Profile Width (bars)", 5, 40, 20),
        "value_area_percent": st.sidebar.slider("Value Area %", 10, 90, 50),
        "show_poc": st.sidebar.checkbox("Show POC", value=True),
        "show_value_area": st.sidebar.checkbox("Show Value Area", value=True),
    }


def build_charts(df, title: str, theme, options: dict):
    """Panes for the volume profile demo. Returns (charts config, total height)."""
    vp = VolumeProfileIndicator(df.copy(), **options)
    vp.calculate()

    price = PriceIndicator(df, height=500, title=title, style="Candlestick",
                           rectangles=vp.get_rectangles(), theme=theme)
    price.calculate()
    price_pane = price.pane()
    # Hidden series that widens the time scale for the profile
    price_pane["series"].extend(vp.get_series_configs())

    volume = VolumeIndicator(df, height=120, theme=theme)
    volume.calculate()
    return [price_pane, volume.pane()], 620
