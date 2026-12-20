import { world, atmosphere, resizeCanvas, drawGraph, drawMotion, clamp } from './galaxy.js'
import { icon } from './icons.js'
import { escape, plural } from './catalog.js'

const byId = (id) => document.getElementById(id)
const home = () => ({ x: 0, y: 0, z: 1 })
const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y)
const midpoint = (a, b) => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 })
const motionQuery = matchMedia('(prefers-reduced-motion: reduce)')

export function createMap(db, select) {
  const space = byId('space'),
    canvas = byId('graph'),
    sky = byId('sky'),
    motion = byId('motion')
  const labels = byId('labels'),
    tip = byId('point-tip'),
    readout = byId('zoom-readout')
  const pointers = new Map()
  let graph,
    ctx,
    dpr,
    pad,
    camera = home(),
    painted = home(),
    target = home()
  let active,
    focus,
    hover,
    jump,
    dragging = false,
    start,
    lastPaint = 0
  let redraw,
    loop,
    frame,
    refresh,
    enabled = false,
    time = 0,
    lastFrame = 0
  let showCoverage = false
  let motionOn = !motionQuery.matches
  try {
    if (localStorage.getItem('motion') === 'off') motionOn = false
  } catch {}

  const point = (e) => {
    const rect = space.getBoundingClientRect()
    return { x: e.clientX - rect.left, y: e.clientY - rect.top }
  }
  const screen = (p) => ({ x: p.x * camera.z + camera.x, y: p.y * camera.z + camera.y })
  function constrain(c) {
    const { w, h } = graph,
      z = clamp(c.z, 0.65, 5)
    return { x: clamp(c.x, w * (0.25 - z), w * 0.75), y: clamp(c.y, h * (0.25 - z), h * 0.75), z }
  }
  function showTip(node) {
    if (!node || camera.z >= 1.72 || dragging) {
      tip.hidden = true
      return
    }
    const p = screen(node)
    tip.textContent = node.field
      ? plural(node.field.topics.length, 'topic') +
        ' · ' +
        plural(node.field.questions.length, 'question') +
        ' · ' +
        plural(node.field.tasks.length, 'open task')
      : node.topic.title
    tip.hidden = false
    tip.style.left = clamp(p.x, tip.clientWidth / 2 + 8, graph.w - tip.clientWidth / 2 - 8) + 'px'
    tip.style.top = Math.max(6, p.y - tip.clientHeight - 14) + 'px'
  }
  function highlight(node) {
    if (hover === node) return
    hover = node
    showTip(node)
    space.classList.toggle('pointed', !!node)
    if (!motionOn) paintMotion()
  }
  function addLabel(p, topic) {
    const item = topic ? p.topic : p.field
    const a = document.createElement('a')
    a.className = topic ? 'topic-label' : 'field-label'
    a.href = (topic ? '#topic/' : '#field/') + item.id
    a.style.setProperty('--accent', topic ? item.field.color : item.color)
    a.innerHTML = topic
      ? escape(item.title)
      : icon(item.id, 18) + '<span>' + escape(item.title) + '</span>'
    if (!topic && showCoverage) {
      const percent = Math.round((item.covered * 100) / item.questions.length)
      a.innerHTML += ' <span class="fraction">' + percent + '%</span>'
      a.setAttribute(
        'aria-description',
        item.covered + ' of ' + item.questions.length + ' questions have findings'
      )
    } else a.setAttribute('aria-label', item.title + ', ' + plural(item.questions.length, 'question'))
    a.addEventListener('pointerenter', () => {
      if (!dragging) highlight(p)
    })
    a.addEventListener('pointerleave', () => highlight(null))
    a.addEventListener('focus', () => highlight(p))
    a.addEventListener('blur', () => highlight(null))
    a.addEventListener('click', (e) => {
      if (e.metaKey || e.ctrlKey || e.shiftKey) return
      e.preventDefault()
      if (!dragging) select(item)
    })
    labels.append(a)
    p.el = a
  }

  function position() {
    const factor = camera.z / painted.z
    const dx = camera.x - factor * painted.x + (factor - 1) * pad
    const dy = camera.y - factor * painted.y + (factor - 1) * pad
    canvas.style.transform = 'translate3d(' + dx + 'px,' + dy + 'px,0) scale(' + factor + ')'
    const close = camera.z >= 1.72
    const shown = []
    function place(p, allow, offset) {
      const { x, y } = screen(p)
      const hidden = !allow || x < 0 || y < 0 || x > graph.w || y + offset > graph.h
      p.el.hidden = hidden
      if (hidden) return
      const px = clamp(x, p.width / 2 + 6, graph.w - p.width / 2 - 6)
      let py = y + offset
      if (p.topic) {
        const collides = (yy) =>
          shown.some((a) => Math.abs(a.x - px) < (a.width + p.width) / 2 + 4 && Math.abs(a.y - yy) < 32)
        if (collides(py)) py = y - 40
        if (collides(py) || py < 0) {
          p.el.hidden = true
          return
        }
      }
      shown.push({ x: px, y: py, width: p.width })
      p.el.style.transform =
        'translate3d(' + Math.round(px - p.width / 2) + 'px,' + Math.round(py) + 'px,0)'
    }
    for (const p of graph.fields) {
      place(p, true, graph.compact ? 9 : 14)
      p.el.classList.toggle('selected', p.field === active)
    }
    for (const p of graph.points.values()) {
      const selected = p.topic === focus
      p.el.classList.toggle('selected', selected)
      place(p, close && (!active || p.topic.field === active || camera.z > 2.8), 12)
    }
    readout.textContent = Math.round(camera.z * 100) + '%'
    readout.setAttribute('aria-label', readout.textContent + ' zoom, reset map')
    if (!motionOn || !loop) paintMotion()
  }

  function paintMotion() {
    if (!ctx || !enabled) return
    drawMotion(ctx, graph, camera, time, hover?.field || hover?.topic || focus || active)
  }
  function pulse(now) {
    if (!enabled || document.hidden || !motionOn) {
      loop = 0
      return
    }
    if (now - lastFrame > 42) {
      time += Math.min(100, now - lastFrame) / 1000
      lastFrame = now
      paintMotion()
    }
    loop = requestAnimationFrame(pulse)
  }
  function startPulse() {
    if (!loop && motionOn && enabled && !document.hidden) loop = requestAnimationFrame(pulse)
  }
  function render() {
    if (!enabled || !graph) return
    clearTimeout(redraw)
    painted = { ...camera }
    drawGraph(canvas, graph, camera, dpr, pad)
    lastPaint = performance.now()
    position()
  }
  function moved() {
    position()
    clearTimeout(redraw)
    if (
      performance.now() - lastPaint > 300 &&
      (Math.abs(painted.x - camera.x) > pad || Math.abs(painted.y - camera.y) > pad)
    )
      render()
    else redraw = setTimeout(render, 115)
  }
  function stop() {
    if (jump) cancelAnimationFrame(jump)
    jump = 0
    clearTimeout(redraw)
  }
  function go(to, animate = true) {
    stop()
    highlight(null)
    target = constrain(to)
    const from = { ...camera }
    if (
      !animate ||
      motionQuery.matches ||
      (distance(from, target) < 0.1 && Math.abs(from.z - target.z) < 0.001)
    ) {
      camera = { ...target }
      render()
      return
    }
    const t0 = performance.now()
    const tick = (now) => {
      const t = clamp((now - t0) / 400, 0, 1),
        a = 1 - (1 - t) ** 3
      for (const k of ['x', 'y', 'z']) camera[k] = from[k] + a * (target[k] - from[k])
      position()
      if (t < 1) jump = requestAnimationFrame(tick)
      else {
        jump = 0
        render()
      }
    }
    jump = requestAnimationFrame(tick)
  }
  function focusView(animate = true) {
    if (!active) {
      go(home(), animate)
      return
    }
    const p = graph.fields.find((a) => a.field === active)
    const { w, h, compact } = graph
    const small = compact || w < 800
    const centerX = small ? w / 2 : (w - byId('panel').offsetWidth - 24) / 2
    const centerY = small ? h * 0.22 : h * 0.48
    const z = clamp(Math.min(centerX * 0.87, h * (small ? 0.16 : 0.36)) / p.r, 1.84, 3.2)
    go({ x: centerX - p.x * z, y: centerY - p.y * z, z }, animate)
  }
  function zoom(factor, anchor = { x: graph.w / 2, y: graph.h / 2 }, animated = true) {
    const prev = animated ? target : camera
    const z = clamp(prev.z * factor, 0.65, 5)
    const to = constrain({
      x: anchor.x + ((prev.x - anchor.x) * z) / prev.z,
      y: anchor.y + ((prev.y - anchor.y) * z) / prev.z,
      z,
    })
    if (animated) go(to)
    else {
      stop()
      highlight(null)
      camera = to
      target = { ...camera }
      moved()
    }
  }
  function resize(force = false) {
    const w = space.clientWidth,
      h = space.clientHeight
    if (!enabled || !w || !h || (!force && graph?.w === w && graph?.h === h)) return
    stop()
    graph = world(w, h, db)
    dpr = Math.min(window.devicePixelRatio || 1, 2, Math.sqrt(5500000 / (w * h)))
    pad = Math.round(Math.min(230, w * 0.16))
    canvas.style.left = canvas.style.top = -pad + 'px'
    atmosphere(sky, w, h, dpr)
    ctx = resizeCanvas(motion, w, h, dpr)
    labels.replaceChildren()
    for (const p of graph.fields) addLabel(p, false)
    for (const p of graph.points.values()) addLabel(p, true)
    for (const p of [...graph.fields, ...graph.points.values()]) p.width = p.el.offsetWidth
    focusView(false)
    startPulse()
  }
  function nearest(pos, touch) {
    const r = touch ? 19 : 10
    for (const p of graph.points.values()) if (distance(pos, screen(p)) < r) return p
    for (const p of graph.fields) if (distance(pos, screen(p)) < (touch ? 33 : 20)) return p
  }
  space.addEventListener(
    'wheel',
    (e) => {
      e.preventDefault()
      const delta = clamp(e.deltaY * (e.deltaMode ? 14 : 1), -100, 100)
      zoom(Math.exp(-delta * (e.ctrlKey ? 0.012 : 0.0025)), point(e), false)
    },
    { passive: false }
  )
  space.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || e.metaKey || e.ctrlKey) return
    const p = point(e)
    pointers.set(e.pointerId, p)
    if (pointers.size === 1) {
      start = { ...p }
      dragging = false
    } else dragging = true
    if (!e.target.closest('a')) space.setPointerCapture(e.pointerId)
  })
  space.addEventListener('pointermove', (e) => {
    const pos = point(e)
    if (!pointers.has(e.pointerId)) {
      if (e.pointerType === 'mouse' && !e.target.closest('a')) highlight(nearest(pos, false))
      return
    }
    const prev = pointers.get(e.pointerId)
    const original = [...pointers.values()]
    pointers.set(e.pointerId, pos)
    if (!dragging && distance(start, pos) < 5) return
    if (!space.hasPointerCapture(e.pointerId)) space.setPointerCapture(e.pointerId)
    dragging = true
    space.classList.add('grabbing')
    stop()
    highlight(null)
    if (pointers.size === 2) {
      const pts = [...pointers.values()]
      const a = midpoint(...original),
        b = midpoint(...pts)
      const z = clamp((camera.z * distance(...pts)) / Math.max(1, distance(...original)), 0.65, 5)
      camera = constrain({
        x: b.x + ((camera.x - a.x) * z) / camera.z,
        y: b.y + ((camera.y - a.y) * z) / camera.z,
        z,
      })
    } else {
      camera = constrain({ x: camera.x + pos.x - prev.x, y: camera.y + pos.y - prev.y, z: camera.z })
    }
    target = { ...camera }
    if (!frame)
      frame = requestAnimationFrame(() => {
        frame = 0
        moved()
      })
  })
  function end(e) {
    if (!pointers.delete(e.pointerId)) return
    if (!pointers.size) {
      space.classList.remove('grabbing')
      if (!dragging && e.type === 'pointerup' && !e.target.closest('a')) {
        const node = nearest(point(e), e.pointerType !== 'mouse')
        if (node) select(node.topic || node.field)
      }
      if (dragging)
        setTimeout(() => {
          dragging = false
        }, 0)
    }
  }
  for (const name of ['pointerup', 'pointercancel', 'lostpointercapture'])
    space.addEventListener(name, end)
  space.addEventListener('pointerleave', (e) => {
    highlight(null)
    if (!space.hasPointerCapture(e.pointerId)) pointers.delete(e.pointerId)
  })
  space.addEventListener('dblclick', (e) => {
    if (!e.target.closest('a')) zoom(1.5, point(e))
  })
  document.addEventListener('visibilitychange', startPulse)
  motionQuery.addEventListener('change', (e) => {
    motionOn = !e.matches
    startPulse()
  })
  new ResizeObserver(() => {
    clearTimeout(refresh)
    refresh = setTimeout(() => resize(), 70)
  }).observe(space)
  document.fonts.ready.then(() => {
    if (enabled) resize(true)
  })
  return {
    open(field, topic, layer) {
      const redrawLabels = showCoverage !== layer
      showCoverage = layer
      const changed = active !== field || !enabled
      enabled = true
      active = field
      focus = topic
      if (redrawLabels || !graph || graph.w !== space.clientWidth || graph.h !== space.clientHeight)
        resize(true)
      else if (changed) focusView()
      else position()
      startPulse()
    },
    close() {
      enabled = false
      stop()
      highlight(null)
    },
    zoom,
    reset() {
      go(home())
    },
    get moving() {
      return motionOn
    },
    toggleMotion() {
      motionOn = !motionOn
      try {
        localStorage.setItem('motion', motionOn ? 'on' : 'off')
      } catch {}
      startPulse()
      return motionOn
    },
  }
}
