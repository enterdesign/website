<script lang="ts">
  import type { Snapshot } from '../lib/types';
  import Section from './Section.svelte';
  import Tile from './Tile.svelte';
  let { s }: { s: Snapshot } = $props();
  const label = { buy: 'kup', maybe: 'może', skip: 'pomiń', sold: '' } as const;
  const best = $derived(s.shop.find((x) => x.verdict === 'buy' && x.unit));
</script>

<Section title="Sklep">
  {#if s.shop.length}
    <div class="row">
      {#each s.shop as x (x.slot)}
        <div class="slot" class:gone={!x.unit}>
          {#if x.unit}
            <Tile unit={s.catalog.units[x.unit]} size={50} ring={x.verdict === 'buy' || x.verdict === 'maybe' ? x.verdict : ''} dim={x.verdict === 'skip' || !x.affordable} />
            <b class="v {x.verdict}">{label[x.verdict]}</b>
            <span class="r">{x.reason}</span>
            <span class="cost" class:no={!x.affordable}>{s.catalog.units[x.unit]?.cost ?? '?'}</span>
          {:else}<div class="empty">—</div>{/if}
        </div>
      {/each}
    </div>
  {:else}<p class="hint">Sklep pojawi się po rozpoczęciu rundy.</p>{/if}
</Section>

<style>
  .row { display: grid; grid-template-columns: repeat(5, 1fr); gap: 6px; }
  .slot { position: relative; display: grid; justify-items: center; gap: 3px; padding: 6px 0 5px; border-radius: 10px; background: var(--surface); }
  .v { font-size: 10.5px; font-weight: 650; } .v.buy { color: var(--accent); } .v.maybe { color: var(--warn); } .v.skip { color: var(--muted); }
  .r { font-size: 9px; color: var(--muted); text-align: center; line-height: 1.15; min-height: 11px; padding: 0 2px; }
  .cost { position: absolute; top: 4px; right: 7px; font-size: 10px; color: var(--gold); font-weight: 650; }
  .cost.no { color: var(--bad); }
  .empty { height: 50px; display: grid; place-items: center; color: var(--muted); }
  .gone { opacity: .5; } .hint { color: var(--muted); font-size: 12px; }
</style>
