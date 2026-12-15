/**
 * Mock xác thực cho bản demo (Đăng ký / Đăng nhập).
 * TODO: Thay bằng API thật khi backend hoàn thiện route /auth/register và /auth/login
 * (hiện thư mục backend/src/services/auth/ mới có file .gitkeep).
 */
import { ApiError } from '../services/apiClient.js';

const STORAGE_KEY = 'nutriplan.mock.auth.v1';
const DELAY_MS = 550;

const wait = () => new Promise((resolve) => setTimeout(resolve, DELAY_MS));

function loadUsers() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) return JSON.parse(raw);
  } catch {
    /* bỏ qua lỗi storage */
  }
  return [
    {
      id: 'usr_demo_01',
      full_name: 'Gia đình bà Trung',
      email: 'giadinh@nutriplan.vn',
      password: 'MatKhauDemo123',
      consent_accepted: true,
      created_at: '2026-11-10T08:00:00Z',
    },
  ];
}

function saveUsers(users) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(users));
  } catch {
    /* bỏ qua lỗi storage */
  }
}

export const authMock = {
  async register({ fullName, email, password, consentAccepted }) {
    await wait();
    const normalizedEmail = email.trim().toLowerCase();
    const users = loadUsers();

    if (users.some((u) => u.email === normalizedEmail)) {
      throw new ApiError({
        status: 409,
        code: 'EMAIL_EXISTS',
        message: 'Email này đã có tài khoản. Bạn hãy chuyển sang Đăng nhập.',
        details: { email: ['Email này đã được đăng ký.'] },
      });
    }

    const user = {
      id: `usr_${Math.random().toString(36).slice(2, 10)}`,
      full_name: fullName.trim(),
      email: normalizedEmail,
      password,
      consent_accepted: Boolean(consentAccepted),
      created_at: new Date().toISOString(),
    };

    users.push(user);
    saveUsers(users);

    return {
      user: {
        id: user.id,
        full_name: user.full_name,
        email: user.email,
      },
      message: 'Tạo tài khoản thành công.',
    };
  },

  async login({ email, password }) {
    await wait();
    const normalizedEmail = email.trim().toLowerCase();
    const users = loadUsers();
    const found = users.find((u) => u.email === normalizedEmail && u.password === password);

    if (!found) {
      throw new ApiError({
        status: 401,
        code: 'INVALID_CREDENTIALS',
        message: 'Sai email hoặc mật khẩu. Kiểm tra lại rồi thử lại.',
      });
    }

    return {
      user: {
        id: found.id,
        full_name: found.full_name,
        email: found.email,
      },
      message: 'Đăng nhập thành công.',
    };
  },
};
