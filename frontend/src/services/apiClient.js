/**
 * Client gọi API thật (NutriPlan API Contract, base /api/v1).
 * - Cookie phiên demo là HttpOnly do trình duyệt giữ → credentials: 'same-origin'.
 * - Thành công: { data }, lỗi: { error: { code, message, details, request_id } }.
 * - 204 không có body.
 */
export const API_BASE = '/api/v1';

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
  let res;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method,
      credentials: 'same-origin',
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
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
  return json?.data ?? null;
}
