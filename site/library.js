import { icon } from './icons.js'
import {
  values,
  escape as h,
  plural,
  fold,
  proposal,
  repo,
  questionLookup,
  topicMatch,
  lookupTopic,
} from './catalog.js'
import { out, fieldIcon, select, contribute, statusNames } from './views.js'

// A reading order, never a ranking of evidence quality.
const featured = [
  'ukiyo-e-roles',
  'carbon-in-plants',
  'gw150914-detection',
  'rosetta-scripts',
  'konigsberg-round-trip',
  'aps-criteria-purpose',
  'ice-air-bubbles',
  'khipu-accounts',
  'ren-two-senses',
  'web-cern',
  'transit-light-curve',
  'ten-rows',
  'cedilla-sequences',
]
const artwork = {
  'woodblock-prints': [
    'wave.jpg',
    'Hokusai, Under the Wave off Kanagawa, The Metropolitan Museum of Art',
    'https://www.metmuseum.org/art/collection/search/45434',
  ],
  photosynthesis: [
    'leaf.jpg',
    'Green leaves, Rosendahl, public domain',
    'https://commons.wikimedia.org/wiki/File:Green_leaves_macro.jpg',
  ],
  'rosetta-stone': [
    'stone.jpg',
    'The Rosetta Stone, photographed by Matija Podhraški',
    'https://commons.wikimedia.org/wiki/File:Rosetta_stone.jpg',
  ],
}
export function picture(id, credit = false) {
  const art = Object.hasOwn(artwork, id) && artwork[id]
  if (!art) return ''
  const [image, alt, url] = art
  const img = `<img src="./assets/images/${image}" loading="lazy" alt="${h(alt)}" />`
  return credit
    ? `<figure class="photo">${img}<figcaption>${out(url, h(alt), 'credit')}</figcaption></figure>`
    : img
}
export const fieldName = (f) =>
  `<a class="field-name" href="#field/${f.id}" style="--accent:${f.color}">${fieldIcon(f, 16)}${h(f.title)}</a>`
export const pathTag = (t) =>
  `<div class="path-tag">${fieldName(t.field)}${icon('right', 13)}<a href="#topic/${t.id}">${h(t.title)}</a></div>`
export function introLabel(t) {
  return (
    {
      guide: 'Editorial introduction',
      lead: 'Reading lead',
      answer: 'Definition from the current finding',
    }[t.intro?.kind] || 'Research scope'
  )
}
export function questionStatus(q) {
  if (q.state === 'open' && q.pending.length) return 'In progress'
  if (q.state === 'open' && q.tasks.some((task) => task.pulls.length)) return 'Check for overlap'
  if (q.state === 'open' && q.tasks.length) return 'Open task'
  return statusNames[q.state]
}
export function questionAction(q) {
  if (q.answer) return 'Read explanation'
  if (q.findings.length > 1) return 'Compare findings'
  return q.findings.length ? 'Read finding' : 'Open question'
}
export function resultText(q) {
  if (q.answer) return h(q.answer)
  return (
    {
      contested:
        'A correction, disagreement or unsuccessful recheck leaves this question open. Compare the evidence before drawing a conclusion.',
      inconclusive:
        'The investigation did not establish a conclusive answer. Read what was checked and what remains uncertain.',
      multiple: 'This question has more than one result. Read the findings and compare their scope.',
    }[q.state] || 'This question is still open.'
  )
}
export function reviewLabel(q) {
  if (q.state !== 'answered') return `<span class="state-label">${h(statusNames[q.state])}</span>`
  if (q.lead?.history?.local) return '<span class="state-label">Local finding</span>'
  if (q.lead?.reviewed)
    return out(
      repo + '/pull/' + q.lead.reviewed.pr,
      icon('check', 15) + 'Human reviewed',
      'reviewed',
      ''
    )
  if (q.lead?.aiReviewed)
    return out(q.lead.aiReviewed.automation, icon('check', 15) + 'AI reviewed', 'reviewed', '')
  if (q.lead?.history?.review_lookup)
    return '<span class="state-label">Review history unavailable</span>'
  const checked = q.findings.some(
    (f) => f.kind === 'verification' && f.responds_to === q.lead?.id && f.reviewed
  )
  const label = checked
    ? 'Reviewed follow-up'
    : q.lead?.issue
      ? 'Review unconfirmed'
      : 'Initial collection'
  return `<button data-do="coverage" class="review" title="How review works">${icon(checked ? 'check' : 'book', 14)}${label}</button>`
}
const urls = (q) => new Set(q.findings.flatMap((f) => f.references.map((s) => s.url)))
const illustration = (t) =>
  picture(t.id) || (t.id === 'gravitational-waves' ? '<span data-mini-signal></span>' : '')
