"""Unit tests for the Python wrapper: what it sends across to the frontend.

The Streamlit component function is replaced with a recorder, so these tests
need neither a running Streamlit server nor a built frontend.
"""
import pytest

import lightweight_charts_v5 as lwc

OHLC = [
    {"time": "2024-01-01", "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5},
    {"time": "2024-01-02", "open": 1.5, "high": 2.5, "low": 1.0, "close": 2.0},
]
VALUES = [{"time": "2024-01-01", "value": 1.0}, {"time": "2024-01-02", "value": 2.0}]


@pytest.fixture
def sent(monkeypatch):
    """Capture the kwargs the wrapper passes to the component function."""
    calls = []

    def recorder(**kwargs):
        calls.append(kwargs)
        return kwargs.get("default")

    monkeypatch.setattr(lwc, "_component_func", recorder)

    def last():
        assert calls, "component function was not called"
        return calls[-1]

    return last


def test_data_ohlc_becomes_single_candlestick_pane(sent):
    lwc.lightweight_charts_v5_component("x", data=OHLC, height=321)
    charts = sent()["charts"]
    assert len(charts) == 1
    assert charts[0]["height"] == 321
    (series,) = charts[0]["series"]
    assert series["type"] == "Candlestick"
    assert series["data"] == OHLC


def test_data_values_becomes_single_line_pane(sent):
    lwc.lightweight_charts_v5_component("x", data=VALUES)
    (series,) = sent()["charts"][0]["series"]
    assert series["type"] == "Line"
    assert sent()["charts"][0]["height"] == 400  # documented default


def test_empty_data_is_a_valid_empty_chart(sent):
    lwc.lightweight_charts_v5_component("x", data=[])
    (series,) = sent()["charts"][0]["series"]
    assert series["data"] == []


def test_data_mode_does_not_send_a_separate_data_kwarg(sent):
    # The frontend only reads `charts`; a stray `data` kwarg would be dead weight
    lwc.lightweight_charts_v5_component("x", data=OHLC)
    assert "data" not in sent()


def test_data_mode_forwards_fonts(sent):
    lwc.lightweight_charts_v5_component("x", data=OHLC, fonts=["Roboto"])
    assert sent()["fonts"] == ["Roboto"]


def test_charts_are_passed_through_unchanged(sent):
    charts = [{"series": [{"type": "Line", "data": VALUES}], "height": 200}]
    lwc.lightweight_charts_v5_component("x", charts=charts)
    assert sent()["charts"] is charts


def test_charts_take_precedence_over_data(sent):
    charts = [{"series": [{"type": "Line", "data": VALUES}], "height": 200}]
    lwc.lightweight_charts_v5_component("x", data=OHLC, charts=charts)
    assert sent()["charts"] is charts


def test_neither_data_nor_charts_raises():
    with pytest.raises(TypeError, match="data.*charts|charts.*data"):
        lwc.lightweight_charts_v5_component("x")


def test_tuple_data_is_accepted(sent):
    lwc.lightweight_charts_v5_component("x", data=tuple(OHLC))
    (series,) = sent()["charts"][0]["series"]
    assert series["type"] == "Candlestick"
    assert series["data"] == OHLC


class FakeDataFrame:
    """Stands in for pandas.DataFrame without importing pandas."""

    def to_dict(self, orient):
        return OHLC


def test_dataframe_data_raises_with_hint():
    with pytest.raises(TypeError, match=r"to_dict\('records'\)"):
        lwc.lightweight_charts_v5_component("x", data=FakeDataFrame())


@pytest.mark.parametrize("data", [OHLC[0], "2024-01-01", 42])
def test_non_list_data_raises(data):
    with pytest.raises(TypeError, match="list of dicts"):
        lwc.lightweight_charts_v5_component("x", data=data)


def test_list_of_non_dicts_raises():
    with pytest.raises(TypeError, match="list of float"):
        lwc.lightweight_charts_v5_component("x", data=[1.0, 2.0])


def test_unrecognised_record_keys_raise():
    # yfinance-style capitalised columns: would silently draw an empty line
    record = {"time": "2024-01-01", "Open": 1, "High": 2, "Low": 0.5, "Close": 1.5}
    with pytest.raises(ValueError, match="lowercase"):
        lwc.lightweight_charts_v5_component("x", data=[record])


def test_single_pane_dict_as_charts_raises_with_hint():
    pane = {"series": [{"type": "Line", "data": VALUES}], "height": 200}
    with pytest.raises(TypeError, match=r"charts=\[pane\]"):
        lwc.lightweight_charts_v5_component("x", charts=pane)


def test_tuple_charts_are_accepted(sent):
    charts = ({"series": [{"type": "Line", "data": VALUES}], "height": 200},)
    lwc.lightweight_charts_v5_component("x", charts=charts)
    assert sent()["charts"] is charts


@pytest.mark.parametrize("value", [True, False])
@pytest.mark.parametrize("mode", ["data", "charts"])
def test_configure_time_scale_is_forwarded(sent, mode, value):
    # Pins the kwarg contract only; whether the frontend honours it is
    # covered by e2e/test_issue29.py::test_configure_time_scale_takes_effect
    kwargs = {"data": OHLC} if mode == "data" else {
        "charts": [{"series": [{"type": "Line", "data": VALUES}], "height": 200}]}
    lwc.lightweight_charts_v5_component("x", configure_time_scale=value, **kwargs)
    # The frontend reads the snake_case name, like take_screenshot/zoom_level
    assert sent()["configure_time_scale"] is value


@pytest.mark.parametrize("shot, default", [(False, 0), (True, None)])
def test_default_value_depends_on_screenshot_mode(sent, shot, default):
    lwc.lightweight_charts_v5_component("x", data=OHLC, take_screenshot=shot)
    assert sent()["default"] is default
