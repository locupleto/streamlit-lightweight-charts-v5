/**
 * LightweightChartsComponent
 *
 * A React component that creates multi-pane financial charts using the
 * lightweight-charts library. This component handles multiple chart panes
 * with different types of financial data visualization including candlesticks,
 * histograms, lines, areas, and overlay indicators.
 *
 * KEY FEATURES:
 * 1. Supports Multiple panes in one chart with synchronized time scales
 * 2. Support for various chart types: Candlestick, Line, Area, Histogram
 * 3. Overlay indicator support (e.g., moving averages on price charts)
 * 4. Pane titles (top-left) with configurable font and size, Cross-hairs...
 * 5. Save chart image to file using takeScreenshot()
 *
 * NOTES ON KEY CHALLENGES & SOLUTIONS:
 *
 * 1. Pane Height Initialization:
 * Uses the setStretchFactor() API (introduced in v5.0.8) to set relative
 * pane heights. This eliminates the need for the previous elaborate workaround
 * that involved async delays and bottom-to-top sequential height setting.
 * The new approach is synchronous, faster, and more reliable.
 *
 * 2. Window Resize Race Condition:
 * Aggressive window resizing could trigger "Object is disposed" errors
 * during chart's internal paint cycle. Solution for this involves:
 * - Debouncing resize events with 800ms delay
 * - Tracking chart disposal state with refs
 * - Making chart invisible before disposal to prevent paint operations
 * - Disabling user interactions during cleanup
 * This fix preserves critical timing-dependent features like pane heights,
 * theme handling, and screenshot functionality.
 */

import React, { useEffect, useRef, useState } from "react"
import {
  Streamlit,
  withStreamlitConnection,
  ComponentProps,
} from "streamlit-component-lib"
import {
  createChart,
  createYieldCurveChart,
  CandlestickSeries,
  HistogramSeries,
  LineSeries,
  AreaSeries,
  BarSeries,
  ISeriesApi,
  createTextWatermark,
  createSeriesMarkers,
  IChartApi,
  ISeriesMarkersPluginApi,
  ISeriesPrimitive,
  ITextWatermarkPluginApi,
  TextWatermarkOptions,
  DeepPartial,
  Time,
} from "lightweight-charts"

import {
  dataKey,
  layoutKey,
  overlayKey,
  planDataChange,
  timeKey as timeKeyOf,
  timesOverlap,
} from "./dataUpdates"

import { StaticRectangle } from "./plugins/StaticRectanglePlugin"
import {
  IchimokuCloud,
  IchimokuCloudOptions,
} from "./plugins/IchimokuCloudPlugin"

/**
 * Defines the configuration for a single marker within a series.
 * Markers can be used to e.g. show Buy and Sell points in a chart
 */
interface SeriesMarker {
  time: string
  position: "aboveBar" | "belowBar" | "inBar"
  color: string
  shape: "circle" | "square" | "arrowUp" | "arrowDown"
  text: string
}

/**
 * Defines the configuration for a single series within a pane
 * Supports all major chart types and includes overlay configuration
 */
interface SeriesConfig {
  type: "Candlestick" | "Histogram" | "Line" | "Area" | "Bar"
  // Series data and options arrive as untyped JSON from the Python side
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  data: any[] // The series data points
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  options?: any // Series-specific options including overlay settings
  priceScale?: {
    // Price scale configuration
    scaleMargins?: {
      top: number
      bottom: number
    }
    independent?: boolean // Whether this series uses its own price scale
    alignLabels?: boolean
    visualHeightFraction?: number // Height as fraction of chart (e.g., 0.1 for 10%)
  }
  markers?: SeriesMarker[]
  label?: string // Series label (especially useful for overlays)
  rectangles?: RectangleData[] // Add this line for rectangles
  cloud?: CloudData // Ichimoku-style fill between two lines (kumo)
}

/**
 * Fill between two value tracks (a and b) sharing this series' price scale,
 * e.g. an Ichimoku kumo between Senkou Span A and B. Drawn by the
 * IchimokuCloud primitive: bull-colored where a >= b, bear-colored below.
 */
interface CloudData {
  points: { time: string; a: number; b: number }[]
  bullColor?: string
  bearColor?: string
  bullLineColor?: string
  bearLineColor?: string
  lineWidth?: number
}

/**
 * Defines the configuration for a single chart pane
 * Can contain multiple series (main series + overlays)
 */
interface ChartConfig {
  chart?: {
    layout?: {
      background?: {
        color: string
      }
      textColor?: string
      fontFamily?: string
      fontSize?: number
      panes?: {
        separatorColor?: string
        separatorHoverColor?: string
        enableResize?: boolean
      }
    }
    grid?: {
      vertLines?: {
        color: string
      }
      horzLines?: {
        color: string
      }
    }
    timeScale?: {
      visible?: boolean
    }
    titleOptions?: {
      fontSize?: number
      fontFamily?: string
      fontStyle?: string
    }
    yieldCurve?: {
      baseResolution?: number
      minimumTimeRange?: number
      startTimeRange?: number
    }
    priceScaleBorderColor?: string
    priceScaleTextColor?: string
    timeScaleBorderColor?: string
  }
  series: SeriesConfig[] // Array of series (including overlays) to display in this pane
  height: number // Desired height of the pane in pixels
  title?: string // title property for pane watermark display
}

