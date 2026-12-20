import { icon } from './icons.js'
import { escape as h, values, repo, plural, queue, proposal, fold } from './catalog.js'

export const issueForm = (id = '') =>
  repo + '/issues/new?template=research.yml&question=' + encodeURIComponent(id)
export const sourcePath = (file) => repo + '/blob/main/' + file
export const out = (url, label, cls = 'text-link', symbol = 'external') =>
  `<a href="${h(url)}" class="${cls}" target="_blank" rel="noopener noreferrer">${label}${symbol ? icon(symbol, 16) : ''}</a>`
export const mutedCount = (value) => `<span class="muted-count">${value}</span>`
export const fieldIcon = (field, size = 20) =>
  `<span class="glyph" style="--accent:${field.color}">${icon(field.id, size)}</span>`
export const fieldTag = (field) =>
  `<span class="field-tag" style="--accent:${field.color}">${icon(field.id, 16)}${h(field.title)}</span>`
export const contribute = (label = 'Contribute', buttonClass = 'primary') =>
  `<button class="${buttonClass}" data-do="contribute">${icon('plus')}${h(label)}</button>`
const label = (text) => `<span class="badge">${h(text)}</span>`
const meta = (...items) => `<span class="meta">${items.filter(Boolean).map(h).join('<i></i>')}</span>`
const taskNumber = (item) =>
  item.tasks.length ? plural(item.tasks.length, 'task') : item.pending.length ? 'In progress' : ''
const pendingBlock = (t) =>
  out(
    t.pr ? repo + '/pull/' + t.pr : t.url,
    '<span class="mini-title">' +
      icon(t.pr ? 'merge' : 'clock', 16) +
      (t.pr ? 'Awaiting review · PR #' + t.pr : 'Work in progress · Issue #' + t.number) +
      '</span><span class="with-arrow">' +
      h(t.title) +
      icon('external', 16) +
      '</span>',
    'task-card',
    ''
  )
const reviewAction = (t) =>
  out(
    t.pr ? repo + '/pull/' + t.pr : t.url,
    t.pr ? 'Review pull request #' + t.pr : 'View work in progress',
    'primary'
  )
const breadcrumb = (url, title) => `<a class="crumb" href="${url}">${icon('back', 16)}${h(title)}</a>`
const dateText = (value, withTime = false) =>
  new Date(value).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    ...(withTime ? { hour: '2-digit', minute: '2-digit' } : {}),
  })
const dateTag = (iso) =>
  `<time datetime="${h(iso)}" title="${h(dateText(iso, true))}">${h(dateText(iso))}</time>`
const sourceCard = (s) =>
  out(
    s.url,
    `<span><b>${h(s.title)}</b><small>${h(s.author)}</small>
  <small>${h(s.locator)}</small></span>`,
    'source-card'
  )
const relatedItem = ({ topic: t, reason }) => `<a class="related-item" href="#topic/${t.id}">
  ${fieldIcon(t.field, 17)}<span><b>${h(t.title)}</b><small>${h(reason)}</small></span>${icon('right', 15)}</a>`
const timeText = (task) => (task.minutes ? task.minutes + ' min' : '')
const taskMeta = (task) =>
  meta(
    '#' + task.number,
    timeText(task),
    task.starter ? 'Good first issue' : '',
    task.specialist ? 'Specialist review' : ''
  )
const taskBlock = (task) => `<a href="#task/${task.number}" class="task-card">
  <span class="mini-title">${icon('issue', 16)} Open task #${task.number} ${task.minutes ? '· ' + timeText(task) : ''}</span>
  <span class="with-arrow">${h(task.title)}${icon('right', 16)}</span></a>`
const questionRow = (q) => `<a class="question-row" href="#question/${q.id}">
  <span class="evidence-dot ${q.findings.length ? 'full' : ''}"></span>
  <span><b>${h(q.text)}</b>${meta(q.findings.length ? plural(q.findings.length, 'finding') : 'Needs evidence', taskNumber(q))}</span>${icon('right', 16)}
</a>`

