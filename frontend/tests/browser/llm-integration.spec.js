import { test, expect } from '@playwright/test';

// Isolated UI integration: never contacts MySQL or a real LLM.
test('medical advice grants consent at use and rechecks revocation before retry', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('nutriplan-session', JSON.stringify({
    token: 'isolated-llm-test', householdId: 1, name: 'Synthetic family', account: { accountId: 1 },
  })));
  let granted = false;
  let calls = 0;
  await page.route('**/api/**', async route => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    let body;
    if (path === '/api/households/1') body = { data: { householdId: 1 } };
    else if (path === '/api/consents') {
      if (req.method() === 'PUT') {
        expect(req.postDataJSON().consents).toEqual({ llm_explanation: true });
        granted = true;
      }
      body = { data: { policyVersion: '0.1', consents: { store_health_profile: true, llm_explanation: granted } } };
    } else if (path === '/api/services/vision') body = { status: 'unavailable' };
    else if (path === '/api/services/explanation') body = { status: 'available', usesLlm: false };
    else if (path === '/api/members') body = { data: [{ memberId: 2, name: 'Test member' }] };
    else if (path === '/api/dishes') body = { data: [], meta: { nextCursor: null } };
    else if (path === '/api/meals/42/assessments') body = { data: { assessments: [] } };
    else if (path === '/api/meals/42') body = { data: { mealId: 42, memberIds: [2], revision: 3, status: 'draft',
      items: [{ itemId: 1, dishId: 4, name: 'Test food', grams: 100, isEstimate: false }] } };
    else if (path === '/api/meals/42/nutrition') body = { data: { revision: 3, metrics: [] } };
    else if (path === '/api/meals/42/medical-advice') {
      expect(granted).toBe(true);
      expect(req.postDataJSON()).toEqual({ memberId: 2, revision: 3, explainWithLlm: true });
      calls++;
      return route.fulfill({ status: 503, json: { error: { message: 'Synthetic unavailable' } } });
    } else throw new Error(`Unexpected request ${path}`);
    return route.fulfill({ json: body });
  });
  await page.goto('/chup-bua-an?draft=42');
  await page.getByText('Lời khuyên theo bệnh lý', { exact: true }).click();
  const advice = page.getByRole('button', { name: 'Xem lời khuyên theo bệnh lý', exact: true });
  await expect(advice).toBeDisabled();
  await page.getByRole('checkbox', { name: 'Cho phép dùng LLM để giải thích' }).check();
  await advice.click();
  await expect.poll(() => calls).toBe(1);
  // Revocation in another tab: stale UI permission must not authorize another send.
  granted = false;
  await expect(advice).toBeEnabled();
  await advice.click();
  await expect(page.getByText(/Cần đồng ý: Cho phép dùng LLM/)).toBeVisible();
  expect(calls).toBe(1);
});
