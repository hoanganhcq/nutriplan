# Kết quả kiểm thử thực tế

> Báo cáo này ghi nhận lần local ngày 2026-12-03. Gate CI cập nhật ngày 2026-12-04
> nằm ở [ci-verification.md](./ci-verification.md): GitHub hiện có 0 workflow/0 run,
> chưa có Linux PASS. Không dùng các kết quả Windows dưới đây để nghiệm thu staging.

Ngày: **2026-12-03**. Môi trường thực: Windows, Node **20.20.2**, npm **10.8.2**,
Python venv **3.14.3**, MySQL Community **9.4.0** tạm, Playwright **1.65.2** + Chromium.
Mục tiêu triển khai/CI: Linux, Node 22, Python 3.12, MySQL 8.4.

**Tổng quan: local PASS; nghiệm thu production BLOCKED.** Chưa chạy remote CI,
Docker image Linux, MySQL 8.4 hay cloud staging. Không đổi MySQL sang SQLite.

## Kết quả cuối cùng

| Phép kiểm tra | Kết quả | Exit code | Bằng chứng / giới hạn |
|---|---|---|---|
| `npm ci` từ frontend | PASS | 0 | Cài sạch 28 packages; audit npm báo 0 vulnerabilities, không thay audit Python/OS |
| FE `npm test` | PASS | 0 | **4 passed**, 0 failed |
| FE `npm run build` với HTTPS test origin | PASS | 0 | 55 modules; JS 228.85 kB / gzip 73.53 kB; CSS 26.55 kB / gzip 6.51 kB |
| Build dùng `VITE_API_URL=http://localhost:8000` | PASS (negative test) | 1 kỳ vọng | Từ chối với `Set VITE_API_URL to the HTTPS backend origin before building` |
| FE `npm run test:e2e` | PASS trong scope browser smoke | 0 | **3 passed**, 11.8s; production bundle qua Vite preview |
| MySQL instance mới: apply → apply → check | PASS | 0/0/0 | Tạo **19 bảng**, chạy lại không pending, không seed |
| BE toàn bộ pytest trên MySQL tạm | PASS | 0 | **99 passed**, 0 skipped, 0 failed; 3.53s thời gian pytest |
| AI `pytest ai/tests/evaluation` | PASS (contract/KB only) | 0 | **34 passed**, 0.26s; không chạy/validate neural networks |
| API startup thật với cấu hình production | PASS | 0 | Uvicorn, liveness 200 trong **1.16s**; DB cố ý không tồn tại tại localhost:1 |
| Production guards/CORS/failure readiness | PASS | 0 | live 200, ready 503, services/vision unavailable, dev/docs 404, origin đúng được phép/origin khác bị chặn |
| Ruff trên tất cả source/test/script thay đổi | PASS | 0 | Không tuyên bố lint toàn bộ code legacy |
| Build wheel backend local | PASS | 0 | Wheel chứa `app/db/schema.sql`, `rules.seed.json`; không có env/model; chưa thay cho build image Linux |
| Config parsers | PASS | 0 | GitHub workflow 3 jobs, Railway TOML, Vercel JSON, OpenAPI 39 paths, lockfile root dependencies |
| Kiểm tra link tài liệu và diff whitespace | PASS | 0 | Các link nội bộ deployment tồn tại; `git diff --check` đạt |
| Scan API localhost trong JS production | PASS | 0 | Bundle không chứa localhost:8000 hoặc 127.0.0.1:8000 |
| Scan patterns secret working tree | PASS trong phạm vi giới hạn | 0 | **242 text files** tại thời điểm scan, không match private key/AWS/GitHub/OpenAI token patterns; không phải audit Git history |
| Build và chạy image Linux | **BLOCKED** | n/a | Docker engine lỗi 500; WSL thiếu VM feature |
| MySQL Linux 8.4 và cloud integration | **BLOCKED** | n/a | Chưa có runtime Linux khả dụng; không kết nối production |

Sau kiểm thử, các tiến trình API/MySQL do test tạo đã được dừng và datadir tạm đã
được dọn. Database MySQL hiện có không được dùng hoặc sửa bởi test runner mới.

## Scope cụ thể

Backend suite gồm unit/API slice và integration MySQL, không gọi tất cả là E2E.
Test mới dùng catalog thật **150 món / 11 nguồn** để tạo bữa thủ công khi AI tắt,
đọc lại gram/món/trạng thái draft, kiểm tra persistence trực tiếp, xác nhận session
khác nhận 404, thiếu bearer nhận 401, schema apply lại bảo toàn meal/token và
readiness 200 khi schema đầy đủ. Các fixture chỉ tồn tại trong DB tạm/transaction.

