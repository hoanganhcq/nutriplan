# Cloudflare R2 và AI Inference

## Hiện trạng

Upload hiện được xử lý tạm trong multipart parser/RAM và chuyển cho nhận diện;
không ghi ảnh xuống filesystem, không upload object storage. `MEAL.image_path`
tồn tại trong schema nhưng chưa dùng để lưu ảnh. Nhật ký trả `thumbnailUrl=null`.
MVP nhập thủ công không cần R2, model hay credential inference.

## Đề xuất R2

Giữ bucket private, tắt public access. MVP nên cho BE nhận ảnh qua endpoint hiện có
để kiểm soát session, quyền household, consent và giới hạn trước khi ghi R2.
Không cần CORS bucket nếu mọi trao đổi R2 đi qua BE. Nếu sau này dùng presigned
upload trực tiếp, chỉ allow origin FE cụ thể và xác minh lại object sau upload.

Migration mới, chỉ bổ sung bảng `MEAL_IMAGE`, không chuyển nghĩa hay xóa `image_path`:

```sql
CREATE TABLE IF NOT EXISTS MEAL_IMAGE (
    meal_image_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    meal_id INT NOT NULL,
    object_key VARCHAR(255) CHARACTER SET ascii COLLATE ascii_bin NOT NULL UNIQUE,
    content_type VARCHAR(40) NOT NULL,
    size_bytes INT UNSIGNED NOT NULL,
    sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    state VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_meal_image_meal (meal_id),
    FOREIGN KEY (meal_id) REFERENCES MEAL(meal_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

Đây là **DDL đề xuất, chưa nằm trong migration được áp dụng**. `object_key` do BE
tạo, ví dụ `meals/<household-id>/<meal-id>/<uuid>.jpg`; không dùng tên file người
dùng, token hay tên người trong key. Không lưu signed URL trong MySQL. BE chỉ cấp
presigned GET ngắn hạn sau truy vấn ownership `MEAL → HOUSEHOLD → SESSION`.
Signed URL là quyền truy cập tạm; không log, không cache public, không gửi analytics.

Trình tự ghi: validate bytes + decode/re-encode ảnh + bỏ EXIF → ghi intent pending
trong DB → upload R2 → xác nhận trạng thái ready. DB và R2 không có transaction
chung; cần outbox/retry + cleanup object mồ côi, không rollback giả thành công.
Khi xóa meal/thu hồi consent lưu ảnh: ghi tác vụ xóa object trước khi xóa metadata,
retry idempotent, audit kết quả. Chưa được chọn TTL/retention cho ảnh; đây là việc
cần chốt trước khi bật lưu ảnh thật. Health API không nên phụ thuộc R2 khi storage tắt.

Credential chỉ có quyền cần thiết trên đúng bucket. Tách dev/staging/production.
Không đưa access key vào FE, không trả lỗi SDK chứa credential. Hạn chế 5 ảnh,
8 MiB/ảnh và 42 MiB request vẫn áp dụng; thêm giới hạn số pixel/decompression bomb.

## Tách inference

Backend đã có boundary HTTP trong `vision_service.py`. Quy tắc dinh dưỡng,
ownership, consent, MySQL và xác nhận bữa ăn tiếp tục nằm ở API; inference chỉ
nhận ảnh và trả detections, không kết nối MySQL. Backend image không cài torch,
torchvision, ultralytics, không copy checkpoint. Source KB và dữ liệu có nguồn
vẫn đi cùng API để import danh mục.

Với `VISION_PROVIDER=unavailable`: `/services/vision` báo unavailable, `/health`
có thể degraded nhưng HTTP 200 nếu DB hoạt động; `/health/ready` không probe AI.
`POST /meals` nhập thủ công vẫn dùng danh mục MySQL. `/meals/analyze` trả 503
`VISION_UNAVAILABLE`; không có nhãn hay khẩu phần giả. Không tự xác nhận bữa ăn
khi thiếu quy tắc hoặc nguồn dữ liệu đã xác minh.

HTTP request hiện tại:

```json
{
  "images": [{"mimeType": "image/jpeg", "base64": "<bytes encoded by API>"}],
  "referenceObject": null,
  "portionMethod": "reference_object"
}
```

Response hiện tại:

```json
{"detections":[{"name":"<tên khớp danh mục>","entityType":"DISH","grams":100,"confidence":0.8}]}
```

Đây là minh họa contract, không phải kết quả inference thật. Backend match theo
tên món nên cần adapter chuẩn hóa label, không dùng response thô từ model.
`ai/src/vision/response.schema.json` là contract VietFood adapter **khác** contract
HTTP trên (có `schema_version`, `dataset_class_id`, `label`, `portion`). Service
wrapper phải chuyển đổi và kiểm thử hai phía trước khi bật provider http.

FE tra `/services/vision` khi upload và gửi `useExternalVision=true` cho provider
http; BE vẫn yêu cầu consent `send_image_to_ai_provider`. Inference service cần
HTTPS hoặc private networking, Bearer auth, rate/concurrency limits, giới hạn ảnh,
timeout, readiness sau khi load model. Không để người dùng chọn endpoint URL.
Base64 tăng payload khoảng 33%; theo dõi RAM và request timeout nền tảng.

## Triển khai VietFood và tự phát hành checkpoint

Backend hỗ trợ `VISION_HTTP_CONTRACT=vietfood-v1` để xác minh phản hồi gốc của
adapter, dựng danh sách biến thể từ KB và giữ bước chọn món, xác nhận gram trong
giao diện chụp bữa ăn hiện có. Quyền `send_image_to_ai_provider` vẫn có hiệu lực.
Việc học và các lần phát hành chạy ở worker nội bộ. Ảnh tải lên bữa ăn chỉ dùng cho
nhận diện, còn tác vụ huấn luyện nhận cặp ảnh và nhãn YOLO được nộp riêng vào `--incoming`.

### Thiết lập một lần trên dịch vụ triển khai

1. Tạo hai dịch vụ inference Railway riêng cho staging và production, dùng build
   context gốc repo và config `/deploy/vision.railway.toml`. Mỗi dịch vụ khởi động
   với checkpoint VietFood có sẵn khi chưa có bản mới trong kho. Health check
   `/health/ready` chỉ thành công sau khi nạp trọng số và nhận ra bánh tráng, bún
   riêu trong ảnh mẫu.
   Cấu hình `YOLO_CHANNEL=staging` hoặc `YOLO_CHANNEL=production` tương ứng và đặt
   `VISION_API_KEY` riêng cho từng môi trường. Đặt `UVICORN_HOST=::` nếu mạng riêng
   của dự án chỉ hỗ trợ IPv6. [Railway Config as Code](https://docs.railway.com/config-as-code) · [Mạng riêng Railway](https://docs.railway.com/networking/private-networking/how-it-works).
2. Trong backend từng môi trường, đặt `VISION_PROVIDER=http`,
   `VISION_HTTP_CONTRACT=vietfood-v1`, và dùng địa chỉ riêng của dịch vụ tương ứng.
   Ví dụ `VISION_URL=http://vietfood.railway.internal:8000/predict`,
   `VISION_HEALTH_URL=http://vietfood.railway.internal:8000/health/ready`, `VISION_API_KEY`
   giống dịch vụ inference. Dùng đúng `PORT` của dịch vụ. Kiểm thử trước ở staging
   bằng ảnh mẫu và phiên có quyền. Xác nhận API trả gợi ý món để người dùng chọn.
