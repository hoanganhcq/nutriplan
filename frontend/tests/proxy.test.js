import assert from 'node:assert/strict';
import { test } from 'node:test';
import handler from '../api/index.js';
import { proxyRequest, MAX_BODY_BYTES, MAX_RESPONSE_BYTES, MAX_UPLOAD_BYTES, MAX_VISION_BODY_BYTES } from '../server/api-proxy.js';

const token = 'isolated-test-gateway-token-not-a-real-secret-12345';
const env = { BACKEND_API_ORIGIN: 'https://backend.example.invalid', STAGING_ACCESS_TOKEN: token };
const req = (path, options = {}) => new Request(`https://frontend.example.invalid/api${path}`, options);
const uploadEnv = { ...env, ENABLE_VISION_UPLOAD: '1' };
const failFetch = () => { throw new Error('Unexpected upstream request'); };

test('LLM nutrition and medical advice routes pass through the same-origin boundary', async () => {
  for (const [path, method, body] of [
    ['/meals/42/nutrition?revision=3', 'GET', undefined],
    ['/meals/42/medical-advice', 'POST', JSON.stringify({ memberId: 2, revision: 3, explainWithLlm: true })],
  ]) {
    const response = await proxyRequest(req(path, { method, body,
      headers: { authorization: 'Bearer session-token', ...(body ? { 'content-type': 'application/json' } : {}) },
    }), { env, fetchImpl: async (url, options) => {
      assert.equal(url, env.BACKEND_API_ORIGIN + path);
      assert.equal(options.headers.get('authorization'), 'Bearer session-token');
      return Response.json({ data: { revision: 3 } });
    } });
    assert.equal(response.status, 200);
  }
});

test('portion region accepts multipart only and preserves its boundary', async () => {
  const form = new FormData();
  form.set('image', new Blob(['fixture'], { type: 'image/png' }), 'meal.png');
  form.set('bbox', '[0,0,1,1]');
  const result = await proxyRequest(req('/meals/42/portion-estimate', { method: 'POST', body: form, headers: { authorization: 'Bearer session-token' } }), {
    env: uploadEnv, fetchImpl: async (_url, options) => {
      assert.match(options.headers.get('content-type'), /^multipart\/form-data; boundary=/);
      assert.match(options.body.toString(), /name="bbox"/);
      return Response.json({ data: { grams: 120 } });
    },
  });
  assert.equal(result.status, 200);
  const invalid = await proxyRequest(req('/meals/42/portion-estimate', {
    method: 'POST', body: '{}', headers: { authorization: 'Bearer session-token', 'content-type': 'application/json' },
  }), { env: uploadEnv, fetchImpl: failFetch });
  assert.equal(invalid.status, 415);
});

test('drawn labels use the authenticated multipart route', async () => {
  const path = '/meals/42/items/region';
  const form = new FormData();
  form.set('image', new Blob(['fixture'], { type: 'image/png' }), 'meal.png');
  form.set('item', JSON.stringify({ dishId: 5, region: { imageIndex: 1, bbox: [0, 0, 1, 1] } }));
  const request = req(path, { method: 'POST', body: form, headers: { authorization: 'Bearer session-token' } });
  assert.equal((await proxyRequest(request.clone(), { env, fetchImpl: failFetch })).status, 404);
  const response = await proxyRequest(request, { env: uploadEnv, fetchImpl: async (url, options) => {
    assert.equal(url, env.BACKEND_API_ORIGIN + path);
    assert.equal(options.headers.get('authorization'), 'Bearer session-token');
    const upstream = await new Request(url, options).formData();
    assert.equal(await upstream.get('image').text(), 'fixture');
    assert.equal(upstream.get('item'), form.get('item'));
    return Response.json({ data: { mealId: 42 } }, { status: 201 });
  } });
  assert.equal(response.status, 201);
});

