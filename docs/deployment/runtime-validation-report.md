# Kết quả kiểm thử thực tế

> Staging gate mới: [run 47181643141](https://github.com/hoanganhcq/nutriplan/actions/runs/47181643141)
> PASS 3/3 tại head `f89045b66a25ba95067d3ced6c4ead1f0b6c0671`, merge checkout
> `d65f55cc062c90d9c90d6ed53f1513211a07d8e3`. JUnit **126 backend + 34 AI contract/KB
> passed, 0 failed/error/skipped**. Image bật gate thật: route nghiệp vụ thiếu/sai
> token và OPTIONS bị chặn 403; gate hợp lệ không vượt bearer session (401).
> DB up: readiness 200; DB down: readiness 503; liveness vẫn 200. Artifacts SHA256
> và 28 runtime + 10 dev/test pins khớp. Local unit/slice: 110 passed, 16 deselected,
> exit 0 (Windows/Python 3.14; DB URL cố ý không tồn tại). Ruff/actionlint exit 0.
> Primary infra/image và browser checks dùng GitHub Actions, không dùng Docker/DB
> cá nhân. Cloud deployment vẫn NOT_RUN, chưa được phê duyệt chi phí; identity
> gateway/FE chưa triển khai. Không diễn giải kiểm thử gate thành cloud/public GO.

> Rà soát trước controlled staging 2026-12-04: PR #6 vẫn mở, HEAD `acc40d0…`,
> [run cuối 47174397366](https://github.com/hoanganhcq/nutriplan/actions/runs/47174397366)
> được đọc lại và vẫn success 3/3. Artifacts đã lưu local và đối chiếu hashes.
> Cloud MySQL/Backend/Frontend và browser E2E thật vẫn NOT_RUN. Xem
> [controlled-staging](./controlled-staging.md) để thực hiện lần lượt;
> không dùng trạng thái CI để bỏ qua gate quyền truy cập/ngân sách/cloud.

> Báo cáo này ghi nhận lần local ngày 2026-12-03. Gate CI cập nhật ngày 2026-12-04
> nằm ở [ci-verification.md](./ci-verification.md): ba job đã PASS trước và sau
> constraints. Phần bổ sung cuối file ghi evidence Linux; các kết quả Windows dưới
> đây chỉ mô tả lần local lịch sử.

Ngày: **2026-12-03**. Môi trường thực: Windows, Node **20.20.2**, npm **10.8.2**,
Python venv **3.14.3**, MySQL Community **9.4.0** tạm, Playwright **1.65.2** + Chromium.
Mục tiêu triển khai/CI: Linux, Node 22, Python 3.12, MySQL 8.4.

**Tổng quan tại lần local 2026-12-03: local PASS; nghiệm thu production BLOCKED.**
Tại lần local đó chưa chạy remote CI, Docker image Linux, MySQL 8.4 hay cloud
staging. Không đổi MySQL sang SQLite. Xem bổ sung Linux 2026-12-04 cuối file.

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

## Bổ sung evidence Linux ngày 2026-12-04

Phần trên giữ nguyên bằng chứng **local Windows ngày 2026-12-03**. Giới hạn Linux
trong verdict lịch sử đã được kiểm chứng tiếp bằng GitHub Actions, không diễn giải
lại kết quả Windows thành kết quả Linux.

- [Run đầu 47171097137](https://github.com/hoanganhcq/nutriplan/actions/runs/47171097137):
  frontend/backend/linux-image **3/3 PASS**.
- [Run sau constraints 47172763360](https://github.com/hoanganhcq/nutriplan/actions/runs/47172763360):
  **3/3 PASS**, PR head `a398429041caee3995c22ea69225a42fa1fb57b3`, merge checkout
  `e16b8dca6e901c207115527c9b9115c51a4c8bd0`.
- Node 22.23.5: 4 unit tests + build + 3 Playwright tests; Python 3.12.16/Linux:
  103 backend + 34 AI contract/KB tests, 0 failed/error/skipped. MySQL 8.4.13,
  `lower_case_table_names=0`, 19 bảng uppercase, migration idempotence đạt.
- Image chạy MySQL thật, PORT/non-root/KB/package data/CORS guards đạt; DB dừng
  thì readiness 503 còn liveness 200. 28 runtime pins + 10 dev/test pins đã review,
  áp dụng và khớp artifacts của lần chạy lại; SHA256 artifacts đã đối chiếu API.

Chi tiết job links, hashes, phạm vi browser tests và constraints:
[ci-verification](./ci-verification.md). Gate CI cho controlled staging đạt;
cloud deployment, full browser/API/DB trên cloud và public health-data signoff còn
chưa nghiệm thu. PR chưa merge, không deploy cloud hoặc kết nối DB hiện có.
