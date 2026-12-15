import { service } from './nutriplan.js';

/**
 * authApi – kết nối trực tiếp API thật (/api/auth/register, /api/auth/login).
 */
export const USE_AUTH_MOCK = false;

export const authApi = {
  register: ({ householdName, email, phoneNumber, password, termsAccepted = true }) =>
    service.register({
      householdName,
      password,
      ...(email ? { email } : {}),
      ...(phoneNumber ? { phoneNumber } : {}),
      termsAccepted,
      policyVersion: '0.1',
    }),
  login: ({ identifier, password }) => service.login({ identifier, password }),
};