for (const [endpoint, status, payload] of [
  ['register', 201, { data: { account: { accountId: 7 }, householdId: 8 } }],
  ['login', 200, { data: { account: { accountId: 7 }, householdId: 8 } }],
  ['register', 409, { error: { code: 'ACCOUNT_EXISTS' } }],
  ['login', 401, { error: { code: 'INVALID_CREDENTIALS' } }],
  ['login', 429, { error: { code: 'ACCOUNT_LOCKED', details: { retryAfter: 900 } } }],
]) {
  test(`Account proxy POST /auth/${endpoint} preserves ${status} without browser gateway credentials`, async () => {
    const body = {
      ...(endpoint === 'register'
        ? { email: 'qa@example.test', termsAccepted: true, policyVersion: '0.1' }
        : { identifier: 'qa@example.test' }),
      password: 'Disposable test password!',
    };
    const response = await proxyRequest(req(`/auth/${endpoint}`, {
      method: 'POST', body: JSON.stringify(body), headers: { 'content-type': 'application/json' },
    }), { env, fetchImpl: async (url, options) => {
      assert.equal(url, `${env.BACKEND_API_ORIGIN}/auth/${endpoint}`);
      assert.equal(options.method, 'POST');
      assert.equal(options.headers.has('authorization'), false);
      assert.equal(options.headers.get('x-nutriplan-staging-token'), token);
      assert.deepEqual(JSON.parse(options.body.toString()), body);
      return Response.json(payload, { status });
    } });
    assert.equal(response.status, status);
    assert.deepEqual(await response.json(), payload);
    assert.equal(response.headers.get('cache-control'), 'no-store');
    assert.equal(response.headers.has('x-nutriplan-staging-token'), false);
  });
}

test('forwards fixed upstream, query, JSON and bearer; drops spoofed headers and cookies', async () => {
  let seen;
  const result = await proxyRequest(req('/meals?householdId=7', {
    method: 'POST', body: '{"items":[]}', headers: {
      'content-type': 'application/json', authorization: 'Bearer session-token',
      cookie: 'vercel-protection=private', 'x-forwarded-for': 'spoof',
      'x-nutriplan-staging-token': 'attacker', 'x-upstream-url': 'https://attacker.invalid',
    },
  }), { env, fetchImpl: async (url, options) => {
    seen = { url, options };
    return Response.json({ data: { mealId: 1 } }, { status: 201, headers: {
      'set-cookie': 'private', 'x-nutriplan-staging-token': token,
    } });
  } });
  assert.equal(result.status, 201);
  assert.equal(seen.url, `${env.BACKEND_API_ORIGIN}/meals?householdId=7`);
  assert.equal(seen.options.headers.get('authorization'), 'Bearer session-token');
  assert.equal(seen.options.headers.get('x-nutriplan-staging-token'), token);
  for (const header of ['cookie', 'x-forwarded-for', 'x-upstream-url']) assert.equal(seen.options.headers.get(header), null);
  assert.equal(seen.options.body.toString(), '{"items":[]}');
  assert.equal(seen.options.redirect, 'manual');
  assert.equal(result.headers.get('set-cookie'), null);
  assert.equal(result.headers.get('x-nutriplan-staging-token'), null);
  assert.equal(result.headers.get('cache-control'), 'no-store');
  assert.equal((await result.text()).includes(token), false);
});

test('allows session creation without bearer, preserves backend errors and empty deletes', async () => {
  let calls = 0;
  const response = await proxyRequest(req('/sessions', { method: 'POST' }), { env, fetchImpl: async (_, options) => {
    calls++;
    assert.equal(options.headers.has('authorization'), false);
    return Response.json({ error: { code: 'STAGING_ACCESS_DENIED' } }, { status: 403 });
  } });
  assert.equal(calls, 1);
  assert.equal(response.status, 403);
  assert.equal((await response.json()).error.code, 'STAGING_ACCESS_DENIED');
  const empty = await proxyRequest(req('/meals/1', { method: 'DELETE' }), {
    env, fetchImpl: async () => new Response(null, { status: 204 }),
  });
  assert.equal(empty.status, 204);
  assert.equal(await empty.text(), '');
});

