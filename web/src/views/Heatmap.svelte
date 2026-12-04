<script>
  import { hierarchy, treemap, treemapSquarify } from 'd3-hierarchy'
  import { go, stockHref } from '../lib/router.svelte.js'
  import { big, pct, price, isNum } from '../lib/fmt.js'

  let { data } = $props()

  let ex = $state(localStorage.getItem('meridian.mapEx') || 'NASDAQ')
  let w = $state(0)
  let h = $state(0)
  let hover = $state(null)
  let mouse = $state({ x: 0, y: 0 })
  $effect(() => localStorage.setItem('meridian.mapEx', ex))

  const MAX = 3
  function color(cp) {
    if (!isNum(cp)) return 'oklch(0.3 0.01 250)'
    const t = Math.min(1, Math.abs(cp) / MAX)
    if (t < 0.03) return 'oklch(0.32 0.01 250)'
    const hue = cp > 0 ? 150 : 25
    return `oklch(${0.32 + t * 0.2} ${0.03 + t * 0.14} ${hue})`
  }

  const layout = $derived.by(() => {
    if (!w || !h) return null
    const rows = data.rows.filter((r) => !r.dl && !r.e && (ex === 'NASDAQ' ? r.x === 'NASDAQ' : r.x !== 'NASDAQ') && isNum(r.mc) && r.mc > 0)
    const bySec = new Map()
    for (const r of rows) {
      if (!bySec.has(r.sec)) bySec.set(r.sec, new Map())
      const m = bySec.get(r.sec)
      if (!m.has(r.ind)) m.set(r.ind, [])
      m.get(r.ind).push(r)
    }
    const root = hierarchy({
      children: [...bySec].map(([sec, inds]) => ({ name: sec, children: [...inds].map(([ind, rs]) => ({ name: ind, children: rs })) })),
    })
      .sum((d) => d.mc ?? 0)
      .sort((a, b) => b.value - a.value)
    treemap().tile(treemapSquarify).size([w, h]).paddingOuter(1).paddingTop((d) => (d.depth === 1 ? 16 : d.depth === 2 ? 0 : 0)).paddingInner(1).round(true)(root)
    return {
      sectors: root.children ?? [],
      leaves: root.leaves().filter((l) => l.x1 - l.x0 >= 2 && l.y1 - l.y0 >= 2),
      count: rows.length,
    }
  })

  function label(l) {
    const lw = l.x1 - l.x0, lh = l.y1 - l.y0
    const fs = Math.min(22, Math.sqrt(lw * lh) / 5.5, (lw - 4) / (l.data.s.length * 0.66), lh / 1.4)
    if (fs < 8) return null
    return { fs, cp: lh > fs * 2.4 && lw > 40 }
  }

  function move(e) {
    const r = e.currentTarget.getBoundingClientRect()
    mouse = { x: e.clientX - r.left, y: e.clientY - r.top }
  }
</script>

