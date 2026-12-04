<script>
  import uFuzzy from '@leeoniya/ufuzzy'
  import { go, stockHref } from '../lib/router.svelte.js'
  import { pct, price, tone } from '../lib/fmt.js'

  let { rows } = $props()
  let q = $state('')
  let open = $state(false)
  let active = $state(0)
  let input

  // Thai vowel/tone marks are combining marks (\p{M}), not letters, so they must count as word characters.
  const uf = new uFuzzy({
    unicode: true,
    interSplit: "[^\\p{L}\\p{M}\\d']+",
    intraSplit: '\\p{Ll}\\p{Lu}',
    intraBound: '\\p{L}\\d|\\d\\p{L}|\\p{Ll}\\p{Lu}',
    intraChars: "[\\p{L}\\p{M}\\d']",
    intraContr: "'\\p{L}{1,2}\\b",
    intraMode: 1,
  })

  const hay = $derived(rows.map((r) => r.hay))

  const results = $derived.by(() => {
    const s = q.trim()
    if (!s) return []
    const up = s.toUpperCase()
    const exact = rows.filter((r) => r.s === up)
    const prefix = rows.filter((r) => r.s !== up && r.s.startsWith(up)).sort((a, b) => a.s.length - b.s.length || (b.mc ?? 0) - (a.mc ?? 0))
    const seen = new Set([...exact, ...prefix].map((r) => r.k))
    let fuzzy = []
    try {
      const [idxs, info, order] = uf.search(hay, s, 1, 1000)
      if (idxs) fuzzy = (order ? order.map((i) => rows[info.idx[i]]) : idxs.map((i) => rows[i])).filter((r) => !seen.has(r.k))
    } catch {
      fuzzy = []
    }
    return [...exact, ...prefix, ...fuzzy].slice(0, 12)
  })

  $effect(() => {
    results
    active = 0
  })

  function pick(r) {
    if (!r) return
    q = ''
    open = false
    input?.blur()
    go(stockHref(r.k))
  }

  function key(e) {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      active = Math.min(active + 1, results.length - 1)
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      active = Math.max(active - 1, 0)
    } else if (e.key === 'Enter') pick(results[active])
    else if (e.key === 'Escape') {
      open = false
      input.blur()
    }
  }

  $effect(() => {
    const h = (e) => {
      if (e.key === '/' && !/INPUT|SELECT|TEXTAREA/.test(document.activeElement?.tagName)) {
        e.preventDefault()
        input?.focus()
      }
    }
    addEventListener('keydown', h)
    return () => removeEventListener('keydown', h)
  })
</script>

<div class="wrap">
  <svg class="icon" width="14" height="14" viewBox="0 0 16 16" aria-hidden="true"
    ><circle cx="7" cy="7" r="4.75" stroke="currentColor" stroke-width="1.5" fill="none" /><path
      d="M10.5 10.5 14 14"
      stroke="currentColor"
      stroke-width="1.5"
      stroke-linecap="round"
    /></svg
  >
  <input
    bind:this={input}
    bind:value={q}
    class="field"
    type="search"
    placeholder="Search ticker or company, ไทย ok"
    aria-label="Search stocks"
    role="combobox"
    aria-expanded={open && results.length > 0}
    aria-controls="search-list"
    aria-activedescendant={results[active] ? `sr-${active}` : undefined}
    autocomplete="off"
    spellcheck="false"
    onfocus={() => (open = true)}
    onblur={() => setTimeout(() => (open = false), 120)}
    oninput={() => (open = true)}
    onkeydown={key}
  />
  <kbd aria-hidden="true">/</kbd>
  {#if open && q.trim()}
    <ul id="search-list" role="listbox" class="list">
      {#each results as r, i (r.k)}
        <li
          id={`sr-${i}`}
          role="option"
          aria-selected={i === active}
          onpointerdown={(e) => { e.preventDefault(); pick(r) }}
          onpointermove={() => (active = i)}
        >
          <span class="sym">{r.s}</span>
          <span class="name">
            <span>{r.n}</span>
            {#if r.nt}<span class="th">{r.nt}</span>{/if}
          </span>
          <span class="x">{r.x}{r.e ? ' · ETF' : ''}{r.dl ? ' · delisted' : ''}</span>
          <span class="num px">{price(r.p)}</span>
          <span class={`num cp ${tone(r.cp)}`}>{pct(r.cp, true)}</span>
        </li>
      {:else}
        <li class="empty">No stock matches “{q.trim()}”</li>
      {/each}
    </ul>
  {/if}
</div>

<style>
  .wrap { position: relative; }
  .icon { position: absolute; left: 9px; top: 7px; color: var(--text-3); pointer-events: none; }
  input { width: 100%; padding-left: 28px; padding-right: 28px; height: 30px; }
  input::-webkit-search-cancel-button { display: none; }
  kbd {
    position: absolute; right: 7px; top: 6px;
    font: 500 var(--fs-xs) / 16px ui-monospace, monospace; color: var(--text-3);
    border: 1px solid var(--line); border-radius: 4px; padding: 0 5px;
  }
  .list {
    position: absolute; top: calc(100% + 6px); left: 0; right: 0; z-index: 30;
    margin: 0; padding: 4px; list-style: none;
    background: var(--bg-2); border: 1px solid var(--line); border-radius: 8px;
    box-shadow: 0 12px 32px oklch(0 0 0 / 0.45);
    max-height: min(70dvh, 520px); overflow: auto;
    min-width: min(520px, 92vw);
  }
  li {
    display: grid; grid-template-columns: 64px 1fr auto 72px 64px; align-items: center; gap: 10px;
    padding: 6px 8px; border-radius: var(--r); cursor: pointer;
  }
  li[aria-selected='true'] { background: var(--bg-3); }
  .sym { font-weight: 600; }
  .name { min-width: 0; display: flex; flex-direction: column; }
  .name span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .th { color: var(--text-2); font-size: var(--fs-sm); }
  .x { color: var(--text-3); font-size: var(--fs-xs); white-space: nowrap; }
  .px, .cp { text-align: right; }
  .empty { display: block; color: var(--text-2); cursor: default; padding: 10px; }
  @media (max-width: 760px) {
    kbd { display: none; }
    li { grid-template-columns: 56px 1fr 60px; }
    .x, .px { display: none; }
  }
</style>