interface RectangleData {
  startTime: string
  startPrice: number
  endTime: string
  endPrice: number
  fillColor: string
  borderColor?: string
  borderWidth?: number
  opacity?: number
  zOrder?: "top" | "bottom" // Add z-order parameter
}

/**
 * Calculate the maximum value in a dataset
 */
function calculateMaxValue(data: { value?: number }[]): number {
  if (!data || data.length === 0) return 0

  const values = data
    .map(d => d.value)
    .filter((v): v is number => v != null && !isNaN(v) && isFinite(v))

  if (values.length === 0) return 0
  return Math.max(...values)
}

/**
 * Scale an overlay's price scale so it fills only `visualHeightFraction` of
 * its pane (e.g. volume under the candles). Depends on the data, so it is
 * re-applied after every data update.
 */
function applyVisualHeightFraction(chart: IChartApi, s: SeriesConfig): void {
  if (!s.priceScale?.visualHeightFraction || !s.data || !s.options?.priceScaleId) return
  const maxValue = calculateMaxValue(s.data)
  if (maxValue > 0) {
    // Padded range, e.g. 10x the max for 10% of the pane's height
    chart.priceScale(s.options.priceScaleId).setVisibleRange({
      from: 0,
      to: maxValue / s.priceScale.visualHeightFraction,
    })
  }
}

/**
 * Watermark options for a pane title.
 *
 * Note that a somewhat hacky approach has been taken to introduce small
 * horizontal and vertical margins since the API lacks suitable support for
 * that. Vertical spacing can be controlled by setting the line height of
 * an empty text line. The Horisontal spacing is fixed to one space char.
 */
function titleWatermarkOptions(
  charts: ChartConfig[],
  index: number
): DeepPartial<TextWatermarkOptions> {
  const textColor = charts[0].chart?.layout?.textColor || "rgba(0, 0, 0, 1)"
  const titleOptions = charts[index].chart?.titleOptions || {
    fontSize: 18,
    fontFamily: "Arial",
    fontStyle: "bold",
  }
  return {
    horzAlign: "left",
    vertAlign: "top",
    lines: [
      {
        text: " ",
        lineHeight: 8.0,
      },
      {
        text: "  " + (charts[index].title || ""),
        color: textColor,
        fontSize: titleOptions.fontSize,
        fontFamily: titleOptions.fontFamily,
        fontStyle: titleOptions.fontStyle,
        lineHeight: 1.5,
      },
    ],
  }
}

type AnySeries = ISeriesApi<"Candlestick" | "Histogram" | "Line" | "Area" | "Bar">

/** What is drawn on top of one series, so it can be swapped in place */
interface SeriesOverlays {
  key: string
  markers: ISeriesMarkersPluginApi<Time> | null
  primitives: ISeriesPrimitive<Time>[]
}

/**
 * Draw a series' markers, rectangles and cloud fill. An existing markers
 * plugin is reused (setMarkers) rather than stacked; rectangles and clouds
 * are primitives the caller detaches before drawing new ones.
 */
function attachOverlays(
  chart: IChartApi,
  series: AnySeries,
  s: SeriesConfig,
  markers: ISeriesMarkersPluginApi<Time> | null = null
): SeriesOverlays {
  const primitives: ISeriesPrimitive<Time>[] = []
  const markerList = s.markers ?? []

  if (markers) {
    markers.setMarkers(markerList)
  } else if (markerList.length > 0) {
    markers = createSeriesMarkers(series, markerList)
  }

  for (const rect of s.rectangles ?? []) {
    primitives.push(
      new StaticRectangle(chart, series, {
        startTime: rect.startTime,
        startPrice: rect.startPrice,
        endTime: rect.endTime,
        endPrice: rect.endPrice,
        fillColor: rect.fillColor,
        borderColor: rect.borderColor || "#000000",
        borderWidth: rect.borderWidth || 2,
        opacity: rect.opacity || 0.7,
        zOrder: rect.zOrder || "bottom",
      })
    )
  }

  // Fill between two value tracks, e.g. an Ichimoku kumo, regime-colored
  if (s.cloud?.points && s.cloud.points.length > 1) {
    const cloudOptions: IchimokuCloudOptions = {
      points: s.cloud.points as IchimokuCloudOptions["points"],
      bullColor: s.cloud.bullColor || "rgba(40, 200, 40, 0.15)",
      bearColor: s.cloud.bearColor || "rgba(255, 40, 40, 0.15)",
      bullLineColor: s.cloud.bullLineColor || "rgba(40, 200, 40, 0.45)",
      bearLineColor: s.cloud.bearLineColor || "rgba(255, 40, 40, 0.45)",
      lineWidth: s.cloud.lineWidth || 1,
    }
    primitives.push(new IchimokuCloud(chart, series, cloudOptions))
  }

  return { key: overlayKey(s), markers, primitives }
}

