import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';

// base './' and output in ../overwolf/ui: the manifest loads ui/index.html from the app package.
export default defineConfig({
  plugins: [svelte()],
  base: './',
  build: { outDir: '../overwolf/ui', emptyOutDir: true, target: 'chrome100' },
});
