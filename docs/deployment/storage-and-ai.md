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

**BLOCKED cho AI:** chưa có HTTP wrapper/deployment, chưa chốt CPU/GPU/RAM/cold start,
quota/chi phí, contract validation đầy đủ và kiểm thử checkpoint trên môi trường đích.
Provider vietfood tích hợp trong process không phù hợp image API nhẹ hiện tại;
chỉ dùng image ML riêng có dependencies và model được xác minh. Không tự chọn host
có tính phí trong đợt chuẩn bị này.
