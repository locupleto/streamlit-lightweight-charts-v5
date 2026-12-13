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
                 spacing: ts.options().barSpacing, plotWidth: ts.width(),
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


def assert_same_zoom(before: dict, after: dict) -> None:
    """The same pixels per bar. The width in bars must match too unless the
    plot area changed width (the price axis labels can change width)."""
    assert abs(after["spacing"] - before["spacing"]) < 1e-6, (before, after)
    if before["plotWidth"] == after["plotWidth"]:
        assert abs(after["width"] - before["width"]) < 1e-6, (before, after)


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
    assert_same_zoom(before, after)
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
    assert_same_zoom(before, after)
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
    assert_same_zoom(before, after)
    assert not errors, errors


@pytest.mark.parametrize("back", [pytest.param(5.5, id="following"),
                                  pytest.param(-39.25, id="looking-back")])
def test_refreshes_leave_the_view_alone(page: Page, streamlit_app: StreamlitRunner, back):
    """Revised and appended bars the chart already handles must not touch the
    view: a request would interrupt a drag or a scroll animation."""
    chart, errors = open_chart(page, f"{streamlit_app.server_url}/?mode=append")
    set_view(chart, back=back, width=30.5)
    chart.evaluate(f"""el => {{
        const ts = ({CHART})(el).timeScale()
        window.__rangeRequests = 0
        for (const name of ["setVisibleLogicalRange", "setVisibleRange",
                            "scrollToPosition", "applyOptions"]) {{
            const original = ts[name].bind(ts)
            ts[name] = (...args) => {{ window.__rangeRequests++; return original(...args) }}
        }}
    }}""")
    wait_runs(page, 6)
    assert chart.evaluate("() => window.__rangeRequests") == 0
    assert not errors, errors


def wait_until_run(page: Page, run: int, timeout_s: float = 20) -> None:
    for _ in range(int(timeout_s * 5)):
        if run_count(page) >= run:
            return
        page.wait_for_timeout(200)
    raise AssertionError(f"the app did not reach run {run}")


def test_trimmed_history_keeps_the_view(page: Page, streamlit_app: StreamlitRunner):
    """Removing the latest bars must not move a view of bars that remain."""
    chart, errors = open_chart(page, f"{streamlit_app.server_url}/?mode=trim")
    assert run_count(page) < 8, "the app ran too far before the test started"
    before = set_view(chart, back=-30.25, width=30.5)
    wait_until_run(page, 12)
    after = view(chart)
    assert after["bars"] == 90, after
    assert (after["from"], after["to"]) == (before["from"], before["to"]), (before, after)
    assert_same_zoom(before, after)
    assert not errors, errors


def test_first_real_bars_get_the_initial_view(page: Page, streamlit_app: StreamlitRunner):
    """Whitespace-only data is no view to keep: when real bars arrive they get
    the initial view (the latest zoom_level bars)."""
    chart, errors = open_chart(page, f"{streamlit_app.server_url}/?mode=blank")
    assert run_count(page) < 8, "the app ran too far before the test started"
    # Somewhere else entirely (there is no last bar to measure from yet)
    chart.evaluate(f"el => ({CHART})(el).timeScale().setVisibleLogicalRange({{from: 10, to: 30}})")
    page.wait_for_timeout(300)
    wait_until_run(page, 12)
    after = view(chart)
    assert after["lto"] >= after["lastIndex"], f"the newest bar is out of view: {after}"
    assert 45 <= after["width"] <= 55, after  # zoom_level=50
    assert not errors, errors
