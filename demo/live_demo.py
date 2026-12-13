"""Live intraday chart that refreshes without losing the user's zoom.

Simulated 1-minute bars (no network, no API key): every refresh revises the
forming candle, and every few refreshes a new bar starts. The script sends
the whole chart each time, as Streamlit apps do; the component applies only
what changed to the chart already on screen, so zoom and scroll survive,
including indicator lines, the Ichimoku cloud, indicator panes and the
volume profile.

Two things make that work:
- the chart lives in an ``st.fragment(run_every=...)``, so only it reruns;
- the component gets a stable ``key``, so Streamlit keeps the same instance.

Also available as "Live Demo" in chart_demo.py, which shares render().
"""

import time

import numpy as np
import pandas as pd
import streamlit as st
from chart_themes import ChartThemes
from indicators import (
    IchimokuIndicator,
    MACDIndicator,
    PriceIndicator,
    RSIIndicator,
    SMAIndicator,
    VolumeIndicator,
    VolumeProfileIndicator,
    WilliamsRIndicator,
)

from lightweight_charts_v5 import lightweight_charts_v5_component

BAR_SECONDS = 60
HISTORY_BARS = 300
PRICE_HEIGHT, PANE_HEIGHT = 500, 120
ZOOM_BARS = 150
TITLE = "SIM - Simulated 1-minute bars"

INDICATORS = ["SMA 20/50", "Ichimoku", "Volume profile", "RSI", "MACD", "Williams %R"]
DEFAULT_INDICATORS = ["SMA 20/50", "Volume profile"]
REFRESH_OPTIONS = [0.5, 1.0, 2.0, 5.0]


# --- Simulated market -------------------------------------------------------

def _new_bar(t: int, open_: float, rng: np.random.Generator) -> dict:
    return {"date": t, "open": open_, "high": open_, "low": open_, "close": open_,
            "volume": int(rng.integers(2_000, 6_000))}


def _tick(bar: dict, rng: np.random.Generator) -> None:
    """Move the forming bar's close a little, as trades come in."""
    bar["close"] = round(bar["close"] * (1 + rng.normal(0, 0.0015)), 2)
    bar["high"] = max(bar["high"], bar["close"])
    bar["low"] = min(bar["low"], bar["close"])
    bar["volume"] += int(rng.integers(100, 1_500))


