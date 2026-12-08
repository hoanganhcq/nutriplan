import { test, expect } from '@playwright/test';

// UI-only isolated fixture. Real checkpoint and HTTP/provider/proxy integration
// are covered separately; never claim this fixture is a live cloud E2E.
async function setup(page, { offline = false, uploadFails = false } = {}) {
  await page.addInitScript(() => localStorage.setItem('nutriplan-session', JSON.stringify({
    token: 'isolated-ui-session-fixture', householdId: 1, name: 'Test family', account: { accountId: 1 },
  })));
  const analyzed = [];
  await page.route('**/api/**', async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    let body;
    if (path === '/api/households/1') body = { data: { householdId: 1, name: 'Test family' } };
    else if (path === '/api/consents') body = { data: { policyVersion: '0.1', consents: { send_image_to_ai_provider: true } } };
    else if (path === '/api/services/vision') body = { status: offline ? 'unavailable' : 'available', provider: 'http', processing: 'external' };
    else if (path === '/api/services/explanation') body = { status: 'available', usesLlm: false };
    else if (path === '/api/members') body = { data: [{ memberId: 2, name: 'Test member' }] };
    else if (path === '/api/dishes') body = { data: [{ dishId: 4, name: 'Test food' }], meta: { nextCursor: null } };
    else if (path === '/api/meals/analyze') {
      analyzed.push(request);
      expect(request.headers()['content-type']).toContain('multipart/form-data; boundary=');
      expect(request.postDataBuffer().toString()).toContain('name="useExternalVision"');
      return route.fulfill({ status: uploadFails ? 503 : 201, json: uploadFails
        ? { error: { code: 'VISION_UNAVAILABLE' } }
        : { data: { mealId: 42, memberIds: [2], items: [], status: 'draft', totals: {},
          recognition: [{ name: 'Test model label', confidence: .9, grams: 120, dishes: [{ dishId: 4, name: 'Test food' }] }] } } });
    } else return route.fulfill({ status: 500, json: { error: { message: `Unexpected fixture ${path}` } } });
    return route.fulfill({ json: body });
  });
  await page.goto('/chup-bua-an');
  return analyzed;
}

test('offline AI retains manual meal controls', async ({ page }) => {
  await setup(page, { offline: true });
  await expect(page.getByText('Nhận diện ảnh chưa sẵn sàng.', { exact: false })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Nhận diện món ăn' })).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Thêm món', exact: true })).toBeEnabled();
});

test('multipart recognition is presented as suggestions, not confirmed foods', async ({ page }) => {
  const analyzed = await setup(page);
  await page.locator('input[type=file]').setInputFiles({ name: 'meal.png', mimeType: 'image/png', buffer: Buffer.from('fixture only') });
  await page.getByRole('button', { name: 'Nhận diện món ăn' }).click();
  await expect(page.getByRole('heading', { name: 'Gợi ý từ ảnh' })).toBeVisible();
  await expect(page.getByText('Test model label', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Xác nhận món và gram' })).toBeVisible();
  expect(analyzed).toHaveLength(1);
});

test('PC offline during upload enables manual fallback with clear error', async ({ page }) => {
  await setup(page, { uploadFails: true });
  await page.locator('input[type=file]').setInputFiles({ name: 'meal.png', mimeType: 'image/png', buffer: Buffer.from('fixture only') });
  await page.getByRole('button', { name: 'Nhận diện món ăn' }).click();
  await expect(page.getByRole('alert')).toContainText('Bạn có thể nhập món thủ công');
  await expect(page.getByRole('button', { name: 'Nhận diện món ăn' })).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Thêm món', exact: true })).toBeEnabled();
});

test('oversized image is rejected before API upload', async ({ page }) => {
  const analyzed = await setup(page);
  await page.locator('input[type=file]').setInputFiles({ name: 'big.png', mimeType: 'image/png', buffer: Buffer.alloc(3 * 1024 * 1024 + 1) });
  await page.getByRole('button', { name: 'Nhận diện món ăn' }).click();
  await expect(page.getByRole('alert')).toContainText('Ảnh tối đa 3 MiB');
  expect(analyzed).toHaveLength(0);
});
