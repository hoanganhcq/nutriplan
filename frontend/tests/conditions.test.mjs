import test from 'node:test';
import assert from 'node:assert/strict';
import { conditionLabels, hasLegacyConditions, supportedConditions } from '../src/features/family_profiles/conditions.js';

test('family profiles keep hypertension distinct from cardiovascular disease', () => {
  assert.deepEqual(Object.values(conditionLabels), ['Tiểu đường', 'Suy thận', 'Tim mạch', 'Tăng huyết áp']);
});

test('editing historical conditions keeps current selections and flags legacy data', () => {
  const historical = ['diabetes', 'dyslipidemia', 'none'];
  assert.deepEqual(supportedConditions(historical), ['diabetes']);
  assert.equal(hasLegacyConditions(historical), true);
  assert.equal(hasLegacyConditions(['cardiovascular_disease', 'kidney_disease']), false);
  assert.equal(hasLegacyConditions(['none']), false);
  assert.deepEqual(supportedConditions(), []);
  assert.equal(hasLegacyConditions(), false);
});
