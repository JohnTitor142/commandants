import { defineConfig } from 'vite';

// En dev : `npm run dev` (port 5174) relaie /ws et /health vers le serveur Python local (port 8100).
// (Barricade utilise 5173 / 8000 : les deux jeux peuvent tourner en même temps.) Un second couple de ports (deux
// sessions de travail en parallèle) : variables PORT et API_PORT (voir .claude/launch.json).
const api = process.env.API_PORT || '8100';
export default defineConfig({
  server: {
    port: Number(process.env.PORT || 5174),
    strictPort: true,
    proxy: {
      '/ws': { target: `ws://localhost:${api}`, ws: true },
      '/health': { target: `http://localhost:${api}` },
      '/api': { target: `http://localhost:${api}` },
    },
  },
  build: {
    target: 'es2022',                // « await » au niveau du module (initialisation de PixiJS)
    chunkSizeWarningLimit: 2000,
    rollupOptions: { input: { main: 'index.html', bench: 'bench.html', editor: 'editor.html' } },
  },
});