const thumbnail = (t, url, image) =>
  image ? `<a class="thumb" href="${url}" aria-label="Read about ${h(t.title)}">${image}</a>` : ''

export function answerRow(q, { art = true, trail = true, excerpt = true } = {}) {
  const t = q.topic,
    url = '#question/' + q.id
  const image = art && illustration(t)
  return `<article class="answer-row ${image ? 'with-art' : ''}" style="--accent:${t.field.color}">
  <div class="row-copy">${trail ? pathTag(t) : ''}
  <h2><a href="${url}">${h(q.text)}</a></h2>
  ${excerpt ? `<p class="answer-text">${resultText(q)}</p>` : ''}
  <div class="answer-meta">
  <a class="read-link" href="${url}">${questionAction(q)} ${icon('arrow', 15)}</a>
  <a class="source-count" href="${url}/sources">${icon('book', 15)}${plural(urls(q).size, 'source')}</a>
  ${reviewLabel(q)}</div>
  </div>
  ${thumbnail(t, url, image)}
 </article>`
}
export function proposed(item, compact = false) {
  if (!item.proposals.length) return ''
  const title = item.topic ? 'Proposed follow-ups' : 'Proposed questions'
  const rows = item.proposals.map((question) => {
    const task = question.tasks[0] || question.pending[0]
    const stage = task.reserved ? 'In progress' : task.pulls.length ? 'Check for overlap' : 'View task'
    const source =
      !item.topic && question.parent ? `<small>Builds on ${h(question.parent.text)}</small>` : ''
    return `<a class="next-question" href="#task/${task.number}">
      <span><small>${stage} · #${task.number}</small>${h(question.text)}${source}</span>${icon('arrow', 16)}</a>`
  })
  const more =
    rows.length > 3
      ? `<details class="expand-branch"><summary>${rows.length - 3} more proposals</summary>${rows.slice(3).join('')}</details>`
      : ''
  return `<section class="proposals ${compact ? '' : 'reader-block'}">
    ${compact ? `<h3>${title}</h3>` : `<h2>${title}</h2>`}
    ${rows.slice(0, 3).join('')}${more}</section>`
}

function workLink(q) {
  const task = q.tasks.find((item) => item.pulls.length) || q.tasks[0]
  if (task) {
    const label = task.pulls.length ? 'Check for overlap' : plural(q.tasks.length, 'open task')
    return `<a href="#task/${task.number}">${icon('issue', 15)}${label}</a>`
  }
  if (!q.pending.length) return '<span>Needs evidence</span>'
  const active = q.pending[0]
  return `<a href="#task/${active.number}">${icon('clock', 15)}${active.pr ? 'Linked PR #' + active.pr : 'In progress'}</a>`
}

