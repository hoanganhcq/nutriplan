# Kiểm kê API E2E và kế hoạch triển khai NutriPlan

Ứng dụng dùng đường dẫn gốc ở backend. Trình duyệt gọi qua proxy cùng nguồn tại
`/api`. [Hợp đồng OpenAPI xuất từ ứng dụng](../backend/openapi.yaml) mô tả
các endpoint đang chạy. Các phần kiểm kê bên dưới ghi lại trạng thái ở đợt đầu.

## Tính dinh dưỡng và gợi ý một bữa

- `GET /meals/{mealId}` trả gợi ý còn lại trong `recognition` khi bữa là bản
  nháp. Thêm món từ ảnh bằng `POST /meals/{mealId}/items` với `suggestionId`,
  `dishId`, `grams` và `confirmWeight: true`. Bỏ qua gợi ý bằng
  `POST /meals/{mealId}/recognition/dismiss` với mảng `suggestionIds`.
  `totals` tính từ các món đã xác nhận gram. `extraNutrients` gồm mã chỉ số,
  giá trị, đơn vị và nhãn.
- Mỗi vùng trong `recognition[].regions` và `items[].regions` có `imageIndex`
  và `bbox` theo thứ tự `[x1, y1, x2, y2]`, chuẩn hóa trong ảnh đã xoay theo EXIF.
  Gắn nhãn thủ công bằng `POST /meals/{mealId}/items` với `region`,
  `expectedRevision`, món, khẩu phần và `confirmWeight: true`. Để ước lượng
  gram trước khi lưu, gửi multipart gồm `image`, `imageIndex` và `bbox` (chuỗi JSON)
  đến `POST /meals/{mealId}/portion-estimate`. API đối chiếu SHA-256 của tệp
  với bản nháp. `imageDigests` cho phép trình duyệt đối chiếu khi chọn lại ảnh gốc.
- `POST /meals/{mealId}/explain` nhận `{"memberId":3,"mealRevision":2,"maxWords":120}`.
  Phản hồi gồm `advice` với `adviceId`, nội dung, mức lưu ý và nguồn có vị trí
  tham chiếu. `generatedBy` là `llm` hoặc `template`. Nếu bản nháp đã đổi
  revision, tải lại bữa trước khi gửi yêu cầu mới.
- `POST /menu-plans/suggest-meal` nhận
  `{"householdId":1,"mealType":"lunch","members":[{"memberId":3,"tastes":["sour","spicy"]}]}`.
  Loại bữa nhận `breakfast`, `lunch`, `dinner` hoặc `snack`. Vị nhận
  `sour`, `spicy`, `sweet`, `salty` và `bitter`. Kết quả có `date`
  theo giờ Việt Nam, các món và tổng theo thành viên, `totals` của nhóm,
  trạng thái `shared`, `individual`, `partial` hoặc `unavailable`, và
  lý do cụ thể nếu một thành viên chưa có phương án.

## Các tệp đã thay đổi

- Tệp hiện có: `backend/.env.example`, `backend/pyproject.toml`, `backend/app/main.py`, `backend/app/core/config.py`, `backend/app/db/schema.sql`, `backend/app/repositories/member_repository.py`, `backend/app/services/profile_service.py`, `backend/app/schemas/error.py`.
- Cơ sở dữ liệu và repository mới: `backend/app/db/migrate_e2e.py`; `backend/app/repositories/{assessment,consent,dish,meal,menu_plan,rule}_repository.py`.
- Router mới: `backend/app/routers/{consents,dishes,meals,members,menu_plans}.py`.
- Service mới: `backend/app/services/{assessment,consent,dish,meal,member,menu_plan,nutrition,vision}_service.py`, `backend/app/services/ownership.py` và `backend/app/services/rule_engine.py`.
- Schema và kiểm thử mới: `backend/app/schemas/e2e.py`, `backend/tests/conftest.py`, `backend/tests/test_e2e_api.py`, `backend/tests/test_e2e_unit.py`.
- Tài liệu bàn giao mới: `docs/API_E2E.md` và `docs/E2E_TESTING.md`.

