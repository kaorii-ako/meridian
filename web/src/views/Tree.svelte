<script>
  import { exGroup } from '../lib/data.js'
  import { route, stockHref } from '../lib/router.svelte.js'
  import { big, pct, price, tone, isNum } from '../lib/fmt.js'

  let { data } = $props()

  let includeEtf = $state(false)
  let open = $state(new Set(route.query.get('open') ? [route.query.get('open').split('|')[0], route.query.get('open')] : ['NASDAQ', 'SET']))

  const avg = (rs) => {
    const v = rs.map((r) => r.cp).filter(isNum)
    return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null
  }

  function group(rows, key) {
    const m = new Map()
    for (const r of rows) {
      const g = r[key] ?? 'Unclassified'
      if (!m.has(g)) m.set(g, [])
      m.get(g).push(r)
    }
    return [...m].sort((a, b) => b[1].length - a[1].length)
  }

  const tree = $derived.by(() => {
    const live = data.rows.filter((r) => !r.dl && (includeEtf || !r.e))
    return group(live.map((r) => ({ ...r, g: exGroup(r.x) })), 'g').map(([ex, rs]) => ({
      id: ex, name: ex === 'SET' ? 'SET + mai' : ex, rows: rs, avg: avg(rs),
      kids: group(rs, 'sec').map(([sec, ss]) => ({
        id: `${ex}|${sec}`, name: sec, rows: ss, avg: avg(ss),
        kids: group(ss, 'ind').map(([ind, is]) => ({
          id: `${ex}|${sec}|${ind}`, name: ind, rows: is.sort((a, b) => (b.mc ?? 0) - (a.mc ?? 0)), avg: avg(is),
        })),
      })),
    }))
  })

  function toggle(id) {
    const s = new Set(open)
    s.has(id) ? s.delete(id) : s.add(id)
    open = s
  }
</script>

<section class="tree">
  <div class="bar">
    <h1 class="h2">Sectors</h1>
    <span class="faint">Exchange → sector → industry → stocks. Change is the simple average of daily % change.</span>
    <label class="check"><input type="checkbox" bind:checked={includeEtf} /> Include ETFs</label>
  </div>

  {#snippet node(n, depth)}
    <li>
      <button class={`node d${depth}`} aria-expanded={open.has(n.id)} onclick={() => toggle(n.id)}>
        <svg class="chev" width="10" height="10" viewBox="0 0 10 10" aria-hidden="true"><path d="M3.5 2 6.5 5 3.5 8" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linecap="round" /></svg>
        <span class="nm">{n.name}</span>
        <span class="cnt num">{n.rows.length.toLocaleString()}</span>
        <span class={`chg num ${tone(n.avg)}`}>{pct(n.avg, true)}</span>
      </button>
      {#if open.has(n.id)}
        <ul>
          {#if n.kids}
            {#each n.kids as k (k.id)}{@render node(k, depth + 1)}{/each}
          {:else}
            {#each n.rows as r (r.k)}
              <li>
                <a class="leaf" href={stockHref(r.k)}>
                  <b>{r.s}</b>
                  <span class="faint nm">{r.n}</span>
                  <span class="num muted mc">{big(r.mc)}</span>
                  <span class="num px">{price(r.p)}</span>
                  <span class={`chg num ${tone(r.cp)}`}>{pct(r.cp, true)}</span>
                </a>
              </li>
            {/each}
          {/if}
        </ul>
      {/if}
    </li>
  {/snippet}

  <ul class="root">
    {#each tree as n (n.id)}{@render node(n, 0)}{/each}
  </ul>
</section>

<style>
  .tree { max-width: 1100px; margin: 0 auto; padding: 16px; }
  .bar { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px 14px; margin-bottom: 12px; }
  .bar .faint { font-size: var(--fs-sm); }
  .check { display: inline-flex; gap: 6px; align-items: center; margin-left: auto; color: var(--text-2); cursor: pointer; }
  ul { list-style: none; margin: 0; padding: 0; }
  ul ul { padding-left: 18px; border-left: 1px solid var(--line-soft); margin-left: 9px; }
  .node, .leaf {
    width: 100%; display: grid; grid-template-columns: 14px 1fr 64px 76px; align-items: center; gap: 8px;
    padding: 5px 8px; border: 0; border-radius: var(--r); background: transparent; color: var(--text); text-align: left; cursor: pointer;
    transition: background-color 150ms ease;
  }
  .node:hover, .leaf:hover { background: var(--bg-1); text-decoration: none; }
  .chev { color: var(--text-3); transition: transform 150ms var(--ease-out); }
  .node[aria-expanded='true'] .chev { transform: rotate(90deg); }
  .d0 { font-size: var(--fs-lg); font-weight: 650; }
  .d1 { font-weight: 600; }
  .nm { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
  .cnt { color: var(--text-3); text-align: right; }
  .chg { text-align: right; }
  .leaf { grid-template-columns: 72px 1fr 72px 72px 76px; }
  .mc, .px { text-align: right; }
  @media (max-width: 760px) {
    .tree { padding: 10px 8px; }
    .leaf { grid-template-columns: 60px 1fr 64px; }
    .leaf .mc, .leaf .px { display: none; }
    .check { margin-left: 0; }
  }
</style>
