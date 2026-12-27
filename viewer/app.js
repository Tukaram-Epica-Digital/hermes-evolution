// The server supplies numbers and short labels only. No HTML from a model enters the DOM.
import { contextView } from './context.js'

const $ = (s, p = document) => p.querySelector(s)
const all = (s, p = document) => [...p.querySelectorAll(s)]
const state = (window.panel = {
  mode: 'memory',
  flow: [],
  row: null,
  paused: matchMedia('(prefers-reduced-motion: reduce)').matches,
  inspected: 0,
  part: 'gb10',
  speed: 1,
  offline: true,
  guide: null,
})
const stamp = new Intl.DateTimeFormat('es-ES', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
const formats = [0, 1, 2].map(
  (n) =>
    new Intl.NumberFormat('es-ES', {
      minimumFractionDigits: n,
      maximumFractionDigits: n,
      useGrouping: 'always',
    }),
)
const valid = Number.isFinite
const number = (x, d = 0) => (valid(x) ? formats[d].format(x) : '—')
const value = (x, unit, n = 0) => (valid(x) ? number(x, n) + ' ' + unit : '—')
const memory = (x, d = 1) => (valid(x) ? value(x / 1024, 'GiB', d) : '—')
function bytes(x) {
  if (!valid(x)) return '—'
  if (x >= 1e9) return value(x / 1e9, 'GB/s', 2)
  if (x >= 1e6) return value(x / 1e6, 'MB/s', 1)
  if (x >= 1e3) return value(x / 1e3, 'kB/s', 1)
  return value(x, 'B/s')
}
const labels = {
  loaded: 'Cargado',
  worker: 'RPC enlazado',
  standby: 'Sin ruta observada',
  observed: 'En espera',
  active: 'En ejecución',
  init: 'Arrancando',
  missing: 'Sin motor',
  busy: 'HTTP 503',
  changed: 'Cambio de alias',
  unknown: 'Sin identidad',
  release: 'Liberando',
  cpu: 'Solo CPU',
  no_gpu: 'Falta GPU',
  no_slots: 'Sin sesiones',
  no_http: 'Sin respuesta',
  no_rpc: 'Sin enlace RPC',
  unknown_rpc: 'RPC por verificar',
  disconnected: 'Sin señal',
  absent: 'Sin conectar',
}
const alertStates = new Set([
  'no_rpc',
  'unknown_rpc',
  'no_http',
  'no_slots',
  'cpu',
  'no_gpu',
  'unknown',
  'changed',
  'disconnected',
])
const phases = new Set(['init', 'busy', 'release'])
const history = [[], []]
const cards = [0, 1].map((i) => {
  const card = $('#nodeTemplate').content.firstElementChild.cloneNode(true)
  const btn = $('button', card)
  btn.dataset.zoom = i
  btn.textContent = '0' + (i + 1)
  $('#nodes').appendChild(card)
  return card
})
let previous = null,
  lastSuccess = 0,
  follow = null,
  offline = false,
  isDemo = null,
  pollTimer
const named = (node) => node?.model?.replace(/\.gguf$/i, '') || node?.alias
const speed = (node) => (node?.unified ? node.ram_mib : node?.gpu_total)
const stampText = (ts) => (state.record ? '+' + value(ts, 's', 2) : stamp.format(new Date(ts * 1000)))

const updateMap = contextView(cards, history, labels, number, value, stampText, named)

function chart(path, points, field, base) {
  const values = points.map((v) => v?.[field])
  const max = Math.max(1, base || 0, ...values.filter(valid))
  let drawing = '',
    lift = true
  for (let k = 0; k < values.length; k++) {
    if (!valid(values[k])) {
      lift = true
      continue
    }
    const x = 150 - ((values.length - 1 - k) * 150) / 89
    const y = 24 - 22 * Math.min(1, values[k] / max)
    drawing += (lift ? 'M' : 'L') + x.toFixed(2) + ',' + y.toFixed(2)
    if (lift) drawing += 'l0.2,0'
    lift = false
  }
  path.setAttribute('d', drawing)
}
function gauge(rail, num, denom) {
  const fraction = valid(num) && valid(denom) && denom > 0 ? Math.min(1, Math.max(0, num / denom)) : 0
  $('i', rail).style.width = fraction * 100 + '%'
}
function fraction(a, b) {
  return valid(a) && valid(b) && b > 0 ? number(a / 1024, 1) + ' / ' + memory(b) : memory(a)
}
function drawNode(i, n, hasPeer) {
  const card = cards[i]
  const set = (key, text) => {
    $('.' + key, card).textContent = text
  }
  const status = n?.phase || (i === 1 && !hasPeer ? 'absent' : 'disconnected')
  const phase = $('.phase', card)
  phase.dataset.state = alertStates.has(status)
    ? 'alert'
    : phases.has(status)
      ? 'pending'
      : status == 'active'
        ? 'active'
        : ''
  phase.textContent = labels[status] || 'Desconocido'
  const name = named(n)
  const heading = name?.replace(/-\d{5}-of-\d{5}$/i, '')
  set(
    'model',
    heading ||
      (state.record && status === 'missing' ? 'Entre cargas' : '') ||
      (status === 'absent'
        ? 'Segundo equipo'
        : status === 'disconnected'
          ? 'Sin medición'
          : 'Modelo sin identificar'),
  )
  $('.model', card).title = name || ''
  const info = [
    n?.device,
    n?.alias && n.alias.replace(/\.gguf$/i, '') !== name ? n.alias : null,
    valid(n?.progress) ? number(n.progress * 100, 1) + ' % de pesos' : null,
    n?.cpu_only ? 'Motor en CPU' : null,
  ]
    .filter(Boolean)
    .join(' · ')
  set(
    'device',
    info ||
      (status === 'absent'
        ? 'Configura el túnel de la segunda sonda'
        : n
          ? 'Sonda local'
          : 'Esperando otra muestra'),
  )
  set('rate', number(n?.tps, 1))
  const reading = n?.active === 1 && valid(n.input_done) && valid(n.input_reused)
  $('.inputBar', card).hidden = !reading
  set('inputSpan', valid(n?.input_span_s) ? 'Entrada · ' + value(n.input_span_s, 's', 1) : 'Leyendo entrada')
  set('inputRate', value(n?.input_span_rate, 'tok/s', 1))
  set('inputStep', valid(n?.input_step_s) ? 'Últimos ' + value(n.input_step_s, 's', 2) : 'Último intervalo')
  set('inputNow', value(n?.input_step_rate, 'tok/s', 1))
  set('inputTokens', reading ? number(n.input_done) + ' · ' + number(n.input_reused) : '—')
  const recent = valid(n?.recent_s) && valid(n?.recent_output)
  $('.recent', card).hidden = !recent
  set('recentSpan', recent ? 'Salida · ' + value(n.recent_s, 's', 1) : 'Salida')
  set('recentOut', recent ? value(n.recent_output, 'tok') : '—')
  set('recentRate', recent ? value(n.recent_rate, 'tok/s', 2) : '—')
  set('recentPrompt', recent ? number(n.recent_prompt) + ' · ' + number(n.recent_cached) : '—')
  set('gpu', number(n?.gpu))
  set('process', valid(n?.process_mib) ? number(n.process_mib / 1024, 2) : '—')
  const points = history[i]
  if (!n) points.length = 0
  else if (previous?.nodes[i] && n.version !== previous.nodes[i].version) points.push(null)
  if (n && n.stamp !== previous?.nodes[i]?.stamp) {
    points.push({
      gpu: n.gpu,
      tps: n.tps,
      process_mib: n.process_mib,
      stamp: n.stamp,
      version: n.version,
      phase: n.phase,
      ctx: n.ctx,
      occupied: n.occupied,
      count: n.count,
      active: n.active,
      input_capacity: n.input_capacity,
      input_reused: n.input_reused,
      input_done: n.input_done,
      input_step_rate: n.input_step_rate,
      input_span_rate: n.input_span_rate,
      input_span_s: n.input_span_s,
    })
    while (points.length > 90) points.shift()
  }
  all('.trace path', card).forEach((el, k) =>
    chart(el, points, ['tps', 'gpu', 'process_mib'][k], k === 1 ? 100 : 0),
  )
  set('memoryLabel', n?.unified ? 'Memoria unificada' : 'RAM del equipo')
  set('mem', fraction(n?.used_mib, n?.ram_mib))
  set('assignedLabel', n?.by_process ? 'GPU · suma de procesos' : 'GPU · memoria usada')
  set('assigned', fraction(n?.gpu_mib, speed(n)))
  gauge($('.rail', card), n?.used_mib, n?.ram_mib)
  gauge($('.gpuRail', card), n?.gpu_mib, speed(n))
  set('read', bytes(n?.read))
  set('disk', bytes(n?.disk_read))
  set('cpu', value(n?.cpu, '%') + ' · ' + value(n?.temp, '°C'))
  set('power', value(n?.watts, 'W', 1))
  set(
    'active',
    n && valid(n.active) && state.record
      ? number(n.active) + ' · —'
      : n && valid(n.active)
        ? number(n.active) + '/' + number(n.count) + ' · ' + number(n.queued)
        : '—',
  )
  set('contextLabel', n?.count > 1 ? 'Contexto total · tokens' : 'Contexto · tokens')
  set('context', n?.ctx ? number(n.occupied) + ' / ' + number(n.ctx) : '—')
  set(
    'capacityLabel',
    n?.count > 1 && n.ctx_min * n.count < n.ctx ? 'Sesión más pequeña' : 'Límite por sesión',
  )
  set('taskCapacity', value(n?.ctx_min, 'tok'))
  gauge($('.ctxRail', card), n?.occupied, n?.ctx)
  $('.ctxRail', card).hidden = !valid(n?.occupied) || !n?.ctx
  set('lastRate', value(n?.last_tps, 'tok/s', 1))
  set('lastTokens', valid(n?.last_n) ? value(n.last_n, 'tok') + ' · ' + value(n.last_seconds, 's', 2) : '—')
  $('.lastRate', card).title = valid(n?.last_age) ? 'Hace ' + value(n.last_age, 's') : ''
  set('average', value(n?.decode, 'tok/s', 1))
  set('total', number(n?.generated))
}
function event(i, text, ts) {
  const li = document.createElement('li'),
    time = document.createElement('time'),
    node = document.createElement('strong')
  time.textContent = stampText(ts)
  node.textContent = '0' + (i + 1)
  node.classList.toggle('second', i === 1)
  li.append(time, node, document.createTextNode(text))
  const list = $('#events')
  if (!list.querySelector('time')) list.replaceChildren()
  list.prepend(li)
  while (list.children.length > 24) list.lastElementChild.remove()
}
function changes(i, n, src) {
  const before = previous?.nodes[i]
  if (!n) {
    if (before) event(i, 'Señal interrumpida', src.ts)
    return
  }
  const name = named(n)
  const last = named(before)
  if (name && name !== last) {
    event(i, (last ? last + ' → ' : 'Modelo detectado · ') + name, src.ts)
    if (before || n.phase === 'init') follow = { node: i, start: src.ts }
  } else if (!name && last) {
    event(i, 'El motor ya no anuncia ' + last, src.ts)
  } else if (!before || before.version !== n.version) {
    event(i, before ? 'Proceso nuevo · ' + (name || 'Sin identificar') : labels[n.phase], src.ts)
    if (before) follow = { node: i, start: src.ts }
  } else if (
    (state.record && before.phase !== n.phase) ||
    phases.has(n.phase) !== phases.has(before.phase) ||
    alertStates.has(n.phase) !== alertStates.has(before.phase)
  ) {
    event(i, labels[n.phase] + ' · ' + (name || 'Sin identificar'), src.ts)
  }
}
function drawLinks(links) {
  const notices = []
  for (let i = 0; i < 2; i++) {
    const r = links[i],
      card = $('#link' + i)
    const [tx, rx] = all('span', card)
    tx.textContent = bytes(r?.tx)
    rx.textContent = bytes(r?.rx)
    if (r)
      notices.push(
        'L' +
          (i + 1) +
          ' · ' +
          (r.up === false ? 'Inactivo' : valid(r.speed) ? value(r.speed / 1000, 'Gb/s') : 'Activo'),
      )
  }
  const rdma = links.flatMap((link, index) =>
    link?.rdma ? ['L' + (index + 1) + ' ↑ ' + bytes(link.rdma_tx) + ' ↓ ' + bytes(link.rdma_rx)] : [],
  )
  $('#rdma').hidden = !rdma.length
  $('#rdma').textContent = rdma.length ? 'RDMA · ' + rdma.join(' / ') : ''
  $('#linkHelp').textContent = notices.length
    ? 'Capacidad ' + notices.join('   /   ')
    : links.length
      ? 'Sin señal de interfaz'
      : 'Sin interfaz configurada'
}
function drawUsage(row) {
  const box = $('#stats')
  box.replaceChildren()
  $('#age').textContent = row ? 'Hace ' + value(row.age, 's') : 'Sin muestra'
  const routes = [
    ['agent', 'Hermes'],
    ['ask', 'Pregunta'],
    ['api', 'API'],
  ]
    .map(([kind, label]) => [row?.channels?.[kind], label])
    .filter(([channel]) => channel)
  const details = $('#tokenDetails')
  const listing = $('#channelCounts')
  listing.replaceChildren()
  details.hidden = $('#lastTokens').hidden = !routes.length
  if (routes.length) {
    // Give Hermes a stable place even when other clients send more requests.
    const [main, label] =
      routes[0][1] === 'Hermes' ? routes[0] : routes.reduce((a, b) => (a[0].age <= b[0].age ? a : b))
    $('#tokenTurn').textContent = label + ' · último turno · ' + value(main.age, 's')
    $('#tokensIn').textContent = number(main.latest?.[0])
    $('#tokensOut').textContent = number(main.latest?.[1])
    for (const [channel, title] of routes) {
      const dt = document.createElement('dt')
      dt.textContent = title + ' · ' + number(channel.measured) + '/' + number(channel.n) + ' con datos'
      listing.append(dt)
      for (const [hint, pair] of [
        ['Último', channel.latest],
        ['Suma', channel.total],
      ]) {
        const dd = document.createElement('dd')
        dd.textContent = hint + ' · entrada ' + number(pair?.[0]) + ' · salida ' + number(pair?.[1])
        listing.append(dd)
      }
    }
  } else {
    $('#tokenTurn').textContent = ''
    $('#tokensIn').textContent = $('#tokensOut').textContent = '—'
    details.open = false
  }
  if (!row) {
    const p = document.createElement('p')
    p.textContent = 'Las estadísticas del agente son opcionales.'
    box.append(p)
    return
  }
  for (const s of [
    number(row.n) + (row.n === 1 ? ' operación · ' : ' operaciones · ') + number(row.agents) + ' de Hermes',
    number(row.failures) +
      (row.failures === 1 ? ' fallo · ' : ' fallos · ') +
      number(row.replays) +
      ' en caché',
    'p50 ' + value(row.median, 's', 2) + ' · p95 ' + value(row.p95, 's', 2),
  ]) {
    const p = document.createElement('p')
    p.textContent = s
    box.append(p)
  }
}
function parts() {
  const n = previous?.nodes[state.inspected]
  const text = {
    cooling: value(n?.temp, '°C'),
    gb10: value(n?.gpu, '% GPU'),
    ram: memory(n?.gpu_mib),
    nvme: bytes(n?.disk_read),
    net: 'Interfaz',
  }
  all('[data-anchor]').forEach((btn) => {
    $('span', btn).textContent = text[btn.dataset.anchor]
    btn.setAttribute('aria-pressed', String(btn.dataset.anchor === state.part))
  })
  $('#guide').textContent =
    state.mode === 'parts'
      ? 'Equipo 0' + (state.inspected + 1) + ' · ' + text[state.part]
      : 'Arrastra para girar · Pulsa un equipo para ampliar'
}
let showRPC = false
$('#peerView').onclick = () => {
  showRPC = !showRPC
  if (previous) render(previous)
}
function remote(src, models) {
  const [a, b] = src.nodes
  const box = $('#rpcBox'),
    btn = $('#peerView')
  box.hidden = !src.rpc
  if (!src.rpc) {
    showRPC = false
    return []
  }
  const connected = src.rpc === 'observed'
  if (!connected) showRPC = false
  btn.hidden = !connected
  btn.setAttribute('aria-pressed', String(showRPC))
  btn.textContent = showRPC ? 'Volver a la réplica' : 'Destacar RPC en 02'
  const states = {
    unverified: 'RPC · evidencia incompleta',
    disconnected: 'RPC · sin conexión confirmada',
    pending: 'RPC · falta verificar el motor',
  }
  const net = Number.isInteger(a?.rpc_net) ? 'L' + (a.rpc_net + 1) : 'enlace sin identificar'
  $('#rpcInfo').textContent = connected
    ? 'RPC · ' + net + ' · ' + memory(b.rpc_mib, 2) + ' en 02'
    : states[src.rpc]
  box.dataset.state = connected ? 'ok' : 'alert'
  if (!connected || !models[0]) return []
  if (showRPC) {
    models[0].peers = ['worker']
    models[0].loading = a.phase === 'init'
    models[1] = {
      rpc: true,
      port: 'worker',
      label: 'RPC · ' + models[0].label,
      mib: b.rpc_mib,
      delta: b.rpc_delta,
      gen: { active: !!a.active },
    }
  }
  return Number.isInteger(a.rpc_net) ? [{ net: a.rpc_net, port: 'worker' }] : []
}
function render(src) {
  // A partial sample may have neither adapters nor transfer rates.
  // Never publish a row that can interrupt the 3D animation loop.
  const links = Array.isArray(src.links) ? src.links.slice(0, 2) : [null, null]
  if (isDemo !== null && isDemo !== src.demo) {
    previous = null
    follow = null
    history.forEach((h) => h.splice(0))
    $('#events').replaceChildren()
  }
  isDemo = src.demo
  const badge = $('#status')
  const any = src.nodes.some(Boolean)
  badge.dataset.state = src.recording ? 'demo' : src.demo ? 'demo' : any ? 'live' : 'offline'
  badge.textContent = src.recording ? 'Grabación' : src.demo ? 'Simulación' : any ? 'En directo' : 'Sin señal'
  $('#clock').textContent = stampText(src.ts)
  const models = src.nodes.map((n) =>
    n && named(n)
      ? {
          label: named(n),
          mib: n.process_mib,
          delta: n.delta,
          read: n.read,
          gen: { active: n.active > 0 },
          load_state: valid(n.progress) ? { stage: 'text_model', fraction: n.progress } : null,
        }
      : null,
  )
  const routes = src.recording ? state.record.route(src, models) : remote(src, models)
  const degraded =
    src.rpc && src.rpc !== 'observed' && src.nodes[0] && ['active', 'observed'].includes(src.nodes[0].phase)
  if (previous?.rpc !== src.rpc && previous && src.rpc) event(0, $('#rpcInfo').textContent, src.ts)
  const visible = src.nodes.map((n, i) =>
    i === 0 && degraded ? { ...n, phase: src.rpc === 'disconnected' ? 'no_rpc' : 'unknown_rpc' } : n,
  )
  state.flow = src.nodes.map((n, i) => {
    changes(i, n, src)
    drawNode(i, visible[i], src.demo || src.peer)
    return {
      m: models[i],
      face: visible[i],
      loading: n && phases.has(n.phase) ? labels[n.phase] : null,
      show: !!n,
    }
  })
  updateMap(visible, badge.textContent)
  state.guide =
    follow && src.ts - follow.start < 15
      ? { move: true, node: follow.node, age: src.ts - follow.start }
      : null
  state.row = {
    ts: src.ts,
    nodes: src.nodes.map((n, i) =>
      n
        ? {
            gpu: n.gpu || 0,
            ram: speed(n) / 1024,
            gpu_mib: n.gpu_mib,
            storage: { models: models[i] ? [models[i]] : [] },
          }
        : null,
    ),
    links,
    routes,
  }
  drawLinks(links)
  if (src.recording) state.record.draw(src)
  else drawUsage(src.usage)
  previous = src
  parts()
}
function stale() {
  if (offline) return
  offline = state.offline = true
  const badge = $('#status')
  badge.textContent = isDemo ? 'Simulación detenida' : 'Sin señal'
  badge.dataset.state = 'offline'
  $('#clock').textContent = '—'
  for (let i = 0; i < 2; i++) drawNode(i, null, true)
  updateMap([null, null], badge.textContent)
  $('#rpcBox').hidden = true
  drawLinks([null, null])
  drawUsage(null)
  previous = null
  parts()
}
function playFrame(frames, k) {
  // Rebuild the traces and event journal in recorded order after any jump.
  if (previous !== frames[k - 1]) {
    previous = null
    follow = null
    history.forEach((h) => h.splice(0))
    $('#events').replaceChildren()
    for (let j = 0; j < k; j++) {
      const src = frames[j]
      src.nodes.forEach((n, i) => {
        changes(i, n, src)
        const points = history[i]
        if (previous && previous.nodes[i].version !== n.version) points.push(null)
        points.push(n)
        while (points.length > 90) points.shift()
      })
      previous = src
    }
  }
  render(frames[k])
}
let pending = false
async function poll() {
  if (document.hidden || pending || state.record) return
  pending = true
  const abort = new AbortController()
  const timer = setTimeout(() => abort.abort(), 3500)
  try {
    const resp = await fetch('/sample', { cache: 'no-store', signal: abort.signal, redirect: 'error' })
    if (!resp.ok) throw Error('Muestra interrumpida')
    const src = await resp.json()
    if (src.recording === true && src.demo === false && src.frames?.length === 120) {
      const { playback } = await import('/playback.js')
      state.record = playback(src.frames, { state, playFrame, $, all, number, value, memory })
      offline = state.offline = false
      state.record.start()
      return
    }
    if (
      !valid(src.ts) ||
      typeof src.demo !== 'boolean' ||
      !Array.isArray(src.nodes) ||
      src.nodes.length !== 2
    )
      throw Error('Formato desconocido')
    render(src)
    lastSuccess = performance.now()
    offline = state.offline = false
  } catch {
    if (performance.now() - lastSuccess > 3800 || !lastSuccess) stale()
  } finally {
    pending = false
    clearTimeout(timer)
    if (!state.record) pollTimer = setTimeout(poll, 640)
  }
}
state.inspect = (i, part) => {
  state.inspected = i
  state.part = part
  parts()
  state.lookPart?.(i, part)
}
for (const btn of all('[data-mode]'))
  btn.onclick = () => {
    state.mode = btn.dataset.mode
    for (const other of all('[data-mode]')) other.setAttribute('aria-pressed', String(other === btn))
    if (state.mode === 'parts' && state.closeUp != null) state.inspected = state.closeUp
    state.onSceneMode?.()
    parts()
  }
for (const btn of all('[data-anchor]')) btn.onclick = () => state.inspect(state.inspected, btn.dataset.anchor)
$('#camButton').onclick = () => {
  const hidden = document.body.classList.toggle('hideCam')
  $('#camButton').setAttribute('aria-pressed', String(!hidden))
}
function pause() {
  $('#pause').setAttribute('aria-pressed', String(state.paused))
  $('#pause').textContent = state.paused ? 'Reanudar 3D' : 'Pausa 3D'
}
$('#pause').onclick = () => {
  state.paused = !state.paused
  pause()
}
pause()
setInterval(() => {
  if (!state.record && lastSuccess && performance.now() - lastSuccess > 4000) stale()
}, 500)
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) {
    clearTimeout(pollTimer)
    poll()
  }
})
const options = new URLSearchParams(location.search)
if (options.get('camera') === 'off') $('#camButton').click()
all('[data-mode]')
  .find((btn) => btn.dataset.mode === options.get('mode'))
  ?.click()
poll()
import('/scene.js').catch(() => {
  $('#fallback').hidden = false
})
