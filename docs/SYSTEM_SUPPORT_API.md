# API nhóm H: hỗ trợ hệ thống

Các endpoint dùng đường dẫn gốc. Hợp đồng OpenAPI đang chạy tại `/openapi.json`
và giao diện thử API tại `/docs`.

## Chuẩn bị database

Với database `nutrition_ai` đã kiểm tra trong dự án, chạy toàn bộ
[upgrade_nutrition_ai.sql](../backend/app/db/upgrade_nutrition_ai.sql) nếu chưa
nâng cấp xong, sau đó chạy [support_group_h.sql](../backend/app/db/support_group_h.sql).
Script thứ hai tạo `USAGE_EVENT` và `DEMO_DATASET`; có thể chạy lại.
Schema đầy đủ và migration Python cũng đã bao gồm hai bảng này.
API không tự chạy DDL khi khởi động.

`DATABASE_URL` phải trỏ đến database đã nâng cấp. Công cụ CLI `dev_db` hiện vẫn
giới hạn database `nutriplan`; các API mới sử dụng `DATABASE_URL` bình thường.

## GET /health

Không cần token. Trả `200`; khi truy vấn database thất bại trả `503`, cùng cấu trúc:

```json
{
  "status": "ok",
  "version": "0.1.0",
  "rulesetVersion": "2026.11.1",
  "services": {"db": "ok", "vision": "ok", "llm": "disabled"}
}
```

`rulesetVersion` lấy từ luật đang bật, trả `null` nếu chưa có luật đang bật hoặc
có nhiều version cùng hoạt động. Trường hợp nhiều version làm `status` thành
`degraded`. LLM hiện chỉ dùng giải thích mẫu nên trả `disabled`.

Vision chỉ trả `ok` khi `VISION_PROVIDER=http`, đã có `VISION_URL`, và GET tới
`VISION_HEALTH_URL` trả HTTP 2xx. Timeout mặc định 1 giây, cấu hình bằng
`VISION_HEALTH_TIMEOUT_SECONDS` (tối đa 5 giây). Lỗi kết nối readiness trả `down`;
chưa cấu hình hoặc dùng mock trả `degraded`. Cả hai trường hợp vẫn trả HTTP 200
nếu DB hoạt động, để PWA chuyển sang nhập món thủ công.

## POST /dev/seed-demo

Không cần token. Chỉ bật khi `ENVIRONMENT=development`, `dev` hoặc `demo`.
Cũng hỗ trợ tên biến `ENV=dev`; dùng một tên biến môi trường nhất quán.
Môi trường khác trả `404 NOT_FOUND` trước khi mở kết nối database.

```json
{"reset": true}
```

Trả `201`:

```json
{
  "data": {
    "householdId": 14,
    "token": "opaque-session-token",
    "members": 2,
    "dishes": 28,
    "rules": 12
  }
}
```

ID là số nguyên giống các API hiện có. Token dùng với `Authorization: Bearer ...`.
Chỉ hash token được lưu trong database.

- Bà Trung: 66 tuổi, `diabetes` (T2D) và `cardiovascular_disease` (CVD).
- Ông Thanh: 70 tuổi, `kidney_disease` (CKD).
- Danh mục hồ sơ hiện tại chỉ có **Tiểu đường** (`diabetes`), **Suy thận**
  (`kidney_disease`) và **Tim mạch** (`cardiovascular_disease`). Có thể chọn nhiều
  nhóm hoặc để trống. Hồ sơ cũ vẫn đọc được; giao diện báo khi cần cập nhật danh
  mục. Khi lưu lại, chỉ các nhóm bệnh được chọn trong danh mục mới được giữ lại.
- Cả hai hồ sơ có `isSimulated: true`.
- Có 28 món được đánh dấu nguồn `GROUP_H_DEMO_SYNTHETIC_UNVERIFIED` và 12 luật
  mô phỏng thuộc T2D, CVD, CKD. Giá trị dinh dưỡng và giới hạn là fixture tổng hợp.
  Các luật có `enabled=false`, không có nguồn y khoa xác minh. Có thể xem bằng
  `GET /rules?enabled=false`; chúng không tạo đánh giá an toàn hoặc thực đơn hợp lệ.
- Chỉ đồng ý lưu hồ sơ mô phỏng được khởi tạo; `usage_analytics`, gửi ảnh và LLM
  không tự được cấp đồng ý.

