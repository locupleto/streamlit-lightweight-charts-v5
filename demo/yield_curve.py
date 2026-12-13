from typing import Any


def get_sample_yield_curves() -> list[dict[str, Any]]:

    """Sample yield curves: maturity in months ("time") and yield in percent.
    The `yieldCurve` chart options make the component draw them on a
    numeric maturity axis (1M ... 30Y) with points spaced by maturity."""
    curve1 = [
        {"time": 1, "value": 5.378},
        {"time": 2, "value": 5.372},
        {"time": 3, "value": 5.271},
        {"time": 6, "value": 5.094},
        {"time": 12, "value": 4.739},
        {"time": 24, "value": 4.237},
        {"time": 36, "value": 4.036},
        {"time": 60, "value": 3.887},
        {"time": 84, "value": 3.921},
        {"time": 120, "value": 4.007},
        {"time": 240, "value": 4.366},
        {"time": 360, "value": 4.29},
    ]

    curve2 = [
        {"time": 1, "value": 5.381},
        {"time": 2, "value": 5.393},
        {"time": 3, "value": 5.425},
        {"time": 6, "value": 5.494},
        {"time": 12, "value": 5.377},
        {"time": 24, "value": 4.883},
        {"time": 36, "value": 4.554},
        {"time": 60, "value": 4.241},
        {"time": 84, "value": 4.172},
        {"time": 120, "value": 4.084},
        {"time": 240, "value": 4.365},
        {"time": 360, "value": 4.176},
    ]
    return [curve1, curve2]

def get_yield_curve_config(theme: dict) -> dict[str, Any]:
    """Creates yield curve chart configuration"""
    curves = get_sample_yield_curves()

    # Extract title font settings from theme correctly
    title_font_family = theme.get("titleOptions", {}).get("fontFamily", "inherit")
    title_font_size = theme.get("titleOptions", {}).get("fontSize", 14)
    title_font_style = theme.get("titleOptions", {}).get("fontStyle", "normal")

    return {
        "chart": {
            "layout": theme["layout"],
            "grid": {
                "vertLines": {"visible": False},
                "horzLines": {"visible": False},
            },
            # Pad the axis with a point per year from 0 months: maturities
            # from 1Y up are spaced by maturity, and those under a year get
            # room of their own in the first year
            "yieldCurve": {
                "baseResolution": 12,
                "minimumTimeRange": 10,
                "startTimeRange": 0,
            },
            "handleScroll": False,
            "handleScale": False,
            "fontFamily": "inherit",
            "titleFontFamily": title_font_family,
            "titleFontSize": title_font_size,
            "titleFontStyle": title_font_style,
        },
        "series": [
            {
                "type": "Line",
                "data": curves[0],
                "options": {
                    "lineType": 2,
                    "color": "#26c6da",
                    "pointMarkersVisible": True,
                    "lineWidth": 2,
                    "title": "Curve A",
                }
            },
            {
                "type": "Line",
                "data": curves[1],
                "options": {
                    "lineType": 2,
                    "color": "rgb(164, 89, 209)",
                    "pointMarkersVisible": True,
                    "lineWidth": 1,
                    "title": "Curve B",
                }
            }
        ],
        "height": 400,
        "title": "Yield Curve Comparison",
    }
