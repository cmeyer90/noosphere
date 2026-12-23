import { icon } from './icons.js'
import { values, repo, proposal, escape as h, plural } from './catalog.js'
import {
  fieldIcon,
  earlierQuestions,
  out,
  sourcePath,
  sourceCard,
  readingLeads,
  contribute,
  pendingBlock,
  taskBlock,
  reviewAction,
  reviewCounts,
  issueForm,
  relatedItem,
  taskDetail,
} from './views.js'
import {
  pathTag,
  answerRow,
  gapRow,
  resultText,
  reviewLabel,
  fieldName,
  picture,
  questionStatus,
  introLabel,
  proposed,
} from './library.js'

const jump = (id, text, cls = 'text-link') => `<button class="${cls}" data-jump="${id}">${text}</button>`
const share = `<button class="quiet" data-do="share">${icon('link', 16)} Copy link</button>`
const back = (url, text) => `<a class="quiet back" href="${h(url)}">${icon('back', 16)} ${h(text)}</a>`
const readerHead = (from, label, q) =>
  `<div class="reader-bar">${back(from, label)}${sequence(q)}${share}</div>`
function sequence(q) {
  if (!q?.step || q.topic.questions.length < 2) return ''
  const step = (item, text, forward) => {
    const label = item ? text : forward ? 'All questions' : 'Introduction'
    const url = item ? '#question/' + item.id : '#topic/' + q.topic.id
    const name = h(item?.text || q.topic.title)
    return `<a href="${url}" title="${name}" aria-label="${label} · ${name}">
      ${forward ? label + icon('right', 15) : icon('back', 15) + label}</a>`
  }
  return `<nav class="reader-order" aria-label="Reading order">
    ${step(q.previous, 'Previous', false)}
    <span>Question ${q.step} of ${q.topic.questions.length}</span>
    ${step(q.next, 'Next', true)}
  </nav>`
}
const section = (title, content, id = '') =>
  `<section class="reader-block" ${id ? 'id="' + id + '"' : ''}><h2>${h(title)}</h2>${content}</section>`
const pending = (q) => q.tasks.map(taskBlock).join('') + q.pending.map(pendingBlock).join('')
const trail = (q) =>
  `<div class="topic-meta">${pathTag(q.topic)}<a href="#graph/${q.topic.id}/questions/${q.id.split('/')[1]}">${icon('network', 16)}Question map</a></div>`
function connected(t, record) {
  const original = record?.connections.length
  const links = original ? record.connections : t.related
  if (!links.length) return ''
  return section(
    original ? 'Connections in this guide' : 'How this connects',
    `<div class="relations">${links.map((link) => (link.question ? problem(link) : relatedItem(link))).join('')}</div>
   <a href="#graph/${t.id}" class="text-link">${icon('graph', 17)} View the current topic graph</a>`,
    'connections'
  )
}
function citationLink(f, number) {
  return '#finding/' + f.id + '/sources/' + number
}

export function citation(f, number) {
  const s = f.references[number - 1]
  const guide = number > f.sources.length
  const history = (guide && f.history.guide) || f.history
  const group = guide ? 'guides' : 'findings'
  const parts = [s.author + ' · ' + s.title, s.locator, s.url]
  if (!history.local) {
    const url = new URL(location.href)
    url.search = ''
    url.hash = citationLink(f, number)
    parts.push('', guide ? 'Noosphere reader guide' : 'Noosphere finding', url.href)
    if (/^[a-f0-9]{40}$/.test(history.sha))
      parts.push(sourcePath('data/' + group + '/' + f.id + '.json', history.sha))
  }
  return parts.join('\n')
}

function sourceRow(f, s, i) {
  const number = i + 1
  const guide = number > f.sources.length
  const local = ((guide && f.history.guide) || f.history).local
  const link = local
    ? ''
    : `<a class="text-link" href="${citationLink(f, number)}" aria-label="Source link ${number}">${icon('link', 15)} Source link</a>`
  return `<li id="source-${f.id}-${number}">
    <span>${number}</span>${sourceCard(s)}
    <div class="citation-actions">
      <span>${guide ? 'Reader guide' : 'Finding'}${local ? ' · Local' : ''}</span>
      <button class="text-link" data-cite="${number}" aria-label="Copy citation for source ${number}">${icon('copy', 15)} Copy citation</button>
      ${link}
      ${s.copy ? out(s.copy, 'Read the public copy', 'text-link reading-copy') : ''}
    </div>
  </li>`
}

