import { randomUUID } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { expect, test } from '@playwright/test';

const origin = process.env.LIVE_NUTRIPLAN_UI_URL;
const mealPhoto = fileURLToPath(new URL('../../../data/FE_images/an-gi-94-16715878747321412948503.jpg', import.meta.url));

test.skip(!origin, 'Requires a live local NutriPlan backed by disposable MySQL');
test.use({ baseURL: origin });
test.setTimeout(90000);

async function signedIn(page, profiles) {
  const suffix = randomUUID();
  const register = await page.request.post('/api/auth/register', {
    data: {
      email: 'live-' + suffix + '@example.test', password: 'Disposable run ' + suffix,
      householdName: 'Gia đình kiểm thử', termsAccepted: true,
    }
  });
  expect(register.ok()).toBeTruthy();
  const { data: session } = await register.json();
  const headers = { Authorization: 'Bearer ' + session.token };
  const consent = await page.request.put('/api/consents', {
    headers, data: {
      householdId: session.householdId, policyVersion: '0.1', consents: { store_health_profile: true },
    }
  });
  expect(consent.ok(), `PUT /consents returned ${consent.status()}`).toBeTruthy();
  const members = [];
  for (const profile of profiles) {
    const created = await page.request.post('/api/members', {
      headers, data: {
        householdId: session.householdId, age: 35, ...profile,
      }
    });
    expect(created.ok(), `POST /members returned ${created.status()}`).toBeTruthy();
    members.push((await created.json()).data);
  }
  await page.addInitScript((saved) => localStorage.setItem('nutriplan-session', JSON.stringify(saved)), session);
  return { members, headers, session };
}

function waitForPost(page, suffix) {
  return page.waitForResponse((response) =>
    new URL(response.url()).pathname.endsWith(suffix) && response.request().method() === 'POST',
  ).then(async (response) => {
    const body = await response.json();
    expect(response.ok(), JSON.stringify(body.error ?? {})).toBeTruthy();
    return body.data;
  });
}

