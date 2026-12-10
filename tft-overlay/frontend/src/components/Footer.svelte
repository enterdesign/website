<script lang="ts">
  import { live } from '../lib/live.svelte';
  const s = $derived(live.snap);
  const status = $derived(!live.online ? ['bad', 'Backend unreachable'] :
    !s?.ingest_connected ? ['warn', 'Waiting for Overwolf'] :
    !s.match.in_match ? ['warn', 'Waiting for a TFT match'] : ['ok', 'Connected to the game']);
</script>

<footer>
  <span class="st {status[0]}"><i></i>{status[1]}</span>
  {#if s && s.source !== 'cdragon'}<span class="demo" title="Using a bundled data snapshot: champions and items may be outdated">OFFLINE DATA</span>{/if}
  <span class="key">Ctrl+Shift+T hides</span>
</footer>

<style>
  footer { display: flex; gap: 8px; align-items: center; font-size: 10.5px; color: var(--muted); padding: 0 2px; }
  .st { display: inline-flex; gap: 6px; align-items: center; }
  i { width: 7px; height: 7px; border-radius: 50%; background: var(--muted); }
  .ok i { background: var(--accent); } .warn i { background: var(--warn); } .bad i { background: var(--bad); }
  .demo { padding: 0 6px; border-radius: 5px; background: color-mix(in srgb, var(--warn) 18%, transparent); color: var(--warn); font-weight: 650; }
  .key { margin-left: auto; }
</style>
