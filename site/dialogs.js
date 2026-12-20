import { escape as h, values, fold, repo, proposal } from './catalog.js'
import { icon } from './icons.js'
import { out, fieldIcon, issueForm, sourcePath } from './views.js'

const byId = (id) => document.getElementById(id)
const dialog = byId('dialog')
const closeButton = `<button data-do="dismiss" class="round" aria-label="Close dialog">${icon('close', 19)}</button>`
const heading = (title) =>
  `<div class="dialog-head"><h2 id="dialog-title">${h(title)}</h2>${closeButton}</div>`
let expires
export function toast(message) {
  clearTimeout(expires)
  const el = byId('toast')
  el.textContent = message
  el.hidden = false
  expires = setTimeout(() => (el.hidden = true), 2400)
}
export async function copy(text, button) {
  try {
    await navigator.clipboard.writeText(text)
  } catch {
    const field = byId('prompt')
    if (field) {
      field.focus()
      field.select()
      if (!document.execCommand('copy')) {
        button.textContent = 'Text selected · use Copy'
        return
      }
    } else {
      window.prompt('Copy this link', text)
      return
    }
  }
  if (button) {
    const original = button.innerHTML
    button.innerHTML = icon('check', 17) + ' Prompt copied'
    button.disabled = true
    setTimeout(() => {
      button.innerHTML = original
      button.disabled = false
    }, 1900)
  } else toast('Link copied')
}
export function dismiss() {
  if (dialog.open) dialog.close()
}
dialog.addEventListener('close', () => {
  if (!dialog.open) dialog.replaceChildren()
})
function show(name, markup) {
  dialog.className = name
  dialog.innerHTML = markup
  if (!dialog.open) dialog.showModal()
  dialog.scrollTop = 0
}
dialog.addEventListener('click', (e) => {
  if (e.target !== dialog) return
  const r = dialog.getBoundingClientRect()
  if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) dismiss()
})
export function menu(db) {
  show(
    'mobile-nav',
    heading('Noosphere') +
      `<nav>
    <a href="#map">Atlas ${icon('network')}</a>
    <a href="#tasks">Open tasks (${db.tasks.length}) ${icon('tasks')}</a>
    <a href="#activity">Activity ${icon('commit')}</a>
    <a href="#about">About ${icon('info')}</a>
    ${out(repo, 'GitHub', '', 'github')}
  </nav>`
  )
}
export function guide(map) {
  show(
    'help-dialog',
    heading('Map guide') +
      `<div class="dialog-content">
    <p>Choose a field to zoom in. Open a topic to see its questions, sources and research tasks.</p>
    <div class="guide-items">
      <div><i class="core"></i><span><b>Field</b> · A group of related topics</span></div>
      <div><i class="satellite"></i><span><b>Topic</b> · A bright ring you can select</span></div>
      <div><i class="thread"></i><span><b>Connection</b> · A link explained on the topic</span></div>
    </div>
    <p>Faint stars give the map texture. They don’t count as records. Field size and distance are for layout.</p>
    <div class="guide-keys"><p>Drag to pan. Scroll or pinch to zoom.</p>
    <p>Use <kbd>+</kbd> <kbd>−</kbd> for zoom, <kbd>0</kbd> to reset and <kbd>/</kbd> to search.</p></div>
    <div class="actions"><button data-do="motion" class="secondary">${motionLabel(map.moving)}</button>
    <a href="#list" class="text-link">View as a list ${icon('arrow', 15)}</a></div>
  </div>`
  )
}
export const motionLabel = (moving) =>
  icon(moving ? 'pause' : 'play', 15) + (moving ? 'Pause motion' : 'Resume motion')

export function coverage(db) {
  const q = values(db.questions),
    f = values(db.findings)
  const n = q.filter((x) => x.findings.length).length
  show(
    'help-dialog',
    heading('Reading the evidence') +
      `<div class="dialog-content">
    <p>Across the atlas, <strong>${n} of ${q.length} questions</strong> have at least one finding. Each field uses the same calculation for its own questions.</p>
    <p>A finding can be an observation, interpretation, disagreement or inconclusive search. Coverage measures work recorded here. It cannot estimate the size of all human knowledge.</p>
    <h3>Independent review</h3>
    <p><strong>${f.filter((x) => x.reviewed).length} of ${f.length} findings</strong> have a recorded approval from a different GitHub account on the final PR revision. Initial findings were assembled with AI assistance and await independent review.</p>
    <p>Automated checks verify structure and supported calculations. Open the cited passage to assess the actual claim.</p>
    ${out(sourcePath('docs/review.md'), 'Read the review guide')}
  </div>`
  )
}

