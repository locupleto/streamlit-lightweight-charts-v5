/**
 * Live data updates without rebuilding the chart.
 *
 * Every Streamlit rerun sends the full `charts` config again. Rebuilding the
 * chart for each of them resets the user's zoom and scroll and flickers, which
 * makes refreshing (intraday) charts unusable. Instead the config is split
 * into its layout, which still rebuilds the chart when it changes, and its
 * data, which is applied to the existing series in place.
 */

// Series data arrives as untyped JSON from the Python side
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type DataPoint = any

interface SeriesLike {
  data?: DataPoint[]
  markers?: unknown
  rectangles?: unknown
  cloud?: unknown
}

interface PaneLike {
  title?: string
  series: SeriesLike[]
}

/**
 * Key of a series' drawn overlays (markers, rectangles, cloud). Indicators
 * such as the volume profile recompute these from the data, so they are
 * swapped in place like data instead of rebuilding the chart.
 */
export function overlayKey(series: SeriesLike): string {
  return JSON.stringify([series.markers ?? null, series.rectangles ?? null, series.cloud ?? null])
}

/**
 * Key of everything that needs a rebuild when it changes: the config with the
 * series data, overlays and title text left out (whether a pane has a title
 * still counts, since its watermark is created with the chart).
 */
export function layoutKey(charts: PaneLike[]): string {
  return JSON.stringify(
    charts.map((pane) => ({
      ...pane,
      title: undefined,
      hasTitle: Boolean(pane.title),
      series: pane.series.map((s) => ({
        ...s,
        data: undefined,
        markers: undefined,
        rectangles: undefined,
        cloud: undefined,
      })),
    }))
  )
}

/** Key of what can be updated in place: series data, overlays and pane titles */
export function dataKey(charts: PaneLike[]): string {
  return JSON.stringify(
    charts.map((pane) => [
      pane.title ?? null,
      pane.series.map((s) => [s.data ?? [], s.markers ?? null, s.rectangles ?? null, s.cloud ?? null]),
    ])
  )
}

export type DataChange =
  | { kind: "none" }
  | { kind: "update"; from: number } // series.update() for next[from..]
  | { kind: "reset" } // series.setData(next)

function samePoint(a: DataPoint, b: DataPoint): boolean {
  if (a === b) return true
  if (a == null || b == null) return false
  return a.time === b.time && JSON.stringify(a) === JSON.stringify(b)
}

/**
 * How to get a series from `prev` to `next` with the least work.
 *
 * The common live case is the same history plus new bars, with the last old
 * bar possibly revised (a forming candle): those are applied with update(),
 * which keeps the view where the user left it. Anything else (a different
 * symbol, a shorter or rewritten history) replaces the data with setData().
 */
export function planDataChange(prev: DataPoint[], next: DataPoint[]): DataChange {
  if (prev.length === 0) return next.length === 0 ? { kind: "none" } : { kind: "reset" }
  if (next.length < prev.length) return { kind: "reset" }

  const last = prev.length - 1
  for (let i = 0; i < last; i++) {
    if (!samePoint(prev[i], next[i])) return { kind: "reset" }
  }
  // The last old bar may be revised, but only in place: same time
  if (prev[last]?.time !== next[last]?.time) return { kind: "reset" }

  const from = samePoint(prev[last], next[last]) ? last + 1 : last
  return from >= next.length ? { kind: "none" } : { kind: "update", from }
}
