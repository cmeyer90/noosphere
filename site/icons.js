// Small line icons share a single coordinate system.
const paths = {
  grid: 'M3 3h7v7H3Zm11 0h7v7h-7ZM3 14h7v7H3Zm11 0h7v7h-7Z',
  layers: 'm3 7 9-4 9 4-9 4-9-4Zm0 5 9 4 9-4M3 17l9 4 9-4',
  sort: 'M8 4v16m-4-4 4 4 4-4M16 20V4m-4 4 4-4 4 4',
  filter: 'M4 6h7m4 0h5M4 12h2m4 0h10M4 18h10m4 0h2M11 4v4m-5 2v4m8 2v4',
  document: 'M5 3h9l5 5v13H5V3Zm9 0v6h5M8 13h8m-8 4h5',
  bookmark: 'M6 3h12v18l-6-4-6 4z',
  graph:
    'M4 6l8 6m0 0 7-8m-7 8 7 5m-7-5-6 8M1.5 6a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0Zm8 6a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0Zm7-8a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0Zm0 13a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0ZM3.5 20a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0Z',
  search: 'M20.5 20.5 16 16 M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0',
  plus: 'M5 12h14 M12 5v14',
  minus: 'M5 12h14',
  close: 'm5 5 14 14M5 19 19 5',
  check: 'm4 12 5 5L20 6',
  external: 'M5 19 19 5M6.5 5H19v12.5',
  arrow: 'M4 12h16m-7-7 7 7-7 7',
  right: 'm9 5 7 7-7 7',
  back: 'm14.5 5-7 7 7 7',
  down: 'm5 9 7 7 7-7',
  list: 'M9 5h12M9 12h12M9 19h12M3 5h1M3 12h1M3 19h1',
  coverage: 'M10 3a9 9 0 1 0 11 11H10V3Zm4 0v7h7a9 9 0 0 0-7-7Z',
  menu: 'M3 6h18M3 12h18M3 18h18',
  fit: 'M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5',
  shuffle:
    'M3 6h2c5 0 8 12 13 12h3m-3-3 3 3-3 3M3 18h2c2 0 3-2 4.5-3.5M14.5 9C16 7 16 6 19 6h2m-3-3 3 3-3 3',
  help: 'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 0 1 19 0M9.4 9a2.7 2.7 0 0 1 5.3.7c0 2.1-2.7 2.3-2.7 4M12 17h.01',
  info: 'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 0 1 19 0M12 11v5M12 7.5h.01',
  clock: 'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 0 1 19 0M12 6.5V12l3.5 2',
  play: 'M6 4v16l14-8Z',
  pause: 'M8 4v16M16 4v16',
  link: 'm9 15 6-6m-6 1-2 0-3.2 3.2a5 5 0 0 0 7 7L14 17v-2m-4-6V7l3.2-3.2a5 5 0 0 1 7 7L17 14h-2',
  copy: 'M9 8h10a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2ZM16 5V4a1 1 0 0 0-1-1H5a2 2 0 0 0-2 2v10a1 1 0 0 0 1 1',
  folder: 'M3 6a2 2 0 0 1 2-2h5l2.5 3H19a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2ZM3 10h18',
  book: 'M12 5q-4-2.5-10-1v15q6-1.5 10 1 4-2.5 10-1V4q-6-1.5-10 1v15',
  tasks: 'M9 5h12M9 12h12M9 19h12M2 5l1.4 1.4L6 3.6M2 12l1.4 1.4L6 10.6M2 19l1.4 1.4L6 17.6',
  commit: 'M2 12h5m10 0h5m-5 0a5 5 0 1 1-10 0 5 5 0 1 1 10 0',
  merge:
    'M7 5a2 2 0 1 1-4 0 2 2 0 1 1 4 0M5 7v10m2 2a2 2 0 1 1-4 0 2 2 0 1 1 4 0M19 17v-6q0-6-6-6h-2l3-3m-3 3 3 3m7 11a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  issue: 'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 1 1 19 0M14 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  network:
    'M14.5 5a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0M7 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0m15 0a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M10.6 7 5.8 15m12.4 0-4.8-8M7 17h10',
  code: 'm7 7-5 5 5 5m10-10 5 5-5 5m-3-14-4 18',
  github:
    'M12 1.5A10.6 10.6 0 0 0 8.6 22.1c.5.1.7-.2.7-.5V19c-3 .6-3.6-1.3-3.6-1.3-.5-1.2-1.2-1.5-1.2-1.5-1-.6 0-.6 0-.6 1.1.1 1.6 1.1 1.6 1.1 1 1.7 2.5 1.2 3.2.9.1-.7.4-1.2.7-1.4-2.4-.3-4.9-1.2-4.9-5.3 0-1.2.4-2.1 1.1-2.9-.1-.3-.5-1.4.1-2.9 0 0 .9-.3 3 1.1a10.2 10.2 0 0 1 5.4 0c2.1-1.4 3-1.1 3-1.1.6 1.5.2 2.6.1 2.9.7.8 1.1 1.7 1.1 2.9 0 4.1-2.5 5-4.9 5.3.4.3.7 1 .7 2v3.4c0 .3.2.6.7.5A10.6 10.6 0 0 0 12 1.5Z',
  mathematics: 'M18.5 7V4H5.8l7 8-7 8h12.7v-3',
  computing: 'M4 6h16v12H4z M8 10l2 2-2 2m5 0h3m-7 7h6m-3-3v3',
  earth:
    'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 0 1 19 0M3 12h18M12 2.5C6.5 8 6.5 16 12 21.5c5.5-5.5 5.5-13.5 0-19Z',
  medicine: 'M2 12h5l3-8 4.5 16 2.9-8H22',
  history: 'M2.5 9 12 3l9.5 6H2.5ZM5 12v5m4.6-5v5m4.8-5v5m4.6-5v5M2.5 20.5h19',
  society:
    'M15.5 18.5c0-3-2.9-5-6.5-5s-6.5 2-6.5 5M12.6 7.5a3.6 3.6 0 1 1-7.2 0 3.6 3.6 0 1 1 7.2 0ZM16 4.3c4.2.4 4.2 6 0 6.4m.9 3c3 .6 4.6 2.1 4.6 4.8',
  philosophy:
    'M8 18h8M9.5 21h5m-6.5-6c0-2-3.1-2.7-3.1-6a7.1 7.1 0 0 1 14.2 0c0 3.3-3.1 4-3.1 6ZM10 9l2 2 2-2m-2 2v4',
  arts: 'M12 2.5C6.5 2.5 2.5 6.5 2.5 12s4 9.5 9.5 9.5c3.5 0 3.7-2.3 2.2-4.2-1.3-1.9.2-3.6 2.3-3.6 3.4 0 5-2 5-4.1C21.5 6.2 17.6 2.5 12 2.5ZM7 12h.3m1.4-4 0.3 0m4.3-1h.3M17 9h.3',
  biology: 'M7 2c0 12 10 8 10 20M17 2c0 12-10 8-10 20M7.3 5h9.4M9 9h6m-6 6h6m-7.7 4h9.4',
}
const physics =
  '<ellipse cx="12" cy="12" rx="10.8" ry="4.2"/><ellipse transform="rotate(60 12 12)" cx="12" cy="12" rx="10.8" ry="4.2"/><ellipse transform="rotate(-60 12 12)" cx="12" cy="12" rx="10.8" ry="4.2"/><circle cx="12" cy="12" r=".85"/>'
export function icon(name, size = 18) {
  const style =
    name === 'github'
      ? 'fill="currentColor"'
      : 'fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"'
  const body =
    name === 'physics'
      ? physics
      : '<path d="' + (Object.hasOwn(paths, name) ? paths[name] : paths.network) + '"/>'
  return (
    '<svg width="' +
    size +
    '" height="' +
    size +
    '" viewBox="0 0 24 24" aria-hidden="true" ' +
    style +
    '>' +
    body +
    '</svg>'
  )
}
export function loadIcons() {
  for (const el of document.querySelectorAll('[data-icon]')) el.outerHTML = icon(el.dataset.icon)
}