3. Đặt `ENABLE_VISION_UPLOAD=1` ở môi trường Vercel tương ứng khi sẵn sàng mở
   đường tải ảnh. Proxy chỉ cho `POST /meals/analyze` dạng `multipart/form-data` có
   bearer session và tối đa 4 MiB cho cả request. Gắn biến khi đã kiểm tra backend
   staging. Vercel áp dụng giới hạn kích thước cho request của Functions. [Giới hạn Vercel Functions](https://vercel.com/docs/functions/limitations).
4. Cấu hình một bucket checkpoint riêng tư dùng API S3 hỗ trợ conditional `PutObject`
   với `If-Match` và `If-None-Match`, ví dụ S3 hoặc R2. Cấu hình trên worker và hai
   dịch vụ bằng `YOLO_REGISTRY_BUCKET`, `YOLO_REGISTRY_ENDPOINT` (HTTPS),
   `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` và `AWS_DEFAULT_REGION` nếu cần.
   R2 dùng `AWS_DEFAULT_REGION=auto`. Có thể đặt `YOLO_REGISTRY_ADDRESSING=path`
   nếu kho yêu cầu. Worker ghi `vietfood/checkpoints/` và `vietfood/channels/staging.json`.
   Dịch vụ staging đọc các tệp đó, ghi `vietfood/staging-ready/` và `vietfood/channels/production.json`.
   Production chỉ cần đọc. Giới hạn quyền theo tiền tố nếu kho hỗ trợ. Chỉ các
   tiến trình phát hành tin cậy có quyền ghi vì checkpoint `.pt` được nạp bằng PyTorch.
   Bucket chỉ nhận trọng số và số liệu phát hành. [Ghi có điều kiện trên R2](https://developers.cloudflare.com/r2/api/s3/conditional-operations/).

### Chuẩn bị tập kiểm tra và chạy worker nền

Thư mục mặc định của worker là [data/continuous_learning](../../data/continuous_learning/README.md).
Giữ tập YOLO `images/{train,val,test}` và `labels/{train,val,test}` cố định.
Tập kiểm tra người duyệt ảnh nằm riêng ở `review-gold`, với `cases.json` theo
dạng sau. Dùng ảnh độc lập, mỗi ảnh xuất hiện một lần trong tập này, và bao gồm
ít nhất 10 cặp đúng và 10 cặp sai.

```json
[
  {"image": "images/anh-hop-le.jpg", "labels": "labels/anh-hop-le.txt", "expected": true},
  {"image": "images/anh-sai-nhan.jpg", "labels": "labels/anh-sai-nhan.txt", "expected": false}
]
```

Trong tập sai, dùng các trường hợp có định dạng nhãn YOLO hợp lệ nhưng sai lớp,
khung sai, thiếu món hoặc có nội dung ngoài phạm vi. Worker chỉ chạy chế độ có
kiểm định khi VLM chấp nhận ít nhất 80% cặp đúng và loại toàn bộ cặp sai trong
tập kiểm tra. Lỗi kỹ thuật trì hoãn kiểm định cho tới lần thử tiếp theo.

Trên Windows, cài `boto3>=1.39,<2` trong môi trường Python dành cho worker nếu
muốn phát hành. Chạy thử bằng PowerShell từ gốc repo và dùng danh mục ảnh nội bộ.

```powershell
& backend/.venv/Scripts/python.exe -m pip install 'boto3>=1.39,<2'
& .\scripts\run-yolo-learning.ps1 -Python backend/.venv/Scripts/python.exe `
  -Server C:/models/llama-server.exe -Model C:/models/vision.gguf `
  -Projector C:/models/mmproj.gguf -Reference C:/data/vietfood-reference `
  -Incoming C:/data/vietfood-incoming -ReviewGold C:/data/vlm-review-gold -Publish
```

Launcher khởi động llama.cpp trên `127.0.0.1:8082`, kiểm tra đọc ảnh rồi chạy
worker. Để chạy qua Windows Task Scheduler, dùng cùng lệnh với `powershell.exe`
và đường dẫn tuyệt đối, kích hoạt khi máy khởi động hoặc tài khoản đăng nhập,
bật tự khởi động lại khi lỗi, giới hạn một phiên và bỏ giới hạn dừng sau một
khoảng thời gian cố định. Chạy dưới tài khoản có quyền đọc tập dữ liệu và truy
cập bucket. Máy tắt hoặc sleep sẽ tạm dừng việc nhận mẫu và huấn luyện. Để huấn
luyện liên tục cả khi laptop tắt, chạy worker và VLM trên một máy GPU hoạt động
thường trực, dùng thư mục dữ liệu bền vững. Production tự phục vụ bằng phiên bản
đã nạp và staging tự hoàn tất phát hành sau khi checkpoint đã được tải lên kho.

### Theo dõi và quay lại bản cũ

`python -m ai.training.continuous_yolo status` cho biết hàng đợi và số liệu vòng gần
nhất. Launcher ghi log trong `%LOCALAPPDATA%/NutriPlan/yolo-learning`. Worker gửi
checkpoint đạt yêu cầu lên staging theo SHA-256. Staging xác minh gói và chạy nhận
diện mẫu trước khi ghi biên nhận và cập nhật kênh production. Production xác minh
biên nhận đúng SHA-256, tải trọng số và chạy lại mẫu trước khi chuyển. Nếu tải hoặc
kiểm tra lỗi, tiến trình tiếp tục phục vụ bản đang giữ trong bộ nhớ. Sau khi tiến
trình khởi động lại, bản VietFood kèm image được dùng khi kho tạm thời không đọc
được và chưa đặt pin. Xem `/health/ready` từ mạng riêng để đọc SHA-256 đang phục vụ.

Đặt `YOLO_PIN_SHA` trên inference production để quay lại một phiên bản cụ thể,
gồm SHA-256 của checkpoint có sẵn hoặc của một bản đã phát hành còn trong kho.
Bỏ biến pin để trở về theo dõi tự động kênh production. Giữ các checkpoint đang
phục vụ và bản dự phòng trong kho.
