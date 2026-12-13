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
    """The visible range, and where the main series' last bar sits in it."""
    # The chart applies view changes on its next animation frame: wait two
    return chart.evaluate(f"""async el => {{
        const frame = () => new Promise(r => requestAnimationFrame(r))
        await frame(); await frame()
        const c = ({CHART})(el)
        const ts = c.timeScale()
        const r = ts.getVisibleRange()
        const l = ts.getVisibleLogicalRange()
        const d = c.panes()[0].getSeries()[0].data()
        const last = d[d.length - 1].time
        return {{from: r.from, to: r.to, lfrom: l.from, lto: l.to, width: l.to - l.from,
                 last, lastIndex: ts.timeToIndex(last, true), bars: d.length}}
    }}""")


def set_view(chart, back: float, width: float) -> dict:
    """Show `width` bars ending `back` bars after the main series' last bar
    (negative: before it), wait until the chart has applied it, return it."""
    chart.evaluate(f"""el => {{
        const ts = ({CHART})(el).timeScale()
        const d = ({CHART})(el).panes()[0].getSeries()[0].data()
        const to = ts.timeToIndex(d[d.length - 1].time, true) + {back}
        ts.setVisibleLogicalRange({{from: to - {width}, to}})
    }}""")
    for _ in range(50):
        v = view(chart)
        if abs(v["width"] - width) < 1e-6 and abs(v["lto"] - v["lastIndex"] - back) < 1e-6:
            return v
        chart.page.wait_for_timeout(100)
    raise AssertionError(f"the chart did not apply the view: {v}")


def test_refresh_keeps_the_chart_instance(page: Page, streamlit_app: StreamlitRunner):
    """Several data refreshes must not rebuild the chart (which resets zoom)."""
    chart, errors = open_chart(page, streamlit_app.server_url)
    chart.evaluate("el => el.setAttribute('data-probe', '1')")
    wait_runs(page, 4)
    assert chart.evaluate("el => el.getAttribute('data-probe')") == "1", (
        "the chart was rebuilt on a data refresh"
    )
    assert not errors, errors


MODES = ["append", "rolling"]
FUTURE = [pytest.param("0", id="plain"), pytest.param("1", id="future-slots")]


@pytest.mark.parametrize("future", FUTURE)
@pytest.mark.parametrize("mode", MODES)
def test_history_view_survives_refreshes(page: Page, streamlit_app: StreamlitRunner,
                                         mode, future):
    """A user looking back in history keeps the same bars at the same zoom."""
    chart, errors = open_chart(page, f"{streamlit_app.server_url}/?mode={mode}&future={future}")
    before = set_view(chart, back=-39.25, width=30.5)
    wait_runs(page, 6)  # three new bars, revisions in between
    after = view(chart)
    assert after["last"] > before["last"], "no new bars arrived"
    assert (after["from"], after["to"]) == (before["from"], before["to"]), (before, after)
    assert abs(after["width"] - before["width"]) < 1e-6, (before, after)
    assert not errors, errors


@pytest.mark.parametrize("future", FUTURE)
@pytest.mark.parametrize("mode", MODES)
def test_following_view_keeps_following(page: Page, streamlit_app: StreamlitRunner,
                                        mode, future):
    """A user watching the newest bar keeps following it at the same zoom and
    offset, also when another series reaches further right (future slots)."""
    chart, errors = open_chart(page, f"{streamlit_app.server_url}/?mode={mode}&future={future}")
    before = set_view(chart, back=5.5, width=34.5)
    wait_runs(page, 6)
    after = view(chart)
    assert after["last"] > before["last"], "no new bars arrived"
    assert abs((after["lto"] - after["lastIndex"]) - 5.5) < 1e-6, (before, after)
    assert abs(after["width"] - before["width"]) < 1e-6, (before, after)
    if mode == "rolling":
        assert after["bars"] == before["bars"] == 100
    assert not errors, errors


@pytest.mark.parametrize("mode", MODES)
def test_no_following_when_shifting_is_off(page: Page, streamlit_app: StreamlitRunner, mode):
    """With shiftVisibleRangeOnNewBar off the view stays on the same bars."""
    chart, errors = open_chart(page, f"{streamlit_app.server_url}/?mode={mode}")
    chart.evaluate(f"el => ({CHART})(el).timeScale().applyOptions("
                   "{shiftVisibleRangeOnNewBar: false})")
    before = set_view(chart, back=2.5, width=30.5)
    wait_runs(page, 6)
    after = view(chart)
    assert after["last"] > before["last"], "no new bars arrived"
    # New bars fill the empty space right of the last bar; nothing scrolls
    assert after["from"] == before["from"], (before, after)
    assert abs(after["width"] - before["width"]) < 1e-6, (before, after)
    assert not errors, errors
