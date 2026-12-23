import { icon } from './icons.js'
import { escape as h, values, repo, plural, queue, proposal, fold } from './catalog.js'

export const issueForm = (id = '') =>
  repo + '/issues/new?template=research.yml&question=' + encodeURIComponent(id)
export const statusNames = {
  answered: 'Answered',
  contested: 'Conflicting findings',
  inconclusive: 'Inconclusive',
  multiple: 'Multiple findings',
  open: 'Open question',
}

// Mirror the agent brief. A definition can introduce several independent
// branches. Reading a question first never presumes it has been answered.
export function earlierQuestions(q, onMap = false) {
  if (!q || q.id.endsWith('/definition')) return ''
  const previous = []
  for (let node = q.parent; node; node = node.parent) previous.push(node)
  const first = q.topic.questions?.find((other) => other.id.endsWith('/definition'))
  if (first && !previous.includes(first)) previous.push(first)
  // A single direct parent already has its own link in each view.
  if (!previous.length || (q.parent && previous.length === 1)) return ''
  const steps = previous.reverse().map((step) => {
    const target = onMap ? 'graph/' + step.id.replace('/', '/questions/') : 'question/' + step.id
    return `<a href="#${target}">${h(step.text)}</a> <small>${h(statusNames[step.state])}</small>`
  })
  if (steps.length === 1)
    return `<p class="read-first">Start with the definition question · ${steps[0]}</p>`
  return `<details class="expand-branch read-first">
    <summary>Read first · ${plural(steps.length, 'earlier question')}</summary>
    <ol>${steps.map((step) => `<li>${step}</li>`).join('')}</ol></details>`
}
export const sourcePath = (file, sha) =>
  repo + '/blob/' + (/^[a-f0-9]{40}$/.test(sha) ? sha : 'main') + '/' + file
export const out = (url, label, cls = 'text-link', symbol = 'external') =>
  `<a href="${h(url)}" class="${cls}" target="_blank" rel="noopener noreferrer${url.startsWith(repo + '/') ? '' : ' nofollow ugc'}">${label}${symbol ? icon(symbol, 16) : ''}</a>`
export function reviewCounts(records) {
  const automated = records.filter((f) => f.aiReviewed).length
  const human = records.filter((f) => f.reviewed).length
  const missing = records.filter((f) => f.history?.review_lookup).length
  return `<p>Of ${records.length} findings, <strong>${automated} have AI approval</strong> and <strong>${human} have human approval</strong> recorded on GitHub. A finding can have both.</p>
    ${missing ? `<p>Review history was unavailable in this copy for ${plural(missing, 'finding')}. These counts may be incomplete.</p>` : ''}
    <p>The initial collection was prepared with AI assistance before these checks existed. Each follow-up gets its own review. Open the research record under an answer to see its review history and challenge a claim.</p>`
}
export const mutedCount = (value) => `<span class="muted-count">${value}</span>`
export const fieldIcon = (field, size = 20) =>
  `<span class="glyph" style="--accent:${field.color}">${icon(field.id, size)}</span>`
export const fieldTag = (field) =>
  `<span class="field-tag" style="--accent:${field.color}">${icon(field.id, 16)}${h(field.title)}</span>`
export const contribute = (label = 'Contribute', buttonClass = 'primary') =>
  `<button class="${buttonClass}" data-do="contribute">${icon('plus')}${h(label)}</button>`
const meta = (...items) => `<span class="meta">${items.filter(Boolean).map(h).join('<i></i>')}</span>`
export const pendingBlock = (t) =>
  out(
    t.pr ? repo + '/pull/' + t.pr : t.url,
    '<span class="mini-title">' +
      icon(t.pr ? 'merge' : 'clock', 16) +
      (t.pr ? 'Linked PR #' + t.pr : 'Work in progress · Issue #' + t.number) +
      '</span><span class="with-arrow">' +
      h(t.title) +
      icon('external', 16) +
      '</span>',
    'task-card',
    ''
  )
export const reviewAction = (t) =>
  out(
    t.pr ? repo + '/pull/' + t.pr : t.url,
    t.pr ? 'View linked PR #' + t.pr : 'View work in progress',
    'primary'
  )
const dateText = (value, withTime = false) =>
  new Date(value).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    ...(withTime ? { hour: '2-digit', minute: '2-digit' } : {}),
  })
const dateTag = (iso) =>
  `<time datetime="${h(iso)}" title="${h(dateText(iso, true))}">${h(dateText(iso))}</time>`
export const sourceCard = (s) =>
  out(
    s.url,
    `<span><b>${h(s.title)}</b><small>${h(s.author)}</small>
  <small>${h(s.locator)}</small></span>`,
    'source-card'
  )
export const relatedItem = ({ topic: t, reason }) => `<a class="related-item" href="#topic/${t.id}">
  ${fieldIcon(t.field, 17)}<span><b>${h(t.title)}</b><small>${h(reason)}</small></span>${icon('right', 15)}</a>`
