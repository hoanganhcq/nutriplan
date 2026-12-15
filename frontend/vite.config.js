import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ command, mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  if (command === 'build') {
    if (env.VITE_API_URL && env.VITE_API_URL !== '/api') {
      throw new Error('Remove VITE_API_URL or set it to /api; cross-origin API access is disabled.');
    }
    if (Object.keys(env).some((key) => key.startsWith('VITE_') && /TOKEN|SECRET|PASSWORD|DATABASE/i.test(key))) {
      throw new Error('Secrets must not use the VITE_ prefix.');
    }
  }
  return {
    plugins: [react()],
    server: {
      proxy: {
        '/api': {
          target: env.NUTRIPLAN_BACKEND_URL || env.DEV_API_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api(?=\/|$)/, ''),
        },
      },
    },
  };
});
