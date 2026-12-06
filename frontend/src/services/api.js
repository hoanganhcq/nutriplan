const apiUrl = (import.meta.env?.VITE_API_BASE_URL || import.meta.env?.VITE_API_URL || '/api').replace(/\/$/, '');
const sessionKey = 'nutriplan-session';

export function currentSession() {
  try { return JSON.parse(localStorage.getItem(sessionKey)); }
  catch { return null; }
}

export function clearSession() {
  localStorage.removeItem(sessionKey);
}

export class ApiError extends Error {
  constructor(message, status, payload) {
    super(message);
    this.status = status;
    this.payload = payload;
    this.code = payload?.error?.code;
  }
}

export function createApiClient({ baseURL = apiUrl, getToken = () => currentSession()?.token, fetcher = (...args) => fetch(...args) } = {}) {
  return async function request(path, { method = 'GET', body, token = getToken(), auth = true, raw = false, timeout = 120000, signal } = {}) {
    const multipart = body instanceof FormData;
    const headers = {};
    if (auth && token) headers.Authorization = `Bearer ${token}`;
    if (body !== undefined && !multipart) headers['Content-Type'] = 'application/json';
    let response;
    try {
      response = await fetcher(`${baseURL}${path}`, {
        method, headers, body: multipart ? body : JSON.stringify(body),
        signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(timeout)]) : AbortSignal.timeout(timeout),
      });
    } catch {
      throw new Error('Không kết nối được API NutriPlan.');
    }
    if (response.ok && raw) return response;
    if (response.status === 204) return null;
    const result = await response.json().catch(() => null);
    if (!response.ok) {
      const code = result?.error?.code;
      if (response.status === 401) clearSession();
      const messages = {
        VISION_UNAVAILABLE: 'Chưa kết nối được model nhận diện. Bạn có thể nhập món thủ công.',
        INVALID_IMAGE: 'Ảnh không hợp lệ. Hãy thử một ảnh JPEG, PNG hoặc WebP khác.',
        CONSENT_REQUIRED: 'Cần đồng ý lưu hồ sơ sức khỏe trong Cài đặt & quyền riêng tư.',
        PROFILE_INCOMPLETE: 'Hồ sơ thành viên chưa đủ thông tin. Kiểm tra mục tiêu năng lượng trong Gia đình.',
        CONSTRAINT_UNSATISFIABLE: 'Chưa tìm được thực đơn đáp ứng dữ liệu, khẩu phần và ràng buộc hiện có.',
        HARD_CONSTRAINT_VIOLATION: 'Chưa đủ căn cứ để xác nhận bữa ăn. Bữa ăn vẫn ở bản nháp.',
      };
      let message = messages[code] || result?.error?.message || `API trả lỗi ${response.status}.`;
      const reason = result?.error?.details?.violations?.find((item) => typeof item === 'string');
      if (code === 'CONSTRAINT_UNSATISFIABLE' && reason) message += ` ${reason}`;
      throw new ApiError(message, response.status, result);
    }
    return result;
  };
}

export const request = createApiClient();

export async function createSession(name) {
  const { token } = await request('/sessions', { method: 'POST', token: null });
  const household = await request('/households', { method: 'POST', body: { name }, token });
  const session = { token, householdId: household.household_id, name: household.name };
  localStorage.setItem(sessionKey, JSON.stringify(session));
  return session;
}

export const levels = {
  INSUFFICIENT_DATA: 'Chưa đủ căn cứ đánh giá',
  RED: 'Có cảnh báo theo bộ quy tắc',
  YELLOW: 'Cần lưu ý theo bộ quy tắc',
  GREEN: 'Đã đối chiếu bộ quy tắc hiện có',
};

export const nutrients = {
  kcal: 'Năng lượng', proteinG: 'Protein', carbG: 'Carbohydrate', fatG: 'Chất béo',
};
