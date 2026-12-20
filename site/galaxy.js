import { anchors, values } from './catalog.js'

const TAU = 2 * Math.PI
export const clamp = (n, min, max) => Math.max(min, Math.min(n, max))

// A fixed seed keeps each field recognizable across redraws, devices and zoom levels.
function rng(id) {
  let n = 57931
  for (const c of id) n = Math.imul(n ^ c.charCodeAt(0), 2654435761)
  return () => {
    n = (Math.imul(1664525, n) + 1013904223) | 0
    return (n >>> 0) / 4294967296
  }
}
function gaussian(rand) {
  return Math.sqrt(-2 * Math.log(1 - rand())) * Math.cos(TAU * rand())
}
function shift(center, a, r, aspect, tilt) {
  const u = Math.cos(a) * r
  const v = Math.sin(a) * r * aspect
  return {
    x: center.x + u * Math.cos(tilt) - v * Math.sin(tilt),
    y: center.y + v * Math.cos(tilt) + u * Math.sin(tilt),
  }
}

const portrait = [
  [0.26, 0.228],
  [0.731, 0.239],
  [0.27, 0.383],
  [0.747, 0.398],
  [0.264, 0.531],
  [0.728, 0.534],
  [0.244, 0.671],
  [0.737, 0.682],
  [0.265, 0.807],
  [0.724, 0.818],
]
const tablet = [
  [0.184, 0.235],
  [0.511, 0.18],
  [0.819, 0.255],
  [0.286, 0.408],
  [0.667, 0.387],
  [0.18, 0.61],
  [0.496, 0.57],
  [0.809, 0.622],
  [0.343, 0.786],
  [0.678, 0.812],
]

// Automatic layout for an expanded atlas. No website edits are needed for a new field.
function grid(i, n, w, h) {
  const cols = Math.ceil(Math.sqrt((n * w) / h))
  const rows = Math.ceil(n / cols)
  const row = Math.floor(i / cols)
  const count = Math.min(n - cols * row, cols)
  return [((i % cols) + 0.5) / count, 0.135 + (0.75 * (row + 0.5)) / rows]
}

export function world(w, h, db) {
  const compact = w < 610 && h >= w
  const slim = !compact && w / h < 1.12
  const wide = w / h > 2.3
  const sorted = values(db.fields).sort(
    (a, b) => Object.keys(anchors).indexOf(a.id) - Object.keys(anchors).indexOf(b.id)
  )
  const expanded = sorted.some((f) => !Object.hasOwn(anchors, f.id))
  const points = new Map()
  const dim = compact
    ? Math.min(w * 0.225, h * 0.083)
    : slim
      ? Math.min(w * 0.18, h * 0.124)
      : Math.min(w * 0.128, h * 0.218)
  const fields = sorted.map((field, i) => {
    const [, left, top, tilt, scale] = field.layout
    let [x, y] = expanded
      ? grid(i, sorted.length, w, h)
      : compact
        ? portrait[i]
        : slim
          ? tablet[i]
          : [left, top]
    if (wide && !expanded) {
      x = 0.5 + (x - 0.5) * Math.max(0.76, Math.min(1, (2.6 * h) / w))
      y = 0.1 + 0.84 * y
    }
    const r = dim * scale * (expanded ? Math.min(1, Math.sqrt(10 / sorted.length)) : 1)
    const center = { x: w * x, y: h * y, r, tilt, field }
    const rand = rng(field.id)
    const start = rand() * TAU
    center.nodes = field.topics.map((topic, n) => {
      const angle = start + (TAU * (n + rand() * 0.15)) / field.topics.length
      const offset = (0.62 + 0.22 * rand()) * r
      const point = shift(center, angle, offset, 0.75, tilt)
      const node = { ...point, topic, angle, center }
      points.set(topic.id, node)
      return node
    })
    return center
  })

  const links = db.links.map(([a, b]) => {
    const from = points.get(a.id),
      to = points.get(b.id)
    const random = rng(a.id + b.id)
    const dx = to.x - from.x,
      dy = to.y - from.y
    const bend = (random() > 0.5 ? 1 : -1) * (0.06 + 0.21 * random())
    const mx = (from.x + to.x) * 0.5 + dy * bend
    const my = (from.y + to.y) * 0.5 - dx * bend
    return { from, to, mx, my, phase: random(), speed: 0.018 + random() * 0.035 }
  })
  return { fields, points, links, w, h, dim, compact }
}

