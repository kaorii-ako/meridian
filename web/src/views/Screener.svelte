<script>
  import { COLUMNS, DEFAULT_COLS, toUsd } from '../lib/columns.js'
  import { route, href, stockHref, go } from '../lib/router.svelte.js'
  import { isNum, ratio } from '../lib/fmt.js'
  import { SMAS } from '../lib/data.js'
  import Menu from './Menu.svelte'

  let { data } = $props()

  const ROW = 30
  const EXCH = [
    { id: 'all', label: 'All' },
    { id: 'nasdaq', label: 'NASDAQ' },
    { id: 'set', label: 'SET + mai' },
  ]
  const CROSSES = [
    ['10', '20'], ['20', '50'], ['50', '200'],
  ]
  const blankFilters = () => ({
    type: 'stocks', delisted: false, sector: '', industry: '', mcMin: '', mcMax: '', peMin: '', peMax: '',
    dyMin: '', cpMin: '', cpMax: '', sma: { 10: '', 20: '', 50: '', 200: '' }, cross: '',
  })

  const saved = JSON.parse(localStorage.getItem('meridian.screener') || 'null')
  let f = $state({ ...blankFilters(), ...(saved?.f ?? {}) })
  let cols = $state(saved?.cols?.filter((k) => COLUMNS.some((c) => c.k === k)) ?? [...DEFAULT_COLS])
  let sort = $state(saved?.sort ?? { k: 'mc', dir: -1 })
  let usd = $state(saved?.usd ?? false)
  let presets = $state(JSON.parse(localStorage.getItem('meridian.presets') || '{}'))
  let showFilters = $state(typeof matchMedia !== 'undefined' ? !matchMedia('(max-width: 760px)').matches : true)

  $effect(() => {
    localStorage.setItem('meridian.screener', JSON.stringify({ f: $state.snapshot(f), cols, sort, usd }))
  })

  const ex = $derived(EXCH.some((e) => e.id === route.arg) ? route.arg : 'all')
  const convert = $derived(ex === 'all' && usd)

  const inEx = $derived(
    data.rows.filter((r) => (ex === 'all' ? true : ex === 'nasdaq' ? r.x === 'NASDAQ' : r.x !== 'NASDAQ')),
  )
  const sectors = $derived([...new Set(inEx.map((r) => r.sec))].sort())
  const industries = $derived([...new Set(inEx.filter((r) => !f.sector || r.sec === f.sector).map((r) => r.ind))].sort())

  const num = (v) => (v === '' || v == null ? null : Number(v))
  const within = (v, lo, hi) => (lo == null || (isNum(v) && v >= lo)) && (hi == null || (isNum(v) && v <= hi))

  const filtered = $derived.by(() => {
    const mcMin = num(f.mcMin), mcMax = num(f.mcMax), peMin = num(f.peMin), peMax = num(f.peMax)
    const dyMin = num(f.dyMin), cpMin = num(f.cpMin), cpMax = num(f.cpMax)
    const smaRules = SMAS.filter((n) => f.sma[n]).map((n) => [n, f.sma[n]])
    const [ca, cb] = f.cross ? f.cross.replace(/^!/, '').split('>') : []
    const cneg = f.cross.startsWith('!')
    const fx = data.meta.usdthb
    const out = []
    for (const raw of inEx) {
      if (f.type === 'stocks' && raw.e) continue
      if (f.type === 'etf' && !raw.e) continue
      if (!f.delisted && raw.dl) continue
      if (f.sector && raw.sec !== f.sector) continue
      if (f.industry && raw.ind !== f.industry) continue
      const r = convert ? toUsd(raw, fx) : raw
      if ((mcMin != null || mcMax != null) && !within(r.mc, mcMin && mcMin * 1e6, mcMax && mcMax * 1e6)) continue
      if (!within(r.pe, peMin, peMax)) continue
      if (dyMin != null && !(isNum(r.dy) && r.dy >= dyMin)) continue
      if (!within(r.cp, cpMin, cpMax)) continue
      let ok = true
      for (const [n, dir] of smaRules) {
        const s = r['s' + n]
        if (!isNum(s) || !isNum(r.p) || (dir === 'above' ? r.p <= s : r.p >= s)) { ok = false; break }
      }
      if (!ok) continue
      if (ca) {
        const a = r['s' + ca], b = r['s' + cb]
        if (!isNum(a) || !isNum(b) || (cneg ? a >= b : a <= b)) continue
      }
      out.push(r)
    }
    const { k, dir } = sort
    const col = COLUMNS.find((c) => c.k === k)
    out.sort((a, b) => {
      const x = a[k], y = b[k]
      const xn = x == null || x === '', yn = y == null || y === ''
      if (xn || yn) return xn - yn
      return col?.text ? String(x).localeCompare(String(y)) * dir : (x - y) * dir
    })
    return out
  })

  const visibleCols = $derived(COLUMNS.filter((c) => cols.includes(c.k) || c.fixed))
  const totalW = $derived(visibleCols.reduce((s, c) => s + c.w, 0))

  let scroller = $state()
  let scrollTop = $state(0)
  let viewH = $state(600)
  const start = $derived(Math.max(0, Math.floor(scrollTop / ROW) - 8))
  const end = $derived(Math.min(filtered.length, Math.ceil((scrollTop + viewH) / ROW) + 8))
  const slice = $derived(filtered.slice(start, end))

  $effect(() => {
    filtered
    if (scroller) scroller.scrollTop = 0
  })

  function setSort(k) {
    sort = sort.k === k ? { k, dir: -sort.dir } : { k, dir: COLUMNS.find((c) => c.k === k)?.text ? 1 : -1 }
  }

  function toggleCol(k) {
    cols = cols.includes(k) ? cols.filter((c) => c !== k) : COLUMNS.filter((c) => cols.includes(c.k) || c.k === k).map((c) => c.k)
  }

  const activeCount = $derived(
    ['sector', 'industry', 'mcMin', 'mcMax', 'peMin', 'peMax', 'dyMin', 'cpMin', 'cpMax', 'cross'].filter((k) => f[k] !== '').length +
      SMAS.filter((n) => f.sma[n]).length,
  )

  function reset() {
    const keep = { type: f.type, delisted: f.delisted }
    f = { ...blankFilters(), ...keep }
  }

  let presetName = $state('')
  function savePreset() {
    const name = presetName.trim()
    if (!name) return
    presets = { ...presets, [name]: { f: $state.snapshot(f), cols: [...cols], sort: { ...sort }, ex } }
    localStorage.setItem('meridian.presets', JSON.stringify(presets))
    presetName = ''
  }
  function applyPreset(name) {
    const p = presets[name]
    if (!p) return
    f = { ...blankFilters(), ...p.f }
    cols = [...p.cols]
    sort = { ...p.sort }
    if (p.ex && p.ex !== ex) go(href('screener', p.ex))
  }
  function deletePreset(name) {
    const { [name]: _, ...rest } = presets
    presets = rest
    localStorage.setItem('meridian.presets', JSON.stringify(presets))
  }

  function exportCsv() {
    const cs = visibleCols
    const head = [...cs.map((c) => c.label), 'Currency', 'Financials currency']
    const esc = (v) => (v == null ? '' : /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v))
    const lines = [head.map(esc).join(',')]
    for (const r of filtered) lines.push([...cs.map((c) => r[c.k]), r.cur, r.fc].map(esc).join(','))
    const blob = new Blob(['﻿' + lines.join('\n')], { type: 'text/csv;charset=utf-8' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `meridian-${ex}-${data.meta.generated.slice(0, 10)}.csv`
    a.click()
    URL.revokeObjectURL(a.href)
  }

  function cellText(c, r) {
    const v = r[c.k]
    if (c.text) return v ?? '—'
    return c.f(v)
  }
</script>

<section class="screener">
  <div class="bar">
    <div class="seg" role="group" aria-label="Exchange">
      {#each EXCH as e}
        <button aria-pressed={ex === e.id} onclick={() => go(href('screener', e.id))}>{e.label}</button>
      {/each}
    </div>
    <div class="seg" role="group" aria-label="Security type">
      {#each [['stocks', 'Stocks'], ['etf', 'ETFs'], ['all', 'Both']] as [id, label]}
        <button aria-pressed={f.type === id} onclick={() => (f.type = id)}>{label}</button>
      {/each}
    </div>
    {#if ex === 'all'}
      <label class="check" title={`USD/THB ${ratio(data.meta.usdthb)}`}>
        <input type="checkbox" bind:checked={usd} disabled={!data.meta.usdthb} />
        Show THB in USD
      </label>
    {/if}
    <span class="count num">{filtered.length.toLocaleString()} <span class="faint">of {inEx.length.toLocaleString()}</span></span>
    <div class="spacer"></div>
    <button class={`btn ${showFilters ? 'on' : ''}`} onclick={() => (showFilters = !showFilters)} aria-expanded={showFilters}>
      Filters{#if activeCount}<span class="badge num">{activeCount}</span>{/if}
    </button>
    <Menu label="Columns">
      <div class="cols">
        {#each COLUMNS.filter((c) => !c.fixed) as c}
          <label><input type="checkbox" checked={cols.includes(c.k)} onchange={() => toggleCol(c.k)} />{c.label}</label>
        {/each}
      </div>
      <button class="btn ghost" onclick={() => (cols = [...DEFAULT_COLS])}>Reset columns</button>
    </Menu>
    <Menu label="Presets">
      <form class="preset-new" onsubmit={(e) => { e.preventDefault(); savePreset() }}>
        <input class="field" placeholder="Name this screen" bind:value={presetName} aria-label="Preset name" />
        <button class="btn" disabled={!presetName.trim()}>Save</button>
      </form>
      {#each Object.keys(presets) as name}
        <div class="preset">
          <button class="btn ghost" onclick={() => applyPreset(name)}>{name}</button>
          <button class="btn ghost del" aria-label={`Delete preset ${name}`} onclick={() => deletePreset(name)}>
            <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 3l6 6M9 3l-6 6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" /></svg>
          </button>
        </div>
      {:else}
        <p class="faint hint">Saved screens stay in this browser.</p>
      {/each}
    </Menu>
    <button class="btn" onclick={exportCsv} disabled={!filtered.length}>
      <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M6 1.5v6m0 0L3.5 5M6 7.5 8.5 5M2 10.5h8" stroke="currentColor" stroke-width="1.4" fill="none" stroke-linecap="round" stroke-linejoin="round" /></svg>
      CSV
    </button>
  </div>

  {#if showFilters}
    <div class="filters">
      <label><span class="label">Sector</span>
        <select class="field" bind:value={f.sector} onchange={() => (f.industry = '')}>
          <option value="">Any</option>
          {#each sectors as s}<option>{s}</option>{/each}
        </select>
      </label>
      <label><span class="label">Industry</span>
        <select class="field" bind:value={f.industry}>
          <option value="">Any</option>
          {#each industries as s}<option>{s}</option>{/each}
        </select>
      </label>
      <fieldset><legend class="label">Mkt cap (M{convert ? ' USD' : ', own cur.'})</legend>
        <input class="field" inputmode="decimal" placeholder="Min" bind:value={f.mcMin} aria-label="Market cap minimum, millions" />
        <input class="field" inputmode="decimal" placeholder="Max" bind:value={f.mcMax} aria-label="Market cap maximum, millions" />
      </fieldset>
      <fieldset><legend class="label">P/E</legend>
        <input class="field" inputmode="decimal" placeholder="Min" bind:value={f.peMin} aria-label="P/E minimum" />
        <input class="field" inputmode="decimal" placeholder="Max" bind:value={f.peMax} aria-label="P/E maximum" />
      </fieldset>
      <label><span class="label">Div yield ≥ %</span>
        <input class="field" inputmode="decimal" placeholder="Any" bind:value={f.dyMin} />
      </label>
      <fieldset><legend class="label">Change %</legend>
        <input class="field" inputmode="decimal" placeholder="Min" bind:value={f.cpMin} aria-label="Change percent minimum" />
        <input class="field" inputmode="decimal" placeholder="Max" bind:value={f.cpMax} aria-label="Change percent maximum" />
      </fieldset>
      {#each SMAS as n}
        <label><span class="label">Price vs SMA{n}</span>
          <select class="field" bind:value={f.sma[n]}>
            <option value="">Any</option>
            <option value="above">Above</option>
            <option value="below">Below</option>
          </select>
        </label>
      {/each}
      <label><span class="label">SMA cross</span>
        <select class="field" bind:value={f.cross}>
          <option value="">Any</option>
          {#each CROSSES as [a, b]}
            <option value={`${a}>${b}`}>SMA{a} above SMA{b}</option>
            <option value={`!${a}>${b}`}>SMA{a} below SMA{b}</option>
          {/each}
        </select>
      </label>
      <label class="check"><input type="checkbox" bind:checked={f.delisted} /> Include delisted</label>
      <button class="btn ghost" onclick={reset} disabled={!activeCount}>Clear filters</button>
    </div>
  {/if}

  <div class="table" bind:this={scroller} bind:clientHeight={viewH} onscroll={(e) => (scrollTop = e.currentTarget.scrollTop)} role="grid" aria-rowcount={filtered.length + 1}>
    <div class="head" style:width="{totalW}px" role="row">
      {#each visibleCols as c}
        <button
          role="columnheader"
          class:text={c.text}
          class:fixed={c.fixed}
          style:width="{c.w}px"
          aria-sort={sort.k === c.k ? (sort.dir > 0 ? 'ascending' : 'descending') : 'none'}
          onclick={() => setSort(c.k)}
        >
          {c.label}{#if sort.k === c.k}<span class="arrow" aria-hidden="true">{sort.dir > 0 ? '↑' : '↓'}</span>{/if}
        </button>
      {/each}
    </div>
    <div class="body" style:height="{filtered.length * ROW}px" style:width="{totalW}px">
      {#each slice as r, i (r.k)}
        <a class="row" href={stockHref(r.k)} style:transform="translateY({(start + i) * ROW}px)" role="row" aria-rowindex={start + i + 2}>
          {#each visibleCols as c}
            <span
              role="gridcell"
              class={`cell ${c.text ? 'text' : 'num'} ${c.tone ? c.tone(r[c.k]) : ''} ${c.fixed ? 'fixed' : ''}`}
              style:width="{c.w}px"
              title={c.k === 'n' ? (r.nt ? `${r.n}\n${r.nt}` : r.n) : undefined}
            >
              {#if c.k === 's'}
                <b>{r.s}</b>{#if r.e}<i class="tag">ETF</i>{/if}{#if r.dl}<i class="tag dl">DL</i>{/if}
              {:else if c.k === 'x' && r.x === 'mai'}mai
              {:else}{cellText(c, r)}{/if}
            </span>
          {/each}
        </a>
      {/each}
    </div>
    {#if !filtered.length}
      <div class="empty">
        <p>No stocks match these filters.</p>
        <button class="btn" onclick={reset}>Clear filters</button>
      </div>
    {/if}
  </div>
</section>

<style>
  .screener { padding: 12px 16px 0; }
  .bar { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 10px; }
  .spacer { flex: 1; }
  .count { color: var(--text); font-size: var(--fs-sm); }
  .check { display: inline-flex; align-items: center; gap: 6px; color: var(--text-2); cursor: pointer; white-space: nowrap; }
  .badge { background: var(--accent); color: var(--bg); border-radius: 9px; padding: 0 6px; font-size: var(--fs-xs); font-weight: 650; line-height: 16px; }

  .filters {
    display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px 12px; align-items: end;
    padding: 10px 12px; margin-bottom: 10px;
    background: var(--bg-1); border: 1px solid var(--line-soft); border-radius: 8px;
  }
  .filters label, .filters fieldset { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
  .filters fieldset { border: 0; padding: 0; margin: 0; display: grid; grid-template-columns: 1fr 1fr; gap: 4px; }
  .filters fieldset legend { padding: 0; margin-bottom: 3px; grid-column: 1 / -1; }
  .filters .check { flex-direction: row; height: 28px; }

  .cols { display: grid; grid-template-columns: 1fr 1fr; gap: 2px 12px; margin-bottom: 6px; }
  .cols label { display: flex; align-items: center; gap: 6px; padding: 3px 0; white-space: nowrap; cursor: pointer; }
  .preset-new { display: flex; gap: 6px; margin-bottom: 6px; }
  .preset { display: flex; justify-content: space-between; }
  .preset .btn:first-child { flex: 1; justify-content: flex-start; }
  .hint { margin: 4px 2px; font-size: var(--fs-sm); }

  .table {
    position: relative; overflow: auto; height: calc(100dvh - var(--header) - 72px); min-height: 360px;
    border: 1px solid var(--line-soft); border-radius: 8px; background: var(--bg);
    overscroll-behavior: contain;
  }
  .head {
    position: sticky; top: 0; z-index: 3; display: flex; height: 32px;
    background: var(--bg-1); border-bottom: 1px solid var(--line);
  }
  .head button {
    flex: none; display: flex; align-items: center; justify-content: flex-end; gap: 3px;
    padding: 0 8px; border: 0; background: transparent; color: var(--text-2);
    font-size: var(--fs-sm); font-weight: 550; cursor: pointer; white-space: nowrap;
  }
  .head button.text { justify-content: flex-start; }
  .head button:hover { color: var(--text); }
  .head button[aria-sort='ascending'], .head button[aria-sort='descending'] { color: var(--text); }
  .arrow { color: var(--accent); }
  .head .fixed { position: sticky; left: 0; z-index: 4; background: var(--bg-1); }

  .body { position: relative; }
  .row {
    position: absolute; top: 0; left: 0; display: flex; height: 30px; width: 100%;
    color: var(--text); border-bottom: 1px solid var(--line-soft);
  }
  .row:hover { text-decoration: none; background: var(--bg-1); }
  .row:hover .fixed { background: var(--bg-1); }
  .row:focus-visible { outline-offset: -2px; }
  .cell {
    flex: none; display: flex; align-items: center; justify-content: flex-end;
    padding: 0 8px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis;
  }
  .cell.text { justify-content: flex-start; display: block; line-height: 30px; }
  .cell.fixed { position: sticky; left: 0; z-index: 1; background: var(--bg); gap: 5px; display: flex; }
  .cell b { font-weight: 600; }
  .tag {
    font-style: normal; font-size: 9.5px; font-weight: 650; letter-spacing: 0.02em;
    padding: 0 4px; border-radius: 3px; background: var(--bg-3); color: var(--text-2); line-height: 15px;
  }
  .tag.dl { background: oklch(0.7 0.17 25 / 0.18); color: var(--down); }
  .empty { position: absolute; inset: 60px 0 auto; text-align: center; color: var(--text-2); }

  @media (max-width: 760px) {
    .screener { padding: 8px 8px 0; }
    .filters { grid-template-columns: 1fr 1fr; }
    .table { height: calc(100dvh - 160px); }
  }
</style>
