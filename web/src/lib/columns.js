import { big, frac, int, pct, price, ratio, signed, tone, isNum } from './fmt.js'

const pctTone = (v) => tone(v)

// money: value is in the row's price currency (cur), or financial currency (fc) for statement items.
export const COLUMNS = [
  { k: 's', label: 'Ticker', w: 84, text: true, fixed: true },
  { k: 'n', label: 'Company', w: 220, text: true },
  { k: 'x', label: 'Exch', w: 76, text: true },
  { k: 'sec', label: 'Sector', w: 150, text: true },
  { k: 'ind', label: 'Industry', w: 190, text: true },
  { k: 'ss', label: 'SET sector', w: 160, text: true, off: true },
  { k: 'cur', label: 'Cur', w: 48, text: true },
  { k: 'p', label: 'Price', w: 84, f: price, money: 'p' },
  { k: 'ch', label: 'Chg', w: 74, f: signed, tone: pctTone, money: 'p' },
  { k: 'cp', label: 'Chg %', w: 74, f: (v) => pct(v, true), tone: pctTone },
  { k: 'v', label: 'Volume', w: 84, f: big },
  { k: 'rv', label: 'Vol/Avg20', w: 80, f: (v) => (isNum(v) ? ratio(v) + '×' : '—') },
  { k: 'mc', label: 'Mkt cap', w: 88, f: big, money: 'p' },
  { k: 'pe', label: 'P/E', w: 64, f: ratio },
  { k: 'fpe', label: 'Fwd P/E', w: 70, f: ratio },
  { k: 'eps', label: 'EPS', w: 70, f: price, off: true },
  { k: 'dy', label: 'Div yld', w: 70, f: (v) => pct(v) },
  { k: 'rev', label: 'Revenue', w: 88, f: big, money: 'f' },
  { k: 'ni', label: 'Net income', w: 92, f: big, tone: pctTone, money: 'f' },
  { k: 'gm', label: 'Gross mgn', w: 80, f: frac, off: true },
  { k: 'om', label: 'Op mgn', w: 74, f: frac, off: true },
  { k: 'nm', label: 'Net mgn', w: 74, f: frac },
  { k: 'de', label: 'Debt/Eq', w: 70, f: ratio, off: true },
  { k: 'sh', label: 'Shares', w: 84, f: big, off: true },
  { k: 'h52', label: '52w high', w: 80, f: price, money: 'p', off: true },
  { k: 'l52', label: '52w low', w: 80, f: price, money: 'p', off: true },
  { k: 'r52', label: 'In 52w range', w: 92, f: (v) => (isNum(v) ? int(v * 100) + '%' : '—') },
  { k: 'd10', label: 'vs SMA10', w: 76, f: (v) => pct(v, true), tone: pctTone, off: true },
  { k: 'd20', label: 'vs SMA20', w: 76, f: (v) => pct(v, true), tone: pctTone, off: true },
  { k: 'd50', label: 'vs SMA50', w: 76, f: (v) => pct(v, true), tone: pctTone },
  { k: 'd200', label: 'vs SMA200', w: 80, f: (v) => pct(v, true), tone: pctTone },
  { k: 's10', label: 'SMA10', w: 76, f: price, money: 'p', off: true },
  { k: 's20', label: 'SMA20', w: 76, f: price, money: 'p', off: true },
  { k: 's50', label: 'SMA50', w: 76, f: price, money: 'p', off: true },
  { k: 's200', label: 'SMA200', w: 76, f: price, money: 'p', off: true },
  { k: 'dt', label: 'Last bar', w: 88, text: true, off: true },
]

export const DEFAULT_COLS = COLUMNS.filter((c) => !c.off).map((c) => c.k)

export function derive(r) {
  r.rv = isNum(r.v) && r.v20 ? r.v / r.v20 : null
  r.r52 = isNum(r.p) && r.h52 > r.l52 ? (r.p - r.l52) / (r.h52 - r.l52) : null
  for (const n of [10, 20, 50, 200]) r['d' + n] = isNum(r.p) && r['s' + n] ? (r.p / r['s' + n] - 1) * 100 : null
  r.hay = `${r.s} ${r.n ?? ''} ${r.nt ?? ''}`
  return r
}

export function toUsd(r, usdthb) {
  if (r.cur !== 'THB' || !usdthb) return r
  const o = { ...r, cur: 'USD' }
  for (const c of COLUMNS) {
    if (c.money === 'p' || (c.money === 'f' && r.fc === 'THB')) o[c.k] = isNum(r[c.k]) ? r[c.k] / usdthb : r[c.k]
  }
  if (r.fc === 'THB') o.fc = 'USD'
  return o
}
