import { plural } from './catalog.js'

const examples = [
  { id: 'ten-rows', rows: 10 },
  { id: 'hundred-row-pairing', rows: 100 },
]
const number = (value) => value.toLocaleString('en-US')

// A round dash every unit draws a row of dots without thousands of DOM nodes.
// Extend each line just past the final center to include its dash, even for one dot.
const row = (x, y, length) => `M${x + 0.5} ${y + 0.5}h${length - 1 + 0.01}`

function diagram(rows, method) {
  const double = method === 'triangle-double'
  const paired = method === 'triangle-pair' && rows > 1
  const width = rows + 1
  const count = paired ? Math.floor(rows / 2) : rows
  const single = paired && rows % 2 === 1
  let dots = Array.from({ length: count }, (_, i) => row(0, i, i + 1)).join('')
  // The middle row sits below the pairs, with a line of space to show it stands alone.
  if (single) dots += row(0, count + 1, count + 1)
  const rings = paired ? Array.from({ length: count }, (_, i) => row(i + 1, i, rows - i)).join('') : dots
  let alt = double
    ? `Two triangles form a rectangle ${rows} high and ${width} across.`
    : `A triangle with ${plural(rows, 'row')}, starting with one dot.`
  if (paired)
    alt = `${plural(count, 'pair')} of rows${single ? ', with row ' + (count + 1) + ' on its own' : ''}.`
  const transform = double ? `translate(${width} ${rows}) rotate(180)` : ''
  const second = `<g transform="${transform}">
    <path d="${rings}" stroke="#945412"/>
    <path d="${rings}" stroke="var(--soft)" stroke-width=".38"/>
  </g>`
  // Allow two pixels per dot on the longest rows. Offset their centers from pixel boundaries.
  const size = Math.max(4, width)
  const offset = size >= 98 ? 0.25 : 0
  const top = (count + (single ? 2 : 0) - size) / 2 + offset
  const left = (rows - size) / 2 + offset - (double || paired ? 0 : 0.5)
  return `<svg role="img" aria-label="${alt}" viewBox="${left} ${top} ${size + 1} ${size}"
    height="${Math.max(196, size * 2)}" fill="none" stroke-linecap="round" stroke-width=".68" stroke-dasharray="0 1">
    <path d="${dots}" stroke="var(--teal)"/>
    ${double || paired ? second : ''}
  </svg>`
}

function explain(rows, method) {
  if (method === 'triangle-pair') {
    if (rows === 1) return '<strong>1 = 1</strong>The only row has one dot and no partner.'
    const pairs = Math.floor(rows / 2)
    const width = rows + 1
    const middle = rows % 2 ? pairs + 1 : 0
    const total = number(pairs * width + middle)
    return `<strong>1 + ${rows} = ${width}<br>${pairs} × ${width}${middle ? ' + ' + middle : ''} = ${total}</strong>
      Pair the shortest row with the longest, then work inward.
      ${middle ? `Row ${middle} has no partner. Add its ${middle} dots once.` : `Each pair has ${width} dots.`}`
  }
  if (method === 'triangle-double') {
    const area = rows * (rows + 1)
    return `<strong>${rows} × ${rows + 1} = ${number(area)}<br>${number(area)} ÷ 2 = ${number(area / 2)}</strong>
      Turn a copy upside down to complete a rectangle. The original triangle holds half the dots.`
  }
  const lengths = Array.from({ length: rows }, (_, i) => i + 1)
  const sum = lengths.reduce((a, b) => a + b)
  const terms = rows > 5 ? [1, 2, '…', rows] : lengths
  return `<strong>${terms.join(' + ')} = ${number(sum)}</strong>
    Start with one dot. Each new row has one more dot than the row above it.`
}

export function mountTriangle(view, saved) {
  const { topic, question, record, unmapped } = view
  const current = examples.filter((e) =>
    topic.questions.some((q) => q.state === 'answered' && q.lead?.id === e.id)
  )
  const example = current.find((e) => question?.lead?.id === e.id)
  if (unmapped || !current.length || (question && !example) || (record && record !== question.lead))
    return

  const box = document.createElement('section')
  box.className = 'triangles'
  box.setAttribute('aria-labelledby', 'triangle-title')
  box.innerHTML = `<div class="triangle-plot"></div>
    <div class="triangle-controls">
      <span>Interactive example</span>
      <h2 id="triangle-title">Count the dots</h2>
      <div class="mode-tabs" role="group" aria-label="Counting method">
        <button id="triangle-add">Add rows</button>
        <button id="triangle-pair">Pair rows</button>
        <button id="triangle-double">Double up</button>
      </div>
      <div class="triangle-count">
        <label for="triangle-rows">Rows <b aria-hidden="true"></b></label>
        <button id="triangle-reset">Reset example</button>
      </div>
      <div class="triangle-range">
        <button id="triangle-less" aria-label="Remove one row">−</button>
        <input id="triangle-rows" type="range" min="1" max="101" value="${example?.rows || 3}">
        <button id="triangle-more" aria-label="Add one row">+</button>
      </div>
      <p role="status" aria-atomic="true"></p>
    </div>
    <footer>Published findings
      ${current.map((e) => `<a href="#finding/${e.id}">${e.rows} rows</a>`).join(' ')}
    </footer>`
  const input = box.querySelector('input')
  const buttons = [...box.querySelectorAll('.mode-tabs button')]
  const less = box.querySelector('#triangle-less')
  const more = box.querySelector('#triangle-more')
  const reset = box.querySelector('#triangle-reset')
  if (Number.isInteger(saved?.rows)) input.value = saved.rows
  let method = buttons.find((button) => button.id === saved?.method) || buttons[0]
  function draw() {
    const rows = input.valueAsNumber
    // Save with the current visit. Dragging the slider never writes a history entry.
    view.triangle = { rows, method: method.id }
    buttons.forEach((button) => button.setAttribute('aria-pressed', button === method))
    less.setAttribute('aria-disabled', input.value === input.min)
    more.setAttribute('aria-disabled', input.value === input.max)
    box.querySelector('b').textContent = rows
    box.querySelector('.triangle-plot').innerHTML = diagram(rows, method.id)
    box.querySelector('p').innerHTML = explain(rows, method.id)
  }
  input.oninput = draw
  less.onclick = () => {
    if (input.value === input.min) return
    input.stepDown()
    draw()
  }
  more.onclick = () => {
    if (input.value === input.max) return
    input.stepUp()
    draw()
  }
  reset.onclick = () => {
    method = buttons[0]
    input.value = input.defaultValue
    draw()
  }
  buttons.forEach((button) => {
    button.onclick = () => {
      method = button
      draw()
    }
  })
  draw()
  if (question) document.querySelector('#article-top > .answer-meta').after(box)
  else document.querySelector('.topic .question-tree').before(box)
}
