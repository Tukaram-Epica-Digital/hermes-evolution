// Logical context positions, in 256 cells. The display never interpolates token counts.
export function setupCapacityBoard(get, current) {
  const clamp = (x, a, b) => Math.min(b, Math.max(x, a))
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
    const sample = current()
    if (!sample) {
      delete get('board').dataset.occupied
      delete get('board').dataset.reused
      return
    }
    const { occupied, reused, capacity } = sample
    const unit = capacity / 256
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
      const frac = clamp(occupied / unit - i, 0, 1)
      const shared = clamp(reused / unit - i, 0, 1)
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
  return { drawBoard, painter, board }
}
