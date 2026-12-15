import test from 'node:test';
import assert from 'node:assert/strict';
import { service } from '../src/services/nutriplan.js';

test('UC2 sends one day and its own energy input to the backend', async (t) => {
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    assert.equal(url, '/api/menu-plans/generate');
    assert.deepEqual(JSON.parse(options.body), {
      memberId: 7, startDate: '2026-12-06', days: 1,
      energyGoalKcal: 2100, planningMode: 'draft',
    });
    return Response.json({ data: { planId: 3, energyGoalKcal: 2100 } });
  });
  const result = await service.generateMenu('7', '2026-12-06', '2100');
  assert.equal(result.data.energyGoalKcal, 2100);
});
