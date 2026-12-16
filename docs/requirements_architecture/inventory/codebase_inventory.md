# Bảng Kiểm Kê Hiện Trạng Hệ Thống NutriPlan (Có Bằng Chứng Mã Nguồn)

- **Ngày kiểm kê:** 2026-12-16
- **Nhánh Git / Commit tham chiếu:** `VAnh` (`986a59f`)
- **Nguyên tắc:** Mọi thông số dưới đây được rút trực tiếp từ mã nguồn, DDL SQL, tệp dữ liệu KB, tệp cấu hình và log benchmark trong kho lưu trữ. Tuyệt đối không ghi giá trị bí mật (chỉ ghi tên biến môi trường).

---

## 1. Kiến trúc tổng thể thực tế
NutriPlan được hiện thực theo mô hình **Modular Monolith (Backend FastAPI)** kết hợp **SPA Frontend (React 18 + Vite + Serverless/Dev Proxy)**, **dịch vụ Vision tùy chọn tách riêng qua HTTP hoặc nạp nội bộ in-process**, **CSDL quan hệ MySQL 8.4**, **kho tri thức tệp phẳng VietFood KB**, và **nhà cung cấp LLM bên ngoài (Groq / Gemini) có dự phòng cục bộ (`llama.cpp`) + mẫu KB**.
*(Lưu ý: Hệ thống KHÔNG phải kiến trúc Microservices độc lập cho từng nghiệp vụ.)*

---

## 2. Giao diện người dùng (Frontend — `frontend/`)
- **Công nghệ:** React `18.3.1`, React Router `7.18.5`, Vite `8.3.5`, CSS thuần theo Design Tokens (`tokens.css`, `components.css`, `meal-flow.css`, `fe03-integration.css`, `accessibility.css`), font tự host WOFF2 (`DM Sans`, `Lora` hỗ trợ đầy đủ tiếng Việt). **Không dùng Tailwind CSS, chưa có PWA (`manifest.json` / Service Worker).**
- **Định tuyến (`frontend/src/App.jsx`):**
  - Công khai: `/welcome` (`LandingPage`), `/dang-nhap` (`LoginPage`), `/dang-ky` (`RegisterPage`), `/dieu-khoan` (`TermsPage`).
  - Cần đăng nhập (`<Protected>`): `/` (`HomePage`), `/gia-dinh`, `/gia-dinh/:memberId` (`FamilyPage`), `/demo` (`ComponentsDemo`).
  - Cần có ≥1 thành viên (`<RequireMembers>`): `/chup-bua-an` (`CapturePage`), `/thuc-don` (`TodayMealsPage` gồm `MenuPage` + `HouseholdMealPage`), `/nhat-ky` (`DiaryPage`).
- **Bảo vệ Proxy & Bảo mật FE:**
  - `frontend/vite.config.js`: ép `VITE_API_URL`/`VITE_API_BASE_URL === "/api"` khi build production, cấm mọi `VITE_*` chứa `TOKEN|SECRET|PASSWORD|DATABASE|API_KEY`, chặn `/api/internal/testing/*` ở dev proxy.
  - `frontend/server/api-proxy.js` & `frontend/vercel.json`: CSP nghiêm ngặt (`frame-ancestors 'none'`), allowlist 31 mẫu route, chặn `/internal/testing/*` (`404 PROXY_ROUTE_DENIED`), giới hạn 64 KiB JSON / 4 MiB upload ảnh (bật qua `ENABLE_VISION_UPLOAD=1` + Bearer), gắn `X-NutriPlan-Staging-Token` phía server, chặn redirect 3xx và phản xạ token.
