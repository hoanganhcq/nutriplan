# Triển khai MVP NutriPlan

**Account / CI image gate:** xem [nguyên nhân assertion và hướng dẫn nâng cấp MySQL
staging không mất dữ liệu](./account-schema-upgrade.md). Không chạy script diễn tập
database CI trên Railway; dùng `schema_admin --check` / `--apply` theo runbook mới.

**Cập nhật 2026-12-05:** [review trước merge](mvp-release-review.md) và
[proxy/public Frontend](vercel-staging.md) là trạng thái mới nhất. Chủ dự án đã
triển khai Vercel/Railway, thử luồng thủ công và tải mysqldump về máy. Production
Domain FE công khai; restore chưa thử. R01/R03 đã sửa và PASS local: **READY FOR COMMIT**,
chưa READY TO MERGE do R02 và CI revision mới chưa đạt. Các đoạn 2026-12-04
bên dưới là lịch sử chuẩn bị, không phải trạng thái mới nhất.

Mục tiêu: React/Vite trên Vercel Hobby, FastAPI trên Railway Hobby, MySQL 8.4
trên Railway với Volume, ảnh trên R2 khi có nhu cầu lưu ảnh. AI là tùy chọn.
Đã publish branch `deploy/staging-readiness`, mở [PR #6](https://github.com/hoanganhcq/nutriplan/pull/6)
và chạy GitHub Actions theo phê duyệt. PR chưa merge. Chưa tạo tài khoản, provision,
deploy hoặc kết nối DB production.

Đọc theo thứ tự:

**Đợt controlled staging hiện tại:** bắt đầu tại
[hướng dẫn tuần tự MySQL/Backend trước](./controlled-staging.md),
[env Backend staging](./staging-backend.env.example) và
[checklist browser E2E thật](./staging-e2e-checklist.md).
Giữ PR #6 chưa merge; Backend ban đầu private. Trước khi public ingress cần cơ chế
chặn người ngoài thực sự, chưa có trong revision đã test. Tài liệu mới cũng ghi
thay đổi Railway Config as Code và kiểm tra Effective Configuration cho service mới.

1. [Báo cáo readiness và các BLOCKED](./readiness-report.md).
2. [Cấu trúc, API và database](./architecture.md).
3. [Biến môi trường](./environment.md).
4. [Runbook triển khai và rollback](./runbook.md).
5. [R2 và tách AI](./storage-and-ai.md).
6. [Chiến lược kiểm thử](./testing-strategy.md), [kết quả thực tế](./runtime-validation-report.md).
7. [Checklist nghiệm thu](./acceptance.md).
8. [Gate CI và thao tác GitHub tiếp theo](./ci-verification.md).

Trạng thái 2026-12-04: **GO về gate CI cho controlled staging với dữ liệu test không
nhạy cảm**: ba job Linux PASS trước và sau constraints trong
[run 47172763360](https://github.com/hoanganhcq/nutriplan/actions/runs/47172763360).
Cloud chưa được triển khai/nghiệm thu; cần phê duyệt riêng trước bước Railway/Vercel.
**Public với dữ liệu sức khỏe thật vẫn NO-GO**: session, rate limit, consent legacy,
backup/cloud và dữ liệu có nguồn còn BLOCKED theo checklist.

Các file triển khai chính:

- [Vercel](../../frontend/vercel.json): Root Directory `frontend`, build `npm run build`,
  output `dist`, rewrite SPA, security headers.
- [Railway](../../railway.toml): Root Directory `/` (gốc repo), Dockerfile
  `backend/Dockerfile`, readiness `/health/ready`.
- [Dockerfile](../../backend/Dockerfile) và [.dockerignore](../../.dockerignore):
  copy backend, AI source và KB; không đưa model, secrets, venv hay frontend vào image.
- [CI](../../.github/workflows/ci.yml): kiểm tra trên Ubuntu, không có lệnh deploy.
  GitHub integrations của Vercel/Railway là CD sau khi người vận hành bật và cấu hình.
- [Quản trị schema](../../backend/app/db/schema_admin.py): mặc định read-only;
  `--apply` chỉ thêm bảng/cột/index theo migration hiện có, không seed/reset.

Không dùng `dev_db seed`, `dev_db reset` hay `/dev/seed-demo` trên production.
Không chạy pytest với credential production. Không tự sửa dữ liệu thiếu nguồn để
đạt màu GREEN hoặc để xác nhận bữa ăn.
