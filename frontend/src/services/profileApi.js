/**
 * profileApi – lớp duy nhất màn hồ sơ dùng để đọc/ghi dữ liệu.
 *
 * Công tắc USE_MOCK:
 *   - Mặc định (chưa có backend): dùng mock  → src/mocks/profileMock.js
 *   - Bật API thật: tạo frontend/.env.local với  VITE_USE_MOCK=false
 *     (dev server proxy /api → VITE_API_PROXY, mặc định http://localhost:8000)
 *
 * Mọi hàm (trừ createSession/getSession) tự xử lý 401: tạo lại phiên demo
 * rồi thử lại đúng 1 lần, form của người dùng không bị mất.
 */
import { apiRequest, ApiError } from './apiClient.js';
import { profileMock } from '../mocks/profileMock.js';

export const USE_MOCK = import.meta.env.VITE_USE_MOCK !== 'false';

const real = {
  createSession: () => apiRequest('POST', '/demo-sessions', {}),
  getSession: () => apiRequest('GET', '/demo-sessions/me'),
  listProfiles: () => apiRequest('GET', '/profiles'),
  getProfile: (id) => apiRequest('GET', `/profiles/${id}`),
  createProfile: (body) => apiRequest('POST', '/profiles', body),
  updateProfile: (id, body) => apiRequest('PATCH', `/profiles/${id}`, body),
  selectProfile: (id) => apiRequest('PUT', '/demo-sessions/me/active-profile', { profile_id: id }),
  listConsents: (id) => apiRequest('GET', `/profiles/${id}/consents`),
  putConsent: (id, purpose, body) => apiRequest('PUT', `/profiles/${id}/consents/${purpose}`, body),
};

const impl = USE_MOCK ? profileMock : real;

async function withSessionRetry(fn) {
  try {
    return await fn();
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) {
      await impl.createSession();
      return fn();
    }
    throw e;
  }
}

export const profileApi = {
  /** C-03, nếu 401 thì C-02. Trả về { session }. */
  ensureSession: () => withSessionRetry(() => impl.getSession()),
  /** C-05 */
  listProfiles: () => withSessionRetry(() => impl.listProfiles()),
  /** C-07 */
  getProfile: (id) => withSessionRetry(() => impl.getProfile(id)),
  /** C-06 (chỉ display_name, preferences) */
  createProfile: (body) => withSessionRetry(() => impl.createProfile(body)),
  /** C-08 */
  updateProfile: (id, body) => withSessionRetry(() => impl.updateProfile(id, body)),
  /** C-09 */
  selectProfile: (id) => withSessionRetry(() => impl.selectProfile(id)),
  /** C-10 */
  listConsents: (id) => withSessionRetry(() => impl.listConsents(id)),
  /** C-11 */
  putConsent: (id, purpose, body) => withSessionRetry(() => impl.putConsent(id, purpose, body)),
};
