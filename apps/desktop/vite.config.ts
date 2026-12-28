import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig({
  base: './',
  plugins: [react()],
  build: {
    outDir: 'dist',
    emptyOutDir: true,
    target: 'chrome130',
    chunkSizeWarningLimit: 4000,
    rollupOptions: {
      input: {
        panel: path.resolve(root, 'index.html'),
        overlay: path.resolve(root, 'overlay.html'),
      },
    },
  },
  server: { port: 5273, strictPort: true },
});
