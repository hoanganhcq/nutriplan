# Nghiệm thu browser/API/MySQL thật trên staging

**Đợt Account (2026-12-08):** dùng [runbook migration và rollout](./account-schema-upgrade.md).
Các kết quả tháng 12-05 bên dưới là lịch sử, không phải nghiệm thu revision Account.
Không đánh dấu PASS chỉ từ CI/local test. Không đưa password, token, token_hash hoặc
HAR chưa redact vào evidence.

**Cập nhật 2026-12-05:** chủ dự án đã thử manual draft/journal trên cloud; xem
[release review](mvp-release-review.md) để phân biệt reported/verified/NOT_RUN.
Checklist chi tiết bên dưới chưa có evidence từng mục, không tự đánh dấu từ CI xanh.
R01/R03 đã retest local: 137 Backend/18 Frontend/4 browser tests PASS; chưa deploy.
Confirm RED được phép ghi nhận nhưng phải giữ cảnh báo sau reload/nhật ký; confirmed
không chứng nhận an toàn. Chỉ dùng dữ liệu giả lập, không coi fixtures là cloud E2E.
Production Domain public: yêu cầu allow-list trong checklist cũ không còn áp dụng
cho domain này; thay bằng kiểm tra edge rate limit và cross-session 401/404.
Thực hiện sau G3/G5 trong [controlled-staging](./controlled-staging.md). Không dùng
thông tin hoặc số đo sức khỏe người thật. Dữ liệu ghi test phải được nhận diện là
`STAGING QA`, không dùng để che lỗi nguồn catalog/rules.

## Phiếu evidence

| Mục | Người vận hành điền sau khi có hệ thống thật |
|---|---|
| Ngày/giờ UTC, người kiểm tra | Chưa có |
| Source SHA FE / BE và CI run cho đúng SHA | Chưa có |
| Railway project/environment/deployment IDs | Chưa có |
| Vercel project/deployment ID | Chưa có |
| FE/API origin được bảo vệ | Chưa có |
| MySQL version/case/schema/catalog counts | Chưa có |
| Cơ chế ingress gate và negative test evidence | Chưa có |
| Browser desktop/mobile và bước tái hiện | Chưa có |

Không đính kèm token, .env, DSN, query trả token_hash, nội dung hồ sơ hay HAR chưa
redact. Lưu response status/IDs không nhạy cảm, ảnh UI đã che thông tin, SQL counts.

## A. Điều kiện trước browser

- [ ] Ghi đủ metadata, deployment source đúng commit đã pass CI.
- [ ] API dùng MySQL qua private networking, Volume `/var/lib/mysql` được gắn,
  app user không DDL; public TCP Proxy chỉ dùng theo quy trình quản trị đã duyệt.
- [ ] Đủ bảng uppercase từ schema hiện hành (20 bảng sau Account, gồm ACCOUNT),
  schema_admin check không pending; catalog 150 IDs thật. Xem
  [nâng cấp Account](./account-schema-upgrade.md).
- [ ] `/health/live` và `/health/ready` 200; AI provider/status unavailable.
- [ ] Health tổng có thể degraded vì AI tắt; DB phải ok, không diễn giải degraded thành lỗi cần bật mock.
- [ ] `/docs`, `/redoc`, `/dev/seed-demo` bị chặn; `/openapi.json` không lộ qua ingress trái phép.
- [ ] Giữ cơ chế bảo vệ FE hiện có. Nếu domain FE đang public, không tuyên bố có
  allow-list: kiểm tra edge rate limit `/api/*` và phân tách tài khoản; gateway
  token không xác thực danh tính người truy cập FE.
- [ ] Gọi thẳng Railway API không vượt gateway; OPTIONS/CORS không mở business route.

## B. Account → session → consent → thành viên

1. [ ] Mở FE bằng tài khoản tester được duyệt, thấy landing, vào `/dang-nhap`.
2. [ ] Đăng ký email cho `STAGING QA A`; Network POST `/api/auth/register` trả 201,
   có account/household/session thật; không gọi bootstrap `/sessions` + `/households`
   thay cho Account. Không chép bearer hay password ra báo cáo.
