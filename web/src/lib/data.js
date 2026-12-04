const BASE = `${import.meta.env.BASE_URL}data/`

// GitHub Pages serves .gz files as opaque bytes (no Content-Encoding), so we gunzip in the browser.
async function getGz(path) {
  const res = await fetch(BASE + path)
  if (!res.ok) throw new Error(`${res.status} loading ${path}`)
  const bytes = new Uint8Array(await res.arrayBuffer())
  if (bytes[0] !== 0x1f || bytes[1] !== 0x8b) return JSON.parse(new TextDecoder().decode(bytes))
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))
  return JSON.parse(await new Response(stream).text())
}

let indexP
export function loadIndex() {
  indexP ??= Promise.all([
    fetch(BASE + 'meta.json', { cache: 'no-cache' }).then((r) => r.json()),
    getGz('index.json.gz'),
  ]).then(([meta, idx]) => {
    const rows = idx.rows.map((r) => {
      const o = {}
      idx.cols.forEach((c, i) => (o[c] = r[i]))
      return o
    })
    const byKey = new Map(rows.map((r) => [r.k, r]))
    return { meta, rows, byKey }
  })
  indexP.catch(() => (indexP = undefined))
  return indexP
}

const fid = (k) => k.replace(':', '_')
export const loadTicker = (k) => getGz(`t/${fid(k)}.json.gz`)
export const loadIntraday = (k) => getGz(`i/${fid(k)}.json.gz`).catch(() => null)

export const SMAS = [10, 20, 50, 200]
export const exGroup = (x) => (x === 'NASDAQ' ? 'NASDAQ' : 'SET')
