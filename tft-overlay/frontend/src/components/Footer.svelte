<script lang="ts">
  import { live } from '../lib/live.svelte';
  const s = $derived(live.snap);
  const status = $derived(!live.online ? ['bad', 'Brak połączenia z backendem'] :
    !s?.ingest_connected ? ['warn', 'Czekam na Overwolf'] :
    !s.match.in_match ? ['warn', 'Czekam na mecz TFT'] : ['ok', 'Połączono z grą']);
</script>

<footer>
  <span class="st {status[0]}"><i></i>{status[1]}</span>
  {#if s?.source === 'demo'}<span class="demo" title="Dane postaci i itemów to placeholder">DANE DEMO</span>{/if}
  <span class="key">Ctrl+Shift+T ukrywa</span>
</footer>

<style>
  footer { display: flex; gap: 8px; align-items: center; font-size: 10.5px; color: var(--muted); padding: 0 2px; }
  .st { display: inline-flex; gap: 6px; align-items: center; }
  i { width: 7px; height: 7px; border-radius: 50%; background: var(--muted); }
  .ok i { background: var(--accent); } .warn i { background: var(--warn); } .bad i { background: var(--bad); }
  .demo { padding: 0 6px; border-radius: 5px; background: color-mix(in srgb, var(--warn) 18%, transparent); color: var(--warn); font-weight: 650; }
  .key { margin-left: auto; }
</style>
