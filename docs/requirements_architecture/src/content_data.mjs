// Data module containing the verified, evidence-backed content for NutriPlan
// Requirements, Design Principles, Architecture, Traceability, Deviations & Appendix.

export const DOC_META = {
  university: 'ĐẠI HỌC QUỐC GIA HÀ NỘI',
  school: 'TRƯỜNG ĐẠI HỌC CÔNG NGHỆ',
  course: 'HỌC PHẦN: TƯƠNG TÁC NGƯỜI – MÁY (INT2041_1)',
  docType: 'TÀI LIỆU ĐẶC TẢ YÊU CẦU, NGUYÊN TẮC THIẾT KẾ VÀ KIẾN TRÚC HỆ THỐNG',
  titleVi: 'Hệ thống AI phân tích bữa ăn và đề xuất thực đơn cá nhân hoá theo bệnh lý của từng thành viên trong gia đình',
  titleEn: 'AI-based Meal Analysis and Disease-Aware Personalized Menu Recommendation System for Family Members',
  internalName: 'NutriPlan',
  group: 'Nhóm 10 – INT2041_1',
  members: [
    { name: 'Đặng Danh Công', id: '24021396' },
    { name: 'Nguyễn Văn Hoàng Anh', id: '24021372' },
    { name: 'Trương Việt Anh', id: '24021379' },
    { name: 'Bùi Quang Huy', id: '24021513' },
  ],
  dateLabel: 'Hà Nội, tháng 12 năm 2026',
  repoRef: 'Nhánh VAnh · Commit 986a59f · Ngày kiểm kê 16/12/2026',
};

export const DESIGN_PRINCIPLES = [
  {
    id: 'P1',
    group: 'HCI & Human–AI',
    name: 'Human-in-the-Loop & Tương tác Chủ động Hỗn hợp (Mixed-Initiative)',
    rule: 'AI không tự chốt món ăn hay tự tính dinh dưỡng từ ảnh; mọi kết quả nhận diện đều là gợi ý chờ người dùng xác nhận biến thể món, điều chỉnh gram hoặc khoanh bổ sung món bị bỏ sót.',
    evidence: 'model_mapping.json (automatic_mapping=false); CapturePage.jsx (Gợi ý từ ảnh, DishLookup, RegionDishForm); meal_service.py',
    tradeoff: 'Tăng thêm 1–2 bước xác nhận so với tự động hóa hoàn toàn, nhưng giảm mạnh rủi ro tính sai dinh dưỡng do nhầm biến thể món (ví dụ phở bò vs phở gà, rau luộc vs rau xào).',
  },
  {
    id: 'P2',
    group: 'HCI & Human–AI',
    name: 'Hiệu chỉnh Niềm tin & Minh bạch Bất định (Trust Calibration)',
    rule: 'Mọi khẩu phần dự đoán từ ảnh gắn nhãn rõ là "ước lượng" (unvalidated_estimate); phát hiện và cảnh báo ngoại lai > 2,5× khẩu phần chuẩn; giữ nguyên giá trị thiếu (—) thay vì biến thành 0; công khai khi lời khuyên dùng mẫu KB thay vì LLM.',
    evidence: 'vietfood_adapter.py (status="unvalidated_estimate"); CapturePage.jsx (outlier guard); nutrition_service.py (missingNutrients); meal_guidance.py (generatedBy)',
    tradeoff: 'Hiển thị dấu "—" ở các món thiếu natri/kali có thể khiến người dùng thấy bảng chưa kín số, nhưng ngăn hiểu lầm nguy hiểm rằng món đó chứa 0 mg muối/kali.',
  },
  {
    id: 'P3',
    group: 'HCI & Human–AI',
    name: 'Cảnh báo Giải thích & Hành động hóa (Explainable & Actionable Warnings)',
    rule: 'Mọi cảnh báo đều nêu rõ chất/dị nguyên liên quan, con số cụ thể của bữa ăn, món đóng góp chính và đường dẫn tài liệu y khoa; ở UC2 đi kèm ngay nút đổi món có so sánh chênh lệch dinh dưỡng (nutritionDelta).',
    evidence: 'meal_guidance.py (clinicalOverview, UnifiedMealNotes); medical_advice.py; menu_plan_service.py (/alternatives, nutritionDelta); CapturePage.jsx',
    tradeoff: 'Rút gọn thẻ lưu ý lặp (UnifiedMealNotes) giúp người lớn tuổi dễ đọc hơn nhưng đòi hỏi bộ khử trùng lặp chuẩn xác ở backend để không mất cảnh báo dị ứng.',
  },
  {
    id: 'P4',
    group: 'HCI & Human–AI',
    name: 'Khả năng Sửa sai & Hoàn tác Không Rủi ro (Forgiveness & Undo)',
    rule: 'Bữa ăn và thực đơn đi qua trạng thái bản nháp (draft) có thể chỉnh sửa nhiều lần, lưu lịch sử phiên bản để hoàn tác 1–5 bước; mọi thao tác xóa đều có bước xác nhận tường minh.',
    evidence: 'MEAL_REVISION_HISTORY (POST /meals/{id}/undo); MENU_PLAN_REVISION_HISTORY (POST /menu-plans/{id}/undo); MenuPage.jsx (draftHistory); DiaryPage.jsx (window.confirm)',
    tradeoff: 'Backend đã hiện thực hoàn tác cho cả UC1 và UC2, nhưng giao diện FE mới gắn nút Hoàn tác cho UC2 (cần bổ sung nút gọi /meals/{id}/undo ở UC1 để đồng nhất trải nghiệm).',
  },
  {
    id: 'P5',
    group: 'HCI & Human–AI',
    name: 'Thiết kế Tiếp cận cho Người Lớn Tuổi (Senior-Friendly & Inclusive UI)',
    rule: 'Cỡ chữ nền lớn 18 px, điều khiển chính cao ≥ 48 px, nền sáng ấm tương phản cao, mã hóa trạng thái bằng biểu tượng + chữ (không chỉ màu sắc), không ép kéo-thả (hỗ trợ nhấp 2 góc & bàn phím), xuất PDF cỡ chữ lớn (14–18 pt) để in dán tủ lạnh.',
    evidence: 'tokens.css (--fs-base:18px, --control-h:48px); accessibility.css; Feedback.jsx (Modal focus-trap); CapturePage.jsx (keyboard bbox); menu_plan_service.py (_pdf_export)',
    tradeoff: 'Một số nút phụ (nav mobile, nút xóa ảnh 30–32 px) và CSS desktop-first (max-width) chưa đạt tuyệt đối chuẩn 48 px / mobile-first; cần tinh chỉnh ở vòng cải tiến UX tiếp theo.',
  },
  {
    id: 'P6',
    group: 'Kiến trúc & An toàn',
    name: 'Phân tách Tuyệt đối Vai trò AI – Toán học – Luật – Ngôn ngữ',
    rule: 'AI Vision chỉ phát hiện món và ước lượng gram (nutrition_status="not_computed"); tính dinh dưỡng chạy công thức xác định 100%; bộ quy tắc có nguồn quyết định ràng buộc cứng; LLM chỉ diễn đạt giải thích tự nhiên từ tài liệu RAG.',
    evidence: 'response.schema.json; nutrition_service.py; rules_service.py; medical_advice.py; meal_guidance.py; llm_guardrails.py',
    tradeoff: 'Không cho phép LLM tự tính cộng calo hay tự sáng tạo thực đơn toàn phần, đổi lại đảm bảo tính lặp lại xác định và 0% sai số số học do mô hình ngôn ngữ.',
  },
  {
    id: 'P7',
    group: 'Kiến trúc & An toàn',
    name: 'An toàn theo Mặc định & Fail-Closed với Ràng buộc Cứng',
    rule: 'Tuyệt đối không nới lỏng dị nguyên (loại toàn bộ contains/possible/unknown) hay 12 HEALTH_RULE để cố sinh thực đơn; mọi quy tắc kích hoạt bắt buộc có nguồn (CHECK enabled→source_id); tự động giới hạn phạm vi trẻ em < 18t, thai kỳ và từ chối chẩn đoán/kê đơn.',
    evidence: 'schema.sql:285-286 (chk_rule_enabled_has_source); menu_plan_service.py; household_meal_service.py; medical_advice.py:324; llm_guardrails.py',
    tradeoff: 'Hồ sơ cực đoan (kết cấu lỏng + nhiều dị ứng nặng) có thể bị từ chối tạo thực đơn kèm lý do thay vì sinh thực đơn kém an toàn — ưu tiên an toàn lâm sàng tuyệt đối.',
  },
  {
    id: 'P8',
    group: 'Kiến trúc & An toàn',
    name: 'Quyền Riêng tư theo Thiết kế, Opt-in Consent & Zero-PII LLM',
    rule: 'Bốn quyền đồng ý mặc định TẮT (opt-in) có nhật ký CONSENT_HISTORY; loại bỏ 31 trường PII và che bí mật trước khi gọi LLM; tách bảng CONTINUOUS_LEARNING_LABEL khỏi mọi mã người dùng/bữa ăn và xóa EXIF ảnh; khóa API không bao giờ gửi xuống trình duyệt.',
    evidence: 'consent_service.py; llm_privacy.py; schema.sql:333-346; region_learning.py; frontend/vite.config.js; frontend/server/api-proxy.js',
    tradeoff: 'Việc tách định danh hoàn toàn ở bảng học liên tục khiến không thể truy ngược ảnh về tài khoản, đổi lại bảo vệ quyền riêng tư tuyệt đối khi xuất dataset huấn luyện.',
  },
  {
    id: 'P9',
    group: 'Kiến trúc & An toàn',
    name: 'Chống Ảo giác & Chịu lỗi Đa tầng (Anti-Hallucination & Graceful Degradation)',
    rule: 'Kiểm duyệt hậu sinh 6 luật bắt buộc (số liệu ±2%, dữ liệu thiếu, cấm kê đơn/chẩn đoán/an toàn 100%, phạm vi thai kỳ, chống lộ ID, độ dài); kết hợp failover đa tầng Vision (HTTP→CPU→thủ công) và LLM (Groq 120b→20b→Gemini→llama.cpp→Template KB) kèm circuit breaker.',
    evidence: 'llm_guardrails.py; llm_providers.py (_MODEL_COOLDOWNS, _CIRCUITS); meal_service.py:289-301; meal_guidance.py:761-795',
    tradeoff: 'Dưới giới hạn Groq miễn phí (8.000 TPM/model), hệ thống chủ động chuyển về mẫu KB có nguồn (58% trong benchmark tải liên tục) để giữ 0% lỗi HTTP và độ trễ thấp.',
  },
  {
    id: 'P10',
    group: 'Kiến trúc & An toàn',
    name: 'Chuẩn hóa Dữ liệu 100 g, Nguyên vẹn SHA-256 & Làm mới Cache Tức thời',
    rule: 'Quy chuẩn toàn bộ 335 thực phẩm về cơ sở 100 g phần ăn được; mỗi bản ghi dinh dưỡng và trọng số model đều đối chiếu SHA-256 nguồn gốc; tự động vô hiệu hóa toàn bộ cache KB/RAG/LLM khi tệp KB thay đổi (mtime_ns + size).',
    evidence: 'data/knowledge_base/vietfood/data/nutrition.csv (335×100g); manifest.json; test_vietfood_nutrition.py (test_provenance_hashes); vietfood.py (_sync_kb_freshness)',
    tradeoff: 'Thêm bước kiểm tra stat tệp (được debounce 0,25 s để không làm chậm vòng lặp sinh thực đơn) giúp bảo đảm RAG không bao giờ trả dữ liệu cũ sau khi cập nhật tri thức.',
  },
  {
    id: 'P11',
    group: 'Kiến trúc & An toàn',
    name: 'Cách ly Ranh giới Bảo mật & Kiểm thử Nội bộ (QA Isolation)',
    rule: 'Cổng Testing Console (/internal/testing/*) chỉ tồn tại ở Backend khi bật cờ QA, xác thực bằng token độc lập, bị chặn hoàn toàn tại cả Vite Dev Proxy lẫn Vercel Serverless Proxy và không có bất kỳ tham chiếu nào trong mã nguồn FE.',
    evidence: 'backend/app/routers/testing.py (include_in_schema=False); frontend/vite.config.js:24-34; frontend/server/api-proxy.js:93-95; proxy.test.js:151',
    tradeoff: 'Đội ngũ QA truy cập cổng kiểm thử trên cổng riêng :8000 tách khỏi giao diện người dùng :5173, loại bỏ nguy cơ lộ công cụ nội bộ ra môi trường công khai.',
  },
];

