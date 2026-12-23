import { plural } from './catalog.js'

const examples = [
  { id: 'ten-rows', rows: 10 },
  { id: 'hundred-row-pairing', rows: 100 },
]
const number = (value) => value.toLocaleString('en-US')

// A round dash every unit draws a row of dots without thousands of DOM nodes.
function diagram(rows, double) {
  const width = rows + 1
  const dots = Array.from({ length: rows }, (_, i) => `M.5 ${i + 0.5}h${i + 0.01}`).join('')
  const alt = double
    ? `Two triangles form a rectangle ${rows} high and ${width} across.`
    : `A triangle with ${plural(rows, 'row')}, starting with one dot.`
  const second = `<g transform="translate(${width} ${rows}) rotate(180)">
    <path d="${dots}" stroke="#945412"/>
    <path d="${dots}" stroke="var(--soft)" stroke-width=".38"/>
  </g>`
  // Allow two pixels per dot on the longest rows. Offset their centers from pixel boundaries.
  const size = Math.max(4, width)
  const top = (rows - size) / 2 + (size >= 98 ? 0.25 : 0)
  const left = top - (double ? 0 : 0.5)
  return `<svg role="img" aria-label="${alt}" viewBox="${left} ${top} ${size + 1} ${size}"
    height="${Math.max(196, size * 2)}" fill="none" stroke-linecap="round" stroke-width=".68" stroke-dasharray="0 1">
    <path d="${dots}" stroke="var(--teal)"/>
    ${double ? second : ''}
  </svg>`
}

function explain(rows, double) {
  if (double) {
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

export function mountTriangle({ topic, question, record, unmapped }) {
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
        <button id="triangle-double">Double up</button>
      </div>
      <label for="triangle-rows">Rows <b aria-hidden="true"></b></label>
      <input id="triangle-rows" type="range" min="1" max="100" value="${example?.rows || 3}">
      <p role="status" aria-atomic="true"></p>
    </div>
    <footer>Published findings
      ${current.map((e) => `<a href="#finding/${e.id}">${e.rows} rows</a>`).join(' ')}
    </footer>`
  const input = box.querySelector('input')
  const buttons = box.querySelectorAll('button')
  let method = buttons[0]
  function draw() {
    const rows = input.valueAsNumber
    const double = method.id === 'triangle-double'
    buttons.forEach((button) => button.setAttribute('aria-pressed', button === method))
    box.querySelector('b').textContent = rows
    box.querySelector('.triangle-plot').innerHTML = diagram(rows, double)
    box.querySelector('p').innerHTML = explain(rows, double)
  }
  input.oninput = draw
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
