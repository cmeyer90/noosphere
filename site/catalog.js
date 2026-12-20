// Domain objects are built once from public records. Issue availability is a separate overlay.
export const repo = 'https://github.com/cmeyer90/noosphere'
export const api = 'https://api.github.com/repos/cmeyer90/noosphere'
export const proposal = repo + '/issues/new?template=area.yml'
export const queue = repo + '/issues?q=is%3Aissue+is%3Aopen+label%3Aatlas-ready'
export const values = Object.values
export const escape = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (s) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[s]
  )
export const plural = (n, one, many = one + 's') => n + ' ' + (n === 1 ? one : many)
export const fold = (s) =>
  String(s)
    .normalize('NFKD')
    .toLocaleLowerCase()
    .replace(/[\p{M}]/gu, '')
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim()

// x and y are anchor fractions of the fit view. Tilt and spread shape the star fields.
export const anchors = {
  mathematics: ['#aa88ff', 0.287, 0.215, -0.35, 1.02],
  physics: ['#69a1ff', 0.536, 0.168, 0.12, 1.1],
  biology: ['#57e094', 0.776, 0.234, 0.53, 0.94],
  philosophy: ['#f3bb72', 0.137, 0.482, -0.7, 0.96],
  computing: ['#54d9f5', 0.393, 0.457, 0.36, 1.15],
  earth: ['#4adbc6', 0.644, 0.465, -0.3, 1.0],
  medicine: ['#ff7585', 0.863, 0.536, -0.25, 0.97],
  history: ['#ff9468', 0.26, 0.734, 0.44, 0.98],
  society: ['#edd17b', 0.505, 0.748, -0.37, 0.96],
  arts: ['#ec87df', 0.737, 0.765, -0.3, 1.02],
}

function section(body, name) {
  const lines = (body || '').replaceAll('\r', '').split('\n')
  const at = lines.indexOf('### ' + name)
  if (at < 0) return ''
  const result = []
  for (let i = at + 1; i < lines.length && !lines[i].startsWith('### '); i++) {
    if (lines[i].trim()) result.push(lines[i].trim())
  }
  return result.join(' ').slice(0, 1200)
}

export function catalog(data) {
  // Null prototypes keep arbitrary URL segments separate from JavaScript properties.
  const index = () => Object.create(null)
  const fields = index(),
    topics = index(),
    questions = index(),
    findings = index()
  const db = {
    fields,
    topics,
    questions,
    findings,
    github: data.github,
    tasks: [],
    activity: data.github.activity,
  }
  for (const f of values(data.fields)) {
    const layout = Object.hasOwn(anchors, f.id) ? anchors[f.id] : ['#b7a6f8', 0.5, 0.5, 0, 1]
    fields[f.id] = { ...f, layout, color: layout[0], topics: [], questions: [], findings: [] }
  }
  for (const t of values(data.topics)) {
    const field = fields[t.field]
    const topic = (topics[t.id] = { ...t, field, questions: [], findings: [], related: [] })
    field.topics.push(topic)
    for (const q of t.questions) {
      const item = (questions[q.id] = { ...q, topic, field, findings: [] })
      topic.questions.push(item)
      field.questions.push(item)
    }
  }
  db.links = []
  for (const t of values(topics)) {
    for (const link of t.links) {
      const other = topics[link.topic]
      t.related.push({ topic: other, reason: link.reason })
      other.related.push({ topic: t, reason: link.reason })
      db.links.push([t, other])
    }
  }
  for (const f of values(data.findings)) {
    const q = questions[f.question]
    const history = data.github.provenance[f.id] || { reviews: [] }
    const reviewed = history.reviews.find((x) => x.reviewers?.length > 0)
    const item = (findings[f.id] = { ...f, question: q, history, reviewed })
    q.findings.push(item)
    q.topic.findings.push(item)
    q.field.findings.push(item)
  }
  for (const item of [...values(fields), ...values(topics)]) {
    item.covered = item.questions.filter((q) => q.findings.length).length
    item.reviewed = item.findings.filter((f) => f.reviewed).length
  }
  db.setTasks = (rows) => {
    for (const item of [db, ...values(fields), ...values(topics), ...values(questions)]) {
      item.tasks = []
      item.pending = []
    }
    // Only issue triage changes availability. A PR reference cannot claim work.
    const references = new Map()
    for (const pr of rows.filter((i) => i.pull_request && i.state === 'open')) {
      for (const match of (pr.body || '').matchAll(/^(?:closes|fixes|resolves|refs) +#(\d+)\b/gim)) {
        if (Number.isSafeInteger(pr.number)) references.set(Number(match[1]), pr.number)
      }
    }
    for (const issue of rows) {
      const labels = issue.labels.map((x) => x.name)
      if (
        issue.state !== 'open' ||
        issue.pull_request ||
        issue.locked ||
        !(labels.includes('atlas-ready') || labels.includes('in-progress'))
      )
        continue
      const id = section(issue.body, 'Question ID').replace(/^\x60|\x60$/g, '')
      const q = questions[id]
      if (!q || !Number.isSafeInteger(issue.number)) continue
      const type =
        ['comparison', 'reproduction', 'source check'].find((x) => labels.includes(x)) || 'research'
      const minutes = Number.parseInt(section(issue.body, 'Time budget'), 10)
      const reserved = labels.includes('in-progress') || issue.assignees?.length > 0
      const task = {
        reserved,
        pr: reserved ? references.get(issue.number) : null,
        q,
        field: q.field,
        topic: q.topic,
        type,
        minutes: minutes > 0 && minutes < 1440 ? minutes : null,
        number: issue.number,
        comments: issue.comments,
        title: issue.title,
        body: section(issue.body, 'Assignment'),
        done: section(issue.body, 'Done when'),
        starter: labels.includes('good first issue'),
        specialist: labels.includes('specialist review') || q.field.id === 'medicine',
        url: repo + '/issues/' + issue.number,
      }
      for (const group of [db, q, q.topic, q.field]) group[reserved ? 'pending' : 'tasks'].push(task)
    }
    db.tasks.sort((a, b) => a.number - b.number)
  }
  db.setTasks(data.github.tasks)
  return db
}

export async function githubRows(endpoint, paginate = false) {
  const rows = []
  for (let page = 1; page <= 10; page++) {
    const res = await fetch(api + '/' + endpoint + '&page=' + page, {
      credentials: 'omit',
      signal: AbortSignal.timeout(8500),
    })
    if (!res.ok) throw Error('GitHub is temporarily unavailable')
    const response = await res.json()
    // Only the maintainer controls text shown in the feed. Outside proposals
    // and reviews stay on GitHub until incorporated into published records.
    rows.push(...response.filter((row) => row.user?.login === 'cmeyer90'))
    if (!paginate || response.length < 100) break
  }
  return rows
}
