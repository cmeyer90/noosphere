// Filtered, downsampled Figure 1 observations. See tools/signal.py and the
// LIGO and Virgo collaborations' G1600204-v6 data release.
let dataset
function draw(data, aligned, mini = false, narrow = false) {
  const w = mini ? 240 : narrow ? 352 : 672,
    height = mini ? 158 : narrow ? 208 : 242
  const left = mini ? 0 : 41,
    right = w - (mini ? 0 : 13),
    middle = (height - (mini ? 0 : 32)) / 2,
    scale = middle * 0.74
  const x = (t) => left + ((t * 1000 - 250) * (right - left)) / 210
  const y = (v) => middle - v * scale
  const line = (series, stroke) => {
    const points = series.values
      .map((v, i) =>
        [x(series.startSeconds + i / data.samplesPerSecond).toFixed(2), y(v).toFixed(2)].join(',')
      )
      .join(' ')
    return `<polyline fill="none" stroke-width="${mini ? 1.35 : 1.55}" stroke="${stroke}" stroke-linejoin="round" points="${points}"/>`
  }
  let axes = ''
  if (!mini) {
    for (const tick of [250, 300, 350, 400, 450]) {
      axes += `<line x1="${x(tick / 1000)}" x2="${x(tick / 1000)}" y1="8" y2="${2 * middle}" stroke="#dee4e5"/><text x="${x(tick / 1000)}" y="${height - 10}" text-anchor="middle">${tick}</text>`
    }
    for (const tick of [-1, 0, 1]) {
      axes += `<line x1="${left}" x2="${right}" y1="${y(tick)}" y2="${y(tick)}" stroke="${tick ? '#dee4e5' : '#98a6ae'}"/><text x="25" y="${y(tick) + 4}" text-anchor="end">${tick > 0 ? '+1' : tick}</text>`
    }
  } else {
    for (let i = 0; i < 8; i++)
      axes += `<path d="M${32 * i} 0V158M0 ${22 * i}H240" stroke="#d9e3ec" stroke-width=".8"/>`
  }
  return `<svg viewBox="0 0 ${w} ${height}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Filtered Livingston and Hanford strains. Oscillations grow closer until a strong peak about 420 milliseconds into the second, then diminish." fill="#506070" font-size="12">
 ${axes}
 ${line(data.series[aligned ? 'aligned' : 'hanford'], '#b44822')}
 ${line(data.series.livingston, '#265fa8')}
 </svg>`
}
function chart(target, data) {
  target.innerHTML = `<h2>Compare the two recordings</h2>
 <p>Follow the peaks from left to right. Notice how the time between them shrinks, especially near 400 milliseconds. This rising rhythm is called a chirp.</p>
 <figure class="wave-figure">
 <div class="wave-options" role="group" aria-label="Compare detector signals">
 <button data-view="observed" aria-pressed="true">At each site</button>
 <button data-view="aligned" aria-pressed="false">Align the signals</button></div>
 <div class="chart-legend"><span class="livingston">Livingston · L1</span><span class="hanford">Hanford · H1</span></div>
 <p class="axis">Strain (× 10⁻²¹)</p>
 <div class="chart-plot"></div>
 <p class="axis bottom">Milliseconds after 09:50:45 UTC</p>
 <figcaption aria-live="polite"></figcaption>
 <a href="${data.source}" target="_blank" rel="noopener noreferrer">LIGO and Virgo · Figure 1 data ↗</a>
 </figure>`
  const buttons = [...target.querySelectorAll('[data-view]')]
  const update = (aligned) => {
    for (const btn of buttons)
      btn.setAttribute('aria-pressed', String((btn.dataset.view === 'aligned') === aligned))
    target.querySelector('.chart-plot').innerHTML = draw(data, aligned, false, target.clientWidth < 485)
    target.querySelector('figcaption').textContent = aligned
      ? 'The research team moved the Hanford trace 6.9 milliseconds earlier and flipped its sign to account for how the instruments are oriented. The strongest peaks now line up. The remaining differences include noise local to each detector.'
      : 'The signal reached Livingston first. The two detectors face different directions, so their traces can have opposite signs. Choose “Align the signals” to repeat the comparison in the discovery paper. Both views use the team’s filtered measurements.'
  }
  for (const btn of buttons) btn.onclick = () => update(btn.dataset.view === 'aligned')
  update(false)
}
export async function mountSignals() {
  const targets = [...document.querySelectorAll('[data-mini-signal],[data-signal]')].filter(
    (n) => !n.childElementCount
  )
  if (!targets.length) return
  try {
    dataset ??= fetch('./assets/gw150914.json').then((r) => {
      if (!r.ok) throw Error('Signal data unavailable')
      return r.json()
    })
    const data = await dataset
    for (const target of targets) {
      if (!target.isConnected) continue
      if (target.hasAttribute('data-mini-signal')) target.innerHTML = draw(data, false, true)
      else chart(target, data)
    }
  } catch {
    dataset = null
    for (const t of targets)
      if (t.hasAttribute('data-signal'))
        t.innerHTML =
          '<a href="https://dcc.ligo.org/LIGO-G1600204-v6/public">See the original recordings in Figure 1</a>'
  }
}