| API | Trạng thái khi kiểm kê | Tệp đã có | Công việc |
|---|---|---|---|
| POST /sessions | Đã có | `backend/app/routers/sessions.py` | Giữ nguyên hợp đồng token |
| POST /households | Đã có | `backend/app/routers/households.py` | Giữ kiểm tra quyền sở hữu |
| GET /consents | Chưa có | — | Thêm trạng thái đồng ý theo phiên bản |
| PUT /consents | Chưa có | — | Thêm lịch sử đồng ý và kiểm tra quyền |
| POST /members | Chưa có; đã có POST lồng theo đường dẫn cũ | `backend/app/routers/households.py` | Thêm giao diện camelCase, BMI và kiểm tra đồng ý |
| GET /members | Chưa có; đã có GET hồ sơ theo đường dẫn cũ | `backend/app/routers/profiles.py` | Liệt kê trong phạm vi hộ gia đình |
| GET /dishes | Chưa có; đã có bảng `FOOD_ITEM` | `backend/app/db/schema.sql` | Tìm kiếm danh mục MySQL |
| POST /meals/analyze | Chưa có | — | Kiểm tra ảnh, kết nối dịch vụ nhận diện, lưu bản nháp |
| GET /meals/{mealId} | Chưa có | — | Xem chi tiết có kiểm tra quyền sở hữu |
| PATCH /meals/{mealId}/items/{itemId} | Chưa có | — | Tính lại, tăng phiên bản, vô hiệu đánh giá cũ |
| POST /meals/{mealId}/assessments | Chưa có | — | Đánh giá bằng quy tắc đã xác minh |
| POST /meals/{mealId}/confirm | Chưa có | — | Xác nhận trong một giao dịch |
| GET /meals | Chưa có | — | Nhật ký thuộc phiên hiện tại |
| POST /menu-plans/generate | Chưa có | — | Sinh thực đơn một ngày có xét ràng buộc |
| GET /menu-plans/{planId} | Chưa có | — | Đọc thực đơn đã lưu và kiểm tra quyền |
| GET /health | Đã có | `backend/app/routers/health.py` | Trả trạng thái các thành phần và HTTP 503 khi DB lỗi; xem [API nhóm H](./SYSTEM_SUPPORT_API.md) |

## Kết quả kiểm kê

- `backend/app/db/schema.sql` dùng các bảng `MEMBER`, `FOOD_ITEM`, `MEAL`, `MEAL_ITEM`, `ASSESSMENT`, `MENU_PLAN` và `MENU_ITEM`. Cần mở rộng các bảng này, không đổi tên.
- `get_db` quản lý giao dịch theo request: commit khi thành công và rollback khi có ngoại lệ. Repository không tự commit.
- Các API cũ `/profiles` và `/households/{id}/members` hiện lưu dữ liệu sức khỏe mà chưa kiểm tra sự đồng ý. API `/members` mới yêu cầu đồng ý; việc đổi hành vi API cũ cần một quyết định riêng về tương thích.
- Database `nutriplan` hiện chỉ dùng cho phát triển, kiểm thử và demo. Các test tích hợp dùng giao dịch rollback trên chính database này; pytest không tự reset schema hoặc dữ liệu.
- Không tìm thấy tài liệu riêng có tên “Tài liệu API Backend – Hệ thống AI phân tích bữa ăn và đề xuất thực đơn cá nhân hoá”. Những chi tiết request/response ngoài nội dung người dùng cung cấp vẫn chưa được xác nhận.

## Các giai đoạn

1. Thêm migration MySQL chỉ bổ sung dữ liệu và các API nền tảng: sự đồng ý, thành viên, món ăn.
2. Thêm luồng dinh dưỡng, nhận diện ảnh, bữa ăn và đánh giá.
3. Thêm sinh thực đơn một ngày; từ chối tạo khi không đủ bằng chứng cho ràng buộc bắt buộc.
4. Kiểm tra API, cách ly cơ sở dữ liệu, OpenAPI và ghi rõ giới hạn thực tế.