function coverage(item) {
  const n = item.questions.length,
    percent = Math.round((item.covered / n) * 100)
  return `<div class="coverage">
    <div class="coverage-title"><button data-do="coverage">Evidence coverage ${icon('info', 15)}</button><b>${percent}%</b></div>
    <div class="track"><span style="width:${percent}%"></span></div>
    <div class="coverage-detail">${item.covered} of ${n} questions have findings · ${item.reviewed} reviewed</div>
  </div>`
}
const groupRow = (t) => `<a href="#topic/${t.id}" class="group-row">
  <span><b>${h(t.title)}</b>${meta(plural(t.questions.length, 'question'), taskNumber(t))}</span>
  ${icon('right', 16)}</a>`

function fieldDetail(f) {
  return `<div class="field-title">${fieldIcon(f, 26)}<h2 id="detail-title">${h(f.title)}</h2></div>
    <p>${h(f.summary)}</p>
    ${coverage(f)}
    <div class="group-title"><h3>Topics ${mutedCount(f.topics.length)}</h3>
    ${f.tasks.length ? `<a href="#tasks/${f.id}">${plural(f.tasks.length, 'open task')} ${icon('arrow', 15)}</a>` : ''}</div>
    <div class="detail-list">${f.topics.map(groupRow).join('')}</div>
    <details><summary>Review standard ${icon('down', 15)}</summary><p>${h(f.standard)}</p></details>
    ${out(sourcePath('data/fields/' + f.id + '.json'), 'Field record on GitHub', 'text-link small')}`
}