/**
 * Show the last `zoomLevel` bars of the main series (or everything if there
 * are fewer), extended to the latest time of any series in the first pane so
 * overlays such as the volume profile reference stay in view.
 */
function applyInitialView(chart: IChartApi, charts: ChartConfig[], zoomLevel: number): void {
  const mainSeriesData = charts[0]?.series[0]?.data
  // A yield curve is shown whole; zoom_level counts bars of a time series
  if (!mainSeriesData?.length || isYieldCurve(charts)) {
    // Nothing to count bars from: show whatever the other series hold
    chart.timeScale().fitContent()
    return
  }
  let latestTime = mainSeriesData[mainSeriesData.length - 1].time
  for (const s of charts[0].series) {
    if (s.data?.length) {
      const last = s.data[s.data.length - 1].time
      if (last > latestTime) latestTime = last
    }
  }
  if (mainSeriesData.length >= zoomLevel) {
    chart.timeScale().setVisibleRange({
      from: mainSeriesData[mainSeriesData.length - zoomLevel].time,
      to: latestTime,
    })
  } else {
    chart.timeScale().fitContent()
  }
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Point = any

/** A point with a value, as opposed to a whitespace point (time only) */
function isFilled(p: Point): boolean {
  return p != null && (typeof p.value === "number" || typeof p.close === "number")
}

/** The first and last points with values, or [] if there are none */
function filledEnds(data: Point[]): Point[] {
  const first = data.find(isFilled)
  if (first === undefined) return []
  for (let i = data.length - 1; ; i--) if (isFilled(data[i])) return [first, data[i]]
}

/**
 * The view before a data change. Logical ranges are kept as they are
 * (fractional, not snapped to bar times) so restoring them never changes
 * the zoom. Two anchors: the main series' last bar (to follow it) and its
 * first bar inside the view (to keep the same bars in view).
 */
interface SavedView {
  logical: { from: number; to: number }
  spacing: number // pixels per bar: the zoom
  lastIndex: number
  lastTime: Time
  anchorIndex: number | null
  anchorTime: Time | null
}

const sameRange = (a: { from: number; to: number }, b: { from: number; to: number }) =>
  Math.abs(a.from - b.from) < 1e-6 && Math.abs(a.to - b.to) < 1e-6

/** The main series' first filled bar whose logical index is at least `from` */
function firstBarFrom(chart: IChartApi, data: Point[], from: number): Point | null {
  const timeScale = chart.timeScale()
  let lo = 0
  let hi = data.length
  while (lo < hi) {
    const mid = (lo + hi) >> 1
    const index = timeScale.timeToIndex(data[mid].time, true)
    if (index != null && index >= from) hi = mid
    else lo = mid + 1
  }
  for (let i = lo; i < data.length; i++) if (isFilled(data[i])) return data[i]
  return null
}

function saveView(chart: IChartApi, mainData: Point[]): SavedView | null {
  const timeScale = chart.timeScale()
  const logical = timeScale.getVisibleLogicalRange()
  const [, last] = filledEnds(mainData)
  if (!logical || last === undefined) return null
  const lastIndex = timeScale.timeToIndex(last.time, true)
  if (lastIndex == null) return null
  const range = { from: logical.from, to: logical.to }
  return saveViewAt(chart, mainData, range, timeScale.options().barSpacing, lastIndex, last.time)
}

/**
 * One view policy for every data change, in the main series or any other
 * (appended bars, a rolling window, a longer or corrected history):
 *
 * - Following: the main series' newest bar was in view and the chart's
 *   shiftVisibleRangeOnNewBar option is on, so the view keeps following the
 *   newest bar at the same zoom width and the same offset from it, even when
 *   other series (future slots of a reference series) extend further right.
 * - Otherwise the same bars stay in view at the same zoom, anchored on the
 *   first bar that was in view (or, if that bar is gone, the last bar).
 *
 * The range is only requested when it differs from what the chart shows (or
 * will show), so a refresh that moves nothing (a revised forming candle, new
 * bars the chart already followed) never interrupts a drag or a scroll
 * animation. Returns the view the chart will show once the request applies.
 */
function restoreView(
  chart: IChartApi,
  saved: SavedView,
  mainData: Point[],
  shown: { from: number; to: number } | null
): SavedView | null {
  const timeScale = chart.timeScale()
  const { logical, lastIndex, lastTime, anchorIndex, anchorTime } = saved
  const [, newLast] = filledEnds(mainData)
  if (newLast === undefined) return null
  const newLastIndex = timeScale.timeToIndex(newLast.time, true)
  if (newLastIndex == null) return null
  const following =
    timeScale.options().shiftVisibleRangeOnNewBar && lastIndex <= logical.to + 0.5

  let shift: number | null = null
  if (following) {
    shift = newLastIndex - lastIndex
  } else {
    // The anchor bar must still be in the main series, not just on the scale
    const keep =
      anchorTime != null && mainData.some((p) => isFilled(p) && timeKeyOf(p.time) === timeKeyOf(anchorTime))
    const index = keep ? timeScale.timeToIndex(anchorTime as Time, true) : null
    if (index != null && anchorIndex != null) shift = index - anchorIndex
    else {
      const lastNow = timeScale.timeToIndex(lastTime, true)
      if (lastNow != null) shift = lastNow - lastIndex
    }
  }
  if (shift == null) return null
  // Keep the zoom as pixels per bar, as lightweight-charts does on a resize:
  // the plot area can change width with the price axis labels. The chart
  // shows width / barSpacing - 1 bars (see its _updateVisibleRange)
  const plotWidth = timeScale.width()
  const bars =
    plotWidth > 0 && saved.spacing > 0
      ? plotWidth / saved.spacing - 1
      : logical.to - logical.from
  const to = logical.to + shift
  const target = { from: to - bars, to }
  const next = saveViewAt(chart, mainData, target, saved.spacing, newLastIndex, newLast.time)
  if (shown && sameRange(shown, target)) return null
  try {
    // Set the zoom and the right edge rather than a range: the chart turns a
    // range into a bar spacing when it next paints, with the plot width it
    // has then, which may differ by a few pixels if the price axis labels
    // changed width. Spacing and right offset are independent of that.
    // The right offset counts bars from the time scale's last point.
    const current = timeScale.getVisibleLogicalRange()
    if (current && saved.spacing > 0) {
      const baseIndex = current.to - timeScale.scrollPosition()
      if (Math.abs(timeScale.options().barSpacing - saved.spacing) > 1e-9) {
        timeScale.applyOptions({ barSpacing: saved.spacing })
      }
      timeScale.scrollToPosition(to - baseIndex, false)
    } else {
      timeScale.setVisibleLogicalRange(target)
    }
  } catch (e) {
    console.warn("lightweight-charts-v5: could not restore the view", e)
    return null
  }
  return next
}

/** The SavedView for a range the chart has been asked to show */
function saveViewAt(
  chart: IChartApi,
  mainData: Point[],
  logical: { from: number; to: number },
  spacing: number,
  lastIndex: number,
  lastTime: Time
): SavedView {
  const timeScale = chart.timeScale()
  const anchor = firstBarFrom(chart, mainData, Math.ceil(logical.from))
  const anchorIndex = anchor ? timeScale.timeToIndex(anchor.time, true) : null
  const inView = anchor != null && anchorIndex != null && anchorIndex <= logical.to
  return {
    logical,
    spacing,
    lastIndex,
    lastTime,
    anchorIndex: inView ? anchorIndex : null,
    anchorTime: inView ? anchor.time : null,
  }
}

/**
 * A chart config with `yieldCurve` options is drawn by lightweight-charts'
 * yield curve chart: times are maturities in months on a numeric axis, with
 * points spaced by maturity and labels such as 1Y and 10Y.
 */
function isYieldCurve(charts: ChartConfig[]): boolean {
  return charts[0]?.chart?.yieldCurve != null
}

/** Pane height used when neither the pane nor the `height` arg gives one */
const DEFAULT_PANE_HEIGHT = 400

function isNonNegativeNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value) && value >= 0
}

