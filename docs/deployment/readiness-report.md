# Báo cáo readiness MVP

Ngày kiểm tra local ban đầu: 2026-12-03. Cập nhật gate CI: **2026-12-04**.
Kiến trúc giữ React + FastAPI + MySQL. Chưa triển khai
cloud, chưa push/merge, chưa dùng database production hay tạo dữ liệu demo để đạt
nghiệm thu. Bộ test có fixtures tổng hợp tách biệt, không đi vào dữ liệu MVP.

**Kết luận hiện tại: NO-GO triển khai staging cho đến khi có Linux CI thành công
và chạy lại sau khi chốt constraints. Chưa đạt gate mở public với dữ liệu sức khỏe
thật.** Các mục BLOCKED bên dưới cần được xử lý trước nghiệm thu.
Không diễn giải trạng thái health 200 thành mọi tính năng nghiệp vụ đã sẵn sàng.

## Bằng chứng gate CI ngày 2026-12-04

- Local branch `main`, HEAD và remote `main` cùng
  `1799a6c078a41a48bd4a4155a55f994f6566ba99`; working tree có thay đổi chưa commit,
  index trống. Workflow mới chưa được Git theo dõi, nên chưa có trên remote.
- GitHub REST API đọc thành công repository public `hoanganhcq/nutriplan`:
  **0 workflow, 0 workflow run** tại lần kiểm tra này. Không có kết quả Linux CI
  để đánh dấu PASS. Không push, merge, dispatch workflow hoặc deploy dịch vụ.
- Workflow đã được tăng cường: Node 22; Python 3.12 + MySQL 8.4; kiểm tra version
  server thật, `lower_case_table_names=0`, đủ 19 tên bảng uppercase; migration lặp;
  toàn bộ pytest; image production có DB thật, test PORT/non-root, rồi dừng riêng
  DB CI và yêu cầu readiness 503 trong khi liveness vẫn 200.
- Chỉ kiểm chứng local trong lượt này: actionlint **1.7.12 exit 0**, Ruff exit 0,
  **87 unit/API-slice tests pass, 16 integration/MySQL tests deselected**, Python
  3.14 trên Windows. Kiểm tra tĩnh schema/config/build-context inputs đạt. Các số
  này không thay thế job Linux hoặc MySQL 8.4 thực tế.
- Chưa tạo hoặc áp dụng constraints Python được phê duyệt. CI sẽ ghi runtime,
  versions và candidate trong artifacts để review **sau một run Linux thành công**.
  Candidate từ run lỗi không được dùng làm bằng chứng chốt dependencies.

Chi tiết từng job, file sửa trong lượt này và thao tác GitHub/Railway/Vercel:
[ci-verification.md](./ci-verification.md). Kết quả ngày 2026-12-03 giữ tại
[runtime-validation-report.md](./runtime-validation-report.md), không đổi thành CI PASS.

## Vấn đề đã xử lý trong repository

| ID | Mức | Phát hiện | Thay đổi |
|---|---|---|---|
| D01 | Cao | FE mặc định gọi localhost khi build thiếu biến | Dev proxy `/api`; production build bắt buộc origin HTTPS `VITE_API_URL` |
| D02 | Cao | CORS mặc định localhost, chưa fail-safe production | JSON array qua env, cấm wildcard/path; production bắt buộc HTTPS; bearer không cần credentials |
| D03 | Cao | Root backend không đủ AI/KB ngoài thư mục | Docker context gốc repo, copy source AI/KB đúng layout, image non-root, không chứa model/secrets |
| D04 | Cao | Khởi tạo DB chỉ cho development và tên nutriplan | `schema_admin --check/--apply` cho DB được cấu hình; chỉ additive, lock, không seed/reset |
| D05 | Vừa | Health gộp trạng thái AI, connect DB không có timeout cấu hình | `/health/live`, `/health/ready` kiểm tra bảng/cột; DB connect timeout, TLS CA option; AI tắt không chặn readiness |
| D06 | Cao | Giới hạn 8 MiB/ảnh xảy ra sau multipart parser; tổng stream chưa chặn | ASGI giới hạn tổng request khai báo và chunked trước khi parser ghi quá giới hạn |
| D07 | Vừa | Static API contract có `/api/v1` khác runtime | Export lại snapshot thực 39 paths, script tái tạo; FE gọi route gốc |
| D08 | Vừa | Cài BE thiếu jsonschema khi import KB; wheel chưa khai báo data | Bổ sung jsonschema, build backend, package SQL/JSON |
| D09 | Vừa | Provider HTTP chưa được FE yêu cầu khi upload | FE tra provider, gửi useExternalVision; BE vẫn kiểm consent riêng |
| D10 | Vừa | Chưa có Vercel/Railway config, CI hay browser checks | SPA rewrite/security headers; Railway health/port; Ubuntu CI và Playwright smoke |
| D11 | Vừa | Inference response có thể không phải object hoặc quá lớn | Timeout qua env, response tối đa 1 MiB/100 detections, map lỗi provider |
| D12 | Cao | Dev seed route vẫn được đăng ký production | Bỏ đăng ký `/dev` trong production; tắt docs/redoc; mock AI bị từ chối |
| D13 | Vừa | URL DB có query TLS có thể bị âm thầm bỏ qua | Từ chối options lạ; TLS CA bật xác minh certificate và hostname |

