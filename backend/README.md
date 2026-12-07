# NutriPlan Backend

Backend API của NutriPlan, xây dựng bằng FastAPI.

Nhóm H (`GET /health`, `POST /dev/seed-demo`, `POST /events`) đã được bổ sung.
Xem [hướng dẫn API hỗ trợ hệ thống](../docs/API_E2E.md) để cập nhật
schema, cấu hình và thử request. Health trả `services.db`, `services.vision`,
`services.llm`, `version`, `rulesetVersion`; DB lỗi trả HTTP 503.

## Cấu trúc

```text
backend/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── routers/
│   ├── services/
│   ├── repositories/
│   ├── models/
│   ├── schemas/
│   ├── db/
│   │   ├── database.py
│   │   └── schema.sql
│   └── core/
├── tests/
│   └── test_health.py
├── .env.example
├── .gitignore
├── pyproject.toml
└── README.md
```

Các API hiện có đi theo luồng `Router → Service → Repository → Database`.
Router nhận request và khai báo response; Service xử lý token, quyền sở hữu và
các thao tác nhiều bước; Repository giữ truy vấn MySQL. `get_db` truyền cùng
một kết nối qua các tầng; kết nối commit khi request thành công và rollback khi
có ngoại lệ. Health Service dùng phép kiểm tra kết nối trong tầng Database.

## Cài đặt