test('denies dev, docs, unknown routes, encoded separators and wrong methods', async () => {
  for (const path of ['/dev/reset', '/docs', '/openapi.json', '/unknown', '//attacker.invalid', '/dishes%2f1']) {
    const response = await proxyRequest(req(path, { method: 'POST' }), { env, fetchImpl: failFetch });
    assert.equal(response.status, 404, path);
  }
  for (const method of ['GET', 'PUT', 'OPTIONS', 'HEAD']) {
    const response = await proxyRequest(req('/sessions', { method }), { env, fetchImpl: failFetch });
    assert.equal(response.status, 405, method);
    assert.equal(response.headers.get('allow'), 'POST');
  }
});

test('blocks the internal backend testing console even for an authenticated session', async () => {
  for (const [path, method] of [
    ['/internal/testing', 'GET'], ['/internal/testing/ui', 'GET'],
    ['/internal/testing/assets/console.js', 'GET'], ['/internal/testing/registry', 'GET'],
    ['/internal/testing/run', 'POST'], ['/internal/testing/runs/demo/stream', 'GET'],
    ['/internal%2Ftesting/ui', 'GET'],
  ]) {
    const response = await proxyRequest(req(path, {
      method, headers: { authorization: 'Bearer isolated-qa-token' },
    }), { env: uploadEnv, fetchImpl: failFetch });
    assert.equal(response.status, 404, path);
    assert.equal((await response.json()).error.code, 'PROXY_ROUTE_DENIED');
  }
});

test('analyze forwards multipart bytes and boundary unchanged, never gateway/key from browser', async () => {
  const data = new FormData();
  data.append('images', new Blob([new Uint8Array([255, 216, 255, 0])], { type: 'image/jpeg' }), 'meal.jpg');
  data.append('householdId', '1'); data.append('useExternalVision', 'true');
  const request = req('/meals/analyze', { method: 'POST', body: data, headers: { authorization: 'Bearer session-token', 'x-api-key': 'attacker' } });
  const bytes = Buffer.from(await request.clone().arrayBuffer());
  const response = await proxyRequest(request, { env: uploadEnv, fetchImpl: async (url, options) => {
    assert.equal(url, env.BACKEND_API_ORIGIN + '/meals/analyze');
    assert.equal(options.headers.get('content-type'), request.headers.get('content-type'));
    assert.equal(options.headers.get('x-api-key'), null);
    assert.deepEqual(options.body, bytes);
    return Response.json({ data: { recognition: [] } }, { status: 201 });
  } });
  assert.equal(response.status, 201);
});

test('analyze rejects wrong method, missing boundary, JSON, oversized declared/chunked payloads', async () => {
  assert.equal((await proxyRequest(req('/meals/analyze'), { env: uploadEnv, fetchImpl: failFetch })).status, 405);
  for (const contentType of ['application/json', 'multipart/form-data', 'multipart/form-data; boundary=']) {
    assert.equal((await proxyRequest(req('/meals/analyze', { method: 'POST', body: '{}', headers: { authorization: 'Bearer session-token', 'content-type': contentType } }), { env: uploadEnv, fetchImpl: failFetch })).status, 415);
  }
  for (const declared of [false, true]) {
    const response = await proxyRequest(req('/meals/analyze', { method: 'POST',
      body: declared ? undefined : new Uint8Array(MAX_UPLOAD_BYTES + 1),
      headers: { authorization: 'Bearer session-token', 'content-type': 'multipart/form-data; boundary=test', ...(declared ? { 'content-length': MAX_UPLOAD_BYTES + 1 } : {}) },
    }), { env: uploadEnv, fetchImpl: failFetch });
    assert.equal(response.status, 413);
  }
});

