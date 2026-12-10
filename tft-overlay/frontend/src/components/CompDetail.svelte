<script lang="ts">
  import type { Snapshot } from '../lib/types';
  import Section from './Section.svelte';
  import Tile from './Tile.svelte';
  import ItemChip from './ItemChip.svelte';
  let { s }: { s: Snapshot } = $props();
  const comp = $derived(s.comps.find((c) => c.id === s.basis));
  const order = { carry: 0, core: 1, flex: 2, early: 3 } as const;
  const units = $derived([...(comp?.units ?? [])].sort((a, b) => order[a.role] - order[b.role]));
  const carry = $derived(units.find((u) => u.role === 'carry'));
  const crafted = $derived(new Set(s.items.filter((t) => t.kind === 'craft').map((t) => t.item)));
  const roleLabel = { carry: 'carry', core: 'rdzeń', flex: 'opcja', early: 'start' } as const;
</script>

{#if comp}
  <Section title={s.provisional ? 'Plan (tymczasowo)' : 'Plan'}>
    {#snippet aside()}<span class="meta">śr. miejsce {comp.avg_place.toFixed(2)} · top4 {Math.round(comp.top4 * 100)}%</span>{/snippet}
    <div class="units">
      {#each units as u (u.id)}
        <div class="u">
          <Tile unit={s.catalog.units[u.id]} star={u.star} dim={u.star === 0} size={42} />
          <span class="role" class:main={u.role === 'carry'}>{roleLabel[u.role]}</span>
        </div>
      {/each}
    </div>
    {#if carry?.items.length}
      <div class="bis"><small>Itemy {s.catalog.units[carry.id]?.name}</small>
        <div class="chips">{#each carry.items as i}<ItemChip item={s.catalog.items[i]} done={crafted.has(i)} />{/each}</div>
      </div>
    {/if}
  </Section>
{/if}

<style>
  .meta { font-size: 10.5px; color: var(--muted); }
  .units { display: flex; flex-wrap: wrap; gap: 10px 8px; padding: 4px 2px 6px; }
  .u { display: grid; justify-items: center; gap: 8px; }
  .role { font-size: 9.5px; color: var(--muted); } .role.main { color: var(--gold); font-weight: 600; }
  .bis { display: grid; gap: 5px; } small { font-size: 10.5px; color: var(--muted); }
  .chips { display: flex; flex-wrap: wrap; gap: 5px; }
</style>
