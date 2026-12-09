# Checklist nghiệm thu

> Trạng thái hiện tại: [release review 2026-12-05](mvp-release-review.md), **BLOCKED**
> bởi protection/CI mới; consent đã sửa và retest local. Cloud/manual flow đã được chủ dự án báo cáo, không biến
> mọi checkbox cũ thành PASS; restore và full confirm trên catalog thật chưa chứng minh.

Các checkbox chưa đánh dấu là việc còn lại, không phải kết quả đã kiểm chứng.

## Repository và local

- [x] Xác định entry points, API contract, 19 bảng và phụ thuộc source/KB ngoài backend.
- [x] FE dùng `/api/*` cùng origin; upstream HTTPS/secret chỉ ở server proxy; local giữ dev proxy.
- [x] CORS exact origins qua JSON env, production không dùng localhost/wildcard.
- [x] Thêm liveness, readiness DB/schema không phụ thuộc AI.
- [x] Giới hạn tổng body, giữ giới hạn 5 ảnh × 8 MiB và MIME/signature hiện có.
- [x] Vercel SPA config, Railway Docker context gốc, PORT và non-root user.
- [x] Công cụ schema additive, read-only check, không seed/reset lúc startup.
- [x] CI Ubuntu/MySQL 8.4/image build/browser tests đã chạy remote trên PR #6.
- [x] Có thiết kế R2 object_key private, signed URL, cleanup và tách inference.
- [x] Linux CI cả ba job pass trên commit constraints `a398429` (run 47172763360);
  khi chọn revision triển khai khác phải xác nhận Checks lại.
- [x] Review artifacts run 47171097137, chốt constraints Python Linux 3.12,
  áp dụng backend/Docker rồi run 47172763360 pass 3/3; pins khớp artifacts mới.
- [ ] Full browser flow dùng API/MySQL thật và catalog đã review trên staging.
- [x] Chốt 28 runtime pins và 10 dev/test pins theo evidence Linux thành công.
- [ ] Audit CVE Python/OS image; chốt base image/build toolchain theo policy.

### R01/R03 — đã kiểm chứng local, chưa deploy

- [x] 3 consent regressions trả 403 CONSENT_REQUIRED; dữ liệu health/household/consent
  không thay đổi sau từ chối. Ownership/cross-session giữ nguyên.
- [x] Luồng household → consent → member và regrant → update hoạt động.
- [x] RED được ghi nhận, giữ level/reasons và hardConstraintsPassed=false.
- [x] UI giữ cảnh báo RED sau ghi nhận/reload/nhật ký (fixture UI cô lập).
- [x] Toàn bộ Backend 137 PASS, Frontend 18 PASS, build PASS, browser 4 PASS.
- [ ] Publish sau approval, chạy CI Linux/Python 3.12/MySQL 8.4 cho revision mới.
- [ ] Xác minh deployment mới nhận fix sau phê duyệt; không coi local PASS là cloud PASS.

## Bắt buộc trước public với dữ liệu sức khỏe thật

- [ ] Đóng B02: rate limit/quota/concurrency, xử lý đúng IP qua trusted proxy, thử 429.
- [ ] Đóng B03: TTL/revoke/rotate/recovery cho session, logout phía server, quyết định localStorage.
- [ ] Đóng B04: consent guard nhất quán trên các alias API legacy và lifecycle revoke/delete.
- [ ] Đóng B05: staging → production, domain HTTPS, cost/quota, Volume mount, backup+restore.
- [ ] Rà soát B06: danh mục thực không rỗng, provenance/quality; rules/allergens đủ nguồn
  cho các tính năng được công bố. Không ép GREEN/confirm bằng dữ liệu demo.
- [ ] Main protected, review PR và ba job CI bắt buộc, CD chờ CI hoặc manual promote.
- [ ] API runtime dùng DB user tối thiểu quyền; migration dùng credential riêng.
- [ ] Test CORS origin được phép/bị chặn; `/health/ready` 200 khi đúng schema, 503 khi DB lỗi.
- [ ] Test 401 thiếu/sai bearer, 404 cross-session cho household/member/meal/menu/assessment.
- [ ] Reload deep links SPA; FE không có secret, không còn API localhost trong bundle production.
- [ ] DB schema apply lại không làm mất dữ liệu, indexes/FK/collation review, restore drill pass.
- [ ] Log/analytics không chứa dữ liệu sức khỏe, tokens, ảnh; retention và monitoring được chốt.

## Chỉ khi bật AI hoặc lưu ảnh

- [ ] AI provider HTTP auth, payload/response schema, timeout, concurrency và inference thật pass.
- [ ] Consent gửi ảnh bị từ chối khi tắt; provider lỗi vẫn nhập thủ công và lưu bản nháp được.
- [ ] R2 SDK/runtime/migration được triển khai, bucket private, object_key không chứa PII/token.
- [ ] Signed GET chỉ được cấp sau ownership; signed URL TTL/retention/xóa orphan được thử.
- [ ] Upload ảnh decode/re-encode, pixel cap, EXIF stripping và xóa sau revoke theo policy.

## Bàn giao vận hành

- [ ] Người vận hành điền biến thật theo [environment](./environment.md), không commit secrets.
- [ ] Thực hiện [runbook](./runbook.md), ghi deployment IDs/commit, owner, timestamp và kết quả.
- [ ] Lưu bằng chứng rollback app + restore DB staging; không xóa volume để rollback.
- [ ] Chủ dự án ký nghiệm thu các giới hạn MVP và xác định người đóng từng BLOCKED.
