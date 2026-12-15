import { readFileSync } from 'node:fs';
import { expect, test } from '@playwright/test';

const vercel = JSON.parse(readFileSync(new URL('../../vercel.json', import.meta.url), 'utf8'));
const productionHeaders = Object.fromEntries(
  vercel.headers.find(({ source }) => source === '/(.*)').headers.map(({ key, value }) => [key.toLowerCase(), value]),
);

test('Vietnamese headings load same-origin fonts under the real Vercel CSP', async ({ page }) => {
  const externalFonts = [];
  const fontResponses = [];
  page.on('response', (response) => {
    if (new URL(response.url()).pathname.endsWith('.woff2')) fontResponses.push(response);
  });
  await page.route(/^https:\/\/fonts\.(googleapis|gstatic)\.com\//, (route) => {
    externalFonts.push(route.request().url());
    return route.abort();
  });
  // Preview does not send Vercel headers. Apply the actual production CSP to
  // the document so a remote-font regression cannot silently pass locally.
  await page.route('**/welcome', async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, headers: { ...response.headers(), ...productionHeaders } });
  });
  await page.addInitScript(() => {
    window.fontPolicyViolations = [];
    document.addEventListener('securitypolicyviolation', (event) => {
      window.fontPolicyViolations.push(event.blockedURI);
    });
  });
  await page.goto('/welcome');
  await expect(page.locator('.landing__copy h1 em')).toHaveText('gắn kết cả nhà.');
  const fonts = await page.evaluate(async () => {
    const lora = await document.fonts.load('500 48px Lora', 'gắn kết cả nhà. Đổi vị');
    const dmSans = await document.fonts.load('400 16px "DM Sans"', 'NutriPlan');
    await document.fonts.ready;
    return {
      lora: lora.map(({ family, status }) => ({ family, status })),
      dmSans: dmSans.map(({ family, status }) => ({ family, status })),
      violations: window.fontPolicyViolations,
    };
  });
  expect(fonts.lora.length).toBeGreaterThanOrEqual(2);
  expect(fonts.dmSans.length).toBeGreaterThan(0);
  expect([...fonts.lora, ...fonts.dmSans].every(({ status }) => status === 'loaded')).toBe(true);
  expect(fonts.violations).toEqual([]);
  expect(externalFonts).toEqual([]);
  expect(fontResponses.length).toBeGreaterThanOrEqual(3);
  for (const response of fontResponses) {
    expect(new URL(response.url()).origin).toBe(new URL(page.url()).origin);
    expect(response.status()).toBe(200);
  }
});
