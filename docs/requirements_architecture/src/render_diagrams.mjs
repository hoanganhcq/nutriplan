import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '../../..');
const require = createRequire(path.join(REPO_ROOT, 'frontend/package.json'));
const { chromium } = require('playwright');

const OUT_DIR = path.resolve(__dirname, '../diagrams/out');
const svgs = fs.readdirSync(OUT_DIR).filter((f) => f.endsWith('.svg')).sort();

const browser = await chromium.launch({ headless: true });
try {
  const context = await browser.newContext({
    viewport: { width: 1200, height: 760 },
    deviceScaleFactor: 2,
  });
  const page = await context.newPage();

  for (const file of svgs) {
    const svgPath = path.join(OUT_DIR, file);
    const pngPath = path.join(OUT_DIR, file.replace(/\.svg$/, '.png'));
    const svgContent = fs.readFileSync(svgPath, 'utf8');
    await page.setContent(`<!doctype html>
<html><head><meta charset="utf-8"><style>
  html, body { margin: 0; padding: 0; width: 1200px; height: 760px; background: #fff; overflow: hidden; }
  svg { display: block; width: 1200px; height: 760px; }
</style></head><body>${svgContent}</body></html>`);
    await page.screenshot({ path: pngPath, fullPage: false });
    console.log('Rendered:', path.basename(pngPath));
  }
} finally {
  await browser.close();
}