3. [ ] Vào `/cai-dat`, các quyền AI/LLM/analytics để tắt; chỉ bật lưu hồ sơ cho test.
4. [ ] Vào `/gia-dinh`, tạo thành viên thử có tên rõ `STAGING QA`, tuổi/energy target
   giả lập dùng kiểm thử, không gắn người thật; reload vẫn đọc lại được từ API.
5. [ ] Sửa một giá trị rồi reload; Network/API và DB metadata chứng minh đã persist.
6. [ ] Trong browser context khác, đăng ký Account B và hộ `STAGING QA B`; request resource A bằng
   session B trả 404. Gateway authentication và bearer session là hai lớp khác nhau.
7. [ ] Request endpoint yêu cầu session, không có/sai bearer, vẫn có quyền qua
   staging gateway: trả 401. Không coi lỗi ingress 401/403 là test bearer đã đạt.

## C. Nhập món thủ công khi không có AI

1. [ ] `/chup-bua-an` load danh mục qua API, phân trang đủ; thấy tên món Việt có nguồn.
2. [ ] Chọn thành viên thử, chọn một món thực từ catalog, nhập 100 g bằng chức năng
   thủ công. POST `/meals` thành công, `image_count=0`, bữa ở trạng thái draft.
3. [ ] Thêm món thứ hai, sửa khối lượng, xóa một món; tổng chất thay đổi theo dữ liệu API.
4. [ ] Reload URL `?draft=<mealId>` vẫn đọc đúng món/khối lượng đã lưu.
5. [ ] Tới `/nhat-ky`, mở lại bữa và quay lại trang ghi nhận; không mất dữ liệu.
6. [ ] Yêu cầu đánh giá: UI hiển thị đúng kết quả API; `INSUFFICIENT_DATA` hoặc
   xác nhận bị chặn vì thiếu rules/provenance là kết quả cần ghi nhận, không seed
   giả để biến GREEN. Nếu tiêu chí nghiệp vụ yêu cầu confirm thành công, mục đó BLOCKED.
7. [ ] Không gọi inference ngoài, không upload/lưu ảnh lên R2. AI unavailable không
   chặn thêm/sửa/đọc draft thủ công. Không gọi ảnh demo là inference đã triển khai.

## D. Lỗi, quyền riêng tư và persistence

- [ ] Reload trực tiếp `/gia-dinh`, `/chup-bua-an`, `/nhat-ky` vẫn là SPA đúng trang;
  người chưa có session được chuyển tới trang mở phiên.
- [ ] Dùng browser DevTools chặn request API tạm để thấy lỗi mạng rõ ràng; bỏ chặn
  rồi retry. Đây là fault injection UI, không phải bằng chứng DB failover.
- [ ] Thu hồi consent lưu hồ sơ: UI/endpoint mới chặn thao tác tương ứng. Các alias
  legacy còn B04 phải ghi rõ BLOCKED, không tuyên bố toàn bộ consent đã an toàn.
- [ ] Logout xóa session tại browser. Account đã có expiry và token rotation khi
  login, nhưng **chưa có logout/revoke API**: không tuyên bố logout đã thu hồi token
  phía server. Token đã sao chép có thể dùng đến khi hết hạn hoặc bị rotate.
- [ ] Người vận hành restart/redeploy **chỉ API**, sau đó đọc lại meal test đúng ID.
- [ ] Sau khi có backup/approval, restart **MySQL service với cùng Volume**, không
  đổi mount/xóa volume, xác nhận schema/catalog/meal test còn nguyên. Ghi downtime.
- [ ] CORS đúng origin FE; origin khác không được ACAO; gọi curl không Origin vẫn
  bị ingress gate chặn nếu trái phép. CORS không thay authentication.
- [ ] Bundle FE không chứa DSN/root/migration/gateway secrets; logs không chứa
  bearer token, ảnh hoặc request body hồ sơ.

## E. Chốt nghiệm thu

