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

for (const fromPhoto of [true, false]) {
test(`nutrition summary from ${fromPhoto ? 'photo' : 'draft'} supports explanation and diary`, async ({ page }) => {
  // UI-only HTTP fixture. Real persistence is tested on disposable MySQL.
  await page.addInitScript(() => localStorage.setItem('nutriplan-session', JSON.stringify({
    token: 'isolated-ui-session-fixture', householdId: 1, name: 'Synthetic UI fixture',
    account: { accountId: 1 },
  })));
  let confirmed = false;
  let explanations = 0;
  const level = 'NUTRITION_SUMMARY';
  let hasItem = !fromPhoto;
  let recognition = [];
  let revision = 1;
  const unexpected = [];
  const totals = { kcal: 100, proteinG: 4, carbG: 20, fatG: 1 };
  const meal = () => ({
    mealId: 42, householdId: 1, memberIds: [2], mealType: 'lunch',
    status: confirmed ? 'confirmed' : 'draft', revision, recognition,
    totals: { ...totals, fatG: 0, sodiumMg: 42 }, knownTotals: { ...totals, sodiumMg: 42 }, missingNutrients: ['fatG'],
    items: hasItem ? [{ itemId: 5, dishId: 4, name: 'Synthetic dish', grams: 100, isEstimate: false, nutrition: totals,
      allergens: [{ code: 'fish', status: 'possible' }] }] : [],
    warnings: [],
  });
  await page.route('**/api/**', async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    expect(new URL(request.url()).origin).toBe('http://127.0.0.1:4173');
    expect(request.headers()['x-nutriplan-staging-token']).toBeUndefined();
    let body;
    if (path === '/api/households/1') body = { data: { householdId: 1, name: 'Synthetic UI fixture' } };
    else if (path === '/api/consents') body = { data: { consents: {} } };
    else if (path === '/api/services/vision') body = { status: 'available', provider: 'vietfood', processing: 'local' };
    else if (path === '/api/meals/analyze' && request.method() === 'POST') {
      recognition = [
        { suggestionId: 1, name: 'Synthetic prediction', grams: 100, dishes: [{ dishId: 4, name: 'Synthetic dish' }] },
        { suggestionId: 2, name: 'Unmapped suggestion', dishes: [] },
      ];
      body = { data: meal() };
    } else if (path === '/api/meals/42/items' && request.method() === 'POST') {
      expect(request.postDataJSON()).toMatchObject({ dishId: 4, grams: 100, confirmWeight: true, suggestionId: 1 });
      hasItem = true;
      recognition = recognition.filter((item) => item.suggestionId !== 1);
      revision += 1;
      body = { data: meal() };
    }
    else if (path === '/api/meals/42/explain' && request.method() === 'POST') {
      expect(request.postDataJSON()).toEqual({ memberId: 2, mealRevision: revision, maxWords: 160 });
      explanations += 1;
      const generatedBy = fromPhoto && explanations === 1 ? 'template' : 'llm';
      body = { data: { generatedBy,
        explanation: `Tóm tắt bữa ăn ${explanations}`,
        disclaimer: 'Thông tin kiểm thử, chỉ dùng tham khảo.',
        sources: [],
        advice: [{
        adviceId: 'FIXTURE_INFO', text: `Giải thích ${explanations}`, severity: 'info',
        source: { title: 'Nguồn tham khảo kiểm thử', url: 'https://example.test' },
      }] } };
    }
    else if (path === '/api/members') body = { data: [{ memberId: 2, name: 'Synthetic member', age: 30, energyGoalKcal: 2000, allergies: ['fish'] }] };
    else if (path === '/api/dishes') body = { data: [{ dishId: 4, name: 'Synthetic dish' }], meta: { nextCursor: null } };
    else if (path === '/api/dishes/4') body = { data: { dishId: 4, name: 'Synthetic dish', per100g: totals } };
    else if (path === '/api/meals/42/confirm' && request.method() === 'POST') {
      expect(request.postDataJSON()).toEqual({ eatenBy: [2] });
      confirmed = true;
      body = { data: { mealId: 42, status: 'confirmed', journalEntries: [{ memberId: 2, level }] } };
    } else if (path === '/api/meals/42') body = { data: meal() };
    else if (path === '/api/meals') body = { data: [{
      mealId: 42, memberIds: [2], mealType: 'lunch', eatenAt: '2026-12-05T12:00:00',
      status: 'confirmed', itemNames: ['Synthetic dish'], totals, levels: [{ memberId: 2, level }],
    }], meta: { nextCursor: null } };
    else { unexpected.push(`${request.method()} ${path}`); return route.fulfill({ status: 500, json: { error: { message: 'Unexpected fixture request' } } }); }
    return route.fulfill({ json: body });
  });
  await page.goto(fromPhoto ? '/chup-bua-an' : '/chup-bua-an?draft=42');
  if (fromPhoto) {
    const image = page.locator('input[name=images]');
    await expect(image).toBeEnabled();
    await image.setInputFiles({ name: 'meal.png', mimeType: 'image/png', buffer: Buffer.from('fixture') });
    await page.getByRole('button', { name: 'Nhận diện món ăn' }).click();
    await expect(page.getByRole('heading', { name: 'Synthetic prediction' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Phân tích bữa ăn và lời khuyên' })).toHaveCount(0);
    await page.reload();
    await expect(page.getByRole('heading', { name: 'Synthetic prediction' })).toBeVisible();
    await page.getByRole('button', { name: 'Xác nhận món và gram' }).click();
    await expect(page.getByRole('heading', { name: 'Unmapped suggestion' })).toBeVisible();
    await expect(page.getByText('Còn 1 gợi ý từ ảnh để chọn hoặc bỏ qua.')).toBeVisible();
  }
  await expect(page.getByRole('heading', { name: 'Tổng dinh dưỡng' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Đánh giá dinh dưỡng' })).toHaveCount(0);
  await expect(page.getByText('42 mg', { exact: true })).toBeVisible();
  await expect(page.getByText(/Trùng dị ứng trong hồ sơ/)).toBeVisible();
  expect(explanations).toBe(0);
  await page.getByRole('button', { name: 'Phân tích bữa ăn và lời khuyên' }).click();
  await expect(page.getByText('Giải thích 1')).toBeVisible();
  await expect(page.getByText('FIXTURE_INFO')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Nguồn tham khảo kiểm thử' })).toBeVisible();
  await expect(page.locator('.meal-explanation-summary')).toHaveText('Tóm tắt bữa ăn 1');
  await expect(page.getByText('Thông tin kiểm thử, chỉ dùng tham khảo.', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Ghi nhận bữa ăn vào nhật ký' }).click();
  await expect(page.getByRole('heading', { name: 'Bữa ăn đã ghi nhận' })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Bữa ăn đã ghi nhận' })).toBeVisible();
  await page.getByRole('button', { name: 'Phân tích bữa ăn và lời khuyên' }).click();
  await expect(page.getByText('Giải thích 2')).toBeVisible();
  await page.goto('/nhat-ky');
  await expect(page.getByText(/100 kcal · Đã ghi nhận/)).toBeVisible();
  expect(unexpected).toEqual([]);
});
}
