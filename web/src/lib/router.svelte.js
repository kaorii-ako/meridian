function parse() {
  const [path, q = ''] = location.hash.replace(/^#\/?/, '').split('?')
  const parts = path.split('/').filter(Boolean).map(decodeURIComponent)
  return { view: parts[0] || 'screener', arg: parts[1] || '', query: new URLSearchParams(q) }
}

export const route = $state(parse())

addEventListener('hashchange', () => {
  Object.assign(route, parse())
  window.scrollTo(0, 0)
})

export const href = (...parts) => '#/' + parts.map(encodeURIComponent).join('/')
export const stockHref = (k) => href('s', k)
export const go = (h) => (location.hash = h)