Ghi PASS/FAIL/BLOCKED/NOT_RUN cho từng mục với bằng chứng. Chỉ GO cho luồng manual
đã thử thực tế; không mở rộng sang menu/clinical confirmation/AI/R2 chưa được chứng minh.
Các B02–B06 trong [readiness](./readiness-report.md) vẫn chặn phát hành public với
dữ liệu sức khỏe thật. Lưu danh sách test resource IDs để người vận hành xử lý theo
policy; không chạy reset/truncate hoặc tự xóa dữ liệu để dọn staging.

## F. Nghiệm thu Account sau migration + backend deployment mới

Chạy qua FE/proxy thật với dữ liệu giả lập và hai browser context A/B độc lập.
Không thay TTL Railway hoặc sửa trực tiếp DB để làm test dễ hơn.

| Ca kiểm thử | Kết quả mong đợi | Evidence |
| --- | --- | --- |
| Đăng ký email | Email riêng cho QA; termsAccepted=true, policyVersion=0.1, password 12–128 ký tự; HTTP 201, có accountId/householdId; reload còn phiên | NOT_RUN |
| Đăng ký SĐT | Số giả lập hợp lệ riêng cho QA; 201; 09… chuẩn hóa thành +849…; đăng nhập được bằng cả hai dạng | NOT_RUN |
| Login email/SĐT | POST /api/auth/login → 200; về đúng hộ của tài khoản, không tạo hộ mới; không trả password_hash | NOT_RUN |
| Email trùng (cả dạng hoa/thường), SĐT trùng (0…/+84…) | 409 ACCOUNT_EXISTS; không để lại session/hộ mồ côi do đăng ký thất bại | NOT_RUN |
| Email/SĐT sai định dạng, password dưới 12 ký tự, thiếu đồng ý | UI chặn hoặc API 422; không tạo account | NOT_RUN |
| Sai mật khẩu/tài khoản không tồn tại | 401 INVALID_CREDENTIALS, không lộ tài khoản có tồn tại hay không | NOT_RUN |
| Giới hạn đăng nhập sai | Chỉ account QA: tới AUTH_MAX_FAILURES → 429 ACCOUNT_LOCKED; chờ AUTH_LOCK_SECONDS rồi login đúng; không đổi cấu hình để rút ngắn | NOT_RUN |
| Logout | Browser xóa phiên, route riêng tư trở về màn đăng nhập; ghi rõ không revoke token server | NOT_RUN |
| Login lần hai | Token mới; token trước đó → 401; household/account không đổi | NOT_RUN |
| Thời hạn session | expiresAt UTC gần thời điểm cấp + AUTH_TOKEN_TTL_SECONDS; DB expires_at cùng thời hạn; token hết hạn thật → 401 | NOT_RUN |
| Session hết hạn chưa chờ đủ | Ghi NOT_RUN cho cloud expiry, dùng test local làm evidence riêng; không gọi đó là cloud PASS | NOT_RUN |
| Account A đọc/sửa hộ, member, meal, menu của B | 404/không lộ dữ liệu theo API; thiếu/sai bearer → 401 khi đã qua gateway hợp lệ | NOT_RUN |
| Hộ gia đình ẩn danh cũ | Số hàng/IDs và dữ liệu cũ còn nguyên sau migration; FE lưu backup phiên legacy rồi yêu cầu Account; đăng ký mới không tự nhận hộ cũ | NOT_RUN |
| Truy cập hộ legacy bằng Account mới | Không tự liên kết, không thấy dữ liệu của hộ khác; nếu cần chuyển quyền, ghi BLOCKED chờ workflow được duyệt | NOT_RUN |
| Không lộ secrets | Gateway token chỉ ở server proxy; FE/network/log không có DSN, hash hay token staging; evidence đã che bearer/password | NOT_RUN |
| Bảo vệ staging | Gọi thẳng business API thiếu/sai gateway token → 403; /health/live và /health/ready vẫn probe được; không tắt Wait for CI | NOT_RUN |

Không xuất token để minh họa kiểm thử: so sánh trong bộ nhớ/DevTools riêng, chỉ ghi
status và mã lỗi đã redact. Proxy hiện giữ `details.retryAfter` trong JSON, chưa
forward header `Retry-After`; không dùng header đó làm điều kiện duy nhất của test.
