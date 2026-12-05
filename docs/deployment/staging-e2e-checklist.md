# Nghiệm thu browser/API/MySQL thật trên staging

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
| Source SHA FE / BE | Chưa có; nếu khác acc40d0 phải gắn CI run mới |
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
- [ ] MySQL private, Volume `/var/lib/mysql` được gắn, API dùng app user không DDL.
- [ ] Schema 19 bảng uppercase, schema_admin check không pending; catalog 150 IDs thật.
- [ ] `/health/live` và `/health/ready` 200; AI provider/status unavailable.
- [ ] Health tổng có thể degraded vì AI tắt; DB phải ok, không diễn giải degraded thành lỗi cần bật mock.
- [ ] `/docs`, `/redoc`, `/dev/seed-demo` bị chặn; `/openapi.json` không lộ qua ingress trái phép.
- [ ] Tab ẩn danh/người ngoài allow-list không vào được FE hoặc API nghiệp vụ.
- [ ] Gọi thẳng Railway API không vượt gateway; OPTIONS/CORS không mở business route.

## B. Session → consent → thành viên

1. [ ] Mở FE bằng tài khoản tester được duyệt, thấy landing, vào `/dang-nhap`.
2. [ ] Tạo hộ `STAGING QA A`; Network có POST `/sessions`, POST `/households` thành
   công; không tự tạo session giả khi API lỗi. Không chép bearer ra báo cáo.
3. [ ] Vào `/cai-dat`, các quyền AI/LLM/analytics để tắt; chỉ bật lưu hồ sơ cho test.
4. [ ] Vào `/gia-dinh`, tạo thành viên thử có tên rõ `STAGING QA`, tuổi/energy target
   giả lập dùng kiểm thử, không gắn người thật; reload vẫn đọc lại được từ API.
5. [ ] Sửa một giá trị rồi reload; Network/API và DB metadata chứng minh đã persist.
6. [ ] Trong phiên tester khác B, tạo hộ `STAGING QA B`; request resource A bằng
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
- [ ] Logout xóa session tại browser; backend chưa revoke/expiry nên không tuyên
  bố token đã vô hiệu hóa phía server (B03).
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
