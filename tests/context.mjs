// Optional browser-independent checks. Run with node --test tests/context.mjs.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readContext, samplesOf, cacheBars } from '../viewer/context.js'

const row = {
  phase: 'active',
  active: 1,
  count: 1,
  stamp: 18,
  version: 3,
  ctx: 262144,
  occupied: 230684,
  input_capacity: 262144,
  input_done: 210944,
  input_reused: 17692,
}

test('retains the difference between occupancy and input batch counters', () => {
  const snap = readContext(row, [row])
  assert.equal(snap.delta, 2048)
  assert.equal(snap.occupied, 230684)
  assert.equal(snap.reused, 17692)
  assert.equal(snap.done, 210944)
  assert.equal(snap.capacity, 262144)
})

test('never substitutes zero for invalid occupancy or stale signals', () => {
  for (const occupied of [null, undefined, -1, 262145, 0.5, NaN, true, '12']) {
    assert.equal(readContext({ ...row, occupied }, [row]), null)
  }
  for (const phase of ['no_slots', 'unknown_rpc', 'no_rpc', 'release', 'busy', 'changed', 'init', 'worker']) {
    assert.equal(readContext({ ...row, phase }, [row]), null)
  }
  for (const n of [
    null,
    { ...row, stamp: NaN },
    { ...row, ctx: 0 },
    { ...row, ctx: Number.MAX_SAFE_INTEGER + 1 },
  ]) {
    assert.equal(readContext(n, [row]), null)
  }
  assert.equal(readContext({ ...row, occupied: 0 }, []).occupied, 0)
})
test('resting sessions retain occupancy and have no input attribution', () => {
  const snapshot = readContext({ ...row, phase: 'observed', active: 0 }, [])
  assert.equal(snapshot.occupied, row.occupied)
  assert.equal(snapshot.reuseLabel, null)
  assert.equal(snapshot.delta, null)
  assert.equal(snapshot.done, null)
})
test('a later batch cannot color more than the occupied area', () => {
  const snapshot = readContext({ ...row, occupied: 5 }, [])
  assert.equal(snapshot.reused, 0)
  assert.equal(snapshot.reuseLabel, 17692)
  assert.equal(snapshot.delta, 5 - row.input_done - row.input_reused)
})
test('never aggregates task input across simultaneous sessions', () => {
  const group = { ...row, ctx: 1048576, count: 4 }
  assert.equal(readContext(group, []).delta, null)
  for (const update of [
    { active: 2 },
    { input_done: 245000 },
    { input_reused: -1 },
    { input_capacity: null },
    { input_capacity: 1048577 },
  ]) {
    const v = readContext({ ...group, ...update }, [])
    assert.equal(v.input, false)
    assert.equal(v.reuseLabel, null)
    assert.equal(v.occupied, 230684)
  }
})
test('context history stops at gaps, switches and duplicate times', () => {
  const previous = { ...row, stamp: 17, occupied: 220001 }
  const a = readContext(row, [previous, row])
  assert.deepEqual(a.rows, [
    { ts: 17, n: 220001 },
    { ts: 18, n: 230684 },
  ])
  for (const before of [
    null,
    { ...previous, version: 2 },
    { ...previous, ctx: 1048576 },
    { ...previous, stamp: 18 },
    { ...previous, stamp: 14.9 },
    { ...previous, occupied: null },
    { ...previous, phase: 'init' },
  ]) {
    assert.deepEqual(readContext(row, [previous, before, row]).rows, [{ ts: 18, n: 230684 }])
  }
  const odd = { ...row, version: null }
  assert.equal(readContext(odd, [{ ...odd, stamp: 17 }, odd]).rows.length, 1)
  assert.deepEqual(readContext(row, [previous]).rows, [{ ts: 18, n: 230684 }])
})
test('chart covers at most sixty continuous seconds', () => {
  const rows = Array.from({ length: 200 }, (_, i) => ({ ...row, stamp: i / 2 }))
  const view = readContext(rows.at(-1), rows)
  assert.equal(view.rows.at(-1).ts - view.rows[0].ts, 60)
  assert.equal(view.rows.length, 121)
})

test('keeps only the current minute and the current process when marking an input', () => {
  const past = { ...row, stamp: 16, version: 2 }
  const before = { ...row, stamp: 17, input_reused: 0 }
  const frame = { ...row }
  const marks = samplesOf(frame, [past, before, frame])
  assert.equal(marks.length, 2)
  assert.equal(marks[0].fraction, 0)
  assert.equal(marks[1].fraction, 17692 / (17692 + 210944))
  frame.input_reused = 0
  assert.equal(marks[1].data.input_reused, 17692)
  assert.equal(samplesOf(null, [row]).length, 0)
  assert.equal(samplesOf(row, [past, row]).length, 1)
  assert.equal(samplesOf(row, [{ ...row, stamp: 17, count: 2 }, row]).length, 1)
  assert.equal(samplesOf(row, [{ ...row, stamp: 11 }, row]).length, 1)
  assert.equal(samplesOf(row, [])[0].data.stamp, 18)
})

test('reuse bars leave missing or idle observations blank and distinguish zero from missing', () => {
  const data = [
    { ...row, stamp: 14, input_reused: 0 },
    { ...row, stamp: 15, input_reused: 140 },
    { ...row, stamp: 16, input_reused: 155 },
    { ...row, stamp: 17, phase: 'observed', active: 0 },
    { ...row, input_done: null },
  ]
  const points = samplesOf(data.at(-1), data).map((mark, i) => ({ ...mark, x: i * 220 }))
  const bars = cacheBars(points)
  assert.deepEqual(
    points.map((m) => m.fraction === null),
    [false, false, false, true, true],
  )
  assert.equal(bars.last.ts, 16)
  assert.equal(bars.peak.data.input_reused, 155)
  assert.equal(bars.processed.split('M').length, 4)
  assert.equal(bars.reused.split('M').length, 3)
  assert.equal(cacheBars(points.slice(0, 1)).peak, null)
  assert.equal(cacheBars(points.slice(-2)).last, null)
})

test('full reuse draws a single known fraction and a later tie wins', () => {
  const data = [
    { ...row, stamp: 17, input_done: 0 },
    { ...row, input_done: 0 },
  ]
  const points = samplesOf(data[1], data).map((point, i) => ({ ...point, x: 1000 * i }))
  const bars = cacheBars(points)
  assert.equal(bars.processed, '')
  assert.equal(bars.peak.ts, 18)
  assert(!bars.reused.includes('NaN'))
  const empty = { ...row, input_done: 0, input_reused: 0 }
  assert.equal(samplesOf(empty, [])[0].fraction, null)
})
