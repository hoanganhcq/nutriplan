import { expect, test } from '@playwright/test';

test('anonymous visitor can follow the landing page to session creation', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('/welcome');
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Chăm sóc bữa ăn');
  await page.getByRole('link', { name: /Bắt đầu trải nghiệm/ }).click();
  await expect(page).toHaveURL(/\/dang-nhap$/);
  await expect(page.getByLabel('Tên hộ gia đình')).toBeVisible();
  expect(errors).toEqual([]);
});

test('direct SPA routes reload and private routes require a session', async ({ page }) => {
  await page.goto('/dang-nhap');
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Tạo phiên gia đình' })).toBeVisible();
  await page.goto('/chup-bua-an');
  await expect(page).toHaveURL(/\/welcome$/);
  expect(await page.evaluate(() => localStorage.getItem('nutriplan-session'))).toBeNull();
});

test('API network failure is shown and does not manufacture a session', async ({ page }) => {
  // Deliberate fault injection only; no successful API response is simulated.
  await page.route('**/sessions', (route) => {
    const request = route.request();
    expect(new URL(request.url()).origin).toBe('http://127.0.0.1:4173');
    expect(new URL(request.url()).pathname).toBe('/api/sessions');
    expect(request.headers()['x-nutriplan-staging-token']).toBeUndefined();
    return route.abort('connectionrefused');
  });
  await page.goto('/dang-nhap');
  await page.getByLabel('Tên hộ gia đình').fill('Browser failure test');
  await page.getByRole('button', { name: 'Tạo phiên' }).click();
  await expect(page.getByRole('alert')).toContainText('Không kết nối được API NutriPlan');
  expect(await page.evaluate(() => localStorage.getItem('nutriplan-session'))).toBeNull();
  await expect(page).toHaveURL(/\/dang-nhap$/);
});