test('rejects oversized declared and chunked bodies before contacting upstream', async () => {
  const declared = await proxyRequest(req('/sessions', { method: 'POST', headers: { 'content-length': MAX_BODY_BYTES + 1 } }), { env, fetchImpl: failFetch });
  assert.equal(declared.status, 413);
  const stream = new ReadableStream({ start(controller) {
    controller.enqueue(new Uint8Array(MAX_BODY_BYTES));
    controller.enqueue(new Uint8Array(1)); controller.close();
  } });
  const chunked = await proxyRequest(req('/meals', {
    method: 'POST', body: stream, duplex: 'half', headers: { 'content-type': 'application/json' },
  }), { env, fetchImpl: failFetch });
  assert.equal(chunked.status, 413);
});

test('vision opt-in forwards an authenticated multipart image to the fixed API', async () => {
  const visionEnv = { ...env, ENABLE_VISION_UPLOAD: '1' };
  const form = new FormData();
  form.append('images', new Blob(['fixture'], { type: 'image/jpeg' }), 'meal.jpg');
  form.append('useExternalVision', 'true');
  const response = await proxyRequest(req('/meals/analyze', {
    method: 'POST', body: form, headers: { authorization: 'Bearer session-token' },
  }), { env: visionEnv, fetchImpl: async (url, options) => {
    assert.equal(url, `${env.BACKEND_API_ORIGIN}/meals/analyze`);
    assert.equal(options.headers.get('authorization'), 'Bearer session-token');
    const upstream = await new Request(url, options).formData();
    assert.equal(await upstream.get('images').text(), 'fixture');
    assert.equal(upstream.get('useExternalVision'), 'true');
    return Response.json({ data: { mealId: 1 } }, { status: 201 });
  } });
  assert.equal(response.status, 201);
  const noSession = await proxyRequest(req('/meals/analyze', { method: 'POST', body: form }), {
    env: visionEnv, fetchImpl: failFetch,
  });
  assert.equal(noSession.status, 401);
  const json = await proxyRequest(req('/meals/analyze', {
    method: 'POST', body: '{}', headers: { authorization: 'Bearer session-token', 'content-type': 'application/json' },
  }), { env: visionEnv, fetchImpl: failFetch });
  assert.equal(json.status, 415);
  const tooLarge = await proxyRequest(req('/meals/analyze', {
    method: 'POST', body: form,
    headers: { authorization: 'Bearer session-token', 'content-length': MAX_VISION_BODY_BYTES + 1 },
  }), { env: visionEnv, fetchImpl: failFetch });
  assert.equal(tooLarge.status, 413);
});

test('accepts JSON only, rejects malformed JSON and compressed bodies', async () => {
  for (const [headers, body, status] of [
    [{ 'content-type': 'multipart/form-data; boundary=test' }, 'data', 415],
    [{ 'content-type': 'application/json' }, '{broken', 400],
    [{ 'content-type': 'application/json', 'content-encoding': 'gzip' }, '{}', 415],
  ]) {
    const response = await proxyRequest(req('/meals', { method: 'POST', body, headers }), { env, fetchImpl: failFetch });
    assert.equal(response.status, status);
  }
});

test('fails closed on invalid server configuration without echoing it', async () => {
  for (const overrides of [
    { BACKEND_API_ORIGIN: undefined }, { BACKEND_API_ORIGIN: 'http://backend.invalid' },
    { BACKEND_API_ORIGIN: 'https://user:password@backend.invalid' },
    { BACKEND_API_ORIGIN: 'https://backend.invalid/path' }, { STAGING_ACCESS_TOKEN: '' },
  ]) {
    const response = await proxyRequest(req('/sessions', { method: 'POST' }), { env: { ...env, ...overrides }, fetchImpl: failFetch });
    assert.equal(response.status, 503);
    assert.equal((await response.text()).includes(token), false);
  }
});

