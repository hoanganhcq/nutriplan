# NutriPlan

NutriPlan là ứng dụng quản lý hồ sơ gia đình, ghi nhận bữa ăn và đánh giá dinh dưỡng. Dự án gồm giao diện React/Vite, API FastAPI, MySQL và model nhận diện món VietFood chạy cục bộ. Hướng dẫn dưới đây dành cho **Windows PowerShell**, bắt đầu từ thư mục gốc `nutriplan` sau khi clone hoặc pull code.

## Chỉ chạy Vision local cho website đang triển khai

Nếu frontend/Backend/MySQL đã ở Vercel/Railway và máy này chỉ chạy model, làm theo
[hướng dẫn cài đặt từ đầu và vận hành Vision qua ngrok](./docs/DEPLOY_VISION_LOCAL.md#cài-đặt-từ-đầu-sau-khi-clone-code-windows).
Hướng dẫn đi từ Git/Python, tạo `backend/.venv`, cài PyTorch CPU/dependencies,
kiểm tra checkpoint, cấu hình ngrok account hiện có và lưu Key cũ bằng DPAPI.
Không cần Node.js, MySQL local hay chạy ứng dụng đầy đủ theo các mục bên dưới.

Sau khi thiết lập lần đầu, bật AI từ gốc repo bằng đúng một lệnh:

```powershell
.\scripts\vision\Start-VisionNgrok.ps1
```

## Chạy frontend và backend cùng nhau

Chạy từ thư mục gốc dự án:

```powershell
npm.cmd run dev
```

Giao diện mặc định: **http://127.0.0.1:5173**. Swagger:
**http://127.0.0.1:8000/docs**. Lệnh trên khởi động cả Vite và FastAPI;
nếu cổng đã được sử dụng sẽ chọn cổng trống và in địa chỉ thực tế.
Frontend gọi API qua proxy `/api`; tạo phiên gia đình tại màn hình bắt đầu và
giữ token trên trình duyệt.

Xem [hướng dẫn chạy hệ thống](./docs/RUNNING.md) để cài dependency, cấu hình MySQL
và cấu hình model local. Giao diện đã nối quản lý gia đình, quyền đồng ý, bữa ăn thủ
công/ảnh, đánh giá, nhật ký và thực đơn với API. `VISION_PROVIDER=vietfood` chạy
hai checkpoint trong thư mục AI trực tiếp trên CPU của backend;
đánh giá và tạo thực đơn cần nguồn dinh dưỡng cùng luật đã xác minh.

Khung dự án hệ thống AI phân tích bữa ăn và đề xuất thực đơn cá nhân hóa theo bệnh lý cho từng thành viên trong gia đình, dựa trên báo cáo tiến độ, WBS và sơ đồ kiến trúc tổng quan.

## MVP cloud và giới hạn hiện tại

- Frontend công khai: <https://nutriplan-kappa-jade.vercel.app>.
- Backend: <https://nutriplan-backend-staging.up.railway.app>; secret staging chỉ ở
  Vercel server proxy; browser gọi `/api/*`, bearer session phân quyền dữ liệu.
- Theo chủ dự án: MySQL 8.4.13, 19 bảng, 150 món; tạo phiên/gia đình/thành viên,
  nhập món thủ công, tính dinh dưỡng, lưu nháp và nhật ký đã được thử trên cloud.
- Production Domain không yêu cầu Vercel Authentication. Rate limit `/api/*`
  120 requests/60 giây/IP do chủ dự án báo cáo, chưa audit dashboard hoặc thử 429.
- AI/upload ảnh, tài khoản/khôi phục session và restore drill ngoài phạm vi MVP.
  Mất token sẽ mất khả năng truy cập phiên; logout không thu hồi token phía server.
- Lưu nháp khác hoàn tất bữa ăn: `INSUFFICIENT_DATA` có thể chặn confirm.
  Không dùng dữ liệu giả để mở khóa đánh giá hoặc confirm trên cloud.
- [Review trước merge](docs/deployment/mvp-release-review.md): R01/R03 đã sửa và
  kiểm thử local, **READY FOR COMMIT**, chưa sẵn sàng merge/deploy khi R02 và CI mới
  chưa đạt. Chỉ dùng dữ liệu giả lập; không coi đánh giá là tư vấn y tế.
- `confirmed` nghĩa là ghi nhận bữa thực tế vào nhật ký, không chứng nhận đạt yêu cầu
  dinh dưỡng. Bữa RED vẫn ghi nhận được nhưng cảnh báo phải được giữ nguyên.

Các bước dưới đây dành cho **local development**; không chạy init/seed/reset hoặc
migration trên Railway đang hoạt động theo hướng dẫn local.

## 1. Chuẩn bị

- Python **3.11 trở lên** (`py -0p` để xem các phiên bản đã cài).
- Node.js **20.19.x hoặc 22.12 trở lên** và npm (`node -v`, `npm.cmd -v`). Đây là mức phiên bản mà Vite trong dự án yêu cầu.
- MySQL đang chạy trên máy; cần tài khoản có quyền đọc/ghi và quyền `CREATE`, `ALTER`, `INDEX` trên database `nutriplan` để khởi tạo schema. Nếu database chưa có, hãy tạo trước bằng MySQL Workbench hoặc dùng tài khoản có quyền `CREATE DATABASE` để lệnh `init` tự tạo.

Nếu chưa có code, clone repository rồi vào thư mục dự án:

```powershell
git clone https://github.com/hoanganhcq/nutriplan.git
Set-Location nutriplan
```

## 2. Cài backend và cấu hình MySQL (lần đầu)

Chạy trong **thư mục gốc**:

```powershell
Set-Location backend
py -3 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Mở `backend/.env`, giữ `ENVIRONMENT=development` và sửa `DATABASE_URL` thành tài khoản MySQL của bạn, ví dụ:

```dotenv
DATABASE_URL=mysql://nutriplan_user:your_password@127.0.0.1:3308/nutriplan
# Đổi cổng cho khớp MySQL của bạn nếu dùng một instance khác.
```

Tên database cần là `nutriplan`. Nếu mật khẩu có `@`, `:`, `/` hoặc `%`, hãy URL-encode ký tự đó. File `.env` chứa thông tin riêng và đã được Git bỏ qua; không commit file này. Không chạy lệnh khởi tạo trước khi MySQL hoạt động và URL kết nối đúng.

Khởi tạo bảng và các migration từ **thư mục `backend`**:

```powershell
& .\.venv\Scripts\python.exe -m app.db.dev_db init
```

`init` tạo cấu trúc còn thiếu, không xóa dữ liệu hiện có. Khi pull code có thay đổi schema, chạy lại lệnh này. Nếu báo thiếu quyền, nhờ người quản lý MySQL cấp quyền tạo/sửa schema hoặc chạy bằng tài khoản có quyền tương ứng.

## 3. Cài frontend và nhận diện ảnh VietFood (lần đầu)

Quay lại **thư mục gốc**:

```powershell
Set-Location ..
npm.cmd --prefix frontend ci
$python = 'backend/.venv/Scripts/python.exe'
& $python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
& $python -m pip install -r ai/requirements.txt
```

Để nhận diện món ăn trên máy, đổi trong `backend/.env` thành `VISION_PROVIDER=vietfood`, sau đó nhập toàn bộ danh mục 335 món/nguyên liệu chuẩn 100 g và 12 quy tắc dinh dưỡng lâm sàng vào MySQL:

```powershell
Set-Location backend
& .\.venv\Scripts\python.exe -m app.db.vietfood_catalog
Set-Location ..
```

Lệnh nhập danh mục có thể chạy lại mà không nhân đôi món. Nếu chưa cần nhận diện ảnh, giữ `VISION_PROVIDER=unavailable` và bỏ qua cài PyTorch/AI, nhưng vẫn nhập catalog VietFood thật vào database local để tìm món thủ công. Không dùng seed mô phỏng để che lỗi catalog hoặc mở khóa đánh giá trên cloud.

## 4. Chạy ứng dụng

Khởi động MySQL trước. Mở **hai terminal PowerShell** tại thư mục gốc dự án:

**Terminal 1 — backend**

```powershell
Set-Location backend
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — frontend**

```powershell
npm.cmd --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Mở giao diện tại <http://127.0.0.1:5173>. Kiểm tra API tại <http://127.0.0.1:8000/health> (`services.db` phải là `ok`); tài liệu API ở <http://127.0.0.1:8000/docs>. Trang gốc của backend (`http://127.0.0.1:8000/`) trả 404 là bình thường.

Trên giao diện, chọn **Bắt đầu trải nghiệm** để tạo phiên, bật **Lưu hồ sơ sức khỏe** trong **Cài đặt**, thêm thành viên ở **Gia đình**, rồi vào **Chụp bữa ăn**. Kết quả model và khẩu phần chỉ là gợi ý để người dùng kiểm tra. Khi thiếu quy tắc hoặc nguồn y khoa đã xác minh, đánh giá có thể trả `INSUFFICIENT_DATA` và bữa ăn được giữ ở trạng thái nháp.

API legacy `POST /profiles` không có trường consent cho household mới nên trả
`403 CONSENT_REQUIRED` mà không ghi dữ liệu. Dùng `POST /households` → `PUT /consents`
với `store_health_profile=true` → `POST /members` hoặc `/households/{id}/members`.

**Những lần chạy sau:** chỉ cần bật MySQL và chạy hai lệnh server ở bước 4. Khi pull code có thay đổi dependency, chạy lại lệnh `pip install -e ".[dev]"` trong `backend` và `npm.cmd --prefix frontend ci` ở thư mục gốc; khi schema hoặc danh mục VietFood thay đổi, chạy lại `init` và lệnh nhập danh mục.

## Kiểm tra và xử lý lỗi thường gặp

- Không có Python 3.11: dùng `py -0p` để xem bản đã cài; `py -3` chọn một bản Python 3 hiện có. Không cần chạy `py -3.11` nếu máy chỉ có bản Python 3 mới hơn.
- `pip install -e ".[dev]"` báo `Multiple top-level packages discovered`: hãy chắc chắn đã pull bản mới của `backend/pyproject.toml` và chạy lệnh trong thư mục `backend`.
- `/health` báo database lỗi: kiểm tra MySQL đang chạy, `DATABASE_URL` trong `backend/.env` và quyền của tài khoản. Sau khi sửa `.env`, khởi động lại backend.
- Giao diện báo chưa kết nối model: kiểm tra `VISION_PROVIDER=vietfood`, các gói AI đã cài và log terminal backend. Vẫn có thể nhập món thủ công.
- PowerShell chặn `npm.ps1`: dùng `npm.cmd` như các lệnh ở trên; không cần thay đổi execution policy.

Chạy kiểm thử khi cần:

```powershell
# Tại thư mục gốc
npm.cmd --prefix frontend test
$env:VITE_API_URL = '/api' # cùng origin; upstream chỉ ở Vercel server environment
npm.cmd --prefix frontend run build
& backend/.venv/Scripts/python.exe -m pytest -q ai/tests/evaluation

# Chuyển sang thư mục backend để chạy test backend
Set-Location backend
& .\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
```

Xem thêm [hướng dẫn backend](./backend/README.md) và [quy trình E2E](./docs/E2E_TESTING.md) để biết chi tiết về API, dữ liệu demo và kiểm thử MySQL.

## Chuẩn bị triển khai Internet

Hướng dẫn Vercel + Railway + MySQL, báo cáo readiness, biến môi trường và checklist:
[docs/deployment/README.md](./docs/deployment/README.md).