export function gapRow(q, trail = true) {
  if (q.proposal) {
    const task = q.tasks[0] || q.pending[0]
    const url = '#task/' + task.number
    return `<article class="answer-row gap-row"><div class="row-copy">
      ${fieldName(q.field)}<h2><a href="${url}">${h(q.text)}</a></h2>
      <div class="answer-meta"><span class="state-label">Proposed question</span>
      ${task.specialist ? '<span>AI methods review</span>' : ''}
      <a class="read-link" href="${url}">${task.reserved ? 'In progress' : 'View task'} #${task.number} ${icon('arrow', 15)}</a></div>
    </div></article>`
  }
  const url = '#question/' + q.id
  return `<article class="answer-row gap-row">
  <div class="row-copy">${trail ? pathTag(q.topic) : ''}<h2><a href="${url}">${h(q.text)}</a></h2>
    <div class="answer-meta">
    <a class="read-link" href="${url}">View question ${icon('arrow', 15)}</a>
    ${workLink(q)}
    </div>
  </div>
 </article>`
}
function topicRow(t) {
  const image = illustration(t)
  return `<article class="answer-row topic-row ${image ? 'with-art' : ''}">
  <div class="row-copy">${fieldName(t.field)}
  <h2><a href="#topic/${t.id}">${h(t.title)} ${icon('arrow', 18)}</a></h2>
  <p class="answer-text">${h(t.intro?.text || t.summary)}</p>
  <div class="answer-meta">
  <a class="read-link" href="#graph/${t.id}/questions">${icon('network', 16)} Question map</a>
  <span>${introLabel(t)}</span>
  <span>${plural(t.questions.filter((q) => q.answer).length, 'answer')}</span><span>${plural(t.questions.filter((q) => !q.answer).length, 'open question')}</span>
  <a href="#graph/${t.id}">${icon('graph', 16)}${plural(t.neighbors.length, 'connection')}</a></div></div>
  ${thumbnail(t, '#topic/' + t.id, image)}
 </article>`
}

