import { catalog, values, repo, escape as h, githubRows } from './catalog.js'
import { createMap } from './map.js'
import { loadIcons } from './icons.js'
import {
  detail,
  directory,
  filterList,
  tasksPage,
  filterTasks,
  activityPage,
  aboutPage,
  out,
} from './views.js'
import {
  menu,
  guide,
  coverage,
  contributeDialog,
  motionLabel,
  search,
  dismiss,
  copy,
  toast,
} from './dialogs.js'

const el = (id) => document.getElementById(id)
const $ = (selector) => document.querySelector(selector)
const panel = el('panel'),
  page = el('page'),
  modal = el('dialog')
let db,
  map,
  view,
  lastFocus,
  lastScroll = 0,
  activityRequest,
  lastSync = 0
const total = (n, label) => `<span><b>${n}</b> ${label}</span>`
const route = () => location.hash.slice(1) || 'map'

function readView() {
  const path = route(),
    [type, id, suffix] = path.split('/')
  let field, topic, question, record, task
  if (type === 'field') field = db.fields[id]
  if (type === 'topic') topic = db.topics[id]
  if (type === 'question') question = db.questions[id + '/' + suffix]
  if (type === 'finding') {
    record = id
    question = db.findings[id]?.question
  }
  if (type === 'task') task = [...db.tasks, ...db.pending].find((x) => String(x.number) === id)
  if (task) question = task.q
  if (question) topic = question.topic
  if (topic) field = topic.field
  if (field) {
    const previous = view?.path
    const returnTo =
      task && previous?.startsWith('tasks')
        ? previous
        : view?.base === 'list'
          ? 'list'
          : task
            ? 'tasks'
            : view?.layer
              ? 'coverage'
              : 'map'
    const from = history.state?.from || returnTo
    history.replaceState({ from }, '', location.href)
    return {
      path,
      base: from === 'coverage' ? 'map' : from.split('/')[0],
      layer: from === 'coverage',
      from,
      field,
      topic,
      question,
      record,
      task,
      title: task?.title || question?.text || topic?.title || field.title,
    }
  }
  if (type === 'tasks') return { path, base: type, filter: db.fields[id]?.id, title: 'Open tasks' }
  if (type === 'activity')
    return {
      path,
      base: type,
      filter: ['issues', 'pulls', 'commits'].includes(id) ? id : 'all',
      title: 'Activity',
    }
  if (type === 'about') return { path, base: type, title: 'About' }
  if (type === 'coverage') return { path, base: 'map', title: 'Evidence coverage', layer: true }
  if (type === 'map' || type === 'list') return { path, base: type, title: 'Knowledge atlas' }
  return {
    path,
    base: 'missing',
    title: type === 'task' ? 'Task unavailable' : 'Record unavailable',
    issue: type === 'task' && /^\d{1,9}$/.test(id) ? id : null,
  }
}