- **Đặc điểm HCI thực tế:**
  - Cỡ chữ nền `--fs-base: 1.125rem` (18 px), điều khiển chính `--control-h: 48px` (`.button`, `.btn`, `.chip` ≥ 48 px); một số nút phụ (`nav__link`, `text-button`, `.meal-flow button`, nút xóa ảnh) ở mức 30–44 px.
  - Breakpoints theo hướng **desktop-first (`max-width`)**: `1180 / 1100 / 900 / 600 / 480 / 430 / 380 / 350 px`.
  - Hỗ trợ bàn phím đầy đủ cho modal (`Modal` bẫy focus + Escape), skip-link `#main-content`, `:focus-visible` 3px, `prefers-reduced-motion`, và vẽ khung bbox bằng 3 cách (kéo chuột / nhấp 2 góc / phím mũi tên + Enter).
  - Không có `@media print` CSS; in thực đơn thông qua tệp PDF cỡ chữ lớn (`fontScale=large`) sinh từ backend.
  - **Không hiển thị** Testing Console (`/internal/testing/*`) và **không hiển thị** UI chấm sao học liên tục (`/vision-feedback`).

---

## 3. Backend API, Services & Bảo mật (`backend/app/`)
- **Entrypoint (`backend/app/main.py`):** 79 route (70 route ứng dụng + 9 route Testing Console nội bộ) qua 15 tệp router / 16 lệnh `include_router` (xem `endpoints_inventory.csv`). Middleware theo thứ tự ngoài → trong: `StagingAccessMiddleware` → `CORSMiddleware` → `RequestLimitMiddleware` (tối đa `MAX_REQUEST_BYTES`, mặc định 42 MiB).
- **Xác thực & Đồng ý (`auth_service.py`, `passwords.py`, `session_service.py`, `consent_service.py`):**
  - Mật khẩu ≥12 ký tự, băm `PBKDF2-HMAC-SHA256` 600.000 vòng, khóa 15 phút sau 5 lần sai (`429 + Retry-After`), token 32-byte lưu dạng SHA-256 (TTL 24 giờ).
  - 4 loại đồng ý opt-in (`policyVersion = "0.1"`): `store_health_profile`, `send_image_to_ai_provider`, `llm_explanation`, `usage_analytics` có bảng lịch sử `CONSENT_HISTORY`.
- **Phân tích bữa ăn & Vision (`meal_service.py`, `vision_service.py`, `vietfood.py`, `nutrition_service.py`):**
  - Tải 1–5 ảnh/bữa (≤8 MiB/ảnh ở BE, ≤3 MiB/ảnh ở FE), kiểm tra magic-bytes JPEG/PNG/WebP, lưu SHA-256 `image_digests`.
  - 4 chế độ `VISION_PROVIDER`: `unavailable` (mặc định), `vietfood` (YOLO11m + FoodCNNv2 in-process CPU), `http` (gọi dịch vụ Vision qua `vietfood-v1` hoặc `detections`, `NoRedirect`, hỗ trợ `VISION_HTTP_FALLBACK_LOCAL=true` tự hạ timeout còn ≤8s và fallback cục bộ), `mock` (chỉ dev/test/demo).
  - Tính dinh dưỡng xác định 100% (11 chỉ số lõi + `extraNutrients`); giữ nguyên `None` cho dữ liệu thiếu (`missing_nutrients`), không cộng thành `0`.
  - Lưu snapshot phiên bản vào `MEAL_REVISION_HISTORY` (BE có `POST /meals/{id}/undo` hoàn tác 1–5 bước; FE chưa có nút gọi).
- **RAG, LLM, Guardrails & Rule Engine (`vietfood.py`, `llm_providers.py`, `llm_guardrails.py`, `llm_privacy.py`, `meal_guidance.py`, `medical_advice.py`, `rules_service.py`):**
  - **RAG:** Chỉ mục ngược IDF trong bộ nhớ trên `clinical_kb.json` (55 chunks), cache LRU 256 mục, tự động xóa cache khi `mtime_ns + size` của 9 tệp KB thay đổi (debounce 0,25s). Loại trừ chunk bệnh lý người lớn khi `age < 18`.
  - **LLM Router (`llm_providers.py`):** Thứ tự ưu tiên mặc định `groq → gemini → local` (`127.0.0.1:8081`). `GroqProvider` tự động khám phá và chuyển mạch `openai/gpt-oss-120b → openai/gpt-oss-20b` khi gặp `429` (`_MODEL_COOLDOWNS`). Circuit breaker mở sau 2 lỗi (hoặc ngay lập tức với 401/403), ngân sách timeout ≤24s, cache LRU 128 mục (TTL 90s) gắn `kb_revision`.
  - **Bảo vệ quyền riêng tư (`llm_privacy.py`):** Loại bỏ 31 trường PII/ID và che mẫu email, SĐT VN, địa chỉ, token (`Bearer`, `gsk_`, `AIza`, `sk-`) trước khi gửi LLM.
  - **Guardrails hậu sinh (`llm_guardrails.py`):** 6 luật kiểm tra bắt buộc (schema/trích dẫn, đối chiếu mọi con số trong dung sai ±2%, trung thực dữ liệu thiếu, cấm kê đơn/chỉnh thuốc/chẩn đoán/cam đoan an toàn 100%, phạm vi thai kỳ & chống lộ ID nội bộ, giới hạn số từ). Nếu vi phạm → tự động hoàn nguyên sang mẫu KB có nguồn (`generatedBy = "template"`).