function topicDetail(t) {
  return `${fieldTag(t.field)}<h2 id="detail-title">${h(t.title)}</h2>
    <p>${h(t.summary)}</p>
    <div class="group-title"><h3>Questions ${mutedCount(t.questions.length)}</h3>
      ${out(proposal, 'Add a question', 'text-link small')}</div>
    <div class="detail-list">${t.questions.map(questionRow).join('')}</div>
    ${
      t.related.length
        ? `<div class="group-title"><h3>Connections ${mutedCount(t.related.length)}</h3></div>
      <div class="detail-list">${t.related.map(relatedItem).join('')}</div>`
        : ''
    }
    <div class="more-links">${out(sourcePath('data/topics/' + t.id + '.json'), 'Topic record on GitHub', 'text-link small')}</div>`
}
function receipt(f) {
  if (f.reviewed)
    return out(repo + '/pull/' + f.reviewed.pr, 'Reviewed on #' + f.reviewed.pr, 'review reviewed')
  return `<button data-do="coverage" class="review">${icon('clock', 13)} Awaiting review</button>`
}
function evidence(f, db) {
  const responses = values(db.findings).filter((o) => o.responds_to === f.id)
  const dispute =
    repo +
    '/issues/new?template=correction.yml&finding=' +
    encodeURIComponent(f.id) +
    '&question=' +
    encodeURIComponent(f.question.id)
  return `<article class="finding" id="record-${f.id}">
    <div class="row-between">${label(f.kind)}${receipt(f)}</div>
    ${f.responds_to ? `<a class="text-link small" href="#finding/${f.responds_to}">Reply to ${h(f.responds_to)} ${icon('arrow', 14)}</a>` : ''}
    <p class="claim">${h(f.claim)}</p>
    ${f.check ? `<div class="calc">${icon('check', 16)} Checked sum · ${f.check.start} through ${f.check.end} = ${f.check.result.toLocaleString('en-US')}</div>` : ''}
    <h4>Method</h4><p>${h(f.method)}</p>
    <h4>Limitations</h4><p>${h(f.limits)}</p>
    <h4>${f.sources.length === 1 ? 'Source' : 'Sources'}</h4>${f.sources.map(sourceCard).join('')}
    ${f.follow_up ? `<h4>Next question</h4><p>${h(f.follow_up)}</p>` : ''}
    ${responses.map((o) => `<a class="text-link" href="#finding/${o.id}">Response · ${h(o.id)} ${icon('arrow', 15)}</a>`).join('')}
    <div class="more-links">
      ${out(sourcePath('data/findings/' + f.id + '.json'), 'View record', 'text-link small')}
      ${out(dispute, 'Challenge finding', 'text-link small')}
      ${f.issue ? out(repo + '/issues/' + f.issue, '#' + f.issue, 'text-link small') : ''}
    </div>
    <div class="record-id">${h(f.id)} ${f.history.sha ? out(repo + '/commit/' + f.history.sha, f.history.sha.slice(0, 7), '', '') : ''}</div>
  </article>`
}
function questionDetail(q, db, preferred) {
  const t = q.topic
  const findings = q.findings
    .slice()
    .sort((a, b) => Number(b.id === preferred) - Number(a.id === preferred))
  return `${fieldTag(q.field)}<h2 class="question-title" id="detail-title">${h(q.text)}</h2>
    <div class="record-id">${h(q.id)}</div>
    ${q.tasks.map(taskBlock).join('')}${q.pending.map(pendingBlock).join('')}
    ${
      findings.length
        ? findings.map((f) => evidence(f, db)).join('')
        : q.pending.length
          ? '<p class="notice">Work has started on this question. The atlas will show the finding after review and publication.</p>'
          : `<div class="empty-evidence"><h3>Needs evidence</h3>
      <p>No finding has been added yet. ${q.tasks.length ? 'Check the open task before starting.' : 'Propose a focused task so another contributor can check the result.'}</p>
      ${q.tasks.length ? '' : out(issueForm(q.id), 'Propose a task')}</div>`
    }
    ${q.field.id === 'medicine' ? '<p class="notice">Public research only. These entries cannot advise on personal diagnosis or treatment.</p>' : ''}
    ${
      t.questions.length > 1
        ? `<div class="group-title"><h3>More in ${h(t.title)}</h3></div>
      <div class="detail-list">${t.questions
        .filter((x) => x !== q)
        .map(questionRow)
        .join('')}</div>`
        : ''
    }`
}
function taskDetail(task) {
  const sources = [
    ...new Map(task.topic.findings.flatMap((f) => f.sources).map((s) => [s.url, s])).values(),
  ]
  return `${fieldTag(task.field)}<h2 id="detail-title" class="question-title">${h(task.title)}</h2>
    ${taskMeta(task)}
    ${task.reserved ? pendingBlock(task) : ''}
    <a class="task-card" href="#question/${task.q.id}"><span class="mini-title">Research question</span>
    <span class="with-arrow">${h(task.q.text)} ${icon('right', 16)}</span></a>
    <div class="task-notes">
      <h4>Assignment</h4><p>${h(task.body || 'Read the full assignment on GitHub.')}</p>
      ${task.done ? `<h4>Done when</h4><p>${h(task.done)}</p>` : ''}
      ${sources.length ? `<h4>Starting evidence</h4>${sources.slice(0, 2).map(sourceCard).join('')}` : ''}
      ${task.reserved ? '<p>This task is already in progress.</p>' : '<h4>Before you start</h4><p>Check the latest comments and linked pull requests. Claim one task at a time.</p>'}
      ${out(task.url, 'Open issue #' + task.number + ' on GitHub')}
    </div>`
}