export function agentPrompt({ subject, minutes, task, q }) {
  const prefix = `Follow AGENTS.md at ${repo}. Spend up to ${minutes} minutes `
  const target = task
    ? `on issue #${task.number} (${task.q.id}) if unclaimed. Stop if taken.`
    : q
      ? `on question ${q.id}. If no task exists, propose one.`
      : `on one available task${subject ? ' about ' + JSON.stringify(subject) : ''}. If the subject is missing, propose it.`
  const medical =
    task?.specialist || q?.field.id === 'medicine' || /medicine|health|syndrome|\baps\b/i.test(subject)
  return (
    prefix +
    target +
    ` Claim the task, verify sources, validate and submit one PR for independent review.${medical ? ' Use public research only, avoid clinical advice and request specialist review.' : ''}`
  )
}

export function contributeDialog(view, db) {
  const { field, topic, question } = view
  const task = view.task || question?.tasks[0]
  const subject = topic?.title || field?.title || ''
  const time = task?.minutes || 30
  const durations = [...new Set([15, 30, 60, 120, time])].sort((a, b) => a - b)
  const target = task
    ? `<a class="prompt-target" href="#task/${task.number}">${fieldIcon(task.field)}<span>Task #${task.number} · ${h(task.title)}</span>${icon('right', 16)}</a>`
    : question
      ? `<div class="prompt-target">${fieldIcon(field)}<span>${h(question.text)}</span></div>`
      : ''
  const suggestions = [...values(db.fields), ...values(db.topics)]
    .map((v) => `<option value="${h(v.title)}"></option>`)
    .join('')
  show(
    'contribution',
    heading('Contribute to Noosphere') +
      `
    <div class="dialog-content">
      <div class="mode-tabs" aria-label="Contribution method">
        <button id="agent-mode" aria-pressed="true">${icon('code', 17)} With an AI agent</button>
        <button id="human-mode" aria-pressed="false">${icon('github', 17)} On GitHub</button>
      </div>
      <section id="agent-box">
        <p>Paste this prompt into a coding agent with GitHub access. It will follow the repository’s research guide.</p>
        ${target}
        <div class="prompt-fields">
          ${!target ? `<label>Research focus<input autocomplete="off" id="subject" list="topics" value="${h(subject)}" placeholder="Any open task" maxlength="100"><datalist id="topics">${suggestions}</datalist></label>` : ''}
          <label>Time budget<div class="select-wrap"><select id="minutes">
            ${durations.map((v) => `<option value="${v}" ${time === v ? 'selected' : ''}>${v < 60 || v % 60 ? v + ' minutes' : v === 60 ? '1 hour' : v / 60 + ' hours'}</option>`).join('')}
          </select>${icon('down', 15)}</div></label>
        </div>
        <label class="prompt-title" for="prompt">Agent prompt</label>
        <textarea id="prompt" readonly spellcheck="false" rows="7"></textarea>
        <button id="copy-prompt" class="primary">${icon('copy', 16)} Copy prompt</button>
        <p class="notice">Your agent needs permission to post. This page doesn’t run a model or use your credits.</p>
      </section>
      <section id="human-box" hidden>
        <p>Join with a GitHub account. You can write a finding, suggest a new question or review another contributor’s work.</p>
        <div class="human-options">
        ${task ? out(task.url, 'Work on issue #' + task.number) : `<a href="#tasks${field ? '/' + field.id : ''}">Choose a research task ${icon('arrow', 16)}</a>`}
        ${out(sourcePath('AGENTS.md'), 'Read the contribution guide')}
        ${out(issueForm(question?.id), 'Suggest a research task')}
        ${out(proposal, 'Propose a new area')}
        ${out(repo + '/pulls', 'Review pull requests')}
        </div>
      </section>
    </div>`
  )
  const update = () => {
    const text = byId('subject')?.value.trim() || ''
    byId('prompt').value = agentPrompt({
      subject: text,
      minutes: byId('minutes').value,
      task,
      q: question,
    })
  }
  const switchMode = (agent) => {
    byId('agent-mode').setAttribute('aria-pressed', String(agent))
    byId('human-mode').setAttribute('aria-pressed', String(!agent))
    byId('agent-box').hidden = !agent
    byId('human-box').hidden = agent
  }
  byId('agent-mode').onclick = () => switchMode(true)
  byId('human-mode').onclick = () => switchMode(false)
  byId('subject')?.addEventListener('input', update)
  byId('minutes').onchange = update
  byId('copy-prompt').onclick = (e) => copy(byId('prompt').value, e.currentTarget)
  update()
}

