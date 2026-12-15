# Kiểm chứng GitHub Actions trước staging

Cập nhật **2026-12-04** (Asia/Saigon). Publish branch/commit/push/PR và chạy CI đã
được chủ dự án phê duyệt. [PR #6](https://github.com/hoanganhcq/nutriplan/pull/6)
từ `deploy/staging-readiness` vào `main` vẫn mở, chưa merge. Không deploy cloud,
không dùng credentials production, không thay đổi DB hiện có, không triển khai AI/R2.

## Git và review phạm vi

- Trước publish: branch `main`, HEAD và remote main đều là
  `1799a6c078a41a48bd4a4155a55f994f6566ba99`; index trống; 20 tracked files sửa,
  34 files untracked. API GitHub lúc `2026-12-03T17:43:54Z` có 0 workflow/0 run.
  Đây là lịch sử trước publish, không phải trạng thái CI hiện tại.
- Review diff và manifest **53 file ban đầu**; stage đúng manifest. Kiểm tra
  credential URLs/assignments: chỉ placeholders, biến chương trình hoặc credentials
  cố định của DB test tạm. Không thấy token/private key trong nội dung được stage.
  Không đưa `.env` thật, checkpoints, dữ liệu cá nhân hoặc file ngoài phạm vi vào commit.
  Kiểm tra này không thay cho secret scan toàn bộ Git history.
- Tạo branch từ working tree hiện có, giữ nguyên các thay đổi; commit chuẩn bị
  `7da0f16ccfee5fb7d62fd4cb931afc3960d582e9`, normal push rồi tạo PR #6.
- File cá nhân `docs/planning/t01-doi-chieu-yeu-cau.md` vẫn untracked, không sửa/stage.
- Commit constraints `a398429041caee3995c22ea69225a42fa1fb57b3` bổ sung hai file pins;
  [manifest hiện tại](./staging-files.txt) có **55 file**, không thêm dữ liệu/model.
- Dùng Git Credential Manager hiện có và GitHub REST API. Token chỉ ở bộ nhớ,
  không ghi vào command, file, report hoặc artifacts. Không force push/merge.

## Run Linux đầu tiên: PASS

[Run 47171097137, attempt 1](https://github.com/hoanganhcq/nutriplan/actions/runs/47171097137)
hoàn tất `success` lúc `2026-12-03T18:18:27Z` (2026-12-04 giờ Việt Nam).

| Revision | SHA |
|---|---|
| PR head | `7da0f16ccfee5fb7d62fd4cb931afc3960d582e9` |
| Checkout merge SHA, đối chiếu artifacts | `0c63b733ea9bf48db91d1c731dfab518cb49f2ba` |
| Base main | `1799a6c078a41a48bd4a4155a55f994f6566ba99` |

| Job | Kết quả thực tế |
|---|---|
| [frontend](https://github.com/hoanganhcq/nutriplan/actions/runs/47171097137/job/144484365887) | **PASS**: Ubuntu, Node **22.23.5**, npm **10.9.9**, `npm ci`, **4/4 unit tests**, build thành công, **3/3 Playwright tests** |
| [backend](https://github.com/hoanganhcq/nutriplan/actions/runs/47171097137/job/144484366699) | **PASS**: Ubuntu, Python **3.12.16**, MySQL **8.4.13**, `lower_case_table_names=0`, đủ **19 bảng uppercase**; apply → apply → check; **103 backend + 34 AI contract/KB tests**, 0 failed/error/skipped; `pip check` sạch |
| [linux-image](https://github.com/hoanganhcq/nutriplan/actions/runs/47171097137/job/144484366539) | **PASS**: build từ root, Python **3.12.16**, DB MySQL 8.4 thật; migration idempotent; PORT **8765**, uid **10001**, KB **150 foods**, SQL package data; readiness 200 khi DB up, 503 khi DB down và liveness vẫn 200; docs/dev routes 404, AI unavailable, CORS, `pip check` đạt |

Backend JUnit không bỏ qua suite MySQL. Cảnh báo Starlette TestClient còn trong log,
không làm test fail. Chromium mất gần 6 phút cài trên runner nhưng hoàn tất;
không có job thất bại, không cần bỏ test hoặc sửa nghiệp vụ để đạt xanh.
Browser tests chỉ xác minh SPA/login/deep links và lỗi API được fault-inject;
chưa chứng minh toàn bộ browser → API → DB trên cloud. API/MySQL flow được kiểm
bằng backend suite trên MySQL thật. Không chạy neural inference trong CI.

## Review dependency artifacts và constraints

Artifacts giữ **7 ngày**. Đã tải backend/image, đối chiếu SHA256 ZIP với GitHub,
đọc environment, commit.txt, JUnit và API logs. Cả hai môi trường Linux x86_64,
Python 3.12.16; toàn bộ **28 runtime versions trùng nhau**. Backend có thêm
**10 dev/test packages**. Không dùng freeze Windows hoặc artifact từ run lỗi.

| Artifact run đầu | SHA256 do GitHub cung cấp |
|---|---|
| image-linux-evidence | `e51a41dddc4b9a4b701e7fee6f1d03aebe5d849f721e232a557694c636a59763` |
| backend-linux-evidence | `b401551af334972ce73a9c5befa8176efcbc793726f518b4e9e4a61beb22a1cc` |
| frontend-linux-evidence | `4a1fed9fd2005a66815487ab0a316334d818604bf2fc68630681c7d48c163f0c` |

- [Runtime constraints](../../backend/constraints-linux-py312.txt): 28 pins,
  gồm FastAPI 0.165.1, Uvicorn 0.55.0, mysql-connector-python 26.10.0,
  pydantic 2.14.4, jsonschema 4.26.0 và các transitive packages thực tế.
- [Dev constraints](../../backend/constraints-dev-linux-py312.txt): tham chiếu
  runtime constraints bằng `-c`, thêm 10 pins pytest/httpx/Pillow và dependencies.
- Backend CI cài `pip install -c constraints-dev-linux-py312.txt '.[dev,ai-test]'`.
  [Dockerfile](../../backend/Dockerfile) COPY runtime constraints và cài
  `pip install -c constraints-linux-py312.txt .`.
  [.dockerignore](../../.dockerignore) đã cho phép runtime constraints; cache key CI
  bao gồm cả hai file pins. Dev packages không được đưa vào image runtime.
- Phạm vi **Linux x86_64 / Python 3.12**. Không khóa project local, pip/setuptools/
  wheel, base image digest hoặc neural packages. Constraints không phải lockfile
  có hashes hoặc kết quả CVE audit. Base image/toolchain và security audit còn riêng.

## Run sau constraints

[Run 47172763360](https://github.com/hoanganhcq/nutriplan/actions/runs/47172763360)
kiểm commit `a398429041caee3995c22ea69225a42fa1fb57b3`.
**PASS**, attempt 1, hoàn tất `2026-12-03T18:23:01Z`.
Checkout merge SHA trong cả ba artifacts:
`e16b8dca6e901c207115527c9b9115c51a4c8bd0`.

| Job | Kết quả sau áp dụng constraints |
|---|---|
| [frontend](https://github.com/hoanganhcq/nutriplan/actions/runs/47172763360/job/144490312130) | **PASS**, Node 22.23.5, npm 10.9.9, npm ci/unit/build/Playwright đều đạt |
| [backend](https://github.com/hoanganhcq/nutriplan/actions/runs/47172763360/job/144490312780) | **PASS**, Linux/Python 3.12.16, MySQL gate + migration + pip check; JUnit **103 + 34 passed**, 0 failed/error/skipped |
| [linux-image](https://github.com/hoanganhcq/nutriplan/actions/runs/47172763360/job/144490312876) | **PASS**, build và toàn bộ DB-up/DB-down smoke, PORT/non-root/KB/package data/CORS guards đạt |

Đã tải đủ ba artifacts của run sau constraints, kiểm SHA256 ZIP với API, đối chiếu
commit.txt. **28 runtime pins khớp chính xác image/backend và 10 dev/test pins khớp
backend**, không thiếu/thừa package runtime trong snapshot. Candidate vẫn được ghi
như evidence, không tự thay constraints đã review.

| Artifact run sau constraints | SHA256 đã tải và xác minh |
|---|---|
| image-linux-evidence | `f02337a21ffb4e75559343c43adadd38e0bf8326adb23ece45d2c0588d72be1b` |
| backend-linux-evidence | `bf67b4becda3d8c9b6d6a67170525a670b7fc17ab50345d05a85a8b87e9ab29e` |
| frontend-linux-evidence | `c24b4882acb54e2029983d655e6e41f21adb56467f57e8c2ac3e66ac4f3d5bc2` |

**Gate CI: GO cho controlled staging dùng dữ liệu test không nhạy cảm.** Không có
CI failure cần sửa; thay đổi tiếp theo chỉ chốt báo cáo/checklist/hướng dẫn theo
bằng chứng đã đạt. Latest-head status tiếp tục xem [Checks của PR #6](https://github.com/hoanganhcq/nutriplan/pull/6/checks)
sau mỗi push; một run xanh trước đó không xác nhận thay đổi runtime tương lai.
Chưa merge/deploy hoặc nghiệm thu cloud/public.

## Cấu hình và giới hạn kiểm chứng

[MVP checks](../../.github/workflows/ci.yml) có ba job Ubuntu, timeout 15/15/20 phút,
permissions `contents: read`, không production secrets và không có lệnh deploy.
Job backend dùng root chỉ trên MySQL service mới để suite tạo DB test UUID;
job image dùng `ci_app` trên database/container/network CI riêng. Cleanup chỉ xóa
resources tạm của runner. Không kết nối MySQL trên máy cá nhân hoặc production.

Local trước publish: actionlint **1.7.12 exit 0**, Ruff exit 0, **87 unit/slice
passed, 16 deselected** trên Windows Python 3.14.3. Actionlint tắt shellcheck/pyflakes;
đây là kiểm tĩnh, không được dùng thay kết quả Linux. Sau khi thêm pins, actionlint
và `git diff --check` vẫn exit 0. Kết quả local ban đầu giữ ở
[runtime-validation-report](./runtime-validation-report.md).

## Việc tiếp theo trên GitHub, Railway và Vercel

1. **GitHub:** review PR #6 và latest-head Checks; giữ PR chưa merge. Khi gate CI
   sau constraints đạt, admin cấu hình required checks `frontend`, `backend`,
   `linux-image`, bảo vệ main, xác định revision triển khai. Lưu artifacts trước
   hết 7 ngày. Chỉ bật CD sau phê duyệt; không tự bật workflow/deploy bypass CI.
2. **Railway:** sau phê duyệt riêng về cloud/chi phí, tạo staging tách production;
   MySQL 8.4 + Volume `/var/lib/mysql`, private networking, users app/migration riêng,
   backup và restore drill. API context `/`, Dockerfile `backend/Dockerfile`,
   production env/CORS origin chính xác, `VISION_PROVIDER=unavailable`.
   Thực hiện migration additive theo [runbook](./runbook.md), không reset DB.
3. **Vercel:** sau phê duyệt cloud, cấu hình cùng revision, Root `frontend`,
   Node 22, `VITE_API_URL` HTTPS staging. Thêm đúng origin Vercel vào CORS backend;
   kiểm tra rewrite/deep link và session/consent/manual meal với API/MySQL thật.
4. **Nghiệm thu:** chỉ dữ liệu test không nhạy cảm. CI GO cho phép bước chuẩn bị
   controlled staging; cloud deployment chưa được thực hiện/nghiệm thu. Public
   health-data release vẫn NO-GO với B02–B06 trong [readiness](./readiness-report.md).
