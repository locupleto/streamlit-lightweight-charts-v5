"""The SIMULATED symbol: a simulated market of 1-minute bars, no network needed.

Every refresh revises the forming candle, and every few refreshes a new bar
starts. chart_demo.py draws it in an ``st.fragment(run_every=...)`` with a
stable component ``key``: the script sends the whole chart each time, and the
component applies only what changed to the chart already on screen, so the
user's zoom and scroll survive every refresh, indicators included.
"""

from __future__ import annotations

import time

import numpy as np
import pandas as pd
import streamlit as st

SYMBOL = "SIMULATED"
TITLE = "SIMULATED - Simulated 1-minute bars"
BAR_SECONDS = 60
HISTORY_BARS = 300
TICKS_PER_BAR = 5
REFRESH_OPTIONS = [0.5, 1.0, 2.0, 5.0]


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
    st.session_state.sim_bars = bars
    st.session_state.sim_rng = rng
    st.session_state.sim_ticks = 0


def advance(ticks_per_bar: int = TICKS_PER_BAR) -> None:
    """One refresh: revise the forming bar; every ticks_per_bar, start a new one."""
    if "sim_bars" not in st.session_state:
        init_state()
    bars, rng = st.session_state.sim_bars, st.session_state.sim_rng
    st.session_state.sim_ticks += 1
    if st.session_state.sim_ticks % ticks_per_bar == 0:
        bars.append(_new_bar(bars[-1]["date"] + BAR_SECONDS, bars[-1]["close"], rng))
    _tick(bars[-1], rng)


def dataframe() -> pd.DataFrame:
    """The bars so far, with UNIX-second dates, as the demo indicators expect."""
    if "sim_bars" not in st.session_state:
        init_state()
    return pd.DataFrame(st.session_state.sim_bars)


def show_clock_times(charts: list[dict]) -> None:
    """Intraday bars: clock times on the shared time axis."""
    charts[0].setdefault("chart", {})["timeScale"] = {"timeVisible": True,
                                                     "secondsVisible": False}
