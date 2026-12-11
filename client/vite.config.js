import { defineConfig } from 'vite';

// En dev : `npm run dev` (port 5174) relaie /ws et /health vers le serveur Python local (port 8100).
// (Barricade utilise 5173 / 8000 : les deux jeux peuvent tourner en même temps.)
export default defineConfig({
  server: {
    port: 5174,
    strictPort: true,
    proxy: {
      '/ws': { target: 'ws://localhost:8100', ws: true },
      '/health': { target: 'http://localhost:8100' },
      '/api': { target: 'http://localhost:8100' },
    },
  },
  build: {
    target: 'es2022',                // « await » au niveau du module (initialisation de PixiJS)
    chunkSizeWarningLimit: 2000,
    rollupOptions: { input: { main: 'index.html', bench: 'bench.html', editor: 'editor.html' } },
  },
});
