import { test, expect } from '@playwright/test';

// UI-only isolated fixture. Real checkpoint and HTTP/provider/proxy integration
// are covered separately; never claim this fixture is a live cloud E2E.
async function setup(page, { offline = false, uploadFails = false, onVisionPoll = () => {}, consentGranted = true, visionGate, withPhoto = false } = {}) {
  await page.addInitScript(() => localStorage.setItem('nutriplan-session', JSON.stringify({
    token: 'isolated-ui-session-fixture', householdId: 1, name: 'Test family', account: { accountId: 1 },
  })));
  const analyzed = [];
  let granted = consentGranted;
  await page.route('**/api/**', async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    let body;
    if (path === '/api/households/1') body = { data: { householdId: 1, name: 'Test family' } };
    else if (path === '/api/consents') {
      if (request.method() === 'PUT') {
        expect(request.postDataJSON().consents.send_image_to_ai_provider).toBe(true);
        granted = true;
      }
      body = { data: { policyVersion: '0.1', consents: { send_image_to_ai_provider: granted } } };
    }
    else if (path === '/api/services/vision') {
      onVisionPoll();
      if (visionGate) await visionGate;
      body = { status: offline ? 'unavailable' : 'available', provider: 'http', processing: 'external' };
    }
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
          ...(withPhoto ? { imageDigests: ['fixture-digest'], revision: 1 } : {}),
          recognition: [{ name: 'Test model label', confidence: .9, grams: 120, dishes: [{ dishId: 4, name: 'Test food' }] }] } } });
    } else return route.fulfill({ status: 500, json: { error: { message: `Unexpected fixture ${path}` } } });
    return route.fulfill({ json: body });
  });
  await page.goto('/chup-bua-an');
  return analyzed;
}

test('offline AI retains manual meal controls', async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await setup(page, { offline: true });
  const status = page.getByRole('status').filter({ hasText: 'Nhận diện ảnh tạm thời chưa khả dụng' });
  await expect(status).toBeVisible();
  await expect(status.locator('svg')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Nhận diện món ăn' })).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Thêm món', exact: true })).toBeEnabled();
  await expect(page.getByLabel('Chọn ảnh bữa ăn', { exact: true })).toBeDisabled();
  await page.screenshot({ path: testInfo.outputPath('capture-offline-mobile.png'), fullPage: true });
  await page.getByRole('button', { name: 'Chọn món thủ công' }).click();
  await expect(page.getByRole('heading', { name: 'Thêm món từ danh mục' })).toBeFocused();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});

