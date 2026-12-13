// Unit tests for the in-place update planner. Run with `npm test`
// (Node's built-in test runner; Node strips the TypeScript types).
import { test } from "node:test"
import assert from "node:assert/strict"

import {
  dataKey,
  layoutKey,
  planDataChange,
  timeKey,
  timesOverlap,
} from "../src/dataUpdates.ts"

const bar = (time: unknown, close: number) => ({ time, open: 1, high: 2, low: 0, close })
const fresh = <T>(x: T): T => JSON.parse(JSON.stringify(x)) // as each rerun delivers
const A = [bar(1, 10), bar(2, 11), bar(3, 12)]
const describe = (c: ReturnType<typeof planDataChange>) =>
  c.kind === "update" ? `update from ${c.from}` : c.kind

test("identical data needs nothing", () => {
  assert.equal(describe(planDataChange(A, fresh(A))), "none")
})

test("appended bars are updates", () => {
  assert.equal(describe(planDataChange(A, [...fresh(A), bar(4, 13)])), "update from 3")
})

test("a revised last bar is an update from that bar", () => {
  assert.equal(describe(planDataChange(A, [bar(1, 10), bar(2, 11), bar(3, 99)])), "update from 2")
  assert.equal(
    describe(planDataChange(A, [bar(1, 10), bar(2, 11), bar(3, 99), bar(4, 1)])),
    "update from 2"
  )
})

test("changed history, shorter data or a moved last bar replace the data", () => {
  assert.equal(describe(planDataChange(A, [bar(1, 5), bar(2, 11), bar(3, 12)])), "reset")
  assert.equal(describe(planDataChange(A, A.slice(0, 2))), "reset")
  assert.equal(describe(planDataChange(A, [bar(1, 10), bar(2, 11), bar(5, 12)])), "reset")
  assert.equal(describe(planDataChange([], A)), "reset")
  assert.equal(describe(planDataChange([], [])), "none")
})

test("a rolling window is a reset whose span overlaps", () => {
  const rolled = [bar(2, 11), bar(3, 12), bar(4, 13)]
  assert.equal(describe(planDataChange(A, rolled)), "reset")
  assert.equal(timesOverlap(A, rolled), true)
  assert.equal(timesOverlap(A, [bar(10, 1), bar(11, 1)]), false)
})

test("consecutive refreshes stay updates when compared with fresh copies", () => {
  // The component compares against the data it was given, never the objects
  // lightweight-charts mutated in update(); simulate several reruns
  let shown = fresh(A)
  const steps = [
    [...fresh(A).slice(0, 2), bar(3, 13)], // revise
    [...fresh(A).slice(0, 2), bar(3, 13), bar(4, 1)], // append
    [...fresh(A).slice(0, 2), bar(3, 13), bar(4, 2)], // revise new bar
    [...fresh(A).slice(0, 2), bar(3, 13), bar(4, 2), bar(5, 3)], // append
  ]
  for (const next of steps) {
    assert.equal(planDataChange(shown, next).kind, "update")
    shown = fresh(next)
  }
})

test("business-day objects compare by value and match their string form", () => {
  const day = (d: number) => ({ year: 2024, month: 1, day: d })
  const prev = [bar(day(1), 1), bar(day(2), 2)]
  assert.equal(describe(planDataChange(prev, fresh(prev))), "none")
  assert.equal(describe(planDataChange(prev, [...fresh(prev), bar(day(3), 3)])), "update from 2")
  assert.equal(timeKey(day(2)), timeKey("2024-01-02"))
  assert.equal(timesOverlap(prev, [bar("2024-01-02", 2), bar("2024-01-05", 5)]), true)
})

test("layout ignores data, overlays and title text; data key sees them", () => {
  const pane = (title: string, data: unknown[], rect: number) => [{
    title,
    height: 100,
    series: [{ type: "Line", options: { a: 1 }, data, rectangles: [{ startPrice: rect }] }],
  }]
  const a = pane("X (+1%)", A, 1)
  const b = pane("X (+2%)", [...A, bar(4, 1)], 2)
  assert.equal(layoutKey(a), layoutKey(b))
  assert.notEqual(dataKey(a), dataKey(b))
  assert.notEqual(layoutKey(a), layoutKey(pane("", A, 1))) // title presence counts
})
