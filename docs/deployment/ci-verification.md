# Gate GitHub Actions trước triển khai staging

Ngày cập nhật: **2026-12-04** (Asia/Saigon).

**Kết luận: NO-GO staging.** Workflow đã được rà soát và tăng cường ở local, nhưng
chưa có run Linux thực tế. Không tự push/merge/dispatch/deploy, không tạo dịch vụ,
không dùng credential production, không chạy Docker/WSL hay sửa DB hiện có trong
lượt này. AI inference và R2 không được triển khai.

## 1. Git và GitHub thực tế

| Nội dung | Bằng chứng |
|---|---|
| Branch hiện tại | `main`, tracking `origin/main` |
| Local HEAD | `1799a6c078a41a48bd4a4155a55f994f6566ba99` |
| Remote main qua `git ls-remote` | Cùng SHA với local HEAD |
| Index | Trống; không có file staged |
| Working tree trước lượt rà soát này | 20 tracked files đã sửa cùng các file triển khai chưa tracked từ lượt trước |
| Working tree sau lượt rà soát | 20 tracked files modified + 34 untracked files; manifest 53 file triển khai, còn 1 planning file cá nhân ngoài manifest |
| Workflow chuẩn bị | `.github/workflows/ci.yml` còn untracked; remote SHA chưa chứa workflow này |
| Repository | Public, default branch `main`, [hoanganhcq/nutriplan](https://github.com/hoanganhcq/nutriplan) |
| Actions workflows | REST `GET /repos/hoanganhcq/nutriplan/actions/workflows`: **total_count=0** |
| Actions runs | REST `GET /repos/hoanganhcq/nutriplan/actions/runs?per_page=10`: **total_count=0** |

Metadata/workflow API được đọc lúc `2026-12-03T17:43:54Z` (2026-12-04 giờ Việt Nam).
Truy vấn chỉ đọc, không gửi dispatch. GitHub CLI `gh` không có trên PATH; REST
public đủ để xác nhận không có run. Không suy ra có quyền ghi từ quyền đọc public.
Lần truy cập mạng trong sandbox lỗi proxy `127.0.0.1:9`; đọc lại ngoài sandbox đạt.

Tài liệu planning có sẵn `docs/planning/t01-doi-chieu-yeu-cau.md` được giữ nguyên,
không có trong manifest stage của công việc triển khai. Không đổi branch, stage
hay commit tự động. Diff từ HEAD còn bao gồm thay đổi của lượt chuẩn bị trước,
không quy tất cả thành thay đổi mới của lượt này.

## 2. Job đã được cấu hình và kết quả thực tế

| Job | Nội dung trong workflow hiện tại | Kết quả GitHub thực tế |
|---|---|---|
| `frontend` | Ubuntu; Node 22; `npm ci`; 4 unit tests hiện có; production build; cài Chromium; Playwright; lưu Node/npm/SHA và browser report | **NOT_RUN / BLOCKED**, không có run ID |
| `backend` | Ubuntu; Python 3.12; MySQL 8.4 service mới; `pip check`; version server + tên bảng; apply → apply → check; toàn bộ backend pytest; AI contract/KB tests; JUnit + environment snapshot | **NOT_RUN / BLOCKED**, không có run ID |
| `linux-image` | Build context gốc; image Python 3.12; MySQL 8.4 mới trong network CI; migration từ image; PORT=8765; HTTP readiness 200 khi DB up; non-root uid 10001; KB/package data; `pip check`; tắt DB CI → readiness/health 503, liveness 200; logs + cleanup | **NOT_RUN / BLOCKED**, không có run ID |

Không dùng local unit tests, actionlint hoặc kết quả Windows trước đây để ghi PASS
cho một trong ba job. Timeout lần lượt 15/15/20 phút; artifacts giữ 7 ngày, ghi cả
khi failure để phân tích. Bước cleanup được phép bỏ qua lỗi cleanup riêng, không
bỏ qua exit code của build/migration/tests/smoke.

Artifacts dự kiến:

- `frontend-linux-evidence`: commit SHA, Node/npm version, Playwright HTML và traces.
- `backend-linux-evidence`: backend/AI JUnit, Linux/Python/package metadata và candidate.
- `image-linux-evidence`: SHA, image metadata, environment/candidate trong image,
  API/MySQL logs; không đưa container inspect chứa env vào report.

Các candidate xuất hiện cả trong run lỗi chỉ là bằng chứng để phân tích, không phải
constraints đã phê duyệt. Các biến DB đều là giá trị test cố định trên instance mới.
Job `backend` cần root test để suite tạo/xóa database UUID; job image dùng `ci_app`
chỉ trên DB test. Không có references đến GitHub production secrets hay lệnh deploy.

## 3. Lỗi/gap được sửa đúng phạm vi CI

1. **Docker smoke cũ chỉ có DB không tồn tại:** không thể chứng minh image kết nối
   MySQL 8.4/schema thật. Job mới kiểm cả DB hoạt động và DB dừng trên instance CI riêng.
2. **Chưa kiểm định version/case sensitivity:** script mới yêu cầu `VERSION()` bắt
   đầu `8.4.`, `@@lower_case_table_names=0` và đủ 19 bảng uppercase chính xác.
3. **Root access của MySQL service phụ thuộc mặc định image:** khai báo rõ
   `MYSQL_ROOT_HOST=%` chỉ trong service CI, không đưa sang production.
4. **Chưa lưu dependencies để chốt sau CI:** ghi snapshot backend và image riêng;
   candidate loại project local và pip/setuptools/wheel, không có `@ file:///...`.
5. **Evidence xanh chưa đầy đủ:** upload artifacts cả khi thành công; thêm JUnit AI,
   runtime/SHA, `pip check`, timeout và cleanup tài nguyên tạm.
6. **Railway PORT/non-root chưa được smoke:** chạy API với port 8765 khác mặc định,
   kiểm uid 10001; giữ nguyên CMD và nghiệp vụ trong image.

Không sửa schema SQL, repositories/services nghiệp vụ, API/FE hay dependencies
runtime trong lượt này. Dockerfile chỉ thêm ghi chú build context. Snapshot Python
local Windows không được chép sang constraints Linux.

File sửa/thêm **trong lượt này**:

- [.github/workflows/ci.yml](../../.github/workflows/ci.yml).
- [backend/Dockerfile](../../backend/Dockerfile): chỉ ghi chú context, không đổi CMD.
- [check_ci_database.py](../../backend/scripts/check_ci_database.py),
  [capture_ci_environment.py](../../backend/scripts/capture_ci_environment.py),
  [smoke_ci_image.py](../../backend/scripts/smoke_ci_image.py).
- [test_ci_checks.py](../../backend/tests/test_ci_checks.py).
- [readiness-report](./readiness-report.md), [runbook](./runbook.md),
  [acceptance](./acceptance.md), [README](./README.md),
  [runtime-validation-report](./runtime-validation-report.md) (thêm liên kết tới gate mới).
- Báo cáo CI này và [staging-files.txt](./staging-files.txt).

## 4. Kiểm chứng local đã chạy trong lượt này

| Kiểm tra | Kết quả thực tế | Giới hạn |
|---|---|---|
| actionlint 1.7.12, official release + SHA256 verified | **PASS, exit 0** | `-shellcheck= -pyflakes=`; không thay runtime Actions/shellcheck |
| Ruff trên ba script CI và unit tests mới | **PASS, exit 0** | Chỉ các file mới |
| `pytest -m 'not integration and not mysql_support' backend/tests` | **87 passed, 16 deselected**, exit 0 | Python 3.14.3, Windows; DB URL bị ép tới localhost:1, không kết nối DB thật |
| Parser workflow/config, 19 bảng và FK uppercase, critical inputs tracked | **PASS, exit 0** | Kiểm tĩnh, chưa execute DDL trên Linux |
| Guard CLI database khi không opt-in CI | **PASS (negative test)** | Script từ chối trước khi mở connection; không đọc credential `.env` |
| Guard evidence Linux trên máy Windows/Python 3.14 | **PASS (negative test)** | Script từ chối ghi evidence mang nhãn Linux/Python 3.12 |
| Links tài liệu, manifest 53 file và `git diff --check` | **PASS, exit 0** | Index vẫn trống, planning file cá nhân được loại khỏi manifest |

Workflow SHA256 được lint/parse:
`665d6c011959b3a69e833985ca09202603f473287ccb74595f4017352249daab`.
Hai negative-test CLI cố ý trả exit code 1 và wrapper xác nhận lỗi đúng kỳ vọng;
không diễn giải lỗi guard thành runtime integration PASS.

Unit tests mới kiểm tra gate từ chối server sai version/case, không lẫn liveness
với readiness, và candidate không chứa local project/build tooling. Fake responses
chỉ kiểm tra code gate; không được ghi là MySQL/Docker integration pass.
Một Starlette TestClient deprecation warning còn tồn tại. Kết quả local đầy đủ ngày
2026-12-03 nằm ở [runtime-validation-report](./runtime-validation-report.md).

Build context đã đối chiếu: [Dockerfile](../../backend/Dockerfile) dùng gốc repo;
[.dockerignore](../../.dockerignore) cho backend app, AI source và JSON KB/schema,
loại env/venv/node_modules/checkpoints. Các input KB chính đã tracked dù food KB
có entry trong gitignore. `jsonschema` là dependency runtime; SQL/JSON đã khai báo
package data. Chưa khẳng định các kiểm tra này tương đương Docker build thực tế.

## 5. Thao tác GitHub cần người vận hành thực hiện

Chỉ thực hiện phần publish dưới đây sau khi **bạn phê duyệt push branch/PR và việc
chạy GitHub Actions theo chính sách/budget tài khoản**. Các lệnh chưa được agent chạy.

1. Review diff và các file untracked bằng VS Code Source Control. Manifest tại
   [staging-files.txt](./staging-files.txt) chỉ liệt kê file chuẩn bị triển khai;
   không thêm tài liệu planning cá nhân. Không commit `.env` thật, tokens hoặc
   credential DB. Giữ Vercel/Railway auto-deploy tắt nếu integration đã được thiết lập.
2. Từ repo root, tạo branch và stage theo manifest, kiểm tra staged diff:

   ```powershell
   git switch -c ci/staging-readiness
   $deployFiles = Get-Content docs/deployment/staging-files.txt
   git add -- $deployFiles
   git diff --cached --stat
   git diff --cached --check
   git diff --cached
   # Chỉ sau khi review nội dung staged:
   git commit -m "ci: verify staging on Linux and MySQL 8.4"
   git push -u origin ci/staging-readiness
   ```

3. Trên [repository GitHub](https://github.com/hoanganhcq/nutriplan), tạo PR
   `ci/staging-readiness` → `main`, không merge. `pull_request` sẽ chạy workflow
   mới của PR; kiểm tra tab **Checks** và [Actions](https://github.com/hoanganhcq/nutriplan/actions).
   Nếu Actions bị tắt, repository admin bật trong Settings → Actions → General,
   cho phép các action checkout/setup/upload đang dùng. Fork PR có thể cần admin
   duyệt run; không cấp secrets production để sửa lỗi quyền chạy.
4. **Không cần merge vào main để thử PR CI.** Nút **Run workflow** của
   `workflow_dispatch` cần workflow hiện diện trên default branch; hiện main chưa
   có file đó nên không lấy việc thiếu nút này làm lỗi YAML. [GitHub docs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow).
5. Chờ đủ `frontend`, `backend`, `linux-image` có conclusion `success` trong cùng
   run/revision; ghi run URL, run attempt, tested SHA (PR có thể là merge SHA),
   thời gian và exit status. Tải ba artifacts trước khi hết 7 ngày. Xanh của commit
   cũ không xác nhận thay đổi vừa push. Sửa failure theo logs rồi push lại **branch PR**.

Không dùng lại log Windows hay tự điền run ID/conclusion. Nếu Actions bị chặn vì
quyền/quota/budget, giữ gate BLOCKED và ghi đúng thông báo từ GitHub.

## 6. Chốt constraints sau khi Linux lần đầu đạt

**Chưa thực hiện:** chưa có CI Linux success để làm đầu vào. Không thêm một file
constraints mang nhãn đã xác minh vào repository trong lượt này.

Sau khi ba job lần đầu pass:

1. Từ `image-linux-evidence`, lấy `environment.json` và `constraints.candidate.txt`
   của **image Linux Python 3.12**; từ backend artifact lấy dev/test dependency versions.
   Kiểm đúng run/SHA, Python/system, `pip check`, JUnit không che failed/skipped suites.
2. Review direct + transitive packages, so sánh các runtime package chung giữa
   backend và image. Nếu version khác, dùng runtime image làm constraint cho lần
   cài/test backend kế tiếp, không tự trộn hai version hoặc lấy freeze từ Windows.
3. Tạo `backend/constraints-linux-py312.txt` sau review, ghi run URL/SHA/provenance.
   Runtime constraints có thể kèm các pin dev/test đã review hoặc tách file dev.
   Không đưa project `meal-analysis-backend @ file:///...`, packages ML local,
   credentials hoặc pin platform Windows vào đó. Linux-only package như uvloop
   cần giữ rõ phạm vi Linux. Pip/build toolchain và base-image digest là phạm vi
   khóa riêng, không mặc nhiên được freeze runtime khóa hết.
4. Áp dụng **cùng runtime constraints** cho backend install và Docker build:
   backend job chạy `pip install -c constraints-linux-py312.txt '.[dev,ai-test]'`;
   Dockerfile COPY constraints trước RUN và dùng
   `pip install -c constraints-linux-py312.txt .`; bổ sung file vào allow-list
   `.dockerignore`. Không chỉ commit constraints mà quên đưa vào lệnh cài.
5. Push thay đổi constraints trên cùng PR sau review; chạy lại cả ba job sạch.
   So sánh versions được cài với pins và `pip check`, xác minh image + MySQL thật
   vẫn đạt. Chỉ cập nhật readiness thành CI PASS theo bằng chứng của run thứ hai.

Constraints giới hạn version, không tự cài package và không phải kiểm thử hay audit
CVE: xem [pip constraints](https://pip.pypa.io/en/stable/user_guide/#constraints-files)
và [repeatable installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/).

## 7. Sau CI: Railway và Vercel

Chưa tạo/deploy gì trong giai đoạn này. Sau run có constraints pass, review lại
gate với chủ dự án trước khi deploy staging có chi phí:

- **GitHub:** giữ PR chưa merge cho tới review; chọn đúng commit staging, cấu hình
  required checks. Không bật CD bỏ qua CI. Tất cả file trong manifest phải hiện
  diện ở revision được build.
- **Railway:** người vận hành tạo/chọn environment staging tách production; MySQL
  8.4 + Volume `/var/lib/mysql`, private networking, credential staging và backup;
  API build context `/`, Dockerfile `backend/Dockerfile`, env production + CORS đúng,
  provider unavailable; migration riêng theo [runbook](./runbook.md), không reset DB.
- **Vercel:** project staging/preview lấy cùng revision, Root `frontend`, Node 22,
  API URL HTTPS của staging. Thêm đúng origin FE vào CORS BE, giữ deployment thủ
  công/preview phù hợp cho tới khi gate cloud được phê duyệt.
- **Nghiệm thu staging:** readiness 200, route SPA reload, session/consent/manual
  meal qua browser/API/MySQL thật; giới hạn dữ liệu test không nhạy cảm. Public
  health data vẫn bị chặn bởi rate limit/session/consent/data review trong readiness.

GO staging có kiểm soát chỉ sau **CI Linux lần đầu pass → constraints review + áp
dụng → CI pass lại → chủ dự án phê duyệt cloud/staging**. Gate này không tự đóng
các BLOCKED bảo mật public, AI hoặc R2.
