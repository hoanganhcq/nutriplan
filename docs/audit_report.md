# Báo cáo Kiểm định Kỹ thuật, Đo chuẩn (T1–T6) và Cải tiến Hệ thống NutriPlan

- **Ngày hoàn tất:** 2026-12-16
- **Nhánh Git:** `VAnh` (nền commit `edc4bcf`)
- **Phạm vi:** Kiểm định từ dữ liệu/Knowledge Base, luồng nghiệp vụ BE/FE, unit/property test cục bộ, đo chuẩn thực tế T1–T6, sửa lỗi gốc, tối ưu mục tiêu, dọn mã/tệp thừa an toàn và nghiệm thu hồi quy toàn hệ thống.
- **Tài liệu đo chuẩn liên quan:** `docs/BENCHMARKS.md`, kịch bản đo `benchmarks/run_benchmarks.py`, chấm điểm chuyên gia `benchmarks/score_t3_expert.py`, mẫu đánh giá `benchmarks/t3_expert_review_template.csv`.

---

## 1. Mục tiêu kỹ thuật (T1–T6), Giả định & Đối chiếu Bất biến An toàn

| Mã | Chỉ số | Mục tiêu | Giả định & Quy tắc diễn giải |
|---|---|---|---|
| **T1** | UC1 – Nhận diện món (`mAP@0.5`) | **≥ 80%** trên tập kiểm thử giữ riêng | Đo bằng quy trình detector chuẩn (`ultralytics val`) trên ảnh có bounding box thuộc **57 lớp hỗ trợ** (trong 68 lớp đã huấn luyện), có kiểm tra chống rò rỉ dữ liệu với tập train/val. |
| **T2** | Sai số calo (`MAE %`) | **≤ 15–20%** (`≤ 15%` tốt; `≤ 20%` tối thiểu) | `MAE% = mean(|kcal_dự_đoán − kcal_thật| / kcal_thật) × 100`; `kcal_thật = KB × khối_lượng_cân_thật`. Báo cáo theo cả hai đầu `≤ 15%` và `≤ 20%`, kèm trung vị và P90. |
| **T3** | Mức phù hợp khớp chuyên gia | **≥ 85–90%** (`≥ 90%` tốt; `≥ 85%` tối thiểu) | **Bắt buộc do chuyên gia dinh dưỡng thật chấm điểm** trên kết luận nhóm món, khuyến nghị theo bệnh lý và mức cảnh báo dị ứng. Chỉ số khớp quy tắc KB tự động được gắn nhãn `PROXY_KHONG_PHAI_CHUYEN_GIA` và không dùng để tuyên bố đạt T3. |
| **T4** | UC2 – Thực đơn thỏa ràng buộc cứng | **100%** trên kiểm thử tự động | 0% rò rỉ dị nguyên (`contains`/`possible`/`unknown`), thỏa mọi `HEALTH_RULE` đang bật từ `clinical_kb.json`/`rules.seed.json`, kcal trong dung sai (`±5%` trong solver, `±10%` theo tài liệu kiến trúc), cấu trúc bữa hợp lý, canh/súp `≤ 450 g`, không lặp món trưa–tối, hộ gia đình thỏa từng thành viên, từ chối/giải thích hồ sơ bất khả thi. |
| **T5** | Thời gian sinh thực đơn **1 ngày** | **P95 ≤ 3 giây** (đã đổi phạm vi từ 3 ngày sang 1 ngày) | Đo sau warm-up tối thiểu `n = 50` hồ sơ đa dạng (kể cả đa bệnh + đa dị ứng + hộ gia đình); áp mục tiêu cho P95, báo cáo riêng cold start, P50, P99 và max; tách riêng thời gian thuật toán/KB và LLM. |
| **T6** | Chức năng chính chạy E2E (HTTP thật) | **P95 < 6 giây** | Đo qua HTTP thật vào backend đang chạy (`n ≥ 50`/luồng), phân rã từng khâu, báo rõ pacing, lỗi `429`, tỷ lệ dùng dự phòng (`template`), **P95 tổng** và **P95 riêng các request gọi LLM thật** (không công nhận đạt nếu chỉ rơi về dự phòng). |

### Đối chiếu với `testing_and_benchmark_architecture.md`
- Các cổng an toàn hiện có (`Allergen Leakage = 0%`, `Allergen-Critical Recall = 100%`, không nới lỏng LLM guardrails chống bịa số liệu/chỉnh thuốc/ngoài phạm vi thai kỳ, không gửi PII vào LLM, không ghi lộ secret) được **giữ nguyên tuyệt đối**.
- Phạm vi T5 áp dụng cho **thực đơn 1 ngày** (phù hợp với hợp đồng API hiện hành `POST /menu-plans/generate` chỉ nhận thực đơn 1 ngày, thay vì 3 ngày trong bản thiết kế ban đầu).
- Mọi thành phần đo chuẩn (T1–T6) nằm hoàn toàn trong thư mục `benchmarks/` bên ngoài Testing Console; không khôi phục mục Benchmark trong Console và giữ nguyên ranh giới cấm `/internal/testing/*` ở Frontend.

