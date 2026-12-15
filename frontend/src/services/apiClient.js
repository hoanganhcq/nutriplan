import { currentSession } from './api.js';

/**
 * Client gọi API thật qua same-origin /api proxy (vite.config.js / server/api-proxy.js).
 */
export const API_BASE = '/api';

export class ApiError extends Error {
  constructor({ status, code, message, details = null, requestId = null }) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
  }
}

export async function apiRequest(method, path, body) {
  const session = currentSession();
  const headers = {};
  if (session?.token) {
    headers.Authorization = `Bearer ${session.token}`;
  }
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
  }
  let res;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError({
      status: 0,
      code: 'NETWORK_ERROR',
      message: 'Không kết nối được máy chủ. Vui lòng thử lại.',
    });
  }

  if (res.status === 204) return null;

  let json = null;
  try {
    json = await res.json();
  } catch {
    /* body rỗng hoặc không phải JSON */
  }

  if (!res.ok) {
    const err = json?.error ?? {};
    throw new ApiError({
      status: res.status,
      code: err.code ?? 'UNKNOWN_ERROR',
      message: err.message ?? 'Đã có lỗi xảy ra.',
      details: err.details ?? null,
      requestId: err.request_id ?? null,
    });
  }
  return json?.data ?? json ?? null;
}
