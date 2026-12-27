// Each numerical face is specific to one sample. An RPC worker never inherits a local context.
function readoutData(s) {
  const count = (x) => Number.isSafeInteger(x) && x >= 0
  const finite = (x) => Number.isFinite(x) && x >= 0
  const fmt = (x, k = 0) =>
    x.toLocaleString('es-ES', { minimumFractionDigits: k, maximumFractionDigits: k, useGrouping: true })
  const bytes = (x) =>
    !finite(x)
      ? '—'
      : x >= 1e9
        ? fmt(x / 1e9, 2) + ' GB/s'
        : x >= 1e6
          ? fmt(x / 1e6, 2) + ' MB/s'
          : x >= 1e3
            ? fmt(x / 1e3, 1) + ' kB/s'
            : fmt(x) + ' B/s'
  const percent = (x) =>
    x > 0 && x < 0.0005 ? '<0,1 %' : x < 1 && x >= 0.9995 ? '>99,9 %' : fmt(x * 100, 1) + ' %'
  if (!s || s.problem) return null
  if (s.worker) {
    if (!finite(s.link)) return null
    return { kind: 'net', left: 'ENLACE', right: '01 → 02', value: bytes(s.link) }
  }
  if (s.starting) {
    const base = { kind: 'io', left: 'LECTURA', right: bytes(s.read) }
    if (count(s.pending) && count(s.budget) && s.budget > 0 && s.pending <= s.budget) {
      const size =
        s.pending < 2 ** 20 && s.pending > 0
          ? '<1 MiB'
          : s.pending < 2 ** 30
            ? fmt(s.pending / 2 ** 20, 1) + ' MiB'
            : fmt(s.pending / 2 ** 30, 2) + ' GiB'
      return { ...base, value: 'Quedan ' + size, ratio: 1 - s.pending / s.budget }
    }
    if (finite(s.weights) && s.weights <= 1)
      return { ...base, kind: 'weights', value: 'Pesos ' + percent(s.weights), ratio: s.weights }
    if (count(s.total)) {
      const shown =
        s.total >= 2 ** 30
          ? fmt(s.total / 2 ** 30, 2) + ' GiB'
          : s.total && s.total < 2 ** 20
            ? '<1 MiB'
            : fmt(s.total / 2 ** 20, 1) + ' MiB'
      return { ...base, value: shown + ' leídos' }
    }
    return finite(s.read) ? { kind: 'io', left: 'CARGA', right: 'DISCO', value: bytes(s.read) } : null
  }
  const g = s.gen
  if (
    !g ||
    !count(g.capacity) ||
    !g.capacity ||
    !count(g.occupied) ||
    g.occupied > g.capacity ||
    !count(g.slots) ||
    g.slots < 1 ||
    g.slots > g.capacity ||
    !count(g.count) ||
    g.count > g.slots ||
    typeof g.active !== 'boolean' ||
    Boolean(g.count) !== g.active
  )
    return null
  const ratio = g.occupied / g.capacity
  const reading = g.active && g.count === 1 && g.reading === true && !(g.tps > 0) && !(g.n > 0)
  const speed = reading ? g.prefill : g.tps
  const reuse =
    g.active &&
    g.count === 1 &&
    count(g.cache) &&
    g.cache <= g.occupied &&
    count(g.processed) &&
    g.cache + g.processed <= g.capacity
      ? g.cache / g.capacity
      : 0
  const left = !g.active
    ? 'CONTEXTO'
    : reading
      ? 'ENTRADA'
      : g.count > 1
        ? 'SALIDA ∑'
        : g.n > 0 || speed > 0
          ? 'SALIDA'
          : 'EN CURSO'
  const right = !g.active
    ? percent(ratio)
    : finite(speed) && (reading || g.n > 0 || speed > 0 || g.count > 1)
      ? fmt(speed, 1) + ' tok/s'
      : '— tok/s'
  return {
    kind: !g.active ? 'idle' : reading ? 'input' : 'active',
    left,
    right,
    value: fmt(g.occupied) + ' / ' + fmt(g.capacity) + ' tok',
    ratio,
    reuse,
  }
}

function frontSample(r, i, flow, route) {
  const n = flow?.face
  const m = flow?.m
  if (!m || !n) return null
  if (m.rpc) {
    if (i !== 1 || !route || r.routes?.filter((z) => z.port === m.port).length !== 1) return null
    const link = r.links?.[route.net]
    return { worker: true, link: link && link.up !== false ? link.tx : null }
  }
  if (n.phase === 'init') {
    return {
      starting: true,
      read: n.read,
      pending: flow.remaining,
      budget: flow.readBudget,
      weights: n.progress,
    }
  }
  if (!['active', 'observed', 'loaded', 'cpu', 'no_gpu'].includes(n.phase)) return null
  const reading =
    n.active === 1 &&
    Number.isSafeInteger(n.input_done) &&
    n.input_done >= 0 &&
    Number.isSafeInteger(n.input_reused) &&
    n.input_reused >= 0 &&
    Number.isSafeInteger(n.input_capacity) &&
    n.input_capacity > 0 &&
    n.input_capacity <= n.ctx &&
    n.input_done + n.input_reused <= n.input_capacity
  return {
    gen: {
      capacity: n.ctx,
      occupied: n.occupied,
      slots: n.count,
      count: n.active,
      active: n.active > 0,
      reading,
      prefill: n.input_span_rate,
      cache: reading ? n.input_reused : null,
      processed: reading ? n.input_done : null,
      tps: n.tps,
    },
  }
}

export { readoutData, frontSample }