---

## 2. Pha 0 – Đường cơ sở & Danh mục Chức năng Cần Bảo Toàn

### 2.1 Đường cơ sở trước khi sửa code (Pha 0)
- **Testing Console (`target=all`, `run_id=4ae8a5d2a58d4c2fa1d62c13f4949aff`):** `31/31` ô **Đạt** (`0` lỗi, `0` cảnh báo, `0` bị chặn), tổng thời gian `384,6 giây` (lưu đã lọc bí mật tại `benchmarks/baseline_phase0_console.json`).
- **Kiểm tra độc lập:**
  - `python ai/src/rag/vietfood_kb.py validate`: hợp lệ (`335` món, `43` clinical chunks, `57` lớp Vision hỗ trợ).
  - `ruff check backend/`: `0` lỗi.
  - `pytest ai/tests -q`: `54 passed, 2 skipped` (cờ opt-in model/HTTP ngoài mạng; khi chạy trong ô `ai_contract_ci` đạt `56/56`).
  - `backend_mysql` (MySQL cô lập): `312 passed, 0 failed, 0 skipped`.
  - `frontend` (`npm test` & `npm run build`): `52/52` unit/proxy test đạt; Vite build thành công `89 modules`.

### 2.2 Danh mục chức năng & hợp đồng BE/FE cần bảo toàn
| Lớp | Thành phần | Chức năng & Hợp đồng API được bảo toàn |
|---|---|---|
| **BE – Health & Auth** | `health.py`, `auth.py`, `sessions.py`, `households.py`, `members.py`, `profiles.py`, `consents.py` | `/health`, `/auth/register`, `/auth/login`, `/sessions`, quản lý hộ gia đình, thành viên, hồ sơ bệnh lý/dị ứng/kết cấu, ghi và kiểm tra đồng ý (`store_health_profile`, `send_image_to_ai_provider`, `llm_explanation`). |
| **BE – Vision & Ghi nhận bữa ăn** | `meals.py`, `dishes.py`, `vision_service.py`, `vietfood.py`, `nutrition_service.py`, `meal_service.py`, `region_learning.py`, `vision_feedback.py` | Tải 1–5 ảnh multipart, nhận diện 57 lớp VietFood (YOLO11m + FoodCNNv2), tạo/sửa/xác nhận món ăn (`POST/PATCH/DELETE /meals/{id}/items`), tính toán dinh dưỡng từ KB giữ nguyên `missingNutrients`, lưu vùng khoanh học liên tục (`POST /meals/{id}/drawn-labels`). |
| **BE – RAG, Guardrails & Tư vấn** | `assessment_explanations.py`, `meal_guidance.py`, `local_explanation.py`, `medical_advice.py`, `medical_llm.py`, `llm_providers.py`, `llm_guardrails.py` | Truy xuất ngữ cảnh y khoa từ `clinical_kb.json`, loại PII (`llm_privacy.py`), gọi Groq LLM, kiểm duyệt đầu ra bằng `llm_guardrails`, fallback minh bạch về KB có nguồn khi vượt hạn mức hoặc bị chặn; hợp đồng JSON (`clinicalOverview`, `advice`, `explanation`, `generatedBy`) giữ tương thích ngược 100%. |
| **BE – Đề xuất thực đơn** | `menu_plans.py`, `rules.py`, `menu_plan_service.py`, `household_meal_service.py`, `rules_service.py`, `health_rules.py` | Sinh thực đơn 1 ngày (`POST /menu-plans/generate`), đổi món/buổi (`regenerate`), xuất PDF, thực đơn bữa ăn hộ gia đình (`shared` / `partial` / `individual`), nạp và đồng bộ 12 `HEALTH_RULE` bản `2026.12.1`. |
| **BE – Testing Console nội bộ** | `testing.py`, `runner.py`, `execution.py`, `registry.py` | 31 ô kiểm thử theo tầng, bảo vệ bằng `TESTING_CONSOLE_TOKEN`, chỉ lộ tại backend `/internal/testing/*`. |
| **FE – Ứng dụng & Proxy** | `LandingPage`, `LoginPage`, `RegisterPage`, `TermsPage`, `HomePage`, `CapturePage`, `DiaryPage`, `FamilyPage`, `MenuPage`, `HouseholdMealPage`, `TodayMealsPage`, `NutritionFacts`, `frontend/api/index.js`, `frontend/server/api-proxy.js` | Giữ nguyên toàn bộ luồng giao diện, tải cộng dồn 1–5 ảnh, nút **"Phân tích bữa ăn và lời khuyên"**, khối gộp **"Lưu ý cần chú ý"**, proxy giữ nguyên biên multipart/auth và chặn tuyệt đối `/internal/testing/*` (`git grep "/internal/testing" frontend/src` = `0` kết quả). |

---

## 3. Pha 1 – Kết quả Kiểm định Dữ liệu & Knowledge Base

Kiểm định trực tiếp trên `data/knowledge_base/vietfood/` và `ai/models/vietfood/config.json`:

