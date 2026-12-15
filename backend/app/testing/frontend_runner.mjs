import { spawn } from 'node:child_process';
import { writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const [task, frontend, scratch] = process.argv.slice(2);
const { build, preview } = await import(pathToFileURL(join(frontend, 'node_modules/vite/dist/node/index.js')));
const options = {
  root: frontend,
  configFile: join(frontend, 'vite.config.js'),
  envFile: false,
  build: { outDir: join(scratch, 'dist'), emptyOutDir: true },
};

if (task === 'playwright') {
  const { chromium } = await import(pathToFileURL(join(frontend, 'node_modules/playwright/index.mjs')));
  try {
    const browser = await chromium.launch();
    await browser.close();
  } catch (error) {
    if (error.message.includes("Executable doesn't exist")) process.exit(78);
    throw error;
  }
}

await build(options);
if (task === 'playwright') {
  const configUrl = pathToFileURL(join(frontend, 'playwright.config.js')).href;
  const { default: configBase } = await import(configUrl);
  const origin = new URL(configBase.use.baseURL);
  if (origin.protocol !== 'http:' || origin.hostname !== '127.0.0.1' || !origin.port) {
    throw new Error('Playwright requires the repository local preview origin');
  }
  let server;
  try {
    server = await preview({ ...options, preview: {
      host: origin.hostname, port: Number(origin.port), strictPort: true, proxy: {},
    } });
  } catch (error) {
    if (error.code === 'EADDRINUSE' || error.message.includes('is already in use')) process.exit(79);
    throw error;
  }
  try {
    const config = join(scratch, 'playwright.config.mjs');
    await writeFile(config, `import config from ${JSON.stringify(configUrl)};
export default { ...config, webServer: undefined, ...${JSON.stringify({
      testDir: join(frontend, 'tests/browser'),
      outputDir: join(scratch, 'playwright-results'),
      workers: 1,
      reporter: [['junit', { outputFile: join(scratch, 'junit.xml') }]],
      use: { ...configBase.use, trace: 'off' },
    })} };`);
    process.exitCode = await new Promise((resolve, reject) => {
      const child = spawn(process.execPath, [
        join(frontend, 'node_modules/@playwright/test/cli.js'), 'test', '--config', config,
      ], { stdio: 'inherit', windowsHide: true });
      child.once('error', reject);
      child.once('exit', (code) => resolve(code ?? 1));
    });
  } finally {
    await server.close();
  }
}
