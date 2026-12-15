/**
 * Mock server cho màn hồ sơ (C-02, C-03, C-05 → C-11).
 * Trả dữ liệu đúng hình dạng contract, có độ trễ, lưu trong localStorage
 * để reload trang vẫn đọc lại được hồ sơ vừa lưu.
 *
 * Kịch bản test – thêm vào URL, ví dụ  /gia-dinh?mock=422,expired
 *   seed     nạp sẵn 1 hồ sơ mẫu (mặc định: chưa có hồ sơ → trạng thái trống)
 *   reset    xóa dữ liệu mock đã lưu rồi bắt đầu lại
 *   slow     mỗi request chậm ~2 giây (xem trạng thái đang tải)
 *   error    lần tải đầu tiên lỗi 503 (bấm "Thử lại" sẽ thành công)
 *   422      lần lưu đầu tiên trả 422 VALIDATION_ERROR gắn vào ô tên
 *   403      lần lưu đầu tiên có dữ liệu sức khỏe trả 403 CONSENT_REQUIRED
 *   expired  lần ghi đầu tiên trả 401 SESSION_EXPIRED (UI tự tạo lại phiên)
 */
import { ApiError } from '../services/apiClient.js';
import { ALLOWED_VALUES } from '../features/family_profiles/profile.options.js';

const STORAGE_KEY = 'nutriplan.mock.profile.v1';
const DELAY_MS = 450;
const SLOW_MS = 2000;
const SENSITIVE = ['goals', 'restrictions', 'allergens'];

const consumed = new Set();
let sessionValid = true;
let state = null;

const scenarios = () =>
  new Set((new URLSearchParams(window.location.search).get('mock') ?? '').split(',').filter(Boolean));

/** true đúng 1 lần cho mỗi kịch bản "một lần" */
function once(name) {
  if (!scenarios().has(name) || consumed.has(name)) return false;
  consumed.add(name);
  return true;
}

const wait = () =>
  new Promise((r) => setTimeout(r, scenarios().has('slow') ? SLOW_MS : DELAY_MS));

const nowIso = () => new Date().toISOString();
const newId = (prefix) => `${prefix}_${Math.random().toString(36).slice(2, 10)}`;

function fresh() {
  return {
    session: { id: newId('sess'), active_profile_id: null },
    profiles: [],
    consents: {},
  };
}

function seeded() {
  const s = fresh();
  const id = 'prf_demo_01';
  s.session.active_profile_id = id;
  s.profiles.push({
    id,
    display_name: 'Hồ sơ A',
    preferences: ['MÓN_VIỆT'],
    allergens: [],
    goals: ['THEO_DÕI_BỮA_ĂN'],
    restrictions: [],
    updated_at: '2026-11-09T03:00:00Z',
  });
  s.consents[id] = {
    HEALTH_PROFILE: {
      profile_id: id,
      purpose: 'HEALTH_PROFILE',
      granted: true,
      policy_version: 'consent-v1',
      recorded_at: '2026-11-09T03:00:00Z',
    },
  };
  return s;
}

function load() {
  if (state) return state;
  const sc = scenarios();
  if (sc.has('reset') && !consumed.has('reset')) {
    consumed.add('reset');
    try { localStorage.removeItem(STORAGE_KEY); } catch { /* bỏ qua */ }
  }
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) state = JSON.parse(raw);
  } catch { /* bỏ qua */ }
  if (!state) state = sc.has('seed') ? seeded() : fresh();
  return state;
}

function save() {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch { /* bỏ qua */ }
}

const err = (status, code, message, details = null) =>
  new ApiError({ status, code, message, details, requestId: newId('req') });

function requireSession() {
  if (!sessionValid) throw err(401, 'SESSION_EXPIRED', 'Phiên đã hết hạn.');
}

function view(profile) {
  return { ...profile, active: load().session.active_profile_id === profile.id };
}

function findOwned(id) {
  const p = load().profiles.find((x) => x.id === id);
  if (!p) throw err(404, 'PROFILE_NOT_FOUND', 'Không tìm thấy hồ sơ.');
  return p;
}

function healthGranted(id) {
  return load().consents[id]?.HEALTH_PROFILE?.granted === true;
}

