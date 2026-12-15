/**
 * Kiểu dữ liệu hồ sơ – đặt đúng tên field theo NutriPlan_API_Contract (SYS-04).
 * Dự án dùng JS nên khai báo bằng JSDoc; editor vẫn gợi ý được.
 */

/**
 * @typedef {Object} Profile
 * @property {string}   id            UUID do server cấp (mock: prf_...)
 * @property {string}   display_name  1..120 ký tự
 * @property {string[]} preferences   Sở thích (tự khai, có thể [])
 * @property {string[]} allergens     Dị ứng – cần consent HEALTH_PROFILE
 * @property {string[]} goals         Mục tiêu – cần consent HEALTH_PROFILE
 * @property {string[]} restrictions  Hạn chế – cần consent HEALTH_PROFILE (chờ TV1 xác nhận)
 * @property {boolean}  active        Suy từ phiên
 * @property {string}   updated_at    UTC ISO 8601
 */

/**
 * @typedef {Object} ProfileCreateRequest   (C-06)
 * @property {string}    display_name
 * @property {string[]} [preferences]
 */

/**
 * @typedef {Object} ProfilePatchRequest    (C-08)
 * @property {string}   [display_name]
 * @property {string[]} [preferences]
 * @property {string[]} [allergens]
 * @property {string[]} [goals]
 * @property {string[]} [restrictions]
 */

/**
 * @typedef {Object} Consent
 * @property {string}  profile_id
 * @property {'HEALTH_PROFILE'|'AI_IMAGE_PROCESSING'|'IMAGE_STORAGE'} purpose
 * @property {boolean} granted
 * @property {string}  policy_version
 * @property {string}  recorded_at
 */

/**
 * @typedef {Object} DemoSession
 * @property {string}      id
 * @property {string|null} active_profile_id
 * @property {string}      [expires_at]
 */

export const CONSENT_PURPOSE = Object.freeze({
  HEALTH_PROFILE: 'HEALTH_PROFILE',
});

/** Phiên bản nội dung consent mà UI đang trình bày (gửi kèm C-11). */
export const POLICY_VERSION = 'consent-v1';

/** Các field nhạy cảm: chỉ lưu khi đã có consent HEALTH_PROFILE. */
export const SENSITIVE_FIELDS = Object.freeze(['goals', 'restrictions', 'allergens']);

export const DISPLAY_NAME_MAX = 120;
