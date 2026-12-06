import test from 'node:test';
import assert from 'node:assert/strict';
import { ApiError, createApiClient } from '../src/services/api.js';

test('JSON requests attach the session token and preserve the API envelope', async () => {
  const request = createApiClient({ getToken: () => 'session-token', fetcher: async (url, options) => {
    assert.equal(url, '/api/members');
    assert.equal(options.headers.Authorization, 'Bearer session-token');
    assert.deepEqual(JSON.parse(options.body), { name: 'Example' });
    return Response.json({ data: { memberId: 1 } });
  } });
  assert.deepEqual(await request('/members', { method: 'POST', body: { name: 'Example' } }), { data: { memberId: 1 } });
});

test('multipart uploads let the browser generate the content boundary', async () => {
  const body = new FormData(); body.append('images', new Blob(['image']), 'meal.png');
  const request = createApiClient({ fetcher: async (_, options) => {
    assert.equal(options.body, body);
    assert.equal(options.headers['Content-Type'], undefined);
    return Response.json({ data: {} });
  } });
  await request('/meals/analyze', { method: 'POST', body });
});

test('public health requests omit authorization and retain 503 component status', async () => {
  const request = createApiClient({ getToken: () => 'private-token', fetcher: async (_, options) => {
    assert.equal(options.headers.Authorization, undefined);
    return Response.json({ services: { db: 'down' } }, { status: 503 });
  } });
  await assert.rejects(() => request('/health', { auth: false }), error => error instanceof ApiError && error.status === 503 && error.payload.services.db === 'down');
});

test('empty 204 responses are accepted without attempting JSON parsing', async () => {
  const request = createApiClient({ fetcher: async () => new Response(null, { status: 204 }) });
  assert.equal(await request('/meals/1', { method: 'DELETE' }), null);
});

test('menu generation errors include the specific missing data reason', async () => {
  const reason = 'Món kiểm thử: Chưa có dữ liệu dị ứng đã xác minh cho món ăn.';
  const request = createApiClient({ fetcher: async () => Response.json({
    error: { code: 'CONSTRAINT_UNSATISFIABLE', details: { violations: [reason] } },
  }, { status: 422 }) });
  await assert.rejects(() => request('/menu-plans/generate'), (error) =>
    error instanceof ApiError && error.message.includes(reason));
});
