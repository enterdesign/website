<script lang="ts">
  import type { Snapshot } from '../lib/types';
  import Section from './Section.svelte';
  import ItemChip from './ItemChip.svelte';
  let { s }: { s: Snapshot } = $props();
</script>

<Section title="Itemy">
  {#if s.items.length}
    <ul>
      {#each s.items as t (t.item + t.unit)}
        <li>
          <b class="k {t.kind}">{t.kind === 'craft' ? 'złóż' : 'trzymaj'}</b>
          <div class="body">
            <div class="top"><strong>{s.catalog.items[t.item]?.name}</strong><span>→ {s.catalog.units[t.unit]?.name}</span></div>
            <div class="parts">
              {#each t.parts as p}<ItemChip item={s.catalog.items[p]} done={t.kind === 'craft' || !t.missing?.includes(p)} />{/each}
            </div>
          </div>
        </li>
      {/each}
    </ul>
  {:else}<p class="hint">Brak komponentów pasujących do kompa.</p>{/if}
</Section>

<style>
  ul { list-style: none; padding: 0; display: grid; gap: 6px; }
  li { display: grid; grid-template-columns: 52px 1fr; gap: 8px; align-items: start; padding: 6px 9px; background: var(--surface); border-radius: 10px; }
  .k { font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; padding-top: 2px; }
  .k.craft { color: var(--accent); } .k.hold { color: var(--warn); }
  .body { display: grid; gap: 5px; min-width: 0; } .top { display: flex; gap: 6px; align-items: baseline; flex-wrap: wrap; }
  strong { font-weight: 600; } .top span { font-size: 11px; color: var(--muted); }
  .parts { display: flex; flex-wrap: wrap; gap: 4px; } .hint { color: var(--muted); font-size: 12px; }
</style>