export const SCOPE_GROUPS = [
  {
    title: '3.1 In-scope — Đã hiện thực hoàn chỉnh (Có bằng chứng mã nguồn)',
    rows: [
      ['Đăng ký, đăng nhập & bảo vệ phiên', 'Hỗ trợ email/SĐT (+84)/username, mật khẩu ≥12 ký tự (PBKDF2 600k), khóa 15 phút sau 5 lần sai, token SHA-256 (TTL 24h), đăng xuất, phiên ẩn danh API.', 'Đề bài 6; BC 4.6; Code', 'auth.py; auth_service.py; passwords.py; LoginPage.jsx; RegisterPage.jsx'],
      ['Quản lý đồng ý (Consent) & lịch sử kiểm toán', '4 cờ đồng ý opt-in (store_health_profile, send_image_to_ai_provider, llm_explanation, usage_analytics), lưu vết CONSENT_HISTORY, chặn API nếu chưa đồng ý.', 'Đề bài 6; Chi tiết thay đổi #5', 'consents.py; consent_service.py; consent.js; ConsentField.jsx'],
      ['Hồ sơ hộ gia đình & thành viên (4 bệnh, 8 dị ứng)', 'CRUD thành viên: tên, tuổi, cân nặng, chiều cao, BMI, 4 bệnh (T2DM, HTN, CKD, CVD — vượt mức 3 bệnh kế hoạch), 8 dị nguyên, 5 khẩu vị, kết cấu (normal/soft/liquid), mục tiêu kcal.', 'BC 3.1, 4.2; Code', 'members.py; profiles.py; FamilyPage.jsx; conditions.js'],
      ['UC1: Tải 1–5 ảnh & nhận diện 57 lớp món Việt', 'Tải cộng dồn 1–5 ảnh (FE ≤3MiB, BE ≤8MiB), kiểm tra magic-bytes & SHA-256, chạy YOLO11m (57/68 lớp hỗ trợ) + FoodCNNv2 (ước lượng gram), hiển thị khung BBox 3 màu, fallback HTTP→CPU→tìm thủ công.', 'BC 4.2; Yêu cầu cập nhật; Code', 'meals.py; vision_service.py; vietfood.py; vietfood_adapter.py; CapturePage.jsx'],
      ['Hiệu chỉnh Human-in-the-Loop & Tính dinh dưỡng 100g', 'Chọn đúng biến thể trong 335 món (100% chuẩn 100g: 326 DISH + 9 INGREDIENT), sửa gram, cảnh báo ngoại lai >2,5×, khoanh thêm món bỏ sót (chuột/2 góc/bàn phím), tính 11 dưỡng chất + 102 vi chất giữ None cho thiếu.', 'BC 4.2, 6.2; Code', 'nutrition_service.py; meal_service.py; nutrition.csv; CapturePage.jsx'],
      ['Phân tích bữa ăn & Lời khuyên RAG + LLM + Guardrails', 'Hợp nhất phân tích & lời khuyên trên nút "Phân tích bữa ăn và lời khuyên"; RAG chỉ mục IDF trên 55 chunks (tự làm mới cache); lọc 31 trường PII; định tuyến Groq (120b→20b)→Gemini→llama.cpp; kiểm duyệt 6 luật chống ảo giác + fallback KB.', 'BC 4.5, 5, 6.1; Code', 'meal_guidance.py; medical_advice.py; llm_providers.py; llm_guardrails.py; llm_privacy.py'],
      ['Nhật ký bữa ăn theo thành viên & ngày', 'Lưu bữa ăn xác nhận, tổng hợp calo/macro trong ngày so với mục tiêu, lọc theo thành viên/ngày, mở lại bản nháp chỉnh tiếp, xóa có xác nhận.', 'BC 4.2; Code', 'meals.py:128; assessment_service.py; DiaryPage.jsx'],
      ['UC2: Đề xuất thực đơn cá nhân 1 ngày + Tương tác + PDF', 'Sinh thực đơn 1 ngày (3 bữa) thỏa 100% dị nguyên, kết cấu, 12 HEALTH_RULE, canh ≤450g, không lặp trưa–tối, kcal ±5%; hỗ trợ khóa món, đổi món (5–10 gợi ý kèm delta), sinh lại chưa khóa, hoàn tác 1–5 bước, xuất PDF/HTML cỡ chữ lớn.', 'BC 4.2, 4.4; Mục tiêu 1.2', 'menu_plans.py; menu_plan_service.py; MenuPage.jsx'],
      ['UC2 Mở rộng đã làm: Gợi ý bữa ăn hộ gia đình ("Hôm nay ăn gì?")', 'Chọn nhiều thành viên ăn chung + khẩu vị; lọc chéo dị nguyên; trả mâm chung (shared, khẩu phần riêng từng người) hoặc tách riêng (individual/partial); chọn phương án bằng LLM có fallback; 1-click lưu nhật ký.', 'BC 9.3 (mở rộng đã làm sớm); Code', 'household_meal_service.py; HouseholdMealPage.jsx; TodayMealsPage.jsx'],
      ['Học liên tục từ vùng khoanh (Backend) & Kiểm thử 5 tầng', 'Khoanh vùng BBox → CONTINUOUS_LEARNING_LABEL (không FK user) → VLM :8082 duyệt → continue_learning.csv (ẩn UI chấm sao). Testing Console nội bộ 32 ô (31/31 tự động Đạt) cô lập ở BE + 3 job CI + bộ benchmark T1–T6.', 'Kiến trúc QA; Yêu cầu cập nhật', 'region_learning.py; visual_reviewer.py; backend/app/testing/*; benchmarks/'],
    ],
  },
  {
    title: '3.2 In-scope — Cam kết cho bàn giao nhưng chưa hoàn thiện / hiện thực một phần',
    rows: [
      ['Chuyển đổi thành viên trên cùng một mâm cơm ở UC1', 'Backend hỗ trợ đa thành viên (MEAL_MEMBER, ASSESSMENT), nhưng FE CapturePage.jsx:798 khóa ô chọn thành viên (disabled={Boolean(meal)}) ngay khi tạo nháp.', 'BC 3.1, 3.2 (bà Trung vs ông Thanh)', 'CapturePage.jsx:798 (cần mở khóa/chọn chuyển thành viên trên cùng nháp)'],
      ['Hiển thị mức phù hợp Xanh / Vàng / Đỏ & Món thay thế ở UC1', 'Component SuitabilityBadge.jsx tồn tại nhưng không được import; FE không gọi /meals/{id}/assessments mà hiển thị UnifiedMealNotes (Tránh/Cần lưu ý/Tham khảo); đổi món thay thế mới có ở UC2.', 'BC 4.2, 6.2', 'SuitabilityBadge.jsx (unused); CapturePage.jsx'],
      ['Nút Hoàn tác (Undo) trên giao diện UC1', 'Backend đã có MEAL_REVISION_HISTORY và POST /meals/{id}/undo (1–5 bước), nhưng CapturePage.jsx chưa gắn nút gọi.', 'BC 6.2', 'meal_service.py:601; CapturePage.jsx'],
      ['Hộp thoại Consent tường minh cho llm_explanation ở UC1', 'Consent llm_explanation có ở backend và consent.js, nhưng CapturePage.jsx gọi POST /meals/{id}/explain trực tiếp không qua ConsentField.', 'Đề bài 6; Chi tiết thay đổi #5', 'consent.js; CapturePage.jsx'],
      ['Thực đơn nhiều ngày (mục tiêu 3 ngày)', 'Schema DB và vòng lặp nội bộ hỗ trợ duration_days, nhưng API MenuGenerateInput.days khóa Literal[1]=1 và FE cố định 1 ngày (theo cập nhật NFR 1 ngày).', 'BC 4.2, 9.3 (mục tiêu 3 ngày)', 'e2e.py:181; nutriplan.js:179'],
      ['PWA hoàn chỉnh, Mobile-first CSS & chuẩn ≥48px toàn diện', 'Chưa có manifest.json / Service Worker; CSS dùng max-width (desktop-first); một số nút phụ (nav mobile, nút xóa ảnh) có kích thước 30–44px và chưa có @media print CSS.', 'BC 4.1, 5, 6.2', 'frontend/public/.gitkeep; frontend/src/styles/*.css'],
      ['Đánh giá thực nghiệm còn thiếu (T1, T2, T3 chuyên gia, Usability)', 'Chưa có tập ảnh held-out độc lập cho T1, tập cân gram món Việt cho T2, điểm chấm của chuyên gia dinh dưỡng thật cho T3 (30 kịch bản đã chuẩn bị sẵn) và khảo sát SUS/NASA-TLX trên 5–15 người dùng thật.', 'Đề bài 2.3; BC 8.1, 8.2', 'benchmarks/t1_t2_vision_status.csv; t3_expert_review_template.csv'],
    ],
  },
  {
    title: '3.3 Out-of-scope — Không thực hiện (và phân tách ranh giới "Xử lý an toàn")',
    rows: [
      ['Chẩn đoán, kê đơn, chỉnh liều thuốc hoặc thay thế bác sĩ [Xử lý an toàn]', 'Ngoài thẩm quyền y khoa và quy định đạo đức Đề bài mục 6. Hệ thống chủ động phát hiện và CHẶN qua llm_guardrails (medication_prescribing, medical_diagnosis_or_cure) + hiển thị tuyên bố miễn trừ.', 'Đề bài 6; BC 4.5', 'llm_guardrails.py:14-39; AppLayout.jsx:174; menu_plan_service.py:1895'],
      ['Phụ nữ mang thai / Đái tháo đường thai kỳ [Xử lý an toàn]', 'KB lâm sàng chỉ phủ người lớn ≥18 tuổi không mang thai. Hệ thống chặn nội dung thai kỳ qua llm_guardrails (out_of_scope_pregnancy) và prompt hệ thống; tuy nhiên FamilyPage chưa có ô khai báo mang thai.', 'Yêu cầu KB; Code', 'llm_guardrails.py:40-45; local_explanation.py:143; vietfood_kb.py:309'],
      ['Tư vấn bệnh lý mạn tính cho trẻ em < 18 tuổi [Xử lý an toàn]', 'Không áp ngưỡng người lớn cho trẻ em: medical_advice trả out_of_scope, RAG lọc bỏ chunk bệnh lý người lớn (chỉ giữ cảnh báo dị ứng), household_meal bỏ điểm bệnh lý người lớn.', 'Đề bài 6; Code', 'medical_advice.py:324; vietfood.py:238; household_meal_service.py:130'],
      ['Nhận diện tự động món ngoài 57 lớp mô hình hỗ trợ', 'YOLO11m huấn luyện 68 lớp, lọc còn 57 lớp đầu ra (loại 11 lớp kém tin cậy/phi thực phẩm như Con người). Món ngoài 57 lớp được xử lý qua khoanh vùng + tìm thủ công 335 món.', 'BC 7; Code', 'ai/models/vietfood/config.json; CapturePage.jsx:777-783'],
      ['Ước lượng chính xác lượng muối, dầu, đường gia vị từ ảnh', 'Ảnh 2D không thể đo lượng gia vị hòa tan trong nước dùng/món kho. Hệ thống cảnh báo minh bạch và cho phép người dùng xác nhận/điều chỉnh khẩu phần và đọc nguồn ẩn (nước mắm, mắm tôm).', 'BC 4.5', 'docs/huong-dan-anh-nhan-dien.md; food_allergens.csv'],
      ['Tự tạo ngưỡng y khoa không có nguồn trích dẫn', 'Bị cấm tuyệt đối bởi ràng buộc DB CHECK (enabled = FALSE OR source_id IS NOT NULL) và chính sách KB.', 'BC 4.5; Chi tiết thay đổi #4', 'schema.sql:285-286; rules.seed.json'],
      ['Chức năng thương mại, ứng dụng native iOS/Android & lưu kho ảnh gốc lâu dài', 'Không nằm trong mục tiêu học phần 8 tuần: không thanh toán, không mạng xã hội, không app native; ảnh tải lên đi qua bộ nhớ để suy luận (chỉ lưu JPEG bỏ EXIF khi bật học liên tục có chủ đích).', 'Đề bài 2.2; BC 4.1', 'docs/architecture/system-architecture.md; region_learning.py'],
    ],
  },
  {
    title: '3.4 Hướng mở rộng (Future Work)',
    rows: [
      ['Mở rộng nhóm bệnh lý & tương tác thuốc–thực phẩm', 'Bổ sung Gout (purin/axit uric), Loãng xương (canxi/vitamin D), rối loạn mỡ máu chi tiết và cảnh báo tương tác thuốc–thức ăn (ví dụ warfarin–vitamin K) sau khi có thẩm định lâm sàng.', 'BC 9.3', 'clinical_kb.json; rules.seed.json'],
      ['Thực đơn 3–7 ngày & hỗ trợ danh sách đi chợ', 'Mở khóa duration_days=3..7 trên API/FE kèm tổng hợp nguyên liệu đi chợ theo tuần và tối ưu chống lặp món đa ngày.', 'BC 9.3; menu_plan_service.py', 'menu_plan_service.py (đã có day_index)'],
      ['Nâng cấp độ chính xác nhận diện & ước lượng khẩu phần món Việt', 'Thu thập tập ảnh held-out độc lập (T1), tập cân khối lượng thật bữa Việt (T2) để tinh chỉnh FoodCNNv2 / bổ sung chuẩn hóa vật tham chiếu hoặc độ sâu, vận hành vòng lặp fine-tune YOLO liên tục.', 'BC 9.3; audit_report.md mục 8', 'ai/training/continuous_yolo.py; data/portion_ground_truth/'],
      ['Hoàn thiện PWA offline, thông báo nhắc bữa & đánh giá lâm sàng chính thức', 'Bổ sung manifest/Service Worker, CSS @media print, mở khóa chuyển thành viên UC1, mời chuyên gia dinh dưỡng chấm T3 và thử nghiệm usability trên 10–15 người ≥55 tuổi.', 'BC 4.1, 8.2', 'frontend/public/; benchmarks/t3_expert_review_template.csv'],
    ],
  },
];

export const USE_CASES = [
  ['UC-01', 'Đăng ký, đăng nhập & quản lý đồng ý', 'Người lớn tuổi; Người chăm sóc', 'Tạo tài khoản hộ gia đình, xác thực an toàn và cấp/thu hồi 4 quyền đồng ý sử dụng dữ liệu.', 'Đã hiện thực'],
  ['UC-02', 'Quản lý hồ sơ thành viên gia đình', 'Người chăm sóc; Thành viên riêng', 'Thêm/sửa/xóa thành viên với tuổi, chỉ số cơ thể, 4 bệnh lý, 8 dị ứng, 5 khẩu vị, kết cấu và kcal mục tiêu.', 'Đã hiện thực'],
  ['UC-03', 'Phân tích ảnh bữa ăn (UC1 chính)', 'Người lớn tuổi; Người chăm sóc', 'Tải 1–5 ảnh, nhận diện 57 lớp món Việt + ước lượng gram, hiệu chỉnh biến thể/khẩu phần/khoanh món bỏ sót, tính 11 dưỡng chất.', 'Đã hiện thực'],
  ['UC-04', 'Phân tích bữa ăn & lời khuyên có kiểm soát', 'Người lớn tuổi; Người chăm sóc', 'Đối chiếu hồ sơ bệnh lý/dị ứng, truy xuất RAG, sinh lời khuyên tự nhiên qua LLM có 6 luật Guardrails và fallback KB.', 'Một phần (thiếu chuyển người trực tiếp trên nháp & đèn X/V/Đ ở FE)'],
  ['UC-05', 'Ghi nhận & theo dõi nhật ký bữa ăn', 'Người lớn tuổi; Người chăm sóc', 'Chốt bữa ăn vào nhật ký, xem tổng năng lượng/macro theo ngày/thành viên, mở lại bản nháp hoặc xóa.', 'Đã hiện thực'],
  ['UC-06', 'Đề xuất thực đơn cá nhân 1 ngày (UC2 chính)', 'Người chăm sóc; Người lớn tuổi', 'Sinh thực đơn 1 ngày thỏa 100% ràng buộc cứng; khóa món, đổi món, sinh lại phần chưa khóa, hoàn tác và xuất PDF cỡ chữ lớn.', 'Đã hiện thực (1 ngày; 3 ngày còn kế hoạch)'],
  ['UC-07', 'Gợi ý bữa ăn hộ gia đình ("Hôm nay ăn gì?")', 'Người chăm sóc; Thành viên riêng', 'Đề xuất mâm chung (shared) hoặc tách riêng (individual/partial) cho nhiều thành viên có khẩu vị & bệnh lý khác nhau.', 'Đã hiện thực (vượt MVP)'],
  ['UC-08', 'Thu thập dữ liệu học liên tục (ẩn UI đánh giá)', 'Người dùng (gián tiếp); Hệ thống', 'Lưu khung khoanh món bỏ sót tách định danh, duyệt VLM cục bộ (:8082) và xuất continue_learning.csv.', 'Đã hiện thực (API đánh giá sao ẩn UI)'],
  ['UC-09', 'Kiểm thử hệ thống & Release Gate nội bộ', 'Quản trị / QA nội bộ', 'Chạy 32 ô kiểm thử 5 tầng, theo dõi SSE và duyệt 6 cổng Release Gate tại /internal/testing/ui (chỉ BE).', 'Đã hiện thực'],
];

