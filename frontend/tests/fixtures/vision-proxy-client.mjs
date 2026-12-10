// Invoked only by the isolated Python E2E test; no production URL/credentials.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { proxyRequest } from '../../server/api-proxy.js';

const backend = new URL(process.env.TEST_VISION_BACKEND);
assert.equal(backend.hostname, '127.0.0.1');
assert.equal(backend.protocol, 'http:');
const form = new FormData();
form.append('householdId', '1');
form.append('memberIds', '[]');
form.append('useExternalVision', 'true');
form.append('images', new Blob([readFileSync(process.env.TEST_VISION_IMAGE_PATH)], { type: process.env.TEST_VISION_MIME }), 'test-image');
const response = await proxyRequest(new Request('https://frontend.example.invalid/api/meals/analyze', {
  method: 'POST', body: form, headers: { authorization: 'Bearer isolated-test-session' },
}), {
  env: { ENABLE_VISION_UPLOAD: '1', BACKEND_API_ORIGIN: 'https://backend.example.invalid', STAGING_ACCESS_TOKEN: 'synthetic-test-only-gateway-token-xxxxxxxxxxxxxxxxxxxxxxxxxxxx' },
  // Only the transport origin is replaced: production requires HTTPS, this
  // loopback-only test bridge exercises the actual multipart FastAPI router.
  fetchImpl: (url, options) => fetch(new URL(new URL(url).pathname, backend), options),
});
const body = await response.json();
assert.equal(response.status, 201, JSON.stringify(body));
assert.equal(body.data.status, 'draft');
assert.equal(body.data.items.length, 0);
const expected = JSON.parse(process.env.TEST_EXPECTED_RECOGNITION).map(item => ({
  recognitionId: null, ...item, dishes: item.dishes.map(dish => ({ referencePortion: false, ...dish })),
}));
assert.deepEqual(body.data.recognition, expected);
console.log('LOCAL_PROXY_BACKEND_VISION_E2E_OK');
