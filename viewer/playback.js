// Time and measurements in this module always come from the offline recording.
export function playback(frames, { state, playFrame, $, all, number, value, memory }) {
  const seek = $('#seek')
  const play = $('#play')
  const last = frames.length - 1
  const steps = all('[data-jump]')
  const gib = (bytes) => memory(bytes / (1024 * 1024), 2)
  const seconds = (t) => value(t, 's', 2)
  let current = 0
  let base = 0
  let timer
  const x = (f) => ((1000 * f.ts) / frames[last].ts).toFixed(2)
  function outline(i) {
    // A horizontal segment holds the last sample until the next observation.
    // Leave a gap when the process itself is absent.
    let path = ''
    let previous = null
    for (const f of frames) {
      const n = f.nodes[i]
      if (Number.isFinite(n.process_mib)) {
        const y = (50 - (48 * n.process_mib) / 20480).toFixed(2)
        path += previous === n.version ? 'H' + x(f) + 'V' + y : 'M' + x(f) + ',' + y
        previous = n.version
      } else previous = null
    }
    return path
  }
  function move(k) {
    current = k
    for (const attr of ['x1', 'x2']) $('#playhead').setAttribute(attr, x(frames[k]))
    seek.value = String(k)
    seek.setAttribute('aria-valuetext', seconds(frames[k].ts))
    $('#elapsed').textContent = number(frames[k].ts, 2) + ' / ' + seconds(frames[last].ts)
    steps.forEach((btn, i) => {
      if (+btn.dataset.jump <= k && (!steps[i + 1] || +steps[i + 1].dataset.jump > k))
        btn.setAttribute('aria-current', 'step')
      else btn.removeAttribute('aria-current')
    })
    playFrame(frames, k)
  }
  function stop() {
    clearTimeout(timer)
    controls.pause = true
    play.textContent = current === last ? 'Repetir' : 'Reproducir'
  }
  function select(k) {
    stop()
    move(k)
    if (k === last) play.textContent = 'Repetir'
    else play.textContent = 'Reproducir'
  }
  function tick() {
    if (current === last || document.hidden) return stop()
    const time = performance.now() - base
    let k = current
    while (k < last && frames[k + 1].ts * 1000 <= time) k++
    if (k !== current) move(k)
    if (current === last) return stop()
    timer = setTimeout(tick, Math.max(1, frames[current + 1].ts * 1000 + base - performance.now()))
  }
  function toggle() {
    if (!controls.pause) return stop()
    if (current === last) move(0)
    controls.pause = false
    play.textContent = 'Pausar'
    base = performance.now() - frames[current].ts * 1000
    tick()
  }
  const controls = {
    pause: true,
    start() {
      document.title = 'Hermes Evolution · Grabación 4B → 35B'
      $('h1 small').textContent = 'ARCHIVO · 4B → 35B'
      $('#journal small').textContent = 'Hasta este instante'
      $('#agent').hidden = true
      $('#loadHistory .mainMemory').setAttribute('d', outline(0))
      $('#loadHistory .peerMemory').setAttribute('d', outline(1))
      for (const field of all('.node dl dd')) {
        const hidden = !field.matches('.read,.disk,.cpu,.power,.active,.gain')
        field.hidden = field.previousElementSibling.hidden = hidden
      }
      for (const id of ['#playback', '#reading', '#clipHelp', '#rpcBox']) $(id).hidden = false
      $('#peerView').hidden = true
      seek.max = String(last)
      seek.oninput = () => select(seek.valueAsNumber)
      play.onclick = toggle
      steps.forEach((btn) => {
        btn.onclick = () => select(+btn.dataset.jump)
      })
      document.addEventListener('visibilitychange', () => {
        if (document.hidden) stop()
      })
      const when = new URLSearchParams(location.search).get('at')
      if (when && /^\d{1,2}(\.\d{1,3})?$/.test(when) && Number(when) <= frames[last].ts) {
        const distance = (f) => Math.abs(Math.round(f.ts * 1000) - Math.round(Number(when) * 1000))
        const nearest = frames.reduce((a, b) => (distance(a) <= distance(b) ? a : b))
        select(frames.indexOf(nearest))
      } else {
        move(0)
        if (!state.paused) toggle()
      }
    },
    route(src, models) {
      const [a, b] = models
      b.rpc = true
      b.port = 'worker'
      const connected = src.linked
      $('#rpcBox').dataset.state = connected ? 'ok' : ''
      $('#rpcInfo').textContent = connected
        ? 'RPC · L1 · ' + memory(b.mib, 2) + ' en 02'
        : 'RPC · sin ruta observada'
      if (!a || !connected) return []
      a.peers = ['worker']
      a.loading = src.nodes[0].phase === 'init'
      b.gen.active = a.gen.active
      return [{ net: 0, port: 'worker' }]
    },
    draw(src) {
      const load = src.load
      const [a, b] = src.nodes
      all('.node .gain').forEach((el, i) => {
        const delta = src.nodes[i].delta
        el.textContent = (delta > 0 ? '+' : '') + value(delta, 'MiB')
      })
      $('#clipLocal').textContent = memory(a.process_mib, 2)
      $('#clipRemote').textContent = memory(b.process_mib, 2)
      $('#clipModel').textContent = load ? load.size + 'B' : ''
      $('#remainder').textContent = load ? gib(load.pending_bytes) : 'Sin motor'
      $('#remainder').title = load ? value(load.pending_bytes, 'bytes') : ''
      $('#whyRead').textContent = load ? 'pendientes hasta la señal de carga' : 'A la espera del proceso'
      $('#readMeter i').style.width = (load ? (100 * load.pending_bytes) / load.at_load_bytes : 0) + '%'
      $('#readCurrent').textContent = load
        ? gib(load.at_load_bytes - load.pending_bytes) + ' de ' + gib(load.at_load_bytes) + ' leídos'
        : ''
      $('#readDetails').textContent = load?.later_bytes
        ? '+' + value(load.later_bytes / 1048576, 'MiB', 2) + ' tras la señal'
        : Number.isFinite(a.progress)
          ? 'Pesos · ' + number(a.progress * 100, 1) + ' %'
          : load
            ? 'Carga medida · ' + seconds((load.loaded_ms - load.start_ms) / 1000)
            : ''
      state.guide = null
      if (load) {
        state.flow[0].readBudget = load.at_load_bytes
        state.flow[0].remaining = load.pending_bytes
        const elapsed = src.ts * 1000 - load.start_ms
        const duration = load.loaded_ms - load.start_ms
        state.guide = { move: true, node: 0, step: Math.min(1, elapsed / duration), split: true }
      }
    },
  }
  return controls
}
