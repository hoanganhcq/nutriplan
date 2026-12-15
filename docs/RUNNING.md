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

Danh mục VietFood gồm 300 món và 33 nguyên liệu. Lệnh nhập đồng bộ theo
`FOOD_ITEM.vietfood_food_id` và giữ ID các món đã có. Chạy migration trước khi
nhập danh mục để tạo cột lưu gợi ý nhận diện trong bản nháp.

Ở màn hình xem kết quả, khung vàng là gợi ý AI, khung xanh là món đã xác nhận.
Chọn **Khoanh món chưa nhận diện**, kéo một vùng rồi tìm món và xác nhận khẩu phần.
Khi mở lại bữa ăn, chọn lại đúng tệp ảnh gốc để xem các khung đã lưu. Máy chủ lưu
tọa độ và mã băm của ảnh. Bản nháp tạo trước bản cập nhật cần tải ảnh và nhận diện
lại để có khung.

## Danh mục dinh dưỡng và dị nguyên

- [nutrition.csv](../data/knowledge_base/vietfood/data/nutrition.csv) lưu các chỉ số
  trên 100 g phần ăn được. `extra_nutrients` lưu các chỉ số mở rộng có số liệu,
  với tên và đơn vị trong `nutrient_definitions.json`. `nutrient_sources` ghi
  nguồn quy đổi từ khẩu phần đã công bố hoặc công thức tham chiếu.
  `missing_nutrients` phân biệt số 0 thay thế với số 0 được công bố.
- [food_allergens.csv](../data/knowledge_base/vietfood/data/food_allergens.csv)
  dùng cùng `food_id`. Mỗi món có một hàng cho từng nhóm dị nguyên trong hồ sơ.
  Điền `contains` khi bản ghi xác định được thành phần, `possible` khi nguồn chỉ
  cho phép nhận diện khả năng có mặt, và `unknown` khi chưa xác định được thành phần.
  `allergen_flag=1` bật cảnh báo cho `contains` hoặc `possible`.
  `allergen_flag=0` đi cùng `unknown` và biểu thị thiếu căn cứ để bật cảnh báo.
  Mỗi hàng có loại căn cứ, nội dung căn cứ và liên kết nguồn. Với công thức tham khảo
  hoặc nước chấm tùy cách phục vụ, dùng `possible`. Mã `shellfish` của
  NutriPlan bao gồm cả giáp xác và nhuyễn thể. Không dùng hàng `unknown` để suy ra
  công thức hoặc tình trạng tiếp xúc chéo.
- `absent_in_recipe` áp dụng cho công thức tham chiếu có thành phần rõ ràng,
  gồm cả món một nguyên liệu chế biến nguyên vị. Khi gợi ý cho người dị ứng,
  NutriPlan dùng trạng thái này để lọc món và nhắc kiểm tra tiếp xúc chéo.
- Bữa ăn dùng 11 chỉ số chính và các chỉ số mở rộng theo khẩu phần. Danh
  sách dị nguyên của từng món hiển thị các dòng có cờ `1`, phân biệt thành phần
  ghi nhận và thành phần có thể có. Dị nguyên trùng hồ sơ được đánh dấu trong
  bữa ăn và đưa vào ngữ cảnh của phần Nêu ý nghĩa.
- Chạy `python ai/src/rag/vietfood_kb.py validate` ở thư mục gốc để kiểm tra hai bảng.
  Sau khi sửa dinh dưỡng, chạy `python -m app.db.vietfood_catalog` trong thư mục
  `backend` để đồng bộ MySQL. Khởi động lại backend để nạp bảng dị nguyên mới.
- `nutrition_advice.json` là kho lời khuyên dùng chung cho **Nêu ý nghĩa** và
  **Hôm nay ăn gì?**. Mỗi lời khuyên có mã và mục trích dẫn trong `sources.json`.
  `clinical_kb.json` giữ các trích đoạn chuyên khoa dùng trong kiểm tra RAG.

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

## LLM cho giải thích dinh dưỡng và bệnh lý