def init_state() -> None:
    """Start a fresh simulation: HISTORY_BARS finished bars up to now."""
    rng = np.random.default_rng(7)
    start = (int(time.time()) // BAR_SECONDS - HISTORY_BARS) * BAR_SECONDS
    bars, price = [], 100.0
    for i in range(HISTORY_BARS):
        bar = _new_bar(start + i * BAR_SECONDS, price, rng)
        for _ in range(6):
            _tick(bar, rng)
        bars.append(bar)
        price = bar["close"]
    st.session_state.live_bars = bars
    st.session_state.live_rng = rng
    st.session_state.live_ticks = 0
    st.session_state.live_remounts = 0


def advance(ticks_per_bar: int) -> None:
    """One refresh: revise the forming bar; every ticks_per_bar, start a new one."""
    if "live_bars" not in st.session_state:
        init_state()
    bars, rng = st.session_state.live_bars, st.session_state.live_rng
    st.session_state.live_ticks += 1
    if st.session_state.live_ticks % ticks_per_bar == 0:
        bars.append(_new_bar(bars[-1]["date"] + BAR_SECONDS, bars[-1]["close"], rng))
    _tick(bars[-1], rng)


# --- Chart ------------------------------------------------------------------

def build_charts(bars: list[dict], theme, indicators: list[str],
                 vp_strength: int = 10) -> tuple[list[dict], int]:
    """Panes for the live chart, built with the same indicator classes as the
    other demos. Returns (charts config, total height)."""
    df = pd.DataFrame(bars)

    overlays = []
    if "SMA 20/50" in indicators:
        overlays += [SMAIndicator(df, period=20, color=theme.secondary_line_color),
                     SMAIndicator(df, period=50, color=theme.tertiary_line_color)]
    if "Ichimoku" in indicators:
        # Tenkan, Kijun, Chikou and the kumo cloud 26 bars into the future
        overlays.append(IchimokuIndicator(df))
    for overlay in overlays:
        overlay.calculate()
    vp, rectangles = None, []
    if "Volume profile" in indicators:
        vp = VolumeProfileIndicator(df.copy(), left_strength=vp_strength,
                                    right_strength=vp_strength, num_bins=30,
                                    profile_bar_count=20)
        vp.calculate()
        rectangles = vp.get_rectangles()

    price = PriceIndicator(df, height=PRICE_HEIGHT, title=TITLE, style="Candlestick",
                           overlays=overlays, rectangles=rectangles, theme=theme)
    price.calculate()
    price_pane = price.pane()
    # Intraday: show clock times on the shared time axis
    price_pane["chart"]["timeScale"] = {"timeVisible": True, "secondsVisible": False}
    if vp is not None:
        # Hidden series that widens the time scale for the profile
        price_pane["series"].extend(vp.get_series_configs())

    panes = [price_pane]
    extra = [VolumeIndicator(df, height=PANE_HEIGHT, theme=theme)]
    if "RSI" in indicators:
        extra.append(RSIIndicator(df, height=PANE_HEIGHT, theme=theme))
    if "MACD" in indicators:
        extra.append(MACDIndicator(df, height=PANE_HEIGHT, theme=theme))
    if "Williams %R" in indicators:
        extra.append(WilliamsRIndicator(df, height=PANE_HEIGHT, theme=theme))
    for indicator in extra:
        indicator.calculate()
        panes.append(indicator.pane())

    return panes, PRICE_HEIGHT + PANE_HEIGHT * len(extra)


def render(theme, indicators: list[str], interval: float, ticks_per_bar: int = 5,
           vp_strength: int = 10, rebuild: bool = False, show_status: bool = True,
           take_screenshot: bool = False, key: str = "live_chart",
           fonts: list[str] | None = None):
    """The live chart fragment: advances the simulation and redraws every interval."""

    @st.fragment(run_every=interval)
    def live_chart():
        advance(ticks_per_bar)
        if rebuild:
            st.session_state.live_remounts += 1
        bars = st.session_state.live_bars
        charts, height = build_charts(bars, theme, indicators, vp_strength)
        result = lightweight_charts_v5_component(
            name="live",
            charts=charts,
            height=height,
            zoom_level=ZOOM_BARS,
            take_screenshot=take_screenshot,
            fonts=fonts,
            # A stable key keeps the chart instance; changing it rebuilds it
            key=f"{key}_{st.session_state.live_remounts}",
        )
        if show_status:
            st.caption(f"{len(bars)} bars · last close {bars[-1]['close']:.2f} · "
                       f"refresh #{st.session_state.live_ticks}")
        return result

    return live_chart()


def main():
    st.set_page_config(layout="wide", page_title="Live Chart Demo")
    if "live_bars" not in st.session_state:
        init_state()

    col0, col1, col2, col3 = st.columns(4)
    with col0:
        theme_name = st.selectbox("Select Theme", ["Light", "Dark", "Black"], index=1)
    with col1:
        interval = st.select_slider("Refresh every", REFRESH_OPTIONS, value=1.0,
                                    format_func=lambda s: f"{s:g} s")
    with col2:
        ticks_per_bar = st.slider("Refreshes per new bar", 1, 10, 5)
    with col3:
        st.write("")
        st.write("")
        if st.button("Reset data"):
            init_state()

    col0, col1, col2 = st.columns([2, 1, 1])
    with col0:
        indicators = st.multiselect("Indicators", INDICATORS, default=DEFAULT_INDICATORS)
    with col1:
        vp_strength = (st.slider("Profile pivot strength", 5, 30, 10)
                       if "Volume profile" in indicators else 10)
    with col2:
        st.write("")
        st.write("")
        rebuild = st.checkbox(
            "Rebuild on every refresh (old behaviour)", value=False,
            help="Gives the component a new key each refresh, so it is rebuilt "
                 "from scratch: zoom resets and the chart flickers.",
        )

    theme = {"Light": ChartThemes.light(), "Dark": ChartThemes.dark(),
             "Black": ChartThemes.black()}[theme_name]
    render(theme, indicators, interval, ticks_per_bar, vp_strength, rebuild)


if __name__ == "__main__":
    main()