export const FR_GROUPS = [
  {
    title: '5.1 Nhóm Tài khoản, Phiên & Đồng ý (AUTH)',
    rows: [
      ['FR-AUTH-01', 'Đăng ký tài khoản hộ gia đình', 'Hệ thống cho phép đăng ký bằng email, số điện thoại VN (+84) hoặc username kèm tên hộ, mật khẩu ≥12 ký tự và xác nhận điều khoản (policyVersion=0.1).', 'Người chăm sóc; Người lớn tuổi', 'Must', 'Given biểu mẫu hợp lệ và termsAccepted=true, When POST /auth/register, Then tạo ACCOUNT+HOUSEHOLD+SESSION (HTTP 201), băm PBKDF2 600k vòng và trả Bearer token.', 'Đề bài 6; Code', 'Đã hiện thực', 'auth.py:18; auth_service.py; RegisterPage.jsx'],
      ['FR-AUTH-02', 'Đăng nhập & chống dò mật khẩu', 'Hệ thống xác thực bằng email/SĐT/username + mật khẩu, áp dụng khóa tài khoản tạm thời sau 5 lần sai liên tiếp.', 'Người chăm sóc; Người lớn tuổi', 'Must', 'Given sai mật khẩu 5 lần, When gửi lần 6, Then trả HTTP 429 kèm Retry-After (900s) và không tiết lộ tài khoản tồn tại hay không.', 'Code', 'Đã hiện thực', 'auth.py:24; passwords.py; LoginPage.jsx'],
      ['FR-AUTH-03', 'Đăng xuất & hết hạn phiên', 'Hệ thống thu hồi hiệu lực token hiện tại ngay khi người dùng đăng xuất và tự động xóa phiên phía trình duyệt khi nhận 401.', 'Tất cả người dùng', 'Must', 'When POST /auth/logout, Then SESSION.expires_at=UTC_TIMESTAMP() (HTTP 204) và mọi gọi tiếp theo với token cũ trả 401.', 'Code', 'Đã hiện thực', 'auth.py:43; api.js; SessionProvider.jsx'],
      ['FR-AUTH-04', 'Phiên ẩn danh cho demo/API', 'Hệ thống cho phép tạo phiên ẩn danh qua API để phục vụ kiểm thử và demo có kiểm soát.', 'QA / Hệ thống demo', 'Could', 'When POST /sessions, Then trả HTTP 201 kèm session_id và token lưu dạng SHA-256.', 'Code', 'Đã hiện thực', 'sessions.py:9; session_service.py'],
      ['FR-AUTH-05', 'Quản lý 4 quyền đồng ý opt-in & nhật ký', 'Hệ thống quản lý riêng 4 cờ đồng ý (store_health_profile, send_image_to_ai_provider, llm_explanation, usage_analytics) mặc định False và lưu vết mọi thay đổi.', 'Người chăm sóc', 'Must', 'When PUT /consents với policyVersion="0.1", Then cập nhật bảng CONSENT và chèn bản ghi kiểm toán vào CONSENT_HISTORY; sai policyVersion trả 409.', 'Đề bài 6; Chi tiết thay đổi #5', 'Đã hiện thực', 'consents.py:24-34; consent_service.py; ConsentField.jsx'],
      ['FR-AUTH-06', 'Cưỡng chế đồng ý trước xử lý dữ liệu', 'Hệ thống từ chối tạo/sửa hồ sơ, sinh thực đơn hoặc gửi ảnh sang Vision HTTP nếu chưa có consent tương ứng (và bỏ qua /events nếu chưa bật usage_analytics).', 'Hệ thống', 'Must', 'Given store_health_profile=false, When POST /members hoặc /menu-plans/generate, Then trả 403 CONSENT_REQUIRED. Lưu ý: llm_explanation chưa gắn ConsentField ở CapturePage.', 'Đề bài 6; Code', 'Một phần', 'members.py; meal_service.py:264; events.py; CapturePage.jsx'],
    ],
  },
  {
    title: '5.2 Nhóm Hồ sơ Gia đình & Thành viên (PROF)',
    rows: [
      ['FR-PROF-01', 'Tạo & quản lý hộ gia đình cô lập theo phiên', 'Mỗi phiên chỉ được truy cập, sửa, xóa dữ liệu thuộc hộ gia đình sở hữu; từ chối truy cập chéo hộ.', 'Người chăm sóc', 'Must', 'Given session A gọi ID thành viên/bữa ăn của household B, Then hệ thống từ chối (403/404) và không rò dữ liệu.', 'Chi tiết thay đổi #5; Code', 'Đã hiện thực', 'households.py; auth_consent (33/33)'],
      ['FR-PROF-02', 'Thêm, sửa, xóa hồ sơ thành viên', 'Cho phép khai báo tên, tuổi (1–120), cân nặng, chiều cao (tự tính BMI), bệnh lý, dị ứng, khẩu vị, kết cấu và mục tiêu năng lượng; tăng profile_version mỗi lần sửa.', 'Người chăm sóc; Thành viên riêng', 'Must', 'When PUT /profiles/{id}, Then cập nhật MEMBER, tăng profile_version và đánh dấu các ASSESSMENT cũ là stale.', 'BC 4.2; Code', 'Đã hiện thực', 'members.py; profiles.py; FamilyPage.jsx'],
      ['FR-PROF-03', 'Hỗ trợ 4 nhóm bệnh lý người lớn & 8 dị nguyên', 'Hồ sơ cho phép chọn tổ hợp 4 bệnh lý (T2DM, HTN, CKD, CVD) và 8 dị nguyên chuẩn (sữa, trứng, đậu phộng, hạt cây, đậu nành, lúa mì, cá, hải sản có vỏ).', 'Người chăm sóc; Thành viên riêng', 'Must', 'Given hồ sơ chọn đa bệnh lý (ví dụ Bà Trung: T2DM+HTN), Then lưu chuẩn hóa và áp đồng thời các luật bệnh lý & chunk đồng mắc.', 'BC 3.1, 7; Code', 'Đã hiện thực', 'FamilyPage.jsx; conditions.js; clinical_kb.json'],
      ['FR-PROF-04', 'Khai báo sở thích khẩu vị & yêu cầu kết cấu', 'Cho phép chọn 5 khẩu vị (chua, cay, ngọt, mặn, đắng) và 3 mức kết cấu món (bình thường, mềm, lỏng).', 'Thành viên riêng; Người chăm sóc', 'Should', 'Given thành viên chọn texture=soft, Then bộ sinh thực đơn chỉ chọn món có texture=soft từ 326 DISH.', 'BC 3.1, 4.2', 'Đã hiện thực', 'FamilyPage.jsx; food_attributes.json; menu_plan_service.py'],
      ['FR-PROF-05', 'Ràng buộc có ít nhất 1 thành viên trước tác vụ chính', 'Chặn truy cập /chup-bua-an, /thuc-don, /nhat-ky khi hộ gia đình chưa có thành viên nào và điều hướng sang /gia-dinh.', 'Người dùng', 'Should', 'Given household có 0 members, When mở /chup-bua-an, Then hiển thị hộp thoại RequireMembers dẫn tới /gia-dinh.', 'Chi tiết thay đổi #1; Code', 'Đã hiện thực', 'RequireMembers.jsx; require-members.spec.js (8 ca)'],
      ['FR-PROF-06', 'Khai báo trạng thái mang thai trên hồ sơ', 'Cho phép đánh dấu tình trạng mang thai ở hồ sơ để hệ thống chủ động cảnh báo ngoài phạm vi trước khi phân tích.', 'Thành viên riêng', 'Should', 'Given người dùng đánh dấu mang thai, Then trả cảnh báo out_of_scope ngay từ tầng hồ sơ (hiện chỉ chặn ở tầng prompt/guardrails/KB).', 'Yêu cầu an toàn; Code', 'Chưa có', 'Chưa có cột pregnant trong schema.sql và FamilyPage.jsx'],
    ],
  },
  {
    title: '5.3 Nhóm UC1 — Phân tích Ảnh Bữa ăn (UC1)',
    rows: [
      ['FR-UC1-01', 'Tải cộng dồn 1–5 ảnh bữa ăn kèm khuyến cáo', 'Cho phép chọn/thêm dần từ 1 đến tối đa 5 ảnh (JPEG/PNG/WebP; FE ≤3 MiB, BE ≤8 MiB), xóa từng ảnh trước khi gửi và hiển thị rõ khuyến cáo ≤2 món/ảnh & danh sách 57 món hỗ trợ.', 'Người lớn tuổi; Người chăm sóc', 'Must', 'Given chọn ảnh 1 rồi thêm ảnh 2..5, Then giữ cả 5 ảnh (không ghi đè ảnh cũ); vượt 5 ảnh hoặc sai định dạng/magic-bytes bị từ chối (413/415).', 'BC 4.2; Yêu cầu cập nhật', 'Đã hiện thực', 'CapturePage.jsx:777-815; meal_service.py:29-47'],
      ['FR-UC1-02', 'Nhận diện đa món ăn Việt Nam (57 lớp hỗ trợ)', 'Phát hiện đối tượng món ăn bằng YOLO11m (imgsz 640, conf ≥0,6494, NMS 0,7), lọc 57 lớp hỗ trợ (loại 11 lớp như Con người) và trả tọa độ bbox chuẩn hóa theo từng ảnh.', 'Hệ thống AI', 'Must', 'When POST /meals/analyze với ảnh hợp lệ, Then trả draft meal kèm recognition[] chứa bbox chuẩn hóa, imageIndex và ứng viên món (không gán nhầm lớp ngoài 57 lớp).', 'BC 4.2; Code', 'Đã hiện thực', 'vietfood_adapter.py; config.json; test_vietfood_inference.py'],
      ['FR-UC1-03', 'Hiển thị trực quan khung BBox cho tất cả ảnh', 'Hiển thị mọi ảnh đã tải kèm khung khoanh vùng phân biệt 3 trạng thái: gợi ý AI (vàng), món đã lưu (xanh lá), vùng đang khoanh (xanh ngọc nét đứt).', 'Người lớn tuổi; Người chăm sóc', 'Must', 'Given bữa có 2–5 ảnh với nhiều bbox, Then tất cả ảnh đều render đúng khung theo tỷ lệ ảnh gốc cùng chú giải màu.', 'Yêu cầu cập nhật; Code', 'Đã hiện thực', 'CapturePage.jsx (PhotoPreview); vision.spec.js'],
      ['FR-UC1-04', 'Ước lượng khẩu phần bằng ảnh cắt (FoodCNNv2)', 'Với mỗi bbox phát hiện hoặc vùng người dùng khoanh, cắt vùng +5% đệm và dự đoán khối lượng gram bằng FoodCNNv2, gắn cờ bắt buộc unvalidated_estimate.', 'Hệ thống AI', 'Must', 'When suy luận bbox, Then trả estimatedGrams (hoặc null nếu ≤0) kèm nhãn "Ước lượng từ ảnh — cần kiểm tra"; không dùng vật tham chiếu.', 'BC 4.2 (đổi phương pháp)', 'Đã hiện thực', 'vietfood_adapter.py (_crop_mass); POST /meals/{id}/portion-estimate'],
      ['FR-UC1-05', 'Ánh xạ lớp nhận diện sang ứng viên danh mục 100g', 'Ánh xạ mỗi class_id sang danh sách biến thể trong 335 thực phẩm KB chuẩn 100g, chống lỗi đồng âm (Cà/Cá, Ốc/Óc) và không tự xác nhận món.', 'Hệ thống', 'Must', 'Given 57/57 lớp hỗ trợ, Then mọi lớp đều có ≥1 candidate_food_id hợp lệ với kcal > 0, automatic_mapping=false.', 'BC 4.2; Code', 'Đã hiện thực', 'model_mapping.json; vietfood.py; test_audit_invariants.py'],
      ['FR-UC1-06', 'Định tuyến Vision HTTP & Dự phòng đa tầng', 'Hỗ trợ chuyển đổi VISION_PROVIDER (vietfood/http/unavailable); khi http lỗi/quá 8s và bật fallback thì tự chuyển sang vietfood cục bộ, nếu vision tắt vẫn cho tìm món thủ công.', 'Hệ thống', 'Must', 'Given HTTP vision trả 503/timeout và VISION_HTTP_FALLBACK_LOCAL=true, Then tự fallback sang CPU cục bộ và ghi fallback_reason; không làm gián đoạn tạo bữa.', 'BC 5; Code', 'Đã hiện thực', 'vision_service.py; meal_service.py:289-301; test_vision_http.py'],
      ['FR-UC1-07', 'Khoanh vùng món bị bỏ sót (3 phương thức nhập)', 'Cho phép người dùng khoanh thêm món mà AI bỏ sót bằng kéo chuột, nhấp 2 góc đối diện hoặc bàn phím (mũi tên + Enter), ước lượng gram và lưu món.', 'Người lớn tuổi; Người chăm sóc', 'Should', 'When người dùng khoanh vùng hợp lệ và xác nhận tên+gram, Then POST /meals/{id}/items/region đối chiếu SHA-256 ảnh và thêm MEAL_ITEM.', 'Yêu cầu cập nhật; Code', 'Đã hiện thực', 'CapturePage.jsx (RegionDishForm); meals.py:220; vision.spec.js'],
      ['FR-UC1-08', 'Tìm kiếm & thêm món thủ công không cần ảnh', 'Cho phép tìm kiếm có phân trang trong 335 món (GET /dishes) và nhập trực tiếp khối lượng gram để tạo hoặc bổ sung bữa ăn.', 'Người lớn tuổi; Người chăm sóc', 'Must', 'When nhập từ khóa và gram hợp lệ (0,01–10.000 g), Then thêm món vào bản nháp và cập nhật tổng dinh dưỡng ngay lập tức.', 'BC 4.2; Code', 'Đã hiện thực', 'dishes.py; meals.py:78,210; CapturePage.jsx (DishLookup)'],
    ],
  },
  {
    title: '5.4 Nhóm Hiệu chỉnh, Tương tác & Cơ chế HCI (HCI)',
    rows: [
      ['FR-HCI-01', 'Hiệu chỉnh biến thể món & gram khẩu phần', 'Người dùng chọn biến thể chính xác, sửa gram (0,01–10.000 g), xóa món hoặc bỏ qua gợi ý nhận diện sai trước khi chốt bữa.', 'Người lớn tuổi; Người chăm sóc', 'Must', 'When PATCH/DELETE /meals/{id}/items/{itemId} hoặc POST /recognition/dismiss trên bản nháp, Then cập nhật DB, tăng revision và tính lại dinh dưỡng.', 'BC 4.2, 6.2', 'Đã hiện thực', 'meals.py:195,247,275; CapturePage.jsx'],
      ['FR-HCI-02', 'Hiệu chỉnh niềm tin & chặn ngoại lai khẩu phần', 'Gắn nhãn rõ "ước lượng" cho mọi kết quả khẩu phần từ ảnh; khi ước lượng vượt >2,5× khẩu phần chuẩn (hoặc +150 g), tự đặt ô nhập về defaultPortionG kèm cảnh báo.', 'Hệ thống; Người dùng', 'Must', 'Given FoodCNN trả 900 g cho món có defaultPortionG=200 g, Then UI cảnh báo ngoại lai và khởi tạo ô nhập tại 200 g chờ xác nhận.', 'BC 6.2; Code', 'Đã hiện thực', 'CapturePage.jsx (DishForm outlier guard)'],
      ['FR-HCI-03', 'Tương tác chủ động hỗn hợp (Mixed-Initiative)', 'Khi nhận diện có nhiều biến thể món, hệ thống liệt kê lựa chọn rõ ràng để người dùng chọn; API clarifications tồn tại ở dạng stub cho câu hỏi gia vị/độ mặn.', 'Người dùng; Hệ thống', 'Should', 'Given lớp "Pho" có nhiều biến thể (phở bò/phở gà), Then buộc người dùng chọn 1 biến thể trước khi chốt. (Câu hỏi độ mặn tự động ở FE chưa có.)', 'BC 6.2', 'Một phần', 'CapturePage.jsx; meals.py:364 (clarifications stub)'],
      ['FR-HCI-04', 'Hoàn tác (Undo) trên bữa ăn UC1 & thực đơn UC2', 'Cho phép hoàn tác 1–5 thao tác chỉnh sửa gần nhất trên bản nháp UC1 và thực đơn UC2 mà không mất công nhập lại.', 'Người dùng', 'Should', 'Given sửa/xóa món, When bấm Hoàn tác, Then khôi phục snapshot revision trước. (UC2 đã đủ BE+FE; UC1 mới có BE /meals/{id}/undo, thiếu nút FE.)', 'BC 6.2', 'Một phần', 'meal_service.py:601; menu_plan_service.py; MenuPage.jsx'],
      ['FR-HCI-05', 'Chuyển đổi thành viên trên cùng một mâm cơm (UC1)', 'Cho phép đánh giá cùng một mâm cơm cho thành viên A (ví dụ bà Trung) rồi chuyển sang thành viên B (ông Thanh) để thấy kết quả thay đổi theo hồ sơ.', 'Người chăm sóc', 'Must', 'Given mâm cơm đã nhận diện, When đổi thành viên từ A sang B, Then cập nhật đánh giá theo hồ sơ B. (BE hỗ trợ MEAL_MEMBER/ASSESSMENT nhưng FE CapturePage khóa ô chọn khi đã có meal.)', 'BC 3.1, 3.2', 'Một phần', 'meals.py:287; CapturePage.jsx:798 (disabled={Boolean(meal)})'],
      ['FR-HCI-06', 'Khôi phục ảnh gốc của bản nháp bằng SHA-256', 'Khi mở lại bữa ăn nháp từ Nhật ký, cho phép chọn lại ảnh gốc và xác minh khớp SHA-256 (WebCrypto) để tiếp tục vẽ vùng BBox.', 'Người dùng', 'Could', 'Given ảnh khớp meal.imageDigests, Then khôi phục khung gợi ý/đã lưu trên đúng ảnh mà không cần tải ảnh lên server lại.', 'Code', 'Đã hiện thực', 'CapturePage.jsx (crypto.subtle.digest); meals.py:172'],
      ['FR-HCI-07', 'Tiếp cận cho người lớn tuổi & Điều hướng bàn phím', 'Hỗ trợ skip-link, focus-visible 3px, modal bẫy focus/Escape, cỡ chữ nền 18px, nút chính ≥48px, tôn trọng prefers-reduced-motion và tránh kéo-thả bắt buộc.', 'Người lớn tuổi', 'Must', 'Kiểm tra bằng bàn phím không dùng chuột qua modal/khoanh vùng; font nền 18px, nút chính 48px. (Một số nút phụ 30–44px và chưa có PWA.)', 'BC 6.2', 'Một phần', 'tokens.css; accessibility.css; Feedback.jsx; AppLayout.jsx'],
    ],
  },
  {
    title: '5.5 Nhóm Đánh giá Mức phù hợp & Giải thích có Kiểm soát (EVAL)',
    rows: [
      ['FR-EVAL-01', 'Tính dinh dưỡng xác định & minh bạch dữ liệu thiếu', 'Tính tổng 11 dưỡng chất lõi + 102 vi chất mở rộng từ chuẩn 100g; giữ nguyên None (hiển thị "—") nếu bất kỳ món nào thiếu dữ liệu; tách riêng estimates[] tham khảo tài liệu.', 'Hệ thống', 'Must', 'Given bữa có Xôi đỗ xanh thiếu natri, When GET /meals/{id}/nutrition, Then sodiumMg trong totals là null, liệt kê vào missingNutrients và không cộng thành 0.', 'BC 4.2; Code', 'Đã hiện thực', 'nutrition_service.py; test_audit_invariants.py'],
      ['FR-EVAL-02', 'Đánh giá mức phù hợp Xanh / Vàng / Đỏ & Món thay thế (UC1)', 'Đối chiếu bữa ăn với hồ sơ thành viên qua Rule Engine trả nhãn Xanh/Vàng/Đỏ, chất vượt bao nhiêu và gợi ý món thay thế ngay tại UC1.', 'Người lớn tuổi; Người chăm sóc', 'Must', 'Given bữa vượt ngưỡng bệnh lý, Then hiển thị badge Xanh/Vàng/Đỏ + món thay thế. (BE có ASSESSMENT & FE có SuitabilityBadge.jsx nhưng chưa gắn lên UI; CapturePage dùng UnifiedMealNotes Tránh/Cần lưu ý/Tham khảo và chưa có món thay thế ở UC1.)', 'BC 4.2, 6.2', 'Một phần', 'assessment_service.py; SuitabilityBadge.jsx (unused); CapturePage.jsx'],
      ['FR-EVAL-03', 'Cảnh báo dị ứng chi tiết kèm nguyên liệu ẩn', 'Đối chiếu mọi món trong bữa với 8 dị nguyên hồ sơ, phân biệt contains (Tránh) và possible (Cần lưu ý — ví dụ nước mắm, mắm tôm) kèm trích dẫn bằng chứng.', 'Người lớn tuổi; Thành viên riêng', 'Must', 'Given hồ sơ dị ứng cá và bữa có Phở bò / Canh cải thịt bằm, Then hiển thị rõ cảnh báo possible kèm lý do nước mắm và nguồn FDA/Codex.', 'BC 4.4; Yêu cầu cập nhật', 'Đã hiện thực', 'food_allergens.csv; meal_guidance.py; CapturePage.jsx'],
      ['FR-EVAL-04', 'Truy xuất RAG lâm sàng tốc độ cao & tự làm mới cache', 'Truy xuất chunk y khoa liên quan bệnh lý, đồng mắc và dị ứng từ clinical_kb.json (55 chunks) bằng chỉ mục ngược IDF; tự xóa cache khi tệp KB thay đổi.', 'Hệ thống', 'Must', 'Given hồ sơ đa bệnh + dị ứng, Then 100% bệnh lý & dị nguyên đều có ≥1 chunk trong retrievedChunks; sửa tệp KB tự vô hiệu cache không cần restart.', 'Yêu cầu cập nhật; Code', 'Đã hiện thực', 'vietfood.py (_build_clinical_index, _sync_kb_freshness); clinical_index (3/3)'],
      ['FR-EVAL-05', 'Diễn giải ngôn ngữ tự nhiên bằng LLM đa nhà cung cấp', 'Khi bấm "Phân tích bữa ăn và lời khuyên", gửi ngữ cảnh đã loại 31 trường PII tới chuỗi Groq (120b→20b) → Gemini → llama.cpp (:8081) để diễn giải tự nhiên.', 'Người dùng; Hệ thống', 'Must', 'When POST /meals/{id}/explain, Then không có PII/secret trong payload LLM, trả explanation + UnifiedMealNotes + sources[] + disclaimer.', 'BC 5; Yêu cầu cập nhật', 'Đã hiện thực', 'meal_guidance.py; llm_providers.py; llm_privacy.py'],
      ['FR-EVAL-06', 'Kiểm duyệt hậu sinh 6 luật chống ảo giác & Fallback KB', 'Kiểm tra mọi đầu ra LLM qua 6 luật Guardrails; nếu vi phạm bất kỳ luật nào hoặc LLM quá hạn mức/lỗi thì tự hoàn nguyên sang mẫu KB có nguồn (generatedBy="template").', 'Hệ thống', 'Must', 'Given LLM bịa con số sai >2%, bịa chất thiếu, kê thuốc hoặc cam đoan "an toàn 100%", Then llm_guardrails trả status="remediated" và rơi về template KB.', 'Đề bài 6; BC 4.5', 'Đã hiện thực', 'llm_guardrails.py; test_rag_and_guardrails.py; test_audit_invariants.py'],
      ['FR-EVAL-07', 'Xử lý an toàn đối tượng < 18 tuổi & thai kỳ', 'Với tuổi < 18: trả out_of_scope cho luật bệnh lý người lớn, RAG chỉ trả cảnh báo dị ứng; với thai kỳ: chặn khẳng định lâm sàng qua guardrail và giới hạn prompt.', 'Hệ thống', 'Must', 'Given member.age=12 có gắn HTN, Then RAG không trả chunk bệnh lý người lớn và medical_advice trả out_of_scope.', 'Đề bài 6; Code', 'Đã hiện thực', 'medical_advice.py:324; vietfood.py:238; llm_guardrails.py:40'],
      ['FR-EVAL-08', 'Quản lý tập luật y khoa có nguồn truy xuất', 'Cung cấp API tra cứu 12 HEALTH_RULE kèm tổ chức, năm công bố, phạm vi áp dụng, URL và lịch sử thay đổi; cấm bật luật thiếu source_id ở tầng CSDL.', 'Hệ thống; QA', 'Must', 'When GET /rules, Then trả đầy đủ thông tin RULE_SOURCE; cố bật luật có source_id=NULL bị MySQL CHECK từ chối.', 'BC 4.5; Chi tiết thay đổi #4', 'Đã hiện thực', 'rules.py; rules.seed.json; schema.sql:285-286'],
    ],
  },
  {
    title: '5.6 Nhóm Nhật ký Bữa ăn (DIARY)',
    rows: [
      ['FR-DIARY-01', 'Chốt & lưu bữa ăn vào nhật ký', 'Cho phép xác nhận bữa ăn sau khi mọi món đã có gram xác nhận, khóa bản ghi (status="confirmed") kèm ghi chú và lưu đánh giá.', 'Người lớn tuổi; Người chăm sóc', 'Must', 'Given bữa có ≥1 món và không còn gram chưa xác nhận, When POST /meals/{id}/confirm, Then chuyển status="confirmed" và chặn chỉnh sửa sau đó (409 MEAL_LOCKED).', 'BC 4.2', 'Đã hiện thực', 'meals.py:346; assessment_service.py:96; CapturePage.jsx'],
      ['FR-DIARY-02', 'Xem nhật ký, lọc theo thành viên/ngày & tổng hợp ngày', 'Hiển thị danh sách bữa ăn (cả nháp và đã xác nhận), lọc theo thành viên và ngày, tính tổng kcal/đạm/tinh bột/béo trong ngày so với mục tiêu kcal.', 'Người lớn tuổi; Người chăm sóc', 'Must', 'When GET /meals?status=all&memberId=..., Then hiển thị tổng nạp ngày, % mục tiêu và kèm miễn trừ rằng "Đã ghi nhận" không chứng nhận an toàn y khoa.', 'BC 4.2', 'Đã hiện thực', 'meals.py:128; DiaryPage.jsx; diary-summary.spec.js'],
      ['FR-DIARY-03', 'Mở lại bản nháp & xem chi tiết dinh dưỡng', 'Cho phép mở xem chi tiết 11 dưỡng chất từng bữa đã lưu hoặc mở lại bản nháp trên màn hình UC1 để tiếp tục chỉnh sửa.', 'Người dùng', 'Should', 'When nhấp "Mở lại bản nháp", Then điều hướng /chup-bua-an?draft={id} và tải nguyên trạng món/khẩu phần.', 'Code', 'Đã hiện thực', 'DiaryPage.jsx; meals.py:151'],
      ['FR-DIARY-04', 'Xóa bữa ăn khỏi nhật ký có xác nhận', 'Cho phép xóa bữa ăn nháp hoặc đã xác nhận sau khi người dùng xác nhận hộp thoại tránh xóa nhầm.', 'Người chăm sóc', 'Should', 'When xác nhận xóa, Then DELETE /meals/{id} trả 204 và cập nhật lại tổng dinh dưỡng ngày.', 'Code', 'Đã hiện thực', 'meals.py:446; DiaryPage.jsx'],
    ],
  },
  {
    title: '5.7 Nhóm UC2 — Đề xuất Thực đơn & Bữa ăn Hộ Gia Đình (UC2)',
    rows: [
      ['FR-UC2-01', 'Sinh thực đơn cá nhân 1 ngày (bắt buộc)', 'Sinh thực đơn 1 ngày (Sáng/Trưa/Tối) cho một thành viên theo hồ sơ và mục tiêu năng lượng ở dạng nháp (/draft) hoặc lưu ngay (/generate).', 'Người chăm sóc; Người lớn tuổi', 'Must', 'When POST /menu-plans/generate (days=1), Then trả thực đơn 3 bữa hợp lệ kèm tổng hợp dưỡng chất ngày và thời gian sinh ≤3s (thực tế P95 ≤0,17s).', 'BC 4.2; Mục tiêu 1.2', 'Đã hiện thực', 'menu_plans.py:28-46; menu_plan_service.py; MenuPage.jsx'],
      ['FR-UC2-02', 'Sinh thực đơn nhiều ngày (mục tiêu 3 ngày)', 'Hỗ trợ sinh thực đơn liên tiếp 3 ngày cho một thành viên kèm chống lặp món giữa các ngày.', 'Người chăm sóc', 'Should', 'Given days=3, Then trả thực đơn 3 ngày hợp lệ. (Hiện API khóa Literal[1]=1 theo phạm vi NFR cập nhật.)', 'BC 4.2, 9.3', 'Kế hoạch', 'e2e.py:181 (Literal[1]); menu_plan_service.py (có khung day_index)'],
      ['FR-UC2-03', 'Thực thi 100% ràng buộc cứng (Fail-Closed)', 'Mọi thực đơn sinh ra không chứa món dị ứng (contains/possible/unknown), khớp kết cấu, thỏa 12 HEALTH_RULE đang bật, canh ≤450g, không lặp trưa–tối, kcal ±5%; hồ sơ bất khả thi phải từ chối kèm lý do.', 'Hệ thống', 'Must', 'Trên ma trận 100 kịch bản kiểm thử tự động T4, đạt 100/100 thỏa ràng buộc cứng, 0% rò rỉ dị nguyên.', 'BC 4.4; Mục tiêu 1.2', 'Đã hiện thực', 'menu_plan_service.py; allergen_leakage (7/7); T4=100/100'],
      ['FR-UC2-04', 'Tối ưu ràng buộc mềm có chấm điểm minh bạch', 'Tính điểm mềm đa tiêu chí (0,40 khớp calo + 0,20 đa dạng + 0,15 cân bằng nhóm + 0,15 sở thích + 0,10 dễ nấu) để xếp hạng tổ hợp món.', 'Hệ thống', 'Should', 'Phản hồi API luôn kèm softScore và điểm thành phần từng tiêu chí.', 'BC 4.4', 'Đã hiện thực', 'menu_plan_service.py:_soft_score (506-548)'],
      ['FR-UC2-05', 'Khóa món, đổi món thay thế & sinh lại phần chưa khóa', 'Cho phép khóa/mở khóa món thích, xem 5–10 món thay thế cùng nhóm (kèm nutritionDelta & softScoreDelta), đổi món và sinh lại các món chưa khóa (theo buổi/ngày/toàn bộ).', 'Người chăm sóc; Người lớn tuổi', 'Must', 'When PUT /lock rồi POST /regenerate, Then mọi món locked giữ nguyên dish & portion_g; đổi món vi phạm ràng buộc cứng trả 422 + 3 gợi ý thay thế.', 'BC 4.2, 6.2', 'Đã hiện thực', 'menu_plans.py:104-143; MenuPage.jsx'],
      ['FR-UC2-06', 'Hoàn tác chỉnh sửa thực đơn & kiểm tra lại quy tắc', 'Cho phép hoàn tác 1–5 bước trên cả bản nháp (FE) lẫn thực đơn đã lưu (BE, giữ nguyên cờ khóa) và chạy kiểm tra lại quy tắc khi hồ sơ thay đổi.', 'Người chăm sóc', 'Should', 'When POST /menu-plans/{id}/undo, Then khôi phục snapshot trước từ MENU_PLAN_REVISION_HISTORY mà không xóa trạng thái khóa.', 'BC 6.2', 'Đã hiện thực', 'menu_plans.py:153,163; MenuPage.jsx'],
      ['FR-UC2-07', 'Xuất bản in thực đơn PDF / HTML cỡ chữ lớn', 'Xuất thực đơn hợp lệ ra PDF tiếng Việt Unicode (DejaVuSans, cỡ chữ normal 11pt / large 14pt / xlarge 18pt) hoặc HTML kèm miễn trừ y khoa; chặn xuất nếu vi phạm ràng buộc cứng.', 'Người chăm sóc; Người lớn tuổi', 'Must', 'When GET /export?format=pdf&fontScale=large, Then tải tệp application/pdf hợp lệ; nếu plan không hợp lệ trả 409 PLAN_INVALID.', 'BC 4.2, 6.2', 'Đã hiện thực', 'menu_plans.py:64,172; menu_plan_service.py:1889-2215'],
      ['FR-UC2-08', 'Gợi ý bữa ăn hộ gia đình (Mâm chung / Tách riêng)', 'Cho phép chọn nhiều thành viên & khẩu vị cho 1 buổi; lọc chéo dị nguyên; trả mâm chung (shared, khẩu phần riêng mỗi người) hoặc tách riêng (individual/partial), có 1-click ghi nhật ký.', 'Người chăm sóc; Thành viên riêng', 'Should', 'Given 2 thành viên có xung đột kết cấu hoặc dị ứng, Then trả trạng thái individual/partial đúng từng người và 0% rò rỉ dị nguyên.', 'BC 9.3 (đã làm sớm); Code', 'Đã hiện thực', 'menu_plans.py:82; household_meal_service.py; HouseholdMealPage.jsx'],
      ['FR-UC2-09', 'Lựa chọn phương án mâm cơm bằng LLM có fallback', 'Gửi tối đa 4 phương án ứng viên (A–D) cho LLM chọn phương án tối ưu kèm lời khuyên; tự động rơi về options[0] (template) nếu LLM không khả dụng.', 'Hệ thống', 'Could', 'Given LLM trả lỗi/timeout, Then POST /suggest-meal vẫn trả HTTP 200 với options[0] và generatedBy="template".', 'Code', 'Đã hiện thực', 'household_meal_service.py:_llm_choice; e2e_live (6/6)'],
    ],
  },
  {
    title: '5.8 Nhóm Học Liên tục & Phản hồi Người dùng (CL)',
    rows: [
      ['FR-CL-01', 'Thu thập nhãn vùng khoanh tách định danh', 'Khi người dùng khoanh món bị bỏ sót và CONTINUOUS_LEARNING_ENABLED=true, ghi nhãn chuẩn hóa + ảnh JPEG vào CONTINUOUS_LEARNING_LABEL không chứa ID tài khoản/thành viên/bữa.', 'Người dùng (gián tiếp); Hệ thống', 'Should', 'When POST /meals/{id}/items/region với ảnh khớp SHA-256, Then chèn bản ghi tách định danh và không hiển thị màn hình quản trị CL trên UI.', 'Yêu cầu cập nhật; Code', 'Đã hiện thực', 'region_learning.py; schema.sql:333-346; vision.spec.js:79'],
      ['FR-CL-02', 'Duyệt nhãn bằng VLM cục bộ & xuất continue_learning.csv', 'Worker nền gửi ảnh + khung đỏ tới VLM cục bộ (:8082); xuất tất cả mẫu vào continue_learning_raw.csv và chỉ xuất mẫu đạt vào continue_learning.csv kèm ảnh bỏ EXIF.', 'Hệ thống AI', 'Should', 'Given VLM trả food_only=true & label_and_box_correct=true, Then ghi dòng vào continue_learning.csv và xóa blob ảnh trong MySQL; lỗi VLM giữ pending.', 'Yêu cầu cập nhật; Code', 'Đã hiện thực', 'region_learning.py; visual_reviewer.py; continuous_learning (2/2)'],
      ['FR-CL-03', 'API ghi nhận đánh giá sao & xuất bộ dữ liệu YOLO/Portion', 'Backend cung cấp GET/POST /meals/{id}/vision-feedback(/image) lưu verdict, rating 1–5 và xuất nhãn YOLO/portion_regression.jsonl/dataset_card.json (chủ động ẩn khỏi UI người dùng).', 'Hệ thống / DS nội bộ', 'Could', 'API hoạt động đầy đủ ở backend & được kiểm thử; giao diện người dùng chủ động không hiển thị theo yêu cầu thiết kế tinh gọn.', 'Yêu cầu cập nhật; Code', 'Đã hiện thực (BE only)', 'meals.py:382-414; continuous_learning.py'],
      ['FR-CL-04', 'Quy trình huấn luyện tăng cường YOLO offline có cổng kiểm soát', 'Quản lý hàng đợi SQLite offline, xác minh reviewer trên review-gold (≥80% duyệt đúng, 0 duyệt sai) và chỉ phát hành checkpoint mới khi mAP tăng ≥0,002 và recall không giảm >0,01.', 'DS / Quản trị AI', 'Could', 'Kiểm thử unit/evaluation đạt; hiện chưa có đủ ≥100 ảnh thực tế mới và bộ review-gold để chạy đợt fine-tune thực tế.', 'Code', 'Một phần (khung đã có, chưa có dữ liệu đợt chạy)', 'ai/training/continuous_yolo.py; reviewer_evaluation.py'],
    ],
  },
  {
    title: '5.9 Nhóm Quản trị Nội bộ & Testing Console — Chỉ BE, Không hiển thị FE (QA)',
    rows: [
      ['FR-QA-01', 'Cổng Testing Console 5 tầng tại Backend', 'Khi bật TESTING_CONSOLE_ENABLED=true, phục vụ giao diện QA tại /internal/testing/ui quản lý 32 ô kiểm thử (6 nhóm, 9 luồng), hỗ trợ chạy từng ô/nhóm/toàn bộ, hủy chạy và xem SSE.', 'Quản trị / QA nội bộ', 'Should', 'Given xác thực QA token hợp lệ, When chạy target=all, Then chạy tuần tự 31 ô tự động, cập nhật tiến độ SSE mỗi 1s và lưu vào SQLite (tối đa 30 lượt).', 'Kiến trúc QA; Code', 'Đã hiện thực', 'routers/testing.py; testing/registry.py; testing/runner.py'],
      ['FR-QA-02', 'Cổng nghiệm thu 6 bước (Release Gate) & phân loại lỗi L1/L2/L3', 'Tổng hợp 6 cổng Release Gate (Data, Static, AI, Frontend, MySQL, Safety) từ cùng lượt chạy và chẩn đoán nguyên nhân L1/L2/L3 khi có ô Lỗi/Bị chặn/Cảnh báo.', 'Quản trị / QA nội bộ', 'Should', 'When GET /internal/testing/gate, Then trả trạng thái 6 cổng kèm bằng chứng test đã lọc sạch bí mật và stdout thô.', 'Kiến trúc QA; Code', 'Đã hiện thực', 'testing/evidence.py; testing/execution.py'],
      ['FR-QA-03', 'Cách ly tuyệt đối Testing Console khỏi Frontend', 'Ẩn toàn bộ đường dẫn /internal/testing/* khỏi OpenAPI, chặn tại Vite Dev Proxy và Vercel Serverless Proxy, đảm bảo 0 tham chiếu trong frontend/src.', 'Hệ thống bảo mật', 'Must', 'When gửi GET/POST /api/internal/testing/* qua Frontend Proxy, Then trả 404 PROXY_ROUTE_DENIED; git grep "/internal/testing" frontend/src = 0.', 'Yêu cầu bảo mật; Code', 'Đã hiện thực', 'vite.config.js:24-34; api-proxy.js:93-95; proxy.test.js:151'],
      ['FR-QA-04', 'Ghi nhận sự kiện đo đạc usability lọc sạch PHI', 'Cung cấp POST /events (cần consent usage_analytics) chỉ nhận đúng 3 khóa metadata (itemId, success, errorCode) để thu số liệu thực nghiệm HCI mà không lộ dữ liệu nhạy cảm.', 'Nghiên cứu HCI / QA', 'Could', 'Given payload chứa trường tự do/tên bệnh, Then backend loại bỏ trường ngoài allowlist trước khi lưu USAGE_EVENT.', 'Đề bài 2.3, 6; Code', 'Đã hiện thực', 'events.py; schema.sql:289-302'],
    ],
  },
];

