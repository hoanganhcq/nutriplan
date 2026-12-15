/**
 * authApi – lớp dịch vụ cho Đăng ký (/register) và Đăng nhập (/login).
 *
 * TODO: Backend hiện chưa mở endpoint auth (backend/src/services/auth/ đang trống).
 * Khi backend hoàn thiện POST /api/auth/register và POST /api/auth/login,
 * chỉ cần đặt VITE_USE_MOCK=false trong frontend/.env.local để chuyển sang API thật.
 */
import { apiRequest } from './apiClient.js';
import { authMock } from '../mocks/authMock.js';

export const USE_AUTH_MOCK = import.meta.env.VITE_USE_MOCK !== 'false';

const real = {
  register: ({ fullName, email, password, consentAccepted }) =>
    apiRequest('POST', '/auth/register', {
      full_name: fullName,
      email,
      password,
      consent_accepted: consentAccepted,
    }),
  login: ({ email, password }) =>
    apiRequest('POST', '/auth/login', {
      email,
      password,
    }),
};

const impl = USE_AUTH_MOCK ? authMock : real;

export const authApi = {
  register: (payload) => impl.register(payload),
  login: (payload) => impl.login(payload),
};
