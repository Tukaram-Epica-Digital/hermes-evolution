// Optional, no browser or server needed. Run with node --test tests/front.mjs.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readoutData as show, frontSample } from '../viewer/front.js'

const row = { phase: 'observed', ctx: 262144, occupied: 2388, count: 1, active: 0, tps: 0 }
const read = (fields = {}, extra = {}) =>
  show(frontSample({}, 0, { m: {}, face: { ...row, ...fields }, ...extra }, null))
test('idle occupancy, aggregate slots and retained context are distinct from a rate', () => {
  const a = read()
  assert.equal(a.value, '2.388 / 262.144 tok')
  assert.equal(a.right, '0,9 %')
  assert.equal(a.ratio, 2388 / 262144)
  assert.equal(a.reuse, 0)
  assert.equal(read({ occupied: 0 }).right, '0,0 %')
  assert.equal(read({ occupied: 1 }).right, '<0,1 %')
  assert.equal(read({ occupied: 262143 }).right, '>99,9 %')
  assert.equal(read({ occupied: 262144 }).right, '100,0 %')
  const parallel = read({ phase: 'active', active: 2, count: 3, tps: 68.21 })
  assert.equal(parallel.right, '68,2 tok/s')
  assert.equal(parallel.left, 'SALIDA ∑')
})
test('input, reuse and output measure different operations', () => {
  const current = {
    phase: 'active',
    active: 1,
    occupied: 230684,
    input_capacity: 262144,
    input_done: 210944,
    input_reused: 17692,
    input_span_rate: 593.8,
  }
  const r = read(current)
  assert.equal(r.kind, 'input')
  assert.equal(r.right, '593,8 tok/s')
  assert.equal(r.reuse, 17692 / 262144)
  assert.equal(r.ratio, 230684 / 262144)
  assert.equal(read({ ...current, input_span_rate: null }).right, '— tok/s')
  assert.equal(read({ ...current, input_capacity: 125 }).reuse, 0)
  assert.equal(read({ ...current, input_capacity: '262144' }).reuse, 0)
  assert.equal(read({ ...current, occupied: 40 }).reuse, 0)
  const output = read({ phase: 'active', active: 1, tps: 56.42, ctx: 4096, occupied: 62 })
  assert.equal(output.kind, 'active')
  assert.equal(output.left, 'SALIDA')
  assert.equal(output.value, '62 / 4.096 tok')
  assert.equal(output.right, '56,4 tok/s')
})
test('a process change, missing signal or inconsistent observation hides the instrument', () => {
  for (const phase of [
    'no_rpc',
    'release',
    'busy',
    'missing',
    'changed',
    'unknown',
    'no_slots',
    'no_http',
    'unknown_rpc',
  ]) {
    assert.equal(read({ phase }), null)
  }
  for (const fields of [
    { occupied: null },
    { occupied: -1 },
    { occupied: 262145 },
    { active: 2 },
    { ctx: 0 },
    { ctx: NaN },
    { ctx: 2 ** 55 },
    { count: null },
    { active: null },
    { active: 1.2 },
  ]) {
    assert.equal(read(fields), null)
  }
  assert.equal(show({ problem: true, gen: row }), null)
  assert.equal(show({ gen: { slots: 1, capacity: 34, active: false, count: 1, occupied: 0 } }), null)
})
test('a replay can display remaining bytes only inside the measured budget', () => {
  const init = { phase: 'init', read: 956650000, progress: 0.306 }
  const progress = read(init)
  assert.equal(progress.kind, 'weights')
  assert.equal(progress.value, 'Pesos 30,6 %')
  assert.equal(progress.right, '956,65 MB/s')
  const replay = read(init, { remaining: 24476237824, readBudget: 36000000000 })
  assert.equal(replay.value, 'Quedan 22,80 GiB')
  assert.equal(replay.ratio, 1 - 24476237824 / 36000000000)
  for (const extra of [
    { remaining: 12, readBudget: 11 },
    { remaining: -1, readBudget: 200 },
    { remaining: null, readBudget: 33 },
    { remaining: 0, readBudget: 0 },
  ]) {
    assert.deepEqual(read(init, extra), progress)
  }
  assert.equal(read({ ...init, progress: null, read: null }), null)
  assert.equal(show({ starting: true, total: 536870912 }).value, '512,0 MiB leídos')
  assert.equal(show({ starting: true, total: 2048 }).value, '<1 MiB leídos')
})
test('RPC faces describe only a unique observed link and the 01 to 02 direction', () => {
  const route = { port: 'worker', net: 1 }
  const links = [
    { up: true, tx: 76000 },
    { up: true, tx: 1170000000, rx: 9999 },
  ]
  const data = { m: { rpc: true, port: 'worker' }, face: row }
  const worker = (routes, channels = links, i = 1) =>
    show(frontSample({ routes, links: channels }, i, data, route))
  assert.deepEqual(worker([route]), { kind: 'net', left: 'ENLACE', right: '01 → 02', value: '1,17 GB/s' })
  assert.equal(worker([route], links, 0), null)
  assert.equal(worker([route, route]), null)
  assert.equal(worker([]), null)
  assert.equal(worker([route], [links[0], { tx: 1, up: false }]), null)
  assert.equal(worker([route], []), null)
  assert.equal(worker([route], [links[0], { tx: -3 }]), null)
})