/**
 * Normalize the `charts` argument so that rendering cannot throw or size
 * anything as NaN.
 *
 * The args arrive as untyped JSON from Python (which validates the common
 * mistakes with readable errors), so this guards the frontend's own
 * invariants: anything that is not an array becomes no panes, a pane without
 * a `series` array gets none, and a pane without a finite, non-negative
 * `height` falls back to the `height` arg. Container height and stretch
 * factors can then rely on finite numbers.
 */
function normalizeCharts(
  charts: unknown,
  fallbackHeight: unknown
): ChartConfig[] {
  if (!Array.isArray(charts)) return []
  const height =
    isNonNegativeNumber(fallbackHeight) && fallbackHeight > 0
      ? fallbackHeight
      : DEFAULT_PANE_HEIGHT
  return charts
    .filter(
      (pane): pane is ChartConfig => pane != null && typeof pane === "object"
    )
    .map((pane) => ({
      ...pane,
      series: Array.isArray(pane.series) ? pane.series : [],
      height: isNonNegativeNumber(pane.height) ? pane.height : height,
    }))
}

function totalPaneHeight(charts: ChartConfig[]): number {
  return charts.reduce((sum, pane) => sum + pane.height, 0)
}

/** A pane's share of the total height (equal shares if the total is 0) */
function stretchFactor(charts: ChartConfig[], index: number): number {
  const total = totalPaneHeight(charts)
  if (total > 0) return charts[index].height / total
  return 1 / charts.length
}

