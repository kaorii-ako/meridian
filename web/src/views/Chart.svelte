<script>
  import { CandlestickSeries, HistogramSeries, LineSeries, createChart, CrosshairMode } from 'lightweight-charts'
  import { SMAS } from '../lib/data.js'
  import { big, price } from '../lib/fmt.js'

  let { series, intraday = false, shown = $bindable() } = $props()

  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim()
  const toRgb = (c) => {
    const ctx = document.createElement('canvas').getContext('2d')
    ctx.fillStyle = c
    ctx.fillRect(0, 0, 1, 1)
    const [r, g, b] = ctx.getImageData(0, 0, 1, 1).data
    return `rgb(${r},${g},${b})`
  }
  const rgba = (rgb, a) => rgb.replace('rgb(', 'rgba(').replace(')', `,${a})`)

  let el
  let readout = $state(null)
  let chart, smaLines = {}

  const last = $derived.by(() => {
    const n = series.t.length - 1
    return n < 0 ? null : pick(n)
  })

  function pick(i) {
    const o = { t: series.t[i], o: series.o[i], h: series.h[i], l: series.l[i], c: series.c[i], v: series.v[i] }
    for (const n of SMAS) o['s' + n] = series['s' + n][i]
    return o
  }

  const fmtTime = (t) =>
    new Date(t * 1000).toLocaleString('en-GB', {
      timeZone: 'UTC', day: 'numeric', month: 'short', year: intraday ? undefined : 'numeric',
      ...(intraday ? { hour: '2-digit', minute: '2-digit' } : {}),
    })

  $effect(() => {
    const C = {
      bg: toRgb(css('--bg')), text: toRgb(css('--text-2')), grid: toRgb(css('--line-soft')), line: toRgb(css('--line')),
      up: toRgb(css('--up')), down: toRgb(css('--down')),
    }
    const colors = Object.fromEntries(SMAS.map((n) => [n, toRgb(css(`--sma${n}`))]))

    chart = createChart(el, {
      autoSize: true,
      layout: {
        background: { color: C.bg }, textColor: C.text, fontSize: 11,
        fontFamily: getComputedStyle(document.body).fontFamily,
        panes: { separatorColor: C.line, separatorHoverColor: C.line, enableResize: true },
      },
      grid: { vertLines: { color: C.grid }, horzLines: { color: C.grid } },
      rightPriceScale: { borderColor: C.line },
      timeScale: { borderColor: C.line, timeVisible: intraday, secondsVisible: false, rightOffset: 4 },
      crosshair: { mode: CrosshairMode.Normal },
      localization: { timeFormatter: fmtTime },
    })

    const t = series.t
    const pf = { type: 'custom', formatter: price, minMove: 0.0001 }
    const candles = chart.addSeries(CandlestickSeries, {
      upColor: C.up, downColor: C.down, borderVisible: false, wickUpColor: C.up, wickDownColor: C.down,
      priceLineVisible: false, priceFormat: pf,
    })
    candles.priceScale().applyOptions({ scaleMargins: { top: 0.06, bottom: 0.04 } })
    candles.setData(t.map((time, i) => ({ time, open: series.o[i], high: series.h[i], low: series.l[i], close: series.c[i] })))

    smaLines = {}
    for (const n of SMAS) {
      const s = chart.addSeries(LineSeries, {
        color: colors[n], lineWidth: n === 200 ? 2 : 1.5, priceLineVisible: false, lastValueVisible: false,
        crosshairMarkerVisible: false, visible: shown[n], priceFormat: pf,
      })
      s.setData(t.flatMap((time, i) => (series['s' + n][i] == null ? [] : [{ time, value: series['s' + n][i] }])))
      smaLines[n] = s
    }

    const vol = chart.addSeries(
      HistogramSeries,
      { priceFormat: { type: 'custom', formatter: big }, priceLineVisible: false, lastValueVisible: false },
      1,
    )
    vol.setData(t.map((time, i) => ({ time, value: series.v[i], color: rgba(series.c[i] >= series.o[i] ? C.up : C.down, 0.45) })))
    chart.panes()[1]?.setStretchFactor(0.25)

    const n = t.length
    if (n) chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, n - Math.round(el.clientWidth / 4.5)), to: n + 4 })

    const index = new Map(t.map((x, i) => [x, i]))
    chart.subscribeCrosshairMove((p) => {
      const i = p.time != null ? index.get(p.time) : undefined
      readout = i == null ? null : pick(i)
    })

    return () => {
      chart.remove()
      chart = null
    }
  })

  $effect(() => {
    for (const n of SMAS) smaLines[n]?.applyOptions({ visible: shown[n] })
  })

  const r = $derived(readout ?? last)
</script>

<div class="wrap">
  <div class="legend" aria-live="off">
    {#if r}
      <div class="ohlc num">
        <span class="faint">{fmtTime(r.t)}</span>
        <span><i>O</i>{price(r.o)}</span><span><i>H</i>{price(r.h)}</span><span><i>L</i>{price(r.l)}</span>
        <span class={r.c >= r.o ? 'up' : 'down'}><i>C</i>{price(r.c)}</span><span><i>V</i>{big(r.v)}</span>
      </div>
    {/if}
    <div class="smas" role="group" aria-label="Moving averages">
      {#each SMAS as n}
        <button
          class="sma"
          style:--c="var(--sma{n})"
          aria-pressed={shown[n]}
          onclick={() => (shown = { ...shown, [n]: !shown[n] })}
          title={shown[n] ? `Hide SMA ${n}` : `Show SMA ${n}`}
        >
          <span class="sw"></span>SMA{n}
          <span class="num val">{r ? price(r['s' + n]) : '—'}</span>
        </button>
      {/each}
    </div>
  </div>
  <div class="chart" bind:this={el}></div>
</div>

<style>
  .wrap { position: relative; }
  .legend {
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 4px 12px;
    padding: 6px 8px; font-size: var(--fs-sm); min-height: 36px;
  }
  .ohlc { display: flex; flex-wrap: wrap; gap: 2px 10px; }
  .ohlc i { font-style: normal; color: var(--text-3); margin-right: 3px; }
  .smas { display: flex; flex-wrap: wrap; gap: 4px; }
  .sma {
    display: inline-flex; align-items: center; gap: 5px; height: 22px; padding: 0 7px;
    background: transparent; border: 1px solid var(--line-soft); border-radius: 5px;
    color: var(--text-2); font-size: var(--fs-xs); cursor: pointer;
    transition: opacity 150ms ease, border-color 150ms ease;
  }
  .sma:hover { border-color: var(--line); }
  .sw { width: 10px; height: 2px; border-radius: 1px; background: var(--c); }
  .val { color: var(--text); min-width: 4ch; text-align: right; }
  .sma[aria-pressed='false'] { opacity: 0.5; }
  .sma[aria-pressed='false'] .sw { background: var(--text-3); }
  .sma[aria-pressed='false'] .val { color: var(--text-3); }
  .chart { height: clamp(360px, 62dvh, 620px); }
  @media (max-width: 760px) {
    .chart { height: 420px; }
  }
</style>