- **Đề xuất thực đơn (`menu_plan_service.py`, `household_meal_service.py`):**
  - Thực đơn cá nhân **1 ngày** (`MenuGenerateInput.days: Literal[1] = 1`): tìm kiếm có định cỡ khẩu phần + quay lui có cắt nhánh (`MAX_SEARCH_NODES = 8000`, chia tỷ lệ sáng 35% / trưa 40% / tối 25%), điểm mềm `0.40 calo + 0.20 đa dạng + 0.15 cân bằng nhóm + 0.15 sở thích + 0.10 dễ nấu`. Bắt buộc thỏa 100% dị nguyên (`absent_in_recipe`), kết cấu, 12 `HEALTH_RULE` đang bật (`v2026.12.1`), canh ≤450g, không lặp món trưa–tối, kcal ±5%. Hỗ trợ khóa món, đổi món, sinh lại phần chưa khóa, hoàn tác 1–5 bước, xuất PDF/HTML cỡ chữ lớn (`DejaVuSans` UTF-16BE).
  - Bữa ăn hộ gia đình (`POST /menu-plans/suggest-meal`): tính giao tập món an toàn (`shared`), hoặc tách riêng (`individual`/`partial`), định cỡ khẩu phần riêng theo từng người, kết hợp khẩu vị và lựa chọn phương án qua LLM (fallback `options[0]`).
- **Học liên tục (3 luồng backend + 1 pipeline offline):**
  1. Khoanh vùng bbox (`region_learning.py` + `visual_reviewer.py`): người dùng khoanh trên `CapturePage` → `CONTINUOUS_LEARNING_LABEL` → worker duyệt qua VLM cục bộ `127.0.0.1:8082` → xuất `continue_learning_raw.csv` & `continue_learning.csv` + JPEG bỏ EXIF.
  2. Phản hồi đánh giá sao (`continuous_learning.py`): API `GET/POST /meals/{id}/vision-feedback` → `VISION_TRAINING_SAMPLE` + xuất YOLO/JSONL (`dataset_card.json`); chưa mở UI ở FE.
  3. Xếp hạng biến thể (`vision_feedback.py`): chỉ chạy dev/test khi `VISION_FEEDBACK_ENABLED=true`, dùng LLM duyệt sau khi kết thúc phiên.
  4. Huấn luyện YOLO định kỳ offline (`ai/training/continuous_yolo.py`): hàng đợi SQLite `%LOCALAPPDATA%/NutriPlan/yolo-learning/learning.sqlite3`, cổng đánh giá `review-gold` (≥80% duyệt đúng, 0 duyệt sai), retrain khi ≥100 ảnh mới.

---

## 4. Mô hình AI/Vision & Kho dữ liệu (`ai/`, `data/`)
- **Gói mô hình (`ai/models/vietfood/`, kiểm tra SHA-256 qua `manifest.json`):**
  - **Detector:** `YOLO11m` (`food_detector.pt`, 40,62 MB, 68 lớp huấn luyện, **57 lớp đầu ra hỗ trợ**, 11 lớp loại trừ, `imgsz=640`, `conf=0.6494140625`, `nms_iou=0.7`).
  - **Ước lượng khẩu phần:** `DeepWeightCNN / FoodCNNv2` (`portion_foodcnn_v2.pt`, 1,74 MB, fine-tune từ Nutrition5k trên ảnh cắt RGB `224×224` +5% padding, không dùng vật tham chiếu, gắn nhãn `unvalidated_estimate`).