function LightweightChartsComponent({
  args,
  theme,
}: ComponentProps): React.ReactElement {
  const {
    take_screenshot,
    zoom_level = 200,
    fonts = [],
    // snake_case like every other arg: this is the kwarg name Python sends
    configure_time_scale: configureTimeScale = false,
  } = args
  const charts = normalizeCharts(args.charts, args.height)
  // Layout changes rebuild the chart; data and title changes update it in
  // place so the user's zoom and scroll survive refreshes (see dataUpdates.ts)
  const chartsLayoutKey = layoutKey(charts)
  const chartsDataKey = dataKey(charts)
  const chartContainerRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<IChartApi | null>(null)
  const seriesRef = useRef<AnySeries[][] | null>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const dataRef = useRef<any[][][]>([])
  const titlesRef = useRef<(string | undefined)[]>([])
  const watermarksRef = useRef<(ITextWatermarkPluginApi<Time> | null)[]>([])
  const overlaysRef = useRef<SeriesOverlays[][]>([])
  // lightweight-charts applies a new visible range on its next animation
  // frame; until then this holds the view requested, so a refresh arriving
  // within the same frame starts from it rather than from the stale range
  const pendingViewRef = useRef<SavedView | "initial" | null>(null)
  const setPendingView = (view: SavedView | "initial" | null) => {
    pendingViewRef.current = view
    if (view) {
      // Our frame callback runs after the chart's, which applies the view
      requestAnimationFrame(() => {
        if (pendingViewRef.current === view) pendingViewRef.current = null
      })
    }
  }
  const [hasSetInitialValue, setHasSetInitialValue] = useState(false)
  const [themeApplied, setThemeApplied] = useState(false)
  const resizeTimeoutRef = useRef<number | null>(null)
  const isDisposed = useRef(false)
  const [fontsLoaded, setFontsLoaded] = useState(false) // Add state to track font loading
  const isResizing = useRef(false)

  // Separate useEffect for font loading
  useEffect(() => {
    if (fonts && fonts.length > 0) {
      const loadFonts = async () => {
        try {
          // Create font URLs (converting spaces to +)
          const fontLinks: HTMLLinkElement[] = fonts.map((font: string) => {
            const fontLink: HTMLLinkElement = document.createElement("link")
            // Fix the URL construction - remove extra }
            const formattedFont = font.replace(/\s+/g, "+")
            fontLink.href = `https://fonts.googleapis.com/css2?family=${formattedFont}&display=swap`
            fontLink.rel = "stylesheet"
            return fontLink
          })

          // Add all font links to document head
          fontLinks.forEach((link: HTMLLinkElement) =>
            document.head.appendChild(link)
          )

          // Wait for all fonts to load
          await Promise.all(
            fonts.map((font: string) => document.fonts.load(`12px "${font}"`))
          )
          setFontsLoaded(true)
        } catch (error) {
          console.error("Error loading fonts:", error)
        }
      }

      loadFonts()
    }
  }, [fonts])

  useEffect(() => {
    if (!chartContainerRef.current || !charts.length) {
      console.warn("lightweight-charts-v5: no panes to draw (empty charts).")
      return
    }

    // Reset disposed flag on new effect
    isDisposed.current = false

    // Calculate total height for all panes
    const totalHeight = totalPaneHeight(charts)

    const containerWidth = chartContainerRef.current.clientWidth

    // Initialize the main chart container with base configuration
    const chartOptions = {
      width: containerWidth,
      height: totalHeight,
      layout: theme
        ? {
            background: { color: theme.backgroundColor },
            textColor: theme.textColor,
          }
        : {},
      grid: {},
      ...charts[0].chart,
    }
    // The yield curve chart has the same API with numeric times; the rest of
    // the component treats it as an ordinary chart
    const chart = isYieldCurve(charts)
      ? (createYieldCurveChart(
          chartContainerRef.current,
          chartOptions as Parameters<typeof createYieldCurveChart>[1]
        ) as unknown as IChartApi)
      : createChart(chartContainerRef.current, chartOptions)

    // Apply font settings after chart creation to match documentation approach
    if (charts[0].chart?.layout?.fontFamily) {
      chart.applyOptions({
        layout: {
          fontFamily: charts[0].chart.layout.fontFamily,
        },
      })
    }
    if (charts[0].chart?.layout?.fontSize) {
      chart.applyOptions({
        layout: {
          fontSize: charts[0].chart.layout.fontSize,
        },
      })
    }

    // Apply current theme color of scales to the chart
    const chartConfig = charts[0].chart || {}
    chart.priceScale("right").applyOptions({
      borderColor: chartConfig.priceScaleBorderColor || "#2B2B43",
      borderVisible: true,
      textColor: chartConfig.priceScaleTextColor,
    })

    chart.timeScale().applyOptions({
      borderColor: chartConfig.timeScaleBorderColor || "#2B2B43",
      borderVisible: true,
    })

    // Apply additional time scale configuration only if configureTimeScale is true
    if (configureTimeScale && !isYieldCurve(charts)) {
      chart.timeScale().applyOptions({
        rightOffset: 12,
        barSpacing: 6,
        fixLeftEdge: true,
        lockVisibleTimeRangeOnResize: true,
        rightBarStaysOnScroll: true,
        timeVisible: true,
      })
    }

    // Store chart instance in ref
    chartRef.current = chart
    pendingViewRef.current = null
    // Read-only handle for the e2e tests, which check that the view survives
    // refreshes; not part of the component's API
    Object.defineProperty(chartContainerRef.current, "__lwcChart", {
      value: chart,
      configurable: true,
    })

    /**
     * First Phase: Create all series including overlays
     * Each pane can have multiple series, where additional series after the first
     * are treated as overlays sharing the same price scale
     */
    const seriesInstances: AnySeries[][] = charts.map((paneConfig: ChartConfig, index: number) =>
      paneConfig.series.map((s: SeriesConfig) => {
        // Combine series options with price scale settings
        const seriesOptions = {
          ...s.options,
          ...(s.priceScale && { priceScale: s.priceScale }),
        }

        // Create the appropriate series type
        switch (s.type) {
          case "Candlestick":
            return chart.addSeries(CandlestickSeries, seriesOptions, index)
          case "Histogram":
            return chart.addSeries(HistogramSeries, seriesOptions, index)
          case "Line":
            return chart.addSeries(LineSeries, seriesOptions, index)
          case "Area":
            return chart.addSeries(AreaSeries, seriesOptions, index)
          case "Bar":
            return chart.addSeries(BarSeries, seriesOptions, index)
          default:
            throw new Error(`Unsupported series type: ${s.type}`)
        }
      })
    )

    /**
     * Second Phase: Set data for all series and overlays
     * Each series in a pane gets its data set independently
     */
    charts.forEach((paneConfig: ChartConfig, paneIndex: number) => {
      paneConfig.series.forEach((s: SeriesConfig, seriesIndex: number) => {
        if (s.data && seriesInstances[paneIndex][seriesIndex]) {
          seriesInstances[paneIndex][seriesIndex].setData(s.data)
        }
      })
    })

    // Remember what was drawn, for in-place data updates later
    seriesRef.current = seriesInstances
    dataRef.current = charts.map((pane) => pane.series.map((s) => s.data ?? []))
    titlesRef.current = charts.map((pane) => pane.title)

    /**
     * Third Phase: Apply visual height fraction to price scales
     * Uses setVisibleRange() API to control overlay height
     */
    charts.forEach((paneConfig: ChartConfig) => {
      paneConfig.series.forEach((s: SeriesConfig) => applyVisualHeightFraction(chart, s))
    })

    /**
     * Fourth Phase: Draw markers, rectangles and cloud fills (e.g. Ichimoku
     * kumo). Kept per series so data updates can swap them in place.
     */
    overlaysRef.current = charts.map((paneConfig: ChartConfig, paneIndex: number) =>
      paneConfig.series.map((s: SeriesConfig, seriesIndex: number) =>
        attachOverlays(chart, seriesInstances[paneIndex][seriesIndex], s)
      )
    )

    /**
     * Pane Height Initialization using setStretchFactor()
     *
     * Uses the v5.0.8+ setStretchFactor() API to set relative pane heights.
     * This is synchronous and eliminates the need for async delays.
     *
     * Stretch factors are relative proportions - if pane1 has factor 0.7 and
     * pane2 has factor 0.3, they will take 70% and 30% of total height respectively.
     */
    const initializePaneHeights = () => {
      const panes = chart.panes()

      // Set stretch factor for each pane based on its proportion of total height
      panes.forEach((pane, index) => {
        if (charts[index]) pane.setStretchFactor(stretchFactor(charts, index))
      })
    }

    // Get all panes after series creation
    const panes = chart.panes()

    // Add watermark titles to each pane
    watermarksRef.current = panes.map((pane, index) =>
      charts[index]?.title && pane
        ? createTextWatermark(pane, titleWatermarkOptions(charts, index))
        : null
    )

    /**
     * Regular resize height handling
     * Used for window resize events after initial setup
     *
     * Uses setStretchFactor() for consistent behavior with initialization.
     * Stretch factors are relative and automatically adapt to container size.
     */
    const setRelativeHeights = () => {
      if (!chartRef.current) return

      const panes = chartRef.current.panes()

      panes.forEach((pane, index) => {
        if (pane && charts[index]) {
          pane.setStretchFactor(stretchFactor(charts, index))
        }
      })
    }

    // Initialize pane heights (synchronous with setStretchFactor)
    initializePaneHeights()

    // Set up chart view immediately after height initialization
    applyInitialView(chart, charts, zoom_level)
    setPendingView("initial")

    // Handle window resize events
    const handleResize = () => {
      // Clear any existing timeout
      if (resizeTimeoutRef.current) {
        window.clearTimeout(resizeTimeoutRef.current)
      }

      // Set new timeout with moderate debounce
      resizeTimeoutRef.current = window.setTimeout(() => {
        if (
          chartContainerRef.current &&
          !isDisposed.current &&
          chartRef.current
        ) {
          isResizing.current = true

          try {
            // Get new dimensions
            const newWidth = chartContainerRef.current.clientWidth

            // Store visible range before resize
            const visibleRange = chartRef.current.timeScale().getVisibleRange()

            // Perform resize
            chartRef.current.resize(newWidth, totalHeight)

            // Apply heights after a short delay
            setTimeout(() => {
              try {
                if (chartRef.current) {
                  setRelativeHeights() // Use the existing function for consistent height setting

                  // Restore visible range
                  if (visibleRange) {
                    chartRef.current.timeScale().setVisibleRange(visibleRange)
                  }
                }

                // Release resize lock
                setTimeout(() => {
                  isResizing.current = false
                }, 200)
              } catch (e) {
                console.error("Error during height adjustment:", e)
                isResizing.current = false
              }
            }, 100)
          } catch (e) {
            console.error("Error during resize:", e)
            isResizing.current = false
          }
        }
      }, 250) // Reduced debounce time for better responsiveness
    }

    // Set up resize listener
    window.addEventListener("resize", handleResize)

    const resizeObserver = new ResizeObserver(() => {
      // Force handleResize to be called when container size changes
      requestAnimationFrame(() => {
        handleResize()
      })
    })

    // Observe the container element
    if (chartContainerRef.current) {
      resizeObserver.observe(chartContainerRef.current)
    }

    // Only set initial value once and not during screenshot. The setState
    // here is a deliberate once-only latch tied to the Streamlit handshake,
    // not a synchronizable external state.
    if (!hasSetInitialValue && !take_screenshot) {
      Streamlit.setComponentValue(0)
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setHasSetInitialValue(true)
    }

    // Mark theme as applied after a short delay
    setTimeout(() => {
      setThemeApplied(true)
    }, 100)

    const takeDelayedScreenshot = async () => {
      try {
        await new Promise((resolve) =>
          requestAnimationFrame(() => {
            setTimeout(resolve, 250)
          })
        )
        if (chartRef.current) {
          const screenshot = chartRef.current.takeScreenshot()
          const dataUrl = screenshot.toDataURL("image/png")
          await new Promise((resolve) => setTimeout(resolve, 100))

          Streamlit.setComponentValue({
            type: "screenshot",
            data: dataUrl,
          })
        }
      } catch (error) {
        console.error("Screenshot error:", error)
        Streamlit.setComponentValue({
          type: "error",
          message: String(error),
        })
      }
    }

    takeDelayedScreenshot()

    // Cleanup function
    return () => {
      // Prevent new paint operations by disabling chart
      try {
        if (chart) {
          chart.applyOptions({
            layout: {
              background: { color: "transparent" },
              textColor: "transparent",
            },
            handleScale: false,
            handleScroll: false,
          })
        }
      } catch (e) {
        console.warn("Chart disposal: Could not update options", e)
      }

      // Mark as disposed
      isDisposed.current = true

      // Clear any pending resize timeout
      if (resizeTimeoutRef.current) {
        window.clearTimeout(resizeTimeoutRef.current)
      }

      // Disconnect the observer
      resizeObserver.disconnect()

      window.removeEventListener("resize", handleResize)
      seriesRef.current = null
      watermarksRef.current = []
      overlaysRef.current = []
      chart.remove()
      setThemeApplied(false)
    }
  }, [
    chartsLayoutKey,
    JSON.stringify(theme),
    zoom_level,
    fontsLoaded,
    configureTimeScale,
  ])

  /**
   * Apply data and title changes to the existing chart. Runs after the build
   * effect above, which records what it drew, so right after a rebuild every
   * series compares equal and nothing is done twice.
   */
  useEffect(() => {
    const chart = chartRef.current
    const seriesInstances = seriesRef.current
    if (!chart || !seriesInstances || isDisposed.current) return

    // Plan every series first, so the view can be saved before any change
    const plans = charts.map((pane, paneIndex) =>
      pane.series.map((s, seriesIndex) =>
        planDataChange(dataRef.current[paneIndex]?.[seriesIndex] ?? [], s.data ?? [])
      )
    )
    const prevMain = dataRef.current[0]?.[0] ?? []
    const nextMain = charts[0]?.series[0]?.data ?? []
    const prevEnds = filledEnds(prevMain)
    const nextEnds = filledEnds(nextMain)
    const mainReplaced = plans[0]?.[0]?.kind === "reset"
    const anyChanged = plans.some((pane) => pane.some((c) => c.kind !== "none"))
    // A view requested but not yet applied (lightweight-charts applies it on
    // its next frame) is the one to start from, not the stale visible range
    const pending = pendingViewRef.current
    const savedView =
      anyChanged && prevEnds.length && pending !== "initial"
        ? (pending ?? saveView(chart, prevMain))
        : null

    charts.forEach((pane, paneIndex) => {
      pane.series.forEach((s, seriesIndex) => {
        const series = seriesInstances[paneIndex]?.[seriesIndex]
        const change = plans[paneIndex][seriesIndex]
        if (!series || change.kind === "none") return
        const next = s.data ?? []
        try {
          if (change.kind === "update") {
            // update() writes into the object it is given (it converts date
            // strings and adds bookkeeping fields), so pass a copy: the data
            // kept for the next comparison must stay as Python sent it
            for (let i = change.from; i < next.length; i++) series.update({ ...next[i] })
          } else {
            series.setData(next)
          }
        } catch (e) {
          // e.g. data out of time order for update(): fall back to setData
          console.warn("lightweight-charts-v5: update failed, resetting data", e)
          series.setData(next)
        }
        applyVisualHeightFraction(chart, s)
      })

      // Swap overlays whose content changed (e.g. a recomputed volume profile)
      pane.series.forEach((s, seriesIndex) => {
        const series = seriesInstances[paneIndex]?.[seriesIndex]
        const current = overlaysRef.current[paneIndex]?.[seriesIndex]
        if (!series || !current || current.key === overlayKey(s)) return
        current.primitives.forEach((p) => series.detachPrimitive(p))
        overlaysRef.current[paneIndex][seriesIndex] = attachOverlays(
          chart,
          series,
          s,
          current.markers
        )
      })

      const watermark = watermarksRef.current[paneIndex]
      if (watermark && pane.title !== titlesRef.current[paneIndex]) {
        watermark.applyOptions(titleWatermarkOptions(charts, paneIndex))
      }
    })

    // The view follows the main series (see restoreView): appended bars and
    // overlapping replacements keep the user's view; data from a different
    // span (another day, symbol or period) gets the initial view
    if (anyChanged) {
      // Data from a different span (another day, symbol or period), the
      // first real bars, or a change while the initial view is still being
      // applied: show the initial view. Otherwise keep the user's view.
      const initial =
        nextEnds.length > 0 &&
        (!prevEnds.length ||
          pending === "initial" ||
          (mainReplaced && !timesOverlap(prevEnds, nextEnds)))
      let next: SavedView | "initial" | null = null
      if (initial) {
        applyInitialView(chart, charts, zoom_level)
        next = "initial"
      } else if (savedView && nextEnds.length) {
        // What the chart shows, to skip requests that move nothing. Only
        // trusted after update(): after setData() the chart still adjusts its
        // range when it next paints. And never while a request is pending: it
        // is a right offset, relative to the scale's last point, which this
        // change may have moved, so it must be requested again
        const replaced = plans.some((pane) => pane.some((c) => c.kind === "reset"))
        const shown =
          replaced || pending ? null : chart.timeScale().getVisibleLogicalRange()
        next = restoreView(chart, savedView, nextMain, shown) ?? (pending || null)
      }
      setPendingView(next)
    }

    dataRef.current = charts.map((pane) => pane.series.map((s) => s.data ?? []))
    titlesRef.current = charts.map((pane) => pane.title)
  }, [chartsDataKey])

  // Tell Streamlit the frame's height whenever the panes add up differently.
  // Needed now that the same instance lives on across reruns: without it the
  // frame keeps its first height and added panes are cut off.
  const framedHeight = totalPaneHeight(charts)
  useEffect(() => {
    Streamlit.setFrameHeight()
  }, [framedHeight])

  // Screenshot when the flag turns on, and again when the data changes while
  // it stays on (as a rebuild used to do before in-place updates)
  const screenshotDataKey = take_screenshot ? chartsDataKey : ""
  useEffect(() => {
    if (take_screenshot && chartRef.current && themeApplied) {
      const takeDelayedScreenshot = async () => {
        try {
          await new Promise((resolve) =>
            requestAnimationFrame(() => {
              setTimeout(resolve, 250)
            })
          )
          if (chartRef.current) {
            const screenshot = chartRef.current.takeScreenshot()
            const dataUrl = screenshot.toDataURL("image/png")
            await new Promise((resolve) => setTimeout(resolve, 100))

            Streamlit.setComponentValue({
              type: "screenshot",
              data: dataUrl,
            })
          }
        } catch (error) {
          console.error("Screenshot error:", error)
          Streamlit.setComponentValue({
            type: "error",
            message: String(error),
          })
        }
      }

      takeDelayedScreenshot()
    }
  }, [take_screenshot, themeApplied, screenshotDataKey])

  return (
    <div
      style={{
        width: "100%",
        height: `${totalPaneHeight(charts)}px`,
      }}
      ref={chartContainerRef}
    />
  )
}

export default withStreamlitConnection(LightweightChartsComponent)
