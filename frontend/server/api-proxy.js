// Server-only module. Never import this module from src/.
export const MAX_BODY_BYTES = 64 * 1024;
export const MAX_VISION_BODY_BYTES = 4 * 1024 * 1024;
export const MAX_RESPONSE_BYTES = 2 * 1024 * 1024;
export const TIMEOUT_MS = 15_000;
export const MAX_UPLOAD_BYTES = MAX_VISION_BODY_BYTES;
export const ANALYZE_TIMEOUT_MS = 50_000;

const routes = [
  [/^\/auth\/(?:login|register|logout)$/, ['POST']],
  [/^\/sessions$/, ['POST']],
  [/^\/households$/, ['GET', 'POST']],
  [/^\/households\/[1-9]\d*$/, ['GET']],
  [/^\/households\/[1-9]\d*\/members$/, ['POST']],
  [/^\/members$/, ['GET', 'POST']],
  [/^\/profiles$/, ['GET', 'POST']],
  [/^\/profiles\/[1-9]\d*$/, ['GET', 'PUT', 'DELETE']],
  [/^\/consents$/, ['GET', 'PUT']],
  [/^\/dishes(?:\/[1-9]\d*)?$/, ['GET']],
  [/^\/meals$/, ['GET', 'POST']],
  [/^\/meals\/[1-9]\d*\/nutrition$/, ['GET']],
  [/^\/meals\/[1-9]\d*\/medical-advice$/, ['POST']],
  [/^\/meals\/[1-9]\d*$/, ['GET', 'DELETE']],
  [/^\/meals\/[1-9]\d*\/items$/, ['POST']],
  [/^\/meals\/[1-9]\d*\/items\/[1-9]\d*$/, ['PATCH', 'DELETE']],
  [/^\/meals\/[1-9]\d*\/assessments$/, ['GET', 'POST']],
  [/^\/meals\/[1-9]\d*\/vision-feedback$/, ['GET', 'POST']],
  [/^\/meals\/[1-9]\d*\/(?:confirm|undo|explain|recognition\/dismiss)$/, ['POST']],
  [/^\/assessments\/[1-9]\d*\/explain$/, ['POST']],
  [/^\/menu-plans$/, ['GET']],
  [/^\/menu-plans\/(?:generate|draft|confirm|preview|suggest-meal)$/, ['POST']],
  [/^\/menu-plans\/draft\/(?:alternatives|export)$/, ['POST']],
  [/^\/menu-plans\/[1-9]\d*$/, ['GET', 'DELETE']],
  [/^\/menu-plans\/[1-9]\d*\/items\/[1-9]\d*\/alternatives$/, ['GET']],
  [/^\/menu-plans\/[1-9]\d*\/items\/[1-9]\d*$/, ['PATCH']],
  [/^\/menu-plans\/[1-9]\d*\/items\/[1-9]\d*\/lock$/, ['PUT']],
  [/^\/menu-plans\/[1-9]\d*\/(?:regenerate|undo|validate)$/, ['POST']],
  [/^\/menu-plans\/[1-9]\d*\/export$/, ['GET']],
  [/^\/services\/(?:vision|explanation)$/, ['GET']],
  [/^\/events$/, ['POST']],
];

class ProxyError extends Error {
  constructor(status, code) { super(code); this.status = status; }
}

const responseHeaders = { 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' };
function failure(status, code, extra = {}) {
  return Response.json({ error: { code, message: 'Staging API request failed.' } }, {
    status, headers: { ...responseHeaders, ...extra },
  });
}

async function readLimited(stream, limit, status, code, signal) {
  if (!stream) return Buffer.alloc(0);
  const reader = stream.getReader();
  const abort = () => { void reader.cancel().catch(() => {}); };
  signal.addEventListener('abort', abort, { once: true });
  const chunks = [];
  let size = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > limit) {
        void reader.cancel().catch(() => {});
        throw new ProxyError(status, code);
      }
      chunks.push(Buffer.from(value));
    }
    return Buffer.concat(chunks, size);
  } finally {
    signal.removeEventListener('abort', abort);
    reader.releaseLock();
  }
}

