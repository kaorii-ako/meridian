<script>
  import { loadTicker, loadIntraday, exGroup } from '../lib/data.js'
  import { href, stockHref } from '../lib/router.svelte.js'
  import { big, frac, pct, price, ratio, signed, tone, isNum, shortDate, ago } from '../lib/fmt.js'
  import Chart from './Chart.svelte'

  let { key, data } = $props()

  const row = $derived(data.byKey.get(key))
  let page = $state(null)
  let intra = $state(undefined)
  let error = $state('')
  let tab = $state('d')
  let shown = $state(JSON.parse(localStorage.getItem('meridian.smas') || 'null') ?? { 10: true, 20: true, 50: true, 200: true })
  let showAllDesc = $state(false)

  $effect(() => localStorage.setItem('meridian.smas', JSON.stringify(shown)))

  function load() {
    error = ''
    loadTicker(key).then((p) => (page = p)).catch((e) => (error = e.message))
  }
  load()

  $effect(() => {
    if (tab === 'i' && intra === undefined) loadIntraday(key).then((x) => (intra = x))
  })

  $effect(() => {
    if (row) document.title = `${row.s} ${price(row.p)} ${pct(row.cp, true)} · Meridian`
  })

  const peers = $derived(
    row ? data.rows.filter((r) => r.ind === row.ind && r.k !== row.k && exGroup(r.x) === exGroup(row.x) && !r.dl).sort((a, b) => (b.mc ?? 0) - (a.mc ?? 0)).slice(0, 8) : [],
  )

  const setNews = $derived(row && row.x !== 'NASDAQ' ? `https://www.set.or.th/en/market/product/stock/quote/${encodeURIComponent(row.s)}/news` : null)
  const setProfile = $derived(row && row.x !== 'NASDAQ' ? `https://www.set.or.th/en/market/product/stock/quote/${encodeURIComponent(row.s)}/company-profile/information` : null)
  const secLink = $derived(page?.cik ? `https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=${page.cik}&type=&dateb=&owner=include&count=40` : null)

  const volRatio = $derived(row && isNum(row.v) && row.v20 ? row.v / row.v20 : null)
  const rangePos = $derived(row && row.h52 > row.l52 ? Math.min(1, Math.max(0, (row.p - row.l52) / (row.h52 - row.l52))) : null)

  const NA = 'not available'
  const fund = $derived.by(() => {
    if (!row) return []
    const fc = row.fc && row.fc !== row.cur ? ` ${row.fc}` : ''
    return [
      ['Market cap', isNum(row.mc) ? `${big(row.mc)} ${row.cur}` : null],
      ['P/E (trailing)', isNum(row.pe) ? ratio(row.pe) : null],
      ['P/E (forward)', isNum(row.fpe) ? ratio(row.fpe) : null],
      ['EPS (TTM)', isNum(row.eps) ? price(row.eps) + fc : null],
      ['Dividend yield', isNum(row.dy) ? pct(row.dy) : null],
      ['Revenue (TTM)', isNum(row.rev) ? `${big(row.rev)} ${row.fc ?? ''}` : null],
      ['Net income (TTM)', isNum(row.ni) ? `${big(row.ni)} ${row.fc ?? ''}` : null],
      ['Gross margin', isNum(row.gm) ? frac(row.gm) : null],
      ['Operating margin', isNum(row.om) ? frac(row.om) : null],
      ['Net margin', isNum(row.nm) ? frac(row.nm) : null],
      ['Debt / equity', isNum(row.de) ? ratio(row.de) : null],
      ['Shares outstanding', isNum(row.sh) ? big(row.sh) : null],
    ]
  })
</script>

