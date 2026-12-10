<script lang="ts">
  import type { CatalogUnit } from '../lib/types';
  let { unit, star = 0, ring = '', dim = false, size = 44 }:
    { unit: CatalogUnit | undefined; star?: number; ring?: '' | 'buy' | 'maybe'; dim?: boolean; size?: number } = $props();
  const cost = $derived(unit?.cost ?? 0);
  const initials = $derived((unit?.name ?? '?').slice(0, 2));
</script>

<div class="tile" class:dim style="--s:{size}px; --cc: var(--c{cost || 1})" data-ring={ring}>
  {#if unit?.icon}<img src={unit.icon} alt={unit.name} draggable="false" />{:else}<span>{initials}</span>{/if}
  {#if star > 0}<i class="stars" aria-label="{star} gwiazdki">{'★'.repeat(star)}</i>{/if}
</div>

<style>
  .tile {
    position: relative; width: var(--s); height: var(--s); flex: none;
    border-radius: 10px; background: color-mix(in srgb, var(--cc) 16%, #12141b);
    border: 1.5px solid color-mix(in srgb, var(--cc) 70%, transparent);
    display: grid; place-items: center; font-weight: 600; letter-spacing: .02em; overflow: visible;
    transition: opacity .15s, box-shadow .15s;
  }
  img { width: 100%; height: 100%; border-radius: 8px; object-fit: cover; }
  .dim { opacity: .38; filter: saturate(.5); }
  [data-ring='buy'] { box-shadow: 0 0 0 2px var(--accent), 0 0 14px color-mix(in srgb, var(--accent) 45%, transparent); }
  [data-ring='maybe'] { box-shadow: 0 0 0 2px var(--warn); }
  .stars { position: absolute; bottom: -7px; left: 50%; transform: translateX(-50%); font-style: normal;
    font-size: 9px; color: var(--gold); letter-spacing: -1px; background: #0e1016; padding: 0 3px; border-radius: 6px; line-height: 12px; }
</style>