export async function proxyRequest(request, {
  env = process.env, fetchImpl = globalThis.fetch, timeoutMs,
} = {}) {
  let timer;
  const controller = new AbortController();
  try {
    const url = new URL(request.url);
    const browserOrigin = request.headers.get('origin');
    if ((browserOrigin && browserOrigin !== url.origin) ||
        request.headers.get('sec-fetch-site') === 'cross-site') {
      return failure(403, 'PROXY_ORIGIN_DENIED');
    }
    // Reject encoded path separators, traversal and alternate spellings.
    const path = url.pathname.startsWith('/api/') ? url.pathname.slice(4) : '';
    if (!path || /[%\\]/.test(path) || url.search.length > 2048
        || path === '/internal/testing' || path.startsWith('/internal/testing/')) {
      return failure(404, 'PROXY_ROUTE_DENIED');
    }
    const isVisionUpload = path === '/meals/analyze'
      || /^\/meals\/[1-9]\d*\/(?:portion-estimate|items\/region|vision-feedback\/image)$/.test(path);
    const route = isVisionUpload
      ? env.ENABLE_VISION_UPLOAD === '1' && [null, ['POST']]
      : routes.find(([pattern]) => pattern.test(path));
    if (!route) return failure(404, 'PROXY_ROUTE_DENIED');
    if (!route[1].includes(request.method)) {
      return failure(405, 'PROXY_METHOD_DENIED', { Allow: route[1].join(', ') });
    }
    const deadline = timeoutMs ?? (
      isVisionUpload || /\/(?:medical-advice|explain|suggest-meal)$/.test(path)
        ? ANALYZE_TIMEOUT_MS : TIMEOUT_MS
    );

    const origin = new URL(env.BACKEND_API_ORIGIN);
    const token = env.STAGING_ACCESS_TOKEN;
    if (origin.protocol !== 'https:' || origin.username || origin.password ||
        origin.pathname !== '/' || origin.search || origin.hash ||
        ['localhost', '127.0.0.1', '[::1]'].includes(origin.hostname) ||
        !/^[A-Za-z0-9_-]{43,256}$/.test(token || '')) {
      return failure(503, 'PROXY_NOT_CONFIGURED');
    }
    const headers = new Headers({ Accept: 'application/json', 'X-NutriPlan-Staging-Token': token });
    const authorization = request.headers.get('authorization');
    if (authorization) {
      if (!/^Bearer [A-Za-z0-9._~+\/-]+=*$/.test(authorization) || authorization.length > 4096) {
        return failure(400, 'PROXY_INVALID_AUTHORIZATION');
      }
      headers.set('Authorization', authorization);
    }
    if (isVisionUpload && !authorization) return failure(401, 'PROXY_INVALID_AUTHORIZATION');
    const limit = isVisionUpload ? MAX_VISION_BODY_BYTES : MAX_BODY_BYTES;
    const contentType = request.headers.get('content-type') || '';
    const length = request.headers.get('content-length');
    if (length && (!/^\d+$/.test(length) || Number(length) > limit)) {
      return failure(413, 'PROXY_BODY_TOO_LARGE');
    }
    if (request.headers.has('content-encoding')) {
      return failure(415, isVisionUpload ? 'PROXY_MULTIPART_ONLY' : 'PROXY_JSON_ONLY');
    }
    if (isVisionUpload && !/^multipart\/form-data;\s*boundary=[A-Za-z0-9'()+_,.\/=?:-]{1,70}$/i.test(contentType)) {
      return failure(415, 'PROXY_MULTIPART_ONLY');
    }

    // One deadline covers request read, fetch and upstream response body read.
    const work = async () => {
      const body = await readLimited(request.body, limit, 413, 'PROXY_BODY_TOO_LARGE', controller.signal);
      if (controller.signal.aborted) throw new ProxyError(504, 'PROXY_TIMEOUT');
      if (isVisionUpload) {
        if (!body.length) return failure(400, 'PROXY_EMPTY_UPLOAD');
        headers.set('Content-Type', contentType);
      } else if (body.length) {
        if (!/^application\/json(?:\s*;\s*charset=utf-8)?$/i.test(contentType)) {
          return failure(415, 'PROXY_JSON_ONLY');
        }
        try { JSON.parse(body.toString('utf8')); }
        catch { return failure(400, 'PROXY_INVALID_JSON'); }
        headers.set('Content-Type', 'application/json');
      }
      const upstream = await fetchImpl(`${origin.origin}${path}${url.search}`, {
        method: request.method, headers, body: body.length ? body : undefined,
        signal: controller.signal, redirect: 'manual', cache: 'no-store',
      });
      if (upstream.status >= 300 && upstream.status < 400) {
        void upstream.body?.cancel().catch(() => {});
        return failure(502, 'PROXY_UPSTREAM_REDIRECT');
      }
      const payload = await readLimited(upstream.body, MAX_RESPONSE_BYTES, 502, 'PROXY_RESPONSE_TOO_LARGE', controller.signal);
      if (controller.signal.aborted) throw new ProxyError(504, 'PROXY_TIMEOUT');
      // Defense in depth: refuse an upstream response that reflects the gateway secret.
      const outgoing = new Headers(responseHeaders);
      for (const name of ['content-type', 'content-disposition']) {
        const value = upstream.headers.get(name);
        if (value?.includes(token)) return failure(502, 'PROXY_INVALID_RESPONSE');
        if (value) outgoing.set(name, value);
      }
      if (payload.includes(Buffer.from(token))) return failure(502, 'PROXY_INVALID_RESPONSE');
      return new Response(upstream.status === 204 ? null : payload, { status: upstream.status, headers: outgoing });
    };
    return await Promise.race([
      work(),
      new Promise((_, reject) => {
        timer = setTimeout(() => {
          controller.abort();
          void request.body?.cancel().catch(() => {});
          reject(new ProxyError(504, 'PROXY_TIMEOUT'));
        }, deadline);
      }),
    ]);
  } catch (error) {
    if (error instanceof ProxyError) return failure(error.status, error.message);
    // Never log exception messages, URLs, headers, credentials or upstream bodies.
    return failure(503, 'PROXY_UNAVAILABLE');
  } finally { clearTimeout(timer); }
}
