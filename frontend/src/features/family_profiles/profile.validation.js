import { DISPLAY_NAME_MAX } from './profile.types.js';

/** Trả về chuỗi lỗi, hoặc '' nếu hợp lệ. Tên bắt buộc, 1..120 ký tự. */
export function validateDisplayName(value) {
  const name = (value ?? '').trim();
  if (name.length === 0) return 'Vui lòng nhập tên hiển thị.';
  if ([...name].length > DISPLAY_NAME_MAX) {
    return `Tên hiển thị tối đa ${DISPLAY_NAME_MAX} ký tự.`;
  }
  return '';
}

/** Validate cả form. Các nhóm khác không bắt buộc nên chỉ kiểm tra tên. */
export function validateProfileForm(form) {
  const errors = {};
  const nameError = validateDisplayName(form.display_name);
  if (nameError) errors.display_name = nameError;
  return errors;
}

/**
 * Map error.details của lỗi 422 ({ field: ["Thông báo", ...] }) thành
 * { field: "Thông báo đầu tiên" } để gắn dưới từng ô.
 * Field không thuộc form được gom vào `_form`.
 */
export function mapServerDetails(details, knownFields) {
  const errors = {};
  if (!details || typeof details !== 'object') return errors;
  for (const [field, messages] of Object.entries(details)) {
    const text = Array.isArray(messages) ? messages[0] : String(messages);
    if (knownFields.includes(field)) errors[field] = text;
    else errors._form = errors._form ? `${errors._form} ${text}` : text;
  }
  return errors;
}
