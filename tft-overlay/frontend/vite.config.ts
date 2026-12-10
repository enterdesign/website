import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';

// base './' i wynik w ../overwolf/ui: manifest ładuje ui/index.html z paczki aplikacji.
export default defineConfig({
  plugins: [svelte()],
  base: './',
  build: { outDir: '../overwolf/ui', emptyOutDir: true, target: 'chrome100' },
});
