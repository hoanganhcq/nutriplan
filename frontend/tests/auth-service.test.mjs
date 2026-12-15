import test from 'node:test';
import assert from 'node:assert/strict';
import { service } from '../src/services/nutriplan.js';

function storage(t) {
  const values = new Map();
  const original = Object.getOwnPropertyDescriptor(globalThis, 'localStorage');
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: {
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: key => values.delete(key),
  } });
  t.after(() => { if (original) Object.defineProperty(globalThis, 'localStorage', original); else delete globalThis.localStorage; });
  return values;
}

for (const method of ['email', 'phoneNumber']) {
  test(`register with ${method} uses account API and keeps only returned session`, async t => {
    const values = storage(t);
    const contact = method === 'email' ? 'test@example.test' : '0901234567';
    const data = { token: 'registered-token', householdId: 3, name: 'Test family', account: { accountId: 9 } };
    t.mock.method(globalThis, 'fetch', async (url, options) => {
      assert.equal(url, '/api/auth/register');
      assert.equal(options.headers.Authorization, undefined);
      assert.equal(JSON.parse(options.body)[method], contact);
      return Response.json({ data });
    });
    await service.register({ [method]: contact, password: 'Example password 2026!', termsAccepted: true });
    assert.deepEqual(JSON.parse(values.get('nutriplan-session')), data);
    assert.equal(values.get('nutriplan-session').includes('password'), false);
  });
}

test('login accepts contact, persists session and can restore it on reload', async t => {
  const values = storage(t);
  const data = { token: 'login-token', householdId: 3, name: 'Test family', account: { accountId: 9 } };
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    if (url === '/api/auth/login') {
      assert.deepEqual(JSON.parse(options.body), { identifier: 'test@example.test', password: 'Example password 2026!' });
      return Response.json({ data });
    }
    assert.equal(url, '/api/households/3');
    assert.equal(options.headers.Authorization, 'Bearer login-token');
    return Response.json({ data: {} });
  });
  await service.login({ identifier: ' test@example.test ', password: 'Example password 2026!' });
  assert.deepEqual((await service.getSession()).data, data);
  await service.logout();
  assert.equal(values.has('nutriplan-session'), false);
});

test('old anonymous session returns to account entry and keeps a backup', async t => {
  const values = storage(t);
  const old = {token:'old-token',householdId:2,name:'Old family'};
  values.set('nutriplan-session', JSON.stringify(old));
  assert.equal((await service.getSession()).data, null);
  assert.deepEqual(JSON.parse(values.get('nutriplan-legacy-session')), old);
});
