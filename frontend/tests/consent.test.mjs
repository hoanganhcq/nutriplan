import test from 'node:test';
import assert from 'node:assert/strict';
import { runWithConsent, consentDetails } from '../src/services/consent.js';

for (const kind of Object.keys(consentDetails)) {
  test(`${kind}: no acceptance means no grant and no protected action`, async () => {
    const calls = [];
    const client = async (path, options) => {
      calls.push({path, options});
      return { data: {policyVersion:'0.1',consents:{[kind]:false}} };
    };
    await assert.rejects(() => runWithConsent(kind, false, () => assert.fail('Must not run'), {householdId:2, client}), /Cần đồng ý/);
    assert.equal(calls.length, 1);
    assert.equal(calls[0].options, undefined);
  });

  test(`${kind}: save only the selected permission before performing the action`, async () => {
    const sequence = [];
    const client = async (path, options) => {
      sequence.push(options?.method || 'GET');
      if (options) assert.deepEqual(options.body, {householdId:2,policyVersion:'0.1',consents:{[kind]:true}});
      return {data:{policyVersion:'0.1',consents:{[kind]:!!options}}};
    };
    const result = await runWithConsent(kind, true, () => { sequence.push('ACTION'); return 'saved'; }, {householdId:2,client});
    assert.equal(result, 'saved');
    assert.deepEqual(sequence, ['GET','PUT','ACTION']);
  });
}

test('an existing grant needs no new opt-in and is not rewritten', async () => {
  const client = async (_path, options) => {
    assert.equal(options, undefined);
    return {data:{consents:{store_health_profile:true}}};
  };
  assert.equal(await runWithConsent('store_health_profile', false, () => 'saved', {householdId:2,client}), 'saved');
});

test('a failed consent write prevents sending data', async () => {
  let calls = 0;
  const client = async () => {
    if (++calls === 2) throw new Error('offline');
    return {data:{policyVersion:'0.1',consents:{send_image_to_ai_provider:false}}};
  };
  await assert.rejects(() => runWithConsent('send_image_to_ai_provider', true, () => assert.fail('Must not upload'), {householdId:2,client}), /offline/);
});

test('a grant revoked elsewhere is not silently restored', async () => {
  const client = async () => ({data:{policyVersion:'0.1',consents:{llm_explanation:false}}});
  await assert.rejects(() => runWithConsent('llm_explanation', false, () => assert.fail('Must not call LLM'), {householdId:2,client}), /Cần đồng ý/);
});

test('an unconfirmed write cannot authorize the action', async () => {
  const client = async () => ({data:{policyVersion:'0.1',consents:{store_health_profile:false}}});
  await assert.rejects(() => runWithConsent('store_health_profile', true, () => assert.fail('Must not save'), {householdId:2,client}), /Chưa ghi nhận/);
});
