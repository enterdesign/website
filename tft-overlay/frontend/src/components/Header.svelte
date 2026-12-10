<script lang="ts">
  import type { Snapshot } from '../lib/types';
  let { m }: { m: Snapshot['match'] } = $props();
  const interest = $derived(Math.min(Math.floor(m.gold / 10), 5));
  const xp = $derived(m.xp_max ? Math.min(100, (m.xp / m.xp_max) * 100) : 0);

  // The Overwolf window is frameless: the header doubles as the drag handle.
  function drag() {
    const ow = (window as any).overwolf;
    ow?.windows.getCurrentWindow((r: any) => ow.windows.dragMove(r.window.id));
  }
</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="head" onmousedown={drag}>
  <div class="stage"><small>Stage</small><strong>{m.in_match ? m.stage : '–'}</strong></div>
  <div class="stat"><small>Gold</small>
    <strong class="gold">{m.gold}</strong><em>+{interest} interest</em></div>
  <div class="stat"><small>Level {m.level}</small>
    <div class="bar"><i style="width:{xp}%"></i></div><em>{m.xp}/{m.xp_max} XP</em></div>
  <div class="stat"><small>HP</small>
    <strong class:low={m.hp <= 35}>{m.hp}</strong>
    <em>{m.streak > 1 ? `streak +${m.streak}` : m.streak < -1 ? `streak ${m.streak}` : ' '}</em></div>
</div>

<style>
  .head { display: grid; grid-template-columns: .8fr 1fr 1.2fr .8fr; gap: 6px; padding: 10px; cursor: grab;
    background: var(--surface); border: 1px solid var(--line); border-radius: var(--r); }
  .stat, .stage { display: grid; gap: 1px; align-content: start; min-width: 0; }
  small { font-size: 10px; color: var(--muted); }
  strong { font-size: 19px; font-weight: 650; line-height: 1.15; }
  .gold { color: var(--gold); }
  .low { color: var(--bad); }
  em { font-style: normal; font-size: 10px; color: var(--muted); white-space: nowrap; }
  .bar { height: 5px; margin: 8px 0 6px; border-radius: 3px; background: var(--surface-2); overflow: hidden; }
  .bar i { display: block; height: 100%; background: var(--accent); transition: width .3s; }
</style>