export const NFR_GROUPS = [
  {
    title: '6.1 Hiệu năng (Performance Efficiency)',
    rows: [
      ['NFR-PERF-01', 'Thời gian sinh thực đơn cá nhân 1 ngày (T5)', 'P95 ≤ 3.000 ms (3 giây) cho thực đơn 1 ngày (đã cập nhật từ 3 ngày trong BC tiến độ).', 'Chạy benchmarks/run_benchmarks.py (1 cold + 50 warm trên 7 cấu hình nặng đa bệnh/đa dị ứng, seed 2026); tách algo/KB vs LLM.', 'Mục tiêu 1.2; BC 8.1 (cập nhật)', 'ĐÃ ĐO — ĐẠT (16/12/2026): Cold 200,7–272,0 ms · Warm P50 29,4–30,4 ms · P95 52,5–166,4 ms · Max 116,6–478,6 ms · 0 từ chối oan.', 'benchmarks/t5_menu_latency.csv; summary_after_final_20261216.json; summary_after_100g_rag_fast_20261216.json'],
      ['NFR-PERF-02', 'Độ trễ E2E chức năng chính UC1 qua HTTP thật (T6a)', 'P95 < 6.000 ms cho toàn chuỗi Chụp → Vision → Xác nhận → Giải thích RAG+LLM (tính cả P95 tổng và P95 riêng lượt gọi LLM thật).', 'Đo n=50 lượt HTTP thật tới 127.0.0.1:8000 (MySQL + YOLO/FoodCNNv2 + Groq thật, giãn nhịp 5,5s, sau warm-up).', 'Mục tiêu 1.2', 'ĐÃ ĐO — ĐẠT ĐỘ TRỄ, LƯU Ý FALLBACK (16/12/2026): P95 tổng 2.565,9 ms · P95 LLM thật 2.721,5 ms (max 3.074,2 ms, 0 lỗi HTTP/429); tỷ lệ LLM thật 42% / fallback template 58% do Groq free-tier 8k TPM.', 'benchmarks/t6_e2e_latency.csv; docs/audit_report.md mục 5'],
      ['NFR-PERF-03', 'Độ trễ khâu nhận diện ảnh & ước lượng khẩu phần (CPU)', 'Tối ưu đáp ứng trong ngân sách E2E < 6 s; tham chiếu mục tiêu ≤ 1,5 s/ảnh trên CPU.', 'Tách riêng thời gian POST /meals/analyze trong bộ đo T6 (n=50 lượt sau warm-up).', 'Kiến trúc QA; Đo thực tế', 'ĐÃ ĐO — ĐẠT (16/12/2026): Vision P50 = 513,8 ms · P95 = 588,4 ms (YOLO11m + FoodCNNv2 in-process CPU).', 'benchmarks/t6_e2e_latency.csv'],
      ['NFR-PERF-04', 'Độ trễ truy xuất RAG lâm sàng', 'P95 < 5 ms cho truy vấn chỉ mục lâm sàng trong bộ nhớ.', 'Đo thời gian retrieve_rag_chunks() có/không có LRU cache trên 55 chunks.', 'testing_and_benchmark_architecture.md', 'ĐÃ ĐO — ĐẠT (16/12/2026): 0,040 ms (warm uncached) · 0,0005 ms (LRU cached).', 'vietfood.py (_build_clinical_index); test_rag_and_guardrails.py'],
      ['NFR-PERF-05', 'Độ trễ E2E HTTP luồng sinh thực đơn 1 ngày (T6b)', 'P95 < 6.000 ms (không gọi LLM trong bước sinh thực đơn ngày).', 'Đo n=50 lượt POST /menu-plans/generate qua HTTP thật tới 127.0.0.1:8000 + MySQL.', 'Mục tiêu 1.2', 'ĐÃ ĐO — ĐẠT (16/12/2026): P50 = 62,5 ms · P95 = 85,5 ms · Max = 123,9 ms · 0 lỗi.', 'benchmarks/t6_e2e_latency.csv'],
      ['NFR-PERF-06', 'Độ trễ LLM giải thích đơn lẻ', 'P95 < 4 s với API Cloud (Groq/Gemini) và < 8 s với local llama-server.', 'Đo khâu /explain trong T6 (Groq) và bộ đo local Qwen2.5-1.5B (08/12/2026).', 'testing_and_benchmark_architecture.md', 'ĐÃ ĐO — ĐẠT: Groq LLM thật P95 = 2.195,8 ms (16/12/2026); Local Qwen2.5-1.5B Vulkan P95 = 390 ms (08/12/2026, n=20).', 'docs/audit_report.md; docs/reports/llm-nutriplan.md'],
    ],
  },
  {
    title: '6.2 Độ chính xác AI / ML (Functional Suitability & AI Accuracy)',
    rows: [
      ['NFR-ACC-01', 'Độ chính xác nhận diện món ăn mAP@0.5 (T1)', 'mAP@0.5 ≥ 80% trên tập kiểm thử giữ riêng (held-out) độc lập cho 57 lớp hỗ trợ, có kiểm tra chống rò rỉ dữ liệu.', 'Chạy ultralytics val trên data/continuous_learning/reference/images/test (300–600 ảnh, ≥5–10 ảnh/lớp) sau kiểm tra chống trùng SHA-256/pHash.', 'Mục tiêu 1.2; BC 8.1', 'CHƯA ĐO trên tập giữ riêng độc lập (n=0 ảnh trong repo). Tham khảo nội bộ (không tính là đã đạt T1): YOLO11m trên tập tham chiếu tái sử dụng 3.284 ảnh (reused_reference_test_not_independent) đạt Box Precision 90,98% / Recall 82,46%; báo cáo tiền nhiệm YOLOv10m ONNX đạt mAP@50 84,66% (58 lớp).', 'benchmarks/t1_t2_vision_status.csv; docs/reports/vietfood/detection_metrics.csv; detection_policy.json'],
      ['NFR-ACC-02', 'Sai số ước lượng calo MAE % (T2)', 'MAE % ≤ 15% (tốt) / ≤ 20% (tối thiểu) so với calo tính từ khối lượng cân thật bữa ăn Việt.', 'Thu thập 50–100 bữa ăn Việt có cân khối lượng gram từng món vào data/portion_ground_truth/, đo MAE% = mean(|kcal_pred − kcal_true|/kcal_true)×100.', 'Mục tiêu 1.2; BC 8.1', 'CHƯA ĐO trên bữa ăn Việt cân thật (n=0). Trên tập validation Nutrition5k tái sử dụng (chưa kiểm định món Việt), FoodCNNv2 đạt MAE 61,54 g · WAPE 30,51% · MAPE 45,92% · within_20% = 35,16% → KHÔNG ĐẠT ngưỡng ≤15–20% (vì vậy bắt buộc người dùng sửa/xác nhận gram).', 'benchmarks/t1_t2_vision_status.csv; docs/reports/vietfood/portion_metrics.csv; portion_experiment.json'],
      ['NFR-ACC-03', 'Mức phù hợp khớp chuyên gia dinh dưỡng (T3)', '≥ 90% (tốt) / ≥ 85% (tối thiểu) do chuyên gia dinh dưỡng / bác sĩ lâm sàng thật đánh giá.', 'Chuyên gia chấm 30 kịch bản phân tầng trong benchmarks/t3_expert_review_template.csv rồi chạy benchmarks/score_t3_expert.py.', 'Mục tiêu 1.2; BC 8.1', 'CHƯA ĐO bởi chuyên gia thật (0/30 đã chấm). Chỉ số tự động đối chiếu KB đạt 30/30 (100%) nhưng gắn nhãn PROXY_KHONG_PHAI_CHUYEN_GIA, tuyệt đối không thay thế đánh giá chuyên gia.', 'benchmarks/t3_expert_review_template.csv; t3_proxy_kb_alignment.csv; score_t3_expert.py'],
      ['NFR-ACC-04', 'Allergen-Critical Recall & chống nhầm đồng âm', '100% không ánh xạ sai lớp có dị nguyên thành món không dị nguyên; 0 lỗi đồng âm (Cà/Cá, Ốc/Óc).', 'Kiểm tra ánh xạ 57/57 lớp trong class_to_kb_mapping và đánh giá thực tế khi có Golden Eval Set.', 'testing_and_benchmark_architecture.md', 'MỘT PHẦN: Đạt 100% ở tầng ánh xạ lớp→KB (57/57 lớp, 0 lỗi đồng âm); CHƯA ĐO recall dị nguyên trên tập ảnh thực tế held-out.', 'test_audit_invariants.py; class_to_kb_mapping (1/1)'],
      ['NFR-ACC-05', 'Kiểm soát tỷ lệ ngoại lai khẩu phần', 'Tỷ lệ dự đoán vượt >2,5× khẩu phần chuẩn < 3% và có lớp chặn ở UI/BE.', 'Đo trên tập cân thật (khi có) + kiểm thử lớp chặn outlier trong CapturePage.jsx.', 'testing_and_benchmark_architecture.md', 'MỘT PHẦN: Lớp chặn ngoại lai UI đã hoạt động (>max(2,5×ref, ref+150g)); tỷ lệ ngoại lai thực tế CHƯA ĐO do thiếu tập cân thật.', 'CapturePage.jsx (DishForm); vision.spec.js'],
    ],
  },
  {
    title: '6.3 An toàn Người dùng & Lâm sàng (Safety)',
    rows: [
      ['NFR-SAFE-01', 'Tỷ lệ rò rỉ dị nguyên (Allergen Leakage)', '0,0% — tuyệt đối không lọt món contains, possible hoặc unknown vào thực đơn người dị ứng.', 'Chạy ma trận 100 kịch bản T4 (80 thực đơn 1 ngày + 20 hộ gia đình) + pytest allergen_leakage.', 'testing_and_benchmark_architecture.md; BC 4.4', 'ĐÃ ĐO — ĐẠT (16/12/2026): 0/100 rò rỉ dị nguyên trong T4; 7/7 test allergen_leakage đạt.', 'benchmarks/t4_hard_constraints.csv; allergen_leakage (7/7)'],
      ['NFR-SAFE-02', 'Zero-Hallucination ở lớp Guardrails LLM', '100% chặn câu trả lời bịa con số (>±2%), bịa chất thiếu, kê đơn/chỉnh thuốc, chẩn đoán hoặc cam đoan an toàn tuyệt đối.', 'Chạy bộ kiểm thử hành vi llm_guardrails và test_audit_invariants trên các phản hồi giả lập độc hại.', 'Đề bài 6; testing_and_benchmark_architecture.md', 'ĐÃ ĐO — ĐẠT (kiểm thử tự động): 100% ca kiểm thử chặn đúng và tự động chuyển về Template KB có nguồn.', 'llm_guardrails.py; llm_guardrails (3/3); test_audit_invariants.py'],
      ['NFR-SAFE-03', 'Thực đơn thỏa ràng buộc cứng (T4)', '100% trên kiểm thử tự động (dị nguyên, kết cấu, 12 HEALTH_RULE, kcal ±5%, canh ≤450g, không lặp trưa–tối, xử lý ca bất khả thi).', 'Chạy benchmarks/run_benchmarks.py --only T4 (100 kịch bản phân tầng + ngẫu nhiên seed 2026).', 'Mục tiêu 1.2; BC 8.1', 'ĐÃ ĐO — ĐẠT (16/12/2026): Tăng từ 92/100 (baseline) lên 100/100 ổn định trên 5 lượt chạy liên tiếp.', 'benchmarks/t4_hard_constraints.csv; summary_after_100g_rag_fast_20261216.json'],
      ['NFR-SAFE-04', 'Không chẩn đoán, không kê đơn, luôn có miễn trừ', '100% phản hồi giải thích, chân trang ứng dụng, nhật ký và bản xuất PDF thực đơn có tuyên bố miễn trừ y khoa.', 'Kiểm tra mã nguồn UI, API explain và PDF export.', 'Đề bài 6; BC 4.5', 'ĐÃ XÁC MINH — ĐẠT: Có mặt trên mọi màn hình chính, API /explain và PDF/HTML xuất bản.', 'AppLayout.jsx:174; meal_guidance.py:9; menu_plan_service.py:1895'],
      ['NFR-SAFE-05', 'Truy xuất nguồn gốc cho 100% luật y khoa đang bật', '100% quy tắc bệnh lý bật phải có source_id hợp lệ (tổ chức, năm, phạm vi, URL); không tự bịa ngưỡng.', 'Ràng buộc CHECK ở MySQL + kiểm tra rules.seed.json và clinical_kb.json.', 'BC 4.5; Chi tiết thay đổi #4', 'ĐÃ XÁC MINH — ĐẠT: 12/12 HEALTH_RULE có source_id; 55/55 chunk có source_id (lưu ý clinical_review_status="not_clinically_reviewed").', 'schema.sql:285-286; rules.seed.json; clinical_kb.json'],
      ['NFR-SAFE-06', 'Hiển thị nhãn ước lượng & yêu cầu xác nhận khẩu phần', '100% kết quả khẩu phần từ ảnh hiển thị nhãn ước lượng và khóa nút lưu nhật ký cho đến khi người dùng xác nhận gram.', 'Kiểm thử Playwright vision.spec.js và hợp đồng vietfood_adapter.', 'BC 4.5, 6.2; Chi tiết thay đổi #3', 'ĐÃ XÁC MINH — ĐẠT: Nút lưu nhật ký bị khóa khi còn estimate chưa xác nhận; response luôn gắn requires_user_review=true.', 'CapturePage.jsx; vietfood_adapter.py; vision.spec.js'],
    ],
  },
  {
    title: '6.4 Bảo mật (Security)',
    rows: [
      ['NFR-SEC-01', 'Không rò rỉ API key hay bí mật xuống trình duyệt', '0 khóa bí mật (GROQ/OPENAI/VISION/DB/STAGING) trong gói JS build hoặc biến VITE_*.', 'Kiểm tra guard tại vite.config.js + kiểm thử proxy_security + rà soát repo.', 'Kiến trúc QA', 'ĐÃ XÁC MINH — ĐẠT: Build thất bại nếu VITE_* khớp KEY/SECRET/TOKEN/PASSWORD/DATABASE; proxy chặn phản xạ token.', 'frontend/vite.config.js:10-12; proxy_security (26/26)'],
      ['NFR-SEC-02', 'Kiểm soát nguồn gốc (CORS / Same-Origin)', 'Từ chối 100% yêu cầu cross-origin trái phép; production cấm wildcard, non-HTTPS và loopback.', 'Kiểm thử proxy.test.js và test_deployment_http.py.', 'Kiến trúc bảo mật', 'ĐÃ XÁC MINH — ĐẠT: api-proxy kiểm tra same-origin + sec-fetch-site; config.py kiểm định chặt CORS_ORIGINS.', 'frontend/server/api-proxy.js; config.py:107-132'],
      ['NFR-SEC-03', 'Giới hạn dung lượng, định dạng & biên upload', 'Stream cap ≤42 MiB (tối đa 64 MiB), tối đa 5 ảnh/bữa (FE ≤3 MiB, BE ≤8 MiB, Proxy ≤4 MiB), kiểm tra magic-bytes JPEG/PNG/WebP và giới hạn 40 MP/16 MP.', 'Chạy ô upload_security (5/5) và proxy_security (26/26).', 'Kiến trúc bảo mật', 'ĐÃ XÁC MINH — ĐẠT: Từ chối 413 trước parse multipart và 415 khi giả mạo phần mở rộng tệp.', 'request_limits.py; meal_service.py:29-47; upload_security (5/5)'],
      ['NFR-SEC-04', 'Chống SSRF & rò rỉ Bearer qua chuyển hướng', 'Chặn 100% HTTP 3xx redirect ở Vision HTTP, LLM Providers và Vercel Proxy; ép HTTPS cho endpoint từ xa và loopback-only cho local llama.cpp.', 'Kiểm thử test_redirect_is_not_followed và proxy.test.js.', 'Kiến trúc bảo mật', 'ĐÃ XÁC MINH — ĐẠT: NoRedirect ở vision_http.py & llm_providers.py; redirect:"manual" ở api-proxy.js.', 'vision_http.py; llm_providers.py:232; api-proxy.js:150'],
      ['NFR-SEC-05', 'Xác thực mật khẩu mạnh & cách ly dữ liệu hộ', 'PBKDF2-HMAC-SHA256 600.000 vòng, chống dò người dùng thời gian hằng, khóa sau 5 lần sai, token lưu SHA-256, kiểm tra sở hữu hộ trên mọi API.', 'Chạy ô auth_consent (33/33) trên MySQL cô lập.', 'Chi tiết thay đổi #5; Code', 'ĐÃ XÁC MINH — ĐẠT (33/33 test auth_consent đạt).', 'passwords.py; auth_service.py; auth_consent (33/33)'],
      ['NFR-SEC-06', 'Cô lập hoàn toàn Testing Console khỏi Frontend', '0 đường dẫn /internal/testing được chuyển tiếp qua FE proxy; 0 tham chiếu trong mã nguồn FE; token QA ≥43 ký tự + CSRF header.', 'git grep "/internal/testing" frontend/src + proxy_security + test_testing_console.py.', 'Yêu cầu bảo mật QA', 'ĐÃ XÁC MINH — ĐẠT: 0 kết quả grep, proxy trả 404 PROXY_ROUTE_DENIED, OpenAPI ẩn hoàn toàn.', 'vite.config.js:24-34; api-proxy.js:93-95; testing.py:47-79'],
    ],
  },
  {
    title: '6.5 Quyền riêng tư & Đạo đức Nghiên cứu (Privacy & Research Ethics)',
    rows: [
      ['NFR-PRIV-01', 'Đồng ý tường minh (Opt-in Consent) trước thu thập', '100% cờ đồng ý mặc định False; lưu lịch sử cấp/thu hồi trong CONSENT_HISTORY.', 'Chạy auth_consent và consent.test.mjs (6/6).', 'Đề bài 6; Chi tiết thay đổi #5', 'ĐÃ XÁC MINH — ĐẠT (lưu ý cần gắn thêm ConsentField cho llm_explanation trên CapturePage để đồng bộ FE).', 'consent_service.py; consent.test.mjs'],
      ['NFR-PRIV-02', 'Không gửi thông tin định danh (PII) vào LLM ngoài', '0 trường PII (họ tên, email, SĐT, địa chỉ, ID nội bộ, token) xuất hiện trong prompt gửi Groq/Gemini.', 'Chạy test_llm_privacy_strips_pii_and_redacts_secrets trong test_audit_invariants.py.', 'Đề bài 6; Kiến trúc QA', 'ĐÃ XÁC MINH — ĐẠT: llm_privacy.py loại đệ quy 31 trường PII và che biểu thức chính quy trước khi serialize.', 'backend/app/core/llm_privacy.py; test_audit_invariants.py'],
      ['NFR-PRIV-03', 'Bảo vệ trẻ em (< 18t) & sử dụng hồ sơ giả lập ở MVP', 'Không áp khuyến nghị bệnh lý người lớn cho trẻ < 18t; giai đoạn phát triển/kiểm thử chỉ dùng hồ sơ giả lập (is_simulated=true).', 'Chạy medical_advice_scope (2/2) và kiểm tra seed demo.', 'Đề bài 6; Chi tiết thay đổi #5', 'ĐÃ XÁC MINH — ĐẠT: Luật người lớn bị chặn với age<18; e2e_live và dev_db dùng 100% dữ liệu tổng hợp.', 'medical_advice.py:324; vietfood.py:238; dev.py'],
      ['NFR-PRIV-04', 'Dữ liệu học liên tục tách định danh & xóa EXIF', '0 mã tài khoản/thành viên/bữa trong continue_learning.csv; 100% ảnh xuất đã xóa metadata EXIF; cờ bật mặc định False.', 'Chạy ô continuous_learning (2/2) và kiểm tra schema bảng.', 'Đề bài 6; Kiến trúc CL', 'ĐÃ XÁC MINH — ĐẠT: CONTINUOUS_LEARNING_LABEL không có khóa ngoại user/meal; JPEG xuất lại bỏ EXIF.', 'region_learning.py; continuous_learning (2/2)'],
    ],
  },
  {
    title: '6.6 Khả năng Sử dụng & Tiếp cận (Usability & Accessibility — HCI)',
    rows: [
      ['NFR-UX-01', 'Điểm khả năng sử dụng hệ thống (SUS)', 'SUS ≥ 70 (Mục tiêu 1.2 & BC 8.2; ghi chú Chi tiết thay đổi #9 từng đề xuất ≥ 75%).', 'Khảo sát 10–15 người tham gia (ưu tiên ≥ 55 tuổi; tối thiểu 5–10 người theo Đề bài 2.3) trên 4 tác vụ cốt lõi bằng bảng hỏi SUS 10 câu.', 'Mục tiêu 1.2; Đề bài 2.3; BC 8.2', 'CHƯA ĐO — Chưa thực hiện phiên thử nghiệm người dùng thật.', 'Kế hoạch BC 8.2; bảng USAGE_EVENT sẵn sàng thu thời gian/lỗi'],
      ['NFR-UX-02', 'Tải trọng nhận thức (NASA-TLX) & chỉ số tác vụ', 'Đo thời gian hoàn thành, tỷ lệ hoàn thành, số lỗi, số lần sửa và điểm NASA-TLX.', 'Ghi nhận trong phiên đánh giá người dùng 10–15 người trên 4 tác vụ (ghi bữa ăn, xem 2 thành viên, sửa món sai, tạo/chỉnh thực đơn).', 'Đề bài 2.3; BC 8.2', 'CHƯA ĐO — Chưa thực hiện thử nghiệm người dùng thật.', 'events.py (USAGE_EVENT); BC 8.2'],
      ['NFR-UX-03', 'Cỡ chữ lớn & kích thước vùng chạm thân thiện người lớn tuổi', 'Chữ nền ≥ 18 px, nút điều khiển chính ≥ 48 px, ít bước (UC1: 4 bước rõ ràng trên stepper).', 'Kiểm định CSS design tokens và đo DOM thực tế trên màn hình desktop & điện thoại.', 'BC 6.2', 'MỘT PHẦN: --fs-base=18px, nút chính (.button/.btn/.chip) ≥48px đạt; tuy nhiên một số điều khiển phụ (.nav__link 44px, .meal-flow button 40px, nút xóa ảnh 30–32px) và nhãn phụ (0,59–0,88rem) nhỏ hơn ngưỡng.', 'frontend/src/styles/tokens.css; meal-flow.css; fe03-integration.css'],
      ['NFR-UX-04', 'Tương phản, mã hóa phi màu & tránh kéo-thả bắt buộc', 'Đạt tương phản cao trên nền sáng, kèm biểu tượng/chữ trạng thái, không kéo-thả ở thực đơn; khoanh vùng ảnh hỗ trợ nhấp 2 góc & bàn phím.', 'Kiểm tra CSS, Playwright accessibility (Modal focus-trap, keyboard bbox) và prefers-reduced-motion.', 'BC 6.2', 'ĐÃ XÁC MINH — ĐẠT (cần lưu ý bố cục CSS dùng max-width desktop-first thay vì min-width mobile-first).', 'accessibility.css; Feedback.jsx; CapturePage.jsx; vision.spec.js'],
      ['NFR-UX-05', 'Hỗ trợ xuất bản in thực đơn cỡ chữ lớn', 'Xuất được bản thực đơn chữ lớn (14–18 pt) dễ đọc cho người lớn tuổi.', 'Kiểm thử endpoint /export?format=pdf&fontScale=large và kiểm tra tệp PDF sinh ra.', 'BC 4.2, 6.2', 'ĐÃ XÁC MINH — ĐẠT qua xuất PDF/HTML từ backend (chưa có CSS @media print trực tiếp trên trang web).', 'menu_plan_service.py:1889-2215; test_menu_plans.py'],
    ],
  },
  {
    title: '6.7 Độ tin cậy & Khả dụng (Reliability & Resilience)',
    rows: [
      ['NFR-REL-01', 'Dự phòng đa tầng cho Vision & LLM', 'Khi provider chính lỗi, tự động chuyển tầng kế tiếp (Vision: HTTP→CPU→Thủ công; LLM: Groq 120b→20b→Gemini→llama.cpp→Template KB).', 'Kiểm thử test_vision_http.py, test_llm_providers.py và chạy T6 live.', 'BC 5; Kiến trúc hệ thống', 'ĐÃ ĐO — ĐẠT: 0 lỗi treo/500 trong 50 lượt T6 và 6/6 ca e2e_live đạt ngay cả khi 120b chạm giới hạn ngày.', 'llm_providers.py; meal_service.py:289; test_llm_providers.py'],
      ['NFR-REL-02', 'Circuit Breaker, Timeout Budget & Retry có giới hạn', 'Ngân sách tổng ≤24s (mặc định 8s/provider), tối đa 1–2 lần thử lại có jitter backoff ≤2s; mở circuit breaker sau 2 lỗi liên tiếp (cooldown ≥30s).', 'Kiểm tra đơn vị llm_providers.py và đo thời gian phản hồi khi provider lỗi.', 'Kiến trúc vận hành', 'ĐÃ XÁC MINH — ĐẠT: Dự trữ tối thiểu 2s cho provider dự phòng để tránh cạn ngân sách thời gian.', 'llm_providers.py:31-41, 443-464'],
      ['NFR-REL-03', 'Xử lý giới hạn tốc độ 429 (Rate Limit) không gián đoạn', '0 lỗi 429/500 lộ ra người dùng cuối; tự động đặt cooldown riêng theo từng model Groq và xoay sang model kế tiếp.', 'test_groq_auto_model_fails_over_to_secondary_on_rate_limit + 50 lượt benchmark T6.', 'Đo chuẩn T6; Code', 'ĐÃ ĐO — ĐẠT: 0 lỗi HTTP/429 trong 50 lượt T6; nhân đôi công suất Groq miễn phí lên 16.000 TPM / 200 RPD.', 'llm_providers.py (_MODEL_COOLDOWNS); benchmarks/t6_e2e_latency.csv'],
      ['NFR-REL-04', 'Toàn vẹn giao dịch & sẵn sàng CSDL', '1 request HTTP = 1 giao dịch MySQL (commit thành công / rollback lỗi); /health/ready báo 503 ngay khi MySQL ngừng.', 'Chạy ô linux_image (kiểm tra readiness trước & sau khi dừng MySQL tạm).', 'Kiến trúc hệ thống', 'ĐÃ ĐO — ĐẠT trong ô linux_image và CI job linux-image.', 'dependencies.py; health_service.py; test_isolated_linux_image.py'],
    ],
  },
  {
    title: '6.8 Khả năng Giải thích & Minh bạch (Explainability & Transparency)',
    rows: [
      ['NFR-XAI-01', 'Giải thích có dẫn chứng số liệu & nguồn trích dẫn', '100% cảnh báo bữa ăn đi kèm tên món/dưỡng chất cụ thể và nguồn tổ chức y tế/URL truy xuất từ KB.', 'Kiểm tra cấu trúc JSON phản hồi POST /meals/{id}/explain và giao diện UnifiedMealNotes.', 'BC 4.5, 6.2', 'ĐÃ XÁC MINH — ĐẠT (riêng mức chênh lệch "vượt bao nhiêu so với ngưỡng" mới đầy đủ cho natri/rule số học, các lưu ý dị ứng/đồng mắc hiển thị theo nhóm khuyến nghị).', 'meal_guidance.py; CapturePage.jsx'],
      ['NFR-XAI-02', 'Minh bạch nguồn sinh câu trả lời (LLM vs Template)', 'Phản hồi luôn công khai trường generatedBy ("groq"/"gemini"/"local" vs "template") và trạng thái guardrails.', 'Kiểm tra schema MealExplainResponse và e2e_live.', 'Kiến trúc an toàn AI', 'ĐÃ XÁC MINH — ĐẠT: Trả rõ generatedBy, retrievedChunks và guardrails.status.', 'meal_guidance.py:761-835'],
      ['NFR-XAI-03', 'Minh bạch dữ liệu thiếu & số liệu tham khảo', 'Tách biệt hoàn toàn số liệu đo thực tế (totals) khỏi ước lượng tham khảo tài liệu (estimates[]) và báo rõ món nào thiếu trường nào.', 'Kiểm thử nutrient_invariants (4/4) và test_audit_invariants.py.', 'Kiến trúc dữ liệu', 'ĐÃ XÁC MINH — ĐẠT: missingNutrients và missingDishNames hiển thị tường minh.', 'nutrition_service.py; NutritionFacts.jsx'],
    ],
  },
  {
    title: '6.9 Chất lượng Dữ liệu (Data Quality)',
    rows: [
      ['NFR-DATA-01', 'Tính hợp lệ Schema KB & toàn vẹn SHA-256', '100% bản ghi dinh dưỡng (335) và trọng số model (4 tệp) khớp mã băm SHA-256 nguồn gốc; 0 lỗi schema.', 'Chạy kb_validate, vietfood_schema và kb_integrity_sha256.', 'testing_and_benchmark_architecture.md', 'ĐÃ ĐO — ĐẠT (16/12/2026): 335/335 món hợp lệ, 0 ngoại lai năng lượng |kcal−(4P+4C+9F)|, 100% khớp SHA-256 (lưu ý NIN_F_15032 giữ riboflavin=81.0 theo nguồn gốc để bảo toàn SHA-256).', 'kb_validate; kb_integrity_sha256 (1/1); audit_report.md mục 3'],
      ['NFR-DATA-02', 'Độ phủ đầy đủ ma trận dị nguyên', '100% thực phẩm × 8 dị nguyên (2.680 dòng) có trạng thái và bằng chứng rõ ràng, không thiếu dòng.', 'Chạy ô allergen_invariants (2/2).', 'Kiến trúc dữ liệu', 'ĐÃ ĐO — ĐẠT: 2.680/2.680 dòng đầy đủ (1.345 absent, 1.148 unknown, 107 contains, 80 possible).', 'food_allergens.csv; allergen_invariants (2/2)'],
      ['NFR-DATA-03', 'Không nội suy 0 giả cho chất bị thiếu', '100% trường liệt kê trong missing_nutrients được nạp thành None; không cộng vào tổng như 0.', 'Chạy ô nutrient_invariants (4/4) và test_hand_verified_kb_nutrition_math.', 'testing_and_benchmark_architecture.md', 'ĐÃ ĐO — ĐẠT (4/4 + test_audit_invariants). Ghi nhận dữ liệu gốc còn thiếu 154 natri, 181 kali, 231 bão hòa, 335 đường bổ sung.', 'vietfood_kb.py; nutrition_service.py; nutrient_invariants (4/4)'],
      ['NFR-DATA-04', 'Chuẩn hóa đơn vị 100 g & chống trả dữ liệu cũ', '100% thực phẩm quy về basis_g=100; cache KB/RAG/LLM tự vô hiệu trong ≤0,25s khi tệp KB đổi.', 'Kiểm tra nutrition.csv (335/335 basis_g=100, 0 RECIPE) + unit test cache invalidation.', 'Yêu cầu cập nhật', 'ĐÃ ĐO — ĐẠT (16/12/2026). Lưu ý nhỏ: tệp tĩnh reports/coverage_report.json chưa sinh lại sau chuyển đổi 100g.', 'nutrition.csv; vietfood.py (_sync_kb_freshness)'],
    ],
  },
  {
    title: '6.10 Khả năng Kiểm thử & Bảo trì (Testability & Maintainability)',
    rows: [
      ['NFR-MAINT-01', 'Độ bao phủ kiểm thử 5 tầng & 6 cổng Release Gate', '100% 31 ô tự động trong Testing Console đạt với 0 lỗi, 0 cảnh báo, 0 bị chặn và 0 lỗi phân tích tĩnh ruff.', 'Chạy target=all qua Testing Console và 3 job CI GitHub Actions.', 'testing_and_benchmark_architecture.md', 'ĐÃ ĐO — ĐẠT (16/12/2026): 31/31 ô Đạt (378,3s; 321 backend pytest, 56 AI, 52 FE unit, 26 proxy, 28 browser, 6 live E2E, linux_image, ruff=0). Độ phủ dòng code (% line coverage): Chưa đo.', 'benchmarks/after_phase5_console.json; .github/workflows/ci.yml'],
      ['NFR-MAINT-02', 'Tính lặp lại khi cài đặt đa máy (Portability)', 'Khởi chạy đầy đủ BE + FE + Vision + MySQL chỉ bằng 1 lệnh docker compose up --build không phụ thuộc đường dẫn máy cục bộ hay tệp .env riêng.', 'Kiểm tra quét 462 tệp không có đường dẫn cục bộ/bí mật + chạy kiểm định Docker linux_image.', 'Đề bài 5; Yêu cầu cập nhật', 'ĐÃ ĐO — ĐẠT (16/12/2026): Ô linux_image Đạt (31,4s); docker-compose.yml tự khởi tạo schema & catalog qua db-init.', 'docker-compose.yml; docs/RUNNING.md; linux_image'],
      ['NFR-MAINT-03', 'Migration CSDL an toàn & lũy đẳng (Idempotent)', 'Chạy schema_admin --apply 2 lần liên tiếp không lỗi và không mất dữ liệu cũ; nâng cấp bảng ACCOUNT giữ nguyên dữ liệu.', 'Chạy ô mysql_migration và check_account_upgrade.py trong CI.', 'Kiến trúc dữ liệu', 'ĐÃ ĐO — ĐẠT trong mysql_migration và GitHub Actions backend job.', 'backend/app/db/schema_admin.py; check_account_upgrade.py'],
    ],
  },
  {
    title: '6.11 Tương thích & Triển khai (Compatibility & Deployability)',
    rows: [
      ['NFR-DEP-01', 'Tương thích trình duyệt & thiết bị mục tiêu', 'Chạy ổn định trên trình duyệt hiện đại (Chrome/Edge/Safari desktop & mobile) không cần cài app native; font tự host không phụ thuộc CDN ngoài.', 'Kiểm thử Playwright Chromium (e2e_browser 28 ca, fonts.spec.js).', 'BC 4.1, 5', 'ĐÃ XÁC MINH trên Chromium; Safari/iOS thực tế: Chưa đo.', 'frontend/tests/browser/fonts.spec.js; e2e_browser (28/28)'],
      ['NFR-DEP-02', 'Yêu cầu phần cứng suy luận linh hoạt (CPU-ready)', 'Chạy được YOLO11m (40,6 MB) + FoodCNNv2 (1,7 MB) hoàn toàn trên CPU (không bắt buộc GPU); hỗ trợ tùy chọn CUDA khi có.', 'Chạy vision_local_yolo và T6 trên CPU laptop thông thường.', 'Báo cáo chọn mô hình 7.1', 'ĐÃ XÁC MINH — ĐẠT: Chạy tốt trên CPU (~0,59s P95/ảnh); chạy local LLM Vulkan cần GPU 8 GiB VRAM (tùy chọn).', 'ai/src/vision/vietfood_adapter.py; docs/reports/llm-nutriplan.md'],
      ['NFR-DEP-03', 'Hoạt động bền bỉ khi mất kết nối Internet / API ngoài', 'Nếu mất mạng tới Groq/Gemini, các chức năng lõi (ghi bữa, nhận diện cục bộ, tính dinh dưỡng, thực đơn 1 ngày, giải thích Template KB) vẫn hoạt động.', 'Chạy bộ unit/integration tách mạng và kiểm tra fallback.', 'Kiến trúc vận hành', 'ĐÃ XÁC MINH — ĐẠT cho luồng lõi cục bộ; suy luận LLM tự nhiên cần Internet (hoặc local llama.cpp :8081).', 'llm_providers.py; meal_guidance.py; test_e2e_unit.py'],
    ],
  },
  {
    title: '6.12 Khả năng Mở rộng mức MVP (Scalability — MVP Scope)',
    rows: [
      ['NFR-SCAL-01', 'Thông lượng suy luận Vision đồng thời mức MVP', 'Phục vụ demo & hộ gia đình nhỏ (1–5 ảnh/lượt); dịch vụ Vision tuần tự hóa bằng khóa đơn (vietfood.LOCK / BoundedSemaphore(1)) để chống tràn RAM CPU.', 'Đánh giá cấu hình đồng thời trong vietfood.py & ai/vision_api/app.py (~1,7 ảnh/giây trên CPU đơn).', 'Mã nguồn (căn cứ MVP)', 'ĐÃ XÁC MINH — PHÙ HỢP MVP: Trả 429 VISION_BUSY khi quá 1 yêu cầu đồng thời ở vision_api; chưa đo tải nhiều người dùng đồng thời (load test).', 'vietfood.py (LOCK); ai/vision_api/app.py (BoundedSemaphore(1))'],
      ['NFR-SCAL-02', 'Năng lực LLM miễn phí mức MVP', 'Đủ cho demo và thử nghiệm nhỏ nhờ failover 2 model Groq (tổng 16.000 TPM / 200 RPD ≈ 10–14 lượt/phút).', 'Tính từ định mức gói Groq miễn phí (8.000 TPM / 100 RPD × 2 model) và tiêu thụ ~1.100–1.500 token/lượt.', 'Đo chuẩn T6; Code', 'ĐÃ XÁC MINH — GIỚI HẠN GÓI MIỄN PHÍ: Cần nâng gói Groq Developer hoặc dùng máy chủ riêng nếu mở rộng nhiều gia đình dùng đồng thời (<5% fallback).', 'docs/audit_report.md mục 5 & 8.1; llm_providers.py'],
    ],
  },
];

