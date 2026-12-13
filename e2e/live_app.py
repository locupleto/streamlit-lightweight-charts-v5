"""Live-update app for test_live_updates.py.

A fragment reruns every 0.5 s and sends the whole chart again: the last bar
is revised every run and a new bar arrives every other run; the pane title
and a rectangle (as a recomputed volume profile would) change too. With a
stable key the component must update the existing chart in place.

?mode=append  (default) the history grows from 100 bars
?mode=rolling the latest 100 bars only: the oldest drops as a new one arrives
?mode=trim    from run 10 the last bars are removed (a corrected history)
?mode=blank   until run 10 the candles are whitespace (times only)
?future=1     a second series of whitespace points runs 20 bars past the
              last candle, as a volume profile's reference series does

No network or data dependencies.
"""
import streamlit as st

from lightweight_charts_v5 import lightweight_charts_v5_component

st.set_page_config(layout="wide")
mode = st.query_params.get("mode", "append")
rolling = mode == "rolling"
future = st.query_params.get("future") == "1"

if "n" not in st.session_state:
    st.session_state.n = 0


@st.fragment(run_every=0.5)
def live():
    st.session_state.n += 1
    n = st.session_state.n
    end = 90 if mode == "trim" and n >= 10 else 100 + n // 2
    start = end - 100 if rolling else 0
    candles = [
        {"time": 1_700_000_000 + 60 * i, "open": 100 + i % 7, "high": 104 + i % 7,
         "low": 98 + i % 7, "close": 101 + i % 7 + (n % 3 if i == end - 1 else 0)}
        for i in range(start, end)
    ]
    if mode == "blank" and n < 10:
        candles = [{"time": c["time"]} for c in candles]
    series = [{"type": "Candlestick", "data": candles, "options": {},
               "rectangles": [{
                   "startTime": candles[-20]["time"], "endTime": candles[-1]["time"],
                   "startPrice": 105 + n % 3, "endPrice": 100,
                   "fillColor": "rgba(255, 0, 0, 0.3)"}]}]
    if future:
        series.append({"type": "Line", "options": {"visible": False},
                       "data": [{"time": candles[0]["time"] + 60 * i}
                                for i in range(len(candles) + 20)]})
    lightweight_charts_v5_component(
        name="live",
        charts=[{"series": series, "height": 300, "title": f"LIVE run {n}"}],
        height=300,
        zoom_level=50,
        key="live",
    )
    st.write(f"run {n}")


live()
