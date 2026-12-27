// Recorded counters only. Orientation can change between samples. No extrapolation of tokens.
function mountVisionTrace(host) {
  const ui = host.shadowRoot || host.attachShadow({ mode: 'open' })
  const data = __SAMPLES__
  const style = __STYLES__
  ui.innerHTML = `<style>${style}</style>
    <div class="surface" lang="es">
      <header>
        <div class="brand"><svg viewBox="0 0 42 46" aria-hidden="true">
          <path d="M21 2 40 12 21 22 2 12Z" fill="#95ecda"/><path d="M2 16 21 26 40 16V23L21 33 2 23Z" fill="#50b9c9"/>
          <path d="M2 27 21 37 40 27V34L21 44 2 34Z" fill="#54799b"/></svg>
          <div>Hermes Evolution <span>DGX Spark</span></div></div>
        <div class="source"><span></span>Captura real · 962 muestras</div>
      </header>
      <section class="title"><div><h1>Visión a 256k</h1><p>Qwen3-VL-4B · Una secuencia · KV Q8_0</p></div>
       <div class="state"><span id="phase"></span><b id="num"></b></div></section>
      <section class="grid">
        <article class="card viz">
          <div class="vizTop"><span>Mapa del contexto</span><button id="reset" title="Restablecer el punto de vista" aria-label="Restablecer el punto de vista">↺ Vista</button></div>
          <div class="base">
            <canvas tabindex="0" role="img" aria-label="Modelo tridimensional del contexto. Arrastra o usa las flechas para girar." id="board"></canvas>
          </div>
          <div class="key"><span class="reused">Reutilizado</span><span class="loaded">Resto ocupado</span><span class="empty">Libre</span></div>
          <div class="legend">Una celda representa 1.024 posiciones. Puedes girar la vista.</div>
        </article>
        <article class="card measures">
          <div class="label">Ocupación del contexto</div>
          <div class="digits"><strong id="used"></strong><span id="percent"></span></div>
          <div class="capLine"><span>de 262.144 posiciones</span><span id="free"></span></div>
          <div class="bar"><i id="fill"></i><b id="saved"></b><span></span></div>
          <div class="old"><span>↑</span> 32.768 · límite anterior</div>
          <div class="facts">
            <div><small>Reutilizados</small><strong id="cache"></strong><span>tokens de entrada</span></div>
            <div><small>Procesados</small><strong id="processed"></strong><span>tokens nuevos</span></div>
            <div><small id="paceKind">Velocidad de entrada</small><strong id="pace"></strong><span id="span"></span></div>
            <div><small>Uso de la GPU</small><strong id="gpu"></strong><span>conjunto del equipo</span></div>
          </div>
          <div class="allocated"><span>Memoria GPU del proceso</span><b id="mem"></b></div>
        </article>
      </section>
      <section class="card deck" aria-label="Controles de la grabación">
        <div class="transport">
          <button type="button" class="play" id="play"><span>▶</span> Reproducir</button>
          <output id="time" aria-live="off"></output>
          <div class="group"><button id="previous" aria-label="Muestra anterior">‹</button><button id="next" aria-label="Muestra siguiente">›</button>
          <select aria-label="Velocidad de reproducción" id="speed"><option value="1">1×</option><option value="4">4×</option><option value="16" selected>16×</option><option value="48">48×</option></select></div>
        </div>
        <div class="scale"><span>Ocupación</span><span>32k</span><span id="counter"></span></div>
        <div class="timeline" id="timeline">
          <canvas id="chart" aria-hidden="true"></canvas>
          <div id="cursor"><i></i></div>
          <input id="seek" type="range" min="0" max="961" step="1" aria-label="Muestra de la grabación"/>
        </div>
        <div class="marks" aria-label="Momentos de la medición">
          <button data-index="0">Inicio</button><button data-index="105">Prueba corta</button>
          <button data-index="145">Entrada larga</button><button data-index="156">Supera 32k</button><button data-index="355">Mitad</button>
          <button data-index="760">88 %</button><button data-index="951">Respuesta</button><button data-index="961">Final</button>
        </div>
      </section>
      <section class="notes">
        <div><h2>Qué está midiendo</h2><p id="explain"></p></div>
        <div><h2>Resultado de la entrada larga</h2><p>El motor aceptó <b>262.048 tokens</b> con 96 reservados y respondió en 406,16 s. Acertó el color y <b>dos de tres referencias</b>. Falló la central.</p></div>
      </section>
      <details><summary>Cómo leer los contadores</summary>
        <p>La grabación incluye un primer envío de 35.584 tokens y el envío largo. El motor ya tenía contenido al empezar. El tamaño de la reserva de GPU se mantuvo estable en las 962 muestras. Cada celda representa una fracción de la secuencia, sin correspondencia con una dirección física. Una celda con datos parciales se llena en proporción.</p>
        <p>La lectura media usa hasta 12 s de la misma entrada, con un mínimo de dos segundos y tres muestras. La GPU refleja todos los procesos del equipo. Los contadores de la petición se muestran solo mientras está activa. El motor puede marcar posiciones en uso antes de procesar un bloque entero y mantenerlas al quedar libre. La captura por intervalos puede omitir los últimos tokens de salida.</p>
        <p>La primera respuesta consumió 21 tokens. La segunda consumió 15 y reutilizó 17.692 de la entrada. En ambos casos se usa la respuesta completa del servidor para estos totales. La escala temporal de la gráfica procede de los instantes medidos.</p>
      </details>
    </div>`
  const get = (id) => ui.getElementById(id)
  const num = new Intl.NumberFormat('es-ES', { useGrouping: true }).format
  const decimal = new Intl.NumberFormat('es-ES', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
    .format
  const stamps = data.map((r) => r[0] / 1e6)
  const end = data.length - 1,
    duration = stamps[end]
  const clamp = (x, low, hi) => Math.min(hi, Math.max(low, x))
  const stamp = (seconds) =>
    String(Math.floor(seconds / 60)).padStart(2, '0') +
    ':' +
    String(Math.floor(seconds % 60)).padStart(2, '0') +
    ',' +
    (Math.floor(seconds * 10) % 10)
  // At each measured instant, keep only the current request with unchanged reuse count.
  const pace = []
  let mark = 0
  for (let i = 0; i < data.length; i++) {
    const r = data[i]
    if (!r[3] || r[10] > 0) {
      mark = i + 1
      pace.push(null)
      continue
    }
    if (i === 0 || r[4] || data[i - 1][8] !== r[8] || data[i - 1][9] > r[9]) mark = i
    while (stamps[i] - stamps[mark] > 12) mark++
    const dt = stamps[i] - stamps[mark]
    pace.push(i >= mark + 2 && dt >= 2 ? { rate: (r[9] - data[mark][9]) / dt, seconds: dt } : null)
  }
  let index = 760,
    running = false,
    raf = 0,
    origin = 0,
    start = 0,
    speed = 16
  let yaw = -0.65,
    pitch = 0.67,
    drag = null
  function painter(id) {
    const c = get(id),
      box = c.getBoundingClientRect()
    if (box.width < 2 || box.height < 2) return null
    const scale = Math.min(2, window.devicePixelRatio || 1)
    const w = Math.round(box.width * scale),
      h = Math.round(box.height * scale)
    if (c.width !== w || c.height !== h) {
      c.width = w
      c.height = h
    }
    const ctx = c.getContext('2d')
    if (!ctx) return null
    ctx.setTransform(scale, 0, 0, scale, 0, 0)
    ctx.clearRect(0, 0, box.width, box.height)
    return [ctx, box.width, box.height]
  }

  function drawBoard() {
    const view = painter('board')
    if (!view) return
    const [ctx, w, h] = view
    const cs = Math.cos(yaw),
      sn = Math.sin(yaw),
      cp = Math.cos(pitch),
      sp = Math.sin(pitch)
    const extent = (Math.abs(sn) + Math.abs(cs)) * 8.42
    const k = Math.min(w / (2 * extent + 1.6), h / (2 * extent * sp + 2 * cp + 1.4))
    const project = (x, y, z) => [
      w / 2 + (x * cs - y * sn) * k,
      h / 2 + ((x * sn + y * cs) * sp - (z - 0.35) * cp) * k,
    ]
    function face(points, fill, line = null) {
      ctx.beginPath()
      for (const [j, p] of points.entries()) {
        const [x, y] = p
        if (j) ctx.lineTo(x, y)
        else ctx.moveTo(x, y)
      }
      ctx.closePath()
      ctx.fillStyle = fill
      ctx.fill()
      if (line) {
        ctx.strokeStyle = line
        ctx.lineWidth = 0.65
        ctx.stroke()
      }
    }
    const slab = (lo, hi, z) => [
      project(lo, lo, z),
      project(hi, lo, z),
      project(hi, hi, z),
      project(lo, hi, z),
    ]
    ctx.save()
    ctx.shadowColor = '#040815'
    ctx.shadowBlur = 22
    ctx.shadowOffsetY = 11
    face(slab(-8.35, 8.35, -0.28), '#0c1825')
    ctx.restore()
    for (let i = 0; i < 5; i++) face(slab(-8.34, 8.34, -0.26 + i * 0.06), i === 2 ? '#378a90' : '#1c3443')
    face(slab(-8.33, 8.33, 0), '#0b1720', '#658194')
    const occupied = data[index][7],
      reused = data[index][8]
    // Back-to-front order for the orthographic view. Each cell has full XY footprint.
    const cells = Array.from({ length: 256 }, (_, i) => ({
      i,
      x: (i % 16) - 7.5,
      y: Math.floor(i / 16) - 7.5,
    }))
    for (const c of cells) c.depth = c.x * sn + c.y * cs
    cells.sort((a, b) => a.depth - b.depth)
    const palette = [
      ['#243748', '#132538', '#0c1a28', '#3a5064'],
      ['#49cdbd', '#118e92', '#146975', '#a1fff1'],
      ['#f8aa68', '#c56836', '#984b2c', '#ffe2ab'],
    ]
    for (const { i, x, y } of cells) {
      const frac = clamp(occupied / 1024 - i, 0, 1)
      const shared = clamp(reused / 1024 - i, 0, 1)
      const x0 = x - 0.435,
        x1 = x + 0.435,
        y0 = y - 0.435,
        y1 = y + 0.435
      const top = 0.095 + frac * 0.76
      const nearX = sn > 0 ? x1 : x0,
        nearY = cs > 0 ? y1 : y0
      const topFace = (a, b) => [
        project(a, y0, top),
        project(b, y0, top),
        project(b, y1, top),
        project(a, y1, top),
      ]
      const theme = palette[!frac ? 0 : shared >= frac ? 2 : 1]
      face(
        [project(nearX, y0, 0), project(nearX, y1, 0), project(nearX, y1, top), project(nearX, y0, top)],
        theme[1],
      )
      face(
        [project(x0, nearY, 0), project(x1, nearY, 0), project(x1, nearY, top), project(x0, nearY, top)],
        theme[2],
      )
      face(topFace(x0, x1), palette[0][0], palette[0][3])
      if (frac > 0) {
        // The last cell is partial. A reused prefix can end inside a cell.
        if (shared > 0) face(topFace(x0, x0 + 0.87 * shared), palette[2][0], palette[2][3])
        if (frac > shared) {
          const level = (x + y + 16) * 0.85
          face(
            topFace(x0 + 0.87 * shared, x0 + 0.87 * frac),
            'rgb(' +
              Math.round(93 - level) +
              ',' +
              Math.round(226 - level) +
              ',' +
              Math.round(210 - level * 0.7) +
              ')',
            palette[1][3],
          )
        }
      }
    }
    get('board').dataset.occupied = String(occupied)
    get('board').dataset.reused = String(reused)
  }
  function drawChart() {
    const view = painter('chart')
    if (!view) return
    const [ctx, w, h] = view
    const y = (n) => (h - 9) * (1 - n) + 4.5
    for (const level of [0.25, 0.5, 0.75]) {
      ctx.strokeStyle = '#253341'
      ctx.beginPath()
      ctx.moveTo(0, y(level))
      ctx.lineTo(w, y(level))
      ctx.stroke()
    }
    const track = new Path2D()
    for (let i = 0; i < data.length; i++) {
      const left = (w * stamps[i]) / duration
      if (i) track.lineTo(left, y(data[i - 1][7] / data[i - 1][6]))
      track.lineTo(left, y(data[i][7] / data[i][6]))
    }
    const shape = new Path2D(track)
    shape.lineTo(w, h)
    shape.lineTo(0, h)
    shape.closePath()
    const shade = ctx.createLinearGradient(0, 0, 0, h)
    shade.addColorStop(0, '#52dec470')
    shade.addColorStop(1, '#52dec412')
    ctx.fillStyle = shade
    ctx.fill(shape)
    ctx.lineWidth = 1.65
    ctx.strokeStyle = '#64dbce'
    ctx.stroke(track)
    ctx.setLineDash([5, 4])
    ctx.strokeStyle = '#f8b56e'
    ctx.lineWidth = 1
    ctx.beginPath()
    ctx.moveTo(0, y(0.125))
    ctx.lineTo(w, y(0.125))
    ctx.stroke()
    ctx.setLineDash([])
  }

  const marks = Array.from(ui.querySelectorAll('[data-index]'))
  const say = (key, v) => {
    get(key).textContent = v
  }
  function show(next) {
    const from = data[index]
    index = clamp(next, 0, end)
    const [, mib, gpu, active, change, , cap, used, reuse, processed, n, out, step] = data[index]
    const fraction = (100 * used) / cap
    const generation = n > 0
    const phase = !active ? 'En reposo' : generation ? 'Respuesta' : change ? 'Nueva entrada' : 'Leyendo'
    say('phase', phase)
    say('num', index < 105 ? 'Antes de la prueba' : index < 144 ? 'Entrada de 35.584' : 'Entrada de 262.048')
    say('used', num(used))
    say('percent', fraction > 99.9 && fraction < 100 ? '> 99,9 %' : decimal(fraction) + ' %')
    say('free', num(cap - used) + ' libres')
    get('fill').style.width = fraction + '%'
    get('saved').style.width = (100 * reuse) / cap + '%'
    say('cache', active ? num(reuse) : '—')
    say('processed', active ? num(processed) : '—')
    say('paceKind', generation ? 'Salida · tok/s' : 'Entrada · tok/s')
    say('pace', generation && out != null ? decimal(out) : pace[index] ? decimal(pace[index].rate) : '—')
    say(
      'span',
      generation
        ? num(n) + ' tokens medidos'
        : pace[index]
          ? 'media de ' + decimal(pace[index].seconds) + ' s'
          : active
            ? 'midiendo…'
            : 'sin petición activa',
    )
    say('gpu', num(gpu) + ' %')
    say('mem', num(mib) + ' MiB')
    say('time', stamp(stamps[index]) + ' / ' + stamp(duration))
    say('counter', num(index + 1) + ' / ' + num(data.length))
    get('seek').value = String(index)
    get('seek').setAttribute(
      'aria-valuetext',
      stamp(stamps[index]) + ' · ' + num(used) + ' posiciones ocupadas · ' + phase,
    )
    get('cursor').style.left = (100 * stamps[index]) / duration + '%'
    get('cursor').style.setProperty('--pos', fraction + '%')
    get('previous').disabled = index === 0
    get('next').disabled = index === end
    for (const button of marks) button.setAttribute('aria-pressed', String(+button.dataset.index === index))
    const text = !active
      ? index < 105
        ? 'El servidor ya está en memoria. Conserva posiciones de una petición anterior y no está generando tokens.'
        : index < 144
          ? 'Terminó la lectura corta. El proceso conserva posiciones mientras espera la siguiente petición.'
          : 'Tras responder, el motor dejó ' +
            num(used) +
            ' posiciones ocupadas. Los datos de la petición ya no se publican en la sesión.'
      : generation
        ? 'El motor ya está respondiendo. Esta muestra registra ' +
          num(n) +
          ' tokens de salida. El total final procede del recibo de la petición.'
        : change
          ? 'Inicio de otra petición. El contador de ocupación puede contener posiciones de la anterior hasta que avance la lectura.'
          : 'Último intervalo de lectura · ' +
            (step === null ? 'sin dato' : decimal(step) + ' tok/s') +
            '. ' +
            (step === 0
              ? 'El contador avanza por bloques. En este intervalo no cambió.'
              : 'El ritmo medio atenúa los saltos entre bloques.') +
            (used > 32768 ? ' La ocupación ya supera el límite anterior.' : '')
    const rest = used - reuse - processed
    const balance =
      active && !change && !generation && rest > 0
        ? ' Hay ' + num(rest) + ' posiciones ocupadas que aún no figuran como procesadas ni reutilizadas.'
        : ''
    say('explain', text + balance)
    if (from[7] !== used || from[8] !== reuse || !get('board').dataset.occupied) drawBoard()
  }
  function before(seconds) {
    let lo = 0,
      hi = end + 1
    while (lo + 1 < hi) {
      const m = (lo + hi) >> 1
      if (stamps[m] <= seconds) lo = m
      else hi = m
    }
    return lo
  }
  function pause() {
    running = false
    cancelAnimationFrame(raf)
    get('play').innerHTML = index === end ? '<span>↺</span> Repetir' : '<span>▶</span> Reproducir'
  }
  function tick(now) {
    if (!running) return
    const t = origin + ((now - start) * speed) / 1000
    const next = before(t)
    if (next !== index) show(next)
    if (t >= duration) {
      pause()
      return
    }
    raf = requestAnimationFrame(tick)
  }
  function play() {
    if (index === end) show(0)
    running = true
    origin = stamps[index]
    start = performance.now()
    get('play').innerHTML = '<span>Ⅱ</span> Pausar'
    raf = requestAnimationFrame(tick)
  }
  function skip(i) {
    show(i)
    pause()
  }
  for (const button of marks) button.onclick = () => skip(+button.dataset.index)
  get('play').onclick = () => (running ? pause() : play())
  get('previous').onclick = () => skip(index - 1)
  get('next').onclick = () => skip(index + 1)
  get('speed').onchange = () => {
    speed = Number(get('speed').value)
    if (running) {
      origin = stamps[index]
      start = performance.now()
    }
  }
  get('seek').oninput = (e) => skip(+e.target.value)
  const board = get('board')
  function orbit(dx, dy) {
    yaw += dx
    pitch = clamp(pitch + dy, 0.32, 1.42)
    drawBoard()
  }
  board.onpointerdown = (e) => {
    if (e.button !== 0) return
    board.setPointerCapture(e.pointerId)
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY }
  }
  board.onpointermove = (e) => {
    if (!drag || drag.id !== e.pointerId) return
    orbit((e.clientX - drag.x) * 0.011, (e.clientY - drag.y) * 0.009)
    drag.x = e.clientX
    drag.y = e.clientY
  }
  board.onlostpointercapture = () => {
    drag = null
  }
  board.onkeydown = (e) => {
    const v = { ArrowRight: [0.15, 0], ArrowLeft: [-0.15, 0], ArrowUp: [0, 0.11], ArrowDown: [0, -0.11] }[
      e.key
    ]
    if (v) {
      e.preventDefault()
      orbit(...v)
    }
  }
  get('reset').onclick = () => {
    yaw = -0.65
    pitch = 0.67
    drawBoard()
  }
  const size = new ResizeObserver(() => {
    drawBoard()
    drawChart()
  })
  size.observe(board)
  size.observe(get('chart'))
  const hide = () => {
    if (document.hidden) pause()
  }
  document.addEventListener('visibilitychange', hide)
  show(index)
  drawChart()
  return () => {
    pause()
    size.disconnect()
    document.removeEventListener('visibilitychange', hide)
    ui.replaceChildren()
  }
}