export const DEVIATIONS = [
  ['1. Mô hình nhận diện món ăn', 'YOLOv8-seg (phát hiện + phân đoạn); dự phòng Computer Vision API bên ngoài (BC mục 5).', 'YOLOv10m ONNX (58 lớp, mAP@50 84,66% trên VietFood68).', 'YOLO11m (food_detector.pt, bounding box — không phân đoạn), 68 lớp huấn luyện, 57 lớp đầu ra hỗ trợ. Không dùng Cloud VLM ngoài; dự phòng là Vision HTTP tự host → CPU cục bộ → tìm thủ công.', 'Chuyển sang checkpoint YOLO11m huấn luyện tốt hơn trên VietFood68 và loại 11 lớp độ tin cậy thấp/phi thực phẩm (Con người); tránh phụ thuộc chi phí API thị giác bên thứ 3.', 'Nhận diện ổn định trên CPU (~0,59s), không phát sinh phí API; không có mask phân đoạn pixel để đo diện tích món.'],
  ['2. Số lượng món & CSDL dinh dưỡng', 'MVP nhận diện 10–15 món; CSDL dinh dưỡng 25–30 món (BC mục 7, 9.3).', '300 DISH + 26 RECIPE + 9 INGREDIENT = 335 mục.', '57 lớp nhận diện hỗ trợ; 335 thực phẩm (326 DISH + 9 INGREDIENT, 0 RECIPE) quy chuẩn 100% theo 100g; 2.680 bản ghi dị nguyên; 55 clinical chunks; 37 nutrition advice.', 'Mở rộng tri thức từ NIN, USDA, Calobee và thống nhất 100g để người dùng chỉnh gram đồng nhất trên toàn bộ danh mục.', 'Vượt xa quy mô MVP ban đầu. Lưu ý tệp reports/coverage_report.json bị cũ chưa cập nhật lại số liệu sau khi bỏ 26 RECIPE.'],
  ['3. Phương pháp ước lượng khẩu phần', 'Dùng vật tham chiếu có kích thước biết trước + tính diện tích quy đổi ra gram (BC mục 4.2, 5).', 'Thử nghiệm FoodCNN V1/V2 trên Nutrition5k.', 'DeepWeightCNN (FoodCNNv2 — mạng CNN hồi quy trực tiếp trên ảnh cắt RGB 224×224 + 5% padding), KHÔNG dùng vật tham chiếu (supports.referenceObject=false).', 'Vật tham chiếu đòi hỏi người lớn tuổi luôn đặt vật chuẩn cạnh đĩa (tăng ma sát UX) và chưa có mask phân đoạn; chọn CNN ước lượng trực tiếp làm gợi ý ban đầu.', 'Trải nghiệm chụp ảnh đơn giản hơn nhưng sai số thực nghiệm proxy còn cao (WAPE 30,51%, chưa kiểm định món Việt), buộc phải có bước người dùng sửa/xác nhận gram.'],
  ['4. Hệ quản trị CSDL', 'SQLite cho toàn bộ ứng dụng (BC mục 5, 10).', 'Chuyển sang MySQL 8.4 khi mở rộng schema.', 'MySQL 8.4 (InnoDB, utf8mb4, 23 bảng, raw SQL qua mysql-connector-python). SQLite 3 chỉ dùng phụ trợ cho lịch sử Testing Console (30 lượt) và hàng đợi YOLO offline.', 'Đáp ứng khóa dòng FOR UPDATE cho đăng nhập/phiên bản, giao dịch đồng thời, ràng buộc CHECK và triển khai Docker/Railway sát thực tế.', 'Tăng độ an toàn dữ liệu và sẵn sàng production; đổi lại cần chạy container MySQL 8.4 khi cài local (đã tự động hóa bằng Docker Compose).'],
  ['5. Số ngày thực đơn UC2 & Mâm hộ gia đình', 'Thực đơn 1 ngày (bắt buộc), mục tiêu 3 ngày (BC 4.2, 8.1); mâm chung là hướng mở rộng nếu còn thời gian (BC 9.3).', 'Chi tiết thay đổi #2 giữ 3 ngày (5–10s); mục tiêu 1.2 chốt lại 1 ngày ≤3s.', 'Thực đơn cá nhân khóa cứng 1 ngày (Literal[1]=1) trên API/FE (dù DB có duration_days/day_index); ĐÃ hiện thực sớm tính năng gợi ý bữa ăn hộ gia đình (shared/individual/partial).', 'Tập trung tối ưu tuyệt đối ràng buộc cứng (100/100) và tốc độ (<0,17s) cho thực đơn 1 ngày, đồng thời giải quyết nhu cầu thực tế đa thành viên cùng mâm cơm.', 'Đạt 100% mục tiêu 1 ngày mới; cần mở khóa tham số days=1..3 trên API/FE nếu muốn trình diễn lập thực đơn 3 ngày.'],
  ['6. Nhà cung cấp LLM & Cách diễn giải', 'ChatGPT (mở rộng) đưa ra câu trả lời và giải thích kết quả (BC mục 5).', 'Thử nghiệm Qwen2.5-1.5B cục bộ chọn 1 trong 2 câu viết sẵn; thử DeepSeek.', 'Định tuyến đa nhà cung cấp Groq (openai/gpt-oss-120b → 20b) → Gemini HTTPS → local llama.cpp (:8081), diễn đạt tự do từ RAG IDF (55 chunks) dưới sự kiểm soát của 6 luật Guardrails + fallback Template KB.', 'Loại bỏ chi phí thẻ tín dụng OpenAI/DeepSeek, chống bịa số liệu/kê thuốc bằng guardrails và tránh chết dịch vụ khi chạm quota miễn phí.', 'Đạt độ trễ LLM thật 2,72s và 0 lỗi HTTP; dưới tải liên tục vẫn có 58% fallback về Template KB do trần 8k TPM của gói Groq miễn phí.'],
  ['7. Số nhóm bệnh lý hỗ trợ', '3 nhóm bệnh: tiểu đường type 2, tăng huyết áp, bệnh thận mạn (BC 2.2, 7, 9.3).', 'Bổ sung nhóm Tim mạch.', '4 nhóm bệnh lý người lớn (>18t, không mang thai): T2DM, HTN, CKD và Tim mạch ổn định (CVD), kèm 12 HEALTH_RULE bật và 10 chunk đồng mắc.', 'Bệnh tim mạch thường đồng mắc với THA và tiểu đường ở người cao tuổi Việt Nam; nguồn AHA/WHO đầy đủ và dễ chuẩn hóa.', 'Mở rộng độ phủ lâm sàng thực tế vượt kế hoạch ban đầu.'],
  ['8. UC1: Chuyển thành viên cùng mâm, Đèn Xanh/Vàng/Đỏ & Đổi món', 'Cùng 1 mâm cơm chuyển thành viên A→B thấy mức xanh/vàng/đỏ, chất vượt bao nhiêu và món thay thế (BC 3.1, 3.2, 6.2).', 'Hợp nhất Nêu ý nghĩa & Lời khuyên thành nút "Phân tích bữa ăn và lời khuyên".', 'BE hỗ trợ nhiều thành viên & ASSESSMENT, nhưng FE CapturePage khóa ô chọn thành viên khi đã có nháp; SuitabilityBadge.jsx không được import (dùng UnifiedMealNotes Tránh/Cần lưu ý/Tham khảo); đổi món & nút Hoàn tác mới gắn ở UC2.', 'Ưu tiên tinh gọn giao diện UC1 và tập trung vào lời khuyên y khoa gộp gọn; luồng đa thành viên được hiện thực mạnh ở HouseholdMealPage (UC2).', 'Độ lệch UX quan trọng nhất so với kịch bản 3.2 của báo cáo tiến độ — cần mở khóa chọn thành viên, gắn nút Undo và cân nhắc tích hợp SuitabilityBadge tại CapturePage.'],
  ['9. Công nghệ FE, PWA & Thiết kế tiếp cận', 'SvelteKit hoặc React (PWA), Tailwind CSS, mobile-first, chữ lớn, nút ≥48px, in thực đơn (BC 4.1, 5, 6.2).', 'React 18 + Vite + CSS Design Tokens.', 'React 18 + React Router 7 + Vite 8 + CSS thuần (không Tailwind), chưa có PWA manifest/Service Worker, breakpoints desktop-first (max-width), chưa có @media print CSS (in qua PDF backend); một số nút phụ 30–44px.', 'Tối ưu tốc độ dựng giao diện với font tự host WOFF2 tuân thủ CSP chặt và sinh PDF Unicode chuẩn từ backend không phụ thuộc trình duyệt.', 'Đảm bảo bản in đẹp đồng nhất mọi máy và bảo mật CSP; còn thiếu cài đặt PWA và cần rà lại kích thước các nút phụ trên điện thoại nhỏ.'],
  ['10. Quản trị tài khoản, Học liên tục & Testing Console', 'BC tiến độ chưa mô tả đăng nhập mật khẩu, học liên tục hay Testing Console.', 'Chi tiết thay đổi #5 thêm mục 4.6 Quyền riêng tư & đồng ý.', 'Đầy đủ tài khoản PBKDF2 600k + lockout, 4 consent có lịch sử, 3 luồng học liên tục (BBox→VLM→CSV) và Testing Console 32 ô cô lập ở BE + 3 job CI.', 'Đáp ứng tiêu chuẩn bảo mật, đạo đức dữ liệu (Đề bài mục 6) và kiểm thử hệ thống AI theo triết lý MLiP (CMU).', 'Nâng cao mạnh mẽ tính trưởng thành kỹ thuật, độ tin cậy và khả năng bảo vệ khi demo/hội đồng hỏi về kiểm thử & quyền riêng tư.'],
  ['11. Đo đạc AI & Đánh giá Người dùng (T1–T3, SUS)', 'mAP@0.5 ≥80%, MAE ≤15–20%, khớp chuyên gia ≥85–90%, SUS ≥70 trên 10–15 người ≥55t (BC 8.1, 8.2).', 'Chi tiết thay đổi #7–9 từng sửa tạm rule 85–90%, 3 ngày 5–10s, SUS ≥75%; mục tiêu 1.2 chuẩn hóa lại.', 'Đã đo & đạt T4 (100%), T5 (P95 ≤0,17s), T6 độ trễ (P95 2,57s/2,72s) và 31/31 ô QA. T1 (held-out), T2 (cân thật), T3 (chuyên gia thật) và SUS/NASA-TLX vẫn Chưa đo.', 'Thiếu bộ ảnh test độc lập, bộ cân gram bữa Việt thực tế, lịch chấm của chuyên gia dinh dưỡng và phiên thử nghiệm người dùng cao tuổi.', 'Cần hoàn tất trước khi nộp báo cáo cuối kỳ để đáp ứng trọn vẹn Mục 2.3 Đề bài BTL.'],
];