1. **Tính toàn vẹn & Schema:**
   - `vietfood_kb.py validate` và `kb_integrity_sha256` đạt `100%` (SHA-256 khớp các tệp nguồn).
   - Tổng **335 mục thực phẩm** (`300 DISH` + `35 INGREDIENT/RECIPE`), `0` trùng lặp tên chuẩn hóa, `0` món `DISH` thiếu thuộc tính bắt buộc trong `food_attributes.json`.
2. **Độ nhất quán năng lượng & vi chất:**
   - Kiểm tra `|kcal − (4P + 4C + 9F)|` trên toàn bộ 335 thực phẩm: **`0` ngoại lai** vượt ngưỡng sai lệch lớn (`> 45 kcal` và `> 25%`).
   - Cơ chế giá trị thiếu trong `nutrition.csv`: tệp CSV lưu `0` kèm danh sách cột thiếu tường minh trong cột `missing_nutrients`; khi nạp qua `vietfood_kb.py`, mọi trường trong `missing_nutrients` được chuyển thành `None` và không bao giờ bị cộng như `0` thật trong `nutrition_service.calculate()`.
   - **Điểm dữ liệu nguồn đáng lưu ý (không sửa để bảo toàn SHA-256 nguồn):**
     - `NIN_F_15032` (*Bánh trôi*): `riboflavin = 81.0` từ bảng nguồn NIN (khả năng là lệch đơn vị mcg/mg ở nguồn gốc; không ảnh hưởng tính calo/macro hay 12 quy tắc lâm sàng hiện tại).
     - `6` món có `reference_serving.grams > 700 g`, nổi bật `CALOBEE_canh_chua_ca` (*Canh chua cá diêu hồng*, `714 g`) — đây là nguyên nhân dữ liệu cộng hưởng với lỗi thuật toán khiến luồng hộ gia đình trả suất canh `714 g > 450 g` ở đường cơ sở.
3. **Dị nguyên & Tri thức lâm sàng:**
   - `food_allergens.csv`: `2.680` dòng (`335 món × 8 dị nguyên`), `0` dòng thiếu bằng chứng/trạng thái; không phát hiện nhãn sai kiểu đồng âm (`Cà/Cá`, `Ốc/Óc`).
   - `clinical_kb.json`: `43` chunk lâm sàng (4 bệnh lý người lớn >18 tuổi không mang thai + 8 dị nguyên + dị ứng chéo/nhãn thực phẩm), `0` lỗi tham chiếu `source_id`.
4. **Ánh xạ lớp Vision:**
   - `ai/models/vietfood/config.json` khai báo đúng **57 lớp hỗ trợ** (trong 68 lớp đã huấn luyện của YOLO11m). Tập ID lớp khớp 1-1 với các mục `supported_output=true` trong `food_kb_mapping.json` (`diff = ∅`), 100% ánh xạ sang `food_id` hợp lệ có năng lượng dương.
5. **Tình trạng tập dữ liệu kiểm thử Vision & Khẩu phần (T1, T2):**
   - `data/continuous_learning/reference/images/test`: **0 ảnh / 0 nhãn bbox**.
   - `data/continuous_learning/review-gold/images`: **0 ảnh**.
   - `data/portion_ground_truth`: **0 tệp dữ liệu cân khối lượng thật**.
   - Kết luận trung thực: **không có dữ liệu giữ riêng hợp lệ trong repo để đo T1 và T2**; không dùng dữ liệu huấn luyện hoặc dự đoán tự sinh để giả lập kết quả.

---

## 4. Pha 2 – Kiểm định Luồng Hoạt động & Bộ Test Bổ sung

### 4.1 Sơ đồ 4 luồng chính (đọc trực tiếp từ mã nguồn)
1. **Chụp & ghi nhận bữa ăn (UC1):** `CapturePage.jsx` → `POST /meals/analyze` (`meals.py` → `vision_service.py` → `vietfood.py` chạy YOLO11m + FoodCNNv2) → tạo meal & items → người dùng xác nhận/sửa (`PATCH/POST /meals/{id}/items`, `meal_service.py`) → tính dinh dưỡng (`nutrition_service.py`) → hiển thị kết quả và gọi tư vấn.
2. **Phân tích bữa ăn và lời khuyên (RAG + LLM + Guardrails):** `POST /meals/{id}/assessment-explanation` (`assessment_explanations.py` → `meal_guidance.py` + `local_explanation.py`) → truy xuất `clinical_kb.json` → lọc PII (`llm_privacy.py`) → gọi Groq (`llm_providers.py`) → kiểm duyệt bắt buộc (`llm_guardrails.py`: chặn bịa số liệu/vi chất thiếu/chỉnh thuốc/thai kỳ/cam đoan tuyệt đối) → trả phản hồi (hoặc fallback KB minh bạch có nguồn).
3. **Hôm nay ăn gì / Thực đơn (UC2):**
   - *Thực đơn 1 ngày cá nhân:* `MenuPage.jsx` → `POST /menu-plans/generate` (`menu_plans.py` → `menu_plan_service.py`) → lọc dị nguyên (`absent_in_recipe`), kết cấu, quy tắc `HEALTH_RULE` → tổ hợp sáng/trưa/tối bằng tìm kiếm quay lui có định cỡ khẩu phần → kiểm định `_validate_plan` → lưu MySQL.
   - *Bữa ăn hộ gia đình:* `TodayMealsPage.jsx` / `HouseholdMealPage.jsx` → `POST /households/{id}/meal-recommendations` (`household_meal_service.py`) → tìm mâm chung (`shared`), tách riêng (`individual`) hoặc bán phần (`partial`) cho thành viên xung đột/bất khả thi.