function sources(f) {
  const refs = f.references
  return section(
    plural(refs.length, 'source'),
    `<ol class="reader-sources">${refs.map((s, i) => sourceRow(f, s, i)).join('')}</ol>`,
    'sources-' + f.id
  )
}
function publication(f) {
  const guide = f.history.guide
  const labels = []
  const guideUnconfirmed =
    guide &&
    !guide.local &&
    !guide.review_lookup &&
    !guide.reviews.some((r) => r.reviewers?.length || (r.approved_by_ai && r.automation))
  if (f.history.local) labels.push('Local finding')
  else if (f.history.review_lookup) labels.push('This copy has incomplete review information')
  else if (!f.reviewed && !f.aiReviewed)
    labels.push(
      'No independent approval recorded for this finding' + (guideUnconfirmed ? ' or its guide' : '')
    )
  if (guide?.local) labels.push('Local reader guide')
  else if (guide?.review_lookup && !f.history.review_lookup)
    labels.push('Guide review history unavailable')
  else if (guideUnconfirmed && (f.reviewed || f.aiReviewed || f.history.local))
    labels.push('No independent approval recorded for the guide revision')
  return `<div class="publication">
    ${labels.length ? `<span>${labels.join(' · ')}</span>` : ''}
    ${jump('record-' + f.id, icon('document', 15) + ' Method and review')}
  </div>`
}

