import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'node:path';

export default defineConfig(({ mode }) => {
  // Vite does not populate process.env from .env files, and its default envDir is
  // frontend/. The repository keeps one .env at the root, so read it explicitly and
  // let the dev proxy follow VITE_API_PROXY_TARGET (falling back to the API base URL).
  const rootDir = path.resolve(__dirname, '..');
  const env = loadEnv(mode, rootDir, '');
  const proxyTarget = env.VITE_API_PROXY_TARGET || env.VITE_API_BASE_URL || 'http://localhost:8000';

  return {
    plugins: [react()],
    envDir: rootDir,
    resolve: {
      alias: { '@': path.resolve(__dirname, './src') },
    },
    server: {
      port: 5173,
      proxy: {
        // ws: true so the messages socket upgrades through the dev proxy.
        '/api': { target: proxyTarget, changeOrigin: true, ws: true },
      },
    },
    test: {
      environment: 'jsdom',
      globals: true,
      setupFiles: ['./src/test/setup.ts'],
      css: false,
      exclude: ['node_modules/**', 'e2e/**'],
    },
  };
});