export function resizeCanvas(canvas, w, h, dpr) {
  canvas.width = Math.round(w * dpr)
  canvas.height = Math.round(h * dpr)
  canvas.style.width = w + 'px'
  canvas.style.height = h + 'px'
  const ctx = canvas.getContext('2d')
  ctx.scale(dpr, dpr)
  return ctx
}

function dot(ctx, x, y, r) {
  ctx.beginPath()
  ctx.arc(x, y, r, 0, TAU)
  ctx.fill()
}
function glow(ctx, x, y, r, color, opacity, ratio = 1, rotation = 0) {
  ctx.save()
  ctx.translate(x, y)
  ctx.rotate(rotation)
  ctx.scale(1, ratio)
  const grad = ctx.createRadialGradient(0, 0, 0, 0, 0, r)
  grad.addColorStop(0, color)
  grad.addColorStop(0.22, color + 'ab')
  grad.addColorStop(0.6, color + '36')
  grad.addColorStop(1, color + '00')
  ctx.fillStyle = grad
  ctx.globalAlpha = opacity
  ctx.fillRect(-r, -r, r * 2, r * 2)
  ctx.restore()
}
function beacon(ctx, x, y, r, color, opacity = 1) {
  glow(ctx, x, y, r * 8, color, opacity * 0.23)
  glow(ctx, x, y, r * 3.3, color, opacity * 0.53)
  ctx.fillStyle = color
  ctx.globalAlpha = opacity
  dot(ctx, x, y, r)
  ctx.fillStyle = '#ffffff'
  ctx.globalAlpha = opacity * 0.88
  dot(ctx, x, y, r * 0.45)
}

export function atmosphere(canvas, w, h, dpr) {
  const ctx = resizeCanvas(canvas, w, h, dpr)
  const rand = rng('midnight')
  ctx.globalCompositeOperation = 'lighter'
  glow(ctx, w * 0.48, h * 0.5, w * 0.7, '#28395e', 0.12, 0.65, -0.2)
  for (let i = 0; i < (w * h) / 455; i++) {
    const x = rand() * w,
      y = rand() * h,
      strength = rand() ** 4
    if (strength > 0.97 && i % 2) glow(ctx, x, y, 4.8, '#7593db', 0.13)
    ctx.globalAlpha = 0.08 + rand() * (0.25 + strength * 0.5)
    ctx.fillStyle = rand() > 0.34 ? '#dce3ff' : '#8cace6'
    dot(ctx, x, y, 0.25 + strength * 0.78)
  }
}

function trace(ctx, link, ox = 0, oy = 0) {
  const { from, to, mx, my } = link
  ctx.beginPath()
  ctx.moveTo(from.x, from.y)
  ctx.quadraticCurveTo(mx + ox, my + oy, to.x, to.y)
  ctx.stroke()
}

export function curve(link, t) {
  const a = (1 - t) ** 2,
    b = 2 * t * (1 - t),
    c = t * t
  return {
    x: a * link.from.x + b * link.mx + c * link.to.x,
    y: a * link.from.y + b * link.my + c * link.to.y,
  }
}