function record(f) {
  const verification =
    issueForm(f.question.id) +
    '&finding=' +
    f.id +
    '&assignment=' +
    encodeURIComponent(
      'Recheck the evidence for ' +
        f.id +
        '. Describe what the cited source supports and which points remain uncertain.'
    )
  const dispute =
    repo +
    '/issues/new?template=correction.yml&finding=' +
    f.id +
    '&question=' +
    encodeURIComponent(f.question.id)
  const run = f.history.reviews.find((item) => item.automation)?.automation
  const incomplete = 'Automated review history incomplete in this copy.'
  const byReviewer = f.reviewed
    ? out(repo + '/pull/' + f.reviewed.pr, 'Reviewed in PR #' + f.reviewed.pr)
    : ''
  function receipt() {
    if (f.history.local) return 'Local copy. Previous approvals do not cover this change.'
    if (f.history.review_lookup === 'partial') return incomplete + ' ' + byReviewer
    if (f.history.review_lookup)
      return 'This copy lacks a complete review history. Check the original record on GitHub.'
    if (byReviewer) return byReviewer
    if (f.aiReviewed) return 'No human approval recorded.'
    return f.issue
      ? 'No confirmed approval on this revision.'
      : 'Part of the initial collection. No independent approval recorded.'
  }
  const bot = f.aiReviewed
    ? out(repo + '/pull/' + f.aiReviewed.pr, 'AI approved in PR #' + f.aiReviewed.pr)
    : ''
  const guide = f.history.guide
  const file = (path, label, entry) =>
    entry.local
      ? path === 'findings'
        ? 'Local finding'
        : 'Local reader guide'
      : out(sourcePath('data/' + path + '/' + f.id + '.json', entry.sha), label)
  const guideReview = guide?.reviews
    .filter((r) => r.reviewers?.length || (r.approved_by_ai && r.automation))
    .map((r) => {
      const by =
        r.approved_by_ai && r.automation
          ? r.reviewers?.length
            ? 'AI and a human reviewer'
            : 'AI'
          : 'A human reviewer'
      return out(repo + '/pull/' + r.pr, by + ' approved in PR #' + r.pr)
    })
    .join(' · ')
  const guideLink = guide?.local
    ? 'Local reader guide. Prior approval does not cover these changes.'
    : guide?.review_lookup === 'partial'
      ? incomplete + ' ' + guideReview
      : guide?.review_lookup
        ? 'Guide review history unavailable in this copy.'
        : guideReview || 'No independent approval recorded for this guide revision.'
  return `<details class="record" id="record-${f.id}">
  <summary>${icon('document', 18)}Research record<span>${h(f.kind)}</span>${icon('down', 17)}</summary>
  <dl><dt>Finding</dt><dd class="claim">${h(f.claim)}</dd>
  <dt>Method</dt><dd>${h(f.method)}</dd><dt>Review</dt><dd>${bot} ${receipt()}</dd>
  ${run ? `<dt>Automated checks</dt><dd>${out(run, 'Read the AI and integrity review')} for this finding.</dd>` : ''}
  ${guide && f.guide ? `<dt>Guide revision</dt><dd>${guideLink}</dd>` : ''}
  <dt>Permanent ID</dt><dd><code>${h(f.id)}</code></dd></dl>
  <div class="more-links">
  ${file('findings', 'Original finding', f.history)}
  ${f.guide ? file('guides', 'Reader guide', guide || f.history) : ''}
  ${f.issue ? out(repo + '/issues/' + f.issue, 'Task #' + f.issue) : ''}
  ${f.history.sha ? out(repo + '/commit/' + f.history.sha, f.history.review_lookup === 'shallow' ? 'Snapshot commit' : 'Publication commit') : ''}</div></details>
  <div class="more-links recheck">${out(verification, 'Recheck this finding')}${out(dispute, 'Challenge finding')}</div>`
}
function calculation(c) {
  if (!c) return ''
  const summary =
    c.operation === 'unicode-normalization'
      ? `Checked input ${c.input} · NFC ${c.result.NFC} · NFD ${c.result.NFD}`
      : `Verified sum · ${c.start} through ${c.end} = ${c.result.toLocaleString('en-US')}`
  return `<div class="calc">${icon('check', 17)}${h(summary)}</div>`
}
function explanation(f) {
  const g = f.guide
  return `<div class="explanation" id="explanation-${f.id}">
 ${f.id === 'gw150914-detection' ? '<div data-signal class="signal-box" id="signal"></div>' : ''}
 ${g?.sections?.map((s) => section(s.heading, `<p>${h(s.text)} ${s.cite.map((n) => jump('source-' + f.id + '-' + n, '[' + n + ']', 'citation')).join(' ')}</p>`)).join('') || ''}
 ${section('How we know', `<p>${h(g?.evidence || f.method)}</p>${calculation(f.check)}`, 'evidence-' + f.id)}
 ${section('What this leaves open', `<p>${h(f.limits)}</p>${f.follow_up ? `<p>${h(f.follow_up)}</p>` : ''}`)}
 ${sources(f)}${record(f)}</div>`
}
const terms = (g) =>
  g?.terms?.length
    ? `<section class="glossary" id="terms"><h2>Key terms</h2><dl>${g.terms.map((t) => `<dt>${h(t.term)}</dt><dd>${h(t.meaning)}</dd>`).join('')}</dl></section>`
    : ''
function notes(f) {
  const g = f.guide
  if (!g) return ''
  return (
    section(
      f.id === 'gw150914-detection' ? 'What is GW150914?' : 'Background',
      `<p>${h(g.background)}</p>`,
      'background-' + f.id
    ) + section('Why it matters', `<p>${h(g.why)}</p>`, 'why-' + f.id)
  )
}
function otherFindings(q, lead) {
  const other = q.findings.filter((f) => f !== lead)
  if (!other.length) return ''
  return section(
    lead ? 'Other findings' : 'Compare the findings',
    other
      .map(
        (f) =>
          `<div class="response"><a href="#finding/${f.id}">${h(f.kind)} · ${h(f.id)} ${icon('arrow', 16)}</a><p>${h(f.guide?.answer || f.claim)}</p>${f.responds_to ? `<a href="#finding/${f.responds_to}">Reply to ${h(f.responds_to)}</a>` : ''}</div>`
      )
      .join(''),
    'other-results'
  )
}
function areaForm(t, parent) {
  const fields = new URLSearchParams({ name: t.title, field: t.field.id })
  if (parent) fields.set('parent', parent.id)
  return proposal + '&' + fields
}

