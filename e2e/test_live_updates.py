"""Data refreshes update the chart in place (see live_app.py)."""
from pathlib import Path

import pytest
from e2e_utils import StreamlitRunner
from playwright.sync_api import Page

APP = Path(__file__).parent.absolute() / "live_app.py"
IFRAME = 'iframe[title*="lightweight_charts_v5"]'


@pytest.fixture(autouse=True, scope="module")
def streamlit_app():
    with StreamlitRunner(APP) as runner:
        yield runner


def run_count(page: Page) -> int:
    return int(page.get_by_text("run ", exact=False).last.inner_text().split()[-1])


def test_refresh_keeps_the_chart_instance(page: Page, streamlit_app: StreamlitRunner):
    """Several data refreshes must not rebuild the chart (which resets zoom)."""
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(streamlit_app.server_url)
    frame = page.frame_locator(IFRAME)
    chart = frame.locator(".tv-lightweight-charts")
    chart.wait_for(timeout=30_000)

    # Mark the chart's root element; a rebuild would replace it
    chart.evaluate("el => el.setAttribute('data-probe', '1')")
    first = run_count(page)
    page.wait_for_function(
        "n => [...document.querySelectorAll('p')].some("
        "p => /^run \\d+$/.test(p.textContent) && +p.textContent.split(' ')[1] >= n)",
        arg=first + 4, timeout=15_000,
    )

    assert run_count(page) >= first + 4, "the fragment did not refresh"
    assert frame.locator(".tv-lightweight-charts[data-probe='1']").count() == 1, (
        "the chart was rebuilt on a data refresh"
    )
    assert not errors, errors