`reset=false` (mặc định) dùng lại hộ demo và không nhân đôi món/luật/thành viên
cùng tên. Mỗi lần gọi trả token mới, token demo trước đó hết hiệu lực.
`reset=true` xoá bữa ăn, đánh giá, thực đơn và hồ sơ của hộ do `DEMO_DATASET` quản lý,
sau đó tạo lại; catalogue demo được làm mới tại cùng ID để giữ liên kết của hộ khác.
Hộ không thuộc bộ demo được giữ lại. Nếu hộ demo chứa hồ sơ có `isSimulated=false`,
API trả `409 CONFLICT` và rollback. Seed được khóa theo dataset để tránh hai lần
gọi đồng thời tạo dữ liệu trùng. Toàn bộ thay đổi dùng một giao dịch.

## POST /events

Cần Bearer token của phiên thật. `sessionId` trong body là nhãn phiên nghiên cứu
do PWA đặt (ví dụ `ses_u03`); backend luôn gắn bản ghi với phiên xác thực từ token.
`participantId` dùng mã `P` cộng 1–4 chữ số, không gửi tên người tham gia.

```json
{
  "sessionId": "ses_u03",
  "participantId": "P03",
  "events": [
    {"type": "task_start", "task": "log_meal", "at": "2026-11-25T09:00:00Z"},
    {"type": "dish_corrected", "at": "2026-11-25T09:01:10Z", "meta": {"itemId": "item_2"}},
    {"type": "task_end", "task": "log_meal", "at": "2026-11-25T09:02:30Z", "meta": {"success": true}}
  ]
}
```

Trả `202 {"data":{"accepted":3,"dropped":0}}`. Khi thiếu hoặc đã rút đồng ý
`usage_analytics`, trả `202` với `accepted=0`, `dropped` bằng kích thước lô và
không lưu sự kiện. Do body không có `householdId`, phiên có nhiều hộ phải có
đồng ý analytics ở tất cả các hộ. Đồng ý được kiểm tra lại theo từng request.

Để cấp đồng ý, gọi `PUT /consents` với cùng Bearer token:

```json
{"householdId":14,"policyVersion":"0.1","consents":{"usage_analytics":true}}
```

Hỗ trợ đủ 8 loại sự kiện trong tài liệu. Mỗi lô có 1–100 sự kiện.
`at` cần timezone; thời điểm được lưu theo UTC với độ chính xác microsecond.
Task hợp lệ: `log_meal`, `review_meal`, `generate_menu`, `plan_menu`, `edit_menu`,
`manage_profiles`; bắt buộc với `task_start` và `task_end`.

Metadata được kiểm tra trước khi ghi:

- `itemId`: ID nguyên dương hoặc chuỗi ID số, có thể có tiền tố `item_`, `dish_`,
  `food_`, `menu_item_`.
- `success`: boolean.
- `errorCode`: một mã lỗi hệ thống đã định nghĩa, như `VALIDATION_ERROR`.

Metadata có trường lạ, văn bản tự do, dữ liệu sức khỏe, ảnh hoặc cấu trúc lồng
không hợp lệ làm cả sự kiện đó bị bỏ qua và tăng `dropped`; các sự kiện hợp lệ
còn lại vẫn được lưu. Loại sự kiện, task, mã người tham gia, timestamp hoặc kích
thước lô không hợp lệ trả `422`. Token thiếu/không hợp lệ trả `401`.

## Kiểm thử

Chạy từ thư mục `backend`, dùng interpreter đã cài dependency dự án:

```powershell
python -m pytest tests/test_health.py tests/test_system_support.py -q
$env:RUN_MYSQL_SUPPORT_TESTS = '1'
python -m pytest tests/test_system_support_mysql.py -q
```

Bài kiểm thử MySQL tạo database riêng tên `nutriplan_validation_<uuid>` và xoá
trong bước dọn dẹp; cần quyền tạo/xoá database. Dữ liệu trong database đang cấu hình
được giữ nguyên. Không bật cờ trên thì các bài này được bỏ qua. Các bài integration
cũ vẫn dùng giao dịch rollback và chỉ chấp nhận database development `nutriplan`
hoặc `nutrition_ai`; database hiện tại cần đủ schema để chạy chúng.