test('multipart recognition is presented as suggestions, not confirmed foods', async ({ page }) => {
  await page.clock.install();
  const analyzed = await setup(page);
  await page.locator('input[type=file]').setInputFiles({ name: 'meal.png', mimeType: 'image/png', buffer: Buffer.from('fixture only') });
  await page.getByRole('button', { name: 'Nhận diện món ăn' }).click();
  await expect(page.getByRole('heading', { name: 'Gợi ý từ ảnh' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Gợi ý từ ảnh' })).toBeFocused();
  await expect(page.getByText('Test model label', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Xác nhận món và gram' })).toBeVisible();
  const toast = page.getByRole('status').filter({ hasText: 'Đã xử lý ảnh bữa ăn.' });
  await expect(toast).toHaveCSS('position', 'fixed');
  await expect(toast).toHaveCSS('right', '16px');
  await page.clock.runFor(2000);
  await expect(toast).toHaveCount(0);
  expect(analyzed).toHaveLength(1);
});

test('saving a drawn region attaches the photo without showing learning controls', async ({ page }) => {
  await setup(page, { withPhoto: true });
  await page.route('**/api/meals/42/portion-estimate', (route) => route.fulfill({ json: { data: { grams: 125 } } }));
  await page.route('**/api/meals/42/items/region', async (route) => {
    const request = route.request();
    const form = await new Response(request.postDataBuffer(), {
      headers: { 'content-type': request.headers()['content-type'] },
    }).formData();
    expect(form.get('image').name).toBe('meal.png');
    const label = JSON.parse(form.get('item'));
    expect(label).toMatchObject({ dishId: 4, grams: 125, confirmWeight: true, expectedRevision: 1 });
    expect(label.region.imageIndex).toBe(0);
    expect(label.region.bbox[2]).toBeGreaterThan(label.region.bbox[0]);
    return route.fulfill({ status: 201, json: { data: {
      mealId: 42, memberIds: [2], status: 'draft', totals: {},
      imageDigests: ['fixture-digest'], revision: 2, recognition: [], items: [],
    } } });
  });
  await page.getByLabel('Chọn ảnh bữa ăn', { exact: true }).setInputFiles({
    name: 'meal.png', mimeType: 'image/png',
    buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jS5sAAAAASUVORK5CYII=', 'base64'),
  });
  await page.getByRole('button', { name: 'Nhận diện món ăn' }).click();
  await page.getByRole('button', { name: 'Khoanh món chưa nhận diện' }).click();
  const photo = page.getByRole('group', { name: 'Vùng ảnh để chọn món' });
  await photo.press('Enter');
  await photo.press('Shift+ArrowRight');
  await photo.press('Shift+ArrowDown');
  await photo.press('Enter');
  const region = page.getByRole('article').filter({ hasText: 'Món trong vùng đã chọn' });
  await expect(region.getByLabel('Khối lượng (g)')).toHaveValue('125');
  await expect(page.getByText('Đánh giá kết quả nhận diện món ăn', { exact: true })).toHaveCount(0);
  await region.getByRole('button', { name: 'Lưu món trong vùng' }).click();
  await expect(page.getByText('Đã thêm món vào bữa ăn.', { exact: true })).toBeVisible();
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
  await expect(page.getByRole('button', { name: 'Nhận diện món ăn' })).toBeDisabled();
  await expect(page.getByRole('alert')).toContainText('Ảnh tối đa 3 MiB');
  expect(analyzed).toHaveLength(0);
});

test('readiness waits a minute and hidden tabs do not poll', async ({ page }) => {
  await page.clock.install();
  let polls = 0;
  await setup(page, { onVisionPoll: () => { polls++; } });
  await expect(page.getByText('Nhận diện ảnh đã sẵn sàng', { exact: true })).toBeVisible();
  expect(polls).toBe(1);
  await page.clock.runFor(30000);
  expect(polls).toBe(1);
  await page.clock.runFor(30000);
  await expect.poll(() => polls).toBe(2);
  // Deterministic visibility fixture, not a claim about production browser state.
  await page.evaluate(() => Object.defineProperty(document, 'hidden', { configurable: true, value: true }));
  await page.clock.runFor(180000);
  expect(polls).toBe(2);
  await page.evaluate(() => {
    Object.defineProperty(document, 'hidden', { configurable: true, value: false });
    document.dispatchEvent(new Event('visibilitychange'));
  });
  await expect.poll(() => polls).toBe(3);
});

test('ready guidance explains disabled action and preserves explicit image consent', async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  const analyzed = await setup(page, { consentGranted: false });
  await expect(page.getByRole('status').filter({ hasText: 'Nhận diện ảnh đã sẵn sàng' })).toBeVisible();
  await expect(page.getByText('Chọn một ảnh để bật nút nhận diện.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Nhận diện món ăn' })).toBeDisabled();
  await expect(page.getByText(/Hãy kiểm tra chất lượng ảnh trước khi gửi/)).toBeVisible();
  await page.getByLabel('Chọn ảnh bữa ăn', { exact: true }).focus();
  await expect(page.getByLabel('Chọn ảnh bữa ăn', { exact: true })).toBeFocused();
  await page.screenshot({ path: testInfo.outputPath('capture-ready-desktop.png'), fullPage: true });
  await page.getByLabel('Chọn ảnh bữa ăn', { exact: true }).setInputFiles({ name: 'meal.png', mimeType: 'image/png', buffer: Buffer.from('fixture only') });
  await page.getByRole('button', { name: 'Nhận diện món ăn' }).click();
  expect(analyzed).toHaveLength(0);
  await expect(page.getByRole('checkbox', { name: 'Cho phép gửi ảnh đến dịch vụ nhận diện bên ngoài' })).toHaveAttribute('required', '');
  await page.getByRole('checkbox', { name: 'Cho phép gửi ảnh đến dịch vụ nhận diện bên ngoài' }).check();
  await page.getByRole('button', { name: 'Nhận diện món ăn' }).click();
  await expect(page.getByRole('heading', { name: 'Gợi ý từ ảnh' })).toBeVisible();
  expect(analyzed).toHaveLength(1);
});

test('checking readiness does not report a service failure prematurely', async ({ page }) => {
  let release;
  const visionGate = new Promise((resolve) => { release = resolve; });
  await setup(page, { visionGate });
  try {
    await expect(page.getByRole('status').filter({ hasText: 'Đang kiểm tra dịch vụ nhận diện…' })).toBeVisible();
    await expect(page.getByText('Nhận diện ảnh tạm thời chưa khả dụng', { exact: true })).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Nhận diện món ăn' })).toBeDisabled();
  } finally { release(); }
  await expect(page.getByText('Nhận diện ảnh đã sẵn sàng', { exact: true })).toBeVisible();
});

test('can cumulatively add up to 5 images, remove one, and render boxes per image', async ({ page }) => {
  const tinyPng = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jS5sAAAAASUVORK5CYII=', 'base64');
  await page.addInitScript(() => localStorage.setItem('nutriplan-session', JSON.stringify({
    token: 'multi-photo-fixture', householdId: 1, name: 'Test family', account: { accountId: 1 },
  })));
  let uploadedNames = [];
  await page.route('**/api/**', async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (path === '/api/households/1') return route.fulfill({ json: { data: { householdId: 1, name: 'Test family' } } });
    if (path === '/api/consents') return route.fulfill({ json: { data: { consents: {} } } });
    if (path === '/api/services/vision') return route.fulfill({ json: { status: 'available', provider: 'vietfood', processing: 'local' } });
    if (path === '/api/members') return route.fulfill({ json: { data: [{ memberId: 2, name: 'An' }] } });
    if (path === '/api/dishes') return route.fulfill({ json: { data: [{ dishId: 4, name: 'Cơm trắng' }], meta: { nextCursor: null } } });
    if (path === '/api/meals/analyze') {
      const form = await new Response(request.postDataBuffer(), {
        headers: { 'content-type': request.headers()['content-type'] },
      }).formData();
      uploadedNames = form.getAll('images').map((item) => item.name);
      return route.fulfill({
        status: 201,
        json: {
          data: {
            mealId: 55, memberIds: [2], items: [], status: 'draft', totals: {}, revision: 1,
            imageDigests: ['d0', 'd1', 'd2'],
            recognition: [
              { suggestionId: 1, name: 'Cơm', confidence: 0.9, grams: 150, dishes: [{ dishId: 4, name: 'Cơm trắng' }], regions: [{ imageIndex: 0, bbox: [0.1, 0.1, 0.5, 0.5] }] },
              { suggestionId: 2, name: 'Phở', confidence: 0.88, grams: 300, dishes: [{ dishId: 4, name: 'Cơm trắng' }], regions: [{ imageIndex: 2, bbox: [0.2, 0.2, 0.8, 0.8] }] },
            ],
          },
        },
      });
    }
    return route.fulfill({ status: 500, json: { error: { message: `Unexpected ${path}` } } });
  });
  await page.goto('/chup-bua-an');
  const input = page.getByLabel('Chọn ảnh bữa ăn', { exact: true });
  await input.setInputFiles({ name: 'photo-1.png', mimeType: 'image/png', buffer: tinyPng });
  await input.setInputFiles({ name: 'photo-2.png', mimeType: 'image/png', buffer: tinyPng });
  await input.setInputFiles([
    { name: 'photo-3.png', mimeType: 'image/png', buffer: tinyPng },
    { name: 'photo-4.png', mimeType: 'image/png', buffer: tinyPng },
  ]);
  await expect(page.getByRole('list', { name: 'Danh sách ảnh đã chọn' }).getByRole('listitem')).toHaveCount(4);
  await page.getByRole('button', { name: 'Bỏ ảnh 2' }).click();
  await expect(page.getByRole('list', { name: 'Danh sách ảnh đã chọn' }).getByRole('listitem')).toHaveCount(3);
  await page.getByRole('button', { name: 'Nhận diện món ăn' }).click();
  expect(uploadedNames).toEqual(['photo-1.png', 'photo-3.png', 'photo-4.png']);
  await expect(page.getByRole('region', { name: 'Ảnh bữa ăn 1' }).locator('.detection-box--suggested')).toHaveCount(1);
  await expect(page.getByRole('region', { name: 'Ảnh bữa ăn 2' }).locator('.detection-box--suggested')).toHaveCount(0);
  await expect(page.getByRole('region', { name: 'Ảnh bữa ăn 3' }).locator('.detection-box--suggested')).toHaveCount(1);
});
