// Same-origin only: the server proxy owns upstream credentials.
const apiUrl = '/api';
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
        ACCOUNT_EXISTS: 'Email hoặc số điện thoại này đã được sử dụng. Hãy đăng nhập hoặc dùng thông tin khác.',
        INVALID_CREDENTIALS: 'Email, số điện thoại hoặc mật khẩu không đúng.',
        ACCOUNT_LOCKED: 'Tài khoản tạm khóa do đăng nhập sai nhiều lần. Vui lòng thử lại sau.',
        VALIDATION_ERROR: 'Thông tin chưa hợp lệ. Vui lòng kiểm tra các ô đã nhập.',
        INTERNAL_SERVER_ERROR: 'NutriPlan chưa xử lý được yêu cầu. Vui lòng thử lại.',
        VISION_UNAVAILABLE: 'Chưa kết nối được model nhận diện. Bạn có thể nhập món thủ công.',
        PROXY_TIMEOUT: 'Dịch vụ phản hồi quá lâu. Nếu đang nhận diện ảnh, bạn có thể nhập món thủ công.',
        PROXY_UNAVAILABLE: 'Dịch vụ tạm mất kết nối. Vui lòng thử lại; bạn vẫn có thể nhập món thủ công khi Backend hoạt động.',
        PROXY_BODY_TOO_LARGE: 'Ảnh hoặc yêu cầu quá lớn. Hãy chọn một ảnh tối đa 3 MiB.',
        DUPLICATE_IMAGE: 'Có ảnh trùng nhau. Hãy bỏ bớt một ảnh và thử lại.',
        STALE_MEAL: 'Bữa ăn đã thay đổi. Hãy tải lại bản nháp trước khi tính.',
        INVALID_BBOX: 'Hãy chọn vùng ảnh hợp lệ.',
        MEAL_IMAGE_MISMATCH: 'Hãy chọn đúng tệp ảnh đã dùng để nhận diện bữa ăn này.',
        INVALID_IMAGE: 'Ảnh không hợp lệ. Hãy thử một ảnh JPEG, PNG hoặc WebP khác.',
        CONSENT_REQUIRED: 'Chưa có quyền sử dụng dữ liệu cho thao tác này. Vui lòng cấp quyền ngay tại thao tác rồi thử lại.',
        PROFILE_INCOMPLETE: 'Hồ sơ thành viên chưa đủ thông tin. Kiểm tra mục tiêu năng lượng trong Gia đình.',
        CONSTRAINT_UNSATISFIABLE: 'Chưa tìm được thực đơn đáp ứng dữ liệu, khẩu phần và ràng buộc hiện có.',
        HARD_CONSTRAINT_VIOLATION: 'Chưa đủ căn cứ để xác nhận bữa ăn. Bữa ăn vẫn ở bản nháp.',
      };
      let message = messages[code] || result?.error?.message || `API trả lỗi ${response.status}.`;
      if (code === 'VALIDATION_ERROR' && result?.error?.details?.some(item => item.loc?.includes('phoneNumber'))) message = 'Số điện thoại chưa hợp lệ. Hãy dùng dạng 0901234567 hoặc +84901234567.';
      const reason = result?.error?.details?.violations?.find((item) => typeof item === 'string');
      if (code === 'CONSTRAINT_UNSATISFIABLE' && reason) message += ` ${reason}`;
      throw new ApiError(message, response.status, result);
    }
    return result;
  };
}

export const request = createApiClient();

export async function authenticate(path, body) {
  const { data } = await request(path, { method: 'POST', body, auth: false });
  localStorage.setItem(sessionKey, JSON.stringify(data));
  return data;
}

export async function createSession(name) {
  const { token } = await request('/sessions', { method: 'POST', token: null });
  const household = await request('/households', { method: 'POST', body: { name }, token });
  const session = { token, householdId: household.household_id, name: household.name };
  localStorage.setItem(sessionKey, JSON.stringify(session));
  return session;
}

export const levels = {
  NUTRITION_SUMMARY: 'Đã tính dinh dưỡng',
  INSUFFICIENT_DATA: 'Chưa đủ căn cứ đánh giá',
  RED: 'Có cảnh báo theo bộ quy tắc',
  YELLOW: 'Cần lưu ý theo bộ quy tắc',
  GREEN: 'Đã đối chiếu bộ quy tắc hiện có',
};

export const nutrients = {
  kcal: 'Năng lượng', proteinG: 'Protein', carbG: 'Carbohydrate', fatG: 'Chất béo',
};
