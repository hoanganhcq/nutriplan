import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ command, mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  if (command === 'build') {
    const value = env.VITE_API_URL;
    const url = value ? new URL(value) : null;
    if (!url || url.protocol !== 'https:' || url.username || url.password ||
        ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname) ||
        !['', '/'].includes(url.pathname) || url.search || url.hash) {
      throw new Error('Set VITE_API_URL to the HTTPS backend origin before building.');
    }
  }
  return {
    plugins: [react()],
    server: {
      proxy: {
        '/api': {
          target: env.DEV_API_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api/, ''),
        },
      },
    },
  };
});
