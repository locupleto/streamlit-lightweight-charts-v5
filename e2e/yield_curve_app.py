"""Yield curve app for test_yield_curve.py: a chart config with `yieldCurve`
options gets lightweight-charts' yield curve chart (numeric maturities in
months, spaced by maturity). No network or data dependencies."""
import streamlit as st

from lightweight_charts_v5 import lightweight_charts_v5_component

st.set_page_config(layout="wide")

MONTHS = [1, 2, 3, 6, 12, 24, 36, 60, 84, 120, 240, 360]
YIELDS = [5.38, 5.37, 5.27, 5.09, 4.74, 4.24, 4.04, 3.89, 3.92, 4.01, 4.37, 4.29]

lightweight_charts_v5_component(
    name="yield",
    charts=[{
        "chart": {"yieldCurve": {"baseResolution": 12, "minimumTimeRange": 10,
                                 "startTimeRange": 0}},
        "series": [{"type": "Line", "options": {},
                    "data": [{"time": m, "value": y} for m, y in zip(MONTHS, YIELDS)]}],
        "height": 300,
    }],
    height=300,
    key="yield",
)