4. **Học liên tục từ vùng người dùng khoanh:** `CapturePage.jsx` → `POST /meals/{id}/drawn-labels` (`region_learning.py`) → kiểm tra tọa độ bbox và ảnh → ghi hàng đợi CSV chuẩn và xác thực bất đồng bộ thành `continue_learning.csv` (không lộ lên UI).

### 4.2 Bộ test mới bổ sung (xác định, độc lập mạng, dùng dữ liệu KB thật)
- **`backend/tests/test_audit_invariants.py` (8 test mới):**
  1. `test_hand_verified_kb_nutrition_math_and_missing_not_zero`: đối chiếu công thức tính tay trên `USDA_FDC_168878` (*Cơm trắng*) và `NIN_F_15069` (*Xôi đỗ xanh* thiếu natri) chứng minh giá trị thiếu không bị cộng thành `0`.
  2. `test_reference_recipe_serving_arithmetic`: kiểm tra nhân khẩu phần công thức chuẩn (`DD2598_com_tam_suon_nuong × 1.5`).
  3. `test_macro_energy_consistency_across_entire_kb`: kiểm tra nhất quán năng lượng–macro trên toàn bộ 335 món.
  4. `test_all_57_supported_vision_classes_map_cleanly_to_valid_kb_dishes`: xác minh đủ 57/57 lớp hỗ trợ, `food_id` hợp lệ, không lỗi đồng âm `Cá/Cà` và `Ốc/Óc`.
  5. `test_t4_property_matrix_daily_menu_hard_constraints`: ma trận phân tầng + 15 hồ sơ ngẫu nhiên seed cố định (`2026`), kiểm tra đồng thời 5 bất biến (0% dị nguyên, thỏa toàn bộ `HEALTH_RULE`, kcal ±5%, canh `≤ 450 g`, không lặp trưa–tối).
  6. `test_t4_household_soup_cap_and_infeasible_rejection`: hồi quy trực tiếp cho `Canh chua cá diêu hồng` (`714 g`) và `Canh khổ qua nhồi thịt` (`> 60 kcal/100g`) bị chặn `≤ 450 g`, đồng thời hồ sơ kết cấu bất khả thi nhận 0 món hợp lệ.
  7. `test_llm_privacy_strips_pii_and_redacts_secrets`: xác nhận loại PII (họ tên, email, SĐT) và che token dạng `gsk_...`.
  8. `test_guardrails_rejects_pregnancy_out_of_scope_and_false_safety`: xác nhận guardrail từ chối thai kỳ, cam đoan an toàn tuyệt đối và tự ý chỉnh liều thuốc.
- **`backend/tests/test_llm_providers.py` (+1 test mới):**
  - `test_groq_auto_model_fails_over_to_secondary_on_rate_limit`: xác nhận failover tự động trong `GroqProvider` sang model kế tiếp khi model chính bị `429 rate_limited`, dùng `_MODEL_COOLDOWNS` tách biệt.

---

## 5. Pha 3 & Pha 5 – Bảng Đo Chuẩn Trước / Sau (T1–T6)

*Phương pháp phân vị:* Nội suy tuyến tính khớp chính xác `benchmarks/run_benchmarks.py:percentile()`. Dữ liệu gốc được ghi nối tiếp (không ghi đè) trong `benchmarks/*.csv`.

