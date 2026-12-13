"""Live intraday chart that refreshes without losing the user's zoom.

Simulated 1-minute bars (no network, no API key): every refresh revises the
forming candle, and every few refreshes a new bar starts. The script sends
the whole chart each time, as Streamlit apps do; the component applies only
what changed to the chart already on screen, so zoom and scroll survive.

Two things make that work:
- the chart lives in an ``st.fragment(run_every=...)``, so only it reruns;
- the component gets a stable ``key``, so Streamlit keeps the same instance.
"""

import time

import numpy as np
import pandas as pd
import streamlit as st
from chart_themes import ChartThemes
from indicators import VolumeProfileIndicator

from lightweight_charts_v5 import lightweight_charts_v5_component

BAR_SECONDS = 60
HISTORY_BARS = 300
PRICE_HEIGHT, VOLUME_HEIGHT = 440, 120


def new_bar(t: int, open_: float, rng: np.random.Generator) -> dict:
    return {"time": t, "open": open_, "high": open_, "low": open_, "close": open_,
            "volume": int(rng.integers(2_000, 6_000))}


def tick(bar: dict, rng: np.random.Generator) -> None:
    """Move the forming bar's close a little, as trades come in."""
    bar["close"] = round(bar["close"] * (1 + rng.normal(0, 0.0015)), 2)
    bar["high"] = max(bar["high"], bar["close"])
    bar["low"] = min(bar["low"], bar["close"])
    bar["volume"] += int(rng.integers(100, 1_500))


def init_state() -> None:
    rng = np.random.default_rng(7)
    start = (int(time.time()) // BAR_SECONDS - HISTORY_BARS) * BAR_SECONDS
    bars, price = [], 100.0
    for i in range(HISTORY_BARS):
        bar = new_bar(start + i * BAR_SECONDS, price, rng)
        for _ in range(6):
            tick(bar, rng)
        bars.append(bar)
        price = bar["close"]
    st.session_state.bars = bars
    st.session_state.rng = rng
    st.session_state.ticks = 0
    st.session_state.remounts = 0


def advance(ticks_per_bar: int) -> None:
    bars, rng = st.session_state.bars, st.session_state.rng
    st.session_state.ticks += 1
    if st.session_state.ticks % ticks_per_bar == 0:
        bars.append(new_bar(bars[-1]["time"] + BAR_SECONDS, bars[-1]["close"], rng))
    tick(bars[-1], rng)


def volume_profile(bars: list[dict], strength: int) -> tuple[list[dict], list[dict]]:
    """Rectangles for the candle series plus a hidden series that widens the
    time scale for them. Both change on every refresh and are swapped in place."""
    vp = VolumeProfileIndicator(pd.DataFrame(bars).rename(columns={"time": "date"}),
                                left_strength=strength, right_strength=strength,
                                num_bins=30, profile_bar_count=20)
    vp.calculate()
    return vp.get_rectangles(), vp.get_series_configs()


def build_panes(bars: list[dict], theme, vp_strength: int = 0) -> list[dict]:
    chart = theme.to_dict()
    chart["timeScale"] = {"timeVisible": True, "secondsVisible": False}
    first, last = bars[0]["open"], bars[-1]["close"]
    candles = [{k: b[k] for k in ("time", "open", "high", "low", "close")} for b in bars]
    up, down = theme.volume_up_color, theme.volume_down_color
    volume = [{"time": b["time"], "value": b["volume"],
               "color": up if b["close"] >= b["open"] else down}
              for b in bars]
    candle_series = {"type": "Candlestick", "data": candles, "options": {
        "upColor": theme.up_color, "downColor": theme.down_color,
        "wickUpColor": theme.up_color, "wickDownColor": theme.down_color,
        "borderVisible": False,
    }}
    price_series = [candle_series]
    if vp_strength:
        rectangles, extra_series = volume_profile(bars, vp_strength)
        candle_series["rectangles"] = rectangles
        price_series += extra_series
    return [
        {
            "chart": chart,
            "series": price_series,
            "height": PRICE_HEIGHT,
            # The title changes on every tick too; it is updated in place
            "title": f"DEMO 1m - simulated ({(last / first - 1) * 100:+.2f}%)",
        },
        {
            "chart": chart,
            "series": [{"type": "Histogram", "data": volume, "options": {
                "priceFormat": {"type": "volume"}, "priceLineVisible": False,
            }}],
            "height": VOLUME_HEIGHT,
            "title": "Volume",
        },
    ]


def main():
    st.set_page_config(layout="wide", page_title="Live Chart Demo")
    if "bars" not in st.session_state:
        init_state()

    st.sidebar.header("Live Settings")
    interval = st.sidebar.select_slider("Refresh every", [0.5, 1.0, 2.0, 5.0], value=1.0,
                                        format_func=lambda s: f"{s:g} s")
    ticks_per_bar = st.sidebar.slider("Refreshes per new bar", 1, 10, 5)
    theme_name = st.sidebar.selectbox("Theme", ["Light", "Dark", "Black"], index=1)
    show_vp = st.sidebar.checkbox("Volume profile", value=False,
                                  help="Pivot-based volume profile, recomputed on every refresh.")
    vp_strength = st.sidebar.slider("Profile pivot strength", 5, 30, 10) if show_vp else 0
    rebuild = st.sidebar.checkbox(
        "Rebuild on every refresh (old behaviour)", value=False,
        help="Gives the component a new key each refresh, so it is rebuilt "
             "from scratch: zoom resets and the chart flickers.",
    )
    if st.sidebar.button("Reset data"):
        init_state()

    st.title("Live Chart Demo")
    st.caption(
        "Simulated 1-minute bars. Zoom or scroll the chart, then watch it keep "
        "your view while the forming candle moves and new bars arrive."
    )
    theme = {"Light": ChartThemes.light(), "Dark": ChartThemes.dark(),
             "Black": ChartThemes.black()}[theme_name]

    @st.fragment(run_every=interval)
    def live_chart():
        advance(ticks_per_bar)
        if rebuild:
            st.session_state.remounts += 1
        bars = st.session_state.bars
        lightweight_charts_v5_component(
            name="live",
            charts=build_panes(bars, theme, vp_strength),
            height=PRICE_HEIGHT + VOLUME_HEIGHT,
            zoom_level=120,
            key=f"live_chart_{st.session_state.remounts}",
        )
        st.caption(f"{len(bars)} bars · last close {bars[-1]['close']:.2f} · "
                   f"refresh #{st.session_state.ticks}")

    live_chart()


if __name__ == "__main__":
    main()