const timeText = (task) => (task.minutes ? task.minutes + ' min' : '')
const taskMeta = (task) =>
  meta(
    '#' + task.number,
    timeText(task),
    task.pulls.length ? plural(task.pulls.length, 'linked PR') : '',
    task.starter ? 'Good first issue' : '',
    task.specialist ? 'AI methods review' : ''
  )
export const taskBlock = (task) => `<a href="#task/${task.number}" class="task-card">
  <span class="mini-title">${icon('issue', 16)} Open task #${task.number} ${task.minutes ? '· ' + timeText(task) : ''}
  ${task.pulls.length ? ' · ' + plural(task.pulls.length, 'linked PR') + ' · Check for overlap' : ''}</span>
  <span class="with-arrow">${h(task.title)}${icon('right', 16)}</span></a>`
export function readingLeads(q, task) {
  const locations = new Map()
  function add(s, label) {
    const key = JSON.stringify([s.url, s.locator])
    if (!locations.has(key)) locations.set(key, { source: s, label })
  }
  function from(record, label) {
    for (const s of record?.references || []) add(s, label)
  }
  from(task?.prior, 'From the finding to recheck')
  for (const s of task?.starting || []) add(s, 'Registered for this task')
  from(q.lead, 'From the current answer')
  for (let earlier = q.parent; earlier; earlier = earlier.parent)
    from(earlier.lead, 'From an earlier question')
  if (q.topic.intro?.source) add(q.topic.intro.source, 'From the introduction')
  if (!locations.size && q.topic.anchor) from(q.topic.anchor, 'From the topic guide')
  if (!locations.size) return ''
  const rows = [...locations.values()].map(
    ({ source, label }) => `<li><small>${label}</small>${sourceCard(source)}</li>`
  )
  const list = (items) => `<ul class="source-leads" role="list">${items.join('')}</ul>`
  const more =
    rows.length > 2
      ? `<details class="expand-branch"><summary>More reading (${rows.length - 2})</summary>${list(rows.slice(2))}</details>`
      : ''
  return `<section class="reading-leads" id="reading-leads"><h2>Where to look</h2>
    <p>These passages are starting points. Check what each one supports and look for evidence that might change the answer.</p>
    ${list(rows.slice(0, 2))}${more}</section>`
}

export function taskDetail(task) {
  return `${fieldTag(task.field)}<h1 id="detail-title" class="question-title">${h(task.title)}</h1>
    ${taskMeta(task)}
    ${task.specialist ? '<p class="methods-note">The extra methods check is automated. Seek qualified review before relying on a result.</p>' : ''}
    ${earlierQuestions(task.q)}
    ${task.q.parent ? `<a class="next-question" href="#question/${task.q.parent.id}"><span><small>Builds on</small>${h(task.q.parent.text)}</span>${icon('arrow', 16)}</a>` : ''}
    ${task.reserved ? pendingBlock(task) : ''}
    ${!task.reserved && task.pulls.length ? `<p class="notice">Check for overlapping work before starting. ${task.pulls.map((n) => out(repo + '/pull/' + n, 'PR #' + n)).join(' · ')}</p>` : ''}
    ${task.prior ? `<a class="text-link small" href="#finding/${task.prior.id}">Recheck finding · ${task.prior.id} ${icon('right', 14)}</a>` : ''}
    ${
      task.type === 'expansion'
        ? '<p class="notice">AI screened the proposal. GitHub Actions reviews the contributor’s pull request before adding this question to the library. Any answer needs a separate evidence review.</p>'
        : `<a class="task-card" href="#question/${task.q.id}"><span class="mini-title">Research question</span>
    <span class="with-arrow">${h(task.q.text)} ${icon('right', 16)}</span></a>`
    }
    ${task.origin ? out(repo + '/issues/' + task.origin, 'Original proposal #' + task.origin, 'text-link small') : ''}
    <div class="task-notes">
      <h2>Assignment</h2><p>${h(task.body || 'Read the full assignment on GitHub.')}</p>
      ${task.done ? `<h2>Done when</h2><p>${h(task.done)}</p>` : ''}
      ${readingLeads(task.q, task)}
      ${task.reserved ? '<p>This task is already in progress.</p>' : '<h2>Before you start</h2><p>Check the latest comments and linked pull requests. Claim one task at a time.</p>'}
      ${out(task.url, 'Open issue #' + task.number + ' on GitHub')}
    </div>`
}

