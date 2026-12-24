// Keep every branch addressable. Native links support keyboard and history navigation.
import { escape as h, plural } from './catalog.js'
import { icon } from './icons.js'
import { fieldIcon, select, earlierQuestions } from './views.js'
import {
  resultText,
  questionAction,
  questionStatus as status,
  introLabel,
  proposed,
  reviewLabel,
} from './library.js'

export function questionMap(t, selected) {
  const state = (q) => `<span data-map-status="${q.id}">${status(q)}</span>`
  const url = '#graph/' + t.id + '/questions'
  const link = (q) => url + (q ? '/' + q.id.split('/')[1] : '')
  const active = t.questions.find((q) => q.id === t.id + '/' + selected)
  // Wide trees hide whole branches off screen. Keep one step in focus and
  // provide a direct way to reach any question in reading order.
  const large = t.questions.length > 6 || t.questions.filter((q) => !q.branches.length).length > 2
  function focused() {
    const children = active ? active.branches : t.roots
    const ordered = (q) => [q, ...q.branches.flatMap(ordered)]
    const choices = t.roots.flatMap(ordered).map((q) => [link(q), q.text])
    const jump = select('jump-question', 'Go to a question', [
      ['', 'All ' + plural(choices.length, 'question')],
      ...choices,
    ])
    const node = (
      q,
      label
    ) => `<a class="path-step" href="${link(q)}" ${q === active ? 'aria-current="page"' : ''}>
      <small>${label}</small>${h(q ? q.text : t.title)}</a>`
    const next = children
      .map((q) => {
        const more = q.branches.length
        return `<li>${node(q, state(q) + (more ? ' · ' + plural(more, 'follow-up') : ''))}</li>`
      })
      .join('')
    return `<div class="path-steps" style="--accent:${t.field.color}">
      <div class="path-jump">${active ? `<a class="text-link" href="${link()}">${icon('back', 16)} Start here</a>` : ''}${jump}</div>
      ${active?.parent ? node(active.parent, 'Parent question') : ''}
      ${node(active, active ? state(active) : 'Start here')}
      ${next ? `<ol role="list" aria-label="Next questions">${next}</ol>` : ''}
    </div>`
  }
  function tree(q) {
    const children = q ? q.branches : t.roots
    return `<li>
      <a href="${link(q)}" ${q === active ? 'aria-current="page"' : ''}>
      <small>${q ? state(q) : 'Start here'}</small>${h(q ? q.text : t.title)}</a>
      ${children.length ? `<ol role="list">${children.map(tree).join('')}</ol>` : ''}
    </li>`
  }
  const related = (active?.neighbors || t.neighbors)
    .map(
      ({ topic, question, reason, label }) =>
        `<a class="graph-related" href="#graph/${topic.id}/questions/${question.id.split('/')[1]}">
      ${fieldIcon(topic.field, 17)}<span><b>${h(topic.title)} ${icon('arrow', 14)}</b><small class="connection-meta">${label}</small>${h(question.text)}<small>${h(reason)}</small></span></a>`
    )
    .join('')
  const back = active
    ? `<a class="quiet" href="${link(active.parent)}">${icon('back', 16)} ${active.parent ? 'Parent question' : 'Introduction'}</a>`
    : ''
  const target = active ? 'question/' + active.id : 'topic/' + t.id
  const unfinished = active?.state === 'open'
  const context = active?.parent
    ? `This question builds on <a href="${link(active.parent)}">${h(active.parent.text)}</a>`
    : 'There is no published finding for this question yet.'
  const action = !active
    ? 'Read topic'
    : unfinished
      ? 'Investigate this question'
      : questionAction(active)
  return {
    start: !active,
    tree: large
      ? focused()
      : `<ol class="path-nodes" role="list" style="--accent:${t.field.color}">${tree()}</ol>`,
    panel: `<div class="graph-card-head"><a href="#graph/${t.id}" class="quiet">${icon('graph', 16)} Topic graph</a>${back}</div>
      <h2>${h(active?.text || t.title)}</h2>
      <small>${active ? state(active) : introLabel(t)}</small>
      <p>${!active ? h(t.intro?.text || t.summary) : unfinished ? context : resultText(active)}</p>
      <a href="#${target}" class="text-link">${action} ${icon('arrow', 16)}</a>
      ${
        active?.answer
          ? `<div class="map-review">
        ${reviewLabel(active)}<a href="#${target}/sources">${icon('book', 15)} Check sources</a>
      </div>`
          : ''
      }
      ${earlierQuestions(active, true)}
      <div id="map-proposals">${proposed(active || t, true)}</div>
      ${related ? '<h3>Related problems</h3>' + related : ''}`,
  }
}
