# Báo cáo readiness MVP

> Review 2026-12-05: [MVP release review](mvp-release-review.md). Cloud đã triển khai
> theo chủ dự án; Production Domain FE công khai. HEAD efaf4a8 có CI PASS nhưng
> ba consent regression trước sửa đã PASS trong 137 Backend tests; FE 18 tests,
> build và 4 Playwright PASS local. **READY FOR COMMIT**, chưa merge/deploy: R02
> chưa sửa, CI mới chưa chạy. B04 sửa local, chưa chứng minh deployment đã nhận fix.
> Confirm RED là ghi nhận nhật ký, không chứng nhận an toàn; chỉ dùng dữ liệu giả lập.
> Nội dung ngày trước dưới đây là lịch sử.

Ngày kiểm tra local ban đầu: 2026-12-03. Cập nhật gate CI: **2026-12-04**.
Kiến trúc giữ React + FastAPI + MySQL. Đã publish branch `deploy/staging-readiness`
và mở [PR #6](https://github.com/hoanganhcq/nutriplan/pull/6) theo phê duyệt;
chưa merge/deploy cloud, chưa dùng database production hay tạo dữ liệu demo để đạt
nghiệm thu. Bộ test có fixtures tổng hợp trong database CI tạm, không đi vào dữ liệu MVP.

**Kết luận: GO về gate CI để chuyển sang controlled staging với dữ liệu test không
nhạy cảm. Cả ba job Linux đã PASS trước và sau khi chốt constraints. Chưa deploy
hoặc nghiệm thu cloud; cần phê duyệt riêng trước các thao tác Railway/Vercel.
Public với dữ liệu sức khỏe thật vẫn NO-GO (B02–B06).** Các mục BLOCKED bên dưới
cần được xử lý trước nghiệm thu tương ứng.
Không diễn giải trạng thái health 200 thành mọi tính năng nghiệp vụ đã sẵn sàng.

## Checkpoint controlled staging mới

Rà soát trước khi commit bổ sung staging: PR #6 vẫn open/chưa merge, source HEAD
`acc40d0e1dc8b02fcd13d42c7efbfd67253a3c8e`; [run cuối 47174397366](https://github.com/hoanganhcq/nutriplan/actions/runs/47174397366)
vẫn completed/success cả ba job. Merge checkout SHA
`c181e72d159598e5d4e5f262d8aac91bc800863a`. Ba ZIP artifacts đã lưu và kiểm hashes
ở thư mục local Git-ignored `.deployment-evidence/47174397366/`.

Trạng thái Settings được đọc thực tế: main chưa được bảo vệ (`Branch not protected`),
rulesets trống. Người vận hành cần đặt required checks, agent chưa sửa settings.
Kế hoạch từng gate ở [controlled-staging](./controlled-staging.md). Tài liệu/env
mới của giai đoạn này được commit có chọn lọc theo phê duyệt, chưa áp dụng cloud;
source deployment phải chọn HEAD mới sau CI thay vì main cũ hoặc SHA merge tạm.

**Cho phép chuẩn bị/deploy private sau phê duyệt chi phí; chưa cho phép mở ingress
nghiệp vụ public chỉ dựa vào CI.** HEAD mới bổ sung Backend shared-token gate,
đã PASS Linux CI [47181643141](https://github.com/hoanganhcq/nutriplan/actions/runs/47181643141)
tại commit `f89045b66a25ba95067d3ced6c4ead1f0b6c0671`; proxy/identity gateway chưa triển khai. Frontend
Authentication không tự bảo vệ Railway API; cần hoàn tất gateway hoặc VPN đã xác minh.
Railway docs hiện đánh dấu `railway.toml` deprecated cho service mới: cần kiểm
Effective Configuration thực tế trước cloud, không dùng file config cũ làm bằng
chứng rằng nền tảng đã sẵn sàng. Không đổi schema/dependencies/nghiệp vụ trong lượt này.

## Bằng chứng gate CI ngày 2026-12-04

- [Run Linux đầu tiên 47171097137](https://github.com/hoanganhcq/nutriplan/actions/runs/47171097137),
  attempt 1: **PASS cả frontend/backend/linux-image**. PR head
  `7da0f16ccfee5fb7d62fd4cb931afc3960d582e9`, checkout merge SHA
  `0c63b733ea9bf48db91d1c731dfab518cb49f2ba` được đối chiếu qua artifacts.
- Frontend Ubuntu/Node **22.23.5**: `npm ci`, **4 unit tests**, build và
  **3 Playwright tests** đều PASS. Browser checks chưa phải full cloud/API/DB journey.
- Backend Ubuntu/Python **3.12.16**/MySQL **8.4.13**: **103 backend tests + 34 AI
  contract/KB tests PASS, 0 failed/error/skipped**; migration apply → apply → check,
  `lower_case_table_names=0`, **19 bảng uppercase** và `pip check` đều đạt.
- Image Linux: build context gốc, SQL/KB (150 foods), non-root uid 10001, PORT 8765,
  MySQL thật, readiness 200 khi DB up → 503 khi DB down, liveness vẫn 200, CORS,
  docs/dev route guards và provider unavailable đều PASS; không chạy neural inference.
- Đã review SHA256, environment, JUnit và logs trong artifacts. **28 runtime pins**
  giống nhau giữa backend/image; thêm **10 dev/test pins**, provenance lưu ngay trong
  [runtime constraints](../../backend/constraints-linux-py312.txt) và
  [dev constraints](../../backend/constraints-dev-linux-py312.txt). Runtime constraints
  dùng cho cả Docker và backend CI; dev constraints tham chiếu cùng runtime pins.
- [Run sau constraints 47172763360](https://github.com/hoanganhcq/nutriplan/actions/runs/47172763360)
  cho commit `a398429041caee3995c22ea69225a42fa1fb57b3`: **PASS đủ ba job**, attempt 1,
  hoàn tất `2026-12-03T18:23:01Z`. Checkout merge SHA trong cả ba artifacts:
  `e16b8dca6e901c207115527c9b9115c51a4c8bd0`. JUnit vẫn **103 + 34 passed, 0 skipped**;
  28 runtime + 10 dev/test versions khớp constraints, SHA256 ZIP đã xác minh.
- Manifest 53 file ban đầu đã review và commit; hiện **55 file** sau thêm constraints.
  Không commit `.env` thật/model/personal data; tài liệu planning có sẵn vẫn untracked.
  Base main `1799a6c078a41a48bd4a4155a55f994f6566ba99` không bị push/merge.

Chi tiết từng job, file sửa trong lượt này và thao tác GitHub/Railway/Vercel:
[ci-verification.md](./ci-verification.md). Kết quả ngày 2026-12-03 giữ tại
[runtime-validation-report.md](./runtime-validation-report.md), không đổi thành CI PASS.

## Vấn đề đã xử lý trong repository

| ID | Mức | Phát hiện | Thay đổi |
|---|---|---|---|
| D01 | Cao | FE từng mặc định gọi localhost khi build thiếu biến | FE dùng `/api` cùng origin; upstream HTTPS và secret chỉ ở server proxy |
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
| B01 | **CLOSED – gate Linux/image/MySQL 8.4 + constraints** | Run 47171097137 và 47172763360 đều PASS 3/3; runtime/dev pins áp dụng và khớp artifacts mới | Duy trì ba required checks trên revision triển khai; cloud nghiệm thu còn B05 |
| B02 | **PARTIAL – public API abuse** | Chủ dự án báo cáo edge 120 requests/60 giây/IP cho /api/*; chưa audit coverage/429/quota | Verify rule trên mọi public alias; không coi IP limit là identity hoặc global cost quota; AI/upload vẫn tắt |
| B03 | **BLOCKED – session chứa dữ liệu sức khỏe** | Token không expiry/revoke; logout chỉ xóa localStorage; ai có token truy cập toàn bộ household | Chốt TTL + revoke/rotate/recovery hoặc user identity; không tự thêm expiry làm người dùng mất khả năng truy cập dữ liệu |
| B04 | **FIXED LOCAL – chưa deploy** | Hai service sửa consent; 3 regression cũ và no-write snapshots PASS trong 137 tests | CI Linux cho code mới và deploy sau phê duyệt; retention/xóa dữ liệu sau revoke chưa được mở rộng |
| B05 | **PARTIAL – cloud nghiệm thu** | Cloud, Volume, CRUD, 19 bảng/150 món và backup theo chủ dự án; FE HTML/JS public 200 độc lập | Ghi deployment IDs/SHA, đóng R02, CI mới và nghiệm thu fix; restore drill deferred, không gọi backup đã restore-tested |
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
- **Vừa:** BE dependencies đã có constraints direct/transitive cho Linux/Python 3.12;
  pip/build toolchain và base image digest chưa khóa, chưa audit CVE đầy đủ Python/OS/model.
  `npm` báo 0 vulnerabilities lúc cài Playwright;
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