function updateTaskCount() {
  const node = $('[data-task-count]')
  node.textContent = db.tasks.length
  node.hidden = !db.tasks.length
}
function refreshPage() {
  const parts = (view.from || view.path).split('/')
  const base = view.base
  if (base === 'tasks') {
    const id = parts[1] || ''
    if (!el('filter-tasks') || (!view.field && id !== el('filter-field').value)) {
      page.innerHTML = tasksPage(db, id)
      for (const name of ['filter-field', 'filter-level', 'filter-tasks']) {
        el(name).addEventListener('input', () => {
          const field = el('filter-field').value
          const path = field ? 'tasks/' + field : 'tasks'
          if (route() !== path) {
            history.replaceState(null, '', '#' + path)
            view.path = path
          }
          filterTasks(db)
        })
      }
    }
    filterTasks(db)
  } else if (base === 'activity') {
    page.innerHTML = activityPage(db, view.filter)
    if (!activityRequest) {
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
  } else if (base === 'about') page.innerHTML = aboutPage(db)
  else if (base === 'missing') {
    page.innerHTML = `<div class="content empty-state">
      <h1>${h(view.title)}</h1>
      <p>${view.issue ? 'This task may already be claimed or closed.' : 'This link does not match an atlas record.'}</p>
      <div class="actions">${view.issue ? out(repo + '/issues/' + view.issue, 'View on GitHub', 'secondary') : ''}
      <a class="primary" href="${view.issue ? '#tasks' : '#map'}">${view.issue ? 'Open tasks' : 'Back to the atlas'}</a></div></div>`
  } else page.replaceChildren()
}
function showDetail(preserveScroll = false) {
  const y = preserveScroll ? $('.panel-content')?.scrollTop || 0 : 0
  panel.style.setProperty('--accent', view.field.color)
  panel.innerHTML = detail(view, db)
  panel.setAttribute('aria-labelledby', 'detail-title')
  $('.panel-content').scrollTop = y
  updateExpansion()
  if (!preserveScroll) panel.focus({ preventScroll: true })
}

function updateExpansion() {
  const toggler = panel.querySelector('[data-do="expand"]')
  if (!toggler) return
  const expanded = panel.classList.contains('expanded')
  toggler.setAttribute('aria-expanded', String(expanded))
  toggler.setAttribute('aria-label', expanded ? 'Show map' : 'Expand reader')
}
function layout() {
  dismiss()
  const before = view
  view = readView()
  const { base, field, topic } = view
  const shown = !!field
  const atlas = ['list', 'map'].includes(base)
  document.title = view.title + ' · Noosphere'
  if (shown && !before?.field) {
    lastFocus = document.activeElement
    lastScroll = window.scrollY
  }
  document.body.classList.toggle('show-panel', shown)
  document.body.classList.toggle('map-view', base === 'map')
  document.body.classList.toggle('overlay', shown && base !== 'map')
  el('atlas').hidden = !atlas
  el('atlas').classList.toggle('directory', base === 'list')
  el('map-layer').hidden = base !== 'map'
  el('atlas-title').textContent = view.layer ? 'Evidence coverage' : 'Knowledge atlas'
  el('totals').hidden = !!view.layer
  el('evidence-summary').hidden = !view.layer
  $('[data-do=layer]').setAttribute('aria-pressed', String(!!view.layer))
  el('directory').hidden = base !== 'list'
  page.hidden = atlas
  panel.hidden = !shown
  if (!shown || base !== 'map') panel.classList.remove('expanded')
  if (view.question && window.innerWidth < 800) panel.classList.add('expanded')
  el('scrim').hidden = !shown || base === 'map'
  for (const name of ['list', 'map'])
    el(name + '-link').setAttribute('aria-current', String(base === name))
  for (const a of document.querySelectorAll('[data-page]')) {
    const current = a.dataset.page === (atlas ? 'atlas' : base)
    a.classList.toggle('current', current)
    current ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current')
  }
  if (base === 'list' && !el('filter-list')) {
    el('directory').innerHTML = directory(db)
    el('filter-list').oninput = (e) => filterList(db, e.target.value)
  }
  refreshPage()
  if (shown) showDetail()
  else {
    panel.replaceChildren()
    if (before?.field && before.from === view.path) {
      window.scrollTo(0, lastScroll)
      if (lastFocus?.isConnected) lastFocus.focus({ preventScroll: true })
    } else window.scrollTo(0, 0)
  }
  if (base === 'map') map.open(field, topic, !!view.layer)
  else map.close()
}

function closePanel() {
  if (view?.field) location.hash = view.from
}
function fit() {
  if (view.field) location.hash = 'map'
  else map.reset()
}

function act(command, button) {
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
    case 'close-panel':
      closePanel()
      break
    case 'zoom-in':
      map.zoom(1.4)
      break
    case 'zoom-out':
      map.zoom(1 / 1.4)
      break
    case 'fit':
      fit()
      break
    case 'guide':
      guide(map)
      break
    case 'motion':
      button.innerHTML = motionLabel(map.toggleMotion())
      break
    case 'layer':
      location.hash = view.layer ? 'map' : 'coverage'
      break
    case 'coverage':
      coverage(db)
      break
    case 'contribute':
      if (view.task?.reserved || (view.question?.pending.length && !view.question?.tasks.length)) {
        contributeDialog({ field: view.field }, db)
      } else contributeDialog(view, db)
      break
    case 'expand':
      panel.classList.toggle('expanded')
      updateExpansion()
      break
    case 'share':
      copy(location.href)
      break
    case 'reset-filters':
      history.replaceState(null, '', '#tasks')
      page.replaceChildren()
      layout()
      break
    case 'random': {
      const entries = values(db.topics).filter((t) => t !== view.topic)
      location.hash = 'topic/' + entries[Math.floor(Math.random() * entries.length)].id
    }
  }
}
function key(e) {
  if (modal.open || e.defaultPrevented) return
  if (e.key === 'Escape') {
    closePanel()
    return
  }
  const inText = /INPUT|SELECT|TEXTAREA/.test(e.target.tagName)
  if ((!inText && e.key === '/') || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k')) {
    e.preventDefault()
    search(db)
  }
  if (e.ctrlKey || e.metaKey || e.altKey || inText || view.base !== 'map') return
  if (['+', '=', '-', '0'].includes(e.key)) {
    e.preventDefault()
    if (e.key === '0') fit()
    else map.zoom(e.key === '-' ? 1 / 1.4 : 1.4)
  }
}
async function refreshIssues() {
  if (lastSync > Date.now() - 60000) return
  lastSync = Date.now()
  try {
    const rows = await githubRows('issues?state=open&per_page=100', true)
    const changed =
      JSON.stringify(rows.map((i) => [i.number, i.updated_at])) !==
      JSON.stringify(db.github.tasks.map((i) => [i.number, i.updated_at]))
    db.setTasks(rows)
    db.live = true
    updateTaskCount()
    if (view.base === 'tasks' && el('filter-field')) filterTasks(db)
    if (
      view.base === 'missing' &&
      view.issue &&
      [...db.tasks, ...db.pending].some((t) => String(t.number) === view.issue)
    )
      layout()
    if (view.field && changed) {
      if (view.task && ![...db.tasks, ...db.pending].some((t) => t.number === view.task.number)) {
        layout()
        toast('The task is no longer in the open queue.')
      } else {
        view = readView()
        showDetail(true)
      }
    }
  } catch {
    db.live = false
    if (view.base === 'tasks' && el('filter-field')) filterTasks(db)
  }
}