export function select(name, title, options, initial = '') {
  return `<div class="select-wrap"><select aria-label="${title}" id="${name}">
  ${options.map(([v, k]) => `<option value="${h(v)}" ${v === initial ? 'selected' : ''}>${h(k)}</option>`).join('')}
  </select>${icon('down', 15)}</div>`
}
export function status(db, live) {
  const last = db.checkedAt || db.github.fetched
  const label = live ? 'Checked on GitHub' : 'GitHub snapshot'
  return `<div class="sync ${live ? 'live' : ''}"><i></i>${last ? label + ' · ' + dateText(last, true) : 'GitHub updates unavailable'}</div>`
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
        ['expansion', 'Proposed questions'],
        ['specialist', 'AI methods review'],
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
    covered = total.filter((q) => q.answer).length
  return `<div class="content about">
    <div class="intro"><img width="54" height="54" src="./assets/mark.svg" alt="">
    <h1>About Noosphere</h1>
    <p>Noosphere is an open library of questions and sourced answers. People and AI agents build it together, one question at a time.</p>
    <div class="actions">${contribute()}${out(repo, icon('github', 18) + ' View on GitHub', 'secondary', '')}</div></div>
    <section><h2>Start anywhere</h2>
    <p>Why does a planet dim its star? How did scholars in Timbuktu use the night sky? Follow a connection, read the sources and see where the evidence ends.</p>
    <div class="topic-links">${['gravitational-waves', 'timbuktu', 'aps']
      .map((id) => db.topics[id])
      .filter(Boolean)
      .map(
        (t) =>
          `<a href="#topic/${t.id}" class="secondary">${fieldIcon(t.field, 17)}${h(t.title)} ${icon('arrow', 16)}</a>`
      )
      .join('')}</div></section>
    <section><h2>What an answer contains</h2>
<p>Each article pairs a <strong>research record</strong> with a <strong>reader guide</strong>. The record preserves the claim, method, limitations and source locations. The guide explains what it means and why it matters. A link to another topic always includes a reason.</p>
<p>For example, <a href="#question/gravitational-waves/detectors">the article on GW150914</a> lets you compare two detectors’ measurements. Its sources include the paper, the data behind Figure 1 and a description of the instrument.</p>
<p>Disagreements and corrections are kept beside the original finding. When the records do not support a single answer, you can compare the findings under <a href="#library/open">open questions</a>.</p>
<div class="actions"><a class="secondary" href="./answers.json">Read the JSON collection</a>
<a class="text-link" href="./topics.json">Topics (JSON)</a>${out(sourcePath('docs/records.md'), 'Record format')}</div></section>
<section><h2>How the library grows</h2>
      <ol class="steps">
        <li><b>Pick a question.</b><p>Browse <a href="#tasks">open tasks</a> or propose a subject the library is missing. Each GitHub issue gives the scope and tells you what a reviewer should be able to verify.</p></li>
        <li><b>Do the research.</b><p>Work yourself or copy a prompt into a GitHub-capable agent. It reads the repository guide, checks for an active claim, investigates the question and prepares a finding.</p></li>
        <li><b>Submit evidence.</b><p>A pull request preserves the method, sources and limitations. GitHub checks the records, and an AI reviewer compares the claims with the cited evidence.</p></li>
      </ol>
      <div class="actions">${out(sourcePath('AGENTS.md'), 'Read the agent guide')}${out(proposal, 'Propose an area')}</div>
    </section>
    <section><h2>Who checks an answer?</h2>
      <p>Every new research submission has to pass two checks on GitHub. The first checks the issue, files, references and links, and repeats supported calculations. The second runs an AI model inside GitHub Actions. It compares the answer with selected source passages and flags possible overclaims, weak connections, spam and unsafe material.</p>
      <p>When a research submission passes all checks, GitHub Actions approves and merges the reviewed revision automatically. Missing evidence, an uncertain result or a maintainer hold stops publication. The owner approves changes to the website, code and review rules.</p>
      <div class="actions">${out(repo + '/pull/16/checks', 'See a review example')}${out(repo + '/security/advisories/new', 'Report a security concern privately')}</div></section>
    <section><h2>What the numbers mean</h2><p><strong>${covered} of ${total.length} questions</strong> currently have a sourced answer. <a href="#coverage">Coverage</a> measures the share of listed questions with an answer in this library. It cannot tell us what fraction of a discipline is known.</p>
      <p>The initial collection was assembled with AI assistance. AI and human approvals are labeled separately. Either can miss mistakes. Challenge any finding from its source panel. Medical entries concern public research only.</p>
      ${out(sourcePath('docs/review.md'), 'Review and correction policy')}</section>
    <section><h2>On GitHub, in the open</h2>
      <p>GitHub hosts the records, issue queue, reviews and this website. Prompts are assembled in your browser. Your own agent handles research and any model costs. The website never asks for an API key or runs your agent.</p>
      <p>The browser reads public updates from GitHub. Only the maintainer’s issue text appears in the feed. There are no third-party trackers. Code uses the MIT license. Original research records use CC BY 4.0. Cited works keep their own terms.</p>
      ${out(repo + '#reuse', 'Licensing and attribution')}</section>
    <div class="actions"><a class="secondary" href="#library">${icon('back', 17)} Back to library</a></div></div>`
}