function openLead(q, leads, definition) {
  const overlap = q.tasks.find((item) => item.pulls.length)
  let next = leads ? '' : 'A useful first step is to identify a source someone else can check.'
  if (overlap) {
    next = `A pull request mentions <a href="#task/${overlap.number}">task #${overlap.number}</a>. Check what it covers before starting another investigation.`
  } else if (q.pending.length) {
    next = 'Someone is working on it. You can follow their progress below.'
  } else if (q.tasks.length) {
    const task = q.tasks[0]
    const time = task.minutes ? ` (about ${task.minutes} minutes)` : ''
    next = `Read <a href="#task/${task.number}">task #${task.number}</a>${time} and check for recent work before starting.`
  }
  const status = 'This question is open.' + (next ? ' ' + next : '')
  if (definition) {
    const { text, source } = q.topic.intro
    return `<span class="intro-credit">${introLabel(q.topic)}${source ? ' · ' + out(source.url, h(source.author)) : ''}</span>
      ${h(text)}<span class="open-detail">${status}${leads ? ' No finding has been published yet.' : ''}</span>`
  }
  return status
}

function openWork(q) {
  const stamp = '<div id="queue-status"></div>'
  if (q.tasks.length || q.pending.length)
    return section(
      q.pending.length ? 'Research in progress' : 'Research tasks',
      stamp + pending(q),
      'research'
    )
  if (q.findings.length) return ''
  return section(
    'Help answer this question',
    `${stamp}<p><strong>${h(q.field.title)} evidence standard</strong> · ${h(q.field.standard)}</p>
    <p>Check for existing work. If no task covers this question, suggest a focused investigation with a public source and a check another person could repeat.</p>
    <div class="actions">${out(issueForm(q.id), 'Propose a task', 'secondary')}${contribute('Get agent prompt')}</div>`,
    'research'
  )
}
function expandable(label, content) {
  return `<details class="expand-branch"><summary>${label}</summary>${content}</details>`
}
function moreQuestions(q) {
  const t = q.topic
  const peers = q.parent ? q.parent.branches : t.roots
  const row = (o, label) =>
    `<a class="next-question" href="#question/${o.id}"><span><small>${q.next === o ? 'Next · ' : ''}${label} · ${questionStatus(o)}</small>${h(o.text)}</span>${icon('arrow', 17)}</a>`
  const group = (items, label) => {
    const rows = items.map((o) => row(o, label))
    if (rows.length <= 4) return rows.join('')
    const more = label === 'Go deeper' ? 'more follow-ups' : 'more branches'
    return rows.slice(0, 3).join('') + expandable(`${rows.length - 3} ${more}`, rows.slice(3).join(''))
  }
  const crossing = q.next && q.next.parent !== q && q.next.parent !== q.parent
  const html =
    group(q.branches, 'Go deeper') +
    (crossing ? row(q.next, 'Continue with another branch') : '') +
    group(
      peers.filter((o) => o !== q),
      'Another branch'
    ) +
    (q.parent ? row(q.parent, 'Builds on') : '')
  return html ? section('More on ' + t.title, html, 'related-questions') : ''
}

