import { service } from './nutriplan.js';

const BENEFITS = [
  {
    id: 'no-weighing',
    icon: 'camera',
    title: 'Không cần cân đo hay nhập từng món',
    description:
      'Chỉ cần chọn một tấm ảnh bữa ăn. Hệ thống nhận diện món ăn Việt quen thuộc và gợi ý khẩu phần.',
  },
  {
    id: 'per-member',
    icon: 'family',
    title: 'Đánh giá riêng theo từng người',
    description:
      'Cùng một bữa cơm nhưng có giải thích dinh dưỡng và lời khuyên riêng theo bệnh lý và dị ứng của từng thành viên.',
  },
  {
    id: 'easy-menu',
    icon: 'calendar',
    title: 'Thực đơn hằng ngày & Hôm nay ăn gì?',
    description:
      'Gợi ý thực đơn theo calo hoặc chọn nhanh bữa ăn cho cả nhà dựa trên khẩu vị, bệnh lý và dị ứng.',
  },
];

const HOW_IT_WORKS_STEPS = [
  {
    step: 1,
    title: 'Chọn ảnh bữa ăn',
    description: 'Tải ảnh từ máy tính hoặc điện thoại, không cần tự nhập từng món từ đầu.',
  },
  {
    step: 2,
    title: 'Chỉnh sửa & xác nhận khẩu phần',
    description: 'Chọn đúng biến thể món ăn và xác nhận gram thực tế để tính dinh dưỡng chính xác.',
  },
  {
    step: 3,
    title: 'Xem ý nghĩa bữa ăn & lời khuyên',
    description: 'Xem tổng dinh dưỡng và nhận phân tích theo bệnh lý, dị ứng của từng thành viên.',
  },
];

const FAQS = [
  {
    id: 'faq-doctor',
    question: 'NutriPlan có thay thế lời khuyên của bác sĩ không?',
    answer:
      'Không. NutriPlan là công cụ hỗ trợ tham khảo dinh dưỡng khi nấu ăn hằng ngày. Các quyết định về thuốc hoặc phác đồ điều trị luôn cần tuân theo chỉ định của bác sĩ.',
  },
  {
    id: 'faq-elderly',
    question: 'Người lớn tuổi có dễ xem và thao tác không?',
    answer:
      'Có. Giao diện dùng cỡ chữ lớn từ 18px trở lên, nút bấm rõ ràng, kèm giải thích dinh dưỡng dễ hiểu và khuyến cáo cụ thể.',
  },
  {
    id: 'faq-family',
    question: 'Nhà có nhiều người cùng ăn một mâm cơm thì dùng thế nào?',
    answer:
      'Bạn có thể thêm hồ sơ từng thành viên trong mục Gia đình và dùng mục "Hôm nay ăn gì?" để hệ thống gợi ý món phù hợp chung hoặc tách riêng theo nhu cầu.',
  },
  {
    id: 'faq-privacy',
    question: 'Ảnh bữa ăn và thông tin sức khỏe có được kiểm soát quyền lưu trữ không?',
    answer:
      'Có. Thông tin sức khỏe, ảnh gửi xử lý và dữ liệu học liên tục đều tôn trọng lựa chọn đồng ý của bạn trong mục Cài đặt.',
  },
];

const SAFETY_NOTICES = [
  {
    id: 'not-doctor',
    title: 'Không thay thế bác sĩ',
    description: 'Kết quả chỉ để tham khảo khi chuẩn bị bữa ăn, không thay thế khám bệnh hay đơn thuốc.',
  },
  {
    id: 'estimate-only',
    title: 'Khối lượng cần bạn xác nhận',
    description: 'Ước lượng gram từ ảnh chỉ mang tính gợi ý. Hãy kiểm tra và chỉnh lại trước khi tính dinh dưỡng.',
  },
  {
    id: 'consent-first',
    title: 'Chỉ lưu khi bạn đồng ý',
    description: 'Bạn luôn kiểm soát các quyền lưu hồ sơ sức khỏe và dữ liệu bữa ăn trong Cài đặt.',
  },
];

export const homeApi = {
  async getHomeOverview() {
    const [family, diary] = await Promise.all([
      service.getFamily().catch(() => []),
      service.getDiary('all').catch(() => []),
    ]);
    return {
      benefits: BENEFITS,
      steps: HOW_IT_WORKS_STEPS,
      faqs: FAQS,
      safetyNotices: SAFETY_NOTICES,
      family,
      diary,
    };
  },
};
