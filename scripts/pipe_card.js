;(() => {
  'use strict'
  const versions = Object.freeze(__KNOWN_PIPES__)
  const current = '__LATEST_PIPE__'
  const maxBytes = 2 * 1024 * 1024
  const get = (id) => document.getElementById(id)
  const source = get('source')
  const id = get('key')
  const button = get('pick')
  const clear = get('reset')
  const card = get('out')
  const original = [get('result').textContent, get('advice').textContent]
  const encoder = new TextEncoder()
  const decoder = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true })
  const check = (value) => {
    if (!value) throw new Error('invalid')
  }
  const object = (x) => x !== null && typeof x === 'object' && !Array.isArray(x)
  let revision = 0

  function expectUniqueKeys(text) {
    // JSON.parse has already validated the grammar. Reject repeated names even if escaped.
    const stack = []
    for (let i = 0; i < text.length; i++) {
      const c = text[i]
      if (c === '{' || c === '[') {
        check(stack.length < 96)
        stack.push(c === '{' ? new Set() : null)
      } else if (c === '}' || c === ']') {
        stack.pop()
      } else if (c === '"') {
        const start = i
        while (++i < text.length && text[i] !== '"') {
          if (text[i] === '\\') i++
        }
        let j = i + 1
        while (j < text.length && /[\x20\r\n\t]/.test(text[j])) j++
        if (text[j] === ':') {
          const key = JSON.parse(text.slice(start, i + 1))
          const keys = stack[stack.length - 1]
          check(keys instanceof Set && !keys.has(key))
          keys.add(key)
        }
      }
    }
  }

  function extract(data, identifier) {
    check(data.length > 0 && data.length <= maxBytes)
    const raw = decoder.decode(data)
    const text = raw.replace(/^\uFEFF/, '')
    if (!/^\s*[\[{]/.test(text)) {
      check(!identifier && raw.trim() && !raw.includes('\0'))
      return [data, null]
    }
    const value = JSON.parse(text)
    expectUniqueKeys(text)
    const all = Array.isArray(value) ? value : [value]
    check(all.length && all.every(object))
    const rows = identifier ? all.filter((x) => x.id === identifier) : all
    check(rows.length === 1)
    const row = rows[0]
    check(!Object.hasOwn(row, 'type') || row.type === 'pipe')
    const code = row.content
    check(typeof code === 'string' && code.trim() && !code.includes('\0'))
    const encoded = encoder.encode(code)
    check(decoder.decode(encoded) === code)
    const active = row.is_active ?? null
    check(active === null || typeof active === 'boolean')
    return [encoded, active]
  }

  async function known(data) {
    const value = await crypto.subtle.digest('SHA-256', data)
    const key = Array.from(new Uint8Array(value), (x) => x.toString(16).padStart(2, '0')).join('')
    return Object.hasOwn(versions, key) ? versions[key] : null
  }
  async function compare(data, identifier) {
    const [code, active] = extract(data, identifier)
    const exact = await known(code)
    if (exact) return [exact === current ? 'exact' : 'legacy', exact, active]
    const normal = decoder
      .decode(code)
      .replace(/^\uFEFF/, '')
      .replace(/\r\n/g, '\n')
    const equivalent = await known(encoder.encode(normal))
    return [equivalent ? 'format' : 'different', equivalent, active]
  }
  function show(state, version, active) {
    const match = {
      idle: original,
      busy: ['Comprobando…', 'Leyendo la copia en este equipo.'],
      invalid: [
        'Revisa la selección',
        'Elige una sola función Pipe, de hasta 2 MiB. Si es una lista, indica el identificador exacto. Si es Python, deja el identificador vacío.',
      ],
      exact: [
        'Coincidencia exacta',
        'El código coincide con la versión publicada. Comprueba en la interfaz qué función está vinculada al chat y qué Gateway utiliza.',
      ],
      legacy: [
        'Versión anterior',
        'Coincide con una copia anterior del laboratorio. Revisa las diferencias con la versión publicada antes de hacer cambios.',
      ],
      format: [
        'Solo cambia el formato',
        'La copia coincide al normalizar la marca UTF-8 o los saltos de línea. Conserva el original para revisarlo.',
      ],
      different: [
        'Código distinto',
        'No coincide con las versiones conocidas. Puede ser otra revisión o incluir cambios locales. Revisa la función en el equipo de origen.',
      ],
    }[state]
    const status =
      active === true ? 'Activa' : active === false ? 'Inactiva' : active === null ? 'Sin dato' : '—'
    const note = active === false ? 'La copia la marca como inactiva. ' : ''
    card.dataset.state = state
    get('result').textContent = match[0]
    get('version').textContent = version
      ? (state === 'format' ? 'Similar a ' : '') + version
      : state === 'different'
        ? 'Desconocida'
        : '—'
    get('active').textContent = status
    get('advice').textContent = note + match[1]
    clear.disabled = state === 'idle' && !id.value
  }
  function forget(reset) {
    revision++
    source.value = ''
    if (reset) id.value = ''
    show('idle')
  }
  if (
    location.protocol !== 'file:' ||
    window.self !== window.top ||
    !globalThis.crypto?.subtle ||
    !Object.hasOwn
  )
    return
  get('unavailable').hidden = true
  source.disabled = button.disabled = id.disabled = false
  button.addEventListener('click', () => source.click())
  clear.addEventListener('click', () => {
    forget(true)
    button.focus()
  })
  id.addEventListener('input', () => forget(false))
  window.addEventListener('pagehide', () => forget(true))
  window.addEventListener('pageshow', () => forget(true))
  source.addEventListener('change', async () => {
    const ticket = ++revision
    const selected = source.files
    const file = selected?.length === 1 ? selected[0] : null
    const key = id.value
    source.value = ''
    show('busy')
    try {
      check(file && file.size > 0 && file.size <= maxBytes && key === key.trim() && key.length <= 160)
      const result = await compare(new Uint8Array(await file.arrayBuffer()), key)
      if (ticket === revision) show(...result)
    } catch {
      if (ticket === revision) show('invalid')
    }
    if (ticket === revision && window.innerWidth <= 730) card.scrollIntoView({ block: 'nearest' })
  })
})()