function context(q) {
  const intro = q.topic.intro
  if (!intro || (q.id.endsWith('/definition') && q.findings.length)) return ''
  return `<details class="primer context" ${!q.findings.length ? 'open' : ''}><summary>Introduction to ${h(q.topic.title)} ${icon('down', 17)}</summary>
    ${!q.findings.length ? `<small>${introLabel(q.topic)} · Background for this question</small>` : ''}
    <p>${h(intro.text)}</p>
    <a class="text-link" href="#topic/${q.topic.id}">Read the introduction ${icon('arrow', 15)}</a>
    ${q.parent ? `<a class="next-question" href="#question/${q.parent.id}"><span><small>This question builds on</small>${h(q.parent.text)}</span>${icon('arrow', 17)}</a>` : ''}</details>`
}
function rail(q, f, leads, work, links) {
  const t = q.topic
  return `<aside class="reader-aside" aria-label="Article navigation">
  <nav class="contents"><h2>In this article</h2>${jump('article-top', q.answer ? 'Answer' : 'Question')}
  ${f?.guide ? jump('background-' + f.id, 'Background') + jump('why-' + f.id, 'Why it matters') : ''}
  ${f?.id === 'gw150914-detection' ? jump('signal', 'Compare the signals') : ''}
  ${f ? jump('evidence-' + f.id, 'Evidence and limits') + jump('sources-' + f.id, plural(f.references.length, 'source')) : ''}
  ${leads ? jump('reading-leads', 'Where to look') : ''}
  ${work ? jump('research', work) : ''}
  ${t.questions.length > 1 ? jump('related-questions', 'Related questions') : ''}
  ${links ? jump('connections', 'Connections') : ''}</nav>
  ${picture(t.id, true)}${terms(f?.guide)}
 </aside>`
}

export function questionPage(view) {
  const q = view.question,
    t = q.topic,
    f = view.record || q.lead
  const conflict = q.state === 'contested'
  const unanswered = !q.findings.length
  const leads = unanswered && !q.tasks.length && !q.pending.length ? readingLeads(q) : ''
  const definition =
    unanswered && q.id.endsWith('/definition') && ['guide', 'lead'].includes(t.intro?.kind)
  const work =
    q.pending.length || q.tasks.length ? 'Research tasks' : unanswered ? 'Help answer' : ''
  const links = f && f !== q.lead ? connected(t, f) : neighbors(t, q)
  return `<div class="reader" style="--accent:${q.field.color}">
   ${readerHead(view.from || '#library', view.fromText || 'Back to library', q)}
   <div class="reader-layout">
   <article class="prose" id="article-top">
   ${trail(q)}
   <h1>${h(q.text)}</h1>
   ${conflict ? `<div class="response-warning">${icon('info', 17)} The evidence is contested or a recheck failed. ${jump('other-results', 'Compare findings')}</div>` : ''}
   ${q.lead?.kind === 'correction' ? `<div class="response-warning">${icon('info', 17)} ${f === q.lead ? 'A follow-up check supported this correction.' : `A correction is now the current answer. <a href="#question/${q.id}">Read the correction</a>`} ${jump('other-results', 'Compare findings')}</div>` : ''}
   ${view.record ? `<div class="record-kicker">${h(view.record.kind)} · ${h(view.record.id)}</div>` : ''}
   <p class="lede">${f ? h(f.guide?.answer || f.claim) : q.findings.length ? resultText(q) : openLead(q, leads, definition)}</p>
   <div class="answer-meta">
   ${leads ? jump('reading-leads', icon('book', 16) + 'Where to look', 'open-jump') : ''}
   ${unanswered ? jump('research', icon('down', 16) + work, 'open-jump') : ''}
   ${f ? jump('sources-' + f.id, icon('book', 16) + plural(f.references.length, 'source'), 'source-count') : ''}${unanswered || (f && q.lead && f !== q.lead) ? '' : reviewLabel(q)}
    ${f?.guide?.terms?.length ? jump('terms', 'Key terms', 'text-link term-jump') : ''}
   ${f?.responds_to ? `<a href="#finding/${f.responds_to}">Reply to ${h(f.responds_to)}</a>` : ''}
   ${f ? publication(f) : ''}
   </div>
   ${q.field.id === 'medicine' ? '<p class="notice clinical"><strong>Medical research only.</strong> AI checks can miss errors and do not establish clinical approval. This page cannot determine anyone’s diagnosis, treatment or eligibility for a study.</p>' : ''}
   ${definition ? '' : context(q)}
   ${earlierQuestions(q)}
   ${f ? notes(f) + explanation(f) : ''}
   ${otherFindings(q, f)}
   ${leads}
   ${openWork(q)}
   ${moreQuestions(q)}
   ${proposed(q)}
   ${out(areaForm(t, q), 'Propose a follow-up question')}
   ${links}
   <div class="article-footer">${back('#topic/' + t.id, t.title)}
   ${q.pending.length && !q.tasks.length ? reviewAction(q.pending[0]) : q.findings.length || q.tasks.length ? contribute(q.tasks.length ? 'Get agent prompt' : 'Contribute') : ''}</div>
  </article>${rail(q, f, leads, work, links)}</div>
 </div>`
}
function opening(t) {
  const intro = t.intro
  const source = intro?.source
  const credit = source
    ? out(source.url, icon('book', 15) + h(source.author))
    : t.anchor
      ? `<a class="text-link" href="#finding/${t.anchor.id}/sources">${icon('book', 15)} ${intro.kind === 'answer' ? 'Check the evidence' : 'Background and sources'}</a>`
      : ''
  const guide = t.anchor?.guide
  const sections = guide?.sections?.length
    ? guide.sections
    : guide
      ? [
          { heading: 'Background', text: guide.background },
          { heading: 'Why it matters', text: guide.why },
        ]
      : []
  const primer = sections
    .map(
      (s) =>
        `<details class="primer"><summary>${h(s.heading)} ${icon('down', 17)}</summary>
      <p>${h(s.text)}</p>
      ${
        s.cite
          ? s.cite
              .map(
                (n) =>
                  `<a class="text-link cite-source" href="#finding/${t.anchor.id}/sources/${n}">${icon('book', 15)} Source ${n} · ${h(t.anchor.references[n - 1].author)}</a>`
              )
              .join('')
          : `<a class="text-link" href="#finding/${t.anchor.id}">Read the guide ${icon('arrow', 15)}</a>`
      }</details>`
    )
    .join('')
  return `<p class="topic-summary">${h(intro?.text || t.summary)}</p>
    <div class="answer-meta origin"><span>${introLabel(t)}</span>${credit}
    ${guide?.terms?.length ? jump('terms', 'Key terms', 'text-link term-jump') : ''}</div>
    ${t.field.id === 'medicine' ? '<p class="medical-scope">For reading research. These studies cannot determine a personal diagnosis or treatment.</p>' : ''}
    ${primer}`
}