Cần đối chiếu migration với schema của cơ sở dữ liệu đích trước khi áp dụng. Migration không xóa hay ghi đè bản ghi hiện có.

## Bảng kiểm kê API của đợt trước

Tất cả đường dẫn dưới đây là đường dẫn gốc. `POST /sessions` và `POST /households` giữ cấu trúc phản hồi cũ. `GET /health` dùng cấu trúc nhóm H với `services`, `version`, `rulesetVersion`. Phản hồi thành công của API mới dùng `{"data": ...}`; danh sách món ăn và nhật ký có `meta.nextCursor`. Các trường JSON mới dùng camelCase.

| API | Trạng thái | Ghi chú |
|---|---|---|
| POST /sessions | Đã có (Existing) | Trả Bearer token trong `token` |
| POST /households | Đã có (Existing) | Yêu cầu Bearer token |
| GET /consents | Một phần (Partial) | Đã có mã; chờ migration và kiểm thử DB; tham số `householdId` |
| PUT /consents | Một phần (Partial) | Đã có mã; chờ migration và kiểm thử DB |
| POST /members | Một phần (Partial) | Đã có mã; yêu cầu `store_health_profile` |
| GET /members | Một phần (Partial) | Đã có mã; tham số `householdId` |
| GET /dishes | Một phần (Partial) | Đã có mã; danh mục hiện trống |
| POST /meals/analyze | Một phần (Partial) | Bộ kết nối HTTP cần nhà cung cấp; mock chỉ dùng rõ ràng trong demo |
| GET /meals/{mealId} | Một phần (Partial) | Đã có mã và kiểm tra quyền; chờ kiểm thử DB |
| PATCH /meals/{mealId}/items/{itemId} | Một phần (Partial) | Đã có mã; chỉ sửa bản nháp và tăng phiên bản |
| POST /meals/{mealId}/assessments | Một phần (Partial) | Chưa thể đánh giá bệnh lý nếu thiếu bộ đánh giá đã xác minh |
| POST /meals/{mealId}/confirm | Một phần (Partial) | Đã có mã; yêu cầu đánh giá còn hiệu lực |
| GET /meals | Một phần (Partial) | Đã có mã; chỉ liệt kê bữa ăn đã xác nhận |
| POST /menu-plans/generate | Đã nối UC2 | Sinh một ngày theo calo nhập; tính gram và giữ nhãn dự thảo khi thiếu căn cứ bệnh lý |
| GET /menu-plans/{planId} | Một phần (Partial) | Đã có mã; đọc kế hoạch đã lưu |
| GET /health | Đã có (Existing) | Trả trạng thái DB, vision, LLM và version; xem [API nhóm H](./SYSTEM_SUPPORT_API.md) |
| POST /meals/{mealId}/undo | Một phần (Partial) | Có snapshot tối đa 20 revision; cần chạy migration |
| GET /meals/{mealId}/assessments | Một phần (Partial) | Trả assessment đã lưu và tính `stale` theo revision hồ sơ/bữa ăn |
| POST /assessments/{assessmentId}/explain | Một phần (Partial) | Chỉ trả mẫu; chưa tích hợp LLM |
| POST /meals/{mealId}/confirm | Một phần (Partial) | Nhận `eatenBy`, `note`; yêu cầu assessment hiện hành |
| DELETE /meals/{mealId} | Một phần (Partial) | Xóa bản ghi liên quan; hiện backend không lưu tệp ảnh |

API bổ sung `POST /meals/{mealId}/items` cho phép thêm món thủ công khi nhận diện ảnh không trả kết quả. API yêu cầu `dishId` và `grams`, rồi trả bữa ăn đã cập nhật.

### Request và response chính

`PUT /consents`:

```json
{"householdId": 1, "policyVersion": "0.1", "consents": {"store_health_profile": true, "send_image_to_ai_provider": false}}
```