/** Kiểm tra giống server: trả 422 kèm details theo field. */
function validateBody(body, { requireName }) {
  const details = {};
  if (requireName || 'display_name' in body) {
    const name = (body.display_name ?? '').trim();
    if (!name) details.display_name = ['Tên hiển thị không được để trống.'];
    else if ([...name].length > 120) details.display_name = ['Tên hiển thị tối đa 120 ký tự.'];
  }
  for (const field of ['preferences', 'goals', 'restrictions', 'allergens']) {
    if (!(field in body)) continue;
    const arr = body[field];
    if (!Array.isArray(arr)) details[field] = ['Phải là danh sách.'];
    else if (arr.some((v) => !ALLOWED_VALUES[field].includes(v))) details[field] = ['Có giá trị không hợp lệ.'];
  }
  if (Object.keys(details).length) throw err(422, 'VALIDATION_ERROR', 'Dữ liệu không hợp lệ', details);
}

export const profileMock = {
  async createSession() {
    await wait();
    const s = load();
    sessionValid = true;
    s.session = { ...s.session, id: newId('sess'), expires_at: new Date(Date.now() + 864e5).toISOString() };
    save();
    return { session: { ...s.session } };
  },

  async getSession() {
    await wait();
    requireSession();
    return { session: { ...load().session } };
  },

  async listProfiles() {
    await wait();
    requireSession();
    if (once('error')) throw err(503, 'SERVICE_UNAVAILABLE', 'Hệ thống chưa sẵn sàng.');
    return load().profiles.map(view);
  },

  async getProfile(id) {
    await wait();
    requireSession();
    return view(findOwned(id));
  },

  async createProfile(body) {
    await wait();
    if (once('expired')) sessionValid = false;
    requireSession();
    if (once('422')) {
      throw err(422, 'VALIDATION_ERROR', 'Dữ liệu không hợp lệ', {
        display_name: ['Tên này không dùng được (mock 422).'],
      });
    }
    // Giống contract: bước tạo chỉ nhận display_name + preferences.
    validateBody(body, { requireName: true });
    const s = load();
    const profile = {
      id: newId('prf'),
      display_name: body.display_name.trim(),
      preferences: body.preferences ?? [],
      allergens: [],
      goals: [],
      restrictions: [],
      updated_at: nowIso(),
    };
    s.profiles.push(profile);
    if (!s.session.active_profile_id) s.session.active_profile_id = profile.id;
    save();
    return view(profile);
  },

  async updateProfile(id, body) {
    await wait();
    if (once('expired')) sessionValid = false;
    requireSession();
    const profile = findOwned(id);
    if (once('422')) {
      throw err(422, 'VALIDATION_ERROR', 'Dữ liệu không hợp lệ', {
        display_name: ['Tên này không dùng được (mock 422).'],
      });
    }
    validateBody(body, { requireName: false });
    const touchesSensitive = SENSITIVE.some((f) => f in body && (body[f].length > 0 || profile[f].length > 0));
    if (touchesSensitive && (once('403') || !healthGranted(id))) {
      throw err(403, 'CONSENT_REQUIRED', 'Cần đồng ý lưu thông tin sức khỏe.');
    }
    // Trả lại đúng giá trị vừa lưu (ví dụ C-08 trong contract trả allergens rỗng là chưa hợp lý).
    Object.assign(profile, body, { updated_at: nowIso() });
    if ('display_name' in body) profile.display_name = body.display_name.trim();
    save();
    return view(profile);
  },

  async selectProfile(id) {
    await wait();
    requireSession();
    findOwned(id);
    load().session.active_profile_id = id;
    save();
    return { active_profile_id: id };
  },

  async listConsents(id) {
    await wait();
    requireSession();
    findOwned(id);
    return Object.values(load().consents[id] ?? {});
  },

  async putConsent(id, purpose, { granted, policy_version }) {
    await wait();
    if (once('expired')) sessionValid = false;
    requireSession();
    findOwned(id);
    if (typeof granted !== 'boolean' || !policy_version) {
      throw err(422, 'VALIDATION_ERROR', 'Dữ liệu không hợp lệ', { granted: ['Bắt buộc true hoặc false.'] });
    }
    const s = load();
    const record = { profile_id: id, purpose, granted, policy_version, recorded_at: nowIso() };
    s.consents[id] = { ...(s.consents[id] ?? {}), [purpose]: record };
    save();
    return record;
  },
};