<section class="map">
  <div class="bar">
    <h1 class="h2">Heatmap</h1>
    <div class="seg" role="group" aria-label="Exchange">
      <button aria-pressed={ex === 'NASDAQ'} onclick={() => (ex = 'NASDAQ')}>NASDAQ</button>
      <button aria-pressed={ex === 'SET'} onclick={() => (ex = 'SET')}>SET + mai</button>
    </div>
    <span class="faint">Size: market cap · Color: daily % change{layout ? ` · ${layout.count.toLocaleString()} stocks` : ''}</span>
    <div class="scale num" aria-hidden="true">
      {#each [-3, -2, -1, 0, 1, 2, 3] as v}<span style:background={color(v)}>{v > 0 ? '+' : ''}{v}%</span>{/each}
    </div>
  </div>

  <div class="canvas" bind:clientWidth={w} bind:clientHeight={h} onpointermove={move} onpointerleave={() => (hover = null)} role="presentation">
    {#if layout}
      <svg width={w} height={h} role="img" aria-label={`Treemap of ${ex} stocks by market cap, colored by daily change`}>
        {#each layout.sectors as s}
          <text class="sec" x={s.x0 + 4} y={s.y0 + 12}>{s.x1 - s.x0 > 60 ? s.data.name.toUpperCase() : ''}</text>
        {/each}
        {#each layout.leaves as l (l.data.k)}
          {@const lb = label(l)}
          <g
            class="cell"
            transform="translate({l.x0},{l.y0})"
            onclick={() => go(stockHref(l.data.k))}
            onkeydown={(e) => e.key === 'Enter' && go(stockHref(l.data.k))}
            onpointerenter={() => (hover = l)}
            role="link"
            tabindex={lb ? 0 : -1}
            aria-label={`${l.data.s} ${pct(l.data.cp, true)}`}
          >
            <rect width={l.x1 - l.x0} height={l.y1 - l.y0} fill={color(l.data.cp)} />
            {#if lb}
              <text x={(l.x1 - l.x0) / 2} y={(l.y1 - l.y0) / 2 - (lb.cp ? lb.fs * 0.35 : -lb.fs * 0.35)} font-size={lb.fs} class="sym">{l.data.s}</text>
              {#if lb.cp}
                <text x={(l.x1 - l.x0) / 2} y={(l.y1 - l.y0) / 2 + lb.fs * 0.85} font-size={lb.fs * 0.72} class="cp">{pct(l.data.cp, true)}</text>
              {/if}
            {/if}
          </g>
        {/each}
      </svg>
      {#if hover}
        {@const d = hover.data}
        <div class="tip" style:left="{Math.min(mouse.x + 14, w - 250)}px" style:top="{Math.min(mouse.y + 14, h - 120)}px">
          <div class="tt"><b>{d.s}</b> <span class={`num ${d.cp > 0 ? 'up' : d.cp < 0 ? 'down' : ''}`}>{pct(d.cp, true)}</span></div>
          <div class="muted tn">{d.n}</div>
          <div class="faint">{d.sec} · {d.ind}</div>
          <div class="num">{price(d.p)} {d.cur} · cap {big(d.mc)}</div>
        </div>
      {/if}
    {:else}
      <div class="skeleton" style="height:100%"></div>
    {/if}
  </div>
</section>

<style>
  .map { padding: 12px 16px 0; }
  .bar { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; margin-bottom: 10px; }
  .bar .faint { font-size: var(--fs-sm); }
  .scale { display: flex; margin-left: auto; border-radius: 4px; overflow: hidden; }
  .scale span { font-size: 10px; padding: 1px 6px; color: var(--text); }
  .canvas { position: relative; height: calc(100dvh - var(--header) - 64px); min-height: 420px; border-radius: 6px; overflow: hidden; background: var(--bg-1); }
  svg { display: block; }
  .sec { fill: var(--text-2); font-size: 10px; font-weight: 650; letter-spacing: 0.04em; pointer-events: none; }
  .cell { cursor: pointer; }
  .cell rect { transition: filter 120ms ease; }
  .cell:hover rect, .cell:focus-visible rect { filter: brightness(1.25); }
  .cell:focus-visible { outline: none; }
  .cell text { text-anchor: middle; fill: oklch(0.97 0 0); pointer-events: none; }
  .sym { font-weight: 650; }
  .cp { opacity: 0.85; font-variant-numeric: tabular-nums; }
  .tip {
    position: absolute; z-index: 5; width: 236px; padding: 8px 10px; pointer-events: none;
    background: var(--bg-2); border: 1px solid var(--line); border-radius: 8px; box-shadow: 0 12px 32px oklch(0 0 0 / 0.45);
    font-size: var(--fs-sm); display: grid; gap: 2px;
  }
  .tt { font-size: var(--fs-md); }
  .tn { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  @media (max-width: 760px) {
    .map { padding: 8px 8px 0; }
    .scale { margin-left: 0; }
    .canvas { height: 75dvh; }
  }
</style>
