// Standalone and embedded modes share the same measurements, geometry and controls.
function mountReuseStudy(host) {
  const ui = host.shadowRoot || host.attachShadow({ mode: 'open' })
  const values = __MEASURES__
  const style = __STYLES__
  ui.innerHTML =
    '<style>' +
    style +
    '</style>' +
    `
   <div class="surface" lang="es">
    <header>
      <div class="brand"><svg viewBox="0 0 42 46" aria-hidden="true">
        <path d="M21 2 40 12 21 22 2 12Z" fill="#95ecda"/><path d="M2 16 21 26 40 16V23L21 33 2 23Z" fill="#50b9c9"/>
        <path d="M2 27 21 37 40 27V34L21 44 2 34Z" fill="#54799b"/></svg>
        <div>Hermes Evolution <span>DGX Spark</span></div></div>
      <span class="source">Ensayo registrado · 15 peticiones</span>
    </header>
    <div class="hero">
      <div>
        <h1>¿Cuánto se vuelve a leer?</h1>
        <p>Qwen3-VL-4B · 262.144 posiciones · Una secuencia · KV Q8_0</p>
      </div>
      <div id="sizes" role="group" aria-label="Entrada inicial en tokens"></div>
    </div>
    <section class="summary" aria-label="Misma pregunta antes y después">
      <div class="comparison">
        <h2>Después de cambiar de tarea</h2>
        <strong id="difference"></strong>
        <p id="returnInfo"></p>
      </div>
      <div class="skip">
        <h2>Caché adicional de estados</h2>
        <strong id="warning"></strong>
        <p id="ramInfo"></p>
      </div>
    </section>
    <section class="turns" id="list">
      <div class="top">
        <h2>Elige una petición</h2>
        <div class="key"><span class="old">Reutilizados</span><span class="fresh">Nuevos</span></div>
      </div>
      <div class="grid columns" aria-hidden="true"><span>Paso</span><span>Proporción de entrada</span><span>Reutilizados</span><span>Primer texto</span><span>Total</span><span>Respuesta</span></div>
      <div id="steps" role="group" aria-label="Peticiones en su orden de envío"></div>
      <div id="offer" class="row">
        <p>Captura real de la secuencia de 256k · Incluye el cambio de imagen y el regreso al documento.</p>
        <button id="launchTape" type="button" aria-controls="film">▶ Reproducir en 3D</button>
      </div>
    </section>
    <section class="turns" id="film" hidden aria-labelledby="filmTitle">
      <div class="top">
        <h2 id="filmTitle">Carga de 256k y regreso al documento</h2>
        <button id="exitTape" type="button">Volver a la tabla</button>
      </div>
      <div class="top transport">
        <div class="row">
          <button type="button" id="run">▶ Reproducir</button>
          <label for="speed">Ritmo</label>
          <select id="speed">
            <option value="40">×40</option>
            <option value="10">×10</option>
            <option value="1">×1</option>
          </select>
          <span id="pace"></span>
        </div>
        <div class="stamp"><strong id="stamp"></strong><span id="endAt"></span></div>
      </div>
      <div id="signal">
        <svg viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">
          <path d="M0 50H1000" stroke="#43586b" stroke-dasharray="4 5"></path>
          <path id="mount" fill="none" stroke="#64ddcd" stroke-width="2.1" vector-effect="non-scaling-stroke"></path>
          <path id="loadLine" fill="none" stroke="#96acd9" stroke-width="1" vector-effect="non-scaling-stroke"></path>
          <path id="mark" fill="none" stroke="#ffb477" stroke-width="1.5" vector-effect="non-scaling-stroke"></path>
        </svg>
        <input type="range" min="0" max="1" step="1" id="frame" aria-label="Muestra de la captura">
      </div>
      <div class="top">
        <div class="key"><span class="fresh">Contexto · 262.144</span><span class="usage">GPU · 100 %</span></div>
        <div id="ordinal"></div>
      </div>
      <div class="jump" role="group" aria-label="Saltar a una observación"></div>
      <p>El reloj toma la primera muestra activa como origen. Durante el cambio se reproduce a velocidad real. Puedes pausar y usar las flechas para avanzar muestra a muestra.</p>
    </section>
    <div class="detail">
      <section class="volume">
        <div class="top"><h2 id="boardTitle">Entrada en el contexto</h2><button id="reset" type="button" aria-label="Restablecer el ángulo">↺ Vista</button></div>
        <canvas id="board" tabindex="0" role="img"></canvas>
        <div class="key"><span id="keyOld" class="old">Reutilizados</span><span id="keyNew" class="fresh">Nuevos</span><span id="keyRest" class="rest">Fuera de la entrada</span></div>
        <p>Una celda representa 1.024 posiciones. Puedes girar el mapa.</p>
      </section>
      <section class="metrics" id="standard" aria-live="polite">
        <div class="top"><h2 id="operation"></h2><span id="exact"></span></div>
        <div class="quantity"><b id="input"></b><span>tokens de entrada</span></div>
        <dl>
          <div><dt>Reutilizados</dt><dd id="cached"></dd></div>
          <div><dt>Nuevos</dt><dd id="new"></dd></div>
          <div><dt>Primer texto</dt><dd id="first"></dd></div>
          <div><dt>Duración total</dt><dd id="seconds"></dd></div>
          <div><dt>Salida</dt><dd id="reply"></dd></div>
          <div><dt>Reserva de salida</dt><dd id="budget"></dd></div>
        </dl>
        <p id="purpose"></p>
      </section>
      <section id="instant" hidden>
        <div class="top">
          <h2 id="instantName"></h2>
          <span id="phase"></span>
        </div>
        <div class="quantity"><b id="observed"></b><span>posiciones ocupadas</span></div>
        <dl>
          <div><dt>Prefijo reutilizado</dt><dd id="shared"></dd></div>
          <div><dt>Entrada procesada</dt><dd id="read"></dd></div>
          <div><dt>Salida acumulada</dt><dd id="sent"></dd></div>
          <div><dt>Ritmo de salida</dt><dd id="outRate"></dd></div>
          <div><dt>GPU del motor</dt><dd id="allocated"></dd></div>
          <div><dt>Memoria en uso · nodo</dt><dd id="ram"></dd></div>
          <div><dt>Actividad GPU</dt><dd id="gpu"></dd></div>
          <div><dt>Temperatura y potencia GPU</dt><dd id="power"></dd></div>
        </dl>
        <p>La memoria del proceso se solapa con la del nodo. La GPU incluye otros procesos. El ritmo puede quedar sin muestra en una respuesta breve.</p>
      </section>
    </div>
    <footer>
      <p>Las barras muestran la proporción reutilizada dentro de cada entrada. El mapa representa tokens de entrada sobre la capacidad de la sesión. La salida se cuenta aparte.</p>
      <p>El cliente reenvió la entrada en cada paso. Los tiempos se miden desde el envío de la petición. Cada resultado corresponde a un único intento. La primera lectura puede reutilizar datos anteriores.</p>
    </footer>
   </div>`
  const get = (id) => ui.getElementById(id)
  const put = (id, t) => {
    const el = get(id)
    if (el.textContent !== t) el.textContent = t
  }
  const numbers = [0, 1, 3].map(
    (d) =>
      new Intl.NumberFormat('es-ES', {
        useGrouping: true,
        minimumFractionDigits: d,
        maximumFractionDigits: d,
      }).format,
  )
  const [whole, one, three] = numbers
  const duration = (n) => (n < 1000 ? '<0,001 s' : three(n / 1e6) + ' s')
  const percent = (r) => {
    const pct = (100 * r.cached) / r.input_tokens
    if (pct > 0 && pct < 0.1) return '<0,1 %'
    if (pct < 100 && pct > 99.9) return '>99,9 %'
    return one(pct) + ' %'
  }
  const names = ['Leer', 'Repetir', 'Centro', 'Cambiar', 'Volver']
  const notes = [
    'Registro, imagen y petición de los tres códigos y el color. Los cuatro campos deben coincidir en el orden solicitado.',
    'Se volvió a enviar la petición inicial sin intervenciones. La velocidad y el acierto se comprueban por separado.',
    'El registro y la imagen se mantienen. La pregunta final pide únicamente el código del centro.',
    'Una imagen distinta, sin el registro. La tarea consistía en identificar un color.',
    'Se volvió a enviar la petición del paso 3 sin modificarla. Compara los tokens reutilizados y el tiempo hasta el primer texto.',
  ]
  let size = 0,
    step = 4,
    alive = true
  const tape = __TAPE__
  let viewing = false,
    frame = 0,
    ticking = false,
    anim = 0
  const selected = () => values[size][step]
  const { board, drawBoard } = setupCapacityBoard(get, () => {
    if (viewing) {
      const f = tape.rows[frame]
      return { occupied: f[1], capacity: 262144, reused: f[2] }
    }
    const r = selected()
    return { occupied: r.input_tokens, capacity: r.capacity, reused: r.cached }
  })
  const observer = new ResizeObserver(() => {
    if (alive) drawBoard()
  })
  observer.observe(board)
  function choices(id, count, activate) {
    const controls = []
    for (let i = 0; i < count; i++) {
      const button = document.createElement('button')
      controls.push(button)
      button.type = 'button'
      button.onclick = () => activate(i)
      button.onkeydown = (e) => {
        const positions = {
          Home: 0,
          End: count - 1,
          ArrowRight: (i + 1) % count,
          ArrowLeft: (i + count - 1) % count,
          ArrowDown: (i + 1) % count,
          ArrowUp: (i + count - 1) % count,
        }
        if (!Object.hasOwn(positions, e.key)) return
        e.preventDefault()
        const next = positions[e.key]
        controls[next].focus()
        activate(next)
      }
      get(id).appendChild(button)
    }
    return controls
  }
  const sizes = choices('sizes', 3, (i) => {
    if (viewing) leaveTape(false)
    size = i
    updateSeries()
  })
  const steps = choices('steps', 5, (i) => {
    step = i
    updateStep()
  })
  for (const [i, button] of sizes.entries()) {
    button.textContent = whole(values[i][0].input_tokens) + ' tok'
  }
  for (const button of steps) {
    button.className = 'grid sample'
    button.innerHTML = `<b></b><span class="ratio"><i></i></span><span class="reuse"></span><span class="first"></span><span class="total"></span><span class="result"></span>`
  }
  function updateStep() {
    const r = selected()
    for (const [i, button] of steps.entries()) button.setAttribute('aria-pressed', String(i === step))
    put('operation', '0' + (step + 1) + ' · ' + names[step])
    put('exact', r.correct ? 'Exacta' : r.stopped ? 'Incorrecta' : 'Sin terminar')
    get('exact').dataset.ok = String(!!r.correct)
    put('input', whole(r.input_tokens))
    put('cached', whole(r.cached))
    put('new', whole(r.new))
    put('reply', whole(r.output) + ' tok')
    put('budget', whole(r.reserve) + ' tok')
    put('first', duration(r.first_us))
    put('seconds', duration(r.total_us))
    put('purpose', notes[step])
    board.setAttribute(
      'aria-label',
      whole(r.input_tokens) +
        ' posiciones de entrada. ' +
        whole(r.cached) +
        ' reutilizadas. Arrastra o usa las flechas.',
    )
    drawBoard()
  }
  function updateSeries() {
    get('offer').hidden = size !== 0
    const rows = values[size]
    const before = rows[2],
      after = rows[4],
      change = rows[3]
    put('difference', whole(after.new) + ' tokens nuevos al volver')
    put(
      'returnInfo',
      'Con la misma pregunta, el primer texto tardó ' +
        duration(before.first_us) +
        ' antes del cambio y ' +
        duration(after.first_us) +
        ' al regresar. Pasó de reutilizar ' +
        whole(before.cached) +
        ' tokens a ' +
        whole(after.cached) +
        '.',
    )
    if (change.state_mib) {
      put(
        'warning',
        three(change.state_mib / 1024) +
          ' GiB superaban el límite de ' +
          whole(change.limit_mib / 1024) +
          ' GiB',
      )
      put(
        'ramInfo',
        'Al pasar a la imagen, el motor avisó de que omitía guardar ese estado. La capacidad de la sesión siguió en 262.144 posiciones.',
      )
    } else {
      put('warning', 'Sin aviso de exceso de tamaño')
      put(
        'ramInfo',
        'El motor no informó de un exceso al cambiar de tarea. Para comprobar la reutilización, compara los pasos 3 y 5.',
      )
    }
    for (const [i, button] of sizes.entries()) button.setAttribute('aria-pressed', String(i === size))
    for (const [i, button] of steps.entries()) {
      const r = rows[i]
      const phrase = r.correct ? 'Exacta' : r.stopped ? 'Incorrecta' : 'Sin terminar'
      button.querySelector('b').textContent = '0' + (i + 1) + ' · ' + names[i]
      button.querySelector('i').style.width = (100 * r.cached) / r.input_tokens + '%'
      button.querySelector('.reuse').textContent = percent(r)
      button.querySelector('.first').textContent = duration(r.first_us)
      button.querySelector('.total').textContent = duration(r.total_us)
      button.querySelector('.result').textContent = phrase
      button.querySelector('.result').dataset.ok = String(!!r.correct)
      button.setAttribute(
        'aria-label',
        [
          names[i],
          percent(r) + ' reutilizado',
          'Primer texto en ' + duration(r.first_us),
          'Total ' + duration(r.total_us),
          phrase,
        ].join('. '),
      )
    }
    updateStep()
  }
  const frames = tape.rows
  const [full, again, question, picture, resumed, returned] = tape.points
  const last = frames.length - 1
  const end = frames[last][0]
  const slowStart = Math.max(0, full - 4),
    slowEnd = Math.min(last, resumed + 6)
  const clock = (ms) =>
    Math.floor(ms / 60000) +
    ':' +
    String(Math.floor(ms / 1000) % 60).padStart(2, '0') +
    ',' +
    String(Math.floor(ms % 1000)).padStart(3, '0')
  const sensor = (r, idx, total) => Math.round(1000 * (100 - (100 * r[idx]) / total)) / 1000
  const x = (i) => Math.round((1000000 * frames[i][0]) / end) / 1000
  function graph(id, idx, total) {
    let path = ''
    let y = null
    for (let i = 0; i < frames.length; i++) {
      const v = sensor(frames[i], idx, total)
      if (i === 0) path = 'M0 ' + v
      else if (v !== y) path += 'H' + x(i) + 'V' + v
      y = v
    }
    get(id).setAttribute('d', path + 'H1000')
  }
  graph('mount', 1, 262144)
  graph('loadLine', 6, 100)
  const scrub = get('frame')
  scrub.max = last
  put('endAt', ' / ' + clock(end))
  const jumpLabels = [
    'Inicio',
    'Entrada completa',
    'Repetir',
    'Centro',
    'Otra imagen',
    'Volver',
    'Carga final',
  ]
  const stops = [0, ...tape.points]
  const jumpButtons = stops.map((n, i) => {
    const btn = document.createElement('button')
    btn.type = 'button'
    btn.textContent = jumpLabels[i]
    btn.title = clock(frames[n][0])
    btn.onclick = () => jump(n)
    ui.querySelector('.jump').append(btn)
    return btn
  })
  const interval = () => frame >= slowStart && frame < slowEnd
  const speed = () => (interval() ? 1 : Number(get('speed').value))
  function tempo() {
    put('run', ticking ? 'Ⅱ Pausar' : frame === last ? '↺ Repetir' : '▶ Reproducir')
    put('pace', interval() ? 'Cambio · ×1' : ticking ? '' : 'En pausa')
  }
  function renderSample(i) {
    frame = i
    const [ms, occupancy, reuse, processed, out, active, gpu, temp, power, allocation, rate, ram] = frames[i]
    const section = i >= resumed ? 4 : i >= picture ? 3 : i >= question ? 2 : i >= again ? 1 : 0
    const title = '0' + (section + 1) + ' · ' + names[section]
    put('instantName', title)
    put('stamp', clock(ms))
    put('phase', !active ? 'Sin petición' : out ? 'Generando' : 'Leyendo')
    put('ordinal', 'Muestra ' + whole(i + 1) + ' de ' + whole(frames.length))
    put('observed', whole(occupancy))
    put('shared', active ? whole(reuse) : '—')
    put('read', active ? whole(processed) : '—')
    put('sent', active ? whole(out) + ' tok' : '—')
    put('outRate', active && out && rate !== null ? one(rate / 100) + ' tok/s' : '—')
    put('allocated', whole(allocation) + ' MiB')
    put('ram', one(ram / 10) + ' GiB')
    put('gpu', whole(gpu) + ' %')
    put('power', whole(temp) + ' °C · ' + one(power / 100) + ' W')
    put('keyNew', active ? 'Resto ocupado' : 'Sin desglose')
    get('keyOld').hidden = !active
    get('mark').setAttribute('d', 'M' + x(i) + ' 0V100')
    for (const [j, btn] of jumpButtons.entries()) btn.setAttribute('aria-pressed', String(stops[j] === i))
    scrub.value = String(i)
    scrub.setAttribute('aria-valuetext', clock(ms) + ' · ' + title + ' · ' + whole(occupancy) + ' posiciones')
    board.setAttribute(
      'aria-label',
      title +
        '. ' +
        whole(occupancy) +
        ' de 262.144 posiciones ocupadas. ' +
        (active ? whole(reuse) + ' reutilizadas. ' : '') +
        'Arrastra o usa las flechas.',
    )
    tempo()
    // Several sensor readings can share the exact same 256 cells. Resizing and
    // orbiting repaint independently, so changes in power alone need no redraw.
    if (+board.dataset.occupied !== occupancy || +board.dataset.reused !== reuse) drawBoard()
  }
  function pause() {
    cancelAnimationFrame(anim)
    ticking = false
    tempo()
  }
  function jump(i) {
    pause()
    renderSample(i)
  }
  function play() {
    if (!viewing || ticking) return
    if (frame === last) renderSample(0)
    ticking = true
    tempo()
    let lastAt = performance.now(),
      target = frames[frame][0]
    function tick(now) {
      if (!alive || !viewing || !ticking) return
      if (document.hidden) {
        pause()
        return
      }
      target += Math.max(0, Math.min(150, now - lastAt)) * speed()
      lastAt = now
      let i = frame
      const fence = i < slowStart ? slowStart : interval() ? Math.min(last, i + 1) : last
      while (i < fence && frames[i + 1][0] <= target) i++
      if (i === slowStart && frame < slowStart) target = frames[i][0]
      if (i !== frame) renderSample(i)
      if (frame === last) {
        pause()
        return
      }
      anim = requestAnimationFrame(tick)
    }
    anim = requestAnimationFrame(tick)
  }
  get('speed').onchange = tempo
  get('run').onclick = () => (ticking ? pause() : play())
  scrub.oninput = () => jump(+scrub.value)
  scrub.onpointerdown = pause
  get('signal').querySelector('svg').onclick = (e) => {
    const rect = e.currentTarget.getBoundingClientRect()
    const ms = ((e.clientX - rect.left) * end) / rect.width
    let at = 0
    for (let i = 1; i < frames.length; i++)
      if (Math.abs(frames[i][0] - ms) < Math.abs(frames[at][0] - ms)) at = i
    jump(at)
    scrub.focus({ preventScroll: true })
  }
  const hideWhen = (id, value) => {
    get(id).hidden = value
  }
  function showTape(open) {
    viewing = open
    for (const id of ['film', 'instant']) hideWhen(id, !open)
    for (const id of ['list', 'standard']) hideWhen(id, open)
    put('boardTitle', open ? 'Ocupación del contexto' : 'Entrada en el contexto')
    put('keyRest', open ? 'Disponible' : 'Fuera de la entrada')
    put('keyNew', open ? 'Resto ocupado' : 'Nuevos')
    get('keyOld').hidden = false
  }
  function leaveTape(focus = true) {
    pause()
    showTape(false)
    updateStep()
    if (focus) {
      get('launchTape').focus({ preventScroll: true })
      get('list').scrollIntoView({ block: 'nearest' })
    }
  }
  get('exitTape').onclick = () => leaveTape()
  get('launchTape').onclick = () => {
    if (size !== 0) return
    showTape(true)
    renderSample(0)
    get('run').focus({ preventScroll: true })
    get('film').scrollIntoView({ block: 'start' })
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) play()
  }
  const onHide = () => {
    if (document.hidden && ticking) pause()
  }
  document.addEventListener('visibilitychange', onHide)
  updateSeries()
  return () => {
    document.removeEventListener('visibilitychange', onHide)
    pause()
    alive = false
    observer.disconnect()
    ui.replaceChildren()
  }
}