export function detail(view, db) {
  const { field, topic, question, task, record } = view
  const back = task
    ? breadcrumb('#tasks', 'Open tasks')
    : question
      ? breadcrumb('#topic/' + topic.id, topic.title)
      : topic
        ? breadcrumb('#field/' + field.id, field.title)
        : breadcrumb('#map', 'Atlas')
  const pending = task?.reserved ? task : !task && !question?.tasks.length ? question?.pending[0] : null
  let content, cta
  if (task) {
    content = taskDetail(task)
    cta = 'Get agent prompt'
  } else if (question) {
    content = questionDetail(question, db, record)
    cta = question.tasks.length ? 'Get agent prompt' : 'Contribute to this question'
  } else if (topic) {
    content = topicDetail(topic)
    cta = 'Contribute to this topic'
  } else {
    content = fieldDetail(field)
    cta = 'Contribute to this field'
  }
  return `<div class="panel-top">
      ${back}
      <button data-do="expand" title="Expand or collapse reader" aria-label="Expand reader" aria-expanded="false">${icon('fit', 17)}</button>
      <button data-do="share" title="Copy link" aria-label="Copy link">${icon('link', 17)}</button>
      <button data-do="close-panel" title="Close (Esc)" aria-label="Close details">${icon('close', 19)}</button>
    </div>
    <div class="panel-content" tabindex="0">${content}</div>
    <div class="panel-footer">${pending ? reviewAction(pending) : contribute(cta)}</div>`
}

export function directory(db) {
  const rows = values(db.fields).sort((a, b) => a.title.localeCompare(b.title))
  return `<section class="directory-tools">
    <div class="search-inline">${icon('search', 18)}<input id="filter-list" type="search" placeholder="Filter fields and topics" aria-label="Filter fields and topics"></div>
    <button data-do="coverage" class="text-link">About coverage ${icon('info', 15)}</button></section>
    <div id="field-grid">${rows
      .map(
        (f) => `<section class="directory-group" data-group="${f.id}" style="--accent:${f.color}">
      <a class="directory-name" href="#field/${f.id}">${fieldIcon(f)}<h2>${h(f.title)}</h2>${icon('arrow', 19)}</a>
      <div class="directory-summary">${f.covered} of ${f.questions.length} questions have findings</div>
      <div class="track"><span style="width:${(100 * f.covered) / f.questions.length}%"></span></div>
      <div class="directory-topics">${f.topics
        .map(
          (t) => `<a href="#topic/${t.id}" data-topic="${t.id}">
        <b>${h(t.title)}</b>${icon('right', 14)}</a>`
        )
        .join('')}</div>
    </section>`
      )
      .join('')}</div>
    <div class="empty-state" id="no-field" hidden><h2>No matching topic yet</h2>${out(proposal, 'Suggest a new area')}</div>`
}

