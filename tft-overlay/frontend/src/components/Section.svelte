<script lang="ts">
  import type { Snippet } from 'svelte';
  let { title, children, aside }: { title: string; children: Snippet; aside?: Snippet } = $props();
</script>

<section>
  <header><h2>{title}</h2>{#if aside}<div>{@render aside()}</div>{/if}</header>
  {@render children()}
</section>

<style>
  section { display: grid; gap: 8px; }
  header { display: flex; justify-content: space-between; align-items: center; min-height: 18px; }
  h2 { font-size: 10.5px; font-weight: 600; letter-spacing: .09em; text-transform: uppercase; color: var(--muted); }
</style>
