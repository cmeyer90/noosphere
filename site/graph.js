// Separate interactive topic graph. Only this route imports our local D3 build.
import {
  select,
  zoom,
  zoomIdentity,
  forceSimulation,
  forceLink,
  forceX,
  forceY,
  forceCollide,
  polygonHull,
  line,
  curveCatmullRomClosed,
} from './vendor/d3.js'
import { values, escape as h, plural } from './catalog.js'
import { icon } from './icons.js'
import { fieldIcon, select as dropdown } from './views.js'
import { fieldName, introLabel, proposed, questionStatus } from './library.js'
import { questionMap } from './question-map.js'

// Readers see a stable arrangement. The order keeps related disciplines near
// one another. Within each cluster a constrained force layout shortens links.
const order = [
  'mathematics',
  'computing',
  'philosophy',
  'physics',
  'history',
  'arts',
  'society',
  'earth',
  'biology',
  'medicine',
]
const shortNames = {
  aps: 'APS',
  'dataset-documentation': 'ML datasets',
  'clinical-trials': 'Clinical trials',
  'smallpox-history': 'Smallpox',
  'arabic-calligraphy': 'Calligraphy',
  'woodblock-prints': 'Woodblock prints',
  'gravitational-waves': 'Gravitational waves',
  'light-fronts': 'Light fronts and lensing',
  'poincare-light': 'Electron mass hypothesis',
  'real-numbers': 'Real numbers',
  timbuktu: 'Timbuktu',
  'the-web': 'World Wide Web',
  evolution: 'Natural selection',
  urbanization: 'Urban populations',
  commons: 'Commons',
  manas: 'Kyrgyz epic poetry',
}
const nameFor = (t) => (Object.hasOwn(shortNames, t.id) ? shortNames[t.id] : t.title)
const clamp = (a, b, x) => Math.min(b, Math.max(a, x))
function labels(text) {
  const parts = text.split(' '),
    lines = ['']
  for (const word of parts) {
    const last = lines.length - 1
    if ((lines[last] + ' ' + word).trim().length <= 16) lines[last] = (lines[last] + ' ' + word).trim()
    else if (lines[last] && lines.length < 2) lines.push(word)
    else {
      lines[last] = (lines[last] + ' ' + word).trim().slice(0, 15) + '…'
      break
    }
  }
  return lines.map((l) => (l.length > 17 ? l.slice(0, 15) + '…' : l))
}
const fieldWidth = 314
const labelScale = 0.59
const fitScale = (w, h, width, height) => Math.min((w - 12) / width, (h - 55) / height)
// Measure each arrangement before running the simulation. Stop once adding
// another column would make the labels smaller even with unlimited height.
function arrange(fields, w, h) {
  let best
  for (let columns = 1; columns <= Math.max(1, fields.length); columns++) {
    const width = fieldWidth * columns
    if (best && (w - 12) / width <= best.scale) break
    const count = Math.ceil(fields.length / columns)
    const rows = []
    let height = 0,
      from = 0
    for (let row = 1; row <= count; row++) {
      const end = Math.round((fields.length * row) / count)
      const chunk = fields.slice(from, end)
      const dy = Math.max(238, ...chunk.map((f) => Math.ceil(f.topics.length / 2) * 70 + 85))
      rows.push({ chunk, cy: height + dy / 2 })
      height += dy
      from = end
    }
    const scale = fitScale(w, h, width, height)
    if (!best || scale > best.scale) best = { width, height, rows, scale }
  }
  return best
}
function layout(db, w, h, focus) {
  const fields = values(db.fields).sort((a, b) => order.indexOf(a.id) - order.indexOf(b.id))
  const { width, height, rows, scale } = arrange(fields, w, h)
  if (focus && scale < labelScale) return neighborhood(focus)
  const points = [],
    areas = []
  for (const { chunk, cy } of rows) {
    for (const [i, f] of chunk.entries()) {
      const cx = width / 2 + (i + 0.5 - chunk.length / 2) * fieldWidth
      const rowsHere = Math.ceil(f.topics.length / 2)
      const nodes = f.topics.map((t, j) => {
        const row = Math.floor(j / 2)
        const single = j === f.topics.length - 1 && j % 2 === 0
        const tx = cx + (single ? 0 : j % 2 ? 69 : -69)
        const ty = cy + (row - (rowsHere - 1) / 2) * 69 + 6
        return { t, x: tx, y: ty, tx, ty }
      })
      areas.push({ field: f, cx, cy, nodes, top: cy - rowsHere * 34.5 - 12 })
      points.push(...nodes)
    }
  }
  const links = db.links.map(([a, b, reason]) => ({ source: a.id, target: b.id, reason }))
  const sim = forceSimulation(points)
    .force('x', forceX((n) => n.tx).strength(0.42))
    .force('y', forceY((n) => n.ty).strength(0.52))
    .force(
      'link',
      forceLink(links)
        .id((n) => n.t.id)
        .distance(96)
        .strength(0.019)
    )
    .force('clearance', forceCollide(40))
    .stop()
  sim.tick(80)
  for (const node of points) {
    node.x = clamp(node.tx - 7, node.tx + 7, node.x)
    node.y = clamp(node.ty - 5, node.ty + 5, node.y)
  }
  return { points, areas, links, width, height }
}
// Reserve a row per pair of neighbors on narrow screens.
const localHeight = (t) => Math.max(136, Math.ceil(t.related.length / 2) * 82 + 36)
function neighborhood(t) {
  const height = localHeight(t)
  const center = { t, x: 200, y: height / 2 - 10 }
  const points = [center]
  const links = t.related.map(({ topic, reason }, i) => {
    const right = i % 2 === 1
    const count = right ? Math.floor(t.related.length / 2) : Math.ceil(t.related.length / 2)
    const neighbor = {
      t: topic,
      x: right ? 329 : 71,
      y: ((Math.floor(i / 2) + 0.5) * height) / count - 11,
    }
    points.push(neighbor)
    return { source: center, target: neighbor, reason }
  })
  return { areas: [], points, links, width: 400, height }
}
const hull = line().curve(curveCatmullRomClosed.alpha(0.6))
function contour(area) {
  const { cx, top, nodes } = area
  const extent = Math.max(...nodes.map((n) => n.ty)) + 57
  const outline = [
    [cx - 96, top - 18],
    [cx, top - 20],
    [cx + 96, top - 18],
  ]
  for (const n of nodes) {
    for (const side of [-1, 1]) {
      outline.push(
        [n.tx + side * 67, n.ty - 24],
        [n.tx + side * 73, n.ty + 9],
        [n.tx + side * 62, n.ty + 50]
      )
    }
  }
  outline.push([cx, extent + 4])
  return hull(polygonHull(outline))
}
function edge({ source: a, target: b }) {
  const dx = b.x - a.x,
    dy = b.y - a.y
  const bend = Math.min(0.1, 36 / Math.hypot(dx, dy))
  return `M${a.x} ${a.y}Q${(a.x + b.x) / 2 - dy * bend} ${(a.y + b.y) / 2 + dx * bend} ${b.x} ${b.y}`
}
function details(t) {
  const answer = t.anchor?.question || t.questions.find((q) => q.answer)
  return `<div class="graph-card-head">${fieldName(t.field)}
  <a class="round" href="#graph" title="Show all topics" aria-label="Close topic">${icon('close', 19)}</a></div>
  <h2 tabindex="-1">${h(t.title)}</h2>
  <small>${introLabel(t)}</small>
  <p>${h(t.intro?.text || t.summary)}</p>
  <a class="secondary explore-path" href="#graph/${t.id}/questions">${icon('network', 16)} Explore ${plural(t.questions.length, 'question')}</a>
  ${answer && t.intro?.kind !== 'answer' ? `<h3>From the library</h3><p>${h(answer.answer)}</p>` : ''}
  <a href="#${answer ? 'question/' + answer.id : 'topic/' + t.id}" class="text-link">${answer ? 'Read explanation' : 'Open topic'} ${icon('arrow', 16)}</a>
  <h3>${plural(t.related.length, 'connection')}</h3>
  ${t.related.map((link) => `<a href="#graph/${link.topic.id}" class="graph-related">${fieldIcon(link.topic.field, 17)}<span><b>${h(link.topic.title)} ${icon('arrow', 14)}</b>${h(link.reason)}</span></a>`).join('')}`
}
const byTitle = (a, b) => a.title.localeCompare(b.title)
function topicIndex(db) {
  return values(db.fields)
    .sort(byTitle)
    .map((field) => {
      const rows = field.topics
        .slice()
        .sort(byTitle)
        .map(
          (t) =>
            `<a href="#graph/${t.id}"><span>${h(t.title)}<small>${plural(t.related.length, 'connection')}</small></span>${icon('arrow', 16)}</a>`
        )
      return `<details><summary>${fieldIcon(field)}<b>${h(field.title)}</b><small>${plural(rows.length, 'topic')}</small>${icon('down', 16)}</summary>
        ${rows.join('')}</details>`
    })
    .join('')
}
export function createGraph(container, db) {
  const topics = values(db.topics).sort(byTitle)
  const totals = `${plural(topics.length, 'topic')} · ${plural(db.links.length, 'connection')}`
  container.innerHTML = `<div class="graph-page">
 <div class="graph-head"><div><h1>Topic graph</h1>
 <p></p>
 <div class="map-intro"></div></div>
 <div class="graph-filters">${dropdown('jump-topic', 'Find a topic', [['', 'All topics'], ...topics.map((t) => [t.id, t.title])])}
 <button class="secondary" id="graph-mode"></button>
 <a href="#library/topics" class="secondary">${icon('list', 17)}Topic list</a></div></div>
 <nav class="graph-index" aria-label="Topics by field" hidden></nav>
 <div class="graph-body">
 <div class="graph-frame">
  <nav class="question-map" aria-label="Questions in reading order" hidden></nav>
  <svg class="network" aria-label="Interactive topic graph, grouped by field" role="group"><g class="viewport"></g></svg>
  <div class="graph-tools"><button data-camera="minus" aria-label="Zoom out">${icon('minus', 17)}</button>
  <button data-camera="fit" id="zoom-readout" title="Reset graph" aria-label="Fit graph to screen">100%</button>
  <button data-camera="plus" aria-label="Zoom in">${icon('plus', 17)}</button><button data-camera="fit" aria-label="Reset graph">${icon('fit', 17)}</button></div>
  <div class="graph-guide">Drag to move<span> · Scroll or pinch to zoom · Tab to explore</span></div>
 </div>
 <aside class="graph-card" aria-label="Selected topic" hidden></aside></div></div>`
  const $ = (selector) => container.querySelector(selector)
  const svg = select($('.network')),
    viewport = svg.select('.viewport'),
    frame = $('.graph-frame'),
    card = $('.graph-card')
  const map = $('.question-map')
  const heading = $('.graph-head h1')
  const caption = $('.graph-head p')
  const intro = $('.map-intro')
  const compact = matchMedia('(max-width: 800px)')
  const mode = $('#graph-mode')
  const index = $('.graph-index')
  let graph, focus, fit, width, height, fitView, scale, listing
  function chooseView() {
    const browse = !focus && (listing ?? compact.matches)
    if (browse && !index.childElementCount) index.innerHTML = topicIndex(db)
    index.hidden = !browse
    $('.graph-body').hidden = browse
    $('.graph-filters a').hidden = !focus
    mode.hidden = !!focus
    mode.setAttribute('aria-label', browse ? 'Show network' : 'Browse by field')
    mode.innerHTML = browse ? icon('graph', 17) + 'Network' : icon('list', 17) + 'By field'
    if (!map.hidden) caption.textContent = 'Follow a branch to read a question or return to the topic.'
    else if (focus)
      caption.textContent = focus.related.length
        ? plural(focus.related.length, 'connection') + ' · Follow a link or explore the questions.'
        : 'Explore the questions for this topic.'
    else
      caption.textContent =
        totals +
        (browse
          ? ' · Choose a field, then a topic to explore its connections.'
          : ' · Select a topic or zoom in to read the names.')
  }
  mode.onclick = () => {
    listing = index.hidden
    chooseView()
    if (index.hidden) draw()
  }
  function resizeOverview() {
    if (focus || listing != null) return
    const current = index.contains(document.activeElement) ? document.activeElement : activeLink()
    chooseView()
    if (index.hidden) draw()
    if (current) focusLink(current.getAttribute('href'))
  }
  compact.addEventListener('change', resizeOverview)
  const camera = zoom()
    .scaleExtent([0.16, 5])
    .on('zoom', (e) => {
      scale = e.transform.k
      viewport.attr('transform', e.transform)
      svg.classed('compact-graph', e.transform.k < labelScale)
      const display = Math.round((100 * e.transform.k) / fit) + '%'
      $('#zoom-readout').textContent = display
      $('#zoom-readout').setAttribute('aria-label', display + ' zoom. Fit graph to screen')
    })
  svg.call(camera).on('dblclick.zoom', null)
  const move = (transform) => svg.call(camera.transform, transform)
  const activeLink = () =>
    svg.node().contains(document.activeElement) ? document.activeElement.closest('a') : null
  // The SVG clips links outside its viewport. Bring the keyboard target
  // above the zoom controls while keeping the reader's chosen scale.
  function reveal() {
    const link = activeLink()
    if (!link) return
    const box = link.getBoundingClientRect()
    const bounds = frame.getBoundingClientRect()
    const bottom = $('.graph-tools').getBoundingClientRect().top
    const shift = (a, b, start, end) =>
      a < start + 7 || b > end - 7 ? (start + end - a - b) / (2 * scale) : 0
    const dx = shift(box.left, box.right, bounds.left, bounds.right)
    const dy = shift(box.top, box.bottom, bounds.top, bottom)
    if (dx || dy) svg.call(camera.translateBy, dx, dy)
  }
  svg.on('focusin', (event) => {
    // A pointer can click a partly visible link. Do not move it mid-click.
    if (event.target.matches(':focus-visible')) reveal()
  })
  function focusLink(href) {
    const root = index.hidden ? svg.node() : index
    const link = [...root.querySelectorAll('a')].find((node) => node.getAttribute('href') === href)
    if (link && !index.hidden) link.closest('details').open = true
    const target = link || $('#jump-topic')
    target.focus()
  }
  function readTopic() {
    const title = card.querySelector('h2')
    title.focus({ preventScroll: compact.matches })
    if (compact.matches) {
      frame.scrollIntoView({ block: 'nearest' })
      title.scrollIntoView({ block: 'nearest' })
    }
  }
  function highlight(topic) {
    const related = new Set([topic, ...(topic?.related.map((x) => x.topic) || [])])
    viewport
      .selectAll('.node')
      .attr('aria-current', (p) => (p.t === focus ? 'page' : null))
      .classed('dimmed', (p) => !!topic && !related.has(p.t))
      .classed('active', (p) => p.t === topic)
    viewport
      .selectAll('.graph-edge')
      .classed('connected', (l) => !!topic && (l.source.t === topic || l.target.t === topic))
      .classed('dimmed', (l) => !!topic && l.source.t !== topic && l.target.t !== topic)
    viewport
      .selectAll('.island')
      .classed('muted', (a) => !!topic && !a.nodes.some((n) => related.has(n.t)))
  }
  function reset() {
    move(fitView)
    highlight(focus)
  }
  const local = (width) => focus && (compact.matches || width < 690)
  function draw() {
    if (!map.hidden || !index.hidden) return
    const previous = activeLink()?.getAttribute('href')
    width = frame.clientWidth
    height = frame.clientHeight
    if (!width || !height) return
    graph = local(width) ? neighborhood(focus) : layout(db, width, height, focus)
    fit = fitScale(width, height, graph.width, graph.height)
    camera.scaleExtent([fit * 0.76, Math.max(4, fit * 4)]).translateExtent([
      [-graph.width * 0.38, -graph.height * 0.4],
      [graph.width * 1.38, graph.height * 1.43],
    ])
    fitView = zoomIdentity
      .translate((width - graph.width * fit) / 2, (height - 48 - graph.height * fit) / 2)
      .scale(fit)
    viewport.selectAll('*').remove()
    const islands = viewport
      .selectAll('.island')
      .data(graph.areas)
      .join('g')
      .attr('class', 'island')
      .style('color', (a) => a.field.color)
    islands.append('path').attr('class', 'contour').attr('d', contour)
    const edges = viewport.append('g').attr('class', 'edges')
    edges
      .selectAll('path')
      .data(graph.links)
      .join('path')
      .attr('class', (l) => 'graph-edge' + (l.source.t.field !== l.target.t.field ? ' between' : ''))
      .attr('d', edge)
      .append('title')
      .text((l) => l.reason)
    const headings = viewport
      .selectAll('.field-caption')
      .data(graph.areas)
      .join('a')
      .attr('class', 'field-caption')
      .attr('href', (a) => '#field/' + a.field.id)
    headings
      .append('text')
      .attr('x', (a) => a.cx)
      .attr('y', (a) => a.top + 11)
      .attr('fill', (a) => a.field.color)
      .text((a) => (a.field.title.length > 26 ? a.field.title.slice(0, 24) + '…' : a.field.title))
    headings.append('title').text((a) => 'Read ' + a.field.title + ' in the library')
    const nodes = viewport
      .selectAll('.node')
      .data(graph.points)
      .join('a')
      .attr('class', 'node')
      .attr('href', (d) => '#graph/' + d.t.id)
      .attr('aria-label', ({ t }) => {
        const visible = labels(nameFor(t)).join(' ')
        return visible === t.title ? t.title : visible + ' · ' + t.title
      })
      .attr('transform', (d) => 'translate(' + d.x + ',' + d.y + ')')
      .style('color', (d) => d.t.field.color)
      .on('mouseenter focus', (_, d) => highlight(focus || d.t))
      .on('mouseleave blur', () => highlight(focus))
    nodes
      .append('rect')
      .attr('x', -58)
      .attr('y', -16)
      .attr('width', 116)
      .attr('height', 57)
      .attr('fill', 'transparent')
    nodes.append('circle').attr('class', 'node-dot').attr('r', 8)
    nodes.append('text').each(function (p) {
      const text = select(this)
      labels(nameFor(p.t)).forEach((row, i) =>
        text
          .append('tspan')
          .attr('x', 0)
          .attr('y', i * 15 + 24)
          .text((i ? ' ' : '') + row)
      )
    })
    nodes.append('title').text((n) => n.t.title + ' · ' + plural(n.t.related.length, 'connection'))
    reset()
    if (previous) focusLink(previous)
  }
  function change(cmd) {
    if (cmd === 'fit') reset()
    else svg.call(camera.scaleBy, cmd === 'plus' ? 1.3 : 1 / 1.3)
    reveal()
  }
  const observer = new ResizeObserver(() => {
    if (frame.clientWidth !== width || frame.clientHeight !== height) draw()
  })
  observer.observe(frame)
  $('.graph-tools').onclick = (e) => {
    const cmd = e.target.closest('button')?.dataset.camera
    if (cmd) change(cmd)
  }
  $('#jump-topic').onchange = (e) => {
    location.hash = e.target.value
      ? 'graph/' + e.target.value + (map.hidden ? '' : '/questions')
      : 'graph'
  }
  return {
    show(t, branch = null) {
      const previous = focus
      const exploring = (!!graph || !index.hidden) && previous !== t
      focus = t
      $('#jump-topic').value = t?.id || ''
      card.hidden = !t
      card.scrollTop = 0
      const leaving = !map.hidden && branch === null
      map.hidden = branch === null
      card.setAttribute('aria-label', map.hidden ? 'Selected topic' : 'Selected question')
      card.setAttribute('aria-live', map.hidden ? 'off' : 'polite')
      frame.classList.toggle('in-path', !map.hidden)
      heading.textContent = map.hidden ? 'Topic graph' : 'Question map'
      chooseView()
      intro.replaceChildren()
      if (!map.hidden) {
        const next = questionMap(t, branch)
        if (next.start) {
          intro.innerHTML = `<h2 class="sr-only">${h(t.title)}</h2><p>${h(t.intro?.text || t.summary)}</p>
          <a class="text-link" href="#topic/${t.id}">${introLabel(t)} · Read topic ${icon('arrow', 15)}</a>`
        }
        map.innerHTML = next.tree
        card.innerHTML = next.panel
        const jump = map.querySelector('#jump-question')
        if (jump) {
          map.scrollTop = 0
          jump.onchange = () => {
            if (jump.value) location.hash = jump.value
            jump.value = ''
          }
        }
        const selected = map.querySelector('[aria-current]')
        selected.focus({ preventScroll: true })
        selected.scrollIntoView({ block: 'nearest', inline: 'center' })
        return
      }
      map.replaceChildren()
      card.innerHTML = t ? details(t) : ''
      if (t) frame.style.setProperty('--local-height', localHeight(t) + 'px')
      if (
        !graph?.areas.length ||
        compact.matches ||
        frame.clientWidth < 690 ||
        frame.clientWidth !== width ||
        frame.clientHeight !== height
      )
        draw()
      else highlight(t)
      if (leaving) {
        const target = $('.explore-path') || $('#jump-topic')
        target.focus({ preventScroll: true })
        target.scrollIntoView({ block: 'nearest' })
      } else if (exploring && t) readTopic()
      else if (exploring && previous) focusLink('#graph/' + previous.id)
    },
    refreshTasks(question) {
      const slot = $('#map-proposals')
      if (!slot) return
      // Keep the graph and keyboard selection in place as the queue changes.
      for (const node of container.querySelectorAll('[data-map-status]')) {
        const state = questionStatus(db.questions[node.dataset.mapStatus])
        if (state !== node.textContent) node.textContent = state
      }
      const before = slot.contains(document.activeElement) && document.activeElement
      const more = slot.querySelector('details')?.open
      slot.innerHTML = proposed(question || focus, true)
      const after = slot.querySelector('details')
      if (more && after) after.open = true
      if (before) {
        const match = [...slot.querySelectorAll('a, summary')].find((a) => a.href === before.href)
        const target = match || map.querySelector('[aria-current]')
        target?.focus({ preventScroll: true })
      }
    },
    key(e) {
      if (!index.hidden) return
      if (!map.hidden) {
        if (e.key === 'Escape') location.hash = 'graph/' + focus.id
        return
      }
      if (e.key === 'Escape' && focus) location.hash = 'graph'
      if (e.key === 'Enter' && activeLink()?.hasAttribute('aria-current')) {
        e.preventDefault()
        readTopic()
      }
      const cmd = { '+': 'plus', '=': 'plus', '-': 'minus', 0: 'fit' }[e.key]
      if (cmd) change(cmd)
    },
    destroy() {
      compact.removeEventListener('change', resizeOverview)
      observer.disconnect()
      svg.on('.zoom', null)
    },
  }
}
