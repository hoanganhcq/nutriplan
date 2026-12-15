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
  const unifiedBtn = page.getByRole('button', { name: 'Phân tích bữa ăn và lời khuyên', exact: true });
  await unifiedBtn.click();
  await expect.poll(() => calls).toBe(1);
  await expect(page.getByText(/Đạm 26 g \(22% năng lượng\)/)).toBeVisible();
  await expect(page.getByText(/hạn chế húp hết nước dùng để giảm natri/i)).toBeVisible();
  await expect(page.getByText('HTN_SODIUM', { exact: true })).toBeVisible();
  await expect(page.getByRole('region', { name: 'Lưu ý cần chú ý' })).toBeVisible();
});

test('unified notices collapse duplicate allergen entries into one concise list with dish basis', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('nutriplan-session', JSON.stringify({
    token: 'isolated-llm-test', householdId: 1, name: 'Synthetic family', account: { accountId: 1 },
  })));
  await page.route('**/api/**', async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    if (path === '/api/households/1') return route.fulfill({ json: { data: { householdId: 1 } } });
    if (path === '/api/consents') return route.fulfill({ json: { data: { policyVersion: '0.1', consents: {} } } });
    if (path === '/api/services/vision') return route.fulfill({ json: { status: 'unavailable' } });
    if (path === '/api/members') return route.fulfill({ json: { data: [{ memberId: 2, name: 'An', allergies: ['fish'] }] } });
    if (path === '/api/dishes') return route.fulfill({ json: { data: [], meta: { nextCursor: null } } });
    if (path === '/api/meals/42') {
      return route.fulfill({
        json: {
          data: {
            mealId: 42, memberIds: [2], revision: 2, status: 'draft',
            items: [
              { itemId: 1, dishId: 10, name: 'Canh cải thịt bằm', grams: 200, isEstimate: false },
              { itemId: 2, dishId: 11, name: 'Rau muống, luộc', grams: 150, isEstimate: false },
            ],
            totals: { kcal: 300, proteinG: 20, carbG: 30, fatG: 8, fiberG: 5 },
            missingNutrients: [],
          },
        },
      });
    }
    if (path === '/api/meals/42/explain' && req.method() === 'POST') {
      return route.fulfill({
        json: {
          data: {
            generatedBy: 'llm',
            explanation: 'Ở bữa này bạn nên dặn không nêm nước mắm và tránh chấm nước mắm khi ăn rau muống luộc.',
            clinicalOverview: {
              macroDistribution: { proteinG: 20, carbG: 30, fatG: 8, fiberG: 5, proteinPct: 27, carbPct: 40, fatPct: 24 },
              notes: [
                {
                  kind: 'allergy',
                  severity: 'caution',
                  title: 'Có thể có cá tùy cách nấu',
                  basis: 'Canh cải thịt bằm, Rau muống, luộc (nước mắm/gia vị nêm chấm tùy cách nấu)',
                  detail: 'Xác nhận nguyên liệu/gia vị hoặc bỏ nước chấm trước khi ăn.',
                },
                {
                  kind: 'macro',
                  severity: 'info',
                  title: 'Cơ cấu bữa ăn',
                  basis: '300 kcal; cao nhất: Canh cải thịt bằm (220 kcal)',
                  detail: 'Đạm 20 g (27%) · Bột đường 30 g (40%) · Béo 8 g (24%) · Xơ 5 g',
                },
              ],
            },
            advice: [{
              adviceId: 'ALLERGY_POSSIBLE',
              dishIds: [10, 11],
              dishNames: ['Canh cải thịt bằm', 'Rau muống, luộc'],
              text: 'Món có thể chứa dị nguyên trùng hồ sơ tùy cách nấu.',
              severity: 'caution',
              source: { title: 'Food Allergies', url: 'https://www.fda.gov/', locator: 'Cross-contact' },
            }],
            disclaimer: 'Gợi ý dinh dưỡng mang tính tham khảo.',
          },
        },
      });
    }
    throw new Error(`Unexpected request ${path}`);
  });
  await page.goto('/chup-bua-an?draft=42');
  await page.getByRole('button', { name: 'Phân tích bữa ăn và lời khuyên', exact: true }).click();
  const notesPanel = page.getByRole('region', { name: 'Lưu ý cần chú ý' });
  await expect(notesPanel).toBeVisible();
  await expect(notesPanel.getByText('ALLERGY_POSSIBLE', { exact: true })).toHaveCount(1);
  await expect(notesPanel).toContainText('Canh cải thịt bằm, Rau muống, luộc');
  await expect(notesPanel).toContainText('cao nhất: Canh cải thịt bằm (220 kcal)');
});
