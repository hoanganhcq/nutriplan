# Chiến lược kiểm thử trước triển khai

Ứng dụng mixed SPA + REST; giữ nguyên MySQL. Không chạy test vào database cá nhân
hoặc production. Các test có mock chỉ được báo là unit/API slice.

- Luồng cần xác minh: tạo session và household; consent → member; nhập món thủ công
  → đọc lại → assessment; cách ly dữ liệu giữa hai session; upload bị từ chối;
  AI tắt không làm hỏng nhập thủ công; schema chạy lại không mất dữ liệu.
- Primary: pytest + MySQL 8.4 tạm trên Linux, Docker image thực, Node build/test,
  Playwright cho điều hướng SPA và trạng thái lỗi API.
- Legacy assets: pytest trong backend/tests và node:test trong frontend/tests;
  quyết định reuse-with-edits vì không đổi stack. Không có browser E2E sẵn.
- Infra fallback: nếu Docker không chạy, unit/slice không cần DB; MySQL và Linux
  phải báo UNVERIFIED/BLOCKED, không dùng SQLite để tuyên bố MySQL đã đạt.
- Browser fallback độc lập: nếu không cài/chạy Chromium được, ghi nguyên lỗi,
  giữ browser E2E là BLOCKED; không dùng kết quả build thay cho browser test.
- CI: Ubuntu + MySQL 8.4 service mới, tài khoản test chỉ có trong job; init schema
  không seed; test fixtures có rollback. Không cung cấp secrets production.
- Acceptance: build, tests, schema hai lần và readiness phải pass; cross-session
  trả 404; thiếu bearer trả 401; upload quá mức trả 413; AI unavailable vẫn nhập
  thủ công được với danh mục có nguồn thật. Kiểm thử catalog/rules không đủ nguồn
  phải báo BLOCKED thay vì thêm dữ liệu giả.
- Baseline local trước chỉnh sửa: FE 4 test pass + build pass (sau khi cấp quyền
  tạo child process); BE 69 pass, 15 deselected (không MySQL/integration).