async function boot() {
  loadIcons()
  if (!/Mac|iPhone|iPad/.test(navigator.platform)) $('.search-button kbd').textContent = 'Ctrl K'
  const res = await fetch('./atlas.json')
  if (!res.ok) throw Error('Could not load atlas')
  db = catalog(await res.json())
  el('boot').hidden = true
  const questions = values(db.questions)
  $('#evidence-summary span').textContent =
    questions.filter((q) => q.findings.length).length +
    ' of ' +
    questions.length +
    ' questions have findings'
  el('totals').innerHTML = [
    total(values(db.fields).length, 'fields'),
    total(values(db.topics).length, 'topics'),
    total(values(db.questions).length, 'questions'),
  ].join('<i></i>')
  updateTaskCount()
  map = createMap(db, (item) => {
    location.hash = (item.field ? 'topic/' : 'field/') + item.id
  })
  window.addEventListener('hashchange', layout)
  document.addEventListener('keydown', key)
  document.addEventListener('click', (e) => {
    const button = e.target.closest('[data-do]')
    if (button) act(button.dataset.do, button)
    const a = e.target.closest('a')
    if (!a || e.defaultPrevented || e.metaKey || e.ctrlKey) return
    const target = a.getAttribute('href')
    if (target === '#main-content') {
      e.preventDefault()
      el('main-content').focus()
    } else if (target?.startsWith('#')) {
      dismiss()
      if (target === '#map' && view.base === 'map' && !view.field) map.reset()
    }
  })
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) {
      if (Date.now() - lastSync > 60000) {
        activityRequest = null
        if (view.base === 'activity') refreshPage()
      }
      refreshIssues()
    }
  })
  layout()
  refreshIssues()
}
boot().catch((e) => {
  console.error(e)
  el('boot').hidden = false
  el('boot').innerHTML =
    '<p>Couldn’t open the atlas. <a href="./">Try again</a> or <a href="' +
    repo +
    '">visit GitHub</a>.</p>'
})