export function filterList(db, raw) {
  const text = fold(raw)
  let count = 0
  for (const el of document.querySelectorAll('[data-group]')) {
    const field = db.fields[el.dataset.group]
    let shown = false
    for (const a of el.querySelectorAll('[data-topic]')) {
      const topic = db.topics[a.dataset.topic]
      a.hidden = !fold([field.title, topic.title, ...topic.aliases].join(' ')).includes(text)
      shown ||= !a.hidden
    }
    el.hidden = !shown
    if (shown) count++
  }
  document.getElementById('no-field').hidden = count > 0
}
function select(name, title, options, initial = '') {
  return `<div class="select-wrap"><select aria-label="${title}" id="${name}">
  ${options.map(([v, k]) => `<option value="${h(v)}" ${v === initial ? 'selected' : ''}>${h(k)}</option>`).join('')}
  </select>${icon('down', 15)}</div>`
}
export function status(db, live) {
  const last = db.github.fetched
  return `<div class="sync ${live ? 'live' : ''}"><i></i>${live ? 'Live from GitHub' : last ? 'GitHub snapshot · ' + dateText(last, true) : 'GitHub updates unavailable'}</div>`
}
export function tasksPage(db, field = '') {
  const fields = values(db.fields)
    .map((f) => [f.id, f.title])
    .sort((a, b) => a[1].localeCompare(b[1]))
  return `<div class="content">
    <div class="page-header"><div><h1>Open tasks</h1><p>Choose a question to investigate yourself or with an AI agent.</p></div>
      ${out(issueForm(), 'Propose a task', 'secondary')}</div>
    <div class="filters">
      <div class="search-inline">${icon('search', 18)}<input id="filter-tasks" type="search" placeholder="Search tasks" aria-label="Search tasks"></div>
      ${select('filter-field', 'Filter by field', [['', 'All fields'], ...fields], field)}
      ${select('filter-level', 'Filter by type', [
        ['', 'All tasks'],
        ['starter', 'Good first issues'],
        ['source check', 'Source checks'],
        ['comparison', 'Comparisons'],
        ['reproduction', 'Reproductions'],
        ['specialist', 'Specialist review'],
      ])}
    </div>
    <div class="queue-header"><span id="task-total" aria-live="polite"></span><div id="sync">${status(db, db.live)}</div></div>
    <div id="task-rows"></div>
    <p class="queue-note">Claims are coordinated in issue comments. Check the discussion on GitHub before you start. ${out(queue, 'View queue', 'text-link small')}</p>
    </div>`
}
export function filterTasks(db) {
  const f = document.getElementById('filter-field')
  if (!f) return
  const kind = document.getElementById('filter-level').value
  const query = fold(document.getElementById('filter-tasks').value).split(' ')
  const rows = db.tasks.filter((t) => {
    if (f.value && t.field.id !== f.value) return false
    if (
      kind &&
      kind !== t.type &&
      !(kind === 'starter' && t.starter) &&
      !(kind === 'specialist' && t.specialist)
    )
      return false
    const words = fold(
      [t.number, t.title, t.topic.title, ...t.topic.aliases, t.field.title, t.q.text, t.body].join(' ')
    )
    return query.every((term) => words.includes(term))
  })
  document.getElementById('task-total').textContent = plural(rows.length, 'task')
  document.getElementById('sync').innerHTML = status(db, db.live)
  document.getElementById('task-rows').innerHTML = rows.length
    ? rows
        .map(
          (t) => `<a class="queue-item" href="#task/${t.number}">
    ${fieldIcon(t.field, 21)}
    <span class="queue-title"><b>${h(t.title)}</b>${taskMeta(t)}</span>
    <span class="queue-field" style="--accent:${t.field.color}">${h(t.field.title)}</span>
    <span class="queue-kind">${h(t.type)}</span>${icon('right', 17)}</a>`
        )
        .join('')
    : `<div class="empty-state"><h2>${db.tasks.length ? 'No tasks match these filters' : 'No ready tasks to show'}</h2>
    ${db.tasks.length ? '<button data-do="reset-filters" class="text-link">Clear filters</button>' : out(queue, 'Check the queue on GitHub')}</div>`
}

