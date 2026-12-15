/**
 * Dữ liệu nội dung cho Trang chủ (/).
 * Toàn bộ ảnh lưu cục bộ tại src/assets/ (không hotlink).
 */
import baTrungMealImg from '../assets/ba-trung-meal.jpg';
import ongThanhMealImg from '../assets/ong-thanh-meal.jpg';

const BENEFITS = [
  {
    id: 'no-weighing',
    icon: 'camera',
    title: 'Không cần cân đo hay nhập từng món',
    description:
      'Chỉ cần chọn một tấm ảnh mâm cơm nhà. Hệ thống tự nhận diện món ăn Việt quen thuộc và ước lượng khẩu phần.',
  },
  {
    id: 'per-member',
    icon: 'family',
    title: 'Đánh giá riêng theo từng người',
    description:
      'Cùng một bữa cơm nhưng có gợi ý ăn uống khác nhau cho người cần ăn nhạt, người hạn chế đồ ngọt hay người lớn tuổi ăn mềm.',
  },
  {
    id: 'easy-menu',
    icon: 'calendar',
    title: 'Thực đơn 3 ngày dễ đi chợ, dễ nấu',
    description:
      'Đề xuất sẵn bữa sáng, trưa, tối với nguyên liệu dễ mua ở chợ gần nhà, giúp người chăm sóc đỡ tốn công nghĩ món mỗi ngày.',
  },
];

const DEMO_FAMILY_MEMBERS = [
  {
    id: 'member_ba_trung',
    name: 'Bà Trung',
    age: 66,
    relation: 'Bà ngoại',
    careSummary: 'Cần ăn nhạt, tránh đồ kho mặn và nước chấm đậm.',
    eatingNotes: ['Ăn nhạt', 'Nhiều rau', 'Món mềm'],
    sampleDish: {
      name: 'Canh chua tôm giá đỗ',
      image: baTrungMealImg,
      imageAlt: 'Bát canh chua tôm nấu cùng giá đỗ, đậu bắp và rau thơm trên bàn gỗ sáng',
      suitability: 'good',
      suitabilityLabel: 'Phù hợp',
      note: 'Canh vị thanh, nhiều rau, dễ ăn và không quá mặn.',
    },
  },
  {
    id: 'member_ong_thanh',
    name: 'Ông Thanh',
    age: 70,
    relation: 'Ông ngoại',
    careSummary: 'Cần giảm đường, bớt cơm trắng và hạn chế món chiên nhiều dầu.',
    eatingNotes: ['Ít ngọt', 'Vừa cơm', 'Ít dầu mỡ'],
    sampleDish: {
      name: 'Cơm tấm sườn bì',
      image: ongThanhMealImg,
      imageAlt: 'Đĩa cơm tấm sườn nướng kèm dưa leo, cà chua và đồ chua trên bàn gỗ sáng',
      suitability: 'warn',
      suitabilityLabel: 'Ăn vừa phải',
      note: 'Nên ăn nửa phần cơm, thêm rau luộc và ít chan nước mắm ngọt.',
    },
  },
];

const HOW_IT_WORKS_STEPS = [
  {
    step: 1,
    title: 'Chọn ảnh bữa ăn',
    description:
      'Tải ảnh mâm cơm từ máy tính hoặc điện thoại, không cần tự nhập từng món.',
  },
  {
    step: 2,
    title: 'Xem đánh giá từng món',
    description:
      'Mỗi món có màu và biểu tượng rõ ràng theo hồ sơ ăn uống của từng thành viên.',
  },
  {
    step: 3,
    title: 'Điều chỉnh và lên thực đơn',
    description:
      'Xem gợi ý gia giảm ngay cho bữa đó hoặc tạo thực đơn 3 ngày cho cả nhà.',
  },
];

const FAQS = [
  {
    id: 'faq-doctor',
    question: 'NutriPlan có thay thế lời khuyên của bác sĩ không?',
    answer:
      'Không. NutriPlan là công cụ hỗ trợ tham khảo dinh dưỡng khi nấu ăn hằng ngày. Các quyết định về thuốc, phác đồ điều trị hoặc chế độ ăn kiêng đặc biệt luôn cần tuân theo chỉ định của bác sĩ điều trị.',
  },
  {
    id: 'faq-elderly',
    question: 'Người lớn tuổi ít dùng máy tính có tự xem được không?',
    answer:
      'Có. Giao diện dùng cỡ chữ lớn từ 18px trở lên, nút bấm rõ ràng, không dùng thao tác kéo thả hay menu ẩn. Mức phù hợp của từng món luôn kèm cả màu sắc, biểu tượng và chữ giải thích cụ thể.',
  },
  {
    id: 'faq-family',
    question: 'Nhà có nhiều người cùng ăn một mâm cơm thì xem thế nào?',
    answer:
      'Bạn có thể tạo nhiều hồ sơ trong mục Gia đình (ví dụ bà Trung, ông Thanh). Khi tải lên một tấm ảnh mâm cơm, bạn chỉ cần chuyển qua lại từng hồ sơ để xem món nào hợp hoặc cần ăn ít lại cho từng người.',
  },
  {
    id: 'faq-accuracy',
    question: 'Kết quả nhận diện món ăn từ ảnh có chính xác tuyệt đối không?',
    answer:
      'Phân tích từ ảnh mang tính ước lượng dựa trên món ăn và khẩu phần nhìn thấy. Sau khi hệ thống trả kết quả, bạn luôn có thể tự sửa lại tên món hoặc lượng ăn cho sát với cách nấu thực tế của gia đình.',
  },
  {
    id: 'faq-privacy',
    question: 'Ảnh bữa ăn và thông tin sức khỏe của gia đình có bị chia sẻ ra ngoài không?',
    answer:
      'Không. Dữ liệu sức khỏe và ảnh bữa ăn chỉ được lưu lại khi bạn chủ động bấm đồng ý trong hồ sơ, và chỉ dùng để đưa ra gợi ý ăn uống cho chính tài khoản của bạn.',
  },
];

const SAFETY_NOTICES = [
  {
    id: 'not-doctor',
    title: 'Không thay thế bác sĩ',
    description:
      'Kết quả chỉ để tham khảo khi nấu ăn hằng ngày, không thay thế khám bệnh hay đơn thuốc.',
  },
  {
    id: 'estimate-only',
    title: 'Chỉ số là mức ước lượng',
    description:
      'Phân tích từ ảnh mang tính tương đối. Bạn có thể tự sửa lại tên món hoặc khẩu phần cho đúng thực tế.',
  },
  {
    id: 'consent-first',
    title: 'Chỉ lưu khi bạn đồng ý',
    description:
      'Ảnh bữa ăn và thông tin sức khỏe chỉ được lưu lại sau khi bạn xác nhận đồng ý.',
  },
];

export const homeMock = {
  async getHomeOverview() {
    return {
      benefits: BENEFITS.map((b) => ({ ...b })),
      familyMembers: DEMO_FAMILY_MEMBERS.map((m) => ({
        ...m,
        eatingNotes: [...m.eatingNotes],
        sampleDish: { ...m.sampleDish },
      })),
      steps: HOW_IT_WORKS_STEPS.map((s) => ({ ...s })),
      faqs: FAQS.map((f) => ({ ...f })),
      safetyNotices: SAFETY_NOTICES.map((n) => ({ ...n })),
    };
  },
};
