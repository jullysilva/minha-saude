/// <reference types="vitest/config" />
import { defineConfig } from 'vite';
import tailwindcss from '@tailwindcss/vite';
import { VitePWA } from 'vite-plugin-pwa';

// GitHub Pages serves the app under /<repo>/; local dev and preview use the root.
const base = process.env.PWA_BASE ?? '/';

export default defineConfig({
  base,
  server: {
    // contract/ lives outside pwa/ and is imported at build time.
    fs: { allow: ['..'] },
  },
  plugins: [
    tailwindcss(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['favicon.svg', 'apple-touch-icon.png'],
      manifest: {
        name: 'Minha Saúde',
        short_name: 'Minha Saúde',
        description: 'Registro rápido de glicemia e peso, offline.',
        lang: 'pt-BR',
        start_url: base,
        scope: base,
        display: 'standalone',
        orientation: 'portrait',
        background_color: '#f6f7f9',
        theme_color: '#1f6feb',
        icons: [
          { src: 'pwa-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'pwa-512.png', sizes: '512x512', type: 'image/png' },
          { src: 'pwa-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        // App shell only: data never goes through the network.
        globPatterns: ['**/*.{js,css,html,svg,png}'],
        navigateFallback: `${base}index.html`,
      },
    }),
  ],
  test: {
    environment: 'node',
    // Fixed zone so offset assertions are deterministic (Brazil has no DST since 2019).
    env: { TZ: 'America/Sao_Paulo' },
    include: ['src/**/*.test.ts'],
    setupFiles: ['fake-indexeddb/auto'],
    coverage: {
      include: ['src/**/*.ts'],
      // Wiring-only modules (main, views, services) are exercised by the Playwright suite.
      exclude: ['src/**/*.test.ts', 'src/main.ts', 'src/app/views.ts', 'src/app/services.ts', 'src/contract/types.ts'],
    },
  },
});