| Chỉ số | Mục tiêu | Đường cơ sở (`baseline_20261216`) | Sau cải tiến (`after_20261216` / `after_final_20261216`) | Đạt mục tiêu? (cả hai đầu khoảng) | Cỡ mẫu & Điều kiện đo | Ghi chú |
|---|---|---|---|---|---|---|
| **T1** Nhận diện món (`mAP@0.5`) | **≥ 80%** | `không đo được` | `không đo được` | **Chưa đo được** | `n = 0` ảnh bbox giữ riêng; `leakage_check = not_possible_empty_test_set` | Thiếu tập ảnh test giữ riêng có bbox cho 57 lớp. Xem Mục 8. |
| **T2** Sai số calo (`MAE %`) | **≤ 15%** (tốt) / **≤ 20%** (tối thiểu) | `không đo được` | `không đo được` | **≤ 15%: Chưa đo được** / **≤ 20%: Chưa đo được** | `n = 0` bữa ăn cân khối lượng thật (`portion_ground_truth = 0`) | Không dùng dự đoán tự sinh làm ground truth. Xem Mục 8. |
| **T3** Khớp chuyên gia | **≥ 90%** (tốt) / **≥ 85%** (tối thiểu) | Chuyên gia thật: `0/30` (`không đo được`). Proxy KB (`PROXY_KHONG_PHAI_CHUYEN_GIA`): `30/30 (100,0%)` | Chuyên gia thật: `0/30` (`không đo được`). Proxy KB (`PROXY_KHONG_PHAI_CHUYEN_GIA`): `30/30 (100,0%)` | **≥ 90%: Chưa đo được** / **≥ 85%: Chưa đo được** *(Proxy ≠ chuyên gia)* | 30 kịch bản phân tầng (`benchmarks/t3_expert_review_template.csv`) phủ 4 bệnh, 8 dị nguyên, đa bệnh và ca biên thiếu natri | Chờ chuyên gia dinh dưỡng điền cột `expert_agrees_1_or_0` rồi chạy `benchmarks/score_t3_expert.py`. |
| **T4** Thực đơn thỏa ràng buộc cứng | **100%** | **92/100 (92,0%)** — `0` rò dị nguyên, **`2` canh > 450 g**, **`6` lặp trưa–tối**, `3` từ chối (`2` từ chối oan) | **100/100 (100,0%)** — `0` rò dị nguyên, **`0` canh > 450 g**, **`0` lặp trưa–tối**, `0` vi phạm khác (`after_final_20261216`) | **ĐẠT (100%)** | `n = 100` (80 thực đơn 1 ngày phân tầng + ngẫu nhiên seed `2026` + 20 bữa hộ gia đình) | Xác minh lặp lại ổn định trên cả 2 lần đo `after_20261216` và `after_final_20261216`. |
| **T5** Thời gian sinh thực đơn **1 ngày** | **P95 ≤ 3.000 ms** | Cold: `2.112,39 ms` · Warm `P50 = 28,28 ms`, `P95 = 66,37 ms`, `P99 = 2.751,69 ms`, **`max = 5.307,18 ms`**, `rejected = 2` | Cold: **`200,65 ms`** · Warm `P50 = 29,39 ms`, **`P95 = 52,53 ms`**, `P99 = 109,50 ms`, **`max = 116,55 ms`**, **`rejected = 0`** (`after_final_20261216`) | **ĐẠT** (P95 = `0,053 s`, max = `0,117 s`, nhanh hơn ngưỡng 3 s hơn 25 lần) | `n = 50` lần warm + 1 lần cold trên 7 cấu hình nặng (4 bệnh, 8 dị nguyên, mềm + THA); `algo_kb_ms = 100%`, `llm_ms = 0` | Loại bỏ hoàn toàn đuôi trễ > 5 giây (`max` giảm **97,8%** từ `5.307 ms` → `117 ms`) và 2 ca từ chối oan. |
| **T6a** E2E HTTP: Chụp → Vision → Xác nhận → Giải thích (RAG+LLM) | **P95 < 6.000 ms** *(không chỉ nhờ fallback)* | Tổng: `P50 = 795,09 ms`, `P95 = 2.196,39 ms`, `max = 2.894,31 ms`. **LLM thật (`13/50 = 26%`):** `P50 = 1.915,30 ms`, **`P95 = 2.860,76 ms`**. Fallback: `37/50 (74%)`. Lỗi HTTP/429: `0`. | Tổng: `P50 = 1.403,83 ms`, **`P95 = 2.565,89 ms`**, `max = 3.074,17 ms`. **LLM thật (`21/50 = 42%`):** `P50 = 2.018,27 ms`, **`P95 = 2.721,50 ms`**. Fallback: `29/50 (58%)`. Lỗi HTTP/429: `0`. | **ĐẠT về độ trễ (< 6 s trên cả P95 tổng và P95 LLM thật)** *(lưu ý tỷ lệ fallback 58% do Groq free-tier 8.000 TPM)* | `n = 50` qua HTTP thật tới `127.0.0.1:8000` (MySQL dev + YOLO/FoodCNNv2 thật + Groq thật), giãn nhịp `2,2 s` (baseline) / `5,5 s` (after), warm-up trước khi đo | Phân rã P95 sau cải tiến: Vision `588,37 ms` · Xác nhận/DB `60,97 ms` · Giải thích (tổng `2.004,53 ms`; riêng LLM thật `2.195,75 ms`, giảm `118,5 ms` so với baseline `2.314,29 ms`). |
| **T6b** E2E HTTP: Thực đơn 1 ngày (`POST /menu-plans/generate`) | **P95 < 6.000 ms** | `P50 = 64,81 ms`, `P95 = 84,91 ms`, `P99 = 91,40 ms`, `max = 92,05 ms`, `0` lỗi | `P50 = 62,50 ms`, **`P95 = 85,52 ms`**, `P99 = 106,64 ms`, `max = 123,86 ms`, `0` lỗi | **ĐẠT** (`0,086 s < 6 s`) | `n = 50` qua HTTP thật tới `127.0.0.1:8000` + MySQL dev, `generated_by = catalog` | Đã tách hoàn toàn bước sinh thực đơn khỏi LLM để đảm bảo phản hồi dưới 0,15 giây. |