{#if !row}
  <div class="state">
    <p>No stock with key “{key}”.</p>
    <a class="btn" href={href('screener')}>Back to screener</a>
  </div>
{:else}
  <article class="stock">
    <header class="hd">
      <div class="id">
        <h1><span class="sym">{row.s}</span> <span class="name">{row.n}</span></h1>
        <p class="sub">
          {#if row.nt}<span lang="th">{row.nt}</span> · {/if}
          <a href={href('screener', row.x === 'NASDAQ' ? 'nasdaq' : 'set')}>{row.x}</a>
          · <a href={`${href('tree')}?open=${encodeURIComponent(exGroup(row.x) + '|' + row.sec)}`}>{row.sec}</a>
          · {row.ind}
          {#if row.e}<span class="tag">ETF</span>{/if}
          {#if row.dl}<span class="tag dl">Delisted{page?.delisted_on ? ` ${page.delisted_on}` : ''}</span>{/if}
        </p>
      </div>
      <div class="quote">
        <div class="px num">{price(row.p)} <span class="cur">{row.cur}</span></div>
        <div class={`chg num ${tone(row.cp)}`}>{signed(row.ch)} ({pct(row.cp, true)})</div>
        <div class="faint asof">Close {row.dt}</div>
      </div>
    </header>

    <dl class="stats">
      <div class="range">
        <dt>52-week range</dt>
        <dd class="num">
          <span>{price(row.l52)}</span>
          <span class="bar" aria-hidden="true">{#if rangePos != null}<span class="dot" style:left="{rangePos * 100}%"></span>{/if}</span>
          <span>{price(row.h52)}</span>
        </dd>
      </div>
      <div>
        <dt>Volume</dt>
        <dd class="num">{big(row.v)}</dd>
      </div>
      <div>
        <dt>20-day avg volume</dt>
        <dd class="num">{big(row.v20)}</dd>
      </div>
      <div>
        <dt>Volume vs average</dt>
        <dd class={`num ${volRatio >= 1.5 ? 'hot' : ''}`}>{isNum(volRatio) ? ratio(volRatio) + '×' : '—'}</dd>
      </div>
      {#each [10, 20, 50, 200] as n}
        <div>
          <dt>vs SMA{n}</dt>
          <dd class={`num ${tone(row['d' + n])}`}>{pct(row['d' + n], true)}</dd>
        </div>
      {/each}
    </dl>

    <section class="panel chartp">
      <div class="tabs" role="tablist" aria-label="Chart interval">
        <button role="tab" aria-selected={tab === 'd'} onclick={() => (tab = 'd')}>Daily</button>
        <button role="tab" aria-selected={tab === 'i'} onclick={() => (tab = 'i')}>10 min</button>
        <span class="faint note">{tab === 'd' ? 'Full history, split/dividend-adjusted' : 'Last ~30 sessions, exchange local time'}</span>
      </div>
      {#if error}
        <div class="state"><p>Couldn't load chart data: {error}</p><button class="btn" onclick={load}>Try again</button></div>
      {:else if !page}
        <div class="skeleton chart-sk"></div>
      {:else if tab === 'd'}
        <Chart series={page.d} bind:shown />
      {:else if intra === undefined}
        <div class="skeleton chart-sk"></div>
      {:else if intra === null || !intra.t.length}
        <div class="state chart-sk"><p>No intraday data for this stock.</p></div>
      {:else}
        <Chart series={intra} intraday bind:shown />
      {/if}
    </section>

    <div class="grid">
      <section class="panel fund">
        <div class="ph">
          <h2 class="h2">Fundamentals</h2>
          {#if page}
            <span class="faint src">
              {page.src.fin}{page.src.period_end ? `, TTM to ${page.src.period_end}` : ''}{page.info_at ? ` · Yahoo profile ${shortDate(page.info_at)}` : ''}
            </span>
          {/if}
        </div>
        <dl class="kv">
          {#each fund as [k, v]}
            <div><dt>{k}</dt><dd class={v == null ? 'na' : 'num'}>{v ?? NA}</dd></div>
          {/each}
          <div><dt>Sector</dt><dd>{row.sec}</dd></div>
          <div><dt>Industry</dt><dd>{row.ind}</dd></div>
          {#if row.si}<div><dt>SET industry / sector</dt><dd>{row.si} / {row.ss ?? NA}</dd></div>{/if}
        </dl>
        {#if page?.desc}
          <p class={`desc ${showAllDesc ? 'open' : ''}`}>{page.desc}</p>
          {#if page.desc.length > 320}
            <button class="btn ghost more" onclick={() => (showAllDesc = !showAllDesc)}>{showAllDesc ? 'Show less' : 'Show more'}</button>
          {/if}
        {:else if page}
          <p class="na">Description not available.</p>
        {/if}
        {#if page?.web}<p class="links"><a href={page.web} rel="noopener" target="_blank">{page.web.replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '')}</a></p>{/if}
      </section>

      <section class="panel side">
        <div class="ph"><h2 class="h2">{row.x === 'NASDAQ' ? 'SEC filings' : 'Announcements'}</h2></div>
        {#if row.x !== 'NASDAQ'}
          <p class="muted">SET company announcements are published on the SET website.</p>
          <p class="links">
            <a href={setNews} rel="noopener" target="_blank">News and announcements on set.or.th</a><br />
            <a href={setProfile} rel="noopener" target="_blank">Company profile on set.or.th</a>
          </p>
        {:else if !page}
          <div class="skeleton" style="height:120px"></div>
        {:else if page.filings?.length}
          <ul class="filings">
            {#each page.filings as fl}
              <li>
                <span class="form">{fl.form}</span>
                <a href={fl.url} rel="noopener" target="_blank">{fl.desc && fl.desc !== `FORM ${fl.form}` ? fl.desc : `Form ${fl.form}`}</a>
                <span class="faint num">{fl.date}</span>
              </li>
            {/each}
          </ul>
          {#if secLink}<p class="links"><a href={secLink} rel="noopener" target="_blank">All filings on EDGAR</a></p>{/if}
        {:else}
          <p class="na">No 10-K, 10-Q or 8-K filings found{page.cik ? '' : ' (no SEC registration matched this ticker)'}.</p>
          {#if secLink}<p class="links"><a href={secLink} rel="noopener" target="_blank">Filings on EDGAR</a></p>{/if}
        {/if}

        <div class="ph news-h"><h2 class="h2">News</h2></div>
        {#if !page}
          <div class="skeleton" style="height:120px"></div>
        {:else if page.news.length}
          <ul class="news">
            {#each page.news as n}
              <li>
                <a href={n.url} rel="noopener" target="_blank">{n.title}</a>
                <span class="faint">{n.src ?? ''}{n.date ? ` · ${shortDate(n.date)}` : ''}</span>
              </li>
            {/each}
          </ul>
          <p class="faint fine">Headlines from Yahoo Finance; some may mention this stock only in passing.</p>
        {:else}
          <p class="na">No recent news.</p>
        {/if}
      </section>
    </div>

    {#if peers.length}
      <section class="panel peers">
        <div class="ph"><h2 class="h2">Same industry</h2><span class="faint src">{row.ind}</span></div>
        <div class="peer-list">
          {#each peers as p}
            <a href={stockHref(p.k)} class="peer">
              <b>{p.s}</b>
              <span class="faint pn">{p.n}</span>
              <span class={`num ${tone(p.cp)}`}>{pct(p.cp, true)}</span>
            </a>
          {/each}
        </div>
      </section>
    {/if}

    <p class="faint gen">Data as of {row.dt} close · generated {ago(data.meta.generated)}</p>
  </article>
{/if}

<style>
  .stock { max-width: 1280px; margin: 0 auto; padding: 16px; display: grid; gap: 14px; }
  .state { padding: 40px 16px; text-align: center; color: var(--text-2); display: grid; justify-items: center; gap: 10px; }
  .hd { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; }
  h1 { margin: 0; font-size: var(--fs-xl); font-weight: 650; letter-spacing: -0.015em; line-height: 1.2; }
  .sym { font-weight: 700; }
  .name { color: var(--text-2); font-weight: 500; }
  .sub { margin: 4px 0 0; color: var(--text-2); display: flex; flex-wrap: wrap; align-items: center; gap: 0 6px; }
  .tag { font-size: var(--fs-xs); font-weight: 600; padding: 1px 6px; border-radius: 4px; background: var(--bg-3); color: var(--text-2); }
  .tag.dl { background: oklch(0.7 0.17 25 / 0.18); color: var(--down); }
  .quote { text-align: right; }
  .px { font-size: var(--fs-2xl); font-weight: 650; letter-spacing: -0.02em; line-height: 1.1; }
  .cur { font-size: var(--fs-md); color: var(--text-3); font-weight: 500; letter-spacing: 0; }
  .chg { font-size: var(--fs-lg); font-weight: 550; }
  .asof { font-size: var(--fs-xs); margin-top: 2px; }

  .stats {
    margin: 0; display: grid; grid-template-columns: 1.8fr repeat(7, 1fr); gap: 1px;
    background: var(--line-soft); border: 1px solid var(--line-soft); border-radius: 8px; overflow: hidden;
  }
  .stats > div { background: var(--bg-1); padding: 8px 10px; min-width: 0; }
  .stats dt { font-size: var(--fs-xs); color: var(--text-3); }
  .stats dd { margin: 2px 0 0; font-weight: 550; white-space: nowrap; }
  .range dd { display: flex; align-items: center; gap: 8px; }
  .bar { position: relative; flex: 1; height: 4px; border-radius: 2px; background: var(--bg-3); min-width: 40px; }
  .dot { position: absolute; top: 50%; width: 10px; height: 10px; margin: -5px 0 0 -5px; border-radius: 50%; background: var(--text); box-shadow: 0 0 0 2px var(--bg-1); }
  .hot { color: var(--warn); }

  .chartp { overflow: hidden; }
  .tabs { display: flex; align-items: center; gap: 2px; padding: 6px 8px; border-bottom: 1px solid var(--line-soft); }
  .tabs button {
    height: 26px; padding: 0 12px; border: 0; border-radius: var(--r); background: transparent;
    color: var(--text-2); cursor: pointer; font-weight: 550; transition: background-color 150ms ease, color 150ms ease;
  }
  .tabs button:hover { color: var(--text); }
  .tabs button[aria-selected='true'] { background: var(--bg-3); color: var(--text); }
  .note { margin-left: auto; font-size: var(--fs-xs); }
  .chart-sk { height: clamp(360px, 62dvh, 620px); border-radius: 0; display: grid; place-items: center; }

  .grid { display: grid; grid-template-columns: 1.25fr 1fr; gap: 14px; align-items: start; }
  .panel { padding: 12px 14px; }
  .chartp.panel { padding: 0; }
  .ph { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; margin-bottom: 8px; }
  .src { font-size: var(--fs-xs); }
  .kv { margin: 0; display: grid; grid-template-columns: 1fr 1fr; gap: 0 20px; }
  .kv > div { display: flex; justify-content: space-between; gap: 12px; padding: 5px 0; border-bottom: 1px solid var(--line-soft); min-width: 0; }
  .kv dt { color: var(--text-2); white-space: nowrap; }
  .kv dd { margin: 0; text-align: right; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .desc {
    margin: 12px 0 0; color: var(--text-2); max-width: 75ch; line-height: 1.55;
    display: -webkit-box; -webkit-line-clamp: 4; line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden;
  }
  .desc.open { display: block; }
  .more { margin-top: 4px; padding: 0; height: auto; }
  .links { margin: 10px 0 0; line-height: 1.8; }

  .filings, .news { list-style: none; margin: 0; padding: 0; }
  .filings li { display: grid; grid-template-columns: 46px 1fr auto; gap: 8px; padding: 5px 0; border-bottom: 1px solid var(--line-soft); align-items: baseline; }
  .filings a { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .form { font-size: var(--fs-xs); font-weight: 650; color: var(--text-2); }
  .news li { display: flex; flex-direction: column; padding: 6px 0; border-bottom: 1px solid var(--line-soft); }
  .news li span { font-size: var(--fs-xs); margin-top: 1px; }
  .news-h { margin-top: 16px; }
  .fine { font-size: var(--fs-xs); margin: 8px 0 0; }

  .peer-list { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 6px; }
  .peer {
    display: grid; grid-template-columns: auto 1fr auto; gap: 8px; align-items: baseline;
    padding: 6px 8px; border-radius: var(--r); background: var(--bg-2); color: var(--text);
    transition: background-color 150ms ease;
  }
  .peer:hover { background: var(--bg-3); text-decoration: none; }
  .pn { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: var(--fs-sm); }
  .gen { font-size: var(--fs-xs); margin: 0; }

  @media (max-width: 1000px) {
    .stats { grid-template-columns: repeat(4, 1fr); }
    .range { grid-column: span 2; }
    .grid { grid-template-columns: 1fr; }
  }
  @media (max-width: 760px) {
    .stock { padding: 10px 8px; gap: 10px; }
    .stats { grid-template-columns: repeat(2, 1fr); }
    .range { grid-column: 1 / -1; }
    .kv { grid-template-columns: 1fr; }
    .quote { text-align: left; }
    .note { display: none; }
  }
</style>
