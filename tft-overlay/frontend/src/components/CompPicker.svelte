<script lang="ts">
  import type { Snapshot } from '../lib/types';
  import { live } from '../lib/live.svelte';
  import Section from './Section.svelte';
  let { s }: { s: Snapshot } = $props();
  const name = (id: string | null) => s.comps.find((c) => c.id === id)?.name ?? '';
  const rows = $derived(s.comps.slice(0, 4));
</script>

<Section title="Komp">
  {#snippet aside()}
    {#if s.active}<button class="ghost" onclick={() => live.select(null)}>Odznacz</button>{/if}
  {/snippet}

  {#if s.switch_hint}
    <div class="note switch">
      <div><b>{name(s.switch_hint.to)}</b> pasuje teraz lepiej <em>(+{s.switch_hint.gain} pkt)</em></div>
      <button class="primary" onclick={() => live.select(s.switch_hint!.to)}>Przełącz</button>
    </div>
  {:else if !s.active}
    <div class="note">Nie wybrano kompa. Podpowiedzi idą według rekomendowanego: <b>{name(s.recommended)}</b>.</div>
  {:else if s.active === s.recommended}
    <div class="note ok">Wybrany komp jest też rekomendowany.</div>
  {/if}

  <ul>
    {#each rows as c (c.id)}
      <li class:active={c.id === s.active} class:rec={c.id === s.recommended}>
        <div class="score" style="--v:{c.score}"><span>{c.score}</span></div>
        <div class="info">
          <div class="title"><strong>{c.name}</strong><span class="tier t{c.tier}">{c.tier}</span></div>
          <div class="sub">
            {#if c.id === s.active}<span class="tag cur">obecna</span>{/if}
            {#if c.id === s.recommended}<span class="tag star">★ rekomendowana</span>{/if}
            <span class="why">{c.reasons.join(' · ')}</span>
          </div>
        </div>
        <button class={c.id === s.active ? 'chosen' : 'pick'} disabled={c.id === s.active} onclick={() => live.select(c.id)}>
          {c.id === s.active ? 'Wybrany' : 'Wybierz'}
        </button>
      </li>
    {/each}
  </ul>
</Section>

<style>
  ul { list-style: none; padding: 0; display: grid; gap: 6px; }
  li { display: grid; grid-template-columns: 34px 1fr auto; gap: 10px; align-items: center; padding: 8px 10px;
    background: var(--surface); border: 1px solid var(--line); border-radius: var(--r); transition: border-color .15s, background .15s; }
  li.active { border-color: color-mix(in srgb, var(--accent) 65%, transparent); background: color-mix(in srgb, var(--accent) 8%, transparent); }
  .score { width: 34px; height: 34px; border-radius: 50%; display: grid; place-items: center; font-weight: 650; font-size: 12px;
    background: conic-gradient(var(--accent) calc(var(--v) * 1%), var(--surface-2) 0); position: relative; }
  .score::before { content: ''; position: absolute; inset: 3px; border-radius: 50%; background: #151821; }
  .score span { position: relative; }
  .info { min-width: 0; display: grid; gap: 3px; }
  .title { display: flex; gap: 6px; align-items: center; }
  strong { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .tier { font-size: 10px; font-weight: 700; padding: 0 5px; border-radius: 5px; background: var(--surface-2); color: var(--muted); }
  .tS { color: #ff8a65; } .tA { color: var(--accent); } .tB { color: #7fb2ff; }
  .sub { display: flex; flex-wrap: wrap; gap: 3px 6px; align-items: center; font-size: 10.5px; color: var(--muted); min-width: 0; }
  .tag { padding: 0 6px; border-radius: 999px; font-weight: 600; }
  .cur { background: color-mix(in srgb, var(--accent) 22%, transparent); color: var(--accent); }
  .star { background: color-mix(in srgb, var(--gold) 20%, transparent); color: var(--gold); }
  .why { flex: 1 1 100%; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .pick, .chosen, .primary { padding: 5px 11px; border-radius: 8px; font-weight: 600; font-size: 12px; }
  .pick { background: var(--surface-2); } .pick:hover { background: rgba(255,255,255,.14); }
  .chosen { color: var(--accent); cursor: default; }
  .primary { background: var(--accent); color: #0b1a13; } .primary:hover { filter: brightness(1.08); }
  .ghost { font-size: 11px; color: var(--muted); padding: 1px 6px; border-radius: 6px; } .ghost:hover { color: var(--text); background: var(--surface); }
  .note { padding: 8px 10px; border-radius: var(--r); background: var(--surface); border: 1px dashed var(--line); font-size: 12px; color: var(--muted); line-height: 1.4; }
  .note b { color: var(--text); font-weight: 600; } .note em { font-style: normal; color: var(--accent); }
  .note.switch { display: flex; gap: 10px; justify-content: space-between; align-items: center; color: var(--text);
    border: 1px solid color-mix(in srgb, var(--warn) 60%, transparent); background: color-mix(in srgb, var(--warn) 10%, transparent); }
  .note.ok { color: var(--accent); border-style: solid; border-color: color-mix(in srgb, var(--accent) 35%, transparent); }
</style>
