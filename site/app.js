import { catalog, repo, githubRows, escape as h, questionLookup } from './catalog.js'
import { loadIcons } from './icons.js'
import { libraryPage, libraryState, bindLibrary, filterLibrary } from './library.js'
import { topicPage, questionPage, coveragePage, taskPage, citation } from './reader.js'
import { tasksPage, filterTasks, activityPage, aboutPage, out, status } from './views.js'
import {
  menu,
  howItWorks,
  coverage,
  contributeDialog,
  refreshDialog,
  search,
  dismiss,
  copy,
  copyCitation,
  toast,
} from './dialogs.js'
import { mountSignals } from './signal.js'
import { mountTriangle } from './triangles.js'

const el = (id) => document.getElementById(id)
const page = el('page'),
  modal = el('dialog')
const $ = (selector) => document.querySelector(selector)
const route = () => location.hash.slice(1) || 'library'
let db,
  view,
  graph,
  activityRequest,
  lastSync = 0,
  lastURL = '',
  navigating = false

function readView() {
  const [path, query = ''] = route().split('?'),
    params = new URLSearchParams(query)
  const [type, id, suffix, sub] = path.split('/')
  if (['library', 'list', 'home'].includes(type) || (type === 'field' && db.fields[id]))
    return libraryState(db, path, params)
  if (type === 'coverage') return { base: 'library', path, coverage: true, title: 'Library coverage' }
  const map = type === 'map' || type === 'graph'
  const key = type === 'question' ? suffix : map && suffix === 'questions' ? sub : null
  const target = id && key && questionLookup(db, id + '/' + key)
  // A proposal may be available before the question enters the published tree.
  // Keep the original URL so that it resolves normally after publication.
  const unmapped = target && !db.questions[target.id] ? target : null
  if (map && !unmapped) {
    const topic = target?.topic || db.topics[id]
    const pathView = topic && suffix === 'questions'
    return {
      base: 'graph',
      path,
      title: pathView ? 'Question map · ' + topic.title : 'Topic graph',
      branch: pathView ? target?.id.split('/')[1] || '' : null,
      topic,
      question: target?.question,
      field: topic?.field,
      lookup: id && key && !target ? id + '/' + key : null,
    }
  }
  if (type === 'tasks')
    return { base: 'tasks', path, filter: db.fields[id]?.id || '', title: 'Open tasks' }
  if (type === 'activity')
    return {
      base: type,
      path,
      filter: ['pulls', 'commits', 'issues'].includes(id) ? id : 'all',
      title: 'Activity',
    }
  if (type === 'about') return { base: type, path, title: 'About Noosphere' }
  let question, topic, record, task
  if (unmapped) {
    if (unmapped.topic) topic = unmapped.topic
    else task = unmapped.task
  } else if (type === 'question') question = target?.question
  if (type === 'finding') {
    record = db.findings[id]
    question = record?.question
  }
  if (type === 'topic') topic = db.topics[id]
  if (type === 'task') task = [...db.tasks, ...db.pending].find((t) => String(t.number) === id)
  if (task) question = task.q
  if (question) topic = question.topic
  if (topic) {
    const origin = history.state?.origin
    const from = origin?.startsWith('#') && origin !== location.hash ? origin : undefined
    const fromText = from?.startsWith('#graph')
      ? 'Back to graph'
      : from?.startsWith('#topic/')
        ? 'Back to topic'
        : from?.startsWith('#task/')
          ? 'Back to task'
          : from
            ? 'Back to library'
            : undefined
    return {
      base: task ? 'tasks' : 'library',
      path,
      question,
      unmapped,
      record,
      task,
      topic,
      field: topic.field,
      title: task?.title || question?.text || (unmapped ? 'Unmapped question · ' : '') + topic.title,
      sources: sub === 'sources' || (type === 'finding' && suffix === 'sources'),
      citation: type === 'finding' && suffix === 'sources' && /^[1-6]$/.test(sub) ? Number(sub) : null,
      from,
      fromText,
    }
  }
  return {
    base: 'missing',
    path,
    title: type === 'task' ? 'Task unavailable' : 'Record unavailable',
    lookup: type === 'question' && id && key ? id + '/' + key : null,
    issue: type === 'task' && /^\d{1,9}$/.test(id) ? id : null,
  }
}
function scrollToPart(id) {
  const part = el(id)
  if (!part) return
  if (part.matches('details')) {
    part.open = true
    part.scrollIntoView({ block: 'start' })
    part.querySelector('summary')?.focus({ preventScroll: true })
    return
  }
  part.scrollIntoView({ block: 'start' })
  part.setAttribute('tabindex', '-1')
  part.focus({ preventScroll: true })
  if (id.startsWith('source-')) {
    part.classList.add('marked')
    setTimeout(() => part.classList.remove('marked'), 2200)
  }
}
function taskCount() {
  const node = $('[data-task-count]')
  node.textContent = db.tasks.length
  node.hidden = !db.tasks.length
}
function queueStatus() {
  const label = el('queue-status')
  if (label) label.innerHTML = status(db, db.live)
}
function showActivity() {
  page.innerHTML = activityPage(db, view.filter)
  if (activityRequest) return
  activityRequest = githubRows('issues?state=all&sort=updated&direction=desc&per_page=40')
    .then((rows) => {
      db.activity = rows
      db.activityLive = true
      if (view.base === 'activity') page.innerHTML = activityPage(db, view.filter)
    })
    .catch(() => {
      db.activityLive = false
      activityRequest = null
    })
}
function showTasks() {
  page.innerHTML = tasksPage(db, view.filter)
  el('filter-tasks').value = history.state?.filter || ''
  el('filter-level').value = history.state?.level || ''
  for (const id of ['filter-field', 'filter-level', 'filter-tasks']) {
    el(id).oninput = () => {
      const f = el('filter-field').value
      history.replaceState(
        { ...history.state, filter: el('filter-tasks').value, level: el('filter-level').value },
        '',
        f ? '#tasks/' + f : '#tasks'
      )
      filterTasks(db)
    }
  }
  filterTasks(db)
}
// Opening a branch changes the position of every link below it. Restore
// disclosures before scrolling, including on a live queue refresh.
const disclosures = () => [...page.querySelectorAll('.reader details')]
const expanded = () => disclosures().map((el) => el.open)
async function layout({ restore = false, refresh = false } = {}) {
  const prior = view
  view = readView()
  const next = view
  const frozen = { y: window.scrollY, focus: document.activeElement?.id }
  const open = refresh ? expanded() : restore && history.state?.expanded
  if (!refresh) dismiss()
  const { base, library, title, topic, question, task } = view
  document.title = title + ' · Noosphere'
  for (const a of document.querySelectorAll('[data-page]')) {
    if (a.dataset.page === base) a.setAttribute('aria-current', 'page')
    else a.removeAttribute('aria-current')
  }
  document.body.classList.toggle('is-library', !!library)
  document.body.classList.toggle('is-graph', base === 'graph')
  if (graph && base !== 'graph') {
    graph.destroy()
    graph = null
  }
  if (library) {
    page.innerHTML = libraryPage(db, view)
    bindLibrary(db, view, mountSignals)
  } else if (base === 'graph') {
    if (!graph) {
      page.innerHTML = '<div class="loading" role="status">Drawing connections…</div>'
      try {
        const { createGraph } = await import('./graph.js')
        if (next !== view) return
        graph = createGraph(page, db)
      } catch (err) {
        console.error(err)
        page.innerHTML =
          '<div class="empty-state"><h1>Couldn’t load the graph</h1><a href="#library/topics">Browse topics in the library</a></div>'
        return
      }
    }
    graph.show(topic, view.branch)
  } else if (view.coverage) page.innerHTML = coveragePage(db)
  else if (task) page.innerHTML = taskPage(task)
  else if (question) page.innerHTML = questionPage(view)
  else if (topic) page.innerHTML = topicPage(view)
  else if (base === 'activity') showActivity()
  else if (base === 'tasks') showTasks()
  else if (base === 'about') page.innerHTML = aboutPage(db)
  else
    page.innerHTML = `<div class="content empty-state"><h1>${h(title)}</h1><p>${view.issue ? 'This task may already be closed.' : 'No record matches this link.'}</p><div class="actions">${view.issue ? out(repo + '/issues/' + view.issue, 'Check on GitHub', 'secondary') : ''}<a class="primary" href="#library">Browse the library</a></div></div>`
  if (base === 'library' && topic?.id === 'triangular-numbers')
    mountTriangle(view, refresh ? prior?.triangle : history.state?.triangle)
  queueStatus()
  mountSignals()
  lastURL = location.href
  if (open)
    disclosures().forEach((el, i) => {
      if (typeof open[i] === 'boolean') el.open = open[i]
    })
  if (refresh) {
    window.scrollTo(0, frozen.y)
    if (frozen.focus) el(frozen.focus)?.focus({ preventScroll: true })
    return
  }
  if (prior?.base === 'graph' && base === 'graph') return
  if (prior) el('main-content').focus({ preventScroll: true })
  if (restore && history.state?.y != null) {
    window.scrollTo(0, history.state.y)
    const matches = [...document.links].filter(
      (a) => a.getAttribute('href') === history.state?.returnFocus
    )
    const link = matches[history.state?.linkIndex] || matches[0]
    link?.focus({ preventScroll: true })
  } else if (view.sources && question) {
    const record = view.record || question.lead
    if (view.citation && record?.references[view.citation - 1])
      scrollToPart(`source-${record.id}-${view.citation}`)
    else if (record) scrollToPart('sources-' + record.id)
    else if (question.findings.length) scrollToPart('other-results')
    else window.scrollTo(0, 0)
  } else window.scrollTo(0, 0)
}
function act(command) {
  switch (command) {
    case 'dismiss':
      dismiss()
      break
    case 'menu':
      menu(db)
      break
    case 'search':
      search(db)
      break
    case 'how':
      howItWorks(db)
      break
    case 'coverage':
      coverage(db)
      break
    case 'share':
      copy(location.href)
      break
    case 'clear-library':
      if (location.hash === '#library') layout()
      else location.hash = 'library'
      break
    case 'reset-filters':
      history.replaceState(null, '', '#tasks')
      layout()
      break
    case 'contribute':
      contributeDialog(view, db)
      break
  }
}
function follow(e) {
  const cite = e.target.closest('[data-cite]')
  if (cite) {
    const f = view.record || view.question?.lead
    const number = Number(cite.dataset.cite)
    if (f?.references[number - 1]) copyCitation(citation(f, number))
    return
  }
  const button = e.target.closest('[data-do]')
  if (button) act(button.dataset.do)
  const target = e.target.closest('[data-jump]')?.dataset.jump
  if (target) scrollToPart(target)
  const link = e.target.closest('a')
  if (!link || e.defaultPrevented || e.shiftKey || e.altKey || e.ctrlKey || e.metaKey) return
  const href = link.getAttribute('href')
  if (!href?.startsWith('#')) return
  e.preventDefault()
  dismiss()
  if (href === '#main-content') {
    el('main-content').focus()
    return
  }
  if (href === location.hash) {
    if (view.library || view.sources) layout()
    else window.scrollTo(0, 0)
    return
  }
  const here = location.hash || '#library'
  const previous = history.state
  // Follow internal links back to the actual entry, including its original
  // filters, expanded sections and worked example. Count only our own pushes.
  if (href === previous?.origin) {
    const steps = previous.parent === href ? 1 : previous.originDistance
    if (Number.isSafeInteger(steps) && steps > 0 && steps < history.length) {
      history.go(-steps)
      return
    }
  }
  const start = view.library || view.task || view.base === 'graph' || (view.topic && !view.question)
  const origin = start ? here : href !== previous?.origin ? previous?.origin : undefined
  const originDistance = start ? 1 : origin && previous.originDistance ? previous.originDistance + 1 : null
  const linkIndex = [...document.links].filter((a) => a.getAttribute('href') === href).indexOf(link)
  history.replaceState(
    {
      ...history.state,
      y: scrollY,
      returnFocus: href,
      linkIndex,
      expanded: expanded(),
      triangle: view.triangle,
    },
    '',
    location.href
  )
  history.pushState({ origin, originDistance, parent: here }, '', href)
  layout()
}
function key(e) {
  if (modal.open || e.defaultPrevented) return
  const inText = /INPUT|SELECT|TEXTAREA/.test(e.target.tagName)
  if ((!inText && e.key === '/') || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k')) {
    e.preventDefault()
    if (view.library && e.key === '/') el('library-query').focus()
    else search(db)
  } else if (!inText && !e.ctrlKey && !e.metaKey) {
    if (e.key === 'Escape' && (view.task || view.question || view.topic) && view.base !== 'graph') {
      if (history.state?.parent) history.back()
      else location.hash = view.task ? 'tasks' : 'library'
    } else graph?.key(e)
  }
}
async function refreshIssues() {
  if (lastSync > Date.now() - 60000) return
  lastSync = Date.now()
  try {
    const rows = await githubRows('issues?state=open&per_page=100', true)
    // Saved and live rows can share a timestamp when an issue changes
    // within the same second. Compare the visible tasks and availability.
    const signature = () =>
      JSON.stringify(
        [...db.tasks, ...db.pending].map((t) => [
          t.assignmentKey,
          t.reserved,
          t.pulls,
          t.pr,
          t.comments,
          t.minutes,
          t.specialist,
          t.starter,
        ])
      )
    const before = signature()
    db.setTasks(rows)
    db.github.tasks = rows
    db.live = true
    db.checkedAt = new Date().toISOString()
    taskCount()
    if (view.issue && [...db.tasks, ...db.pending].some((t) => String(t.number) === view.issue))
      return layout()
    if (view.lookup && questionLookup(db, view.lookup)?.task) return layout()
    if (signature() !== before) {
      refreshDialog()
      if (view.topic && view.base !== 'graph') await layout({ refresh: true })
      graph?.refreshTasks(view.question)
      if (view.library) filterLibrary(db, view)
    }
  } catch {
    db.live = false
  }
  queueStatus()
  if (el('filter-tasks')) filterTasks(db)
}
async function boot() {
  loadIcons()
  history.scrollRestoration = 'manual'
  const res = await fetch('./atlas.json')
  if (!res.ok) throw Error('Could not load records')
  db = catalog(await res.json())
  el('boot').hidden = true
  taskCount()
  document.addEventListener('click', follow)
  document.addEventListener('keydown', key)
  window.addEventListener('popstate', () => {
    navigating = true
    layout({ restore: true }).finally(() => (navigating = false))
  })
  window.addEventListener('hashchange', () => {
    if (!navigating && lastURL !== location.href) layout()
  })
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) {
      if (Date.now() - lastSync > 60000) {
        activityRequest = null
        if (view.base === 'activity') showActivity()
      }
      refreshIssues()
    }
  })
  await layout()
  refreshIssues()
  setInterval(() => {
    if (!document.hidden && (view.library || view.base === 'tasks' || modal.open)) refreshIssues()
  }, 120000)
}
boot().catch((err) => {
  console.error(err)
  el('boot').hidden = false
  el('boot').innerHTML =
    `<p>Couldn’t open the library. <a href="./">Try again</a> or <a href="${repo}">visit GitHub</a>.</p>`
})