## BLOCKED và công việc còn lại

| ID | Mức / ảnh hưởng | Bằng chứng | Điều kiện đóng |
|---|---|---|---|
| B01 | **BLOCKED – Linux/image/MySQL 8.4 / staging NO-GO** | GitHub có 0 workflow/0 run; workflow local chưa commit/push. Docker/WSL local chưa xác minh và không dùng làm hướng kiểm thử chính trong lượt này | Người vận hành phê duyệt publish branch/PR, cả 3 job `MVP checks` pass đúng revision; chốt constraints từ Linux artifacts rồi chạy lại cả 3 job |
| B02 | **BLOCKED – public API abuse** | `POST /sessions` mở, chưa rate limit/quota; upload và menu search có chi phí CPU/DB | Đặt ingress rate limit theo IP + session, concurrent inference, storage quota; test 429 và proxy trust; không chỉ giới hạn theo IP header do client tự gửi |
| B03 | **BLOCKED – session chứa dữ liệu sức khỏe** | Token không expiry/revoke; logout chỉ xóa localStorage; ai có token truy cập toàn bộ household | Chốt TTL + revoke/rotate/recovery hoặc user identity; không tự thêm expiry làm người dùng mất khả năng truy cập dữ liệu |
| B04 | **BLOCKED – consent legacy** | `profile_service.create_profile/update_profile` và `household_service.create_member` không gọi consent guard như endpoint mới | Kiểm tra và đồng bộ consent cho alias legacy, test create/update/read sau revoke; quyết định retention/xóa dữ liệu khi thu hồi |
| B05 | **BLOCKED – cloud nghiệm thu** | Chưa có account/config/domain/Volume/backup thật; chưa chạy CD | Chủ dự án cấu hình từng service, budget, backup+restore, protected branch/CI gate, TLS/CORS và smoke thật |
| B06 | **BLOCKED – đánh giá/menu đủ nguồn** | Import catalog không bật allergen_verified/rules; có báo cáo quality flags; `INSUFFICIENT_DATA` có thể chặn confirm | Người phụ trách dữ liệu review catalog/clinical sources, bổ sung rules đã xác minh; chấp nhận giới hạn MVP rõ ràng, không seed giả để mở khóa confirm |
| B07 | **BLOCKED riêng cho AI** | Chưa có inference HTTP service; VietFood schema khác response HTTP; checkpoint/dependencies nặng | Wrapper/host/auth/contracts/limits/real inference tests; manual MVP không phụ thuộc mục này |
| B08 | **BLOCKED riêng cho lưu ảnh R2** | Không có SDK, upload persistence, object_key hay delete lifecycle | Triển khai thiết kế R2 và migration additive sau khi chốt consent/retention; manual MVP không phụ thuộc mục này |

## Rủi ro cần theo dõi

- **Cao:** localStorage chịu rủi ro XSS và máy dùng chung. React đang render text,
  không phát hiện dangerouslySetInnerHTML trong source, nhưng không phải chứng minh
  không có XSS. CSP/security headers giảm rủi ro, không thay thế expiry/revocation.
