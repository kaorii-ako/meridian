const nf = (d) => new Intl.NumberFormat('en-US', { minimumFractionDigits: d, maximumFractionDigits: d })
const n0 = nf(0), n2 = nf(2), n4 = nf(4)

export const isNum = (v) => typeof v === 'number' && Number.isFinite(v)

export function price(v) {
  if (!isNum(v)) return '—'
  return Math.abs(v) < 0.1 && v !== 0 ? n4.format(v) : n2.format(v)
}

export function big(v) {
  if (!isNum(v)) return '—'
  const a = Math.abs(v)
  if (a >= 1e12) return n2.format(v / 1e12) + 'T'
  if (a >= 1e9) return n2.format(v / 1e9) + 'B'
  if (a >= 1e6) return n2.format(v / 1e6) + 'M'
  if (a >= 1e3) return n2.format(v / 1e3) + 'K'
  return n0.format(v)
}

export const int = (v) => (isNum(v) ? n0.format(v) : '—')
export const ratio = (v) => (isNum(v) ? n2.format(v) : '—')
export const pct = (v, signed = false) => (isNum(v) ? (signed && v > 0 ? '+' : '') + n2.format(v) + '%' : '—')
export const frac = (v) => (isNum(v) ? n2.format(v * 100) + '%' : '—')
export const signed = (v) => (isNum(v) ? (v > 0 ? '+' : '') + price(v) : '—')
export const tone = (v) => (!isNum(v) || v === 0 ? '' : v > 0 ? 'up' : 'down')

export function asOf(meta) {
  if (!meta) return ''
  const a = meta.as_of || {}
  return Object.entries(a).map(([k, v]) => `${k} ${v}`).join(' · ')
}

export function ago(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return d.toLocaleString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', timeZoneName: 'short' })
}

export const shortDate = (iso) =>
  iso ? new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : ''
