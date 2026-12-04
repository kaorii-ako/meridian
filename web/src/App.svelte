<script>
  import { loadIndex } from './lib/data.js'
  import { derive } from './lib/columns.js'
  import { route, href } from './lib/router.svelte.js'
  import { ago } from './lib/fmt.js'
  import Search from './views/Search.svelte'
  import Screener from './views/Screener.svelte'
  import Stock from './views/Stock.svelte'
  import Tree from './views/Tree.svelte'
  import Heatmap from './views/Heatmap.svelte'

  let data = $state(null)
  let error = $state('')

  function load() {
    error = ''
    loadIndex()
      .then((d) => {
        d.rows.forEach(derive)
        data = d
      })
      .catch((e) => (error = e.message))
  }
  load()

  const NAV = [
    { view: 'screener', label: 'Screener', h: href('screener') },
    { view: 'tree', label: 'Sectors', h: href('tree') },
    { view: 'map', label: 'Heatmap', h: href('map') },
  ]

  $effect(() => {
    const titles = { screener: 'Screener', tree: 'Sectors', map: 'Heatmap' }
    if (route.view !== 's') document.title = `${titles[route.view] ?? 'Meridian'} · Meridian`
  })
</script>

<header class="top">
  <a class="brand" href={href('screener')} aria-label="Meridian home">
    <svg width="18" height="18" viewBox="0 0 16 16" aria-hidden="true"
      ><path d="M2.5 12.5V3.5l5.5 5.5 5.5-5.5v9" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linejoin="round" stroke-linecap="round" /></svg
    >
    <span>Meridian</span>
  </a>
  <nav aria-label="Views">
    {#each NAV as n}
      <a href={n.h} aria-current={route.view === n.view ? 'page' : undefined}>{n.label}</a>
    {/each}
  </nav>
  <div class="search"><Search rows={data?.rows ?? []} /></div>
  {#if data}
    <div class="asof" title={`Generated ${ago(data.meta.generated)}`}>
      <span class="label">Data as of</span>
      {#each Object.entries(data.meta.as_of) as [ex, d]}
        <span class="num">{ex} {d}</span>
      {/each}
    </div>
  {/if}
</header>

<main>
  {#if error}
    <div class="state">
      <p>Couldn't load market data: {error}</p>
      <button class="btn" onclick={load}>Try again</button>
    </div>
  {:else if !data}
    <div class="loading" aria-busy="true" aria-label="Loading market data">
      <div class="skeleton" style="height:32px;width:60%"></div>
      {#each Array(14) as _}<div class="skeleton" style="height:22px"></div>{/each}
    </div>
  {:else if route.view === 's'}
    {#key route.arg}<Stock key={route.arg} {data} />{/key}
  {:else if route.view === 'tree'}
    <Tree {data} />
  {:else if route.view === 'map'}
    <Heatmap {data} />
  {:else}
    <Screener {data} />
  {/if}
</main>

<footer>
  <p>
    Prices and company data: Yahoo Finance (via yfinance), SEC EDGAR, NASDAQ Trader, SET. End-of-day data, refreshed once a day; not
    investment advice. Charts by <a href="https://www.tradingview.com/" rel="noopener">TradingView Lightweight Charts™</a>.
    {#if data}Generated {ago(data.meta.generated)}.{/if}
  </p>
</footer>

<style>
  .top {
    position: sticky; top: 0; z-index: 20;
    display: flex; align-items: center; gap: 16px;
    height: var(--header); padding: 0 16px;
    background: oklch(0.165 0.006 250 / 0.82);
    backdrop-filter: blur(14px) saturate(160%);
    -webkit-backdrop-filter: blur(14px) saturate(160%);
    border-bottom: 1px solid var(--line-soft);
  }
  @media (prefers-reduced-transparency: reduce) {
    .top { background: var(--bg); backdrop-filter: none; }
  }
  .brand { display: flex; align-items: center; gap: 8px; color: var(--text); font-weight: 650; font-size: var(--fs-lg); letter-spacing: -0.01em; }
  .brand svg { color: var(--accent); }
  .brand:hover { text-decoration: none; }
  nav { display: flex; gap: 2px; }
  nav a {
    padding: 5px 10px; border-radius: var(--r); color: var(--text-2);
    transition: color 150ms ease, background-color 150ms ease;
  }
  nav a:hover { color: var(--text); text-decoration: none; background: var(--bg-2); }
  nav a[aria-current='page'] { color: var(--text); background: var(--bg-2); }
  .search { flex: 1; max-width: 420px; margin-left: auto; }
  .asof { display: flex; flex-direction: column; align-items: flex-end; line-height: 1.2; font-size: var(--fs-xs); color: var(--text-2); }
  .asof .label { margin-bottom: 1px; }
  main { min-height: calc(100dvh - var(--header) - 80px); }
  .loading { display: grid; gap: 8px; padding: 16px; max-width: 1200px; }
  .state { padding: 48px 16px; text-align: center; color: var(--text-2); }
  footer { padding: 20px 16px 32px; color: var(--text-3); font-size: var(--fs-xs); border-top: 1px solid var(--line-soft); margin-top: 24px; }
  footer p { margin: 0; max-width: 80ch; }

  @media (max-width: 760px) {
    .top { flex-wrap: wrap; height: auto; padding: 8px 12px; gap: 8px 12px; }
    .search { order: 3; flex-basis: 100%; max-width: none; }
    .asof { margin-left: auto; }
    .brand span { display: none; }
  }
</style>
