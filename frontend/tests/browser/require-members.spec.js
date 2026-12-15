import { expect, test } from '@playwright/test';

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('nutriplan-session', JSON.stringify({
    token: 'member-gate-fixture', householdId: 1, name: 'Gia đình kiểm thử',
    account: { accountId: 1 },
  })));
  await page.route('**/api/**', (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/api/households/1') return route.fulfill({ json: { data: { householdId: 1 } } });
    if (path === '/api/consents') return route.fulfill({ json: { data: { consents: {} } } });
    if (['/api/members', '/api/meals'].includes(path)) return route.fulfill({ json: { data: [] } });
    return route.fulfill({ status: 500, json: { error: { message: 'Unexpected fixture request' } } });
  });
});

for (const name of ['Ghi lại bữa ăn', 'Nhật ký bữa ăn', 'Gợi ý thực đơn']) {
  test(`${name}: empty family shows a dialog linking to member creation`, async ({ page }) => {
    await page.goto('/');
    await page.getByRole('link', { name, exact: name !== 'Gợi ý thực đơn' }).first().click();
    const dialog = page.getByRole('dialog', { name: 'Bạn chưa có thành viên' });
    await expect(dialog).toBeVisible();
    await dialog.getByRole('link', { name: 'Thêm thành viên' }).click();
    await expect(page).toHaveURL(/\/gia-dinh$/);
    await expect(dialog).toHaveCount(0);
    await page.getByRole('button', { name: 'Thêm thành viên', exact: true }).click();
    await expect(page.getByRole('dialog', { name: 'Thêm thành viên', exact: true })).toBeVisible();
  });
}

test('direct entry is guarded and dismissing returns home; it can be reopened', async ({ page }) => {
  await page.goto('/chup-bua-an');
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.getByRole('button', { name: 'Để sau' }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await page.locator('.home-feature').getByRole('link', { name: 'Ghi lại bữa ăn', exact: true }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page).toHaveURL(/\/$/);
});

test('a family with a member can enter the diary normally', async ({ page }) => {
  await page.route('**/api/members?*', (route) => route.fulfill({ json: {
    data: [{ memberId: 2, name: 'Thành viên kiểm thử', age: 30 }],
  } }));
  await page.goto('/nhat-ky');
  await expect(page.getByRole('heading', { name: 'Nhật ký bữa ăn', exact: true })).toBeVisible();
  await expect(page.getByRole('option', { name: 'Thành viên kiểm thử' })).toHaveCount(1);
  await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('member loading failures show a retry, not a missing-member dialog', async ({ page }) => {
  await page.route('**/api/members?*', (route) => route.abort('connectionrefused'));
  await page.goto('/nhat-ky');
  await expect(page.getByRole('alert')).toBeVisible();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await page.unroute('**/api/members?*');
  await page.getByRole('button', { name: 'Thử lại' }).click();
  await expect(page.getByRole('dialog', { name: 'Bạn chưa có thành viên' })).toBeVisible();
});

test('unified meal page keeps both workflows and their inputs when switching', async ({ page }) => {
  await page.route('**/api/members?*', (route) => route.fulfill({ json: {
    data: [{ memberId: 2, name: 'An', age: 30, energyGoalKcal: 2000 }],
  } }));
  await page.route('**/api/menu-plans', (route) => route.fulfill({ json: { data: [] } }));
  await page.goto('/');
  await expect(page.locator('.home-hub')).toHaveCount(0);
  await page.locator('.home-feature').getByRole('link', { name: 'Gợi ý thực đơn', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Gợi ý thực đơn');
  await page.getByLabel('Bữa muốn gợi ý').selectOption('dinner');
  await page.getByRole('checkbox', { name: 'An', exact: true }).check();
  await page.getByRole('button', { name: 'Thực đơn cả ngày', exact: true }).click();
  await page.getByLabel('Mục tiêu calo (kcal/ngày)').fill('1800');
  await expect(page.getByRole('heading', { name: 'Thực đơn đã lưu' })).toBeVisible();
  await page.getByRole('button', { name: 'Gợi ý một bữa', exact: true }).click();
  await expect(page.getByLabel('Bữa muốn gợi ý')).toHaveValue('dinner');
  await expect(page.getByRole('checkbox', { name: 'An', exact: true })).toBeChecked();
  await page.getByRole('button', { name: 'Thực đơn cả ngày', exact: true }).click();
  await expect(page.getByLabel('Mục tiêu calo (kcal/ngày)')).toHaveValue('1800');
  await page.goto('/thuc-don/hom-nay');
  await expect(page).toHaveURL(/\/thuc-don$/);
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Gợi ý thực đơn');
});

test('FE-03 navigation keeps the live session, works on mobile, and logs out', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  const navigation = page.getByRole('navigation', { name: 'Điều hướng chính' });
  await expect(navigation).toHaveCount(0);
  await page.locator('.home-family-entry').click();
  await expect(page).toHaveURL(/\/gia-dinh$/);
  await expect(navigation.getByRole('link', { name: 'Gợi ý thực đơn', exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Đăng xuất', exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Đăng nhập', exact: true })).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.getByRole('button', { name: 'Đăng xuất', exact: true }).click();
  await expect(page).toHaveURL(/\/welcome$/);
  expect(await page.evaluate(() => localStorage.getItem('nutriplan-session'))).toBeNull();
});
