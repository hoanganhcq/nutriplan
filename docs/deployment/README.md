# Triển khai MVP NutriPlan

Mục tiêu: React/Vite trên Vercel Hobby, FastAPI trên Railway Hobby, MySQL 8.4
trên Railway với Volume, ảnh trên R2 khi có nhu cầu lưu ảnh. AI là tùy chọn.
Không có thao tác tạo tài khoản, provision, deploy, push hay kết nối DB production
nào được thực hiện trong đợt chuẩn bị này.

Đọc theo thứ tự:

1. [Báo cáo readiness và các BLOCKED](./readiness-report.md).
2. [Cấu trúc, API và database](./architecture.md).
3. [Biến môi trường](./environment.md).
4. [Runbook triển khai và rollback](./runbook.md).
5. [R2 và tách AI](./storage-and-ai.md).
6. [Chiến lược kiểm thử](./testing-strategy.md), [kết quả thực tế](./runtime-validation-report.md).
7. [Checklist nghiệm thu](./acceptance.md).
8. [Gate CI và thao tác GitHub tiếp theo](./ci-verification.md).

Trạng thái cập nhật 2026-12-04: **NO-GO staging khi chưa có Linux CI và lần chạy lại
với constraints đã chốt; chưa nghiệm thu để mở public với dữ liệu sức khỏe thật**.
Cấu hình sẵn sàng để người vận hành review; các phụ thuộc cloud, bảo mật session,
giới hạn lạm dụng và dữ liệu có nguồn cần được chốt theo checklist.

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