```bash
cd backend
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## Chạy API

```bash
uvicorn app.main:app --reload
```

Ứng dụng kết nối đến MySQL theo `DATABASE_URL`. Các bảng cần được tạo sẵn;
backend không tự tạo hoặc tự sửa schema khi khởi động.

### Chụp bữa ăn bằng VietFood

Luồng giao diện dùng phiên và hồ sơ thật, gửi tối đa ba ảnh qua
`POST /meals/analyze`. Ảnh kết quả hiển thị các vùng nhận diện. Các vùng cùng
nhãn được gộp thành một gợi ý với tổng gram ước lượng để người dùng kiểm tra.
Chọn `VISION_PROVIDER=vietfood` trong `backend/.env` để chạy hai checkpoint
trên CPU. MySQL lấy cấu hình từ `DATABASE_URL` của bạn.

Chạy từ thư mục gốc dự án sau khi đã tạo venv và cài backend.

```powershell
$python = 'backend/.venv/Scripts/python.exe'
& $python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
& $python -m pip install -r ai/requirements.txt
npm.cmd --prefix frontend ci
```

Khởi động MySQL rồi chạy từ thư mục `backend`. Lệnh `init` bổ sung cấu trúc
còn thiếu. Lệnh nhập danh mục có thể chạy lại và dùng ID ổn định của KB.

```powershell
Set-Location backend
& ./.venv/Scripts/python.exe -m app.db.dev_db init
& ./.venv/Scripts/python.exe -m app.db.vietfood_catalog
& ./.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Trong terminal khác ở thư mục gốc, chạy
`npm.cmd --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort`.
Mở [NutriPlan](http://127.0.0.1:5173), chọn **Bắt đầu trải nghiệm** để tạo phiên.
Bật **Lưu hồ sơ sức khỏe** trong **Cài đặt** rồi thêm thành viên ở **Gia đình**.
Sau đó vào **Chụp bữa ăn**. Danh mục MySQL cho
phép bổ sung món thủ công. **Nhật ký** hiển thị bữa đã xác nhận và bản nháp.

Nút **Khoanh món chưa nhận diện** gọi `POST /meals/{mealId}/portion-estimate`
với multipart gồm `image` và `bbox`. Trường `bbox` là mảng JSON bốn tọa độ
`[x1, y1, x2, y2]` chuẩn hóa theo ảnh sau khi xoay EXIF. API trả gram gợi ý
hoặc `null`. Người dùng chọn món và xác nhận gram trước khi thêm vào bữa.

Bộ quy tắc hiện có quyết định bữa ăn có thể xác nhận hay cần giữ nháp.
Giải thích lấy từ endpoint mẫu của backend. Hồ sơ y khoa cần dữ liệu và
quy tắc đã xác minh để đánh giá.

## Gợi ý dinh dưỡng theo hồ sơ

Sau khi chốt món và gram, bấm **Tính dinh dưỡng** để xem kết quả. Bấm **Nêu ý nghĩa**
ở cuối khung dinh dưỡng để mở phần gợi ý theo hồ sơ.
`GET /meals/{mealId}/nutrition?revision=...` trả 11 chỉ số, gồm số món có dữ
liệu, số món được ước tính, nguồn và tạm tính nếu còn thiếu món.
`POST /meals/{mealId}/medical-advice` dùng số liệu gốc của đúng món và cùng
phiên bản bữa ăn để đối chiếu các chất liên quan đến hồ sơ. Nút **Nêu ý nghĩa**
gửi `explainWithLlm: true` cùng `revision` sau khi khung dinh dưỡng đã hiển thị.
Cần cấp quyền
**Lưu hồ sơ sức khỏe**. Bấm mã ở cuối mỗi gợi ý để xem nội dung trong KB và nguồn.

Danh mục gốc dùng số liệu theo 100 g phần ăn được. Các giá trị hỗ trợ hiển thị
nằm trong `data/knowledge_base/vietfood/data/nutrition_estimates.json`.
Mỗi ước tính ghi cách tính, nguồn và mã mẫu. Trung bình lấy theo các mẫu thực
phẩm tương đồng về nhóm và cách chế biến, hoặc theo tỉ lệ lượng chất trên năng
lượng của các biến thể món tương ứng. Tỉ lệ từ trang món ăn dùng lượng chất và
năng lượng của cùng mẫu, rồi quy chiếu sang kcal/100 g của bản ghi gốc.
Giá trị 0 cho đường bổ sung chỉ áp dụng theo giả định món nguyên chất hoặc chế
biến đơn giản, luôn hiển thị là ước tính. Cơ sở này chỉ đại diện các mẫu công
bố phù hợp. Bảng dinh dưỡng và phần **Nêu ý nghĩa** hiển thị ước tính kèm ký
hiệu ≈ và nguồn. Nếu còn thiếu món thì hiện tạm tính. Nếu nguồn chưa có giá
trị nào thì hiện **Không có dữ liệu**. Mốc cảnh báo và đánh giá lưu bữa dựa
trên số liệu gốc.

Để tạo lại dữ liệu, tải các trang của hai feed ghi tại `data/knowledge_base/vietfood/data/sources.json`,
gộp trường `data` của mỗi feed thành một mảng JSON, rồi chạy từ gốc dự án.

```powershell
py -3 ai/src/rag/build_nutrition_estimates.py nin-food.json nin-dish.json --checked-on YYYY-MM-DD
```

KB hoạt động nằm ở
`data/knowledge_base/vietfood/data/meal_advice_kb.json`. Mỗi mục có mã ổn định,
nhóm bệnh, chất dinh dưỡng, thẻ, nội dung, hai cách diễn đạt đã soạn, trạng thái
rà nguồn, ngưỡng và mức cảnh báo nếu có, cùng liên kết đến đoạn được tham chiếu. KB lâm sàng thử nghiệm
và bản thiết kế cảnh báo cũ được giữ làm tài liệu. Tình trạng `source_checked`
xác nhận đã đối chiếu nguồn công khai.

Mốc natri từ tài liệu tăng huyết áp có phạm vi cả ngày. Hệ thống chỉ phát hiện
khi riêng bữa đã chạm mốc này và hiển thị thiếu dữ liệu nếu thiếu trị số natri.
Khi hồ sơ có bệnh thận kèm theo, ưu tiên mục tiêu do đội điều trị đặt.
Chỉ số dinh dưỡng của một bữa chưa đủ để suy ra tình trạng cấp cứu hoặc kết luận
bữa ăn không ảnh hưởng. Ba nhãn tương ứng được dành cho quy tắc có căn cứ sau này.
Hồ sơ dưới 18 tuổi nằm ngoài phạm vi áp dụng. Trạng thái lưu bữa ăn vẫn theo API đánh giá.

Để diễn giải trên máy, đặt `LLM_PROVIDER=local_llama` trong `backend/.env`
và tạo giá trị riêng cho `LOCAL_MEDICAL_LLM_API_KEY`. Chạy lệnh dưới đây từ
thư mục `backend` với đường dẫn đến llama.cpp và model GGUF đã tải.

```powershell
& ./.venv/Scripts/python.exe -m app.local_llm --server "C:\duong-dan\llama-server.exe" --model "C:\duong-dan\model.gguf"
```

Máy chủ chỉ nhận kết nối từ `127.0.0.1:8081`. Backend gửi quy tắc đã đối
chiếu, số liệu dinh dưỡng liên quan và các câu đã soạn. Model trả lựa chọn
câu, sau đó backend kiểm tra lại trước khi hiển thị. Hồ sơ người trưởng
thành cần bật quyền LLM và bấm **Nêu ý nghĩa** để dùng chế độ này.

Để dùng **TryFlama Demo** với hồ sơ giả lập, cấu hình `backend/.env`:

```dotenv
LLM_PROVIDER=tryflama_demo
TRYFLAMA_DEMO_API_KEY=
```

API gọi model `gpt-oss-120b` qua TryFlama. Yêu cầu chỉ chứa mã quy tắc, đoạn
tài liệu và câu chữ đã soạn. Hồ sơ thật dùng giải thích trực tiếp từ KB.

Nếu dùng nhà cung cấp tương thích OpenAI khác, cấu hình như sau:

```dotenv
LLM_PROVIDER=openai_compatible
OPENAI_BASE_URL=https://api.xah.io/v1
OPENAI_MODEL=mainnewnol/gpt-oss-120b
OPENAI_API_KEY=
OPENAI_API_KEY_BACKUP=
```

Điền khóa CKEY mới vào `backend/.env`. Backend thử khóa dự phòng nếu CKEY từ
chối xác thực khóa chính (HTTP 401). `OPENAI_API_KEYS` nhận danh sách khóa phân
cách bằng dấu phẩy. Cấu hình cũ `MEDICAL_LLM_URL`, `MEDICAL_LLM_MODEL` và
`MEDICAL_LLM_API_KEY` vẫn được đọc khi bỏ trống `LLM_PROVIDER`.

LLM chỉ chạy sau khi bấm **Nêu ý nghĩa**, hộ gia đình đã bật quyền và yêu
cầu có phiên bản bữa ăn hiện tại. Mỗi mục cần đủ các số liệu liên quan đến
quy tắc đó. Mục còn thiếu số liệu hiện hướng dẫn từ KB. Backend gửi mã
quy tắc, thông tin cần thiết về nhóm bệnh, số liệu liên quan và kết quả đối
chiếu. LLM chọn hai câu đã được kiểm tra cho từng quy tắc, một câu giải thích
lý do và một câu nêu việc có thể làm. Backend kiểm tra câu trả lời trước
khi dùng và quyết định cảnh báo, nguồn và con số. Nếu thiếu dữ liệu, thiếu cấu
hình, chưa cấp quyền hoặc nhà cung cấp trả lỗi, dùng nội dung từ KB.

Kiểm thử bằng MySQL local đã khởi tạo, chạy từ thư mục `backend`.

```powershell
& ./.venv/Scripts/python.exe -m pytest tests/test_medical_advice.py -q
```

Kiểm thử tạo 10 hồ sơ giả lập qua API và rollback mỗi lần chạy. Các ca bao phủ
bệnh đơn lẻ, đồng mắc, dữ liệu thiếu, hồ sơ dưới 18 tuổi, gộp khẩu phần và phản
hồi LLM giả lập hợp lệ hoặc sai hợp đồng.

## Database development và dữ liệu demo

Giai đoạn hiện tại chỉ dùng database MySQL `nutriplan` cho phát triển, kiểm thử
tích hợp và demo. Không có database production hay `nutriplan_test`.
Sao chép `.env.example` thành `.env`, điền thông tin kết nối đến `nutriplan`
và đặt `ENVIRONMENT=development`. Không commit `.env`.

```powershell
cd backend
Copy-Item .env.example .env
# Sửa DATABASE_URL trong .env; tài khoản khởi tạo cần quyền CREATE/ALTER.
.\.venv\Scripts\python.exe -m app.db.dev_db init
.\.venv\Scripts\python.exe -m app.db.dev_db seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Lệnh `init` dùng `app/db/schema.sql` và migration `app/db/migrate_e2e.py`.
Nó tạo bảng còn thiếu và bổ sung cột/index E2E khi cần; không xóa dữ liệu.
Tài khoản API chỉ cần quyền đọc/ghi dữ liệu, nhưng lệnh `init` cần tài khoản
có quyền tạo/sửa schema. Nếu DB `nutriplan` đã tồn tại, lệnh không tạo lại
các bảng hiện có. Lệnh `seed` thêm ba món với số dinh dưỡng mô phỏng,
quy tắc **chưa xác thực** và một hồ sơ giả lập; chạy lại không nhân đôi dữ liệu
khi tệp token demo vẫn còn. Token demo nằm trong `.demo-session-token` và
được Git bỏ qua. Không dùng dữ liệu mẫu để đưa ra kết luận y khoa.

Lệnh reset chỉ xóa dữ liệu sau khi người chạy thêm cờ và nhập đúng câu xác nhận:

```powershell
.\.venv\Scripts\python.exe -m app.db.dev_db reset --confirm-reset-nutriplan
```

Reset chỉ chạy khi `ENVIRONMENT=development` và DB thực tế là `nutriplan`.
Lệnh giữ nguyên schema, không tự chạy khi khởi động API hay khi chạy pytest.
Xem [quy trình E2E](../docs/E2E_TESTING.md) để biết cách kiểm thử và giới hạn
của dữ liệu demo.

API chạy tại `http://localhost:8000`; endpoint kiểm tra trạng thái là
`http://localhost:8000/health`. Tài liệu tương tác ở
`http://localhost:8000/docs`.

### Cấu hình database

Tạo file `backend/.env` từ `.env.example`, sau đó thay tên user, mật khẩu,
host, port và tên database bằng thông tin MySQL của bạn:

```env
DATABASE_URL=mysql://nutriplan_user:your_password@127.0.0.1:3306/nutriplan
```

Ví dụ nếu MySQL chạy trên máy hiện tại, port là `3306`, database là
`nutriplan`:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Sửa DATABASE_URL trong .env bằng thông tin thật; không commit file .env.
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

Tài khoản MySQL cần quyền `SELECT`, `INSERT`, `UPDATE` và `DELETE` trên
database. Nếu mật khẩu chứa ký tự đặc biệt như `@`, `:`, `/` hoặc `%`, hãy
URL-encode các ký tự đó trong `DATABASE_URL`.

Các API hiện dùng các bảng `SESSION`, `HOUSEHOLD`, `MEMBER`, `FOOD_ITEM`,
`MEAL`, `MEAL_ITEM`, `ASSESSMENT`, `MENU_PLAN`, `MENU_ITEM`, `CONSENT`,
`CONSENT_HISTORY`, `MEAL_MEMBER`, `NUTRITION_RULE`, `RULE_SOURCE` và
`HEALTH_RULE`. Cấu trúc MySQL tham khảo nằm ở `app/db/schema.sql`; nếu bạn đã
tạo bảng, hãy đối chiếu tên bảng, tên cột, khóa ngoại và kiểu dữ liệu với file
này. Endpoint
`http://localhost:8000/health` báo `services.db: "ok"` khi truy vấn DB được. Dữ liệu
SQLite cũ trong `meal_analysis.db` không được tự chuyển sang MySQL.

### Rule Engine

`GET /rules` trả quy tắc đang bật theo mặc định; có thể lọc bằng
`condition`, `nutrient`, `scope`, `enabled`, `limit` và `cursor`.
`GET /rules/{ruleId}` trả thêm `rationale` và `changeLog`. Quy tắc lưu trong
`HEALTH_RULE`, nguồn lưu riêng trong `RULE_SOURCE` qua `source_id`; seed từ
`app/db/rules.seed.json`. Quy tắc chưa có nguồn xác minh phải để
`enabled: false`. Seed minh hoạ hiện có đang tắt và không được dùng làm ngưỡng
y khoa.

`POST /rules/evaluate` nhận hồ sơ cùng nutrition và `dishIds`, chỉ chạy ở
môi trường `development` hoặc `test`, không lưu dữ liệu. Quy tắc scope `meal`
được áp dụng cho endpoint đánh giá một bữa; nếu không có quy tắc phù hợp thì
kết quả là `INSUFFICIENT_DATA`.

### Đề xuất thực đơn

Các API thực đơn dùng ID số nguyên của thành viên, món và thực đơn. Quy trình
hỗ trợ sinh thực đơn tối đa 3 ngày, xem danh sách/chi tiết, lấy món thay thế,
đổi món, khoá món, sinh lại phần chưa khoá, hoàn tác tối đa 5 bước, kiểm tra,
xuất PDF/HTML và xoá thực đơn:

- `POST /menu-plans/generate`
- `GET /menu-plans` và `GET /menu-plans/{planId}`
- `GET /menu-plans/{planId}/items/{itemId}/alternatives`
- `PATCH /menu-plans/{planId}/items/{itemId}`
- `PUT /menu-plans/{planId}/items/{itemId}/lock`
- `POST /menu-plans/{planId}/regenerate`
- `POST /menu-plans/{planId}/undo`
- `POST /menu-plans/{planId}/validate`
- `GET /menu-plans/{planId}/export`
- `DELETE /menu-plans/{planId}`

Sinh thực đơn yêu cầu hồ sơ thành viên có mục tiêu năng lượng, đồng ý lưu hồ sơ
sức khỏe, cùng món ăn có khẩu phần, dữ liệu dinh dưỡng và thông tin nguồn cần
thiết. Các ràng buộc cứng không tự được nới lỏng; nếu thiếu dữ liệu/rule hoặc
không tìm được thực đơn phù hợp, API trả lỗi thay vì tạo thực đơn không hợp lệ.
Rule dinh dưỡng lấy từ `HEALTH_RULE` và `RULE_SOURCE`; không bật rule thiếu
nguồn. Lịch sử hoàn tác thực đơn được lưu riêng trong
`MENU_PLAN_REVISION_HISTORY`; lịch sử bữa ăn dùng `MEAL_REVISION_HISTORY`.

Nếu database đã tồn tại, rà soát trước các thay đổi schema bằng lệnh
`.\.venv\Scripts\python.exe -m app.db.migrate_e2e --check`, sau đó chạy
`.\.venv\Scripts\python.exe -m app.db.dev_db init` để bổ sung bảng/cột còn
thiếu. Migration không xoá dữ liệu hay tự sửa cột đã tồn tại; đối chiếu cấu
trúc bảng hiện hữu với `app/db/schema.sql` trước khi chạy.

### BE-02: phiên và hồ sơ

Tạo phiên ẩn danh và giữ token gốc ở client:

```powershell
$session = Invoke-RestMethod -Method Post http://localhost:8000/sessions
$headers = @{ Authorization = "Bearer $($session.token)" }
```

Gửi `$headers` cho các API `/profiles`. Token chỉ được lưu dưới dạng SHA-256
trong database. Mọi hồ sơ được gắn với phiên qua `HOUSEHOLD.session_id`; hồ sơ
thuộc phiên khác trả `404` để không làm lộ dữ liệu.

Các endpoint đã có:

- `POST /sessions`
- `POST /households`
- `POST /households/{household_id}/members`
- `POST /profiles`
- `GET /profiles`
- `GET /profiles/{member_id}`
- `PUT /profiles/{member_id}`
- `DELETE /profiles/{member_id}`

Danh sách bệnh lý và dị ứng được giới hạn trong
`app/schemas/profiles.py`. API `/consents` mới yêu cầu ghi nhận đồng ý trước
khi tạo thành viên qua `/members`. Các API hồ sơ cũ vẫn giữ hành vi trước đây.

Để tạo từng thành viên riêng trên Swagger:

1. Gọi `POST /sessions`, sau đó bấm **Authorize** và nhập token.
2. Gọi `POST /households` với:

```json
{
  "name": "Gia đình Demo"
}
```

3. Lấy `household_id` trong response, ví dụ `14`.
4. Gọi `POST /households/14/members` cho từng thành viên:

```json
{
  "name": "Nguyễn Văn An",
  "age": 25,
  "sex": "male",
  "weight_kg": 65,
  "height_cm": 170,
  "conditions": ["diabetes"],
  "allergies": ["peanut"],
  "food_preferences": [],
  "energy_target_kcal": 2200,
  "texture_requirements": "normal"
}
```

Lặp lại bước 4 với JSON khác cho thành viên tiếp theo nhưng giữ nguyên
`household_id`.

### Thử ghi dữ liệu và kiểm tra trên MySQL

Giữ API đang chạy, mở cửa sổ PowerShell khác và tạo dữ liệu giả qua API:

```powershell
$session = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/sessions
$headers = @{ Authorization = "Bearer $($session.token)" }

$household = Invoke-RestMethod `
  -Method Post `
  -Uri http://127.0.0.1:8000/households `
  -Headers $headers `
  -ContentType "application/json" `
  -Body (@{ name = "TEST MySQL household" } | ConvertTo-Json)

$member = Invoke-RestMethod `
  -Method Post `
  -Uri "http://127.0.0.1:8000/households/$($household.household_id)/members" `
  -Headers $headers `
  -ContentType "application/json" `
  -Body (@{
    name = "TEST member"
    age = 25
    sex = "other"
    conditions = @()
    allergies = @()
    food_preferences = @("test")
  } | ConvertTo-Json)

$household
$member
```

Nếu API trả về `household_id` và `member_id`, hãy chạy các truy vấn sau trong
MySQL Workbench, chọn đúng database trước khi chạy:

```sql
SELECT session_id, created_at
FROM SESSION
ORDER BY session_id DESC
LIMIT 5;

SELECT household_id, name, session_id
FROM HOUSEHOLD
ORDER BY household_id DESC
LIMIT 5;

SELECT member_id, full_name, household_id
FROM MEMBER
ORDER BY member_id DESC
LIMIT 5;
```

Các bản ghi thử sẽ được lưu trong MySQL; xóa chúng sau khi kiểm tra nếu không
còn cần. Đây là dữ liệu giả, không nhập thông tin sức khỏe hoặc cá nhân thật
khi thử nghiệm.

## Chạy test

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
```

Các test tích hợp dùng `nutriplan` và rollback sau từng test; không cần DB kiểm
thử riêng. Test không tự khởi tạo, seed hay reset database.
