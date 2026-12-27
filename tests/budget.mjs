import { test } from 'node:test'
import assert from 'node:assert/strict'
import { tokenCount, replyBudget } from '../viewer/budget.js'

const full = { capacity: 262144, slots: 1, occupied: 262048 }
test('Only integer tokens and consistent Spanish grouping', () => {
  for (const [s, n] of [
    ['0', 0],
    ['96', 96],
    [' 262.144 ', 262144],
    ['1 048 576', 1048576],
    ['1.048.576', 1048576],
    ['8\u00a0192', 8192],
    ['16\u202f384', 16384],
    ['1024', 1024],
  ])
    assert.equal(tokenCount(s), n)
  for (const s of [
    '0.000',
    '1.04',
    '1.0',
    '1.345 562',
    '5,120',
    '1.2.123',
    '12  456',
    '05',
    '10k',
    '1e4',
    '30+60',
    '-1',
    '+1',
    '0xff',
    '  ',
    '3\n00',
    '9'.repeat(100),
    '9007199254740992',
    '20 tok',
    0,
    true,
    null,
    NaN,
    {},
    [],
  ])
    assert.equal(tokenCount(s), null)
})
test('One reserved position makes the difference at the real limit', () => {
  assert.deepEqual(replyBudget(full, '', '96'), {
    state: 'exact',
    total: 262048,
    capacity: 262144,
    measured: true,
    reserve: 96,
    left: 0,
    maximum: 262048,
  })
  assert.equal(replyBudget(full, '', '97').left, -1)
  assert.equal(replyBudget(full, '262.047', '96').left, 1)
  assert.equal(replyBudget(full, '262.047', '96').measured, false)
  assert.equal(replyBudget(full, '', '8.192').maximum, 253952)
  assert.equal(replyBudget(full, '', '16.384').maximum, 245760)
  assert.equal(replyBudget(full, '', '300000').maximum, 0)
})
test('Unknown and aggregated capacities cannot become a per-request promise', () => {
  for (const signal of [
    null,
    {},
    ...[
      { slots: 0 },
      { slots: null },
      { slots: '1' },
      { slots: 1.2 },
      { capacity: 0 },
      { capacity: NaN },
      { capacity: Infinity },
      { capacity: '262144' },
      { occupied: 262145 },
      { occupied: -1 },
      { occupied: null },
      { occupied: false },
      { occupied: 1.5 },
    ].map((s) => ({ ...full, ...s })),
  ])
    assert.deepEqual(replyBudget(signal, '200', '100'), { state: 'unknown' })
  assert.deepEqual(replyBudget({ ...full, slots: 2 }, '100', '200'), { state: 'aggregate' })
  assert.equal(replyBudget(full, '', '0').state, 'output')
  assert.equal(replyBudget(full, '', '').state, 'output')
  assert.equal(replyBudget(full, '  ', '2').state, 'input')
  assert.equal(replyBudget(full, '0', '2').state, 'input')
  assert.equal(replyBudget(full, '9007199254740991', '1').state, 'overflow')
})
test('Recalculate from each sample without a model-specific constant', () => {
  for (const capacity of [4096, 32000, 32768, 65536, 131072, 262144, 1048576, 2097152, 234567]) {
    for (const reserve of [1, 96, 512, 1024, 2048, 8192, 16384]) {
      for (const n of [
        0,
        1,
        100,
        (capacity / 2) | 0,
        capacity - reserve - 1,
        capacity - reserve,
        capacity - reserve + 1,
        capacity - 1,
        capacity,
      ]) {
        if (n < 0 || n > capacity) continue
        const seen = Object.freeze({ occupied: n, slots: 1, capacity })
        const r = replyBudget(seen, '', String(reserve))
        assert.equal(r.state, n + reserve === capacity ? 'exact' : n + reserve > capacity ? 'over' : 'room')
        assert.equal(r.left + n + reserve, capacity)
        assert.equal(r.maximum, Math.max(0, capacity - reserve))
      }
    }
  }
})