> **Ghi chú minh bạch về T6 (tỷ lệ fallback Groq):** Trên gói Groq miễn phí (`openai/gpt-oss-120b`: `8.000 TPM`, `100 RPD`), mỗi lượt gọi RAG+LLM tiêu thụ ~1.100–1.500 token nên tốc độ bền vững tối đa chỉ đạt ~5–7 request/phút. Trong benchmark liên tục 50 lượt (`pace = 5,5 s`), dù đã rút gọn ngữ cảnh để nâng tỷ lệ LLM thật từ `26%` lên `42%`, vẫn có `58%` request tự động fallback sang KB (`template`) khi chạm 8.000 TPM để không trả lỗi `500`/`429` cho người dùng. Sau bước cải tiến failover tự động sang `openai/gpt-oss-20b` (hạn mức độc lập `8.000 TPM / 100 RPD`), tổng năng lực miễn phí tăng gấp đôi lên `16.000 TPM / 200 RPD` và lượt `e2e_live` 6/6 đã chạy thực tế thành công hoàn toàn bằng LLM thật ngay sau khi `120b` hết hạn mức ngày.

---

## 6. Pha 4 – Các Lỗi Thật Đã Sửa, Nhật Ký Cải Tiến & Dọn Mã Thừa An Toàn

### 6.1 Lỗi thật đã phát hiện (có bằng chứng) và sửa gốc
1. **Lỗi vượt trần canh `450 g` trong gợi ý bữa ăn hộ gia đình (`backend/app/services/household_meal_service.py`):**
   - *Bằng chứng:* Trong lượt đo `baseline_20261216`, `hh_canh_soup_cap` sinh `Canh chua cá diêu hồng: 714,0 g` và `hh_infeasible_diner` sinh `Canh khổ qua nhồi thịt: 581,0 g`. Nguyên nhân do logic cũ dùng `max(grams, SOUP_CAP_G)` (tạo sàn thay vì trần) và chỉ áp dụng cho món có `kcal <= 60 / 100 g`.
   - *Sửa gốc:* Thêm `_is_soupy(dish)` nhận diện mọi món canh/súp/lẩu/cháo và đặt trần cứng `min(grams, SOUP_CAP_G)` (`450,0 g`), giữ trần bát `≤ 650,0 g`. Bảo vệ bằng `test_t4_household_soup_cap_and_infeasible_rejection`.
   - *Tác động:* Vi phạm canh `> 450 g` giảm từ `2/100` → **`0/100`**.
2. **Lỗi lặp món trưa–tối, thiếu trần canh và bế tắc quay lui gây trễ > 5 s trong thực đơn 1 ngày (`backend/app/services/menu_plan_service.py`):**
   - *Bằng chứng:* Trong `baseline_20261216`, có `6/100` ca lặp món giữa bữa trưa và bữa tối (*Khoai lang luộc*, *Đậu phụ luộc*, *Thịt kho trứng*, *Nui luộc*, *Trứng gà luộc*); lượt T5 gặp `cold = 2.112,39 ms`, `max = 5.307,18 ms`, và `2` ca bị từ chối oan (`warm_039`, `cold_000`) dù tổ hợp hợp lệ tồn tại.
   - *Sửa gốc:* Thêm `_is_soupy_dish` chặn trần `≤ 450 g` trong `_portion_for_energy`; bật khử lặp nghiêm ngặt giữa trưa–tối (`enforce_no_ld_repeat`) khi tập ứng viên đủ lớn (`len(candidates) > lunch_count + dinner_count`); sắp xếp layout từ nhỏ đến lớn; thêm giới hạn nhánh thích ứng (`branch_limit = 8` ở tầng sâu) và heuristic ưu tiên ứng viên giảm áp lực natri/carb (`rule_pressure`).
   - *Thử nghiệm đã hoàn tác / điều chỉnh:* Khi thử đưa `row["food_id"] in chosen_ids` lên trước điểm ẩm thực/lâm sàng trong `candidate_order`, test hợp đồng `backend/tests/test_daily_menus_api.py:190` (fixture tổng hợp 6 món) bị lệch năng lượng (`2112,36 != 2100 ± 1`). Đã hoàn tác thứ tự ưu tiên đó về vị trí tie-breaker ban đầu, giữ nguyên `enforce_no_ld_repeat` cho catalog thật → `test_daily_menus_api.py` đạt `4/4`, T4 giữ `100/100` và T5 cải thiện thêm (`P95 = 52,53 ms`, `max = 116,55 ms`).
   - *Tác động:* T4 tăng `92%` → **`100%`**; T5 `cold` giảm `2.112 ms` → **`201 ms` (-90,5%)**, `max` giảm `5.307 ms` → **`117 ms` (-97,8%)**, `rejected` giảm `2` → **`0`**.
