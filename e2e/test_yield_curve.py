"""A `yieldCurve` config draws a yield curve chart (see yield_curve_app.py)."""
from pathlib import Path

import pytest
from e2e_utils import StreamlitRunner
from playwright.sync_api import Page

APP = Path(__file__).parent.absolute() / "yield_curve_app.py"
IFRAME = 'iframe[title*="lightweight_charts_v5"]'


@pytest.fixture(autouse=True, scope="module")
def streamlit_app():
    with StreamlitRunner(APP) as runner:
        yield runner


def test_maturities_are_spaced_by_months(page: Page, streamlit_app: StreamlitRunner):
    """On a yield curve chart 20Y to 30Y is ten times as wide as 1Y to 2Y.
    The ordinary time chart read the months as seconds since 1970 and put
    every maturity one bar apart."""
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(streamlit_app.server_url)
    chart = page.frame_locator(IFRAME).locator(".tv-lightweight-charts")
    chart.wait_for(timeout=30_000)
    page.wait_for_timeout(500)
    x = chart.evaluate("""el => {
        const ts = el.parentElement.__lwcChart.timeScale()
        return Object.fromEntries([12, 24, 240, 360].map(m => [m, ts.timeToCoordinate(m)]))
    }""")
    short, long = x["24"] - x["12"], x["360"] - x["240"]
    assert short > 0
    assert long / short == pytest.approx(10, rel=0.05), x
    assert not errors, errors