const tabs = [
  ['topics', 'Topics'],
  ['answers', 'Answers'],
  ['open', 'Open questions'],
]
function groups(area) {
  return {
    answers: values(area.questions).filter((q) => q.answer),
    open: [...area.proposals, ...values(area.questions).filter((q) => !q.answer)],
    topics: values(area.topics),
  }
}
export function libraryState(db, path, params) {
  const [, id, section] = path.split('/')
  const field = path.startsWith('field/') ? db.fields[id] : undefined
  const mode = path === 'list' ? 'topics' : field ? section : id
  // Saved search links from the earlier library opened on the answers tab.
  const initial = params.has('q') || params.has('sort') ? 'answers' : 'topics'
  return {
    base: 'library',
    library: true,
    path,
    field,
    mode: tabs.some(([key]) => key === mode) ? mode : initial,
    query: (params.get('q') || '').slice(0, 160),
    order: params.get('sort') === 'az' ? 'az' : 'featured',
    title: field?.title || 'Knowledge library',
  }
}
function libraryURL(view, field, mode) {
  const params = new URLSearchParams()
  if (view.query) params.set('q', view.query)
  if (view.order === 'az') params.set('sort', 'az')
  return (
    '#' +
    (field ? 'field/' + field.id : 'library') +
    (mode === 'topics' && !params.size ? '' : '/' + mode) +
    (params.size ? '?' + params : '')
  )
}
const orderedFields = (db) => values(db.fields).sort((a, b) => a.title.localeCompare(b.title))
export function libraryPage(db, view) {
  const fields = orderedFields(db),
    f = view.field,
    area = f || db
  const all = values(db.questions),
    done = all.filter((q) => q.answer).length
  const list = [null, ...fields]
  return `<div class="library-layout">
 <aside class="browse" aria-label="Browse by field">
  <h2>Browse by field</h2>
  <nav class="field-nav">${list
    .map(
      (
        item
      ) => `<a class="field-choice" data-field="${item?.id || ''}" href="${h(libraryURL(view, item, view.mode))}" ${(item || null) === (f || null) ? 'aria-current="page"' : ''}>
    ${item ? fieldIcon(item, 19) : icon('layers', 19)}<span>${h(item?.title || 'All fields')}</span><span class="field-count">${groups(item || db)[view.mode].length}</span></a>`
    )
    .join('')}</nav>
  <div class="side-note"><a href="#coverage"><span>Library coverage</span>${icon('arrow', 16)}</a>
   <div class="track"><span style="width:${(done * 100) / all.length}%"></span></div>
   <p>${done} of ${all.length} questions answered</p>
  </div>
  ${out(proposal, 'Suggest a field', 'suggest')}
 </aside>
 <section class="library-main">
  <div class="library-heading"><h1>${h(view.title)}</h1><button class="quiet how" data-do="how">${icon('info', 16)}<span>How it works</span></button></div>
  ${f ? `<p class="field-summary">${h(f.summary)}</p>` : view.mode === 'topics' ? '<p class="field-summary">Start with a topic, then follow its questions from the basics to open research.</p>' : ''}
  <div class="library-filters">
   <div class="search-inline library-search">
   ${icon('search', 21)}
   <input type="search" id="library-query" placeholder="${matchMedia('(max-width: 620px)').matches ? 'Search library' : 'Search questions, answers and topics'}" aria-label="Search questions, answers and topics" value="${h(view.query)}" autocomplete="off" maxlength="160" aria-controls="results-list">
   <kbd>/</kbd></div>
   <div class="mobile-fields">${select(
     'choose-field',
     'Browse by field',
     list.map((item) => [item?.id || '', item?.title || 'All fields']),
     f?.id || ''
   )}</div>
  </div>
  <div class="result-tools"><nav class="result-tabs" aria-label="Browse library">${tabs.map(([key, label]) => `<a data-tab="${key}" href="${h(libraryURL(view, f, key))}" ${key === view.mode ? 'aria-current="page"' : ''}>${label}<span>${groups(area)[key].length}</span></a>`).join('')}</nav>
   <div class="sort">${icon('sort', 15)}${select(
     'sort-library',
     'Sort results',
     [
       ['featured', 'Featured'],
       ['az', 'A to Z'],
     ],
     view.order
   )}</div>
  </div>
  <div id="result-status" class="sr-only" role="status"></div>
  <div id="topic-match"></div>
  <div id="results-list"></div>
  <div class="library-end"><a href="#coverage" class="text-link">See coverage ${icon('arrow', 15)}</a>${out(proposal, 'Propose a new area')}</div>
 </section>
 </div>`
}
const position = (id) => {
  const idx = featured.indexOf(id)
  return idx < 0 ? featured.length : idx
}
function rank(item) {
  // A second answer in the same topic must not displace the featured question.
  if (item.topic) return position(item.lead?.id)
  return item.findings.reduce((best, finding) => Math.min(best, position(finding.id)), featured.length)
}
const words = new WeakMap()
function keywords(item) {
  if (words.has(item)) return words.get(item)
  const t = item.topic || item
  const text = fold(
    [
      item.id,
      t.title,
      t.field.title,
      t.summary,
      t.intro?.text,
      ...t.aliases,
      item.text,
      ...(item.questions?.map((q) => q.text) || []),
      ...item.findings.flatMap((f) => [
        f.claim,
        f.guide?.answer,
        f.guide?.background,
        f.guide?.why,
        ...f.references.flatMap((s) => [s.title, s.author]),
        ...(f.guide?.terms?.map((val) => val.term) || []),
      ]),
    ].join(' ')
  )
  words.set(item, text)
  return text
}
export function filterLibrary(db, view, changeURL = false) {
  const input = document.getElementById('library-query')
  if (!input) return
  view.query = input.value
  view.order = document.getElementById('sort-library').value
  if (changeURL) history.replaceState(history.state, '', libraryURL(view, view.field, view.mode))
  const tokens = fold(view.query).split(' ').filter(Boolean)
  const direct = questionLookup(db, view.query)
  const topics = values(db.topics)
  const subject = !direct && lookupTopic(topics, view.query)
  const definition = subject && !topicMatch(topics, view.query)
  const match = (item) =>
    direct
      ? item === direct.question || item === direct.topic
      : subject
        ? item === subject || item.topic === subject
        : !tokens.length ||
          tokens.every((token) =>
            keywords(item)
              .split(' ')
              .some((s) => s.startsWith(token))
          )
  const groupsHere = groups(view.field || db)
  for (const link of document.querySelectorAll('[data-tab]')) {
    const key = link.dataset.tab
    link.href = libraryURL(view, view.field, key)
    link.querySelector('span').textContent = groupsHere[key].filter(match).length
  }
  for (const link of document.querySelectorAll('.field-choice')) {
    const f = db.fields[link.dataset.field]
    link.href = libraryURL(view, f, view.mode)
    link.querySelector('.field-count').textContent = groups(f || db)[view.mode].filter(match).length
  }
  // Offer the starting point separately, even if this topic has no answer yet.
  const t = subject && groupsHere.topics.includes(subject) && subject
  document.getElementById('topic-match').innerHTML =
    t && view.mode !== 'topics'
      ? `<div class="match-intro"><a class="text-link" ${definition ? 'data-exact' : ''} href="#topic/${t.id}">${icon('book', 17)} Start here · ${h(t.title)} ${icon('arrow', 16)}</a>
    <p>${h(t.intro?.text || t.summary)}</p><small>${introLabel(t)}</small>
    <a href="#graph/${t.id}/questions" class="text-link">${icon('network', 15)} Question map</a></div>`
      : ''
  const rows = groupsHere[view.mode].filter(match)
  const offer = direct && (!view.field || view.field === direct.field) && !rows.includes(direct.question)
  if (offer) {
    document.getElementById('topic-match').innerHTML = `<div class="match-intro">
      <span>${h(direct.description)}</span>
      ${!direct.question && rows.length ? '' : `<p><a data-exact href="#${direct.route}">${h(direct.title)} ${icon('arrow', 16)}</a></p>`}
      ${direct.question || rows.length ? '' : `<p>${h(direct.topic.intro?.text || direct.topic.summary)}</p>`}
    </div>`
  }
  const order = new Map(Object.keys(t?.path?.questions || {}).map((key, i) => [key, i]))
  const weight = (row) => (definition ? (order.get(row.id) ?? order.size) : rank(row))
  rows.sort(
    (a, b) =>
      Number(b === t) - Number(a === t) ||
      (view.order === 'featured' ? weight(a) - weight(b) : 0) ||
      (a.title || a.text).localeCompare(b.title || b.text)
  )
  const label = tabs.find(([key]) => key === view.mode)[1].toLowerCase()
  document.getElementById('result-status').textContent = rows.length + ' ' + label
  const html = rows
    .map((item) =>
      view.mode === 'topics'
        ? topicRow(item)
        : view.mode === 'answers'
          ? answerRow(item)
          : item.findings.length
            ? answerRow(item)
            : gapRow(item)
    )
    .join('')
  const results = document.getElementById('results-list')
  if (html || offer) {
    results.innerHTML = html
    return
  }
  results.innerHTML = t
    ? `<p class="no-answers">No ${label} in this topic yet. <a class="text-link" href="#topic/${t.id}">Explore the topic</a></p>`
    : `<div class="empty-state"><h2>No matching ${label}</h2><p>Try a broader term or look in another field.</p><div class="actions">
 <button class="secondary" data-do="clear-library">Show all fields</button>${out(proposal, 'Propose a new area')}</div></div>`
}
export function bindLibrary(db, view, refresh) {
  const input = document.getElementById('library-query')
  const update = () => {
    filterLibrary(db, view, true)
    refresh()
  }
  input.oninput = update
  input.onkeydown = (e) => {
    if (e.isComposing) return
    if (e.key === 'Enter') {
      const first =
        document.querySelector('#topic-match [data-exact]') ||
        document.querySelector('#results-list h2 a') ||
        document.querySelector('#topic-match a')
      first?.click()
    }
    if (e.key === 'Escape' && !input.value) input.blur()
  }
  document.getElementById('sort-library').onchange = update
  document.getElementById('choose-field').onchange = (e) =>
    (location.hash = libraryURL(view, db.fields[e.target.value], view.mode))
  filterLibrary(db, view)
}