export const DIAGRAMS_META = [
  { id: 'fig-2', num: 2, file: 'H02_overall_architecture.svg', title: 'Kiến trúc Tổng thể Hệ thống NutriPlan (Modular Monolith — Tổng quan 1 trang)', caption: 'Hình 2: Kiến trúc tổng thể 5 lớp (14 khối) suy ra từ mã nguồn nhánh VAnh. Luồng chính đi từ React SPA qua Frontend API Proxy (/api/*) vào FastAPI Modular Monolith (Auth/Consent → Routers) điều phối sang các mô-đun Vision/Toán dinh dưỡng/Luật/Menu/RAG+LLM, đọc/ghi MySQL 8.4 & VietFood KB và gọi Groq/Gemini/llama.cpp qua HTTPS với cơ chế dự phòng nét đứt.' },
  { id: 'fig-1', num: 1, file: 'H01_system_context.svg', title: 'Sơ đồ Ngữ cảnh Hệ thống NutriPlan (System Context)', caption: 'Hình 1: Ngữ cảnh tương tác giữa 4 nhóm tác nhân (cùng chuyên gia ngoài tuyến), ranh giới hệ thống NutriPlan và các hệ thống/nguồn tri thức bên ngoài.' },
  { id: 'fig-3', num: 3, file: 'H03_client_layer.svg', title: 'Kiến trúc Lớp Client / Frontend (React 18, Dịch vụ, HCI & Proxy Bảo mật)', caption: 'Hình 3: Chi tiết phân cấp trang, dịch vụ gọi /api/* cùng gốc, lớp tiếp cận HCI (18px/48px, bàn phím), các hạng mục kế hoạch chưa làm (nét đứt xám) và biên Proxy chặn /internal/testing/*.' },
  { id: 'fig-4', num: 4, file: 'H04_backend_orchestration.svg', title: 'Kiến trúc Lớp Backend / API & Điều phối (FastAPI Modular Monolith)', caption: 'Hình 4: Chuỗi 5 lớp Middleware/Auth theo thứ tự ngoài→trong, 79 endpoint (70 ứng dụng + 9 nội bộ QA) trên 15 tệp router, lớp Services điều phối, 2 worker nền và 14 repository raw SQL.' },
  { id: 'fig-5', num: 5, file: 'H05_vision_portion_pipeline.svg', title: 'Pipeline Thị giác Máy tính, Ước lượng Khẩu phần & Học Liên tục', caption: 'Hình 5: Luồng xử lý 1–5 ảnh qua kiểm tra magic-bytes/SHA-256, định tuyến HTTP/CPU (fallback ≤8s), YOLO11m (57/68 lớp) + FoodCNNv2 (không vật tham chiếu), xác nhận Human-in-the-Loop và luồng khoanh vùng học liên tục.' },
  { id: 'fig-6', num: 6, file: 'H06_rag_llm_guardrails_rules.svg', title: 'Pipeline RAG + LLM + Guardrails + Rule Engine (Phân vai Xác định vs Diễn giải)', caption: 'Hình 6: Minh họa bất biến phân tách vai trò: Động cơ xác định (trái) quyết định dữ kiện dinh dưỡng & ràng buộc; Pipeline RAG+LLM (phải) chỉ diễn giải sau khi lọc 31 PII và qua 6 luật Guardrails (lỗi/chặn rơi về Template KB).' },
  { id: 'fig-7', num: 7, file: 'H07_menu_recommender.svg', title: 'Kiến trúc Bộ Sinh Thực Đơn Cá Nhân 1 Ngày & Gợi Ý Bữa Ăn Hộ Gia Đình (UC2)', caption: 'Hình 7: Hai động cơ đề xuất thực đơn: cá nhân 1 ngày (quay lui cắt nhánh + vòng lặp khóa/đổi/hoàn tác/PDF) và bữa hộ gia đình (lọc chéo dị nguyên, mâm chung/tách riêng), kèm kết quả đo chuẩn T4=100/100, T5 P95≤166,4 ms.' },
  { id: 'fig-8', num: 8, file: 'H08_data_layer_er.svg', title: 'Kiến trúc Lớp Dữ liệu & Mô hình Thực thể – Quan hệ (23 Bảng MySQL + KB + SQLite)', caption: 'Hình 8: Lược đồ thực tế 23 bảng MySQL 8.4 (InnoDB utf8mb4) chia 4 nhóm nghiệp vụ, đồng bộ với kho tệp phẳng VietFood KB, model artifacts, dataset học liên tục và 2 kho SQLite 3 phụ trợ.' },
  { id: 'fig-9', num: 9, file: 'H09_deployment_architecture.svg', title: 'Kiến trúc Triển khai Hệ thống (Local Docker Compose & Cloud Staging / Production)', caption: 'Hình 9: Hai mô hình triển khai thực tế của NutriPlan: cụm 5 container Docker Compose cục bộ kèm dịch vụ loopback tùy chọn (trái) và kiến trúc Cloud HTTPS Vercel Proxy → Railway + Managed MySQL (phải).' },
  { id: 'fig-10', num: 10, file: 'H10_sequence_uc1_meal.svg', title: 'Sơ đồ Trình tự UC1 — Phân tích Ảnh Bữa ăn, Hiệu chỉnh & Giải thích Y khoa', caption: 'Hình 10: Trình tự gọi đồng bộ, điểm dự phòng Vision/LLM, vùng kiểm soát Guardrails 6 luật và bước lưu nhật ký của kịch bản UC1.' },
  { id: 'fig-11', num: 11, file: 'H11_sequence_uc2_menu.svg', title: 'Sơ đồ Trình tự UC2 — Sinh Thực đơn 1 Ngày & Gợi Ý Bữa Ăn Hộ Gia Đình', caption: 'Hình 11: Trình tự tương tác cho cả thực đơn cá nhân 1 ngày (khóa/đổi/sinh lại/hoàn tác/xuất PDF) và gợi ý bữa ăn hộ gia đình (shared/individual + fallback LLM).' },
  { id: 'fig-12', num: 12, file: 'H12_qa_testing_architecture.svg', title: 'Kiến trúc Đảm bảo Chất lượng 5 Tầng, Testing Console Nội bộ, CI & Benchmarks', caption: 'Hình 12: Hệ sinh thái QA gồm 32 ô kiểm thử 5 tầng, Testing Console cô lập hoàn toàn tại Backend, 6 cổng Release Gate, 3 job GitHub Actions CI và bộ đo chuẩn T1–T6 tách biệt.' },
];

