// Read from the same sample and history as the node cards. Never query a model.
import { setupCapacityBoard } from './cells.js'

const counter = (x) => Number.isSafeInteger(x) && x >= 0
const valid = Number.isFinite
const phases = new Set(['active', 'observed', 'loaded', 'cpu', 'no_gpu'])
function present(n) {
  return (
    n &&
    phases.has(n.phase) &&
    counter(n.ctx) &&
    n.ctx > 0 &&
    counter(n.occupied) &&
    n.occupied <= n.ctx &&
    valid(n.stamp)
  )
}
export function readContext(node, history) {
  if (!present(node)) return null
  const { ctx: capacity, occupied, stamp } = node
  const rows = []
  let prev = null
  for (let i = history.length - 1; i >= 0; i--) {
    const r = history[i]
    if (
      !present(r) ||
      !counter(node.version) ||
      r.version !== node.version ||
      r.ctx !== capacity ||
      stamp - r.stamp > 60 ||
      (prev === null ? r.stamp !== stamp || r.occupied !== occupied : prev <= r.stamp || prev - r.stamp > 2.5)
    )
      break
    rows.push({ ts: r.stamp, n: r.occupied })
    prev = r.stamp
  }
  if (!rows.length) rows.push({ ts: stamp, n: occupied })
  const reused = node.input_reused
  const done = node.input_done
  const input =
    ['active', 'cpu', 'no_gpu'].includes(node.phase) &&
    node.active === 1 &&
    counter(reused) &&
    counter(done) &&
    counter(node.input_capacity) &&
    node.input_capacity <= capacity &&
    node.input_capacity > 0 &&
    reused + done <= node.input_capacity
  // The slot and the input execution counters can advance in different samples.
  const comparable = input && reused <= occupied
  return {
    capacity,
    occupied,
    rows: rows.reverse(),
    input,
    done: input ? done : null,
    reused: comparable ? reused : 0,
    reuseLabel: input ? reused : null,
    delta: input && node.count === 1 ? occupied - reused - done : null,
  }
}

const $ = (id) => document.getElementById('map' + id)
function put(id, v) {
  const el = $(id)
  const text = String(v ?? '—')
  if (el.textContent !== text) el.textContent = text
}

