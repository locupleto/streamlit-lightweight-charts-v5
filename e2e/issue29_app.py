"""Regression app for GitHub issue #29.

Each component instance below exercises one argument-handling path between
the Python wrapper and the frontend. The e2e test addresses them by order
(nth iframe), so keep the order in sync with test_issue29.py:

    0  data= with OHLC records            (documented single-pane mode)
    1  data= with value records           (single-pane line)
    2  charts=, configure_time_scale=False
    3  charts=, configure_time_scale=True  (must render differently from 2)
    4  charts=[]                           (empty config must not crash)
    5  charts= with a pane missing height  (must not produce NaN sizes)
    6  the reporter's verbatim reproduction from the issue
    7  control: same config as 2 (bitmaps must match 2 exactly)

No network or data dependencies.
"""
import math

import streamlit as st

from lightweight_charts_v5 import lightweight_charts_v5_component

st.set_page_config(layout="wide")


def daily_candles(n=120):
    out, price = [], 100.0
    for i in range(n):
        day = f"2024-{(i // 28) + 1:02d}-{(i % 28) + 1:02d}"
        delta = 2.5 * math.sin(i / 7.0) + 1.2 * math.cos(i / 3.0)
        o, c = price, price + delta
        out.append({"time": day, "open": o, "high": max(o, c) + 0.8,
                    "low": min(o, c) - 0.8, "close": c})
        price = c
    return out


def intraday_candles(n=120, start=1_700_000_000):
    # One-minute bars (UNIX seconds) so that the time scale's timeVisible
    # option, enabled by configure_time_scale, visibly changes the axis labels
    out, price = [], 50.0
    for i in range(n):
        delta = math.sin(i / 5.0)
        o, c = price, price + delta
        out.append({"time": start + 60 * i, "open": o, "high": max(o, c) + 0.3,
                    "low": min(o, c) - 0.3, "close": c})
        price = c
    return out


candles = daily_candles()
line = [{"time": c["time"], "value": c["close"]} for c in candles]
intraday = intraday_candles()


def intraday_pane():
    return [{
        "chart": {"layout": {"background": {"color": "#FFFFFF"}}},
        "series": [{"type": "Candlestick", "data": intraday, "options": {}}],
        "height": 300,
    }]


st.subheader("0 data= OHLC")
lightweight_charts_v5_component(name="data-ohlc", data=candles, height=300, key="data_ohlc")

st.subheader("1 data= value")
lightweight_charts_v5_component(name="data-line", data=line, height=300, key="data_line")

st.subheader("2 configure_time_scale=False")
lightweight_charts_v5_component(name="cts-off", charts=intraday_pane(),
                                configure_time_scale=False, key="cts_off")

st.subheader("3 configure_time_scale=True")
lightweight_charts_v5_component(name="cts-on", charts=intraday_pane(),
                                configure_time_scale=True, key="cts_on")

st.subheader("4 charts=[]")
lightweight_charts_v5_component(name="empty", charts=[], height=200, key="empty")

st.subheader("5 pane without height")
lightweight_charts_v5_component(
    name="no-height",
    charts=[{"series": [{"type": "Line", "data": line, "options": {}}]}],
    height=250,
    key="no_height",
)

st.subheader("6 reporter's exact reproduction")
lightweight_charts_v5_component(
    name="crash-repro",
    data=[{"time": 1700003640, "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5}],
    key="repro",
)

st.subheader("7 control: identical to 2")
lightweight_charts_v5_component(name="cts-off-control", charts=intraday_pane(),
                                configure_time_scale=False, key="cts_off_control")
