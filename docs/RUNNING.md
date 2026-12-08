# Chạy NutriPlan: frontend, backend, MySQL và AI VietFood

## Khởi động

Từ thư mục gốc dự án:

```powershell
npm.cmd run dev
```

Mở URL launcher in ra, mặc định [giao diện](http://127.0.0.1:5173) và
[Swagger](http://127.0.0.1:8000/docs). Dừng bằng Ctrl+C.
Model chạy trong backend, không cần server AI riêng hay API key.

Launcher tìm Python trong `backend/.venv`, rồi `.venv` ở gốc, rồi Python hệ thống.
Có thể đặt `NUTRIPLAN_PYTHON` để chọn interpreter. Nếu cổng bận, launcher chọn
cổng trống và cấu hình Vite proxy đúng backend tương ứng. Frontend gọi `/api`,
Vite bỏ tiền tố này khi chuyển tới FastAPI.

Backend nạp model và chạy thử trước khi sẵn sàng; lần đầu có thể mất khoảng một
phút. Launcher chờ tối đa 120 giây. Mặc định không tự khởi động lại backend khi
sửa mã để tránh ngắt quá trình nhận diện. Khi phát triển, có thể bật:

```powershell
$env:NUTRIPLAN_RELOAD = '1'
npm.cmd run dev
```

## Cấu hình AI và database

Giữ nguyên `DATABASE_URL` của bạn trong `backend/.env`; thêm hoặc sửa:

```dotenv
VISION_PROVIDER=vietfood
```

Không cần `VISION_URL` cho model local. Không commit mật khẩu database.
`/health` chỉ báo `vision: ok` sau khi kiểm tra checkpoint, kho dữ liệu và chạy
thử suy luận thành công. `/services/vision` trả `provider: vietfood`,
`processing: local`, `maxImages: 1`; không cung cấp độ tin cậy khẩu phần.
Khi thiếu thư viện hoặc model hỏng, giao diện vẫn cho chọn món thủ công.

Các tài nguyên local cần giữ:

- `ai/models/vietfood/models/food_detector.pt`
- `ai/models/vietfood/models/portion_foodcnn_v2.pt`
- Cấu hình, manifest và danh sách lớp trong `ai/models/vietfood`.

Một số tài nguyên này đang được Git bỏ qua. Chuyển sang máy khác cần chép chúng
riêng. Adapter kiểm tra SHA-256 theo manifest trước khi sử dụng checkpoint.
Chế độ local tắt tải model tự động, tự cài thư viện và đồng bộ Ultralytics.

Máy hiện tại đã cài PyTorch 2.11.0 CPU, torchvision 0.26.0 và Ultralytics 8.3.253
trong `.venv` ở gốc; đã nhập 150 món VietFood vào database `nutrition_ai` và bổ
sung cột `FOOD_ITEM.vietfood_food_id`. Lệnh nhập danh mục có thể chạy lại mà giữ
ID món theo KB. Không reset dữ liệu khi khởi động.

## Danh mục dinh dưỡng và dị nguyên

- [nutrition.csv](../data/knowledge_base/vietfood/data/nutrition.csv) là nguồn danh mục
  cho backend. Mỗi hàng có một `food_id`, các chỉ số trên 100 g phần ăn được và
  thông tin bản ghi nguồn. Giá trị `0` có tên cột trong `missing_nutrients` biểu thị
  chỉ số chưa có số liệu. Khi tìm được nguồn, cập nhật giá trị và bỏ tên chỉ số
  khỏi danh sách này.
- [food_allergens.csv](../data/knowledge_base/vietfood/data/food_allergens.csv)
  dùng cùng `food_id`. Mỗi món có một hàng cho từng nhóm dị nguyên trong hồ sơ.
  Điền `contains` khi bản ghi xác định được thành phần, `possible` khi nguồn chỉ
  cho phép nhận diện khả năng có mặt, và `unknown` khi chưa có căn cứ. Hai trạng thái
  đầu yêu cầu loại căn cứ, nội dung căn cứ và liên kết nguồn. Mã `shellfish` của
  NutriPlan bao gồm cả giáp xác và nhuyễn thể. Không dùng hàng `unknown` để suy ra
  công thức hoặc tình trạng tiếp xúc chéo.
- Chạy `python ai/src/rag/vietfood_kb.py validate` ở thư mục gốc để kiểm tra hai bảng.
  Sau khi sửa dinh dưỡng, chạy `python -m app.db.vietfood_catalog` trong thư mục
  `backend` để đồng bộ MySQL. Khởi động lại backend để nạp bảng dị nguyên mới.
- Tài liệu y khoa trong `clinical_kb.json` lưu căn cứ tham khảo. Luồng đánh giá bữa
  ăn dùng CSV để tra dị nguyên và đọc các quy tắc đã xác minh từ MySQL.

## Cài trên máy mới

Cần Python tương thích PyTorch, Node.js tương thích Vite và MySQL đã khởi tạo.
Cấu hình đã kiểm tra: Windows, Python 3.14.3, Node.js 24.21.0.

```powershell
# Tại thư mục gốc; chỉ tạo venv nếu chưa có
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e './backend[dev]'
.\.venv\Scripts\python.exe -m pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r ai/requirements.txt
npm.cmd --prefix frontend install
# Chỉ sao chép cấu hình khi chưa có backend/.env
Copy-Item backend/.env.example backend/.env
```

Điền `DATABASE_URL` thật trước khi chạy tiếp. Database mới dùng
[schema.sql](../backend/app/db/schema.sql). Với database cũ đã có các bảng cơ sở:

```powershell
Push-Location backend
..\.venv\Scripts\python.exe -m app.db.migrate_e2e --check
..\.venv\Scripts\python.exe -m app.db.migrate_e2e
..\.venv\Scripts\python.exe -m app.db.vietfood_catalog
Pop-Location
npm.cmd run dev
```

## Giải thích đánh giá bằng LLM cục bộ

Tại thư mục `backend`, dùng Python của dự án để khởi động llama.cpp với model GGUF đã cài:

```powershell
$assets = Join-Path $env:LOCALAPPDATA 'NutriPlan/llm'
..\.venv\Scripts\python.exe -m app.local_llm --server (Join-Path $assets 'b13043-vulkan/llama-server.exe') --model (Join-Path $assets 'qwen2.5-1.5b-instruct-q4_k_m.gguf')
```

Giữ tiến trình này cùng backend và frontend. **Nêu ý nghĩa** gọi model tại
`127.0.0.1:8081` mỗi lần bấm. Yêu cầu chỉ chứa trạng thái đánh giá và câu giải thích
có sẵn để chọn. Kiểm tra `/services/explanation` để xem model có sẵn sàng hay không.

## Nhận diện một bữa ăn

1. Tạo phiên gia đình hoặc dùng phiên đã có.
2. Trong **Cài đặt**, bật **Lưu hồ sơ sức khỏe**, sau đó thêm thành viên ở **Gia đình**.
3. Vào **Chụp bữa ăn**, chọn thành viên, loại bữa và một ảnh JPEG/PNG/WebP tối đa 8 MB.
4. Khi hiện **AI VietFood đã sẵn sàng**, nhấn **Nhận diện món ăn**.
5. Kiểm tra tên món, chọn biến thể dinh dưỡng phù hợp và sửa gram rồi nhấn
   **Xác nhận món và gram**. Có thể bỏ gợi ý sai và thêm từ danh mục.
6. Bản nháp được lưu vào MySQL; có thể mở lại từ **Nhật ký**. Đánh giá và xác nhận
   chỉ khả dụng khi dữ liệu hồ sơ, dinh dưỡng và bộ quy tắc đáp ứng yêu cầu.

Ảnh được xử lý tại máy chạy backend. Quyền gửi ảnh ra bên ngoài chỉ cần khi dùng
`VISION_PROVIDER=http`; chế độ đó cần thêm URL inference, URL health và quyền
`send_image_to_ai_provider`.

Model hiện là bản thử nghiệm: điểm nhận diện không phải xác suất đã hiệu chuẩn
hay độ tin cậy của gram. Khẩu phần từ FoodCNN chưa được xác minh trên món Việt.
Đã quan sát nhận diện sai dù điểm cao trong lần kiểm tra ảnh; việc kết nối thành
công không chứng minh độ chính xác. Không tự cộng các vùng trùng nhau hoặc tự
chọn món dinh dưỡng thay người dùng. Các luật demo chưa xác minh vẫn bị tắt;
`INSUFFICIENT_DATA` không được đổi thành kết luận an toàn giả lập.

## Kiểm tra

```powershell
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m pytest -q ai/tests/evaluation
Push-Location backend
$env:RUN_MYSQL_SUPPORT_TESTS = '1'
..\.venv\Scripts\python.exe -m pytest -q
Pop-Location
```

Kiểm tra model thật qua API bữa ăn với một ảnh local được model nhận diện và có
ánh xạ vào KB; dữ liệu test MySQL nằm trong giao dịch rollback:

```powershell
$env:RUN_VIETFOOD_TESTS = '1'
$env:VIETFOOD_TEST_IMAGE = 'C:/duong-dan/anh-mon-an.jpg'
Push-Location backend
..\.venv\Scripts\python.exe -m pytest -q -s tests/test_vietfood_inference.py
Pop-Location
```

Test này kiểm tra nạp model, nhận ảnh, trả gợi ý, xác nhận món/gram, tính dinh
dưỡng, đọc lại nhật ký và từ chối ảnh hỏng. Đây là kiểm tra tích hợp, không phải
đánh giá độ chính xác model trên một tập ảnh chuẩn.
