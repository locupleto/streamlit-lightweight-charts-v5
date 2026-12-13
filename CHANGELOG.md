# Changelog

## Unreleased

### Changed
- Demos: Yahoo Finance downloads are cached for an hour and shared by all
  sessions, and a failed download says that Yahoo may be refusing requests
  and suggests the SIMULATED symbol. `demo/requirements.txt` lets
  `chart_demo.py` be hosted, e.g. on Streamlit Community Cloud
- The demo runs online at https://app-lightweight-charts-v5.streamlit.app/,
  linked from the README

## 0.3.0 (2026-12-13)

### Added
- Live data: with a stable `key`, the component updates the existing chart
  in place when only data changes, instead of rebuilding it on every rerun,
  so the user's zoom and scroll position survive refreshes (e.g. from
  `st.fragment(run_every=...)`). Appended bars and a revised last bar use
  lightweight-charts' `update()`; other changes replace that series' data.
  Markers, rectangles, Ichimoku clouds and pane titles update in place.
  Layout changes (panes, series types, options, theme) still rebuild
- The view follows the main series' newest bar while it is in view and
  `shiftVisibleRangeOnNewBar` is on (the default), also when another series
  extends further right; otherwise the same bars stay in view at the same
  zoom. Data covering a different time span (e.g. another symbol) gets the
  initial `zoom_level` view; data overlapping the old, such as a longer
  history of the same series, keeps the view unless the `key` changes.
  Refreshes that move nothing leave the view alone, so they don't interrupt
  a drag or a scroll
- Chart configs with `yieldCurve` options are drawn with lightweight-charts'
  yield curve chart: maturities in months on a numeric axis labelled
  1M ... 30Y, spaced by maturity. Before, they were drawn on a time axis
  (labels "1970, 1, 1 ...", every maturity one bar apart)
- SIMULATED symbol in `chart_demo.py`: the StockChart, Volume Profile and
  Ichimoku demos run live on simulated 1-minute bars refreshed every second,
  with all their indicators, markers and rectangles
- Wikipedia attention demo: daily Wikipedia pageviews as an indicator pane
  under the price chart, from the free Wikimedia API (#33)
- The demo indicators accept intraday data (UNIX-second times)

### Notes
- Without a `key`, Streamlit still creates a new chart when the arguments
  change, as before; pass a stable `key` to get in-place updates
- With a `key` and `take_screenshot=True` held on, a data change takes a new
  screenshot, as the rebuild did before
- A refresh that replaces a series' data (e.g. a rolling window dropping its
  oldest bar) sets the view and so stops a scroll animation in progress;
  appended and revised bars do not

### Changed
- Demos: two entry points, `minimal_demo.py` and `chart_demo.py`. The
  Symbol box of the StockChart, Volume Profile and Ichimoku demos is now a
  dropdown of presets, SIMULATED and Other… (any Yahoo ticker). The
  standalone `volume_profile_demo.py`, `ichimoku_demo.py` and
  `wikipedia_attention_demo.py` apps are now modules used by `chart_demo.py`,
  and `test_component.py` is removed
- StockChart demo: the Buy/Sell markers come from a simple MACD strategy,
  buying where the MACD line crosses above its signal line and selling
  where it crosses below, instead of two fixed bars. With live data the
  forming bar gets no signal until it closes, so markers never move
- Demo MACD pane: the MACD and signal lines are drawn over the histogram
- Yield curve demo: the padding grid now starts at 0 months, so maturities
  from 1Y up are spaced in proportion; the curves are labelled
- Pushing a release tag now also creates the GitHub Release, with the
  version's CHANGELOG section as its notes; the release fails before
  publishing to PyPI if that section is missing

### Fixed
- README Quick Start and demo/minimal_demo.py crashed with current
  yfinance (`float() argument must be ... not 'Series'`): `yf.download()`
  now returns per-ticker column pairs, so they pass
  `multi_level_index=False`
- The demos drop days for which Yahoo returns no prices (e.g. GOOGL on
  2026-09-04): a NaN in the chart data is not valid JSON and stopped the
  whole chart from loading in the multi-chart demo, or for such a symbol

## 0.2.1 (2026-12-05)

