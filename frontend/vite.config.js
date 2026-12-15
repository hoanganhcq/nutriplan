import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ command, mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  if (command === 'build') {
    if ([env.VITE_API_URL, env.VITE_API_BASE_URL].some((value) => value && value !== '/api')) {
      throw new Error('Frontend API settings must point to the same-origin /api proxy.');
    }
    if (Object.keys(env).some((key) => key.startsWith('VITE_') && /TOKEN|SECRET|PASSWORD|DATABASE|API_KEY/i.test(key))) {
      throw new Error('Secrets must not use the VITE_ prefix.');
    }
  }
  return {
    plugins: [react()],
    server: {
      fs: {
        allow: ['..'],
      },
      proxy: {
        '/api': {
          target: env.DEV_API_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: true,
          bypass: (request) => {
            let path;
            try {
              path = decodeURIComponent(new URL(request.url, 'http://localhost').pathname);
            } catch {
              return false;
            }
            if (path === '/api/internal/testing' || path.startsWith('/api/internal/testing/')) {
              return false;
            }
          },
          rewrite: (path) => path.replace(/^\/api(?=\/|$)/, ''),
        },
      },
    },
  };
});