Trong `backend/.env`, điền khóa Groq vào `GROQ_API_KEY` rồi khởi động lại backend. Dùng `LLM_PROVIDER_ORDER=groq,gemini,local` và `GROQ_MODEL=auto`. Giữ khóa trong cấu hình backend.

Chế độ `auto` đọc danh sách model bằng khóa đã cấu hình, ưu tiên `openai/gpt-oss-120b`, rồi đến `openai/gpt-oss-20b`. Đây là các model đa năng có trong hạn mức gói miễn phí được công bố. Có thể đặt `GROQ_MODEL` thành một ID model văn bản hỗ trợ JSON trong danh sách của tài khoản. [Danh sách model Groq](https://console.groq.com/docs/models) · [Hạn mức API](https://console.groq.com/docs/rate-limits)

Khai báo `OPENAI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai`, `OPENAI_MODEL` và `OPENAI_API_KEY` nếu dùng Gemini dự phòng. `LLM_TIMEOUT_S` và `LLM_MAX_RETRIES` giới hạn thời gian và số lần thử lại. Khi mọi nguồn LLM gián đoạn, backend dùng lời khuyên từ KB theo chế độ dự phòng hiện có.

Backend chỉ gửi ngữ cảnh dinh dưỡng và bằng chứng đã lược bỏ định danh. Luồng **Bệnh lý** dùng quyền `llm_explanation` hiện có. Nhật ký backend ghi `llm_provider`, `llm_model`, `latency_ms`, `fallback_reason` và trạng thái guardrail. Có thể kiểm tra kết nối bằng ô **LLM live smoke** trong [cổng QA](testing_console.md).

### Chạy llama.cpp tại máy (tùy chọn)

Tại thư mục `backend`, dùng Python của dự án để khởi động llama.cpp với model GGUF hỗ trợ tiếng Việt đã cài:

```powershell
$assets = Join-Path $env:LOCALAPPDATA 'NutriPlan/llm'
..\.venv\Scripts\python.exe -m app.local_llm --server (Join-Path $assets 'b13043-vulkan/llama-server.exe') --model (Join-Path $assets 'qwen2.5-1.5b-instruct-q4_k_m.gguf')
```

Backend mặc định trỏ tới `LOCAL_LLM_HOST=127.0.0.1`, `LOCAL_LLM_PORT=8081` và `LOCAL_LLM_MODEL=nutriplan-local`. Đặt `LOCAL_MEDICAL_LLM_API_KEY` khớp với khóa của tiến trình local nếu tiến trình yêu cầu xác thực. Khi cổng local đóng, backend bỏ qua nguồn này sau một phép kiểm tra kết nối ngắn.

## Nhận diện một bữa ăn

1. Tạo phiên gia đình hoặc dùng phiên đã có.
2. Trong **Cài đặt**, bật **Lưu hồ sơ sức khỏe**, sau đó thêm thành viên ở **Gia đình**.
3. Vào **Chụp bữa ăn**, chọn thành viên, loại bữa và một ảnh JPEG/PNG/WebP tối đa 8 MB.
4. Khi hiện **AI VietFood đã sẵn sàng**, nhấn **Nhận diện món ăn**.
5. Kiểm tra tên món, chọn biến thể dinh dưỡng phù hợp và sửa gram rồi nhấn
   **Xác nhận món và gram**. Có thể bỏ gợi ý sai và thêm từ danh mục. Các gợi ý
   chưa xác nhận chỉ hiển thị để tham khảo khi đánh giá và ghi nhận bữa.
6. Xem **Tổng dinh dưỡng** rồi bấm **Nêu ý nghĩa**. Backend kiểm chứng giải thích của LLM và hiển thị cùng nguồn. Khi nguồn LLM gián đoạn, màn hình dùng lời khuyên từ KB.
7. Chọn **Ghi nhận bữa ăn vào nhật ký** sau khi xác nhận món và gram. Có thể mở lại bữa
   trong **Nhật ký** để xem kết quả và giải thích.

Tổng dùng số trên 100 g từ danh mục và gram đã xác nhận. Gợi ý từ ảnh được
lưu theo bản nháp để có thể tiếp tục sau khi tải lại trang. Nếu ảnh không có
gợi ý phù hợp, tìm món trong danh mục và nhập gram.

Trên trang chủ, mở **Hôm nay ăn gì?**, chọn bữa, người ăn và khẩu vị từng người.
Backend đọc hồ sơ, lọc món theo dị nguyên và kết cấu, rồi gửi một danh sách phương
án ngắn cho LLM chọn. Kết quả có khẩu phần riêng, tổng theo người và theo bữa.
Các cảnh báo đi cùng mã và nguồn của lời khuyên. Chế độ thực đơn cả ngày nằm tại
**Thực đơn**.

Ảnh được xử lý tại máy chạy backend. Quyền gửi ảnh ra bên ngoài chỉ cần khi dùng
`VISION_PROVIDER=http`; chế độ đó cần thêm URL inference, URL health và quyền
`send_image_to_ai_provider`.

Model hiện là bản thử nghiệm: điểm nhận diện không phải xác suất đã hiệu chuẩn
hay độ tin cậy của gram. Khẩu phần từ FoodCNN chưa được xác minh trên món Việt.

## Học từ nhãn người dùng trong môi trường phát triển

Bật `VISION_FEEDBACK_ENABLED=true` trong `backend/.env` sau khi chạy
`python -m app.db.dev_db init` từ thư mục `backend`. Bật VietFood và chạy LLM
cục bộ theo phần trên. Thiết lập này chỉ có hiệu lực trong môi trường phát triển
và kiểm thử. Giao diện tiếp tục dùng thao tác **Xác nhận món và gram** hiện có.

Backend nối mỗi lựa chọn với mã vùng nhận diện. Món được thêm thủ công mà
không có mã nhận diện không đi vào luồng học. Sau khi phiên đăng xuất, hết hạn
hoặc bị thay token, tác vụ nền đưa nhãn cuối cùng của từng vùng sang LLM.
Với phiên ẩn danh cũ không có thời hạn, tác vụ xét nhãn sau 30 phút kể từ
lần chọn hoặc sửa nhãn. LLM chỉ nhận tên lớp dự đoán, tên món đã chọn và các
biến thể trong danh mục. Bữa ăn bị xóa sẽ xóa luôn phản hồi liên kết.

Phản hồi nằm trong `VISION_LABEL_FEEDBACK`. `decision` trống là đang chờ,
`accepted` là nhãn nhất quán với danh mục, và `needs_review` là nhãn cần xem lại.
Khi LLM tạm thời không trả được kết quả, nhãn tiếp tục chờ và được thử lại.
Có thể kiểm tra tổng số từ MySQL:

```sql
SELECT COALESCE(decision, 'pending') AS review_state, COUNT(*) AS total
FROM VISION_LABEL_FEEDBACK
WHERE selected_at IS NOT NULL
GROUP BY decision;
```

Chỉ nhãn đã duyệt cho đúng phiên bản model, còn khớp với món hiện tại, mới
được dùng để sắp thứ tự các biến thể trong lần nhận diện sau. Mỗi tài khoản
chỉ góp một lượt cho từng cặp lớp và món. Thao tác chọn cuối cùng vẫn thuộc về
người dùng. Thành phần này cập nhật thứ tự gợi ý trên lớp ánh xạ VietFood.
Huấn luyện lại trọng số YOLO cần một tập ảnh và nhãn đã duyệt riêng.

## Huấn luyện liên tục trọng số YOLO

Tác vụ nội bộ dùng một hàng đợi ảnh–nhãn riêng trong
`%LOCALAPPDATA%/NutriPlan/yolo-learning` trên Windows. Người đóng góp gửi cặp ảnh
đã được phép sử dụng và tệp nhãn YOLO đi kèm. Mỗi dòng nhãn có cấu trúc
`class_id x_center y_center width height`. Tọa độ chuẩn hóa từ 0 đến 1 theo ảnh
đã xoay đúng hướng. Lấy mã lớp từ [classes.json](../ai/models/vietfood/classes.json).
Tác vụ lưu bản sao ảnh đã bỏ metadata. Ảnh người dùng chỉ được nhận qua lệnh gửi
tường minh này. Luồng chụp bữa ăn hiện tại tiếp tục dùng phản hồi mã món riêng.

Từ thư mục gốc, gửi một cặp và xem trạng thái:

```powershell
& backend/.venv/Scripts/python.exe -m ai.training.continuous_yolo submit C:/data/mon.jpg C:/data/mon.txt
& backend/.venv/Scripts/python.exe -m ai.training.continuous_yolo status
```

Dùng `submit-dir C:/data/incoming` để gửi cả thư mục có `images/` và `labels/`.
Tên tệp và đường dẫn tương đối của ảnh và nhãn phải tương ứng.

Chạy một phiên bản llama.cpp có hỗ trợ ảnh trên `127.0.0.1:8082` với alias
`nutriplan-yolo-review`, ví dụ:

```powershell
$llama = Join-Path $env:LOCALAPPDATA 'NutriPlan/llm/b13043-vulkan/llama-server.exe'
& $llama -hf ggml-org/Qwen2.5-VL-3B-Instruct-GGUF --alias nutriplan-yolo-review --host 127.0.0.1 --port 8082 -c 8192 --no-webui --no-cache-prompt --log-disable
```

Lệnh trên tải model đa phương thức nếu chưa có trong bộ nhớ đệm. Tác vụ gửi
ảnh gốc đã bỏ metadata, ảnh có đánh số các vùng và nhãn cho LLM cục bộ. LLM phải
xác nhận cả ba tiêu chí: ảnh phù hợp, tất cả lớp và vùng đúng, và không có món
bị bỏ sót. Nếu bất kỳ tiêu chí nào sai, hàng đợi hủy toàn bộ bản sao ảnh và nhãn
của mẫu đó. Tệp đầu vào của người đóng góp được giữ ở vị trí ban đầu.
Có thể gửi lại cùng ảnh với nhãn đã sửa. Cùng một ảnh chỉ có một bản nhãn
đang chờ hoặc đã duyệt trong tập.
Khi LLM tạm thời lỗi, mẫu tiếp tục chờ và được thử lại.

Chuẩn bị thư mục tham chiếu riêng theo cấu trúc YOLO
`images/{train,val,test}` và `labels/{train,val,test}`. Tập `train` gồm dữ liệu
cũ có nhãn để phát lại khi huấn luyện. Tập `val` dùng chọn checkpoint và tập
`test` dùng so sánh checkpoint cũ với mới. Ba tập cần tách ảnh theo nguồn để
tránh rò rỉ giữa các ảnh gần giống nhau. Tác vụ kiểm tra trùng ảnh chính xác
sau chuẩn hóa và giữ cố định các tập tham chiếu giữa các vòng.

```powershell
& backend/.venv/Scripts/python.exe -m ai.training.continuous_yolo watch --reference C:/data/vietfood-reference
```

`watch` tự duyệt mẫu và tự khởi động một vòng khi có ít nhất **100 ảnh mới đã
duyệt**, tối đa một vòng mỗi ngày theo giờ Việt Nam. Lệnh dùng `incoming` và
`review-gold` trong [thư mục dữ liệu của nhóm](../data/continuous_learning/README.md)
theo mặc định. Có thể chỉ định thư mục khác với `--incoming` và `--review-gold`.
Vòng mặc định có 5 epoch trên CPU.
Dùng `--device 0` nếu môi trường Python đã cài PyTorch hỗ trợ CUDA. Checkpoint
chỉ trở thành điểm bắt đầu của vòng sau nếu mAP50–95 tăng ít nhất 0,002 và
recall giảm không quá 0,01 trên tập kiểm định cuối. Dùng `once` để chạy một lượt
hoặc `review` để chỉ chạy bước kiểm duyệt. Quy trình tự phát hành sang Railway và
cách chạy worker nền có trong [hướng dẫn triển khai YOLO](deployment/storage-and-ai.md#triển-khai-vietfood-và-tự-phát-hành-checkpoint).
Xem [báo cáo mô hình ngôn ngữ](reports/llm-nutriplan.md) để đối chiếu cấu hình, đầu vào và số đo.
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
