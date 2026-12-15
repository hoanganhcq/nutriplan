import { expect, test } from '@playwright/test';

for (const saveFirst of [false, true]) {
  test(`continue recognition after ${saveFirst ? 'saving' : 'reviewing'} a meal starts a fresh upload`, async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem('nutriplan-session', JSON.stringify({
      token: 'continue-recognition-fixture', householdId: 1, name: 'Gia đình kiểm thử', account: { accountId: 1 },
    })));
    let saved = false;
    const uploads = [];
    const mutations = [];
    const totals = { kcal: 100, proteinG: 5, carbG: 10, fatG: 4 };
    const previousMeal = () => ({
      mealId: 42, householdId: 1, memberIds: [3], mealType: 'dinner', revision: 1,
      status: saved ? 'confirmed' : 'draft', recognition: [], warnings: [], totals,
      items: [{ itemId: 5, dishId: 4, name: 'Món trước', grams: 100, isEstimate: false, nutrition: totals }],
    });
    await page.route('**/api/**', async (route) => {
      const request = route.request();
      const path = new URL(request.url()).pathname;
      if (request.method() !== 'GET') mutations.push(`${request.method()} ${path}`);
      let body;
      if (path === '/api/households/1') body = { data: { householdId: 1 } };
      else if (path === '/api/members') body = { data: [
        { memberId: 2, name: 'An', age: 30 }, { memberId: 3, name: 'Bình', age: 35 },
      ] };
      else if (path === '/api/consents') body = { data: { consents: {} } };
      else if (path === '/api/services/vision') body = { status: 'available', provider: 'vietfood', processing: 'local' };
      else if (path === '/api/dishes') body = { data: [], meta: { nextCursor: null } };
      else if (path === '/api/meals/42') body = { data: previousMeal() };
      else if (path === '/api/meals/42/confirm' && request.method() === 'POST') {
        saved = true;
        body = { data: { mealId: 42, status: 'confirmed' } };
      } else if (path === '/api/meals/analyze' && request.method() === 'POST') {
        uploads.push(request.postDataBuffer().toString());
        body = { data: {
          mealId: 42 + uploads.length, householdId: 1, memberIds: [3], mealType: 'dinner',
          revision: 1, status: 'draft', items: [], totals, warnings: [],
          recognition: [{ suggestionId: 8, name: `Món mới ${uploads.length}`, dishes: [] }],
        } };
      } else return route.fulfill({ status: 500, json: { error: { message: `Unexpected ${path}` } } });
      return route.fulfill({ json: body });
    });
    await page.goto('/chup-bua-an?draft=42');
    await expect(page.getByRole('heading', { name: 'Món trước' })).toBeVisible();
    if (saveFirst) {
      await page.getByRole('button', { name: 'Ghi nhận bữa ăn vào nhật ký', exact: true }).click();
      await expect(page.getByRole('heading', { name: 'Bữa ăn đã ghi nhận', exact: true })).toBeVisible();
    }
    for (let index = 1; index <= 2; index++) {
      await page.getByRole('button', { name: 'Tiếp tục nhận diện', exact: true }).click();
      await expect(page).toHaveURL(/\/chup-bua-an$/);
      await expect(page.getByRole('heading', { name: 'Tải ảnh bữa ăn', exact: true })).toBeFocused();
      await expect(page.getByRole('heading', { name: 'Món trước', exact: true })).toHaveCount(0);
      await expect(page.getByRole('combobox', { name: /^Thành viên/ })).toHaveValue('3');
      await expect(page.getByRole('combobox', { name: /^Loại bữa/ })).toHaveValue('dinner');
      await expect(page.getByRole('button', { name: 'Nhận diện món ăn', exact: true })).toBeDisabled();
      await expect(page.locator('input[name=images]')).toHaveValue('');
      await page.locator('input[name=images]').setInputFiles({
        name: `new-${index}.png`, mimeType: 'image/png', buffer: Buffer.from(`new-image-${index}`),
      });
      await page.getByRole('button', { name: 'Nhận diện món ăn', exact: true }).click();
      await expect(page.getByRole('heading', { name: `Món mới ${index}`, exact: true })).toBeVisible();
      await expect(page).toHaveURL(new RegExp(`draft=${42 + index}$`));
      expect(uploads[index - 1]).toContain(`new-${index}.png`);
      expect(uploads[index - 1]).toContain('dinner');
    }
    expect(mutations).toEqual([
      ...(saveFirst ? ['POST /api/meals/42/confirm'] : []),
      'POST /api/meals/analyze', 'POST /api/meals/analyze',
    ]);
    expect(saved).toBe(saveFirst);
  });
}
