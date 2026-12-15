import { currentSession, request } from './api.js';

export const consentDetails = {
  store_health_profile: {
    label: 'Cho phép lưu hồ sơ sức khỏe',
    description: 'Lưu thông tin thành viên, bệnh lý và dị ứng để quản lý bữa ăn của gia đình. Quyền này áp dụng cho hộ gia đình.',
  },
  send_image_to_ai_provider: {
    label: 'Cho phép gửi ảnh đến dịch vụ nhận diện bên ngoài',
    description: 'Ảnh bữa ăn sẽ được gửi ra ngoài máy chạy NutriPlan để nhận diện món ăn.',
  },
  llm_explanation: {
    label: 'Cho phép dùng LLM để giải thích',
    description: 'Gửi nhóm bệnh, số liệu dinh dưỡng liên quan và trích dẫn bằng chứng tới dịch vụ LLM để giải thích bữa ăn; không gửi tên, ảnh hoặc thông tin đăng nhập.',
  },
};

// Always recheck the server: the user may have revoked permission in another tab.
export async function runWithConsent(kind, accepted, work, {
  householdId = currentSession()?.householdId, client = request,
} = {}) {
  if (!Object.hasOwn(consentDetails, kind)) throw new Error('Quyền sử dụng dữ liệu không hợp lệ.');
  const { data } = await client(`/consents?householdId=${householdId}`);
  if (data?.consents?.[kind] !== true) {
    if (accepted !== true) throw new Error(`Cần đồng ý: ${consentDetails[kind].label}.`);
    const updated = await client('/consents', { method: 'PUT', body: {
      householdId, policyVersion: data.policyVersion, consents: { [kind]: true },
    } });
    if (updated.data?.consents?.[kind] !== true) throw new Error('Chưa ghi nhận được quyền sử dụng dữ liệu. Vui lòng thử lại.');
  }
  return work();
}