test('rejects cross-origin browser requests before attaching the server token', async () => {
  for (const headers of [{ origin: 'https://attacker.invalid' }, { 'sec-fetch-site': 'cross-site' }]) {
    const response = await proxyRequest(req('/sessions', { method: 'POST', headers }), { env, fetchImpl: failFetch });
    assert.equal(response.status, 403);
  }
});

test('public proxy permits anonymous session bootstrap; Origin is not tester identity', async () => {
  // Isolated upstream fixture, not a request to the deployed API.
  let calls = 0;
  for (const headers of [{}, { origin: 'https://frontend.example.invalid' }]) {
    const response = await proxyRequest(req('/sessions', { method: 'POST', headers }), {
      env, fetchImpl: async (_, options) => {
        calls++;
        assert.equal(options.headers.has('authorization'), false);
        assert.equal(options.headers.get('x-nutriplan-staging-token'), token);
        return Response.json({ token: 'isolated-session-fixture' }, { status: 201 });
      },
    });
    assert.equal(response.status, 201);
    assert.equal((await response.text()).includes(token), false);
  }
  assert.equal(calls, 2);
});

test('never follows upstream redirects or exposes Location', async () => {
  const response = await proxyRequest(req('/dishes'), { env, fetchImpl: async () =>
    new Response(null, { status: 307, headers: { location: `https://attacker.invalid/${token}` } }) });
  assert.equal(response.status, 502);
  assert.equal(response.headers.has('location'), false);
  assert.equal((await response.text()).includes(token), false);
});

test('refuses secret reflected in response body or allowed headers', async () => {
  for (const upstream of [new Response(token), new Response('safe', { headers: { 'content-disposition': token } })]) {
    const response = await proxyRequest(req('/dishes'), { env, fetchImpl: async () => upstream });
    assert.equal(response.status, 502);
    assert.equal((await response.text()).includes(token), false);
  }
});

test('bounds response size and keeps export content type/disposition', async () => {
  const tooLarge = await proxyRequest(req('/dishes'), { env, fetchImpl: async () => new Response(new Uint8Array(MAX_RESPONSE_BYTES + 1)) });
  assert.equal(tooLarge.status, 502);
  const csv = await proxyRequest(req('/menu-plans/1/export?format=csv'), { env, fetchImpl: async () => new Response('name\nrice', {
    headers: { 'content-type': 'text/csv', 'content-disposition': 'attachment; filename=menu.csv' },
  }) });
  assert.equal(csv.headers.get('content-type'), 'text/csv');
  assert.equal(csv.headers.get('content-disposition'), 'attachment; filename=menu.csv');
  assert.equal(await csv.text(), 'name\nrice');
});

test('deadline covers both fetch and response streaming; aborts upstream', async () => {
  for (const slowBody of [false, true]) {
    let signal;
    const response = await proxyRequest(req('/dishes'), { env, timeoutMs: 15, fetchImpl: async (_, options) => {
      signal = options.signal;
      if (!slowBody) return new Promise(() => {});
      return new Response(new ReadableStream({ start() {} }));
    } });
    assert.equal(response.status, 504);
    assert.equal(signal.aborted, true);
  }
});

test('does not echo exception text and exposes a Vercel fetch entry point', async () => {
  assert.equal(typeof handler.fetch, 'function');
  const response = await proxyRequest(req('/dishes'), { env, fetchImpl: async () => { throw new Error(token); } });
  assert.equal(response.status, 503);
  assert.equal((await response.text()).includes(token), false);
});

test('deadline also cancels a stalled incoming request body', async () => {
  let cancelled = false;
  const body = new ReadableStream({ start() {}, cancel() { cancelled = true; } });
  const response = await proxyRequest(req('/meals', {
    method: 'POST', body, duplex: 'half', headers: { 'content-type': 'application/json' },
  }), { env, timeoutMs: 15, fetchImpl: failFetch });
  assert.equal(response.status, 504);
  assert.equal(cancelled, true);
});
