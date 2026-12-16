# NutriPlan

**Hệ thống AI phân tích bữa ăn và đề xuất thực đơn cá nhân hóa theo bệnh lý và sở thích.**

Bài tập lớn học phần **Tương tác người máy (INT2041) - Nhóm 10**, Trường Đại học Công nghệ, Đại học Quốc gia Hà Nội.

[Mã nguồn](https://github.com/hoanganhcq/nutriplan) · [Video demo](https://drive.google.com/file/d/1ipXgFRBMdBQRkhgwsm8_mrH03UOCtMGs/view) · [Đánh giá hệ thống](./evaluation.md)

## Mục lục

- [1. Giới thiệu](#gioi-thieu)
- [2. Hướng dẫn trải nghiệm](#trai-nghiem)
- [3. Công nghệ và kiến trúc](#kien-truc)
- [4. Chuẩn bị môi trường](#moi-truong)
- [5. Cài đặt và chạy dự án](#cai-dat)
- [6. Cấu hình Vision và LLM](#cau-hinh)
- [7. Kiểm thử và benchmark](#kiem-thu)
- [8. Xử lý lỗi thường gặp](#xu-ly-loi)
- [9. Cấu trúc mã nguồn và tài liệu](#tai-lieu)
- [10. Nhóm thực hiện](#nhom-thuc-hien)

<a id="gioi-thieu"></a>

## 1. Giới thiệu

NutriPlan hỗ trợ cá nhân và người chuẩn bị bữa ăn trong gia đình ghi nhận món ăn, theo dõi dinh dưỡng và lựa chọn thực đơn dựa trên hồ sơ từng thành viên.

| Chức năng | Người dùng có thể làm gì? |
| --- | --- |
| **UC1 - Phân tích bữa ăn** | Tải 1-5 ảnh, nhận gợi ý món và khối lượng, chọn biến thể, sửa gram hoặc thêm món thủ công; xem dinh dưỡng, lưu ý có nguồn và ghi nhận vào nhật ký. |
| **UC2 - Đề xuất thực đơn** | Sinh thực đơn cá nhân một ngày theo mục tiêu kcal, bệnh lý, dị ứng và sở thích; khóa/đổi món, sinh lại, hoàn tác và xuất PDF/HTML. Có thêm gợi ý bữa ăn chung cho gia đình. |
| Tài khoản và hồ sơ | Đăng ký/đăng nhập bằng email hoặc số điện thoại và mật khẩu; thêm, sửa, xóa thành viên; quản lý quyền đồng ý xử lý dữ liệu. |
| Nhật ký | Xem lại bữa ăn và bản nháp, lọc theo thành viên/ngày, theo dõi tổng dinh dưỡng. |

Danh mục hiện có **335 mục thực phẩm chuẩn 100 g**; mô hình hỗ trợ **57 lớp món ăn**. Hồ sơ hỗ trợ bốn nhóm bệnh lý người lớn: **đái tháo đường, bệnh thận, tim mạch và tăng huyết áp**, cùng tám nhóm dị nguyên: sữa, trứng, đậu phộng, hạt cây, đậu nành, lúa mì, cá và hải sản có vỏ.

### Nguyên tắc tương tác và giới hạn

- **Người dùng kiểm tra kết quả AI:** tên món và gram từ ảnh là gợi ý, cần xác nhận hoặc chỉnh sửa trước khi ghi nhận.
- **Tính toán có căn cứ:** dinh dưỡng được tính từ dữ liệu danh mục và gram đã xác nhận; LLM hỗ trợ diễn giải, không thay thế phép tính hay tự quyết định ngưỡng bệnh lý.
- **Minh bạch khi thiếu dữ liệu:** chỉ số chưa có nguồn không được hiểu là 0; `INSUFFICIENT_DATA` không có nghĩa là bữa ăn an toàn.
- **Giữ ràng buộc cứng:** nếu không tìm được thực đơn phù hợp, hệ thống thông báo để người dùng điều chỉnh thay vì âm thầm bỏ ràng buộc.
- **Phạm vi học thuật:** mô hình khẩu phần còn thử nghiệm; dữ liệu cân thật, đánh giá chuyên gia và nghiên cứu khả dụng với người dùng thật còn cần bổ sung. Kết quả benchmark không phải kiểm định lâm sàng.

NutriPlan **không chẩn đoán, kê đơn, điều chỉnh thuốc hoặc thay thế chuyên gia y tế**. Tư vấn bệnh lý người lớn không áp dụng cho trẻ dưới 18 tuổi; phụ nữ mang thai nằm ngoài phạm vi tư vấn hiện tại.

<a id="trai-nghiem"></a>

## 2. Hướng dẫn trải nghiệm

Người chỉ muốn xem sản phẩm có thể bắt đầu bằng [video demo](https://drive.google.com/file/d/1ipXgFRBMdBQRkhgwsm8_mrH03UOCtMGs/view). Để tự trải nghiệm, làm theo hướng dẫn cài đặt bên dưới và chạy dự án trên máy của bạn. Nếu chưa cấu hình Vision, vẫn có thể dùng luồng nhập món thủ công.

### Bắt đầu với tài khoản và gia đình

1. Chọn **Đăng ký**, nhập tên gia đình, email hoặc số điện thoại, mật khẩu từ **12 đến 128 ký tự**, rồi đồng ý điều khoản. Đây là đăng ký bằng thông tin liên hệ, không phải đăng nhập Google/OAuth.
2. Những lần sau, chọn **Đăng nhập** bằng tài khoản đã tạo.
3. Mở **Gia đình**, thêm ít nhất một thành viên và cấp quyền **Lưu hồ sơ sức khỏe** ngay trên biểu mẫu khi được yêu cầu.
4. Điền tuổi, thông tin cơ thể, bệnh lý, dị ứng, khẩu vị, kết cấu món và mục tiêu kcal theo nhu cầu. Khi demo/kiểm thử, dùng hồ sơ giả lập.

### UC1 - Ghi lại và phân tích bữa ăn

1. Mở **Chụp bữa ăn**, chọn người ăn và loại bữa.
2. Tải **1-5 ảnh JPEG/PNG/WebP**, tối đa **8 MB mỗi ảnh**, rồi chọn **Nhận diện món ăn** khi Vision sẵn sàng.
3. Kiểm tra từng gợi ý, chọn đúng biến thể và sửa số gram. Có thể bỏ gợi ý sai, khoanh món bị bỏ sót hoặc tìm món trong danh mục để thêm thủ công.
4. Xác nhận món và gram, xem tổng dinh dưỡng và chọn **Nêu ý nghĩa** để đọc lời giải thích kèm nguồn. Khi LLM không khả dụng hoặc đầu ra bị chặn, hệ thống có thể dùng nội dung dự phòng từ kho tri thức.
5. Chọn **Ghi nhận bữa ăn vào nhật ký** khi đã hoàn tất kiểm tra. Mở **Nhật ký** để xem chi tiết hoặc tiếp tục bản nháp.

Ghi nhận một bữa ăn chỉ có nghĩa là lưu bữa thực tế, **không chứng nhận bữa đó phù hợp bệnh lý**. Ảnh không được lưu trữ dài hạn theo luồng thông thường; khi mở lại và cần xem vùng khoanh, hãy chọn lại đúng ảnh gốc để đối chiếu mã băm.

### UC2 - Lên thực đơn

1. Mở **Thực đơn**, chọn thành viên và nhập mục tiêu năng lượng trong ngày.
2. Sinh thực đơn, xem ba bữa và các lưu ý theo hồ sơ.
3. Khóa món muốn giữ, đổi món hoặc sinh lại phần chưa khóa; dùng hoàn tác khi cần.
4. Kiểm tra lại thực đơn rồi xuất **PDF/HTML** để xem hoặc in.
5. Với bữa chung, dùng **Hôm nay ăn gì?** để chọn người ăn và khẩu vị; xem khẩu phần riêng từng người, phương án mâm chung hoặc tách riêng.

<a id="kien-truc"></a>

## 3. Công nghệ và kiến trúc

| Thành phần | Công nghệ và vai trò |
| --- | --- |
| Frontend | React 18, React Router 7, Vite; giao diện web và quản lý phiên. |
| Backend | Python, FastAPI, Pydantic; tổ chức router → service → repository, điều phối nghiệp vụ và quyền truy cập. |
| Cơ sở dữ liệu | MySQL 8.4 lưu tài khoản, phiên, hồ sơ, bữa ăn, thực đơn, quyền đồng ý và luật. |
| Vision | PyTorch, Ultralytics YOLO11m và FoodCNNv2; phát hiện món và gợi ý khối lượng. Chạy trong backend hoặc qua dịch vụ HTTP riêng. |
| Kho tri thức và RAG | VietFood KB cung cấp dinh dưỡng, dị nguyên, lời khuyên và nguồn tham khảo; truy xuất ngữ cảnh cho giải thích. |
| LLM | Chuỗi nhà cung cấp Groq → Gemini → llama.cpp tùy cấu hình; kiểm tra đầu ra và dự phòng bằng KB. |
| Kiểm thử | pytest, Node test runner, Playwright, Testing Console và benchmark A-D. |
| Môi trường chạy | Docker Compose hoặc chạy trực tiếp frontend, backend và MySQL trên máy. |

```mermaid
flowchart LR
    Browser[Trình duyệt - React] -->|/api| Proxy[Vite proxy]
    Proxy --> API[FastAPI - dịch vụ nghiệp vụ]
    API --> DB[(MySQL)]
    API --> Vision[Vision local / HTTP]
    API --> KB[VietFood KB - RAG và luật]
    API -.-> LLM[Groq / Gemini / llama.cpp]
```

Frontend gọi cùng nguồn qua `/api`; proxy chuyển tiếp tới backend và bỏ tiền tố này. Khi gọi trực tiếp FastAPI/Swagger, dùng đường dẫn không có `/api`, chẳng hạn `/health` hoặc `/docs`. Cổng QA nội bộ không được chuyển tiếp qua proxy frontend.

<a id="moi-truong"></a>

## 4. Chuẩn bị môi trường

**Chọn một trong hai cách chạy**, không cần khởi động đồng thời cả hai:

| Cách chạy | Cần cài trên máy | Phù hợp với |
| --- | --- | --- |
| **Docker Compose** | Git, Docker Desktop với Linux containers và Compose v2 hỗ trợ `env_file.required` | Chạy cả hệ thống với ít bước thiết lập; không cần cài riêng Python, Node.js hoặc MySQL trên host. |
| **Cài trực tiếp** | Git, Python **3.11+** (khuyến nghị **3.12** như CI), Node.js **20.19.x hoặc 22.12+** và npm, MySQL **8.4** | Phát triển và debug. Các lệnh bên dưới dùng Windows PowerShell và Python 3.12. |

Nhận diện bằng CPU được hỗ trợ, **không bắt buộc GPU/CUDA**. Lần cài đầu cần Internet để tải dependencies. Groq/Gemini cần API key riêng nếu muốn dùng LLM cloud; nhập món thủ công không cần các key này.

Clone mã nguồn:

```powershell
git clone https://github.com/hoanganhcq/nutriplan.git
Set-Location nutriplan
```

Nếu đã có checkout, không clone đè và không ghi đè cấu hình cá nhân. **Các lệnh dưới đây bắt đầu tại thư mục gốc dự án**, trừ khi có ghi khác. Dùng `npm.cmd` trên PowerShell để tránh lỗi chặn `npm.ps1`.

<a id="cai-dat"></a>

## 5. Cài đặt và chạy dự án

### Cách A - Chạy bằng Docker Compose

**1. Tạo cấu hình local nếu chưa có:**

```powershell
if (-not (Test-Path ./backend/.env)) {
    Copy-Item ./backend/.env.example ./backend/.env
}
if (-not (Test-Path ./backend/.env.mysql)) {
    Copy-Item ./backend/.env.mysql.example ./backend/.env.mysql
}
```

[Cấu hình MySQL mẫu](./backend/.env.mysql.example) có sẵn thông tin dành cho development. Có thể thay `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_ROOT_PASSWORD`; giữ `MYSQL_DATABASE=nutriplan`. Cờ `--env-file` bên dưới giúp các dịch vụ dùng cùng cấu hình. Không commit mật khẩu thực tế.

**2. Kiểm tra hai checkpoint đã có sau khi clone:**

```powershell
Test-Path ./ai/models/vietfood/models/food_detector.pt
Test-Path ./ai/models/vietfood/models/portion_foodcnn_v2.pt
```

Cả hai cần trả `True` để build Vision đầy đủ. Nếu thiếu, lấy đúng gói model từ nhóm và đối chiếu [manifest](./ai/models/vietfood/manifest.json); không thay bằng checkpoint bất kỳ.

**3. Bật Docker Desktop rồi khởi động:**

```powershell
docker compose --env-file ./backend/.env.mysql up -d --build
docker compose --env-file ./backend/.env.mysql ps
```

[Compose](./docker-compose.yml) dựng năm dịch vụ: MySQL, `db-init`, Vision, backend và frontend. `db-init` tạo schema/migration và nhập catalog; trạng thái `Exited (0)` của dịch vụ này là bình thường. Lần build đầu có thể lâu do tải PyTorch. Backend chờ database và bước khởi tạo hoàn tất.

| Dịch vụ | Địa chỉ trên máy |
| --- | --- |
| Giao diện | http://127.0.0.1:5173 |
| Swagger API | http://127.0.0.1:8000/docs |
| Kiểm tra sẵn sàng | http://127.0.0.1:8000/health/ready |
| Vision | http://127.0.0.1:8001/health/ready |
| MySQL cho Workbench/client trên host | `127.0.0.1:3309` |

**Lưu ý về cổng:** `3309` là cổng host mặc định của Compose hiện tại; bên trong mạng Docker, backend kết nối `mysql:3306`. Biến `DATABASE_URL` và Vision trong Compose được đặt ở cấp service, ưu tiên hơn giá trị trong cấu hình backend. Muốn đổi cổng host, thêm `MYSQL_PORT` vào cấu hình dùng với `--env-file`.

Xem log và dừng các container của dự án khi cần:

```powershell
docker compose --env-file ./backend/.env.mysql logs --tail 100 backend vision
docker compose --env-file ./backend/.env.mysql stop
```

Chạy lại bằng lệnh `up` ở trên. Dữ liệu MySQL nằm trong named volume; không dùng tùy chọn xóa volume nếu muốn giữ dữ liệu. **Compose là cấu hình demo/development local**, có cổng QA không yêu cầu token; không dùng nguyên cấu hình này để công khai trên Internet.

### Cách B - Cài trực tiếp trên Windows PowerShell

#### Bước 1 - Cài dependencies

Kiểm tra runtime đã cài:

```powershell
git --version
py -0p
node --version
npm.cmd --version
```

Tạo venv riêng cho backend và cài dependencies:

```powershell
if (-not (Test-Path ./backend/.venv/Scripts/python.exe)) {
    py -3.12 -m venv ./backend/.venv
}
& ./backend/.venv/Scripts/python.exe -m pip install -e './backend[dev]'
npm.cmd --prefix frontend ci
if (-not (Test-Path ./backend/.env)) {
    Copy-Item ./backend/.env.example ./backend/.env
}
```

Nếu không có Python 3.12, chọn một phiên bản tương thích đã cài từ kết quả `py -0p`. Không cần kích hoạt venv: dùng trực tiếp interpreter như trên. Trên Linux/macOS, dùng `python3 -m venv backend/.venv`, thay đường dẫn interpreter bằng `./backend/.venv/bin/python` và dùng `npm` thay `npm.cmd`.

#### Bước 2 - Cấu hình MySQL

Khởi động MySQL và sửa [cấu hình backend](./backend/.env.example) đã sao chép, tối thiểu:

```dotenv
ENVIRONMENT=development
DATABASE_URL=mysql://nutriplan_user:your_password@127.0.0.1:3306/nutriplan
CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
VISION_PROVIDER=unavailable
```

Thay user, mật khẩu và cổng theo MySQL thực tế. `3306` ở ví dụ này dành cho MySQL cài trực tiếp; nếu dùng MySQL của Compose từ host thì dùng **3309** và thông tin đăng nhập tương ứng. Mẫu backend cũ có thể ghi `3308`, không mặc định coi đó là cổng MySQL đang chạy.

Tài khoản khởi tạo cần quyền tạo/sửa bảng và index; nếu database chưa có, cần tạo database `nutriplan` trước hoặc có quyền `CREATE DATABASE`. Mật khẩu chứa `@`, `:`, `/`, `%` cần URL-encode trong URL kết nối.

#### Bước 3 - Khởi tạo schema và nhập danh mục

```powershell
Push-Location backend
& ./.venv/Scripts/python.exe -m app.db.dev_db init
& ./.venv/Scripts/python.exe -m app.db.vietfood_catalog
Pop-Location
```

`init` tạo cấu trúc còn thiếu và chạy migration bổ sung. Lệnh catalog nhập danh mục VietFood cùng các luật hiện hành, có thể chạy lại mà không nhân đôi món. **Vẫn cần nhập catalog nếu chỉ dùng món thủ công.** Không cần chạy `dev_db seed`: lệnh đó tạo dữ liệu minh họa chưa xác thực, không phải catalog chính thức. Các lệnh ở mục này chỉ dùng với database local, không chạy lên database đang phục vụ người dùng.

#### Bước 4 - Bật nhận diện ảnh nếu cần

Bỏ qua bước này nếu chỉ muốn nhập món thủ công:

```powershell
& ./backend/.venv/Scripts/python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
& ./backend/.venv/Scripts/python.exe -m pip install -r ./ai/requirements.txt
& ./backend/.venv/Scripts/python.exe -m pip check
```

Kiểm tra hai checkpoint theo Cách A, rồi đổi `VISION_PROVIDER=vietfood` trong cấu hình backend. Model chạy trên CPU của backend, không cần mở thêm server Vision hoặc tunnel cho cách chạy này.

#### Bước 5 - Chạy ứng dụng

Tại gốc dự án:

```powershell
npm.cmd run dev
```

Launcher khởi động FastAPI và Vite, ưu tiên Python trong venv backend, cấu hình proxy và in địa chỉ thực tế. Mặc định dùng giao diện **http://127.0.0.1:5173**, API **http://127.0.0.1:8000**; nếu cổng bận, launcher tìm cổng trống. Dừng bằng **Ctrl+C**. MySQL cần được bật riêng.

<details>
<summary>Chạy backend và frontend trong hai terminal riêng</summary>

Terminal 1, bắt đầu từ gốc dự án:

```powershell
Set-Location backend
& ./.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Terminal 2, bắt đầu từ gốc dự án:

```powershell
$env:DEV_API_TARGET = 'http://127.0.0.1:8000'
npm.cmd --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

</details>

Kiểm tra sau khi khởi động:

- `/health/live`: tiến trình API hoạt động.
- `/health/ready`: database/schema sẵn sàng; không yêu cầu Vision hoặc LLM phải bật.
- `/health`: trạng thái các dịch vụ, trong đó `services.db` cần là `ok`.
- `/services/vision`: trạng thái và khả năng của Vision.
- `/docs`: Swagger để xem hợp đồng API hiện tại. Trang gốc backend trả `404` là bình thường.

**Những lần chạy sau:** bật MySQL và chạy `npm.cmd run dev`. Khi dependency thay đổi, cài lại backend/frontend; khi schema/catalog thay đổi, chạy lại Bước 3. Không tạo lại venv hoặc ghi đè cấu hình sau mỗi lần pull code.

<a id="cau-hinh"></a>

## 6. Cấu hình Vision và LLM

### Biến môi trường chính

Backend đọc cấu hình từ file trong thư mục làm việc [backend](./backend/), không tự đọc file ở gốc repository. Tham khảo [mẫu backend](./backend/.env.example), [mẫu frontend](./frontend/.env.example) và [mẫu Vision](./ai/.env.example).

| Biến | Mục đích |
| --- | --- |
| `DATABASE_URL` | Kết nối MySQL; bắt buộc khi chạy backend trực tiếp. |
| `ENVIRONMENT` | `development` cho local; `production` yêu cầu cấu hình triển khai tương ứng. |
| `CORS_ORIGINS` | Mảng JSON gồm các origin frontend được phép, không có đường dẫn hoặc ký tự `*`. |
| `VISION_PROVIDER` | `unavailable`: nhập thủ công; `vietfood`: model trong backend; `http`: Vision bên ngoài. `mock` chỉ dành cho test/demo. |
| `VISION_URL`, `VISION_HEALTH_URL` | URL inference và readiness, cần đặt cả hai nếu chọn `http`. |
| `VISION_HTTP_CONTRACT`, `VISION_API_KEY` | Hợp đồng và key của dịch vụ Vision; dùng `vietfood-v1` với dịch vụ VietFood đi kèm. |
| `VISION_HTTP_FALLBACK_LOCAL` | Cho phép chuyển sang model local khi HTTP Vision lỗi; máy backend phải có đủ model/dependencies. |
| `LLM_PROVIDER_ORDER` | Thứ tự `groq,gemini,local`; nguồn không đủ cấu hình sẽ được bỏ qua. |
| `GROQ_API_KEY`, `GROQ_MODEL` | Key Groq và model; `auto` dùng cơ chế chọn/dự phòng model trong mã nguồn. |
| `OPENAI_BASE_URL`, `OPENAI_MODEL`, `OPENAI_API_KEY` | Cấu hình endpoint tương thích OpenAI, gồm Gemini dự phòng trong chuỗi provider. |
| `LOCAL_LLM_HOST`, `LOCAL_LLM_PORT`, `LOCAL_LLM_MODEL` | Kết nối llama.cpp, mặc định `127.0.0.1:8081`, alias `nutriplan-local`. |
| `DEV_API_TARGET` | Đích proxy Vite khi chạy local, mặc định `http://127.0.0.1:8000`. |
| `VITE_API_URL` | Nếu đặt, phải là `/api`; frontend gọi backend thông qua proxy cùng nguồn. |
| `TESTING_CONSOLE_ENABLED`, `TESTING_CONSOLE_AUTH_REQUIRED` | Bật/tắt và kiểm soát xác thực cổng QA. Launcher local bật QA không token; chạy Uvicorn trực tiếp dùng mặc định trong Settings/cấu hình. |

Giữ API key, mật khẩu và token ở backend hoặc biến môi trường phía server, **không đặt trong `VITE_*`**. Không commit cấu hình chứa bí mật. Khởi động lại dịch vụ sau khi sửa cấu hình; không sửa file mẫu để lưu key cá nhân.

### LLM cloud - tùy chọn

Ví dụ cấu hình backend cho Groq:

```dotenv
LLM_PROVIDER_ORDER=groq,gemini,local
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=auto
```

Thay giá trị minh họa bằng key của bạn. Nếu dùng Gemini dự phòng, đặt thêm:

```dotenv
OPENAI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
OPENAI_MODEL=your_available_gemini_model
OPENAI_API_KEY=your_gemini_api_key
```

Không bắt buộc cấu hình tất cả provider. Hết hạn mức, lỗi mạng hoặc đầu ra không hợp lệ có thể kích hoạt provider tiếp theo hay mẫu KB; kết quả dự phòng không nên được báo cáo như một lần gọi LLM thành công. Xem [hướng dẫn vận hành](./docs/RUNNING.md) để biết thêm về timeout, quyền xử lý dữ liệu và ngữ cảnh gửi đi.

### LLM cục bộ - tùy chọn

Chuẩn bị `llama-server` và model GGUF tương thích. Đặt `LOCAL_MEDICAL_LLM_API_KEY` thành một khóa riêng trong cấu hình backend trước khi chạy; launcher yêu cầu biến này. Sau đó chạy trong terminal riêng từ thư mục backend:

```powershell
Set-Location backend
& ./.venv/Scripts/python.exe -m app.local_llm --server 'C:/models/llama-server.exe' --model 'C:/models/model.gguf'
```

Các đường dẫn trên là ví dụ, cần thay bằng vị trí thật. Giữ alias/port và `LOCAL_MEDICAL_LLM_API_KEY` đồng nhất giữa backend với tiến trình local. GGUF và binary llama.cpp không được cài tự động bằng dependencies backend.

<a id="kiem-thu"></a>

## 7. Kiểm thử và benchmark

Chạy các kiểm tra cơ bản từ gốc dự án sau khi đã cài dependencies:

```powershell
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
& ./backend/.venv/Scripts/python.exe ./ai/src/rag/vietfood_kb.py validate
& ./backend/.venv/Scripts/python.exe -m pytest -q ./ai/tests/evaluation
```

Backend có runner tạo **MySQL tạm riêng**, không dùng database đang phục vụ ứng dụng:

```powershell
& ./backend/.venv/Scripts/python.exe ./backend/scripts/test_isolated_mysql.py
```

Runner cần binary `mysqld` trên máy hoặc trong thư mục MySQL chuẩn được hỗ trợ. Chỉ có MySQL trong container chưa đáp ứng điều kiện chạy runner này trên host. Với Playwright, chuẩn bị trình duyệt trước:

```powershell
Push-Location frontend
npx.cmd playwright install chromium
npm.cmd run test:e2e
Pop-Location
```

### Cổng QA và bốn bộ benchmark

Launcher `npm.cmd run dev` in địa chỉ **QA Console**, mặc định http://127.0.0.1:8000/internal/testing/ui. Mở trực tiếp cổng backend, không đi qua `/api` của frontend. Các ô kiểm thử có thể báo thiếu tiền điều kiện nếu chưa cài model, Chromium, MySQL server hoặc key LLM. Xem [hướng dẫn Testing Console](./docs/testing_console.md) để cấu hình xác thực riêng khi cần.

| Bộ | Phạm vi |
| --- | --- |
| A - Vision | Nhận diện, độ phủ lớp, gợi ý khẩu phần và độ trễ. |
| B - RAG/LLM | Truy xuất bằng chứng, chất lượng ngữ cảnh, guardrails và dữ liệu định danh. |
| C - Thực đơn | Ràng buộc, dị nguyên, bệnh lý, năng lượng, chỉnh sửa và độ trễ. |
| D - E2E | Luồng HTTP từ đầu đến cuối, xử lý lỗi và ranh giới truy cập. |

Đọc [báo cáo đánh giá](./evaluation.md), [cách chạy benchmark](./benchmarks/README.md) và [kết luận release gate](./benchmarks/summary/release_gate.csv). Các số đo phụ thuộc tập mẫu, môi trường và `run_id`; không đồng nhất mục tiêu thiết kế với kết quả đã đạt, không coi test tự động là đánh giá chuyên gia hay kiểm thử khả dụng với người dùng thật.

<a id="xu-ly-loi"></a>

## 8. Xử lý lỗi thường gặp

| Hiện tượng | Cách kiểm tra/xử lý |
| --- | --- |
| `py -3.12` không tìm thấy Python | Xem `py -0p`, cài Python hoặc chọn phiên bản tương thích đã có; không copy venv từ máy khác. |
| PowerShell chặn `npm.ps1` | Dùng `npm.cmd` và `npx.cmd` như hướng dẫn. |
| Docker chưa kết nối / build không chạy | Bật Docker Desktop, chọn Linux containers; kiểm tra Compose hỗ trợ cú pháp cấu hình hiện tại. |
| MySQL `Access denied`, không kết nối hoặc `/health/ready` trả 503 | Kiểm tra user/password, database, schema và cổng: MySQL native thường `3306`, Compose trên host mặc định `3309`, trong Docker là `mysql:3306`. |
| Đăng ký lỗi vì thiếu bảng Account | Chạy lại bước khởi tạo schema trên database local; với staging, dùng runbook nâng cấp Account, không reset dữ liệu. |
| Danh mục món trống | Chạy `app.db.vietfood_catalog` sau migration; không thay bằng seed mô phỏng. |
| Vision chưa sẵn sàng | Kiểm tra provider, hai checkpoint, manifest, torch/torchvision và dependencies AI; dùng món thủ công trong lúc xử lý. |
| HTTP Vision lỗi | Kiểm tra cả URL inference/readiness, contract, key khớp và trạng thái dịch vụ Vision. |
| LLM dùng mẫu dự phòng | Kiểm tra provider, key, quota và log; khởi động lại sau khi sửa cấu hình. Luồng KB không đồng nghĩa LLM cloud đang hoạt động. |
| `CONSENT_REQUIRED` hoặc chưa lưu được thành viên | Cấp quyền lưu hồ sơ trên biểu mẫu; có ít nhất một thành viên trước khi vào các luồng chính. |
| `INSUFFICIENT_DATA` hoặc không sinh được thực đơn | Kiểm tra dữ liệu dinh dưỡng, nguồn luật, dị ứng, kết cấu và mục tiêu kcal; không bỏ ràng buộc để ép thành công. |
| Frontend gọi sai API / lỗi build cấu hình | Giữ `VITE_API_URL=/api`, đặt `DEV_API_TARGET` đúng backend local; không đưa secret vào `VITE_*`. |
| Cổng đang bận | Dùng URL launcher in ra hoặc đổi `NUTRIPLAN_BACKEND_PORT` / `NUTRIPLAN_FRONTEND_PORT`; nếu chạy hai terminal, cập nhật proxy tương ứng. |

<a id="tai-lieu"></a>

## 9. Cấu trúc mã nguồn và tài liệu

| Thư mục/tài liệu | Nội dung |
| --- | --- |
| [frontend](./frontend/) | Giao diện React, API client, proxy, unit test và Playwright. |
| [backend](./backend/) | FastAPI, nghiệp vụ, repository, schema/migration và test. |
| [ai](./ai/) | Vision, adapter mô hình, RAG và công cụ học/đánh giá. |
| [VietFood KB](./data/knowledge_base/vietfood/) | Dữ liệu dinh dưỡng, dị nguyên, nguồn và lời khuyên. |
| [scripts](./scripts/) | Các script khởi động môi trường phát triển và vận hành Vision. |
| [benchmarks](./benchmarks/) | Bộ A-D, dữ liệu đầu vào, kết quả và công cụ tổng hợp. |
| [Hướng dẫn chạy](./docs/RUNNING.md) | Chi tiết luồng chạy trực tiếp, Vision, LLM và dữ liệu. |
| [Tài liệu backend](./backend/README.md) | API, schema và công cụ backend; đối chiếu Swagger cho hợp đồng hiện tại. |
| [Yêu cầu và kiến trúc](./docs/requirements_architecture/README.md) | Tài liệu kiến trúc, sơ đồ và kiểm kê thành phần. |
| [Đánh giá hệ thống](./evaluation.md) | Phương pháp, kết quả benchmark và giới hạn. |
| [Testing Console](./docs/testing_console.md) | Cổng kiểm thử, điều kiện chạy và cách đọc kết quả. |

Khi theo dõi hoặc đóng góp, kiểm tra `git status` trước khi cập nhật, giữ thay đổi trên nhánh riêng, dùng hồ sơ tổng hợp để test và chạy các kiểm tra liên quan trước khi mở pull request. Khi báo lỗi, ghi phiên bản/commit, hệ điều hành, cách chạy, các bước tái hiện và thông báo đã che bí mật; không gửi cấu hình chứa mật khẩu hoặc token.

<a id="nhom-thuc-hien"></a>

## 10. Nhóm thực hiện

**Học phần:** Tương tác người máy (INT2041) · **Nhóm:** 10 · **Giảng viên hướng dẫn:** TS. Ngô Thị Duyên.

| Thành viên | Mã sinh viên | Vai trò chính |
| --- | --- | --- |
| Nguyễn Văn Hoàng Anh | 24021372 | Quản lý dự án, yêu cầu, HCI và tổng hợp báo cáo. |
| Bùi Quang Huy | 24021513 | UI/UX, frontend, khả năng tiếp cận và kiểm thử giao diện. |
| Đặng Danh Công | 24021396 | Cơ sở dữ liệu, API, backend, tích hợp và kiểm thử. |
| Trương Việt Anh | 24021379 | AI, dữ liệu dinh dưỡng, kho tri thức, luật và đánh giá hệ thống. |

Mô hình, ảnh benchmark, phông chữ và dữ liệu có nguồn/giấy phép riêng. Tham khảo [nguồn ảnh benchmark](./benchmarks/A_vision/ATTRIBUTION.md), [provenance FoodCNN](./ai/models/vietfood/foodcnn_provenance.json) và [giấy phép FoodCNN](./ai/models/vietfood/LICENSE-FoodCNN.txt) khi sử dụng lại tài nguyên.
