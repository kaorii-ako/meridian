<script>
  let { label, children } = $props()
  let open = $state(false)
  let root

  $effect(() => {
    if (!open) return
    const out = (e) => !root.contains(e.target) && (open = false)
    const esc = (e) => e.key === 'Escape' && (open = false)
    addEventListener('pointerdown', out)
    addEventListener('keydown', esc)
    return () => {
      removeEventListener('pointerdown', out)
      removeEventListener('keydown', esc)
    }
  })
</script>

<div class="menu" bind:this={root}>
  <button class={`btn ${open ? 'on' : ''}`} aria-expanded={open} aria-haspopup="true" onclick={() => (open = !open)}>
    {label}
    <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true"><path d="M2.5 4 5 6.5 7.5 4" stroke="currentColor" stroke-width="1.4" fill="none" stroke-linecap="round" /></svg>
  </button>
  {#if open}
    <div class="pop">{@render children()}</div>
  {/if}
</div>

<style>
  .menu { position: relative; }
  .pop {
    position: absolute; top: calc(100% + 6px); right: 0; z-index: 25;
    min-width: 240px; max-height: 70dvh; overflow: auto; padding: 8px;
    background: var(--bg-2); border: 1px solid var(--line); border-radius: 8px;
    box-shadow: 0 12px 32px oklch(0 0 0 / 0.45);
    transform-origin: top right;
    transition: opacity 150ms var(--ease-out), transform 150ms var(--ease-out);
    @starting-style { opacity: 0; transform: scale(0.97) translateY(-2px); }
  }
  @media (max-width: 760px) {
    .pop { position: fixed; top: auto; bottom: 8px; left: 8px; right: 8px; transform-origin: bottom center; }
  }
</style>