3. **Tối ưu ngữ cảnh gửi LLM không làm mất dữ liệu API (`backend/app/services/meal_guidance.py`, `backend/app/services/local_explanation.py`):**
   - *Lý do:* Payload `clinicalOverview` gửi vào prompt trước đây lặp nhiều thẻ cảnh báo tương tự nhau và nhồi quá nhiều chunk RAG, làm tăng tiêu thụ token trên gói Groq 8.000 TPM.
   - *Thay đổi:* Gửi phiên bản `clinicalOverview` đã khử trùng lặp và giới hạn `limit = 4` chunk RAG trọng tâm vào prompt LLM, đồng thời **giữ nguyên toàn bộ `clinicalOverview` đầy đủ trong phản hồi HTTP** và không thay đổi bất kỳ luật nào trong `llm_guardrails.py`.
   - *Tác động:* Tỷ lệ request trả bằng LLM thật tăng từ `26%` → `42%` (+16 điểm %); độ trễ P95 của khâu giải thích LLM thật giảm `2.314,29 ms` → `2.195,75 ms`; P95 tổng của các lượt LLM thật giảm `2.860,76 ms` → `2.721,50 ms`.
4. **Chuyển mạch tự động giữa các model Groq khi gặp `429 rate_limited` (`backend/app/services/llm_providers.py`, `backend/tests/test_llm_providers.py`):**
   - *Bằng chứng:* Sau khi hai lượt benchmark 50 request làm `openai/gpt-oss-120b` chạm hạn mức ngày `100 RPD`, `GroqProvider` bị ghim cố định vào `120b` và rơi hoàn toàn về `template` (khiến `e2e_live` lỗi 3/6 ca kiểm tra LLM sống) dù `openai/gpt-oss-20b` cùng tài khoản vẫn còn hạn mức.
   - *Sửa gốc:* Theo dõi cooldown riêng theo từng model (`_MODEL_COOLDOWNS`), tự động xoay sang model khả dụng kế tiếp trong `GROQ_AUTO_MODELS` khi gặp `rate_limited`. Bảo vệ bằng `test_groq_auto_model_fails_over_to_secondary_on_rate_limit`.
   - *Tác động:* Nhân đôi năng lực Groq miễn phí (`200 RPD / 16.000 TPM`), khôi phục `e2e_live` đạt `6/6`.

### 6.2 Dọn mã thừa và thư mục dư an toàn (kèm xác minh không hồi quy)
Theo yêu cầu rà soát từ các đơn vị nhỏ nhất và loại bỏ thành phần thật sự dư thừa:
- **Đã xóa sau khi xác minh `0` tham chiếu trong toàn bộ repo:**
  - `frontend/src/components/FoodArt.jsx`
  - `frontend/src/components/Ui.jsx`
  - `frontend/src/features/meal_capture/MedicalAdvicePanel.jsx` (đã hợp nhất vào `CapturePage.jsx` + `NutritionFacts.jsx`)
  - `frontend/src/state/AppContext.jsx` và `frontend/src/state/context.js` (cùng thư mục rỗng `frontend/src/state/`)
  - `frontend/src/styles/warm-bridge.css` (530 dòng CSS cũ không import ở bất kỳ file nào)
  - Thư mục untracked dư thừa ở root: `runs/` (114 thư mục rỗng `detect/predict*` do YOLO sinh khi chạy thử trước đây) và `Ultralytics/` (rỗng).
- **Đã rà soát và GIỮ LẠI (không xóa vì vẫn còn giá trị sử dụng/kiểm thử):**
  - `backend/app/local_llm.py`: tiện ích CLI được tài liệu hóa trong `backend/README.md`.
  - `backend/app/services/rule_engine.py`: vẫn được kiểm thử trực tiếp trong `backend/tests/test_e2e_unit.py`.
- **Xác minh sau khi xóa:** `npm test` (`52/52`), `npm run build` (`89 modules`), `proxy_security` (`26/26`), `e2e_browser` (`28/28`), `e2e_live` (`6/6`), và toàn bộ `31/31` ô Testing Console đều **Đạt** → **không cần rollback**.

---

## 7. Pha 5 – Đối chiếu Kiểm thử & Testing Console Trước / Sau

- **Kiểm tra độc lập sau Pha 5:**
  - `ruff check backend/`: `0` lỗi (Pha 0: `0`).
  - `python ai/src/rag/vietfood_kb.py validate`: hợp lệ (`335` món, `43` chunks, `57` lớp).
  - `pytest ai/tests -q`: `54 passed, 2 skipped` (trong console `ai_contract_ci`: `56 passed, 0 failed, 0 skipped`).
  - `npm test`: `52 passed, 0 failed, 0 skipped`; `npm run build`: thành công (`89 modules`).
  - `git grep -n "/internal/testing" frontend/src`: `0` kết quả.