`POST /members`:

```json
{"householdId": 1, "name": "An", "age": 30, "weightKg": 65, "heightCm": 170, "allergies": ["peanut"], "conditions": [], "energyGoalKcal": 2000, "preferences": [], "texture": "normal", "isSimulated": true}
```

`POST /meals/analyze` nhận multipart với `images` lặp 1–5 lần, `householdId` và các trường tùy chọn `mealType`, `eatenAt`, `memberIds` (chuỗi chứa mảng JSON), `referenceObject`, `useExternalVision`. API nhận JPEG, PNG và WebP tối đa 8 MB mỗi ảnh và kiểm tra chữ ký tệp. Ví dụ phản hồi; chuỗi `warnings` dưới đây là thông báo hiện tại của API:

```json
{"data":{"mealId":12,"householdId":1,"mealType":"lunch","eatenAt":"2026-11-18T12:00:00","status":"draft","revision":1,"items":[],"confidence":null,"totals":{"kcal":null,"proteinG":null,"carbG":null,"fatG":null},"memberIds":[3],"isEstimate":true,"warnings":["No dishes recognized; add items manually"]}}
```

`PATCH /meals/12/items/4` và `POST /meals/12/items` nhận `{"dishId":7,"grams":150,"seasoning":"light"}`. `POST /meals/12/assessments` nhận `{"memberIds":[3]}`. Có thể bỏ `memberIds` để dùng thành viên đã gắn với bữa ăn hoặc các thành viên trong hộ gia đình. Mức `NUTRITION_SUMMARY` biểu thị phép tính từ danh mục `nutrition.csv` đã nhập, với `keyMetrics` là các tổng tính đủ và `null` cho tổng thiếu số liệu. Trường `knownTotals` của bữa ăn bổ sung các tổng tính được một phần. Các trường `rulesetVersion` và `hardConstraintsPassed` của phản hồi cũ được giữ để tương thích, với giá trị `null` và `false` cho phép tính này.

`POST /meals/12/undo` nhận `{"steps":1}` (mặc định 1, tối đa 5). Các thay đổi món lưu snapshot trước chỉnh sửa, giới hạn 20 revision; phản hồi gồm `revision`, `canUndo` và bữa ăn đã khôi phục. Đánh giá cũ được đánh dấu stale. Bảng snapshot cần được tạo bằng migration E2E.

`GET /meals/12/assessments?memberId=3` đọc kết quả cùng cấu trúc trên. `POST /assessments/4/explain` nhận `{"style":"simple","maxWords":80}`. Mỗi yêu cầu dùng bệnh lý đã khai, số liệu bữa ăn và trích đoạn KB y khoa để LLM cục bộ ưu tiên gợi ý dinh dưỡng. API trả nguồn trong `sources` và ghi phương thức phản hồi qua `generatedBy`.

`POST /meals/12/confirm` chấp nhận body tùy chọn `{"eatenBy":[3],"note":"Ăn hết cơm"}`. Nếu bỏ `eatenBy`, API dùng thành viên đã gắn hoặc thành viên có kết quả đánh giá. Bữa ăn cần có ít nhất một món và khối lượng đã xác nhận. API ghi nhận bữa đã ăn và trả `confirmedAt`, `status` cùng `journalEntries`. `GET /meals` trả nhật ký gọn với `thumbnailUrl: null` vì tệp ảnh chỉ được xử lý trong bộ nhớ. `DELETE /meals/12` xóa bữa ăn, món, kết quả, thành viên liên quan và snapshot, rồi trả `204`.

`POST /menu-plans/generate`:

```json
{"memberId":3,"days":1,"startDate":"2026-12-06","energyGoalKcal":2100,"planningMode":"draft","mealsPerDay":3,"preferDishIds":[7],"excludeDishIds":[]}
```

UC2 chỉ tạo một ngày (`days: 1`). `energyGoalKcal` là giá trị riêng của ngày, được lưu trong `generation_json` và không sửa mục tiêu trong hồ sơ. Nếu client cũ bỏ trường này, API dùng mục tiêu trong hồ sơ; thiếu cả hai trả `PROFILE_INCOMPLETE`.

