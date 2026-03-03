import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const target = process.env.API_PROXY_TARGET || 'http://localhost:8000';

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    allowedHosts: ['host.docker.internal'],
    proxy: {
      '/v1': {
        target,
        changeOrigin: true,
      },
      '/artifacts': {
        target,
        changeOrigin: true,
      },
    },
  },
});
