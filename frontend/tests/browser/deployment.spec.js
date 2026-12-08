import { expect, test } from '@playwright/test';

test('anonymous visitor can follow the landing page to account registration', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('/welcome');
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Chăm sóc bữa ăn');
  await page.getByRole('navigation', { name: 'Tài khoản' }).getByRole('link', { name: 'Đăng ký' }).click();
  await expect(page).toHaveURL(/\/dang-ky$/);
  await expect(page.getByLabel('Tên gia đình')).toBeVisible();
  await expect(page.getByRole('link', { name: 'điều khoản sử dụng và quyền riêng tư' })).toHaveAttribute('href', '/dieu-khoan');
  expect(errors).toEqual([]);
});

test('direct SPA routes reload and private routes require a session', async ({ page }) => {
  await page.goto('/dang-nhap');
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Đăng nhập' })).toBeVisible();
  await page.goto('/chup-bua-an');
  await expect(page).toHaveURL(/\/welcome$/);
  expect(await page.evaluate(() => localStorage.getItem('nutriplan-session'))).toBeNull();
});

test('API network failure is shown and does not manufacture a session', async ({ page }) => {
  // Deliberate fault injection only; no successful API response is simulated.
  await page.route('**/auth/login', (route) => {
    const request = route.request();
    expect(new URL(request.url()).origin).toBe('http://127.0.0.1:4173');
    expect(new URL(request.url()).pathname).toBe('/api/auth/login');
    expect(request.headers()['x-nutriplan-staging-token']).toBeUndefined();
    return route.abort('connectionrefused');
  });
  await page.goto('/dang-nhap');
  await page.getByLabel('Email hoặc số điện thoại').fill('failure@example.test');
  await page.getByLabel('Mật khẩu', { exact: true }).fill('Synthetic passphrase');
  await page.getByRole('button', { name: 'Đăng nhập' }).click();
  await expect(page.getByRole('alert')).toContainText('Không kết nối được API NutriPlan');
  expect(await page.evaluate(() => localStorage.getItem('nutriplan-session'))).toBeNull();
  await expect(page).toHaveURL(/\/dang-nhap$/);
});

test('isolated RED UI fixture retains warning after recording, reload and diary', async ({ page }) => {
  // UI-only HTTP fixture. Real persistence/RED evaluation is tested on disposable MySQL.
  await page.addInitScript(() => localStorage.setItem('nutriplan-session', JSON.stringify({
    token: 'isolated-ui-session-fixture', householdId: 1, name: 'Synthetic UI fixture',
    account: { accountId: 1 },
  })));
  let confirmed = false;
  let explanations = 0;
  const unexpected = [];
  const totals = { kcal: 100, proteinG: 4, carbG: 20, fatG: 1 };
  const assessment = {
    assessmentId: 3, memberId: 2, mealRevision: 1, profileVersion: 1,
    level: 'RED', reasons: ['SYNTHETIC TEST ONLY'], hardConstraintsPassed: false,
    rulesetVersion: 'synthetic-test', keyMetrics: totals, alternatives: [], stale: false,
  };
  await page.route('**/api/**', async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    expect(new URL(request.url()).origin).toBe('http://127.0.0.1:4173');
    expect(request.headers()['x-nutriplan-staging-token']).toBeUndefined();
    let body;
    if (path === '/api/households/1') body = { data: { householdId: 1, name: 'Synthetic UI fixture' } };
    else if (path === '/api/consents') body = { data: { consents: {} } };
    else if (path === '/api/services/vision') body = { status: 'unavailable' };
    else if (path === '/api/assessments/3/explain' && request.method() === 'POST') {
      expect(request.postDataJSON()).toEqual({ style: 'simple', maxWords: 120 });
      explanations += 1;
      body = { data: { generatedBy: 'llm', explanation: `Giải thích ${explanations}`, disclaimer: '' } };
    }
    else if (path === '/api/members') body = { data: [{ memberId: 2, name: 'Synthetic member', age: 30 }] };
    else if (path === '/api/dishes') body = { data: [{ dishId: 4, name: 'Synthetic dish' }], meta: { nextCursor: null } };
    else if (path === '/api/meals/42/confirm' && request.method() === 'POST') {
      expect(request.postDataJSON()).toEqual({ eatenBy: [2] });
      confirmed = true;
      body = { data: { mealId: 42, status: 'confirmed', journalEntries: [{ memberId: 2, level: 'RED' }] } };
    } else if (path === '/api/meals/42/assessments') body = { data: { mealId: 42, assessments: [assessment], warnings: [] } };
    else if (path === '/api/meals/42') body = { data: {
      mealId: 42, householdId: 1, memberIds: [2], mealType: 'lunch',
      status: confirmed ? 'confirmed' : 'draft',
      totals: { ...totals, fatG: null }, knownTotals: totals, missingNutrients: ['fatG'],
      items: [{ itemId: 5, dishId: 4, name: 'Synthetic dish', grams: 100, isEstimate: false, nutrition: totals }], warnings: [],
    } };
    else if (path === '/api/meals') body = { data: [{
      mealId: 42, memberIds: [2], mealType: 'lunch', eatenAt: '2026-12-05T12:00:00',
      status: 'confirmed', itemNames: ['Synthetic dish'], totals, levels: [{ memberId: 2, level: 'RED' }],
    }], meta: { nextCursor: null } };
    else { unexpected.push(`${request.method()} ${path}`); return route.fulfill({ status: 500, json: { error: { message: 'Unexpected fixture request' } } }); }
    return route.fulfill({ json: body });
  });
  await page.goto('/chup-bua-an?draft=42');
  await expect(page.getByRole('alert')).toContainText('Cảnh báo RED vẫn còn hiệu lực');
  await expect(page.getByText('1 g *', { exact: true })).toBeVisible();
  await expect(page.getByText('Tổng phần đã biết', { exact: false })).toBeVisible();
  expect(explanations).toBe(0);
  await page.getByRole('button', { name: 'Nêu ý nghĩa' }).click();
  await expect(page.getByText('Giải thích 1')).toBeVisible();
  await page.getByRole('button', { name: 'Ghi nhận bữa ăn vào nhật ký' }).click();
  await expect(page.getByRole('heading', { name: 'Bữa ăn đã ghi nhận' })).toBeVisible();
  await expect(page.getByRole('alert')).toContainText('Cảnh báo RED vẫn còn hiệu lực');
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Bữa ăn đã ghi nhận' })).toBeVisible();
  await expect(page.getByRole('alert')).toContainText('Cảnh báo RED vẫn còn hiệu lực');
  await expect(page.getByText(/không chứng nhận an toàn sức khỏe/)).toBeVisible();
  await page.getByRole('button', { name: 'Nêu ý nghĩa' }).click();
  await expect(page.getByText('Giải thích 2')).toBeVisible();
  await page.goto('/nhat-ky');
  await expect(page.getByRole('alert')).toContainText('Cảnh báo RED vẫn còn hiệu lực');
  await expect(page.getByText(/100 kcal · Đã ghi nhận/)).toBeVisible();
  expect(unexpected).toEqual([]);
});
