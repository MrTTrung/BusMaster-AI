import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    port: 3000,
    // Loopback only by default: the dev server must not be reachable from the
    // network (TASK 19 security). Set VITE_DEV_HOST=0.0.0.0 to expose it on a
    // trusted LAN deliberately.
    host: process.env.VITE_DEV_HOST || '127.0.0.1',
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
});
