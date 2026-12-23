// Keep every branch addressable. Native links support keyboard and history navigation.
import { escape as h } from './catalog.js'
import { icon } from './icons.js'
import { fieldIcon } from './views.js'
import { resultText } from './library.js'

const status = (q) =>
  ({
    answered: 'Answered',
    contested: 'Contested',
    multiple: 'Multiple findings',
    inconclusive: 'Inconclusive',
  })[q.state] || 'Open question'

export function questionMap(t, selected) {
  const url = '#graph/' + t.id + '/questions'
  const link = (q) => url + (q ? '/' + q.id.split('/')[1] : '')
  const active = t.questions.find((q) => q.id === t.id + '/' + selected)
  function tree(q) {
    const children = q ? q.branches : t.roots
    return `<li>
      <a href="${link(q)}" ${q === active ? 'aria-current="page"' : ''}>
      <small>${q ? status(q) : 'Start here'}</small>${h(q ? q.text : t.title)}</a>
      ${children.length ? `<ol role="list">${children.map(tree).join('')}</ol>` : ''}
    </li>`
  }
  const related = t.neighbors
    .map(
      ({ topic, question, reason }) =>
        `<a class="graph-related" href="#graph/${topic.id}/questions/${question.id.split('/')[1]}">
      ${fieldIcon(topic.field, 17)}<span><b>${h(topic.title)} ${icon('arrow', 14)}</b>${h(question.text)}<small>${h(reason)}</small></span></a>`
    )
    .join('')
  const back = active
    ? `<a class="quiet" href="${link(active.parent)}">${icon('back', 16)} ${active.parent ? 'Parent question' : 'Introduction'}</a>`
    : ''
  const target = active ? 'question/' + active.id : 'topic/' + t.id
  return {
    tree: `<ol class="path-nodes" role="list" style="--accent:${t.field.color}">${tree()}</ol>`,
    panel: `<div class="graph-card-head"><a href="#graph/${t.id}" class="quiet">${icon('graph', 16)} Topic graph</a>${back}</div>
      <h2>${h(active?.text || t.title)}</h2>
      <p>${active ? resultText(active) : h(t.intro?.text || t.summary)}</p>
      <a href="#${target}" class="text-link">${active ? (active.answer ? 'Read explanation' : 'Open question') : 'Read topic'} ${icon('arrow', 16)}</a>
      ${related ? '<h3>Related problems</h3>' + related : ''}`,
  }
}