test('real photo recognition, persisted variant, nutrition, live LLM and diary', async ({ page }) => {
  await signedIn(page, [{ name: 'An', conditions: ['hypertension'] }]);
  await page.goto('/chup-bua-an');
  const file = page.locator('input[name=images]');
  await expect(file).toBeEnabled();
  await file.setInputFiles(mealPhoto);
  const upload = waitForPost(page, '/meals/analyze');
  await page.getByRole('button', { name: 'Nhận diện món ăn' }).click();
  const draft = await upload;
  const canh = draft.recognition.find((suggestion) => suggestion.name === 'Canh');
  expect(canh.dishes.map((dish) => dish.name)).toEqual(expect.arrayContaining([
    'Canh cua rau đay mồng tơi', 'Canh chua cá lóc', 'Canh rau ngót nấu thịt',
  ]));
  await expect(page).toHaveURL(/draft=\d+/);
  await page.reload();
  const suggestion = page.getByRole('article').filter({ has: page.getByRole('heading', { name: 'Canh', exact: true }) });
  await suggestion.getByRole('combobox', { name: 'Món', exact: true }).selectOption({ label: 'Canh rau ngót nấu thịt' });
  await suggestion.getByLabel('Khối lượng (g)').fill('150');
  const accepted = waitForPost(page, '/items');
  await suggestion.getByRole('button', { name: 'Xác nhận món và gram' }).click();
  const confirmedPortion = await accepted;
  expect(confirmedPortion.items[0].regions).toEqual(canh.regions);
  expect(confirmedPortion.totals.kcal).toBeGreaterThan(0);
  expect(confirmedPortion.totals.extraNutrients.calcium.value).toBeGreaterThan(0);
  expect(confirmedPortion.totals.extraNutrients.calcium.value).toBe(
    confirmedPortion.items[0].nutrition.extraNutrients.calcium.value,
  );
  await expect(page.getByRole('button', { name: 'Đánh giá dinh dưỡng' })).toHaveCount(0);
  const explanation = waitForPost(page, '/explain');
  await page.getByRole('button', { name: 'Phân tích bữa ăn và lời khuyên' }).click();
  const advice = await explanation;
  expect(advice.generatedBy).toBe('llm');
  expect(advice.mealRevision).toBe(confirmedPortion.revision);
  expect(advice.advice[0].source.url).toMatch(/^https:\/\/(www\.nhlbi\.nih\.gov|viendinhduong\.vn|www\.who\.int)\//);
  await expect(page.getByText(advice.advice[0].adviceId, { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Ghi nhận bữa ăn vào nhật ký' }).click();
  await expect(page.getByRole('heading', { name: 'Bữa ăn đã ghi nhận' })).toBeVisible();
  await page.getByRole('link', { name: 'Mở nhật ký' }).click();
  await expect(page.getByRole('heading', { name: 'Canh rau ngót nấu thịt' })).toBeVisible();
});

test('blank photo permits manual search and a completed meal', async ({ page }) => {
  await signedIn(page, [{ name: 'Người thử', allergies: ['peanut'] }]);
  await page.goto('/chup-bua-an');
  const file = page.locator('input[name=images]');
  await expect(file).toBeEnabled();
  await file.setInputFiles({
    name: 'blank.png', mimeType: 'image/png',
    buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aKdcAAAAASUVORK5CYII=', 'base64'),
  });
  const upload = waitForPost(page, '/meals/analyze');
  await page.getByRole('button', { name: 'Nhận diện món ăn' }).click();
  expect((await upload).recognition).toEqual([]);
  await page.getByRole('searchbox', { name: 'Tìm theo tên món' }).fill('com trang');
  await page.getByRole('combobox', { name: 'Món', exact: true }).selectOption({ label: 'Cơm trắng chín, gạo hạt dài' });
  await page.getByLabel('Khối lượng (g)').fill('200');
  const accepted = waitForPost(page, '/items');
  await page.getByRole('button', { name: 'Thêm món' }).click();
  expect((await accepted).totals.kcal).toBe(260);
  await page.getByRole('button', { name: 'Ghi nhận bữa ăn vào nhật ký' }).click();
  await expect(page.getByRole('heading', { name: 'Bữa ăn đã ghi nhận' })).toBeVisible();
});

test('real bounding boxes and manual labels stay tied to the original photo', async ({ page }) => {
  const { headers } = await signedIn(page, [{ name: 'An' }]);
  await page.setViewportSize({ width: 420, height: 880 });
  await page.goto('/chup-bua-an');
  await page.getByLabel('Chọn ảnh bữa ăn', { exact: true }).setInputFiles(mealPhoto);
  const upload = waitForPost(page, '/meals/analyze');
  await page.getByRole('button', { name: 'Nhận diện món ăn' }).click();
  const draft = await upload;
  const preview = page.getByRole('region', { name: 'Ảnh bữa ăn', exact: true });
  await expect(preview).toBeFocused();
  const canh = draft.recognition.find((suggestion) => suggestion.name === 'Canh');
  const detected = preview.locator('.detection-box--suggested').filter({ hasText: /^Canh$/ }).first();
  await expect(detected).toBeVisible();
  expect(Number.parseFloat(await detected.evaluate((box) => box.style.left)))
    .toBeCloseTo(canh.regions[0].bbox[0] * 100);

  const chooseRegion = preview.getByRole('button', { name: 'Khoanh món chưa nhận diện' });
  await chooseRegion.click();
  const frame = preview.getByRole('group', { name: 'Vùng ảnh để chọn món' });
  await frame.press('Enter');
  await frame.press('Shift+ArrowUp');
  await frame.press('Shift+ArrowRight');
  const estimate = waitForPost(page, '/portion-estimate');
  await frame.press('Enter');
  expect((await estimate).grams).toBeGreaterThan(0);
  await expect(preview.locator('.detection-box--pending')).toBeVisible();

  await preview.getByRole('searchbox', { name: 'Tìm món trong vùng' }).fill('com trang');
  await preview.getByRole('combobox', { name: 'Món', exact: true }).selectOption({ label: 'Cơm trắng chín, gạo hạt dài' });
  await preview.getByLabel('Khối lượng (g)').fill('125');
  const save = waitForPost(page, '/items/region');
  await preview.getByRole('button', { name: 'Lưu món trong vùng' }).click();
  const saved = (await save).items[0];
  const [region] = saved.regions;
  expect(region.imageIndex).toBe(0);
  expect(region.bbox[0]).toBeCloseTo(.5);
  expect(region.bbox[1]).toBeCloseTo(.4);
  expect(saved.grams).toBe(125);
  await expect(preview.locator('.detection-box--saved').getByText(saved.name)).toBeVisible();
  await expect(preview.locator('.detection-box--pending')).toHaveCount(0);

  await chooseRegion.click();
  await frame.scrollIntoViewIfNeeded();
  const bounds = await frame.boundingBox();
  await page.mouse.move(bounds.x + bounds.width * .12, bounds.y + bounds.height * .15);
  await page.mouse.down();
  await page.mouse.move(bounds.x + bounds.width * .31, bounds.y + bounds.height * .35, { steps: 4 });
  await page.mouse.up();
  await expect(preview.locator('.detection-box--pending')).toBeVisible();
  await preview.getByRole('button', { name: 'Bỏ vùng đã chọn' }).click();
  await expect(preview.locator('.detection-box--pending')).toHaveCount(0);

  const path = `/api/meals/${draft.mealId}`;
  const replay = await page.request.post(`${path}/items`, {
    headers, data: {
      dishId: saved.dishId, grams: 125, confirmWeight: true, region, expectedRevision: draft.revision,
    }
  });
  expect(replay.status()).toBe(409);
  const wrongPhoto = await page.request.post(`${path}/portion-estimate`, {
    headers, multipart: {
      image: { name: 'other.png', mimeType: 'image/png', buffer: Buffer.from('89504e470d0a1a0a', 'hex') },
      bbox: JSON.stringify(region.bbox), imageIndex: '0',
    }
  });
  expect(wrongPhoto.status()).toBe(422);
  expect((await wrongPhoto.json()).error.code).toBe('MEAL_IMAGE_MISMATCH');

  await page.reload();
  const restore = page.getByLabel('Chọn lại ảnh gốc');
  await restore.setInputFiles({ name: 'other.png', mimeType: 'image/png', buffer: Buffer.from('different photo') });
  await expect(page.getByRole('alert')).toContainText('Ảnh này khác ảnh');
  await restore.setInputFiles(mealPhoto);
  await expect(preview.locator('.detection-box--saved').getByText(saved.name)).toBeVisible();
  await expect(detected).toBeVisible();

  const removed = await page.request.delete(`${path}/items/${saved.itemId}`, { headers });
  expect(removed.ok()).toBeTruthy();
  const undone = await page.request.post(`${path}/undo`, { headers, data: { steps: 1 } });
  expect(undone.ok()).toBeTruthy();
  expect((await undone.json()).data.meal.items[0].regions).toEqual([region]);

  await page.getByRole('button', { name: 'Ghi nhận bữa ăn vào nhật ký' }).click();
  await expect(page.getByRole('heading', { name: 'Bữa ăn đã ghi nhận' })).toBeVisible();
  await expect(preview.locator('.detection-box--saved')).toHaveCount(1);
  await expect(preview.locator('.detection-box--suggested')).toHaveCount(0);
  await expect(chooseRegion).toHaveCount(0);
  const confirmed = await page.request.get(path, { headers });
  expect((await confirmed.json()).data.items[0].regions).toEqual([region]);
});

test('daily menu uses recipe evidence for a profile with an allergy', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await signedIn(page, [{ name: 'An', allergies: ['peanut'], energyGoalKcal: 2000 }]);
  await page.goto('/thuc-don');
  await expect(page.getByLabel('Chế độ')).toHaveCount(0);
  await expect(page.getByText('Dị ứng trong hồ sơ: Đậu phộng.')).toBeVisible();
  const draftRequest = waitForPost(page, '/menu-plans/draft');
  await page.getByRole('button', { name: 'Tạo thực đơn' }).click();
  const draft = await draftRequest;
  expect(draft.planId).toBeUndefined();
  const request = waitForPost(page, '/menu-plans/confirm');
  await page.getByRole('button', { name: 'Xác nhận và lưu thực đơn' }).click();
  const plan = await request;
  expect(plan.planId).toBeGreaterThan(0);
  expect(plan.days[0].meals.map((meal) => meal.mealType)).toEqual(['breakfast', 'lunch', 'dinner']);
  await expect(page.getByRole('heading', { name: /^Thực đơn \d/ })).toBeFocused();
  await expect(page.getByText(/Kiểm tra nguyên liệu thực tế và khả năng tiếp xúc chéo/)).toBeVisible();
  await expect(page.locator('.menu-source').first()).toHaveAttribute('href', /^https?:\/\//);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});

test('home menu uses tastes, live LLM and the shared and partial flows', async ({ page }) => {
  const { members } = await signedIn(page, [
    { name: 'An', conditions: ['hypertension'], allergies: ['peanut'], preferences: ['chua'] },
    { name: 'Bình', conditions: ['diabetes', 'kidney_disease'], energyGoalKcal: 2100 },
    { name: 'Chi', allergies: ['soy', 'fish', 'wheat'], texture: 'other' },
  ]);
  await page.goto('/');
  await page.getByRole('main').getByRole('link', { name: 'Gợi ý thực đơn', exact: true }).click();
  await expect(page).toHaveURL(/\/thuc-don$/);
  await page.getByRole('checkbox', { name: 'An', exact: true }).check();
  await expect(page.getByRole('group', { name: 'Khẩu vị của An' }).getByRole('checkbox', { name: 'Chua' })).toBeChecked();
  await page.getByRole('checkbox', { name: 'Bình', exact: true }).check();
  await page.getByRole('group', { name: 'Khẩu vị của Bình' }).getByRole('checkbox', { name: 'Đắng' }).check();
  const request = waitForPost(page, '/suggest-meal');
  await page.getByRole('button', { name: 'Gợi ý bữa ăn' }).click();
  const result = await request;
  expect(result.generatedBy).toBe('llm');
  expect(result.status).toBe('shared');
  expect(result.members.map((diner) => diner.memberId)).toEqual(members.slice(0, 2).map((diner) => diner.memberId));
  expect(result.members[0].items.map((item) => item.dishId)).toEqual(result.members[1].items.map((item) => item.dishId));
  expect(result.totals.kcal).toBeCloseTo(result.members[0].totals.kcal + result.members[1].totals.kcal, 2);
  await expect(page.getByText('HTN_SODIUM', { exact: true })).toBeVisible();
  await expect(page.getByText('DM_CKD_PLAN', { exact: true })).toBeVisible();
  await page.getByRole('checkbox', { name: 'Chi', exact: true }).check();
  const secondRequest = waitForPost(page, '/suggest-meal');
  await page.getByRole('button', { name: 'Gợi ý bữa ăn' }).click();
  const second = await secondRequest;
  expect(second.status).toBe('partial');
  expect(second.members.find((diner) => diner.memberId === members[2].memberId).items).toHaveLength(0);
  await expect(page.getByText(/Chưa tìm được tổ hợp cho người dị ứng/)).toBeVisible();
});

test('separate dishes are offered for diners with incompatible textures', async ({ page }) => {
  await signedIn(page, [
    { name: 'An', texture: 'soft', conditions: ['hypertension'] },
    { name: 'Bình', texture: 'liquid' },
  ]);
  await page.goto('/thuc-don/hom-nay');
  await page.getByRole('combobox', { name: 'Bữa muốn gợi ý' }).selectOption('snack');
  await page.getByRole('checkbox', { name: 'An', exact: true }).check();
  await page.getByRole('checkbox', { name: 'Bình', exact: true }).check();
  await page.waitForTimeout(6000);
  const request = waitForPost(page, '/suggest-meal');
  await page.getByRole('button', { name: 'Gợi ý bữa ăn' }).click();
  const result = await request;
  expect(result.generatedBy).toBe('llm');
  expect(result.status).toBe('individual');
  expect(result.members[0].items[0].dishId).not.toBe(result.members[1].items[0].dishId);
  await expect(page.getByRole('heading', { name: /Có món riêng theo hồ sơ/ })).toBeVisible();
  await expect(page.getByText('HTN_SODIUM', { exact: true })).toBeVisible();
  await expect(page.getByText('Cần lưu ý', { exact: true })).toBeVisible();
});
