import { expect, test } from '@playwright/test';

test('daily totals include all meals, including drafts, and respect the selected date', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('nutriplan-session', JSON.stringify({
    token: 'diary-summary-fixture', householdId: 1, name: 'Gia đình kiểm thử', account: { accountId: 1 },
  })));
  const meal = (mealId, date, status, totals) => ({
    mealId, eatenAt: `${date}T12:00:00`, status, totals, mealType: 'lunch',
    levels: status === 'confirmed' ? [{ memberId: 2 }] : [], itemNames: [`Món ${mealId}`],
  });
  await page.route('**/api/**', (route) => {
    const path = new URL(route.request().url()).pathname;
    let data;
    if (path === '/api/households/1') data = { householdId: 1 };
    else if (path === '/api/members') data = [{ memberId: 2, name: 'An', age: 30 }];
    else if (path === '/api/meals') data = [
      meal(1, '2026-12-14', 'confirmed', { kcal: 1000, proteinG: 10, carbG: 20, fatG: 30 }),
      meal(2, '2026-12-15', 'draft', { kcal: 362, proteinG: 10, carbG: 60, fatG: 8 }),
      meal(3, '2026-12-15', 'confirmed', { kcal: 40.5, proteinG: 4.9, carbG: 5.4, fatG: 0 }),
      meal(4, '2026-12-16', 'draft', { kcal: 200, proteinG: 5, carbG: 30, fatG: 4 }),
    ];
    else return route.fulfill({ status: 500, json: { error: { message: 'Unexpected fixture request' } } });
    return route.fulfill({ json: { data, meta: { nextCursor: null } } });
  });
  await page.goto('/nhat-ky');
  const summary = page.getByRole('region', { name: 'Tổng hợp dinh dưỡng trong ngày' });
  // The latest date has only a draft, which must still have a daily summary.
  await expect(summary.getByRole('heading')).toHaveText('Tổng kết ngày 16/12/2026');
  await expect(summary).toContainText('1 bản nháp (đã tính vào tổng)');
  await page.getByLabel('Ngày', { exact: true }).fill('2026-12-15');
  await expect(summary.getByRole('heading')).toHaveText('Tổng kết ngày 15/12/2026');
  await expect(summary).toContainText('2 bữa ăn · 1 đã ghi nhận · 1 bản nháp');
  await expect(summary.locator('dd')).toHaveText(['402,5 kcal', '14,9 g', '65,4 g', '8 g']);
  await page.getByLabel('Ngày', { exact: true }).fill('2026-12-14');
  await expect(summary.locator('dd').first()).toHaveText('1.000 kcal');
  await expect(summary).toContainText('1 bữa ăn · 1 đã ghi nhận');
  await page.getByLabel('Ngày', { exact: true }).fill('2026-12-13');
  await expect(summary).toHaveCount(0);
});