- **Testing Console (`target=all`):**
  - **Trước (Pha 0 – `4ae8a5d2a58d4c2fa1d62c13f4949aff`):** `31/31 Đạt`, `384,6 s` (`benchmarks/baseline_phase0_console.json`).
  - **Sau (Pha 5 – `db7b62ac215c467c8c8709ca6ece3ead`):** **`31/31 Đạt`**, **`378,3 s`** (`benchmarks/after_phase5_console.json`).
  - **Khác biệt duy nhất về số test:** `backend_mysql` tăng từ **`312 passed`** → **`321 passed, 0 failed, 0 skipped`** (+9 test mới). Mọi ô còn lại giữ nguyên 100% `Đạt` với `0` test bị xóa, hạ ngưỡng hay chuyển sang `skip`:
    - `kb_validate`, `ruff_backend`, `mysql_migration`, `linux_image`, `fe_build`: `Đạt` → `Đạt`
    - `vietfood_schema` (`2/2`), `kb_integrity_sha256` (`1/1`), `allergen_invariants` (`2/2`), `nutrient_invariants` (`4/4`), `ai_contract_ci` (`56/56`), `vision_contract` (`11/11`), `vision_local_yolo` (`1/1`), `vision_http_providers` (`12/12`), `class_to_kb_mapping` (`1/1`), `continuous_learning` (`2/2`), `clinical_index` (`3/3`), `medical_advice_scope` (`2/2`), `llm_guardrails` (`3/3`), `nutrition_math` (`3/3`), `allergen_leakage` (`7/7`), `household_meal` (`6/6`), `menu_plans` (`4/4`), `api_contracts` (`47/47`), `auth_consent` (`33/33`), `upload_security` (`5/5`), `meal_flow_api` (`1/1`), `proxy_security` (`26/26`), `fe_unit` (`52/52`), `e2e_browser` (`28/28`), `e2e_live` (`6/6`): tất cả `0` lỗi, `0` bỏ qua.

---

## 8. Việc Cần Người Dùng / Chuyên Gia Thực Hiện & Rủi Ro

### 8.1 Việc cần người dùng / chuyên gia để hoàn tất T1, T2, T3 và nâng ổn định T6
1. **Để đo và tối ưu T1 (`mAP@0.5 ≥ 80%`):**
   - Thu thập và gán nhãn bounding box cho một **tập kiểm thử giữ riêng (held-out)** gồm ít nhất 300–600 ảnh thực tế (tối thiểu 5–10 ảnh/lớp phủ đủ **57 lớp hỗ trợ**, tối đa 1–2 món/ảnh phù hợp khuyến cáo UI), lưu vào `data/continuous_learning/reference/images/test` + `labels/test`.
   - Kiểm tra perceptual hash để bảo đảm không trùng tập train/val trước khi chạy `ultralytics val` và phân tích các lớp AP yếu. Nếu cần huấn luyện lại model sau khi đo, cần GPU và xác nhận của người dùng.
2. **Để đo và tối ưu T2 (`MAE % ≤ 15–20%`):**
   - Xây dựng tập **bữa ăn có cân khối lượng gram thật** (tối thiểu 50–100 bữa / món thuộc 57 lớp, cân từng món trước khi ăn và chụp ảnh) lưu vào `data/portion_ground_truth/`, kèm `vietfood_food_id` và `ground_truth_weight_g`.
   - Khi có tập này, tách nguồn lỗi giữa nhận diện sai món vs ước lượng khẩu phần FoodCNNv2 để hiệu chỉnh hồi quy khẩu phần (`portion_regression.jsonl`).
3. **Để nghiệm thu T3 (`Khớp chuyên gia ≥ 85–90%`):**
   - Chuyển tệp `benchmarks/t3_expert_review_template.csv` (30 kịch bản phân tầng đã sinh sẵn đầu ra hệ thống và nguồn lâm sàng) cho **chuyên gia dinh dưỡng / bác sĩ lâm sàng thật** chấm cột `expert_agrees_1_or_0` (`1` hoặc `0`), `expert_expected_advice` và `expert_notes`.
   - Chạy lệnh:
     ```bash
     .\backend\.venv\Scripts\python.exe benchmarks\score_t3_expert.py benchmarks\t3_expert_review_template.csv
     ```
     để nhận tỷ lệ khớp chính thức và đối chiếu cả hai đầu `≥ 85%` và `≥ 90%`.
4. **Để giảm tỷ lệ fallback LLM ở T6 trong môi trường tải cao:**
   - Gói Groq miễn phí hiện giới hạn `8.000 TPM / 100 RPD` mỗi model (đã tăng lên tổng `16.000 TPM / 200 RPD` nhờ failover `120b → 20b`). Để triển khai nhiều người dùng đồng thời mà tỷ lệ fallback `< 5%`, cần nâng hạn mức Groq (Developer tier) hoặc bổ sung máy chủ inference riêng.

### 8.2 Giả định & Rủi ro còn lại
- **Rủi ro dữ liệu nguồn:** `NIN_F_15032` (*Bánh trôi*) giữ `riboflavin = 81.0` theo tệp gốc để không phá SHA-256; cần rà soát nếu sau này mở rộng quy tắc liên quan vitamin B2.
- **Rủi ro hiệu năng T6 theo mạng & quota:** Độ trễ Groq phụ thuộc định tuyến mạng từ máy chủ tới API Groq và hạn mức gói miễn phí; kết quả `P95 LLM thật = 2.721,50 ms` phản ánh điều kiện mạng tại thời điểm đo (`2026-12-16`).
- **Rủi ro ước lượng khẩu phần (`unvalidated_estimate`):** FoodCNNv2 chưa được kiểm định trên tập cân gram thật, vì vậy UI vẫn bắt buộc hiển thị cho người dùng xác nhận/điều chỉnh gram trước khi tính dinh dưỡng cuối cùng.

