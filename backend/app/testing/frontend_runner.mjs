import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const [task, frontend, scratch, backend, junitReport] = process.argv.slice(2);
const live = task === 'live';
const browserTest = task === 'playwright' || live;
if (live) {
  const target = new URL(backend);
  if (target.protocol !== 'http:' || target.hostname !== '127.0.0.1' ||
      !target.port || target.href !== `${target.origin}/`) {
    throw new Error('Live browser checks require the isolated loopback backend');
  }
  process.env.DEV_API_TARGET = target.origin;
}
const { build, preview } = await import(pathToFileURL(join(frontend, 'node_modules/vite/dist/node/index.js')));
const options = {
  root: frontend,
  configFile: join(frontend, 'vite.config.js'),
  envDir: false,
  build: { outDir: join(scratch, 'dist'), emptyOutDir: true },
};

if (browserTest) {
  const { chromium } = await import(pathToFileURL(join(frontend, 'node_modules/playwright/index.mjs')));
  const executable = chromium.executablePath();
  if (!executable || !existsSync(executable)) {
    try {
      const browser = await chromium.launch();
      await browser.close();
    } catch (error) {
      if (error.message.includes("Executable doesn't exist")) process.exit(78);
      throw error;
    }
  }
}

await build(options);
if (browserTest) {
  const configUrl = pathToFileURL(join(frontend, 'playwright.config.js')).href;
  const { default: configBase } = await import(configUrl);
  const origin = new URL(configBase.use.baseURL);
  if (origin.protocol !== 'http:' || origin.hostname !== '127.0.0.1' || !origin.port) {
    throw new Error('Playwright requires the repository local preview origin');
  }
  let server;
  try {
    server = await preview({ ...options, preview: {
      host: origin.hostname, port: live ? 0 : Number(origin.port), strictPort: true,
      ...(live ? {} : { proxy: {} }),
    } });
  } catch (error) {
    if (error.code === 'EADDRINUSE' || error.message.includes('is already in use')) process.exit(79);
    throw error;
  }
  try {
    const config = join(scratch, 'playwright.config.mjs');
    const baseURL = live ? `http://127.0.0.1:${server.httpServer.address().port}` : origin.origin;
    const liveSpec = '**/live-nutriplan.spec.js';
    await writeFile(config, `import config from ${JSON.stringify(configUrl)};
export default { ...config, webServer: undefined, ...${JSON.stringify({
      testDir: join(frontend, 'tests/browser'),
      outputDir: join(scratch, 'playwright-results'),
      workers: live ? 1 : 2,
      ...(live ? { testMatch: liveSpec } : { testIgnore: liveSpec }),
      reporter: [['junit', { outputFile: junitReport ?? join(scratch, 'junit.xml') }]],
      use: { ...configBase.use, baseURL, trace: 'off' },
    })} };`);
    process.exitCode = await new Promise((resolve, reject) => {
      const child = spawn(process.execPath, [
        join(frontend, 'node_modules/@playwright/test/cli.js'), 'test', '--config', config,
      ], {
        stdio: 'inherit', windowsHide: true,
        env: { ...process.env, LIVE_NUTRIPLAN_UI_URL: live ? baseURL : '' },
      });
      child.once('error', reject);
      child.once('exit', (code) => resolve(code ?? 1));
    });
  } finally {
    await server.close();
  }
}
