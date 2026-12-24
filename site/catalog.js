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

export function topicMatch(topics, text) {
  const name = fold(text)
  if (!name) return
  const exact = topics.filter((t) => [t.id, t.title, ...t.aliases].some((s) => fold(s) === name))
  if (exact.length === 1) return exact[0]
}

// Recognize a request for the introduction only when the entire subject
// names a known topic. Preserve literal titles before removing any words.
export function lookupTopic(topics, text) {
  const id = text.trim().toLowerCase()
  const topic = topics.find((t) => t.id === id) || topicMatch(topics, text)
  if (topic) return topic
  const query = fold(text)
  const subject =
    /^(?:what is|what s|what are|define|meaning of) (.+)$/.exec(query)?.[1] ||
    /^what (?:does|do) (.+) mean$/.exec(query)?.[1]
  if (!subject) return
  const noun = subject.replace(/^(?:the|a|an) /, '')
  const named = topicMatch(topics, subject) || topicMatch(topics, noun)
  if (named) return named
  // A singular request can match one plural title. Do not pluralize IDs or abbreviations.
  const matches = topics.filter((t) => noun.length > 3 && fold(t.title) === noun + 's')
  if (matches.length === 1) return matches[0]
}

export function questionLookup(db, text) {
  const id = text.trim().toLowerCase()
  if (!/^[a-z][a-z0-9]*(?:-[a-z0-9]+)*\/[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/.test(id)) return
  const topic = db.topics[id.split('/')[0]]
  const question = db.questions[id] || db.proposals.find((q) => q.id === id)
  // A slash in a free-text name such as ACR/EULAR needn't identify a question.
  if (!topic && !question) return
  const task = question?.proposal && (question.tasks[0] || question.pending[0])
  return {
    id,
    task,
    topic,
    question,
    field: question?.field || topic.field,
    type: task ? 'Task' : question ? 'Question' : 'Topic',
    route: task ? 'task/' + task.number : question ? 'question/' + id : 'topic/' + topic.id,
    title: question?.text || topic.title,
    description: task
      ? 'Proposed question · Task #' + task.number
      : question
        ? topic.title
        : 'No question mapped to ' + id + '. Read the introduction.',
  }
}

// Field colors are chosen for contrast on paper. New fields inherit a safe color.
const palette = {
  mathematics: '#6353ab',
  physics: '#285ca0',
  biology: '#287743',
  philosophy: '#9b5d12',
  computing: '#006f8b',
  earth: '#147469',
  medicine: '#ad4059',
  history: '#a45323',
  society: '#486b8b',
  arts: '#934a86',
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

function mentions(row) {
  const links = /^(?:closes|fixes|resolves|refs)[ \t]+#([1-9]\d{0,8})\b/gim
  return [...(row.body || '').matchAll(links)].map((m) => Number(m[1]))
}

function screened(row) {
  const { login, type, id } = row.user || {}
  if (id !== 41898282 || login !== 'github-actions[bot]' || type !== 'Bot' || row.pull_request) return
  const body = (row.body || '').replaceAll('\r', '')
  const match = /^<!-- noosphere-proposal-v1 ([1-9]\d{0,8}) [a-f0-9]{64} -->\n\n/.exec(body)
  if (!match || !row.labels.some((x) => x.name === 'accepted')) return
  const receipt = 'Screened from #' + match[1] + ' by [automated review](' + repo + '/actions/runs/'
  if (
    body.startsWith(receipt, match[0].length) &&
    /^[1-9]\d*\)\.\n/.test(body.slice(match[0].length + receipt.length))
  )
    return Number(match[1])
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
    const color = Object.hasOwn(palette, f.id) ? palette[f.id] : '#38655b'
    fields[f.id] = { ...f, color, topics: [], questions: [], findings: [] }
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
  const connected = new Set()
  function connect(from, link) {
    const other = topics[link.topic]
    const key = [from.id, other.id].sort().join('/')
    if (connected.has(key)) return
    connected.add(key)
    from.related.push({ topic: other, reason: link.reason })
    other.related.push({ topic: from, reason: link.reason })
    db.links.push([from, other, link.reason])
  }
  for (const f of values(data.findings)) {
    const q = questions[f.question]
    const history = data.github.provenance[f.id] || { reviews: [] }
    const reviewed = history.reviews.find((x) => x.reviewers?.length > 0)
    const aiReviewed = history.reviews.find((x) => x.approved_by_ai && x.automation)
    const item = (findings[f.id] = {
      ...f,
      question: q,
      history,
      reviewed,
      aiReviewed,
      guide: data.guides?.[f.id],
    })
    item.references = [...f.sources, ...(item.guide?.sources || [])].map((source) => ({
      ...source,
      copy: data.reading_copies?.[source.url.split('#')[0]],
    }))
    // Retain each guide's original links on its own record, even after a challenge.
    item.connections = (item.guide?.connections || []).map((edge) =>
      neighbor({ ...edge, direct: !!edge.question })
    )
    if (!data.knowledge || data.knowledge[q.id]?.lead === item.id)
      for (const link of item.guide?.connections || []) connect(q.topic, link)
    q.findings.push(item)
    q.topic.findings.push(item)
    q.field.findings.push(item)
  }
  function neighbor(edge) {
    const basis = {
      editorial: 'Chosen for this connection',
      reciprocal: 'Its guide links back',
      first: 'First in reading order',
    }[edge.suggestion]
    return {
      topic: topics[edge.topic],
      question: questions[edge.question],
      reason: edge.reason,
      finding: edge.finding,
      label: edge.incoming
        ? 'Links here from'
        : edge.direct
          ? 'Linked question'
          : 'Suggested question' + (basis ? ' · ' + basis : ''),
    }
  }
  for (const topic of values(topics)) {
    topic.path = data.paths?.[topic.id]
    topic.intro = topic.path?.introduction
    for (const link of topic.links) connect(topic, link)
    for (const q of topic.questions) {
      const node = topic.path?.questions[q.id]
      q.parent = questions[node?.builds_on]
      q.branches = (node?.branches || []).map((id) => questions[id])
      q.neighbors = node?.related?.map(neighbor)
      const entry = data.knowledge?.[q.id]
      q.state =
        entry?.status || (q.findings.length === 1 ? 'answered' : q.findings.length ? 'multiple' : 'open')
      q.lead = entry ? findings[entry.lead] : q.findings[0]
      q.answer = entry ? entry.answer : q.lead?.claim
    }
    topic.roots = topic.path?.roots.map((id) => questions[id]) || topic.questions
    // The path is already in reading order. Keep the original record order intact.
    const sequence = topic.path
      ? Object.keys(topic.path.questions)
          .map((id) => questions[id])
          .filter(Boolean)
      : topic.questions
    sequence.forEach((q, i) => {
      q.step = i + 1
      q.previous = sequence[i - 1]
      q.next = sequence[i + 1]
    })
    topic.anchor = findings[topic.intro?.finding]
    topic.neighbors = (topic.path?.related || []).map(neighbor)
  }
  for (const item of [...values(fields), ...values(topics)]) {
    item.covered = item.questions.filter((q) => q.findings.length).length
    item.reviewed = item.findings.filter((f) => f.reviewed).length
  }
  db.setTasks = (rows) => {
    for (const item of [db, ...values(fields), ...values(topics), ...values(questions)]) {
      item.tasks = []
      item.pending = []
      item.proposals = []
    }
    // Only issue triage changes availability. A PR reference cannot claim work.
    const references = new Map(),
      related = new Map()
    for (const pr of rows.filter((i) => i.pull_request && i.state === 'open')) {
      if (!Number.isSafeInteger(pr.number) || pr.number < 1) continue
      for (const number of pr.mentions || mentions(pr)) {
        if (!pr.mentions) references.set(number, pr.number)
        if (!related.has(number)) related.set(number, new Set())
        related.get(number).add(pr.number)
      }
    }
    for (const issue of rows) {
      if (issue.pull_request) continue
      const labels = issue.labels.map((x) => x.name)
      const origin = issue.proposal
      const expansion = origin && labels.includes('expansion')
      if (
        issue.state !== 'open' ||
        issue.locked ||
        labels.some((label) =>
          ['hold', 'security', 'do not merge', 'do-not-merge'].includes(label.toLowerCase())
        ) ||
        !Number.isSafeInteger(issue.number) ||
        !(expansion || labels.includes('atlas-ready') || labels.includes('in-progress'))
      )
        continue
      const id = section(issue.body, 'Question ID').replace(/^\x60|\x60$/g, '')
      let q = questions[id]
      if (origin) {
        const field = fields[section(issue.body, 'Field ID')]
        const text = section(issue.body, 'Research question')
        const path = section(issue.body, 'Approved path')
        if (
          !Number.isSafeInteger(origin) ||
          !labels.includes('accepted') ||
          !field ||
          (field.id === 'medicine' && !labels.includes('specialist review')) ||
          !/^[a-z][a-z0-9-]{0,71}\/[a-z][a-z0-9-]{0,71}$/.test(id) ||
          !text.endsWith('?') ||
          text.length > 280 ||
          !!path !== !!expansion
        )
          continue
        if (expansion) {
          // Keep temporary questions out of the permanent index, graph and coverage.
          const key = id.split('/')[0]
          const parent = section(issue.body, 'Builds on')
          if (
            q ||
            (parent &&
              (id.endsWith('/definition') ||
                !questions[parent] ||
                questions[parent].topic.id !== key)) ||
            labels.includes('atlas-ready') ||
            path !== 'data/topics/' + key + '.json' ||
            db.proposals.some((other) => other.id === id || fold(other.text) === fold(text))
          )
            continue
          const topic = topics[key] || {
            id: key,
            field,
            title: key.replaceAll('-', ' '),
            aliases: [],
            findings: [],
            tasks: [],
            pending: [],
          }
          if (topic.field !== field) continue
          q = {
            id,
            text,
            field,
            topic,
            parent: questions[parent],
            proposal: origin,
            findings: [],
            tasks: [],
            pending: [],
          }
          db.proposals.push(q)
          field.proposals.push(q)
          // Surface the task beside its starting point without adding an
          // unpublished node to the reading path or changing coverage.
          if (topics[key]) {
            if (id.endsWith('/definition')) topic.proposals.unshift(q)
            else topic.proposals.push(q)
            q.parent?.proposals.push(q)
          }
        } else if (q?.field !== field || q.text !== text) continue
      }
      if (!q) continue
      const type = expansion
        ? 'expansion'
        : ['comparison', 'reproduction', 'source check'].find((x) => labels.includes(x)) || 'research'
      const estimate = /^([1-9][0-9]{0,3})[ \t]*(min(?:ute)?s?|h(?:ours?|rs?)?)$/i.exec(
        section(issue.body, 'Time budget')
      )
      const minutes = estimate && Number(estimate[1]) * (/^h/i.test(estimate[2]) ? 60 : 1)
      const reserved = labels.includes('in-progress') || issue.assignees?.length > 0
      const prior = section(issue.body, 'Finding ID').replace(/^\x60|\x60$/g, '')
      const task = {
        prior: findings[prior]?.question === q ? findings[prior] : null,
        reserved,
        pulls: [...(related.get(issue.number) || [])],
        pr: reserved ? references.get(issue.number) : null,
        q,
        field: q.field,
        topic: q.topic,
        type,
        minutes: minutes > 0 && minutes <= 1440 ? minutes : null,
        number: issue.number,
        starting: (data.starting || [])
          .filter((item) => item.task === issue.number)
          .map((item) => item.source),
        comments: issue.comments,
        title: origin ? q.text : issue.title,
        origin,
        body: section(issue.body, 'Assignment'),
        done: section(issue.body, 'Done when'),
        starter: labels.includes('good first issue'),
        specialist: labels.includes('specialist review') || q.field.id === 'medicine',
        url: repo + '/issues/' + issue.number,
      }
      // An issue number can be reused for an edited assignment. A new
      // comment or a linked PR alone does not change what was requested.
      task.assignmentKey = JSON.stringify([
        task.number,
        q.id,
        q.text,
        q.parent?.id,
        q.field.id,
        type,
        origin,
        task.prior?.id,
        task.title,
        task.body,
        task.done,
      ])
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
    for (const row of response) {
      if (row.user?.login === 'cmeyer90') rows.push(row)
      else if (paginate && row.pull_request) {
        // Outside PR text stays out of the queue.
        const { number, state, updated_at } = row
        const refs = mentions(row)
        if (refs.length) rows.push({ number, state, updated_at, pull_request: {}, mentions: refs })
      } else if (paginate) {
        const origin = screened(row)
        if (origin) rows.push({ ...row, proposal: origin })
      }
    }
    if (!paginate || response.length < 100) break
  }
  return rows
}