function branchList(items, level = 1) {
  if (!items.length) return ''
  const large = items[0].topic.questions.length > 8
  const list = (group) => `<ol class="branches ${level > 3 ? 'compact' : ''}" role="list">
   ${group
     .map(
       (q) => `<li class="branch ${q.answer ? 'has-answer' : ''}">
    ${q.findings.length ? answerRow(q, { art: false, trail: false, excerpt: !(q.topic.intro?.kind === 'answer' && q.lead === q.topic.anchor) }) : gapRow(q, false)}
    ${branchList(q.branches, level + 1)}
   </li>`
     )
     .join('')}</ol>`
  // Show a small tree in full. In larger trees, reveal siblings and deeper
  // branches separately, without making readers open every step in a chain.
  if (!large || level > 3) return list(items)
  if (level === 3) {
    const count = (q) => 1 + q.branches.reduce((sum, child) => sum + count(child), 0)
    const total = items.reduce((sum, q) => sum + count(q), 0)
    return expandable(plural(total, 'follow-up question'), list(items))
  }
  if (items.length <= 4) return list(items)
  return list(items.slice(0, 3)) + expandable(`${items.length - 3} more questions`, list(items.slice(3)))
}

function problem(edge, current) {
  const { question, label, finding } = edge
  const origin = finding && finding !== current ? `<a href="#finding/${finding}">View guide</a>` : ''
  return `<div class="neighbor">${relatedItem(edge)}
      <div class="connection-meta">${label} ${origin}</div>
      <a class="text-link" href="#question/${question.id}">${h(question.text)} ${icon('arrow', 15)}</a></div>`
}
function neighbors(t, q) {
  const links = q?.neighbors || t.neighbors
  if (!links.length) return connected(t)
  const graph = q ? `#graph/${q.id.replace('/', '/questions/')}` : '#graph/' + t.id
  return section(
    'Related problems',
    links.map((edge) => problem(edge, q?.lead?.id)).join('') +
      `<a href="${graph}" class="text-link">${icon('graph', 17)} See these connections on the graph</a>`,
    'connections'
  )
}

