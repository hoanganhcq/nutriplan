import { test, expect } from '@playwright/test';

// Isolated UI integration: never contacts MySQL or a real LLM.
test('unified meal meaning and advice calls explain directly with natural summary and clinical overview', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('nutriplan-session', JSON.stringify({
    token: 'isolated-llm-test', householdId: 1, name: 'Synthetic family', account: { accountId: 1 },
  })));
  let calls = 0;
  await page.route('**/api/**', async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    let body;
    if (path === '/api/households/1') body = { data: { householdId: 1 } };
    else if (path === '/api/consents') {
      body = { data: { policyVersion: '0.1', consents: { store_health_profile: true, llm_explanation: false } } };
    } else if (path === '/api/services/vision') body = { status: 'unavailable' };
    else if (path === '/api/members') body = { data: [{ memberId: 2, name: 'Test member', conditions: ['hypertension'] }] };
    else if (path === '/api/dishes') body = { data: [], meta: { nextCursor: null } };
    else if (path === '/api/meals/42') {
      body = {
        data: {
          mealId: 42,
          memberIds: [2],
          revision: 3,
          status: 'draft',
          items: [{ itemId: 1, dishId: 4, name: 'Phở bò', grams: 400, isEstimate: false }],
          totals: { kcal: 480, proteinG: 26, carbG: 62, fatG: 14, sodiumMg: 1200 },
          missingNutrients: [],
        },
      };
    } else if (path === '/api/meals/42/explain' && req.method() === 'POST') {
      expect(req.postDataJSON()).toEqual({ memberId: 2, mealRevision: 3, maxWords: 160 });
      calls += 1;
      body = {
        data: {
          generatedBy: 'llm',
          explanation: 'Bữa ăn cung cấp 480 kcal với tỷ lệ đạm và bột đường cân đối; vì bạn bị tăng huyết áp nên hạn chế húp hết nước dùng để giảm natri.',
          clinicalOverview: {
            macroDistribution: { proteinG: 26, carbG: 62, fatG: 14, proteinPct: 22, carbPct: 52, fatPct: 26 },
            allergenAlerts: [],
            comorbidityNote: null,
            highlights: ['Natri bữa này (1200 mg) tương đương ~60% mốc tham chiếu 2.000 mg/ngày của WHO.'],
          },
          advice: [{
            adviceId: 'HTN_SODIUM',
            text: 'Hạn chế nước dùng mặn và nước chấm.',
            severity: 'caution',
            source: { title: 'WHO Sodium Guideline', url: 'https://www.who.int/', locator: 'Adult <2000 mg/day' },
          }],
          disclaimer: 'Gợi ý dinh dưỡng mang tính tham khảo.',
        },
      };
    } else throw new Error(`Unexpected request ${path}`);
    return route.fulfill({ json: body });
  });

  await page.goto('/chup-bua-an?draft=42');
  await expect(page.getByText('Lời khuyên theo bệnh lý')).toHaveCount(0);
  const unifiedBtn = page.getByRole('button', { name: 'Ý nghĩa bữa ăn và lời khuyên', exact: true });
  await unifiedBtn.click();
  await expect.poll(() => calls).toBe(1);
  await expect(page.getByText(/Đạm 26 g \(22% năng lượng\)/)).toBeVisible();
  await expect(page.getByText(/hạn chế húp hết nước dùng để giảm natri/i)).toBeVisible();
  await expect(page.getByText('HTN_SODIUM', { exact: true })).toBeVisible();
});
