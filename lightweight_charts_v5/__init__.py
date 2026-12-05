# __init__.py

import os
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _dist_version

import streamlit.components.v1 as components

COMPONENT_NAME = "lightweight_charts_v5_component"

try:
    __version__ = _dist_version("streamlit-lightweight-charts-v5")
except PackageNotFoundError:
    # Source checkout that was never pip-installed
    __version__ = "0.0.0+dev"

# Loading the frontend from the Vite dev server (npm start, port 3001) is an
# explicit opt-in so that installed releases never touch the network:
#   LWC_V5_DEV_SERVER=1                  -> http://localhost:3001
#   LWC_V5_DEV_SERVER=http://host:port   -> custom dev server URL
_dev_server = os.environ.get("LWC_V5_DEV_SERVER", "")
if _dev_server.lower() in ("1", "true", "yes"):
    _dev_server = "http://localhost:3001"

if _dev_server:
    _component_func = components.declare_component(COMPONENT_NAME, url=_dev_server)
else:
    parent_dir = os.path.dirname(os.path.abspath(__file__))
    build_dir = os.path.join(parent_dir, "frontend/build")
    _component_func = components.declare_component(COMPONENT_NAME, path=build_dir)

_OHLC_KEYS = frozenset(("open", "high", "low", "close"))


def _single_pane_charts(data, height):
    """Wrap single-pane `data` records in the `charts` structure the frontend reads.

    Records carrying open/high/low/close become a candlestick series, records
    carrying "value" a line series. The series type is decided by the first
    record, so all records are expected to share its shape.
    """
    if not isinstance(data, (list, tuple)):
        hint = (" Convert a DataFrame with df.to_dict('records')."
                if hasattr(data, "to_dict") else "")
        raise TypeError(
            f"`data` must be a list of dicts, got {type(data).__name__}.{hint}"
        )
    data = list(data)
    if not data:
        series_type = "Line"  # nothing to draw; any type renders empty
    else:
        first = data[0]
        if not isinstance(first, dict):
            raise TypeError(
                f"`data` must be a list of dicts, got a list of {type(first).__name__}."
            )
        if _OHLC_KEYS <= first.keys():
            series_type = "Candlestick"
        elif "value" in first:
            series_type = "Line"
        else:
            raise ValueError(
                "`data` records need lowercase 'open', 'high', 'low', 'close' "
                f"(candlesticks) or 'value' (line) keys; got {sorted(first)}."
            )
    return [{
        "series": [{"type": series_type, "data": data, "options": {}}],
        "height": height,
    }]


def lightweight_charts_v5_component(name, data=None,
                                    charts=None,
                                    height: int = 400,
                                    take_screenshot: bool = False,
                                    zoom_level: int = 200,
                                    fonts: list[str] = None,
                                    configure_time_scale: bool = False,
                                    key=None):
    """
    Create a new instance of the component.

    Parameters
    ----------
    name: str
        A label or title.
    data: list of dict
        Shortcut for a single-pane chart with one series, used when `charts`
        is not given. Records with "open", "high", "low" and "close" keys are
        drawn as candlesticks, records with a "value" key as a line. The
        pane is `height` pixels tall. For a DataFrame, pass
        df.to_dict("records").
    charts: list of dict
        A list of pane configuration dictionaries (for multiple panes).
        Takes precedence over `data`. One of `charts` or `data` is required.

        Each series in a chart can include rectangles with the following format:
        {
            "startTime": "2023-01-01",  # Time for the starting point
            "startPrice": 100.0,        # Price for the starting point
            "endTime": "2023-01-15",    # Time for the ending point
            "endPrice": 120.0,          # Price for the ending point
            "fillColor": "rgba(255, 0, 0, 0.2)",  # Fill color with opacity
            "borderColor": "rgba(255, 0, 0, 1)",  # Optional border color
            "borderWidth": 1,           # Optional border width
            "opacity": 0.5              # Optional opacity (overrides the one in fillColor)
        }

    height: int
        Height in pixels of the pane built from `data`, and of any pane in
        `charts` that has no "height" of its own.
    take_screenshot: bool
        If True, triggers a screenshot of the chart
    zoom_level: int
        Number of bars to show in the initial view (default: 200).
    fonts: List[str]
        List of optional google fonts that will be downloaded for use.
    configure_time_scale: bool
        If True, applies additional time scale configuration that helps with
        multi-chart layouts with really small charts but may cause issues with
        screenshot functionality. Default is False.
    key: str or None
        Optional key.

    Returns
    -------
    dict or int
        If take_screenshot is True, returns a dict containing the screenshot data.
        Otherwise returns the component's default return value (int).
    """
    # Use different defaults based on screenshot mode
    default_value = None if take_screenshot else 0

    # The frontend renders `charts` only, so single-pane `data` is converted
    # into an equivalent one-pane `charts` config here
    if charts is None:
        if data is None:
            raise TypeError(
                "lightweight_charts_v5_component() needs either `charts` "
                "(a list of pane configs) or `data` (records for a single pane)."
            )
        charts = _single_pane_charts(data, height)
    elif not isinstance(charts, (list, tuple)):
        hint = " Wrap a single pane in a list: charts=[pane]." if isinstance(
            charts, dict) else ""
        raise TypeError(
            f"`charts` must be a list of pane configs, got {type(charts).__name__}.{hint}"
        )

    # Kwarg names are read verbatim by the frontend (args.<name>)
    return _component_func(
        name=name,
        charts=charts,
        height=height,
        take_screenshot=take_screenshot,
        zoom_level=zoom_level,
        fonts=fonts,
        configure_time_scale=configure_time_scale,
        key=key,
        default=default_value,
    )