function missingQuestion(lookup) {
  if (!lookup) return ''
  const task = lookup.task
  const link = task
    ? `<a class="text-link" href="#task/${task.number}">View proposal #${task.number} · ${h(lookup.title)} ${icon('arrow', 16)}</a>`
    : `<a class="text-link" href="#topic/${lookup.topic.id}">Open topic ${icon('arrow', 16)}</a>`
  return `<div class="match-intro" role="status">
    <span>The published map has no question with the ID ${h(lookup.id)}.</span> ${link}
  </div>`
}

export function topicPage(view) {
  const t = view.topic
  const guide = t.anchor?.guide
  const sidebar = picture(t.id, true) + terms(guide)
  return `<div class="reader topic ${sidebar ? '' : 'narrow-topic'}" style="--accent:${t.field.color}">
  ${readerHead(view.from || '#field/' + t.field.id, view.fromText || 'Back to ' + t.field.title)}
  <div class="${sidebar ? 'reader-layout' : ''}">
  <article class="prose">
  <div class="topic-meta">${fieldName(t.field)}
  <a href="#graph/${t.id}/questions">${icon('network', 16)} Question map</a></div>
  <h1>${h(t.title)}</h1>
  ${missingQuestion(view.unmapped)}
  ${opening(t)}
  <section class="question-tree"><h2>Explore the questions</h2>
    ${branchList(t.roots)}</section>
  ${proposed(t)}
  <div class="actions">${contribute('Contribute to this topic', 'secondary')}${out(areaForm(t), 'Add a question')}
  <a href="./topics/${t.id}.json" class="text-link" download="${t.id}.json">${icon('code', 16)} Download topic (JSON)</a>
  <a href="./topics/${t.id}/" class="text-link">${icon('book', 16)} Read as one page</a></div>
  ${neighbors(t)}
  ${out(sourcePath('data/topics/' + t.id + '.json'), 'Topic record on GitHub')}</article>
  ${sidebar ? `<aside class="reader-aside" aria-label="Topic reference">${sidebar}</aside>` : ''}
  </div></div>`
}
export function taskPage(task) {
  return `<article class="content task-detail" style="--accent:${task.field.color}">
  ${readerHead('#tasks', 'Open tasks')}
  <div id="queue-status"></div>
  ${taskDetail(task)}
  <div class="actions">${task.reserved ? reviewAction(task) : contribute('Get agent prompt')}</div>
 </article>`
}
export function coveragePage(db) {
  const qs = values(db.questions),
    n = qs.filter((q) => q.answer).length
  const total = values(db.findings)
  return `<div class="content coverage-page">
 ${readerHead('#library', 'Library')}<h1>Library coverage</h1>
 <p class="lede">${n} of ${qs.length} questions have a sourced answer. ${qs.length - n} remain open.</p>
 <p>Each bar shows the share of this library’s listed questions with a single answer. The total size of a field is unknown. A correction, a disagreement or a search without a conclusive result stays open.</p>
 <div class="coverage-table">${values(db.fields)
   .sort((a, b) => a.title.localeCompare(b.title))
   .map((f) => {
     const count = f.questions.filter((q) => q.answer).length
     const pct = Math.round((count * 100) / f.questions.length)
     return `<a href="#field/${f.id}" style="--accent:${f.color}"><span>${fieldIcon(f)}${h(f.title)}</span><span class="track"><span style="width:${pct}%"></span></span><span>${count} of ${f.questions.length}</span><b>${pct}%</b>${icon('right', 16)}</a>`
   })
   .join('')}</div>
 <h2>Who reviewed the evidence?</h2>${reviewCounts(total)}
 <div class="actions"><a href="#library/open" class="primary">Explore open questions</a>${out(sourcePath('docs/review.md'), 'Review policy')}</div>
 </div>`
}