Phản hồi `data` gồm `planId`, `energyGoalKcal`, `days`, `validation`, `softScore` và `revision`. Mỗi ngày có `meals`, `dayTotals`, `goalDiff`; mỗi món có `grams` và `nutrition`, mỗi bữa có `totals`. Thuật toán tính gram từ kcal/100 g, trong khoảng 0,5–2 lần khẩu phần danh mục và sai lệch năng lượng cả ngày tối đa 5%. Đây là giới hạn tìm kiếm phần mềm, không phải khuyến nghị dinh dưỡng.

`planningMode: draft` cho phép lưu kế hoạch có nguồn dinh dưỡng khi thiếu căn cứ bệnh lý. Kết quả giữ `hardConstraintsPassed: false`, `assessmentStatus: INSUFFICIENT_DATA` và các cảnh báo; giao diện và bản xuất ghi rõ chưa xác nhận phù hợp bệnh lý. Món thiếu dữ liệu dinh dưỡng, dị ứng chưa xác minh khi hồ sơ có dị ứng, dị ứng đã biết, kết cấu không phù hợp và vi phạm quy tắc đang áp dụng vẫn bị chặn. `planningMode: verified` yêu cầu tất cả kiểm tra đều đạt. Không đủ món/khẩu phần đáp ứng trả `CONSTRAINT_UNSATISFIABLE`.

### Lỗi và bảo mật

Lỗi có dạng `{"error":{"code":"...","message":"..."}}`. Lỗi xác thực request thêm `details`. Các mã chính: `VALIDATION_ERROR` (422), `UNAUTHORIZED` (401), `CONSENT_REQUIRED` (403), `NOT_FOUND` (404), `CONFLICT` hoặc `MEAL_LOCKED` (409), `PROFILE_INCOMPLETE` (422), `CONSTRAINT_UNSATISFIABLE` hoặc `HARD_CONSTRAINT_VIOLATION` (409), `VISION_UNAVAILABLE` (502/503), `FILE_TOO_LARGE` (413) và `UNSUPPORTED_MEDIA_TYPE` (415). Lỗi máy chủ không xác định dùng mã `INTERNAL_SERVER_ERROR` hiện có. Truy cập tài nguyên thuộc phiên khác trả 404.

### Bằng chứng và giới hạn còn lại

- `FOOD_ITEM` là danh mục món ăn và dinh dưỡng. `NUTRITION_RULE` chứa quy tắc có phiên bản, nguồn và trạng thái xác minh. Lệnh seed development tạo dữ liệu mô phỏng, ghi rõ chưa xác thực và không dùng làm bằng chứng y khoa.
- Luồng tính dinh dưỡng bữa ăn dùng dữ liệu thành phần và gram. Các cấu hình quy tắc của chức năng thực đơn phục vụ riêng cho chức năng đó.
- API nhận `referenceObject` nhưng chưa dùng để ước lượng khẩu phần. Hệ thống dùng số gram do nhận diện trả về hoặc khẩu phần mặc định có nguồn. Tệp ảnh được xử lý trong bộ nhớ, còn số lượng ảnh, mã băm và tọa độ vùng được lưu với bữa ăn.
- Dịch vụ nhận diện HTTP nhận `{"images":[{"mimeType":"image/jpeg","base64":"..."}]}` và trả `detections` gồm `name`, `grams` tùy chọn và `confidence` tùy chọn. Cần chốt nhà cung cấp và cách tích hợp Qwen.
- Chưa áp dụng migration E2E lên cơ sở dữ liệu hiện tại. Tài khoản không có quyền DDL, danh mục món ăn trống, nên chưa kiểm chứng các API phụ thuộc DB trên môi trường này. Tệp `backend/openapi.yaml` cũ hơn schema `/openapi.json` được sinh từ ứng dụng; dùng schema được sinh cho bản triển khai này.

