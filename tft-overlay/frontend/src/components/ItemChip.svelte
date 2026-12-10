<script lang="ts">
  import type { CatalogItem } from '../lib/types';
  let { item, done = false }: { item: CatalogItem | undefined; done?: boolean } = $props();
</script>

<span class="chip" class:done title={item?.name}>
  {#if item?.icon}<img src={item.icon} alt="" draggable="false" />{:else}<b>{(item?.name ?? '?').slice(0, 1)}</b>{/if}
  <span class="n">{item?.name ?? '?'}</span>
</span>

<style>
  .chip { display: inline-flex; align-items: center; gap: 5px; padding: 2px 7px 2px 3px; border-radius: 999px;
    background: var(--surface); border: 1px solid var(--line); font-size: 11px; color: var(--muted); max-width: 100%; }
  .chip.done { color: var(--accent); border-color: color-mix(in srgb, var(--accent) 50%, transparent); }
  img, b { width: 16px; height: 16px; border-radius: 50%; flex: none; }
  b { display: grid; place-items: center; background: var(--surface-2); font-size: 9px; font-weight: 600; color: var(--text); }
  .n { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