export function contextView(cards, history, labels, number, value, stampText, named) {
  const box = document.getElementById('contextView')
  const switches = Array.from($('Ports').querySelectorAll('button'))
  const slider = $('Point')
  const opts = new URL(location.href).searchParams
  let snapshot = null,
    origin = 'Esperando señal',
    current = [null, null],
    selected = 0,
    opener = null,
    zoom = false
  const { board, drawBoard } = setupCapacityBoard(
    (k) => $(k === 'board' ? 'Board' : 'Reset'),
    () => snapshot,
  )
  const resize = new ResizeObserver(() => {
    if (box.open) drawBoard()
  })
  resize.observe(board)
  function url(visible) {
    const u = new URL(location.href)
    if (visible) u.searchParams.set('mapa', String(selected + 1))
    else u.searchParams.delete('mapa')
    if (u.href !== location.href) window.history.replaceState(window.history.state, '', u)
  }
  function show(i) {
    selected = i
    slider.value = slider.max
    if (!box.open) {
      opener = document.activeElement
      box.showModal()
    }
    render()
    url(true)
  }
  for (const [i, card] of cards.entries()) {
    const btn = card.querySelector('.ctxOpen')
    btn.setAttribute('aria-label', 'Abrir el mapa 3D del contexto del equipo 0' + (i + 1))
    btn.onclick = () => show(i)
    switches[i].onclick = () => show(i)
  }
  $('Exit').onclick = () => box.close()
  box.addEventListener('close', () => {
    if (box.open) return
    snapshot = null
    url(false)
    if (opener?.matches('button')) opener.focus({ preventScroll: true })
    else cards[selected].querySelector('.ctxOpen').focus({ preventScroll: true })
    opener = null
  })

  let marks = []
  function inspect() {
    const pos = Number(slider.value)
    const mark = marks.length
      ? marks.reduce((a, b) => (Math.abs(a.x - pos) <= Math.abs(b.x - pos) ? a : b))
      : null
    const text = mark
      ? stampText(mark.ts) +
        ' · ' +
        number(mark.n) +
        ' posiciones · ' +
        value((100 * mark.n) / snapshot.capacity, '%', 2)
      : 'Sin muestras'
    slider.setAttribute('aria-valuetext', text)
    put('Readout', text)
    const x = mark ? Math.max(1, Math.min(999, mark.x)) : 0
    $('Cursor').setAttribute('d', mark ? 'M' + x + ' 0V100' : '')
  }
  slider.oninput = inspect
  slider.onkeydown = (e) => {
    if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key) || marks.length < 2) return
    e.preventDefault()
    const forward = e.key === 'ArrowRight' || e.key === 'ArrowUp'
    const t = +slider.value
    const next = forward ? marks.find((m) => m.x > t + 0.5) : marks.findLast((m) => m.x < t - 0.5)
    slider.value = String(next?.x ?? (forward ? 1000 : 0))
    inspect()
  }
  $('Zoom').onclick = () => {
    zoom = !zoom
    $('Zoom').setAttribute('aria-pressed', String(zoom))
    put('Zoom', zoom ? 'Escala completa' : 'Ampliar escala')
    timeline()
  }
  function timeline() {
    const series = snapshot?.rows || []
    const lo = series[0]?.ts,
      span = series.at(-1)?.ts - lo
    const vals = series.map((m) => m.n)
    const min = Math.min(...vals),
      max = Math.max(...vals)
    const pad = Math.max(16, Math.ceil((max - min) * 0.09))
    const lower = zoom && snapshot ? Math.max(0, min - pad) : 0
    const upper = zoom && snapshot ? Math.min(snapshot.capacity, max + pad) : snapshot?.capacity
    put('High', snapshot ? (zoom ? number(upper) : '100 %') : null)
    put('Low', snapshot ? (zoom ? number(lower) : '0 %') : null)
    put(
      'Extent',
      series.length ? number(min) + ' – ' + number(max) + ' pos. · ' + value(span, 's', 1) : 'Sin historial',
    )
    $('Zoom').disabled = !snapshot
    const follow = slider.max === slider.value || !marks.length
    slider.max = span > 0 ? '1000' : '0'
    if (follow) slider.value = slider.max
    slider.disabled = series.length < 2
    marks = series.map((r) => ({ ...r, x: span > 0 ? (1000 * (r.ts - lo)) / span : 1000 }))
    const path = marks
      .map(
        ({ n, x }, i) =>
          (i ? 'L' : 'M') + x.toFixed(3) + ' ' + (98 - (96 * (n - lower)) / (upper - lower)).toFixed(3),
      )
      .join('')
    const single = marks.length === 1
    $('Curve').setAttribute('d', single ? path + 'h-8' : path)
    $('Area').setAttribute('d', marks.length > 1 ? path + 'L1000 98L0 98Z' : '')
    inspect()
  }
  function pace(node) {
    const input = snapshot?.input
    const averaged = input && valid(node.input_span_rate)
    const tps = input
      ? averaged
        ? node.input_span_rate
        : node.input_step_rate
      : snapshot && node.active > 0
        ? node.tps
        : null
    put('RateLabel', input ? 'Entrada · tok/s' : 'Salida · tok/s')
    put('Rate', valid(tps) && tps >= 0 ? number(tps, 1) : null)
    put(
      'Period',
      averaged
        ? 'Media de ' + value(node.input_span_s, 's', 1)
        : valid(tps)
          ? 'Esta muestra'
          : snapshot
            ? 'Sin ritmo actual'
            : 'Sin datos',
    )
  }
  function render() {
    if (!box.open) return
    const node = current[selected]
    snapshot = readContext(node, history[selected])
    const has = !!snapshot
    const n = snapshot?.occupied
    const cap = snapshot?.capacity
    const pct = has ? (100 * n) / cap : null
    const change = snapshot?.delta
    const liveName = named(node)
    const status = labels[node?.phase] || 'Sin señal'
    switches.forEach((b, k) => b.setAttribute('aria-pressed', String(selected === k)))
    put('Source', origin)
    put('Time', valid(node?.stamp) ? stampText(node.stamp) : null)
    put('Name', liveName || 'Equipo 0' + (selected + 1))
    put(
      'Info',
      has
        ? node.count === 1
          ? 'Una sesión'
          : counter(node.count)
            ? number(node.count) + ' sesiones · suma del contexto'
            : 'Muestra del motor'
        : 'Sin contador de ocupación válido',
    )
    put('Phase', node?.phase === 'active' && snapshot?.input ? 'Leyendo entrada' : status)
    put('Used', has ? number(n) : null)
    put(
      'Percent',
      !has ? '' : pct > 99.9 && pct < 100 ? '>99,9 %' : pct > 0 && pct < 0.1 ? '<0,1 %' : value(pct, '%', 1),
    )
    put('Total', has ? 'de ' + number(cap) + ' posiciones' : 'Capacidad pendiente')
    put('Free', has ? number(cap - n) + ' libres' : '')
    const rails = $('Gauge').children
    rails[0].style.width = (pct ?? 0) + '%'
    rails[1].style.width = (has ? (100 * snapshot.reused) / cap : 0) + '%'
    put('Reuse', number(snapshot?.reuseLabel))
    put('Input', number(snapshot?.done))
    put('Gpu', value(node?.gpu, '%'))
    put('Memory', value(node?.process_mib, 'MiB'))
    pace(node)
    $('Empty').hidden = has
    const empty = phases.has(node?.phase) ? 'Ocupación sin medir' : status
    put('Empty', has ? '' : empty)
    put(
      'Cell',
      has
        ? (Number.isInteger(cap / 256)
            ? 'Cada celda representa ' + number(cap / 256) + ' posiciones.'
            : 'Cada celda representa 1/256 del contexto.') + ' Gira la vista.'
        : 'La vista se actualiza al recibir el contador de sesiones.',
    )
    board.setAttribute(
      'aria-label',
      has ? 'Ocupadas ' + number(n) + ' de ' + number(cap) + '. Usa las flechas para girar.' : empty,
    )
    put(
      'Note',
      !has
        ? 'Solo se representa el contexto comunicado por el motor. Un trabajador RPC comparte la carga y carece de un contador de sesiones propio.'
        : snapshot.reuseLabel > n
          ? 'El prefijo comunicado supera la ocupación de esta muestra. Se omite su color hasta que los contadores sean compatibles.'
          : change
            ? 'La entrada y la ocupación difieren en ' +
              number(Math.abs(change)) +
              ' posiciones. Los contadores se actualizan por lotes.'
            : snapshot.input
              ? 'Los datos de entrada corresponden a la única sesión activa. La ocupación incluye las posiciones conservadas en las demás sesiones.'
              : 'La reutilización y el procesado se muestran durante la lectura de entrada. El motor puede conservar posiciones en reposo.',
    )
    timeline()
    drawBoard()
  }
  if (opts.getAll('mapa').length === 1 && /^[12]$/.test(opts.get('mapa'))) show(+opts.get('mapa') - 1)
  return (nodes, source) => {
    current = nodes
    origin = source
    render()
  }
}
