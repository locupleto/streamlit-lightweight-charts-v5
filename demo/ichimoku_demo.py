"""Ichimoku demo: Tenkan, Kijun, Chikou and the kumo cloud filled between the
forward-displaced Senkou spans, green or red by regime."""
import streamlit as st
from indicators import IchimokuIndicator, PriceIndicator, VolumeIndicator

ZOOM_LEVEL = 180


def settings() -> dict:
    """Ichimoku controls in the sidebar."""
    st.sidebar.header("Ichimoku Settings")
    return {
        "tenkan_period": st.sidebar.slider("Tenkan Period", 5, 20, 9),
        "kijun_period": st.sidebar.slider("Kijun Period", 10, 60, 26),
        "senkou_b_period": st.sidebar.slider("Senkou B Period", 20, 120, 52),
        "displacement": st.sidebar.slider("Displacement", 10, 52, 26),
        "show_chikou": st.sidebar.checkbox("Show Chikou Span", value=True),
    }


def build_charts(df, title: str, theme, options: dict):
    """Panes for the Ichimoku demo. Returns (charts config, total height)."""
    ichimoku = IchimokuIndicator(df, **options)
    price = PriceIndicator(df, height=500, title=title, style="Candlestick",
                           overlays=[ichimoku], theme=theme)
    price.calculate()
    volume = VolumeIndicator(df, height=120, theme=theme)
    volume.calculate()
    return [price.pane(), volume.pane()], 620