function drawThreads(ctx, graph, z) {
  const rand = rng('threads')
  for (const l of graph.links) {
    const a = l.from,
      b = l.to
    const paint = ctx.createLinearGradient(a.x, a.y, b.x, b.y)
    paint.addColorStop(0, a.topic.field.color)
    paint.addColorStop(0.5, '#a0b7ed')
    paint.addColorStop(1, b.topic.field.color)
    ctx.strokeStyle = paint
    ctx.globalAlpha = 0.29
    ctx.lineWidth = 0.78 / Math.sqrt(z)
    trace(ctx, l)
    ctx.lineWidth = 0.55 / Math.sqrt(z)
    for (let k = 0; k < 3; k++) {
      ctx.globalAlpha = 0.11
      trace(ctx, l, gaussian(rand) * graph.dim * 0.19, gaussian(rand) * graph.dim * 0.19)
    }
    const steps = Math.min(120, Math.floor(Math.hypot(a.x - b.x, a.y - b.y) / 7))
    for (let n = 0; n < steps; n++) {
      const t = rand(),
        p = curve(l, t)
      ctx.fillStyle = t < 0.45 ? a.topic.field.color : b.topic.field.color
      ctx.globalAlpha = 0.25 + rand() * 0.55
      const dr = 1 + Math.sin(t * Math.PI) * graph.dim * 0.032
      dot(ctx, p.x + dr * gaussian(rand), p.y + dr * gaussian(rand), 0.25 + rand() ** 4)
    }
  }
}

function dust(ctx, center, z, compact) {
  const { r, x, y, nodes, field, tilt } = center
  const color = field.color
  const random = rng('cloud:' + field.id)
  const normal = () => gaussian(random)
  const size = (compact ? 0.68 : 1) / z ** 0.25
  const point = (d = 1) => {
    const t = random() * TAU
    const dist = (Math.abs(normal()) * 0.54 + random() * 0.22) * r * d
    return shift(center, t, dist, 0.6, tilt)
  }

  // Low-frequency clouds under a lattice of hand-sized points.
  glow(ctx, x, y, r * 1.65, color, 0.082, 0.75, tilt)
  glow(ctx, x, y, r * 0.82, color, 0.145, 0.7, tilt)
  for (let i = 0; i < 32; i++) {
    const p = point(0.84)
    glow(
      ctx,
      p.x,
      p.y,
      r * (0.17 + random() * 0.36),
      color,
      random() * 0.044,
      0.62,
      tilt + normal() * 0.72
    )
  }
  for (const p of nodes) glow(ctx, p.x, p.y, r * 0.43, color, 0.118, 0.77, tilt)
  const dustCount = compact ? 620 : 1660
  for (let i = 0; i < dustCount; i++) {
    let p
    if (i % 3) {
      const arm = nodes[Math.floor(i / 3) % nodes.length]
      const t = random()
      const gap = Math.hypot(arm.x - x, arm.y - y)
      const polar = Math.atan2(arm.y - y, arm.x - x) + 0.66 * (1 - t)
      const dev = (0.025 + 0.16 * random()) * r
      p = {
        x: x + t * gap * Math.cos(polar) + normal() * dev,
        y: y + t * gap * Math.sin(polar) + normal() * dev,
      }
    } else p = point(1.32)
    const brightness = random() ** 3
    ctx.fillStyle = i % 11 === 0 ? '#f0f3ff' : color
    ctx.globalAlpha = 0.14 + 0.62 * brightness
    const s = (0.46 + brightness * 1.04) * size
    ctx.fillRect(p.x, p.y, s, s)
  }

  // The texture around the real topic points is decorative, never counted as data.
  const cloud = [center, ...nodes]
  for (let i = 0; i < (compact ? 84 : 144); i++) {
    const p = point(1.14)
    const strength = random()
    const near = cloud
      .map((q) => ({ q, d: Math.hypot(p.x - q.x, p.y - q.y) }))
      .sort((a, b) => a.d - b.d)
      .slice(0, 2 + (i % 3))
    ctx.strokeStyle = color
    ctx.lineWidth = 0.65 / Math.sqrt(z)
    for (const { q, d } of near) {
      const fade = clamp(1 - d / (r * 0.53), 0, 1)
      ctx.globalAlpha = (0.1 + strength * 0.25) * fade
      ctx.beginPath()
      ctx.moveTo(p.x, p.y)
      ctx.lineTo(q.x, q.y)
      ctx.stroke()
    }
    cloud.push(p)
    const s = (0.42 + strength ** 3 * 1.68) * size
    if (strength > 0.82) beacon(ctx, p.x, p.y, s, color, 0.82)
    else {
      ctx.fillStyle = color
      ctx.globalAlpha = 0.3 + strength * 0.62
      dot(ctx, p.x, p.y, s)
    }
  }
  for (const node of nodes) {
    ctx.globalAlpha = 0.54
    ctx.strokeStyle = color
    ctx.lineWidth = 0.95 / Math.sqrt(z)
    ctx.beginPath()
    ctx.moveTo(x, y)
    ctx.lineTo(node.x, node.y)
    ctx.stroke()
    const n = node.topic.questions.length
    for (let i = 0; i < n; i++) {
      const q = shift(node, (TAU * i) / n + node.angle, 0.14 * r + random() * 0.1 * r, 0.74, tilt)
      ctx.globalAlpha = 0.42
      ctx.beginPath()
      ctx.moveTo(node.x, node.y)
      ctx.lineTo(q.x, q.y)
      ctx.stroke()
      beacon(ctx, q.x, q.y, 1.75 * size, color, 0.9)
    }
    beacon(ctx, node.x, node.y, 3.8 * size, color)
    ctx.globalAlpha = 0.55
    ctx.lineWidth = 0.8 / Math.sqrt(z)
    ctx.beginPath()
    ctx.arc(node.x, node.y, 6.4 * size, 0, TAU)
    ctx.stroke()
  }
  glow(ctx, x, y, 58 * size, color, 0.19)
  glow(ctx, x, y, 27 * size, color, 0.38)
  beacon(ctx, x, y, 6.8 * size, color)
  ctx.fillStyle = '#fff'
  ctx.globalAlpha = 0.98
  dot(ctx, x, y, 4.8 * size)
}

