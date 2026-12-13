"""Data refreshes update the chart in place and keep the view (see live_app.py)."""
from pathlib import Path

import pytest
from e2e_utils import StreamlitRunner
from playwright.sync_api import Page

APP = Path(__file__).parent.absolute() / "live_app.py"
IFRAME = 'iframe[title*="lightweight_charts_v5"]'
# The component exposes its chart on the container for these tests
CHART = "el => el.parentElement.__lwcChart"


@pytest.fixture(autouse=True, scope="module")
def streamlit_app():
    with StreamlitRunner(APP) as runner:
        yield runner


def run_count(page: Page) -> int:
    texts = page.locator("p").all_inner_texts()
    return max(int(t.split()[1]) for t in texts if t.startswith("run ") and t[4:].isdigit())


def wait_runs(page: Page, runs: int) -> None:
    """Wait for `runs` more refreshes (each other one appends a bar)."""
    target = run_count(page) + runs
    page.wait_for_function(
        "n => [...document.querySelectorAll('p')].some("
        "p => /^run \\d+$/.test(p.textContent) && +p.textContent.split(' ')[1] >= n)",
        arg=target, timeout=20_000,
    )


def open_chart(page: Page, url: str):
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    chart = page.frame_locator(IFRAME).locator(".tv-lightweight-charts")
    chart.wait_for(timeout=30_000)
    page.wait_for_timeout(500)
    return chart, errors


def view(chart) -> dict:
    return chart.evaluate(f"""el => {{
        const c = ({CHART})(el)
        const r = c.timeScale().getVisibleRange()
        const l = c.timeScale().getVisibleLogicalRange()
        const d = c.panes()[0].getSeries()[0].data()
        return {{from: r.from, to: r.to, width: l.to - l.from,
                 last: d[d.length - 1].time, bars: d.length}}
    }}""")


def test_refresh_keeps_the_chart_instance(page: Page, streamlit_app: StreamlitRunner):
    """Several data refreshes must not rebuild the chart (which resets zoom)."""
    chart, errors = open_chart(page, streamlit_app.server_url)
    chart.evaluate("el => el.setAttribute('data-probe', '1')")
    wait_runs(page, 4)
    assert chart.evaluate("el => el.getAttribute('data-probe')") == "1", (
        "the chart was rebuilt on a data refresh"
    )
    assert not errors, errors


@pytest.mark.parametrize("mode", ["append", "rolling"])
def test_history_view_survives_refreshes(page: Page, streamlit_app: StreamlitRunner, mode):
    """A user looking back in history keeps seeing the same stretch of time."""
    chart, errors = open_chart(page, f"{streamlit_app.server_url}/?mode={mode}")
    chart.evaluate(f"el => ({CHART})(el).timeScale().setVisibleLogicalRange({{from: 30, to: 60}})")
    before = view(chart)
    wait_runs(page, 6)  # three new bars, revisions in between
    after = view(chart)
    assert after["last"] > before["last"], "no new bars arrived"
    assert (after["from"], after["to"]) == (before["from"], before["to"]), (before, after)
    assert not errors, errors


@pytest.mark.parametrize("mode", ["append", "rolling"])
def test_following_view_keeps_following(page: Page, streamlit_app: StreamlitRunner, mode):
    """A user watching the newest bar keeps following it at the same zoom."""
    chart, errors = open_chart(page, f"{streamlit_app.server_url}/?mode={mode}")
    chart.evaluate(f"el => ({CHART})(el).timeScale().setVisibleLogicalRange({{from: 70, to: 99}})")
    chart.evaluate(f"el => ({CHART})(el).timeScale().scrollToRealTime()")
    before = view(chart)
    wait_runs(page, 6)
    after = view(chart)
    assert after["last"] > before["last"], "no new bars arrived"
    assert after["to"] >= after["last"], f"the newest bar is out of view: {after}"
    assert abs(after["width"] - before["width"]) < 1.5, (before, after)
    if mode == "rolling":
        assert after["bars"] == before["bars"] == 100
    assert not errors, errors
