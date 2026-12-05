"""Browser regression tests for GitHub issue #29 (see issue29_app.py)."""
from pathlib import Path

import pytest
from e2e_utils import StreamlitRunner
from playwright.sync_api import FrameLocator, Page, expect

APP = Path(__file__).parent.absolute() / "issue29_app.py"
IFRAMES = 'iframe[title*="lightweight_charts_v5"]'
N_COMPONENTS = 8


@pytest.fixture(autouse=True, scope="module")
def streamlit_app():
    with StreamlitRunner(APP) as runner:
        yield runner


@pytest.fixture
def console_errors(page: Page):
    """Collect console errors and uncaught exceptions from every frame."""
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    return errors


@pytest.fixture
def app_page(page: Page, streamlit_app: StreamlitRunner, console_errors):
    page.set_viewport_size({"width": 1200, "height": 900})
    page.goto(streamlit_app.server_url)
    expect(page.locator(IFRAMES)).to_have_count(N_COMPONENTS, timeout=30_000)
    return page


def frame(page: Page, index: int) -> FrameLocator:
    return page.frame_locator(IFRAMES).nth(index)


def wait_for_chart(page: Page, index: int):
    canvases = frame(page, index).locator("canvas")
    expect(canvases.first).to_be_visible(timeout=30_000)
    return canvases


def container_height(page: Page, index: int) -> float:
    """Height of the component's chart container div, as the frontend sized it.

    The iframe itself is not a usable measure: Streamlit sizes it from the
    `height` kwarg whatever the frontend renders.
    """
    container = frame(page, index).locator("#root > div").first
    expect(container).to_be_attached(timeout=30_000)
    return container.evaluate("el => el.getBoundingClientRect().height")


@pytest.mark.parametrize(
    "index, expected_height",
    [(0, 300), (1, 300), (6, 400)],
    ids=["data-ohlc", "data-line", "reporter-repro"],
)
def test_data_mode_renders(app_page: Page, index: int, expected_height: int):
    """Bug 2: the documented single-pane data= parameter draws a chart.

    The pane is `height` px tall (default 400 for the reporter's call).
    """
    wait_for_chart(app_page, index)
    assert container_height(app_page, index) == expected_height


def test_no_render_crash(app_page: Page, console_errors: list[str]):
    """Bug 1: no component throws while rendering, including empty configs."""
    for i in (0, 1, 2, 3, 5, 6, 7):
        wait_for_chart(app_page, i)
    # The empty component draws no canvas; wait until it has mounted
    container_height(app_page, 4)
    app_page.wait_for_timeout(1000)
    crashes = [e for e in console_errors
               if "TypeError" in e or "reduce" in e or "NaN" in e]
    assert not crashes, crashes


def test_empty_charts_renders_nothing(app_page: Page):
    """Bug 1: charts=[] mounts a zero-height container instead of crashing."""
    assert container_height(app_page, 4) == 0
    assert frame(app_page, 4).locator("canvas").count() == 0


def test_pane_without_height_falls_back_to_height_arg(app_page: Page):
    """A pane missing 'height' is sized by the `height` kwarg, not NaN px."""
    wait_for_chart(app_page, 5)
    assert container_height(app_page, 5) == 250


def _canvas_bitmaps(page: Page, index: int) -> list[str]:
    """PNG data URLs of every canvas lightweight-charts drew in a component.

    Read from inside the iframe with toDataURL() rather than taken as page
    screenshots: two identical iframes at different fractional page offsets
    rasterize differently in a screenshot, while their canvas bitmaps don't.
    """
    return frame(page, index).locator("canvas").evaluate_all(
        "cs => cs.map(c => c.toDataURL('image/png'))"
    )


def test_configure_time_scale_takes_effect(app_page: Page):
    """Bug 3: configure_time_scale=True must change the rendered chart.

    Components 2, 3 and 7 show identical one-minute bars; only 3 sets
    configure_time_scale. When the flag reaches the frontend it enables
    timeVisible (clock times on the axis) and rightOffset. Before the fix the
    flag was dropped and 2 and 3 drew bit-identical canvases.

    Component 7 is a control with the same config as 2: its bitmaps must
    match 2 exactly, which shows that renders are deterministic and that a
    difference between 2 and 3 is caused by the flag, not by timing.
    """
    for i in (2, 3, 7):
        wait_for_chart(app_page, i)
    app_page.wait_for_timeout(1000)  # let all three finish their first paint
    off = _canvas_bitmaps(app_page, 2)
    on = _canvas_bitmaps(app_page, 3)
    control = _canvas_bitmaps(app_page, 7)
    assert len(off) == len(on) == len(control) > 0
    assert off == control, "identical configs rendered differently"
    assert off != on, "configure_time_scale=True rendered the same chart as False"