- **Vừa:** chưa decode/re-encode và giới hạn số pixel tại BE; magic bytes không
  chứng minh file ảnh hợp lệ. Worker AI/R2 phải xử lý decompression bomb, EXIF,
  MIME/size sau decode. Tổng body cap không thay thế rate/concurrency limit.
- **Vừa:** gọi HTTP inference vẫn giữ DB connection trong request, có thể tới 30s;
  cần benchmark concurrency/DB connection budget trước khi bật AI.
- **Vừa:** migration chưa có version ledger/checksum và chỉ nhận biết các thay đổi
  additive đã định nghĩa, không sửa type/FK/collation drift; readiness không đo chất
  lượng catalog/rules. Phải restore staging và review DDL cho DB cũ.
- **Vừa:** BE dependencies dùng version ranges, chưa khóa transitive Linux và chưa
  audit CVE đầy đủ Python/OS/model. `npm` báo 0 vulnerabilities lúc cài Playwright;
  kết quả này chỉ bao phủ dependency audit npm tại thời điểm đó.
- **Vừa:** chưa có account/admin role; quyền thực là session ownership, rules public
  read-only. Không dùng anonymous session như tài khoản có recovery hay chia sẻ gia đình.
- **Vừa:** TLS DB cần quyết định theo mạng Railway thực; CA option đã hỗ trợ, chưa
  được kiểm tra với server TLS trên cloud. Không âm thầm coi private networking là
  certificate verification.
- **Vừa:** Vercel Hobby/hosting quota và điều kiện thương mại phải được kiểm tra
  trong tài khoản thật; tài liệu không đảm bảo miễn phí hay phù hợp mọi mục đích.

## Bảo mật đã kiểm tra

Token phát bằng `secrets.token_urlsafe(32)` và chỉ hash SHA-256 lưu DB. Các truy vấn
member/household/meal/assessment/menu ownership gắn session bằng join DB; API trả
404 với resource không thuộc session. Parameter binding dùng `%s`; các SQL identifier
động phục vụ migration lấy từ constants. Consent AI và analytics được kiểm ở BE.
Event metadata có allow-list, log lỗi API không ghi body/ảnh/hồ sơ. Thiếu token có
test 401; cross-session có test 404. CORS không được xem là access control.

Secret examples chỉ là placeholders. Build context loại toàn bộ `.env*`, `.git`,
venv và node_modules; chỉ allow-list runtime source/KB. Không đưa vào FE bundle
credential DB, R2 hay inference. Kiểm tra working tree hiện tại không thay thế
secret scan toàn bộ Git history; nếu có secret đã commit trước đây phải rotate.

## File thay đổi và phạm vi

- Runtime: [settings](../../backend/app/core/config.py), [DB](../../backend/app/db/database.py),
  [request limit](../../backend/app/core/request_limits.py), [app](../../backend/app/main.py),
  [health routes](../../backend/app/routers/health.py), [health service](../../backend/app/services/health_service.py),
  [vision HTTP](../../backend/app/services/vision_service.py), [schema admin](../../backend/app/db/schema_admin.py).
- Frontend: [API client](../../frontend/src/services/api.js), [capture provider flag](../../frontend/src/features/meal_capture/CapturePage.jsx),
  [Vite](../../frontend/vite.config.js), [Vercel](../../frontend/vercel.json),
  [package metadata](../../frontend/package.json), lockfile, Node version, Playwright config/tests.
- Build/CI: [Dockerfile](../../backend/Dockerfile), [.dockerignore](../../.dockerignore),
  [Railway](../../railway.toml), [CI](../../.github/workflows/ci.yml),
  [Python package](../../backend/pyproject.toml), [.gitignore](../../.gitignore).
- Examples/contracts: [BE env](../../backend/.env.example), [FE env](../../frontend/.env.example),
  [root env pointer](../../.env.example), [OpenAPI](../../backend/openapi.yaml).
- Verification: [scripts](../../backend/scripts/), [backend tests](../../backend/tests/),
  [browser tests](../../frontend/tests/browser/); deployment docs tại thư mục này.

Không thay đổi SQL schema hiện hữu, nghiệp vụ đánh giá dinh dưỡng, dữ liệu catalog,
checkpoint hoặc bố cục giao diện. Tài liệu planning chưa commit có sẵn được giữ nguyên.