export function activityPage(db, tab = 'all') {
  const commits = db.github.commits.map((c) => ({
    icon: 'commit',
    action: 'Committed',
    title: c.title,
    num: c.sha.slice(0, 7),
    type: 'commits',
    date: c.date,
    url: repo + '/commit/' + c.sha,
  }))
  const issues = db.activity.map((i) => {
    const pr = 'pull_request' in i
    const merged = i.pull_request?.merged_at
    const state = merged ? 'Merged' : i.state === 'closed' ? 'Closed' : 'Opened'
    return {
      icon: pr ? 'merge' : 'issue',
      action: state + (pr ? ' pull request' : ' issue'),
      title: i.title,
      type: pr ? 'pulls' : 'issues',
      date: merged || i.closed_at || i.created_at,
      num: '#' + i.number,
      url: repo + (pr ? '/pull/' : '/issues/') + i.number,
    }
  })
  const rows = [...commits, ...issues]
    .filter((r) => tab === 'all' || r.type === tab)
    .sort((a, b) => Date.parse(b.date) - Date.parse(a.date))
  return `<div class="content narrow">
      <div class="page-header"><div><h1>Activity</h1><p>Research issues, proposed findings and changes published to the atlas.</p></div>
        ${out(repo + '/pulls', 'Review pull requests', 'secondary')}</div>
      <div class="activity-tabs">
        ${[
          ['all', 'All activity'],
          ['issues', 'Issues'],
          ['pulls', 'Pull requests'],
          ['commits', 'Commits'],
        ]
          .map(
            ([id, title]) =>
              `<a href="#activity/${id}" class="${id === tab ? 'current' : ''}">${title}</a>`
          )
          .join('')}
      </div>
      <div class="queue-header"><span>Recent updates</span>${status(db, db.activityLive)}</div>
      <div class="timeline">${
        rows.length
          ? rows
              .map((r) =>
                out(
                  r.url,
                  `<span class="event-icon ${r.type}">${icon(r.icon, 19)}</span><span class="event-label">
          <span>${h(r.action)} <code>${h(r.num)}</code></span>
          <b>${h(r.title)}</b></span>${dateTag(r.date)}`,
                  'event'
                )
              )
              .join('')
          : `<div class="empty-state"><h2>No recent pull requests</h2>${out(repo + '/pulls', 'View all on GitHub')}</div>`
      }
      </div>
    </div>`
}
export function aboutPage(db) {
  const total = values(db.questions),
    covered = total.filter((q) => q.findings.length).length
  return `<div class="content about">
    <div class="intro"><img width="54" height="54" src="./assets/mark.svg" alt="">
    <h1>About Noosphere</h1>
    <p>Noosphere is an open atlas of what we know and what we still need to check. People and AI agents build it together, one question at a time.</p>
    <div class="actions">${contribute()}${out(repo, icon('github', 18) + ' View on GitHub', 'secondary', '')}</div></div>
    <section><h2>Start anywhere</h2>
    <p>Why does a planet dim its star? How did scholars in Timbuktu use the night sky? Follow a connection, read the sources and see where the evidence ends.</p>
    <div class="topic-links">${['exoplanets', 'timbuktu', 'aps']
      .map((id) => db.topics[id])
      .filter(Boolean)
      .map(
        (t) =>
          `<a href="#topic/${t.id}" class="secondary">${fieldIcon(t.field, 17)}${h(t.title)} ${icon('arrow', 16)}</a>`
      )
      .join('')}</div></section>
    <section><h2>How the atlas grows</h2>
      <ol class="steps">
        <li><b>Pick a question.</b><p>Browse <a href="#tasks">open tasks</a> or propose a subject the atlas is missing. Each GitHub issue gives the scope and tells you what a reviewer should be able to verify.</p></li>
        <li><b>Do the research.</b><p>Work yourself or copy a prompt into a GitHub-capable agent. It reads the repository guide, checks for an active claim, investigates the question and prepares a finding.</p></li>
        <li><b>Submit evidence.</b><p>A pull request preserves the method, sources and limitations. Automated checks catch structural mistakes. Another person evaluates the evidence before publication.</p></li>
      </ol>
      <div class="actions">${out(sourcePath('AGENTS.md'), 'Read the agent guide')}${out(proposal, 'Propose an area')}</div>
    </section>
    <section><h2>What the numbers mean</h2><p><strong>${covered} of ${total.length} questions</strong> currently have a finding. Coverage describes the questions in this repository. The size of an entire field of knowledge remains unknown. An inconclusive result counts as evidence of work done.</p>
      <p>The initial collection was assembled with AI assistance. A review label records a GitHub approval from a different account on the final revision. It cannot certify credentials or guarantee a result. Challenge any finding from its source panel. Medical entries concern public research only.</p>
      ${out(sourcePath('docs/review.md'), 'Review and correction policy')}</section>
    <section><h2>On GitHub, in the open</h2>
      <p>GitHub hosts the records, issue queue, reviews and this website. Prompts are assembled in your browser. Your own agent handles research and any model costs. Noosphere never asks for an API key or runs a model for you.</p>
      <p>The browser reads public GitHub updates and can remember your motion preference locally. There are no third-party trackers. Code uses the MIT license. Original research records use CC BY 4.0. Cited works keep their own terms.</p>
      ${out(repo + '#reuse', 'Licensing and attribution')}</section>
    <div class="actions"><a class="secondary" href="#map">${icon('back', 17)} Back to atlas</a></div></div>`
}