- **Dịch vụ Vision độc lập:**
  - `ai/src/vision/http_service.py` (Docker/Railway, cổng container `8000` / compose host `8001`, hỗ trợ nạp nóng từ S3/R2 Registry).
  - `ai/vision_api/app.py` (Windows local tunnel `127.0.0.1:8001`, `BoundedSemaphore(1)`, giới hạn 3 MiB / 16 MP, khóa DPAPI).
- **Kho tri thức VietFood KB (`data/knowledge_base/vietfood/data/`):**
  - `nutrition.csv` & `food_kb.json`: **335** thực phẩm (`326 DISH + 9 INGREDIENT`, `0 RECIPE`), **100% theo chuẩn `100 g`**, `0` món thiếu `energy_kcal`, `154` món thiếu `sodium_mg`, `181` thiếu `potassium_mg`, `231` thiếu `sat_fat_g`, `335` thiếu `added_sugar_g` (đều ghi tường minh trong `missing_nutrients`), kèm `102` vi chất mở rộng (`nutrient_definitions.json`) và `source_record_sha256` đối chiếu `provenance/selected_nutrition_source_records.json`.
  - `food_allergens.csv`: **2.680** dòng (`335 × 8` dị nguyên): `1.345 absent_in_recipe`, `1.148 unknown`, `107 contains`, `80 possible`.
  - `clinical_kb.json`: **55** chunks (4 bệnh `HTN`, `T2DM`, `CKD`, `CVD`, 10 chunk đồng mắc, 8 dị nguyên, dinh dưỡng chung & 6 chính sách `SYSTEM_V2`), `9` ngưỡng tham chiếu, `clinical_review_status: "not_clinically_reviewed"`.
  - `nutrition_advice.json`: **37** mục khuyến nghị có nguồn; `meal_advice_kb.json`: **6** luật giáo dục bữa ăn; `sources.json`: **22** nguồn đăng ký; `medical_alert_kb.json`: bản nháp `v3.0.0-draft.2` (`production_enabled: false`); `nutrition_estimates.json`: ước lượng tham khảo từ tài liệu cho 229 món (tách biệt khỏi số liệu đo).
  - `model_mapping.json`: 68 lớp (57 `supported_output=true`, `automatic_mapping=false`).

---

## 5. Cơ sở dữ liệu, Kiểm thử & Triển khai
- **CSDL ứng dụng:** **MySQL 8.4** (`backend/app/db/schema.sql`, **23 bảng InnoDB `utf8mb4`** — xem `tables_inventory.csv`), không dùng ORM/Alembic, quản trị schema bằng `schema_admin.py` + `migrate_e2e.py`.
- **Kiểm thử & Testing Console (`backend/app/testing/`):**
  - **5 tầng**, **6 nhóm**, **9 luồng**, **32 ô kiểm thử** (`31` ô tự động trong `target=all` + `1` ô thủ công `llm_live_smoke`), **6 cổng Release Gate**, lịch sử lưu SQLite (`tests/reports/testing-console/history.sqlite3`, tối đa 30 lượt).
  - Kết quả hồi quy mới nhất (`benchmarks/after_phase5_console.json`, 2026-12-16): **`31/31` ô Đạt** (`378,3 s`, `backend_mysql`: 321 passed, `ai_contract_ci`: 56 passed, `fe_unit`: 52 passed, `proxy_security`: 26 passed, `e2e_browser`: 28 passed, `e2e_live`: 6 passed, `linux_image`: Đạt).
  - GitHub Actions CI (`.github/workflows/ci.yml`): 3 job song song (`frontend`, `backend`, `linux-image`).
- **Triển khai:** Docker Compose 5 dịch vụ (`mysql:3308→3306`, `db-init`, `vision:8001→8000`, `backend:8000→8000`, `frontend:5173→5173`); hỗ trợ triển khai staging/prod tách biệt (Vercel SPA + Serverless Proxy → Railway FastAPI + Railway Vision + Managed MySQL).

