/**
 * Danh sách lựa chọn cho form hồ sơ.
 *
 * ⚠ Contract (SYS-04) CHƯA có danh sách giá trị chính thức, chỉ có ví dụ
 * (MÓN_VIỆT, THEO_DÕI_BỮA_ĂN, PEANUT). Các giá trị dưới đây là BẢN NHÁP để
 * dựng UI – cần TV1 / TV3 chốt rồi sửa tại đúng file này (không phải sửa component).
 * `value` là mã gửi lên API, `label` là chữ hiển thị.
 */

/** Hiện ô dị ứng hay không (checklist: "và dị ứng nếu TV1 đồng ý"). */
export const ENABLE_ALLERGENS = true;

export const PREFERENCE_OPTIONS = [
  { value: 'MÓN_VIỆT', label: 'Món Việt' },
  { value: 'NHIỀU_RAU', label: 'Nhiều rau' },
  { value: 'MÓN_NƯỚC', label: 'Món nước' },
  { value: 'MÓN_KHÔ', label: 'Món khô' },
  { value: 'HẢI_SẢN', label: 'Hải sản' },
  { value: 'MÓN_CHAY', label: 'Món chay' },
];

export const GOAL_OPTIONS = [
  { value: 'THEO_DÕI_BỮA_ĂN', label: 'Theo dõi bữa ăn' },
  { value: 'ĂN_ĐA_DẠNG', label: 'Ăn đa dạng hơn' },
  { value: 'ĂN_CÂN_ĐỐI', label: 'Ăn cân đối' },
  { value: 'ĂN_NHIỀU_RAU', label: 'Ăn nhiều rau hơn' },
];

/** Chỉ là sở thích/hạn chế tự khai, KHÔNG đặt ngưỡng hay mức bệnh lý. */
export const RESTRICTION_OPTIONS = [
  { value: 'ĂN_NHẠT', label: 'Ăn nhạt' },
  { value: 'ÍT_NGỌT', label: 'Ít ngọt' },
  { value: 'ÍT_DẦU_MỠ', label: 'Ít dầu mỡ' },
  { value: 'KHÔNG_CAY', label: 'Không ăn cay' },
  { value: 'ĂN_CHAY', label: 'Ăn chay' },
  { value: 'MÓN_MỀM', label: 'Món mềm, dễ nhai' },
];

export const ALLERGEN_OPTIONS = [
  { value: 'PEANUT', label: 'Đậu phộng' },
  { value: 'TREE_NUT', label: 'Hạt cây (hạnh nhân, óc chó…)' },
  { value: 'SHELLFISH', label: 'Tôm, cua, sò' },
  { value: 'FISH', label: 'Cá' },
  { value: 'EGG', label: 'Trứng' },
  { value: 'MILK', label: 'Sữa' },
  { value: 'SOY', label: 'Đậu nành' },
  { value: 'WHEAT', label: 'Lúa mì (gluten)' },
];

/** Tập giá trị hợp lệ theo field – mock server dùng để trả 422. */
export const ALLOWED_VALUES = {
  preferences: PREFERENCE_OPTIONS.map((o) => o.value),
  goals: GOAL_OPTIONS.map((o) => o.value),
  restrictions: RESTRICTION_OPTIONS.map((o) => o.value),
  allergens: ALLERGEN_OPTIONS.map((o) => o.value),
};
