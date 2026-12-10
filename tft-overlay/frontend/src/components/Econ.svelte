<script lang="ts">
  import type { Snapshot } from '../lib/types';
  import Section from './Section.svelte';
  let { s }: { s: Snapshot } = $props();
</script>

<Section title="Ekonomia">
  {#if s.econ.length}
    <ul>{#each s.econ as t}<li class={t.tone}><i></i>{t.text}</li>{/each}</ul>
  {:else}<p class="hint">Wskazówki pojawią się w trakcie meczu.</p>{/if}
</Section>

<style>
  ul { list-style: none; padding: 0; display: grid; gap: 5px; }
  li { display: flex; gap: 8px; align-items: center; padding: 6px 9px; background: var(--surface); border-radius: 9px; font-size: 12px; }
  i { width: 6px; height: 6px; border-radius: 50%; background: var(--muted); flex: none; }
  .warn i { background: var(--warn); } .warn { color: #fbe3b0; } .hint { color: var(--muted); font-size: 12px; }
</style>
