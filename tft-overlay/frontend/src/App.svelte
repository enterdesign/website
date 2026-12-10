<script lang="ts">
  import { onMount } from 'svelte';
  import { live } from './lib/live.svelte';
  import Header from './components/Header.svelte';
  import CompPicker from './components/CompPicker.svelte';
  import CompDetail from './components/CompDetail.svelte';
  import Shop from './components/Shop.svelte';
  import Items from './components/Items.svelte';
  import Econ from './components/Econ.svelte';
  import Footer from './components/Footer.svelte';

  onMount(() => live.connect());
  const s = $derived(live.snap);
</script>

<main>
  {#if s}
    <Header m={s.match} />
    <CompPicker {s} />
    <CompDetail {s} />
    <Shop {s} />
    <Items {s} />
    <Econ {s} />
  {:else}
    <p class="wait">Connecting to the backend…</p>
  {/if}
  <Footer />
</main>

<style>
  main { width: 340px; display: grid; gap: 11px; padding: 12px; border-radius: 18px; background: var(--bg);
    border: 1px solid var(--line); box-shadow: 0 18px 50px rgba(0,0,0,.45); }
  .wait { color: var(--muted); padding: 24px 0; text-align: center; }
</style>
