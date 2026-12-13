"""Live-update app for test_live_updates.py.

A fragment reruns every 0.5 s and sends the whole chart again with the
forming bar revised and, every other run, one bar appended; the pane title
changes too, and so does a rectangle (as a recomputed volume profile would).
With a stable key the component must update the existing chart in place
instead of rebuilding it. No network or data dependencies.
"""
import streamlit as st

from lightweight_charts_v5 import lightweight_charts_v5_component

st.set_page_config(layout="wide")

if "n" not in st.session_state:
    st.session_state.n = 0


@st.fragment(run_every=0.5)
def live():
    st.session_state.n += 1
    n = st.session_state.n
    bars = 100 + n // 2
    candles = [
        {"time": 1_700_000_000 + 60 * i, "open": 100 + i % 7, "high": 104 + i % 7,
         "low": 98 + i % 7, "close": 101 + i % 7 + (n % 3 if i == bars - 1 else 0)}
        for i in range(bars)
    ]
    lightweight_charts_v5_component(
        name="live",
        charts=[{"series": [{"type": "Candlestick", "data": candles, "options": {},
                             "rectangles": [{
                                 "startTime": candles[-20]["time"], "endTime": candles[-1]["time"],
                                 "startPrice": 105 + n % 3, "endPrice": 100,
                                 "fillColor": "rgba(255, 0, 0, 0.3)"}]}],
                 "height": 300, "title": f"LIVE run {n}"}],
        height=300,
        zoom_level=50,
        key="live",
    )
    st.write(f"run {n}")


live()