Các test legacy sử dụng dữ liệu tổng hợp có đánh dấu cho test/demo. Không seed chúng
vào MVP hoặc sử dụng để chứng minh clinical correctness. Không ép các tình huống
`INSUFFICIENT_DATA` thành GREEN; test hiện hữu xác nhận bữa vẫn draft khi thiếu nguồn.

Browser kiểm thử: landing → trang tạo phiên; deep-link/reload và redirect khi chưa
đăng nhập; lỗi network API hiển thị thông báo, localStorage không tự sinh session.
Test lỗi network có chủ động `route.abort`, không giả lập response thành công.
**Chưa có browser journey tạo session/consent/meal qua API MySQL thật**; phần đó
được kiểm tra bằng API integration và còn cần E2E staging.

AI tests kiểm schema, image input policy, arithmetic/KB/provenance và giới hạn sử
dụng clinical context. Không chứng minh chất lượng checkpoint, inference runtime,
GPU, cold start, RAM hay độ chính xác khẩu phần. CI checkout không có provenance
snapshot local có thể skip test provenance; cần review nguồn độc lập khi phát hành data.

## Lỗi đã gặp và xử lý

- Node/Vite test/build trong sandbox bị `spawn EPERM`. Chạy lại có quyền tạo child
  process: đạt. Không sửa mã ứng dụng để che lỗi môi trường.
- Pip build wheel ban đầu bị sandbox chặn ghi build tracker; chạy lại ngoài sandbox
  đã build và kiểm tra package data thành công.
- Lần chạy MySQL đầu: **96 pass / 1 fail** do assertion test mới đọc `imageCount`
  không nằm trong response contract. Sửa test để kiểm tra `MEAL.image_count` trực
  tiếp, giữ nguyên response nghiệp vụ. Lần kế tiếp 97 pass, rồi bổ sung 2 test TLS
  đạt tổng 99 pass.
- Windows mysqld có tiến trình con; cleanup đầu tiên giữ file InnoDB. Runner được
  sửa dùng shutdown qua đúng cổng local instance vừa tạo, rồi đợi và cleanup. Instance
  cũ cũng đã shutdown và dọn đúng datadir; không dừng MySQL service sẵn có.
- Một lần cập nhật npm lockfile từ root gặp ENOENT; thực hiện lại trong frontend,
  kiểm tra consistency rồi `npm ci`/test/build/browser đều đạt.
- FastAPI TestClient phát **1 StarletteDeprecationWarning** về httpx/httpx2. Không
  có test thất bại do warning này; cần review dev dependency khi chốt lock.
- `docker info` ban đầu không có pipe engine; sau khi thử start trả lỗi API 500.
  `wsl -d Ubuntu --exec ...` trả `HCS_E_SERVICE_NOT_AVAILABLE`: tính năng VM chưa
  được cài/bật. Không tự thay cấu hình Windows/BIOS hay reboot máy.

## Lệnh tái lập

Chạy từ gốc repo, shell PowerShell:

```powershell
$env:VITE_API_URL = 'https://api.example.invalid'
Set-Location frontend
npm.cmd ci
npm.cmd test
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd run test:e2e
Set-Location ..
& backend/.venv/Scripts/python.exe backend/scripts/smoke_production.py
& backend/.venv/Scripts/python.exe backend/scripts/test_isolated_mysql.py
& backend/.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider ai/tests/evaluation
```

MySQL runner cần `mysqld` trên PATH và quyền chạy child process/ghi thư mục Temp;
nó không đọc credential DB hiện có. Chỉ chạy pytest thủ công khi biết rõ URL là DB
test; không dùng credential production. CI và Linux hướng dẫn trong [runbook](./runbook.md).

## Verdict

```text
environment:
  docker: UNAVAILABLE — engine API 500, WSL HCS_E_SERVICE_NOT_AVAILABLE
  node: AVAILABLE — v20.20.2
  playwright: AVAILABLE — 1.65.2 + Chromium, install succeeded
  infra-tier: FALLBACK(native isolated MySQL 9.4 on Windows) — Linux unverified
  browser-tier: PRIMARY(Playwright) — compiled bundle; API failure is fault injection
startup: PASS — exit_code: 0, uvicorn production smoke, /health/live 200, 1.16s
integration: PASS — exit_code: 0, backend 99 passed/0 failed/0 skipped, real temporary MySQL
e2e: PARTIAL — exit_code: 0, browser 3 passed/0 failed, full browser/API/DB journey unverified
overall: NEEDS_SIGNOFF — local checks pass; Linux/cloud and security/data BLOCKED remain
```

Xem [readiness](./readiness-report.md) và [acceptance](./acceptance.md) trước khi mở public.
