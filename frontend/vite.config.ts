import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import path from 'path';
import fs from 'fs';
import {defineConfig} from 'vite';

export default defineConfig(() => {
  // SSL Certificate configuration for HTTPS
  const certPaths = [
    { cert: path.resolve(__dirname, 'certs/cert.pem'), key: path.resolve(__dirname, 'certs/key.pem') },
    { cert: path.resolve(__dirname, '../certs/cert.pem'), key: path.resolve(__dirname, '../certs/key.pem') },
  ];

  let httpsOption: { cert: Buffer; key: Buffer } | undefined = undefined;
  for (const cp of certPaths) {
    if (fs.existsSync(cp.cert) && fs.existsSync(cp.key)) {
      try {
        httpsOption = {
          cert: fs.readFileSync(cp.cert),
          key: fs.readFileSync(cp.key),
        };
        break;
      } catch (e) {
        console.warn('Could not read SSL certificate for Vite:', e);
      }
    }
  }

  return {
    plugins: [react(), tailwindcss()],
    resolve: {
      alias: {
        '@': path.resolve(__dirname, '.'),
      },
    },
    server: {
      https: httpsOption,
      // HMR is disabled in AI Studio via DISABLE_HMR env var.
      // Do not modify - file watching is disabled to prevent flickering during agent edits.
      hmr: process.env.DISABLE_HMR !== 'true',
      // Disable file watching when DISABLE_HMR is true to save CPU during agent edits.
      watch: process.env.DISABLE_HMR === 'true' ? null : {},
      proxy: {
        '/api': {
          target: process.env.BACKEND_URL || 'http://localhost:4000',
          changeOrigin: true,
          secure: false,
        },
        '/media': {
          target: process.env.BACKEND_URL || 'http://localhost:4000',
          changeOrigin: true,
          secure: false,
        },
      },
    },
  };
});