### Fixed
- The documented single-pane `data=` parameter never drew anything: the
  frontend only reads `charts`, so the component crashed with
  `TypeError: Cannot read properties of undefined (reading 'reduce')`.
  `data=` records are now wrapped into a one-pane `charts` config in
  Python (candlesticks for open/high/low/close records, a line otherwise),
  and `fonts` is no longer dropped in that mode (#29)
- `configure_time_scale=True` had no effect: Python sent
  `configure_time_scale` while the frontend read `configureTimeScale`.
  The frontend now reads the snake_case name like every other argument.
  **Apps that already pass `configure_time_scale=True` will look different
  after upgrading**: the option now applies rightOffset, barSpacing,
  fixLeftEdge and timeVisible as documented (#29)
- The frontend no longer throws during render on a missing or malformed
  `charts` config; panes without a valid `height` fall back to the
  `height` argument instead of producing NaN sizes (#29)

### Changed
- The Python wrapper now validates its input with readable errors instead
  of rendering a component error or a blank chart: `TypeError` when neither
  `charts` nor `data` is given, when `charts` is not a list (e.g. a single
  pane dict), or when `data` is not a list of dicts (a DataFrame gets a
  `df.to_dict("records")` hint); `ValueError` when `data` records have
  neither lowercase open/high/low/close nor value keys

## 0.2.0 (2026-07-09)

### Security
- Migrated the frontend build from the abandoned Create React App
  (react-scripts) to Vite; npm audit findings went from 47 (21 high,
  1 critical, all in the frozen CRA toolchain) to 0
- Added CI gate failing on high/critical npm audit findings, plus weekly
  Dependabot updates for npm, pip, and GitHub Actions

### Changed
- Upgraded React 16.13 to 18.3 (createRoot, automatic JSX runtime) and
  TypeScript to 5.x; upgraded lightweight-charts to 5.2.0, Vite to 8.x
- Loading the frontend from the dev server is now an explicit opt-in via
  the LWC_V5_DEV_SERVER environment variable; installed releases no longer
  probe localhost:3001 on import
- Build backend switched from setuptools + MANIFEST.in to hatchling; the
  version is single-sourced in pyproject.toml and __version__ is read from
  package metadata; the wheel now ships the LICENSE file
- requires-python raised to >=3.9 (3.7/3.8 are EOL)
- Releases publish via GitHub Actions and PyPI Trusted Publishing on
  version tags; frontend/build/ is no longer committed to git

### Added
- Cloud fill support: a series config can carry a `cloud` payload
  ({time, a, b} points plus colors) rendered by a new IchimokuCloud
  canvas primitive that fills between the two tracks, bull/bear colored
  with exact crossover seams - enables Ichimoku kumo and similar bands
- Ichimoku Kinko Hyo demo (demo/ichimoku_demo.py) and IchimokuIndicator
  overlay (demo/indicators.py) with forward-displaced Senkou spans and
  Chikou span
- CI workflow running frontend typecheck/build/audit, package build and
  twine check, and a Playwright e2e smoke test on every push and PR
- Deterministic e2e smoke test (e2e/smoke_app.py) replacing the leftover
  component-template test

## 0.1.8 (2025-12-27)

### Security
- Reduced npm security vulnerabilities from 15 to 9 through dependency updates
- Added SECURITY.md with vulnerability reporting guidelines and supported versions policy

### Fixed
- Fixed minimal_demo.py bug where `.iloc[0]` caused empty DataFrame errors when no data exists
- Corrected README.md code example to use `.iloc[0]` for proper single-row access instead of `[0]`
- Improved error handling in demo applications

### Changed
- Updated yfinance requirement to >=1.0 to avoid Yahoo Finance API rate limiting issues
- Upgraded lightweight-charts to version 5.1.0 (from 5.0.0)
- Synchronized version numbers across all project files (package.json, setup.py, __init__.py)

### Added
- Implemented setStretchFactor() API for advanced chart layout control
- Enhanced TestPyPI deployment workflow documentation in DEVELOP_AND_DEPLOY.txt

## 0.1.7 (2025-06-20)

### Security
- **CRITICAL**: Removed vulnerable "build" package containing js-yaml < 3.13.1 (code injection vulnerability)
- **HIGH**: Eliminated timespan package RegEx DoS vulnerability (no patch available)
- **CRITICAL**: Fixed uglify-js RegEx DoS vulnerability
- Resolved multiple dependency security issues without breaking functionality

### Changed
- Streamlined dependencies by removing unnecessary "build" package
- Component functionality fully preserved and tested with demo applications
- Updated all version numbers to maintain consistency across project files

## 0.1.6 (2025-04-12)

### Fixed
- Fixed window resize detection issue that was preventing charts from resizing properly
- Eliminated flickering during resize operations
- Improved resize handling with requestAnimationFrame for smoother performance
- Reduced MIN_RESIZE_INTERVAL from 1000ms to 500ms for more responsive resizing

### Changed
- Simplified ResizeObserver implementation for more reliable resize detection
- Improved debounce mechanism in handleResize function