'use strict'
;(() => {
  const $ = (id) => document.getElementById(id)
  const rows = JSON.parse($('data').textContent)
  const phases = ['control', 'lookup']
  const titles = ['Sin consulta', 'Con consulta']
  const codes = ['A', 'B', 'C']
  const f = (n, d = 2) => n.toLocaleString('es-ES', { minimumFractionDigits: d, maximumFractionDigits: d })
  const sum = (a) => a.reduce((b, c) => b + c, 0)
  const words = (i) =>
    i === 12 ? 'Confirmación' : i >= 13 ? 'Consulta ' + codes[i - 13] : 'Turno ' + (i + 1)
  let route = 'widepeer',
    run = 2,
    pick = 9
  const append = (parent, tag, text, klass) => {
    const el = document.createElement(tag)
    el.textContent = text
    if (klass) el.className = klass
    parent.appendChild(el)
    return el
  }
  const buttons = (id, key, value) => {
    for (const button of $(id).querySelectorAll('button'))
      button.setAttribute('aria-pressed', String(button.dataset[key] === String(value)))
  }
  const set = (key, values, callback) => {
    const group = $(key)
    group.addEventListener('click', (e) => {
      const button = e.target.closest('button')
      if (button && group.contains(button)) {
        callback(button.dataset[values])
        refresh()
      }
    })
  }
  const bars = []
  function select(i) {
    pick = i
    const both = phases.map((phase) =>
      rows.find((t) => t.phase === phase && t.route === route && t.run === run),
    )
    buttons('bars', 'i', pick)
    buttons('answers', 'i', pick)
    const detail = $('detail')
    detail.replaceChildren()
    const name = words(i) + (i === 12 ? ' · tras aprobar' : i > 12 ? ' · dato del turno ' + 3 * (i - 12) : '')
    append(detail, 'strong', name)
    both.forEach((v, n) => append(detail, 'span', titles[n] + ' · ' + f(v.seconds[i], 3) + ' s', phases[n]))
  }
  function refresh() {
    buttons('routes', 'route', route)
    buttons('series', 'run', run)
    const groups = phases.map((phase) => rows.filter((r) => r.phase === phase && r.route === route))
    const both = groups.map((batch) => batch.find((t) => t.run === run))
    const summary = $('summary')
    summary.replaceChildren()
    groups.forEach((batch, j) => {
      const card = append(summary, 'article', '', phases[j])
      append(card, 'h3', titles[j])
      const counts = append(card, 'div', '', 'caption')
      append(counts, 'strong', sum(batch.flatMap((r) => r.exact)) + ' / ' + 3 * batch.length)
      append(counts, 'span', 'códigos correctos')
      const peak = Math.max(...batch.flatMap((t) => t.seconds))
      append(card, 'p', f(peak) + ' s de espera máxima')
      append(card, 'p', batch.filter((t) => t.ok).length + ' de ' + batch.length + ' sesiones cumplen todo')
    })
    const upper = Math.max(30, ...rows.flatMap((r) => r.seconds))
    for (const [i, b] of bars.entries()) {
      const values = both.map((t) => t.seconds[i])
      b.setAttribute(
        'aria-label',
        words(i) + '. Sin consulta ' + f(values[0], 3) + ' s. Con consulta ' + f(values[1], 3) + ' s.',
      )
      b.title = b.getAttribute('aria-label')
      const rects = b.querySelectorAll('rect')
      values.forEach((v, k) => {
        const h = (100 * v) / upper
        rects[k].setAttribute('y', 100 - h)
        rects[k].setAttribute('height', h)
      })
    }
    const answers = $('answers')
    answers.replaceChildren()
    for (let i = 0; i < 3; i++) {
      const button = append(answers, 'button', '')
      button.type = 'button'
      button.dataset.i = String(i + 13)
      append(button, 'span', 'Consulta ' + codes[i] + ' · turno ' + (3 + 3 * i))
      both.forEach((r, j) => {
        const correct = !!r.exact[i]
        append(button, 'b', titles[j] + ' · ' + (correct ? 'Acierto' : 'Fallo'), correct ? phases[j] : 'miss')
        append(button, 'small', r.summary[i] ? 'Constaba en el resumen' : 'Ausente del resumen')
      })
      append(button, 'small', 'Búsqueda local · ' + f(both[1].lookup_ms[i], 3) + ' ms')
    }
    const extra = both.map(
      (r, j) =>
        titles[j] +
        ' · ' +
        f(r.summary_s) +
        ' s en resumir · ' +
        r.other_tools +
        ' usos extra de herramientas',
    )
    $('effects').textContent = extra.join('. ') + '. El tiempo de resumen ya forma parte de la espera.'
    select(pick)
  }
  const ns = 'http://www.w3.org/2000/svg'
  for (let i = 0; i < 16; i++) {
    const btn = append($('bars'), 'button', '', 'track')
    btn.type = 'button'
    btn.dataset.i = String(i)
    const svg = document.createElementNS(ns, 'svg')
    svg.setAttribute('viewBox', '0 0 30 100')
    svg.setAttribute('preserveAspectRatio', 'none')
    svg.setAttribute('aria-hidden', 'true')
    btn.append(svg)
    for (const j of [0, 1]) {
      const rec = document.createElementNS(ns, 'rect')
      rec.setAttribute('x', j ? 16 : 3)
      rec.setAttribute('width', 11)
      rec.setAttribute('class', phases[j])
      svg.append(rec)
    }
    append(btn, 'span', i >= 13 ? codes[i - 13] : String(i + 1))
    bars.push(btn)
  }
  for (const id of ['bars', 'answers']) {
    $(id).addEventListener('click', (e) => {
      const button = e.target.closest('button')
      if (button) select(Number(button.dataset.i))
    })
    $(id).addEventListener('keydown', (e) => {
      if (!['ArrowLeft', 'ArrowRight', 'End', 'Home'].includes(e.key)) return
      const base = id === 'answers' ? 13 : 0
      const n = Number(e.target.closest('button').dataset.i)
      const next =
        e.key === 'Home'
          ? base
          : e.key === 'End'
            ? 15
            : Math.max(base, Math.min(15, n + (e.key === 'ArrowRight' ? 1 : -1)))
      e.preventDefault()
      select(next)
      $(id)
        .querySelector('[data-i="' + next + '"]')
        .focus()
    })
  }
  set('routes', 'route', (v) => (route = v))
  set('series', 'run', (v) => (run = Number(v)))
  const diag = rows.find((r) => r.phase === 'diagnostic')
  $('diagnostic').textContent =
    'El diagnóstico inicial de integración se midió por separado y queda fuera de las doce sesiones comparadas. Hubo ' +
    sum(diag.exact) +
    ' de 3 respuestas exactas y una espera máxima de ' +
    f(Math.max(...diag.seconds), 3) +
    ' s.'
  refresh()
})()
