# Biến môi trường

Ví dụ local: [backend](../../backend/.env.example), [frontend](../../frontend/.env.example).
Backend đọc `.env` theo working directory; chạy trong `backend/`. Railway inject
variables trực tiếp, không copy `.env` vào image. Đừng đặt secrets dưới tên `VITE_*`.

## Frontend

| Biến | Production | Ý nghĩa |
|---|---|---|
| `VITE_API_URL` | Bỏ trống hoặc `/api` | FE luôn gọi `/api/*` cùng origin; không dùng HTTPS backend origin nữa |
| `BACKEND_API_ORIGIN` | HTTPS origin Railway | Chỉ Vercel Function server runtime; không có tiền tố `VITE_` |
| `STAGING_ACCESS_TOKEN` | Cùng secret staging gate Backend | Chỉ Vercel Function server runtime; không đưa vào bundle/browser |
| `DEV_API_TARGET` | Không cần | Chỉ Vite dev proxy; mặc định `http://127.0.0.1:8000` |

FE gọi `/api`; local Vite proxy bỏ `/api` trước khi gửi đến BE local. Vercel dùng
server-side proxy, chỉ mở các route/method nhập món thủ công. Build từ chối
`VITE_API_URL` khác `/api` và tên biến secret có tiền tố `VITE_`.
Production Domain hiện public theo chủ dự án, không có All Deployments identity
gate. Phải kiểm tra edge rate limit và bearer ownership; xem [public MVP boundary](vercel-staging.md)
và [release review](mvp-release-review.md). Thay server variables cần redeploy.
Node 22 được dùng trong CI và `.nvmrc`; Vite 8 cần Node >=20.19 hoặc >=22.12.

Runtime staging backend dùng **Linux x86_64 / Python 3.12**, với
[runtime constraints](../../backend/constraints-linux-py312.txt) áp dụng trong
Docker và [dev/test constraints](../../backend/constraints-dev-linux-py312.txt)
trong job backend. Pins lấy từ artifacts Linux thành công, không phải freeze Windows.
Xem [CI evidence](./ci-verification.md) trước khi đổi interpreter hoặc cập nhật pins.

## Backend

| Biến | Giá trị / bắt buộc | Ý nghĩa |
|---|---|---|
| `ENVIRONMENT` | **Bắt buộc đặt `production` trên Railway** | Cho phép development/dev/test/demo/production; mặc định development để giữ local |
| `DATABASE_URL` | Bắt buộc | `mysql://USER:PERCENT_ENCODED_PASSWORD@PRIVATE_HOST:3306/DATABASE` |
| `DATABASE_CONNECT_TIMEOUT_SECONDS` | `5` | 1–30 giây, giới hạn thời gian connect DB |
| `DATABASE_SSL_CA` | Tùy mạng DB | Đường dẫn PEM trong container; nếu đặt, xác minh CA và hostname |
| `CORS_ORIGINS` | Bắt buộc production | JSON array origin HTTPS chính xác, không slash cuối, không wildcard |
| `PORT` | Railway tự cấp | Entrypoint bind `0.0.0.0:$PORT`, local container mặc định 8000 |
| `APP_NAME` | `NutriPlan Backend` | Tên API |
| `APP_VERSION` | `0.1.0` | Phiên bản trả health |
| `MAX_REQUEST_BYTES` | `44040192` (42 MiB) | Tổng request body, cả multipart/chunked; không đổi mức 8 MiB/ảnh, tối đa 5 ảnh |
| `STAGING_ACCESS_ENABLED` | Mặc định false, bật true trước public staging ingress | Lớp ingress riêng, không thay bearer session |
| `STAGING_ACCESS_TOKEN` | Secret URL-safe 43–256 ký tự khi bật gate | Sinh từ >=32 random bytes; header `X-NutriPlan-Staging-Token` chỉ từ gateway/admin; không `VITE_*` |
| `VISION_PROVIDER` | **`unavailable` cho MVP chưa có AI** | unavailable/http/vietfood/mock; mock bị cấm production |
| `VISION_URL` | Bắt buộc với provider http | URL nhận diện do quản trị cấu hình, không nhận URL từ người dùng |
| `VISION_HEALTH_URL` | Bắt buộc với provider http | Readiness inference |
| `VISION_API_KEY` | Secret nếu inference yêu cầu | BE gửi Bearer, không đưa vào FE |
| `VISION_TIMEOUT_SECONDS` | `30` | 0–60 giây cho inference, response tối đa 1 MiB/100 detections |
| `VISION_HEALTH_TIMEOUT_SECONDS` | `1` | 0–5 giây cho probe AI |

`ENV` là alias cũ của `ENVIRONMENT`; chỉ đặt một trong hai. `DEBUG` không phải biến
được backend sử dụng và đã bỏ khỏi example. Không dùng connection URL public khi
backend và MySQL cùng project/environment Railway; lấy reference variable từ service
MySQL, ví dụ `DATABASE_URL=${{MySQL.MYSQL_URL}}` (đổi `MySQL` theo tên service thật).
Không tự thêm query TLS vào URL: connector hiện đọc host/port/user/password/database;
cấu hình CA bằng `DATABASE_SSL_CA`. URL options không được hỗ trợ sẽ bị từ chối
thay vì âm thầm bỏ qua; chỉ chấp nhận `charset=utf8mb4`. Mật khẩu chứa `@:/?#%`
cần URL encoding.

Ví dụ production (placeholder, không có credential thật):

```dotenv
ENVIRONMENT=production
APP_NAME=NutriPlan Backend
DATABASE_URL=mysql://nutriplan_app:REPLACE_WITH_ENCODED_SECRET@mysql.railway.internal:3306/railway
CORS_ORIGINS=["https://nutriplan.example.com"]
VISION_PROVIDER=unavailable
```

Preview Vercel có origin khác production. Dùng Railway environment/DB riêng cho
staging; thêm đúng origin đã duyệt vào JSON array. Không allow `*.vercel.app` và
không nối preview không tin cậy vào database production.

## R2 — chỉ là thiết kế, chưa được runtime đọc

Các tên dự kiến: `STORAGE_PROVIDER=disabled|r2`, `R2_ENDPOINT_URL`, `R2_BUCKET_NAME`,
`R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_REGION=auto`,
`R2_SIGNED_URL_TTL_SECONDS=300`. **Đặt các biến này hiện chưa bật upload R2**.
Chỉ thêm SDK và runtime configuration sau khi triển khai thiết kế trong
[storage-and-ai](./storage-and-ai.md). Secret thuộc Railway, không thuộc Vercel FE.

## Biến kiểm thử, không dùng production

`RUN_MYSQL_SUPPORT_TESTS=1` bật suite tạo/xóa database UUID tạm, chỉ trong MySQL test.
`DATABASE_URL` của CI dùng service MySQL mới trong job; không dùng GitHub production
secrets. `VISION_MOCK_DETECTIONS` chỉ test/demo. Không dùng `TEST_DATABASE_URL`
vì fixture hiện hữu chủ động từ chối biến này.
