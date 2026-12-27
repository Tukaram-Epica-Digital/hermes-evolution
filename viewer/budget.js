// Compare a complete measured input plus a requested output with one sequence.
// This arithmetic never changes the engine, sends a prompt, or reserves memory.
export function tokenCount(text) {
  if (typeof text !== 'string' || text.length > 30) return null
  const raw = text.trim()
  if (!/^(?:0|[1-9]\d*|[1-9]\d{0,2}([.\u00a0\u202f ])\d{3}(?:\1\d{3})*)$/.test(raw)) return null
  const n = Number(raw.replace(/[.\u00a0\u202f ]/g, ''))
  return Number.isSafeInteger(n) ? n : null
}

export function replyBudget(reading, input, output) {
  const count = (n) => Number.isSafeInteger(n) && n >= 0
  if (
    !reading ||
    !count(reading.capacity) ||
    !reading.capacity ||
    !count(reading.occupied) ||
    reading.occupied > reading.capacity ||
    !count(reading.slots) ||
    !reading.slots
  )
    return { state: 'unknown' }
  if (reading.slots !== 1) return { state: 'aggregate' }
  const { capacity, occupied } = reading
  const reserve = tokenCount(output)
  const measured = input === ''
  const total = measured ? occupied : tokenCount(input)
  if (reserve === null || reserve < 1) return { state: 'output' }
  if (total === null || (!measured && total < 1)) return { state: 'input' }
  if (!Number.isSafeInteger(total + reserve)) return { state: 'overflow' }
  const left = capacity - total - reserve
  return {
    state: left === 0 ? 'exact' : left > 0 ? 'room' : 'over',
    measured,
    capacity,
    total,
    reserve,
    left,
    maximum: Math.max(0, capacity - reserve),
  }
}

export function planReply(el) {
  const part = (key) => el.querySelector('[data-b="' + key + '"]')
  const field = part('input'),
    output = part('output'),
    reset = part('reset')
  const number = new Intl.NumberFormat('es-ES', { useGrouping: true }).format
  const say = (id, value) => {
    const n = part(id)
    if (n.textContent !== value) n.textContent = value
  }
  const limits = {
    unknown: 'Falta el límite confirmado de esta muestra.',
    aggregate: 'Se muestran varias secuencias. Hace falta el límite individual.',
    input: 'Indica la entrada en tokens enteros o deja el campo vacío.',
    output: 'La salida necesita al menos un token entero.',
    overflow: 'El total supera la precisión del contador.',
  }
  let reading = null,
    identity = null
  const presets = [96, 512, 2048, 8192, 16384].map((n) => {
    const button = document.createElement('button')
    button.type = 'button'
    button.textContent = number(n)
    button.setAttribute('aria-label', 'Reservar en el cálculo ' + number(n) + ' tokens de salida')
    button.onclick = () => {
      output.value = String(n)
      refresh()
    }
    part('options').append(button)
    return [button, n]
  })
  function refresh() {
    const report = replyBudget(reading, field.value, output.value)
    const { state, total, capacity, maximum, left, reserve, measured } = report
    const usable = state !== 'unknown' && state !== 'aggregate'
    const ok = !limits[state]
    const fallback = 'Solo para calcular. No se envían datos ni se cambia el motor.'
    if (el.dataset.state !== state) el.dataset.state = state
    field.placeholder = usable ? number(reading.occupied) : 'Sin medición'
    field.disabled = output.disabled = !usable
    reset.disabled = !usable || !field.value
    output.setAttribute('aria-invalid', String(state === 'output' || state === 'overflow'))
    field.setAttribute('aria-invalid', String(state === 'input' || state === 'overflow'))
    for (const [b, n] of presets) {
      b.disabled = !usable
      b.setAttribute('aria-pressed', String(n === tokenCount(output.value)))
    }
    part('gauge').hidden = !ok
    if (!ok) {
      say(
        'mini',
        state === 'aggregate'
          ? 'Varias secuencias'
          : state === 'unknown'
            ? 'Sin lectura'
            : 'Revisa el cálculo',
      )
      say('base', '')
      say('res', '')
      say('delta', limits[state])
      say('help', fallback)
      part('used').style.width = part('out').style.width = '0%'
      return
    }
    const width = (n) => (100 * n) / capacity + '%'
    part('used').style.width = width(Math.min(total, capacity))
    part('out').style.width = width(Math.min(reserve, Math.max(0, capacity - total)))
    say(
      'mini',
      number(reserve) +
        ' de salida · ' +
        (maximum > 0 ? 'Entrada máx. ' + number(maximum) : 'Sin espacio para entrada'),
    )
    say('base', (measured ? 'Ocupación ' : 'Entrada ') + number(total))
    say('res', 'Salida ' + number(reserve))
    const units = Math.abs(left) === 1 ? ' token' : ' tokens'
    say(
      'delta',
      left === 0
        ? 'Límite exacto'
        : (left > 0 ? (left === 1 ? 'Sobra ' : 'Sobran ') : left === -1 ? 'Falta ' : 'Faltan ') +
            number(Math.abs(left)) +
            units,
    )
    say(
      'help',
      (measured
        ? 'La ocupación puede incluir respuesta y lotes en curso. Para otra petición escribe su entrada completa.'
        : 'Incluye historial, plantilla, imágenes y herramientas en la entrada. El cálculo usa el límite del motor.') +
        ' ' +
        fallback,
    )
  }
  field.oninput = output.oninput = refresh
  reset.onclick = () => {
    field.value = ''
    field.focus()
    refresh()
  }
  return (value, key) => {
    if (value && identity !== null && identity !== key) field.value = ''
    if (value) identity = key
    reading = value
    refresh()
  }
}