export function drawGraph(canvas, graph, camera, dpr, pad) {
  const w = graph.w + pad * 2,
    h = graph.h + pad * 2
  const { x, y, z } = camera
  const ctx = resizeCanvas(canvas, w, h, dpr)
  ctx.translate(x + pad, y + pad)
  ctx.scale(z, z)
  ctx.globalCompositeOperation = 'lighter'
  drawThreads(ctx, graph, z)
  for (const p of graph.fields) {
    const rr = 2 * p.r * z
    if (
      p.x * z + x + pad < -rr ||
      p.x * z + x + pad > w + rr ||
      p.y * z + y + pad < -rr ||
      p.y * z + y + pad > h + rr
    )
      continue
    dust(ctx, p, z, graph.compact)
  }
}

export function drawMotion(ctx, graph, camera, seconds, active) {
  const { x, y, z } = camera
  ctx.clearRect(0, 0, graph.w, graph.h)
  ctx.save()
  ctx.globalCompositeOperation = 'lighter'
  ctx.translate(x, y)
  ctx.scale(z, z)
  for (const l of graph.links) {
    const related = [l.from, l.to].some((p) => p.topic === active || p.topic.field === active)
    if (related) {
      ctx.strokeStyle = active.color || active.field.color
      ctx.lineWidth = 1.2 / z
      ctx.globalAlpha = 0.7
      trace(ctx, l)
    }
    if (active && !related) continue
    const p = curve(l, (l.phase + seconds * l.speed) % 1)
    const px = 1 / z
    ctx.fillStyle = '#f5f5ff'
    ctx.globalAlpha = related ? 0.98 : 0.75
    dot(ctx, p.x, p.y, px * (related ? 1.8 : 1.02))
    ctx.globalAlpha = 0.16
    dot(ctx, p.x, p.y, px * 3)
  }
  ctx.restore()
}
