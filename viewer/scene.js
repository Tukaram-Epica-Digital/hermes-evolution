import { readoutData, frontSample } from './front.js'

// GPU and I/O activity use independent measurements. Nothing flows while counters are stale.
try {
  const T = await import('/three181.js')
  const { OrbitControls } = T
  const state = window.panel,
    canvas = document.querySelector('#scene')
  const renderer = new T.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'low-power' })
  renderer.setPixelRatio(Math.min(1.65, devicePixelRatio))
  renderer.toneMapping = T.ACESFilmicToneMapping
  renderer.toneMappingExposure = 1.02
  canvas.dataset.engine = 'three-r' + T.REVISION
  const scene = new T.Scene(),
    camera = new T.PerspectiveCamera(32, 1, 0.08, 85)
  const controls = new OrbitControls(camera, canvas)
  controls.enableDamping = true
  controls.dampingFactor = 0.085
  controls.enablePan = false
  controls.maxPolarAngle = Math.PI * 0.53
  controls.minDistance = 4
  controls.maxDistance = 36
  const root = new T.Group()
  scene.add(root)
  const color = [0xff9a47, 0x55d6ff]
  const textColors = ['#ffb479', '#86e6ff']
  const add = (o, p, x = 0, y = 0, z = 0) => {
    o.position.set(x, y, z)
    p.add(o)
    return o
  }
  const mesh = (p, g, m, ...xyz) => add(new T.Mesh(g, m), p, ...xyz)
  const plain = (c, props = {}) => new T.MeshBasicMaterial({ color: c, toneMapped: false, ...props })
  const metal = (c, props = {}) =>
    new T.MeshStandardMaterial({ color: c, roughness: 0.45, metalness: 0.48, ...props })
  const geoCache = new Map()
  function box(p, w, h, d, m, ...xyz) {
    const key = [w, h, d].join()
    if (!geoCache.has(key)) geoCache.set(key, new T.BoxGeometry(w, h, d))
    return mesh(p, geoCache.get(key), m, ...xyz)
  }
  function slab(p, w, h, d, r, m, x, y, z, bevel = 0.014) {
    const key = [w, h, d, r, bevel].join()
    if (!geoCache.has(key)) {
      const s = new T.Shape(),
        a = w / 2 - r,
        b = d / 2 - r
      s.moveTo(-a, -b - r)
      for (let i = 0; i < 4; i++) {
        const phi = ((i - 1) * Math.PI) / 2
        s.absarc(i < 2 ? a : -a, i === 0 || i === 3 ? -b : b, r, phi, phi + Math.PI / 2, false)
      }
      const g = new T.ExtrudeGeometry(s, {
        depth: h - bevel * 2,
        bevelSize: bevel,
        bevelThickness: bevel,
        bevelSegments: 3,
        curveSegments: 8,
      })
      g.center()
      g.rotateX(-Math.PI / 2)
      geoCache.set(key, g)
    }
    return mesh(p, geoCache.get(key), m, x, y, z)
  }
  function texture(w, h, paint) {
    const cvs = document.createElement('canvas')
    cvs.width = w
    cvs.height = h
    paint(cvs.getContext('2d'), w, h)
    const t = new T.CanvasTexture(cvs)
    t.colorSpace = T.SRGBColorSpace
    t.anisotropy = 4
    return t
  }
  function onTop(parent, w, d, x, y, z, map) {
    const o = mesh(
      parent,
      new T.PlaneGeometry(w, d),
      plain(0xffffff, { map, transparent: true, depthWrite: false }),
      x,
      y,
      z,
    )
    o.rotation.x = -Math.PI / 2
    return o
  }
  const light = (c, k, x, y, z) => add(new T.DirectionalLight(c, k), scene, x, y, z)
  scene.add(new T.HemisphereLight(0xfff7ee, 0x555d81, 1.3))
  light(0xffedd7, 2.18, -4, 8, 3)
  light(0xa6ceff, 2.8, 5, 3, -4)
  light(0xffb673, 1.2, -4, 1, -2)
  const grid = new T.GridHelper(34, 68, 0x293345, 0x253346)
  grid.material.transparent = true
  grid.material.opacity = 0.43
  grid.material.depthWrite = false
  add(grid, scene, 0, -0.655, 0)
  scene.fog = new T.FogExp2(0x0b121e, 0.041)
  const shadow = texture(256, 256, (g, w, h) => {
    const rad = g.createRadialGradient(128, 128, 45, 128, 128, 128)
    rad.addColorStop(0, 'rgba(0,0,0,.98)')
    rad.addColorStop(0.64, 'rgba(0,0,0,.51)')
    rad.addColorStop(1, 'transparent')
    g.fillStyle = rad
    g.fillRect(0, 0, w, h)
  })
  const gold = metal(0xcaaa78, { metalness: 0.54, roughness: 0.34 }),
    rim = metal(0xfaddaa, { metalness: 0.62, roughness: 0.3 })
  const dark = metal(0x15191e),
    well = metal(0x080c10),
    pcb = metal(0x0d3032),
    brass = metal(0xb18846)
  const brushed = texture(768, 768, (g, w, h) => {
    const shade = g.createLinearGradient(0, 0, w, h)
    for (const [a, c] of [
      [0, '#e1c798'],
      [0.42, '#eddbb6'],
      [0.75, '#dfc99e'],
      [1, '#c7a779'],
    ])
      shade.addColorStop(a, c)
    g.fillStyle = shade
    g.fillRect(0, 0, w, h)
    for (let i = 1; i < 2200; i++) {
      g.fillStyle = 'rgba(77,42,18,.047)'
      g.fillRect((i * 37) % w, (i * 71) % h, (i * 51) % 140, 0.6)
    }
  })
  const shell = metal(0xffffff, { map: brushed, metalness: 0.38, roughness: 0.42 })
  const lattice = texture(1024, 320, (g, w, h) => {
    g.fillStyle = '#100f0e'
    g.fillRect(0, 0, w, h)
    const r = 10.4
    for (let x = 0, j = 0; x < w + 15; x += r * 1.5, j++)
      for (let y = (j % 2) * r * 0.866; y < h + 20; y += r * 1.732) {
        g.beginPath()
        for (let k = 0; k < 6; k++)
          g.lineTo(x + r * Math.cos((k * Math.PI) / 3), y + r * Math.sin((k * Math.PI) / 3))
        g.closePath()
        const gr = g.createLinearGradient(x, y - r, x, y + r)
        gr.addColorStop(0, '#6d5640')
        gr.addColorStop(0.48, '#d7b97e')
        gr.addColorStop(1, '#ffdea4')
        g.strokeStyle = gr
        g.lineWidth = 2.85
        g.stroke()
      }
  })
  const grille = metal(0xffffff, { map: lattice, metalness: 0.18 })
  const wireMat = metal(0x151d27, { roughness: 0.38, metalness: 0.28 })
  const inner = metal(0x394659)
  const glowMap = texture(128, 128, (g, w, h) => {
    const a = g.createRadialGradient(64, 64, 0, 64, 64, 64)
    a.addColorStop(0, '#fff')
    a.addColorStop(0.25, 'rgba(255,255,255,.55)')
    a.addColorStop(1, 'transparent')
    g.fillStyle = a
    g.fillRect(0, 0, w, h)
  })
  function glow(p, c, size, x, y, z) {
    const sprite = new T.Sprite(
      new T.SpriteMaterial({
        map: glowMap,
        color: c,
        depthWrite: false,
        transparent: true,
        blending: T.AdditiveBlending,
        opacity: 0.6,
      }),
    )
    sprite.scale.set(size, size, 1)
    return add(sprite, p, x, y, z)
  }
  function label(p, txt, w, d, x, y, z, fg = '#202020') {
    return onTop(
      p,
      w,
      d,
      x,
      y,
      z,
      texture(768, 128, (g) => {
        g.fillStyle = fg
        g.textAlign = 'center'
        g.font = 'bold 88px sans-serif'
        if (txt === 'NVMe') {
          g.strokeStyle = '#071822'
          g.lineWidth = 19
          g.lineJoin = 'round'
          g.strokeText(txt, 384, 100, 740)
        }
        g.fillText(txt, 384, 100, 740)
      }),
    )
  }
  function frame(p, w, d, y, c, opacity) {
    const pts = [
      [-w, -d],
      [w, -d],
      [w, d],
      [-w, d],
      [-w, -d],
    ].map(([x, z]) => new T.Vector3(x, y, z))
    return add(
      new T.Line(
        new T.BufferGeometry().setFromPoints(pts),
        new T.LineBasicMaterial({ color: c, transparent: true, opacity }),
      ),
      p,
    )
  }
  // A schematic twin fan and fin stack. Two local RPM channels, slowed 90:1.
  function ventilation(parent) {
    const group = add(new T.Group(), parent, 0, 1.08, -1.47)
    group.userData.component = 'cooling'
    const alloy = metal(0x73949f, { roughness: 0.27, metalness: 0.68 })
    const carbon = metal(0x202c38)
    const copper = metal(0xc08556)
    const bladeColor = metal(0x607a8d, { roughness: 0.32 })
    const s = new T.Shape()
    s.moveTo(0.045, 0)
    s.bezierCurveTo(0.12, -0.06, 0.22, -0.13, 0.345, -0.035)
    s.lineTo(0.336, 0.075)
    s.bezierCurveTo(0.195, 0.011, 0.13, 0.071, 0.072, 0.054)
    s.closePath()
    const blade = new T.ExtrudeGeometry(s, {
      depth: 0.012,
      bevelSegments: 1,
      bevelSize: 0.003,
      bevelThickness: 0.004,
      curveSegments: 5,
    })
    blade.rotateX(-Math.PI / 2)
    slab(group, 2.1, 0.08, 0.91, 0.14, carbon, 0, 0, 0)
    for (let i = 0; i < 33; i++) box(group, 0.021, 0.144, 0.82, alloy, -0.95 + i * 0.059, -0.097, 0)
    for (const sign of [-1, 1]) {
      const route = new T.CatmullRomCurve3([
        new T.Vector3(sign * 0.16, -0.107, 0.438),
        new T.Vector3(sign * 0.87, -0.104, 0.44),
        new T.Vector3(sign * 1.058, -0.017, 0.338),
        new T.Vector3(sign * 1.068, -0.036, -0.32),
        new T.Vector3(sign * 0.96, -0.074, -0.45),
        new T.Vector3(sign * 0.31, -0.077, -0.46),
      ])
      mesh(group, new T.TubeGeometry(route, 30, 0.032, 7), copper)
    }
    const rotors = [-0.498, 0.498].map((x) => {
      slab(group, 0.86, 0.077, 0.86, 0.425, alloy, x, 0.062, 0)
      slab(group, 0.79, 0.023, 0.79, 0.39, well, x, 0.099, 0, 0.005)
      const rotor = add(new T.Group(), group, x, 0.121, 0)
      for (let j = 0; j < 11; j++) mesh(rotor, blade, bladeColor).rotation.y = (2 * Math.PI * j) / 11
      slab(rotor, 0.228, 0.057, 0.228, 0.111, carbon, 0, 0.018, 0, 0.009)
      slab(rotor, 0.127, 0.016, 0.127, 0.06, alloy, 0, 0.054, 0, 0.003)
      return rotor
    })
    group.visible = false
    return { group, rotors }
  }

  function makeReadout(body) {
    const face = texture(900, 220, () => {})
    const board = mesh(
      body,
      new T.PlaneGeometry(1.99, 0.525),
      plain(0xffffff, { map: face, transparent: true, depthWrite: false }),
      0,
      -0.085,
      1.339,
    )
    board.visible = false
    board.renderOrder = 3
    return { face, board, key: '', value: null }
  }

  function paintReadout(display, reading, i) {
    display.value = reading
    if (!reading) return
    const { kind, left, right, value, ratio, reuse } = reading
    const key = [kind, left, right, value, ratio, reuse].join('|')
    if (display.key === key) return
    display.key = key
    const g = display.face.image.getContext('2d')
    g.clearRect(0, 0, 900, 220)
    g.fillStyle = 'rgba(4,12,22,0.985)'
    g.beginPath()
    g.roundRect(4, 4, 892, 212, 29)
    g.fill()
    g.lineWidth = 5
    g.strokeStyle = i ? '#3b728d' : '#956448'
    g.stroke()
    const tone =
      kind === 'weights' ? '#ffcd76' : kind === 'net' ? '#8bdbff' : kind === 'idle' ? '#b8d2ea' : '#77ffda'
    g.fillStyle = tone
    g.textAlign = 'left'
    g.font = 'bold 54px sans-serif'
    g.fillText(left, 41, 73, 340)
    g.textAlign = 'right'
    g.font = 'bold 56px sans-serif'
    g.fillText(right, 859, 73, 447)
    g.textAlign = 'center'
    g.fillStyle = '#f6fbff'
    g.font = 'bold 67px sans-serif'
    g.fillText(value, 450, 157, 830)
    if (Number.isFinite(ratio)) {
      g.fillStyle = '#334a5c'
      g.fillRect(44, 179, 812, 15)
      g.fillStyle = kind === 'idle' ? '#47d8c6' : tone
      g.fillRect(44, 179, 812 * ratio, 15)
      if (reuse > 0) {
        g.fillStyle = '#ffc170'
        g.fillRect(44, 179, 812 * reuse, 15)
      }
    }
    display.face.needsUpdate = true
  }

  function showReadout(display, i, visible) {
    const d = display.value
    display.board.visible = !!(visible && d)
    const key = 'face' + i
    if (display.board.visible) {
      const value = [d.kind, d.left, d.right, d.value].join('|')
      if (canvas.dataset[key] !== value) canvas.dataset[key] = value
    } else if (canvas.dataset[key] != null) delete canvas.dataset[key]
  }

  function buildNode(i) {
    const chassis = add(new T.Group(), root, i ? 2.45 : -2.45, 0, 0)
    const body = add(new T.Group(), chassis),
      lid = add(new T.Group(), chassis),
      parts = add(new T.Group(), chassis)
    const c = color[i],
      paint = plain(c)
    onTop(chassis, 4.7, 4.6, 0, -0.647, 0, shadow)
    frame(chassis, 1.53, 1.53, -0.638, c, 0.28)
    for (const sign of [-1, 1])
      for (const end of [-1, 1]) {
        box(chassis, 0.18, 0.012, 0.018, paint, sign * 1.44, -0.633, end * 1.53)
        box(chassis, 0.018, 0.012, 0.18, paint, sign * 1.53, -0.633, end * 1.44)
      }
    slab(body, 2.33, 0.115, 2.32, 0.2, dark, 0, -0.572, 0)
    slab(body, 2.64, 0.13, 2.64, 0.21, gold, 0, -0.472, 0)
    slab(body, 2.63, 0.66, 2.61, 0.21, gold, 0, -0.09, 0)
    slab(body, 2.64, 0.03, 2.63, 0.2, dark, 0, 0.241, 0, 0.005)
    for (const sign of [-1, 1]) {
      const face = mesh(body, new T.PlaneGeometry(2.24, 0.655), grille, 0, -0.092, 1.326 * sign)
      face.rotation.y = sign === 1 ? 0 : Math.PI
      for (const z of [-1, 1]) box(body, 2.24, 0.018, 0.022, rim, 0, -0.092 + z * 0.33, 1.326 * sign)
    }
    const ledMat = plain(c)
    box(body, 2.14, 0.026, 0.014, ledMat, 0, -0.463, 1.336)
    const led = glow(body, c, 0.36, 0.95, -0.43, 1.357)
    const point = add(new T.PointLight(c, 0, 2.6), chassis, 0, -0.28, 1.72)
    const top = slab(lid, 2.635, 0.19, 2.635, 0.205, shell, 0, 0.34, 0, 0.022)
    const plaque = texture(1024, 1024, (g, w, h) => {
      g.fillStyle = '#322e27'
      g.font = 'bold 69px sans-serif'
      g.fillText('DGX SPARK', 94, 834)
      g.font = '520 41px monospace'
      g.fillText('GB10   /   0' + (i + 1), 95, 910)
      g.font = 'bold 178px sans-serif'
      g.fillText('0' + (i + 1), 729, 212)
      g.fillRect(95, 705, 92, 9)
    })
    onTop(lid, 2.5, 2.5, 0, 0.439, 0, plaque)
    for (let k = 0; k < 3; k++) {
      box(body, 0.38, 0.16, 0.085, well, -0.63 + k * 0.6, -0.13, -1.34)
      box(body, 0.29, 0.04, 0.09, inner, -0.63 + k * 0.6, -0.13, -1.344)
    }
    slab(parts, 2.48, 0.06, 2.47, 0.14, pcb, 0, 0.285, 0)
    for (let j = 0; j < 20; j++) {
      const sign = j % 2 ? 1 : -1,
        z = -0.95 + Math.floor(j / 2) * 0.17
      box(parts, 0.42, 0.009, 0.009, brass, 0.68 * sign, 0.323, z)
    }
    const chip = add(new T.Group(), parts)
    chip.userData.component = 'gb10'
    const modules = [add(new T.Group(), parts), add(new T.Group(), parts)]
    for (const g of modules) g.userData.component = 'ram'
    const cooling = ventilation(parts)
    const guides = add(new T.Group(), parts)
    const helper = plain(0x426577)
    for (const sx of [-1, 1])
      for (const sz of [-1, 1]) {
        box(guides, 0.014, 0.61, 0.014, helper, sx * 1.09, -0.03, sz * 1.06)
        box(guides, 0.044, 0.032, 0.044, brass, sx * 1.09, 0.295, sz * 1.06)
      }
    for (const sign of [-1, 1]) {
      box(guides, 0.012, 0.32, 0.012, helper, sign * 0.71, 0.494, 0.755)
      box(guides, 0.015, 0.96, 0.015, helper, sign * 1.02, 0.68, -0.712)
    }
    slab(chip, 0.97, 0.094, 0.93, 0.06, well, 0, 0.372, -0.22)
    slab(chip, 0.78, 0.073, 0.74, 0.05, metal(0x8c9dad), 0, 0.46, -0.22)
    label(chip, 'GB10', 0.65, 0.21, 0, 0.499, -0.22)
    // Eight segments of one logical gauge. Hardware counters are node-wide.
    const shared = plain(0x5d7797)
    const banks = Array.from({ length: 8 }, (_, j) => {
      const x = (j < 4 ? -1 : 1) * 0.86,
        z = -0.78 + (j < 4 ? 3 - j : j - 4) * 0.37
      const holder = modules[j < 4 ? 0 : 1]
      box(holder, 0.34, 0.077, 0.24, dark, x, 0.365, z)
      const other = box(holder, 1, 0.014, 0.149, shared, x, 0.407, z)
      const active = box(holder, 1, 0.016, 0.149, paint, x, 0.408, z)
      return { x, other, active }
    })
    const nvme = add(new T.Group(), parts, 0, 0.404, 0.835)
    slab(nvme, 1.81, 0.06, 0.43, 0.04, metal(0x233d48), 0, 0, 0)
    for (let j = 0; j < 4; j++) box(nvme, 0.33, 0.06, 0.31, well, -0.65 + 0.397 * j, 0.06, 0)
    label(nvme, 'NVMe', 0.85, 0.255, -0.1, 0.147, 0.006, '#f3fff9')
    for (let j = 0; j < 9; j++) box(nvme, 0.118, 0.016, 0.024, rim, 0.83, 0.037, -0.14 + j * 0.035)
    const ramp = plain(0x75ffcc)
    const stream = add(new T.Group(), parts)
    const packets = Array.from({ length: 12 }, () => {
      const spark = box(stream, 0.049, 0.043, 0.115, ramp)
      spark.rotation.x = 0.37
      return spark
    })
    const nvRead = box(nvme, 1, 0.04, 0.05, plain(0x75ffcc), 0, 0.056, 0.205)
    const sourceMat = plain(0x5ce8b6)
    const sourceCells = Array.from({ length: 4 }, () =>
      box(nvme, 0.305, 0.028, 0.274, sourceMat, 0, 0.105, 0),
    )
    // Page residency on disk-backed model files. Keep this instrument separate
    // from both the remaining read budget and the GPU allocation gauge.
    const cacheRail = add(new T.Group(), nvme, 0, 0.07, 0.338)
    cacheRail.visible = false
    box(cacheRail, 1.81, 0.048, 0.135, well, 0, 0, 0)
    const pageMaterial = plain(0xcdabff)
    const metalCache = plain(0x44325b)
    const cacheCells = Array.from({ length: 16 }, (_, j) => {
      const x = -0.82 + j * 0.109
      box(cacheRail, 0.094, 0.015, 0.092, metalCache, x, 0.025, 0)
      return box(cacheRail, 0.094, 0.017, 1, pageMaterial, x, 0.033, 0)
    })
    const readHead = box(nvme, 0.025, 0.039, 0.34, plain(0xeafff6), 0, 0.123, 0)
    const ioBeacon = glow(parts, 0x80ffd2, 0.4, 0, 0.6, 0.51)
    const memory = add(new T.Group(), parts, 0, 0.845, -0.39)
    slab(memory, 2.28, 0.14, 0.53, 0.06, metal(0x273446), 0, 0, 0)
    const needle = box(memory, 0.017, 0.03, 0.44, plain(0xfffaf0), 0, 0.136, 0)
    const fill = box(memory, 1, 0.126, 0.42, plain(0x607a98), 0, 0.042, 0)
    const highlight = box(memory, 1, 0.13, 0.42, paint, 0, 0.042, 0)
    // Native loader progress is a separate instrument from allocated GPU memory.
    const loadBar = add(new T.Group(), memory, 0, 0.027, 0.304)
    box(loadBar, 2.13, 0.075, 0.084, well, 0, 0, 0)
    const loaded = box(loadBar, 1, 0.081, 0.092, plain(0xfde08a), -1.06, 0.002, 0)
    const nvLed = glow(parts, 0x77ffd6, 0.52, 0.62, 0.52, 0.82)
    const ramLed = glow(parts, c, 0.66, 0, 0.985, -0.36)
    for (let bank = 0; bank < 2; bank++) {
      for (let j = 0; j < 4; j++) {
        const x = (bank === 0 ? -1 : 1) * 0.86,
          z = -0.78 + j * 0.37
        for (let pad = 0; pad < 6; pad++)
          box(modules[bank], 0.024, 0.027, 0.022, brass, x - 0.135 + 0.054 * pad, 0.357, z + 0.134)
      }
    }
    for (let j = 0; j <= 16; j++) box(memory, 0.014, 0.025, 0.46, well, -1.06 + j * 0.1325, 0.114, 0)
    nvme.userData.component = 'nvme'
    memory.userData.component = 'ram'
    const contours = {
      nvme: frame(nvme, 0.93, 0.236, 0.13, 0x68ffcb, 0.94),
      gb10: frame(chip, 0.53, 0.515, 0.482, c, 0.9),
      cooling: frame(cooling.group, 1.126, 0.51, 0.084, 0x82e0ff, 0.9),
      ram: frame(memory, 1.192, 0.352, 0.102, c, 0.94),
    }
    const bill = texture(1024, 160, () => {}),
      tag = new T.Sprite(
        new T.SpriteMaterial({
          map: bill,
          depthTest: false,
          depthWrite: false,
          transparent: true,
          toneMapped: false,
        }),
      )
    tag.scale.set(2.83, 0.442, 1)
    tag.renderOrder = 10
    add(tag, chassis, 0, 1.57, -0.25)
    return {
      chassis,
      front: makeReadout(body),
      chip,
      modules,
      nvme,
      memory,
      cooling,
      guides,
      contours,
      spread: 0,
      body,
      lid,
      parts,
      point,
      top,
      led,
      ledMat,
      paint,
      tag,
      bill,
      stream,
      packets,
      nvRead,
      sourceCells,
      cacheCells,
      cacheRail,
      sourceMat,
      readHead,
      ioBeacon,
      needle,
      fill,
      banks,
      highlight,
      nvLed,
      ramLed,
      loadBar,
      loaded,
      ramp,
      unitRatio: 0,
      open: 0,
      ratio: 0,
      phase: 0,
      read: 0,
      growth: 0,
      record: '',
    }
  }
  const units = [0, 1].map(buildNode)
  const dotsGeo = new T.SphereGeometry(0.055, 10, 8)
  const cables = [-1, 1].map((sign, i) => {
    const path = new T.CatmullRomCurve3(
      [-1.01, -0.8, -0.52, 0, 0.52, 0.8, 1.01].map(
        (x) => new T.Vector3(x, -0.11 + 0.3 * (1 - x * x), sign * (0.54 + 0.34 * (1 - x * x))),
      ),
    )
    mesh(root, new T.TubeGeometry(path, 52, 0.082, 12), wireMat)
    const skin = mesh(
      root,
      new T.TubeGeometry(path, 52, 0.085, 12),
      plain(0x7e9cad, { transparent: true, opacity: 0.26 }),
    )
    for (const end of [-1, 1]) {
      box(root, 0.36, 0.21, 0.26, inner, end * 1.03, -0.12, sign * 0.54)
      box(root, 0.04, 0.215, 0.265, rim, end * 0.92, -0.12, sign * 0.54)
      box(root, 0.236, 0.135, 0.18, well, end * 1.04, -0.013, sign * 0.54)
      box(root, 0.088, 0.012, 0.056, plain(i ? 0x87b9d1 : 0x74ffcb), end * 1.04, 0.061, sign * 0.54)
    }
    const dots = Array.from({ length: 16 }, (_, k) => mesh(root, dotsGeo, plain(color[k % 2])))
    return { path, skin, dots, phase: [0, 0] }
  })

  function caption(u, i, line1, line2) {
    const value = line1 + '•' + line2
    if (u.record === value) return
    u.record = value
    const g = u.bill.image.getContext('2d')
    g.clearRect(0, 0, 1024, 160)
    g.fillStyle = 'rgba(6,12,20,.96)'
    g.beginPath()
    g.roundRect(0, 0, 1024, 160, 20)
    g.fill()
    g.textAlign = 'center'
    g.fillStyle = 'white'
    g.font = '600 55px sans-serif'
    g.fillText(line1, 512, 65, 963)
    g.fillStyle = textColors[i]
    g.font = '500 51px monospace'
    g.fillText(line2, 512, 133, 965)
    u.bill.needsUpdate = true
  }
  let ts,
    seen = 0,
    then = 0,
    flow
  function refresh(r) {
    for (const [i, u] of units.entries()) {
      const { m, e, show, peak } = state.flow[i] || {}
      u.peak = peak
      u.pending = state.flow[i]?.readBudget ? state.flow[i].remaining / state.flow[i].readBudget : null
      u.cache = state.flow[i]?.cache
      u.loading = state.flow[i]?.issue || state.flow[i]?.loading
      u.event = e
      u.show = show
      u.selected = m
      u.read = m?.rpc ? 0 : Math.max(0, m?.read || 0)
      u.growth = Math.max(0, m?.delta || 0)
      const route = m?.rpc && r.routes?.find((x) => x.port === m.port)
      paintReadout(u.front, readoutData(frontSample(r, i, state.flow[i], route)), i)
      const primary = route && state.flow[0]?.m
      const receiving = primary?.peers?.includes(m.port) && (primary?.loading || u.growth > 0)
      const tx = receiving && r.links?.[route.net]?.tx
      u.net = tx > 1e6 ? tx : 0
      u.weightGain = !!(state.flow[i]?.weightGain && !m?.rpc && !u.net)
      u.ramp.color.set(u.net ? 0x78deff : u.weightGain ? 0xffd06a : 0x75ffcc)
      const kind = u.net ? 'rpc' : u.read ? 'disk' : u.weightGain ? 'weights' : 'idle'
      if (canvas.dataset['signal' + i] !== kind) canvas.dataset['signal' + i] = kind
    }
  }
  function drawNode(u, i, dt, r, ok) {
    const n = ok && r?.nodes[i],
      e = u.event
    const target =
      state.mode === 'parts' ||
      state.mode === 'memory' ||
      state.mode === 'route' ||
      (state.mode === 'auto' && (!!e || u.show || state.closeUp === i) && !!n)
        ? 1
        : 0
    const mix = state.paused || state.record?.pause ? 1 : 1 - Math.exp(-dt * 5.7)
    u.open += (target - u.open) * mix
    const o = u.open
    showReadout(u.front, i, n && o > 0.72 && state.mode !== 'parts' && state.mode !== 'solid')
    const explode = state.mode === 'parts'
    u.spread += ((explode ? 1 : 0) - u.spread) * mix
    const lift = u.spread
    u.body.position.y = -0.32 * lift
    u.chip.position.y = 0.24 * lift
    u.modules.forEach((g, j) => g.position.set((j ? 1 : -1) * 0.264 * lift, 0.27 * lift, 0))
    u.nvme.position.y = 0.404 + 0.24 * lift
    u.nvme.position.z = 0.835 + 0.57 * lift
    u.memory.position.y = 0.845 + 0.35 * lift
    u.memory.position.z = -0.39 - 0.123 * lift
    u.guides.visible = lift > 0.72
    u.cooling.group.visible = lift > 0.04
    u.cooling.group.scale.setScalar(Math.max(0.001, lift))
    u.cooling.group.position.y = 1.28 + 0.17 * lift
    if (lift > 0.04) {
      u.cooling.rotors.forEach((wheel, k) => {
        const rpm = n?.storage?.fans?.[k]
        if (rpm > 0)
          wheel.rotation.y = (wheel.rotation.y + (rpm * dt * 2 * Math.PI) / (60 * 90)) % (Math.PI * 2)
      })
    }
    for (const [key, line] of Object.entries(u.contours))
      line.visible = explode && state.inspected === i && state.part === key
    u.lid.visible = o < 0.98
    u.lid.position.y = o * 0.13
    u.lid.scale.z = Math.max(0.015, 1 - o)
    u.lid.position.z = -o * 1.3
    u.parts.visible = o > 0.06
    u.parts.scale.y = 0.01 + o * 0.99
    u.parts.position.y = (1 - o) * 0.24
    u.paint.color.set(n ? color[i] : 0x394252)
    u.ledMat.color.set(n ? color[i] : 0x4b5260).multiplyScalar(n ? 0.31 + (0.69 * n.gpu) / 100 : 1)
    u.led.material.opacity = n ? 0.35 + n.gpu / 170 : 0
    u.point.intensity = n ? n.gpu / 14 : 0
    // During a recorded load, frame the peak of that particular model on this process.
    // The full-node denominator always stays visible in the cards.
    const magnified = !!(
      n &&
      u.peak?.mib &&
      u.selected?.mib != null &&
      (!u.selected.rpc || !u.selected.label.startsWith('RPC '))
    )
    const selected =
      n && n.ram > 0 && u.selected?.mib != null ? u.selected.mib / (magnified ? u.peak.mib : 1024 * n.ram) : 0
    const ratio = magnified ? selected : n && n.ram > 0 && n.gpu_mib != null ? n.gpu_mib / 1024 / n.ram : 0
    const smooth = u.magnified !== magnified ? 1 : mix
    u.magnified = magnified
    u.ratio += (ratio - u.ratio) * smooth
    u.unitRatio += (selected - u.unitRatio) * smooth
    const other = Math.max(0, Math.min(1, u.ratio - u.unitRatio))
    u.fill.scale.x = 2.12 * Math.max(0.00001, other)
    u.fill.position.x = -1.06 + u.fill.scale.x / 2
    u.highlight.scale.x = 2.12 * Math.min(1 - other, Math.max(0.00001, u.unitRatio))
    u.highlight.position.x = -1.06 + 2.12 * other + u.highlight.scale.x / 2
    // The small gauges always use the physical node denominator, including on replay.
    // Two colours partition the measured allocations. They never add RAM to GPU usage.
    const board = n?.ram > 0 && Number.isFinite(n.gpu_mib) ? Math.min(1, n.gpu_mib / (1024 * n.ram)) : 0
    const process = n?.ram > 0 && Number.isFinite(u.selected?.mib) ? u.selected.mib / (1024 * n.ram) : 0
    const background = Math.max(0, board - process)
    u.banks.forEach(({ x, other, active }, j) => {
      const used = Math.min(1, Math.max(0, 8 * board - j))
      const rest = Math.min(used, Math.max(0, 8 * background - j))
      other.visible = rest > 0
      active.visible = used > rest
      other.scale.x = 0.28 * rest
      active.scale.x = 0.28 * (used - rest)
      other.position.x = x - 0.14 + other.scale.x / 2
      active.position.x = x - 0.14 + other.scale.x + active.scale.x / 2
    })
    const tip = u.highlight.position.x + u.highlight.scale.x / 2
    u.needle.position.x = tip
    u.needle.visible = !!n && u.unitRatio > 0.0001
    u.nvRead.visible = !!(magnified && !u.selected.rpc && u.peak.bytes && u.selected.read_total > 0)
    if (u.nvRead.visible) {
      u.nvRead.scale.x = 1.69 * Math.min(1, u.selected.read_total / (u.peak.atReady || u.peak.bytes))
      u.nvRead.position.x = -0.845 + u.nvRead.scale.x / 2
    }
    const weights = u.selected?.load_state
    const fraction = weights?.stage === 'loaded' && u.peak ? 1 : weights?.fraction
    u.loadBar.visible = !!n && Number.isFinite(fraction)
    if (u.loadBar.visible) {
      u.loaded.material.color.setHex(['kernels', 'graphs'].includes(weights?.stage) ? 0xc5a5fe : 0xfde08a)
      u.loaded.scale.x = 2.12 * Math.min(1, Math.max(0.00001, fraction))
      u.loaded.position.x = -1.06 + u.loaded.scale.x / 2
    }
    u.cacheRail.visible = !!(n && u.cache)
    if (u.cacheRail.visible)
      u.cacheCells.forEach((cell, j) => {
        const height = u.cache.cells[j] * 0.092
        cell.visible = height > 0
        cell.scale.z = height
        cell.position.z = 0.046 - height / 2
      })
    if (u.cacheRail.visible) {
      if (canvas.dataset['cache' + i] !== String(u.cache.pct))
        canvas.dataset['cache' + i] = String(u.cache.pct)
    } else if (canvas.dataset['cache' + i] != null) delete canvas.dataset['cache' + i]
    // Green only when the observed read count at readiness is known. In live view
    // the gold overlay shows remaining text weights or files in the current shard batch.
    const measured = Number.isFinite(u.pending)
    const native = ['text_model', 'safetensors'].includes(weights?.stage) && Number.isFinite(fraction)
    const outstanding =
      n && !u.selected?.rpc ? Math.max(0, Math.min(1, measured ? u.pending : native ? 1 - fraction : 0)) : 0
    const startX = outstanding > 0 ? -0.8 + 1.49 * (1 - outstanding) : 0.57
    u.sourceMat.color.setHex(measured ? 0x5ce8b6 : 0xf6ce6b)
    u.sourceCells.forEach((cell, j) => {
      const part = Math.max(0, Math.min(1, outstanding * 4 - 3 + j))
      cell.visible = part > 0
      cell.scale.x = Math.max(0.0001, part)
      cell.position.x = -0.65 + 0.397 * j + 0.1525 * (1 - part)
    })
    u.readHead.visible = outstanding > 0
    u.readHead.position.x = startX
    u.nvLed.position.set(startX, 0.52 + 0.24 * lift, 0.82 + 0.57 * lift)
    u.nvLed.visible = !!n && u.read > 0
    u.ramLed.visible = !!n && u.growth > 0
    u.ramLed.position.set(tip, 0.985 + 0.35 * lift, -0.36 - 0.123 * lift)
    u.ramLed.material.opacity = Math.min(0.91, 0.18 + Math.log2(1 + u.growth) * 0.061)
    u.tag.visible =
      !explode &&
      !!n &&
      (state.closeUp == null || state.closeUp === i) &&
      (state.mode !== 'route' || manual || Math.abs(controls.target.x - u.chassis.position.x) < 3.13) &&
      (o > 0.55 || (!!n.storage.models.some((m) => m.gen?.active) && state.mode === 'solid'))
    if (u.tag.visible) {
      const readingOnFace = u.front.board.visible && ['io', 'weights'].includes(u.front.value?.kind)
      const read = !readingOnFace && u.read > 0 ? ' ↓ ' + (u.read / 1e6).toFixed(1).replace('.',',') + ' MB/s' : ''
      const rawName = u.selected?.label || e?.model || 'Sin motor observado'
      // Keep the 3D label readable. The full model identifier remains in the cards.
      const concise = rawName
        .replace(/-UD-Q.+|-(?:AD-)?Q8_0$|-(?:AD-)?Q4_K_M$/i, '')
        .replace(/-abliterated$/i, '')
        .replace(/^Huihui-/i, '')
      const first =
        (u.selected?.parts ? u.selected.parts + (u.selected.parts > 1 ? ' etapas · ' : ' etapa · ') : '') +
        (concise.length <= 26 ? concise : concise.slice(0, 23) + '…')
      const label = e
        ? {
            exit: 'Fin',
            grow: 'Carga',
            read: 'Lectura',
            shrink: 'Liberación',
            start: 'Inicio',
            switch: 'Cambio',
            ready: 'Listo',
          }[e.kind] + ' · '
        : ''
      const gib = (mib) => (mib / 1024).toFixed(2).replace('.', ',')
      const total = n.gpu_mib == null ? '—' : gib(n.gpu_mib) + ' GiB'
      const delta = u.selected?.delta
        ? '  ' + (u.selected.delta > 0 ? '+' : '') + u.selected.delta + ' MiB'
        : ''
      const process = u.selected?.mib != null ? gib(u.selected.mib) + ' GiB' : total
      // A growing GPU allocation can overlap generation. Prioritize a current operation.
      const prefix = u.selected?.rpc
        ? first.startsWith('RPC ') ? '' : 'RPC · '
        : u.front.value?.kind === 'active'
          ? 'En uso · '
          : u.front.value?.kind === 'input'
            ? 'Entrada · '
            : u.loading
              ? u.loading + ' · '
              : e?.kind === 'grow' && u.selected?.ready === true
                ? 'Reserva · '
                : label
      caption(
        u,
        i,
        prefix + first,
        e?.kind === 'exit' && !u.selected
          ? 'Proceso liberado'
          : u.selected?.parts && !u.selected.paired
            ? 'Señal parcial · faltan etapas'
            : magnified
              ? 'GPU ' + gib(u.selected.mib) + ' / ' + gib(u.peak.mib) + ' GiB pico'
              : (u.selected?.mib != null ? 'Proceso ' : 'GPU ') + process + (read || delta),
      )
    }
    const transfer = u.read || u.net || (u.weightGain ? 1 : 0)
    if (transfer > 0 && n) u.phase = (u.phase + dt * state.speed * (1 + Math.log10(1 + transfer) / 9)) % 1
    u.stream.visible = !!n && transfer > 0
    u.ioBeacon.visible = u.stream.visible
    if (u.stream.visible) {
      const reach = Math.max(-0.98, Math.min(0.98, tip))
      const trail = (p, t, x) => {
        if (u.net) {
          p.position.set(
            -1.36 + (reach + 1.36) * t,
            0.25 + (0.74 + 0.35 * lift) * t + 0.23 * Math.sin(t * Math.PI),
            -0.54 + (0.23 - 0.123 * lift) * t + x * Math.sin(t * Math.PI),
          )
          return
        }
        p.position.set(
          startX + (reach - startX) * t + x * Math.sin(t * Math.PI),
          0.54 + 0.24 * lift + (0.45 + 0.11 * lift) * t + 0.06 * Math.sin(t * Math.PI),
          0.8 + 0.57 * lift - (1.11 + 0.693 * lift) * t,
        )
      }
      trail(u.ioBeacon, u.phase, 0)
      u.packets.forEach((p, k) => {
        p.visible = k < 4 || (transfer > 1e6 && k < 8) || transfer > 1e8
        if (!p.visible) return
        const t = (u.phase + k * 0.253 + Math.floor(k / 4) * 0.08) % 1
        trail(p, t, ((k % 3) - 1) * 0.12)
        p.rotation.y = u.net ? Math.atan2(reach + 1.36, 0.23) : -Math.atan2(reach - startX, 1.11)
      })
    }
  }
  let transition = null,
    press = null
  const picker = new T.Raycaster()
  const requestedNode = Number(new URLSearchParams(location.search).get('node'))
  state.closeUp = [1, 2].includes(requestedNode) ? requestedNode - 1 : null
  // Use elapsed time only for the camera. The PCIe/NVMe and RPC trails require live counters.
  let pairDistance = 10,
    nearDistance = 8,
    following = false,
    manual = false
  const destination = new T.Vector3(),
    look = new T.Vector3()
  function ease(t, from, to) {
    const u = Math.min(1, Math.max(0, (t - from) / (to - from)))
    return u * u * (3 - 2 * u)
  }
  function followRoute(ok, dt) {
    if (state.mode !== 'route' || manual || state.paused) return
    const g = ok && state.guide
    let pan = 0,
      zoom = 0,
      yaw = -0.11
    if (g?.move) {
      // Long replays have a measured duration. On live input, hold on the source
      // before pulling back to show both nodes. Never forecast the end time.
      const t = g.step
      if (t != null) {
        const a = ease(t, 0, 0.13) * (1 - ease(t, 0.32, 0.49))
        const b = g.split ? ease(t, 0.54, 0.69) * (1 - ease(t, 0.81, 0.97)) : 0
        const local = !g.split ? ease(t, 0.1, 0.3) * (1 - ease(t, 0.71, 0.96)) : a
        zoom = local + b
        pan = (g.node === 0 ? -1 : 1) * (local - b)
        yaw = -0.11 + 0.45 * local - 0.25 * b
      } else if (Number.isFinite(g.age)) {
        zoom = ease(g.age, 0, 4) * (1 - ease(g.age, 7, 13))
        pan = (g.node === 0 ? -1 : 1) * zoom
        yaw = -0.11 - 0.42 * pan
      }
    }
    const distance = pairDistance + (nearDistance - pairDistance) * zoom
    look.set(2.45 * pan, 0.19 + 0.21 * zoom, 0)
    destination
      .set(yaw, 0.545 + 0.245 * zoom, 0.84 - 0.18 * zoom)
      .normalize()
      .multiplyScalar(distance)
      .add(look)
    const blend = state.record?.pause || !following ? 1 : 1 - Math.exp(-dt * 3.4)
    camera.position.lerp(destination, blend)
    controls.target.lerp(look, blend)
    following = true
    const x = controls.target.x
    canvas.dataset.routeView = x < -1.35 ? '1' : x > 1.35 ? '2' : 'both'
    canvas.dataset.routeStep = g?.step == null ? 'live' : String(Math.round(1000 * g.step))
  }
  let partMode = false,
    beforePart = null
  state.lookPart = (i, key, smooth = true) => {
    state.closeUp = key === 'net' ? null : i
    canvas.dataset.part = key
    root.rotation.y = 0
    resize(smooth)
  }
  state.onSceneMode = () => {
    manual = false
    const was = following
    following = false
    delete canvas.dataset.routeView
    delete canvas.dataset.routeStep
    if (state.mode === 'parts') {
      if (!partMode) beforePart = state.closeUp
      partMode = true
      state.lookPart(state.inspected, state.part)
      return
    }
    const leaving = partMode
    if (partMode) {
      partMode = false
      delete canvas.dataset.part
      state.closeUp = beforePart
    }
    if (state.mode === 'route') {
      state.closeUp = null
      root.rotation.y = 0
      resize()
    } else if (was || leaving) resize(true)
  }
  // Project the anchors every time the orbit changes. Label coordinates are
  // screen pixels. Every value is still taken from the corresponding sample.
  const callouts = document.querySelector('#partLabels')
  const labels = [...callouts.querySelectorAll('button')]
  const ends = labels.map((button) => ({
    button,
    key: button.dataset.anchor,
    line: callouts.querySelector('.' + button.dataset.anchor + ' path'),
    dot: callouts.querySelector('.' + button.dataset.anchor + ' circle'),
    pos: new T.Vector3(),
    drawn: '',
  }))
  function annotations() {
    const idx = state.inspected
    const u = units[idx]
    const on = partMode && state.part !== 'net' && u?.spread > 0.82 && canvas.clientWidth >= 696
    if (callouts.hidden === on) callouts.hidden = !on
    if (!on) return
    const rect = canvas.getBoundingClientRect()
    if (!rect.width || !rect.height) return
    camera.updateMatrixWorld()
    const w = rect.width,
      h = rect.height
    const limit = Math.min(392, w * 0.5 - 20)
    for (const ep of ends) {
      const { key, pos, button, line, dot } = ep
      const left = key === 'cooling' || key === 'gb10'
      const x = w * 0.5 + (left ? -1 : 1) * limit
      const y = h * { nvme: 0.717, ram: 0.415, gb10: 0.642, cooling: 0.335 }[key]
      const coord =
        key === 'cooling' ? u.cooling.group : key === 'ram' ? u.memory : key === 'gb10' ? u.chip : u.nvme
      if (key === 'cooling') pos.set(-0.5, 0.165, 0.04)
      else if (key === 'nvme') pos.set(0.655, 0.14, 0.012)
      else if (key === 'ram') pos.set(0.82, 0.13, 0)
      else pos.set(-0.26, 0.5, -0.22)
      coord.updateWorldMatrix(true, false)
      pos.applyMatrix4(coord.matrixWorld).project(camera)
      const px = Math.round(((pos.x + 1) * w) / 2),
        py = Math.round(((1 - pos.y) * h) / 2)
      if (![px, py, pos.z].every(Number.isFinite)) {
        // A resize or the first projected frame may precede a valid transform.
        line.parentNode.style.display = 'none'
        ep.drawn = ''
        continue
      }
      const bounds = px < 0 || py < 0 || px > w || py > h || pos.z > 1 || pos.z < -1
      const keyframe = [px, py, x, y, bounds].join('/')
      if (keyframe === ep.drawn) continue
      ep.drawn = keyframe
      const end = Math.round(x + (left ? 117 : -117))
      button.style.left = Math.round(x - (left ? 0 : 117)) + 'px'
      button.style.top = Math.round(y) + 'px'
      line.parentNode.style.display = bounds ? 'none' : ''
      line.setAttribute('d', `M${end},${Math.round(y)} H${Math.round(end + (px - end) * 0.4)} L${px},${py}`)
      dot.setAttribute('cx', px)
      dot.setAttribute('cy', py)
    }
  }
  function manualView() {
    if (state.mode !== 'route') return
    manual = true
    canvas.dataset.routeView = 'manual'
  }
  function resize(smooth = false) {
    const w = canvas.clientWidth,
      h = canvas.clientHeight
    if (!w || !h) return
    renderer.setSize(w, h, false)
    camera.aspect = w / h
    camera.updateProjectionMatrix()
    const avail = 0.974
    const focus = units[state.closeUp]
    const normal = Math.max(8.12, 15.8 / camera.aspect / avail)
    pairDistance = normal * 1.1
    nearDistance = Math.max(7.82, 7.8 / camera.aspect / avail)
    const dist = focus
      ? Math.max(
          partMode ? (w < 700 ? 11.6 : h < 330 ? 10.95 : 9.8) : 7.7,
          (partMode ? 9.35 : 7.9) / camera.aspect / avail,
        )
      : partMode
        ? normal * 1.13
        : normal
    const target = new T.Vector3(focus?.chassis.position.x || 0, partMode ? 0.585 : focus ? 0.42 : 0.19, 0)
    const position = focus
      ? new T.Vector3(
          (state.closeUp ? -1 : 1) * (partMode ? 0.305 : 0.19),
          partMode ? 0.57 : 0.694,
          partMode ? 0.789 : 0.71,
        )
      : new T.Vector3(-0.102, 0.555, 0.823)
    position.normalize().multiplyScalar(dist)
    if (focus) position.add(target)
    canvas.dataset.node = focus ? String(state.closeUp + 1) : 'both'
    canvas.title = partMode
      ? 'Pulsa el NVMe, el chip, la memoria o los ventiladores'
      : focus
        ? 'Pulsa la Spark para volver a la pareja'
        : 'Pulsa una Spark para acercarte · Arrastra para girar'
    document.body.dataset.node = canvas.dataset.node
    if (smooth && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      transition = {
        target,
        position,
        from: camera.position.clone(),
        base: controls.target.clone(),
        start: performance.now(),
      }
    } else {
      transition = null
      controls.target.copy(target)
      camera.position.copy(position)
      controls.update()
    }
  }
  function focusNode(index) {
    if (state.mode === 'parts') {
      if (index === null) state.lookPart(state.inspected, state.part)
      else state.inspect(index, state.part === 'net' ? 'gb10' : state.part)
      return
    }
    manualView()
    state.closeUp = state.closeUp === index ? null : index
    root.rotation.y = 0
    resize(true)
  }
  controls.addEventListener('start', () => {
    manualView()
    transition = null
  })
  new ResizeObserver(() => {
    resize()
    if (partMode) {
      camera.updateMatrixWorld()
      annotations()
    }
  }).observe(canvas)
  document.querySelector('#reset').onclick = () => {
    focusNode(null)
  }
  document.querySelector('#nodes').addEventListener('click', (e) => {
    const button = e.target.closest('button[data-zoom]')
    if (button) focusNode(+button.dataset.zoom)
  })
  canvas.addEventListener('pointerdown', (e) => {
    press = e.isPrimary && e.button === 0 ? { x: e.clientX, y: e.clientY, id: e.pointerId } : null
  })
  canvas.addEventListener('pointercancel', () => {
    press = null
  })
  canvas.addEventListener('pointerup', (e) => {
    const hit = press
    press = null
    if (!hit || hit.id !== e.pointerId || Math.hypot(e.clientX - hit.x, e.clientY - hit.y) > 5) return
    const box = canvas.getBoundingClientRect()
    picker.setFromCamera(
      { x: ((e.clientX - box.left) * 2) / box.width - 1, y: 1 - ((e.clientY - box.top) * 2) / box.height },
      camera,
    )
    if (state.mode === 'parts') {
      const hit = picker
        .intersectObjects([...units.map((u) => u.parts), ...cables.map((c) => c.skin)], true)
        .find((x) => {
          if (!x.object.isMesh) return false
          let p = x.object
          while (p) {
            if (!p.visible) return false
            p = p.parent
          }
          return true
        })
      if (hit) {
        if (cables.some((c) => hit.object === c.skin)) return state.inspect(state.inspected, 'net')
        let obj = hit.object,
          key = 'gb10'
        while (obj && !units.some((u) => u.parts === obj)) {
          key = obj.userData.component || key
          obj = obj.parent
        }
        const idx = units.findIndex((u) => u.parts === obj)
        if (idx >= 0) state.inspect(idx, key)
      }
      return
    }
    const hits = units
      .map((u, i) => {
        const pieces = [u.body, u.lid, u.parts].filter((group) => group.visible)
        const collision = picker
          .intersectObjects(pieces, true)
          .find((v) => v.object.visible && v.object.isMesh)
        return { i, d: collision?.distance ?? Infinity }
      })
      .sort((a, b) => a.d - b.d)
    if (Number.isFinite(hits[0].d)) focusNode(hits[0].i)
    else if (state.closeUp != null) focusNode(null)
  })
  addEventListener('keydown', (e) => {
    if (e.target.matches('input,button,select')) return
    if (e.key === '1' || e.key === '2') focusNode(Number(e.key) - 1)
    if (e.key === 'Escape' && state.closeUp != null) focusNode(null)
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      manualView()
      const sign = e.key === 'ArrowLeft' ? -1 : 1
      if (state.closeUp == null) root.rotation.y += sign * 0.14
      else
        camera.position
          .sub(controls.target)
          .applyAxisAngle(new T.Vector3(0, 1, 0), -sign * 0.14)
          .add(controls.target)
    }
  })
  resize()
  if (state.mode === 'route' || state.mode === 'parts') state.onSceneMode()
  canvas.addEventListener('webglcontextlost', (e) => {
    e.preventDefault()
    document.querySelector('#fallback').hidden = false
  })
  canvas.addEventListener('webglcontextrestored', () => (document.querySelector('#fallback').hidden = true))
  renderer.setAnimationLoop((now) => {
    if (document.hidden || now - then < 1000 / 40) return
    const dt = state.paused || state.record?.pause ? 0 : Math.min(0.1, (now - then) / 1000)
    then = now
    const r = state.row
    if (ts !== r?.ts) {
      ts = r?.ts
      seen = now
    }
    if (flow !== state.flow) {
      flow = state.flow
      if (r) refresh(r)
    }
    const ok = !!r && ((!state.offline && now - seen < 4000) || !!state.record)
    followRoute(ok, dt)
    units.forEach((u, i) => drawNode(u, i, dt, r, ok))
    cables.forEach(({ path, skin, phase, dots }, i) => {
      const l = ok && r.links[i]
      skin.material.color.set(
        !l
          ? 0x3c4655
          : l.up === false
            ? 0xec644a
            : r.routes?.some((route) => route.net === i)
              ? 0x72cfb9
              : 0x688398,
      )
      const rates = [l?.tx, l?.rx]
      for (let j = 0; j < 2; j++)
        phase[j] = (phase[j] + (dt * state.speed * Math.log10(1 + (rates[j] || 0))) / 12) % 1
      dots.forEach((d, k) => {
        const j = k % 2,
          v = rates[j] || 0
        const count = v > 0 ? Math.min(8, Math.max(1, Math.floor(Math.log10(v + 1)) - 1)) : 0
        d.visible = !!l && Math.floor(k / 2) < count
        if (!d.visible) return
        const t = (phase[j] + Math.floor(k / 2) / count) % 1
        path.getPointAt(j ? 1 - t : t, d.position)
        d.position.y += 0.084
        d.position.z += j ? -0.054 : 0.054
        d.scale.setScalar(v > 1000000 ? 1 : 0.6)
      })
    })
    if (transition) {
      const t = Math.max(0, Math.min(1, (now - transition.start) / 580))
      const mix = t * t * (3 - 2 * t)
      controls.target.lerpVectors(transition.base, transition.target, mix)
      camera.position.lerpVectors(transition.from, transition.position, mix)
      if (t === 1) transition = null
    }
    controls.update()
    renderer.render(scene, camera)
    annotations()
  })
} catch (error) {
  console.warn('Vista ligera', error.name)
  document.querySelector('#fallback').hidden = false
}