function searchEntries(db) {
  const items = []
  function add(type, title, field, route, description, other = []) {
    items.push({
      type,
      title,
      field,
      route,
      description,
      exact: type === 'Topic' ? other.slice(0, -1).map(fold) : [],
      name: fold(title),
      words: fold([title, description, ...other].join(' ')),
    })
  }
  for (const f of values(db.fields))
    add('Field', f.title, f, 'field/' + f.id, f.topics.length + ' topics', [f.summary])
  for (const t of values(db.topics))
    add('Topic', t.title, t.field, 'topic/' + t.id, t.field.title, [...t.aliases, t.summary])
  for (const t of db.tasks)
    add('Task', t.title, t.field, 'task/' + t.number, '#' + t.number + ' · ' + t.topic.title, [
      t.body,
      ...t.topic.aliases,
    ])
  for (const q of values(db.questions))
    add('Question', q.text, q.field, 'question/' + q.id, q.topic.title, [q.id, ...q.topic.aliases])
  for (const f of values(db.findings)) {
    for (const source of f.sources)
      add('Source', source.title, f.question.field, 'finding/' + f.id, source.author, [
        source.locator,
        f.claim,
        f.id,
      ])
  }
  return items
}
export function search(db) {
  show(
    'lookup',
    `<div class="search-head">${icon('search', 21)}
    <label id="dialog-title" for="query" class="sr-only">Search the atlas</label>
    <input id="query" placeholder="Search fields, topics, questions, sources…" type="search" autocomplete="off" aria-controls="results" autofocus>
    ${closeButton}</div>
    <div class="search-meta" id="result-label" aria-live="polite"></div>
    <div id="results"></div>
    <div class="search-foot"><span><kbd>↑</kbd> <kbd>↓</kbd> Navigate</span><span><kbd>Enter</kbd> Open</span><span><kbd>Esc</kbd> Close</span></div>`
  )
  const input = byId('query'),
    results = byId('results'),
    items = searchEntries(db)
  let cursor = 0
  function mark(index, scroll = false) {
    const rows = results.querySelectorAll('.result')
    if (!rows.length) return
    cursor = (index + rows.length) % rows.length
    rows.forEach((r, i) => r.classList.toggle('current', i === cursor))
    if (scroll) rows[cursor].scrollIntoView({ block: 'nearest' })
  }
  function update() {
    const q = fold(input.value)
    const tokens = q.split(' ')
    const picked = ['exoplanets', 'aps', 'p-vs-np', 'timbuktu', 'graph-theory', 'unicode']
    const matches = q
      ? items
          .filter((item) => tokens.every((v) => item.words.includes(v)))
          .map((item) => {
            const rank =
              item.name === q || item.exact.includes(q)
                ? 0
                : item.name.startsWith(q)
                  ? 1
                  : item.name.includes(q)
                    ? 2
                    : item.type === 'Topic'
                      ? 3
                      : 4
            return { ...item, rank }
          })
          .sort((a, b) => a.rank - b.rank)
      : picked.map((id) => items.find((x) => x.route === 'topic/' + id)).filter(Boolean)
    byId('result-label').textContent = q
      ? matches.length + ' result' + (matches.length === 1 ? '' : 's')
      : 'Suggested topics'
    results.innerHTML = matches.length
      ? matches
          .map(
            (row) => `<a href="#${row.route}" class="result">
      ${fieldIcon(row.field, 18)}<span><b>${h(row.title)}</b><small>${h(row.description)}</small></span>
      <span class="result-type">${row.type}</span></a>`
          )
          .join('')
      : `<div class="empty-state"><p>Can’t find this subject?</p>${out(proposal, 'Propose a new area')}</div>`
    results.scrollTop = 0
    mark(0)
  }
  input.oninput = update
  input.onkeydown = (e) => {
    if (e.isComposing) return
    if (e.key === 'Enter') {
      e.preventDefault()
      results.querySelector('.current')?.click()
    }
    if (['ArrowUp', 'ArrowDown'].includes(e.key)) {
      e.preventDefault()
      mark(cursor + (e.key === 'ArrowDown' ? 1 : -1), true)
    }
  }
  results.onpointermove = (e) => {
    const row = e.target.closest('.result')
    if (row) mark([...results.children].indexOf(row))
  }
  update()
  input.focus()
}
