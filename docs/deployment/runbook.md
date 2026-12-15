# Runbook Vercel + Railway + MySQL

> Cập nhật 2026-12-05: cloud đã được chủ dự án triển khai; Production Domain FE công
> khai. [Release review và checklist main/rollback](mvp-release-review.md) là trạng
> thái mới nhất. Bootstrap bên dưới chỉ dành cho instance mới, **không chạy lại trên
> nutriplanstaging**. R01/R03 đã sửa và PASS local, chưa deploy. R02 còn chặn merge;
> chỉ dùng dữ liệu giả lập, không thay Branch Protection hoặc cloud trong lượt này.

> Bổ sung 2026-12-04: cho service staging **mới**, ưu tiên
> [controlled-staging](./controlled-staging.md), theo checkpoint GitHub → MySQL →
> bootstrap → API private → ingress gate → FE. Hướng dẫn này có cập nhật chính sách
> Railway `railway.toml` deprecated; các bước Config as Code dưới đây là tham chiếu
> legacy, không đảm bảo áp dụng nguyên trạng cho service mới. Không mở domain API
> khi chưa có staging ingress gate; CORS không phải hạn chế người thử.

Tài liệu để người vận hành thực hiện sau khi giải quyết [BLOCKED](./readiness-report.md).
Các bước chuẩn bị ban đầu không phải bằng chứng nghiệm thu cloud hiện tại. Release
review tách thông tin chủ dự án cung cấp với kết quả test độc lập; restore chưa thử.

**Gate trước bước cloud:** thực hiện [CI verification](./ci-verification.md), có ba
job Linux pass và chạy lại thành công sau khi chốt constraints. Gate này đã đạt ở
[run 47172763360](https://github.com/hoanganhcq/nutriplan/actions/runs/47172763360),
commit `a398429041caee3995c22ea69225a42fa1fb57b3`. Xác minh Checks của revision
được chọn trước deploy; PR #6 vẫn chưa merge. Cloud cần phê duyệt riêng.

## 1. Kiểm tra branch và local

Review diff, không ghi đè file cá nhân hoặc tài liệu chưa commit. Tạo branch/PR bằng
quy trình của nhóm; tài liệu này không tự push/merge. Node 22, Python 3.12 là mục tiêu
CI. Linux Docker/MySQL 8.4 phải pass trước khi public.

```bash
# Từ gốc repository, trên Linux hoặc shell tương đương
cd frontend
npm ci
export VITE_API_URL=/api
npm test
npm run build
npx playwright install --with-deps chromium
npm run test:e2e
cd ../backend
python -m venv .venv
. .venv/bin/activate
# Linux x86_64 / Python 3.12: cùng runtime pins với image, kèm dev/AI contract tests
pip install -c constraints-dev-linux-py312.txt '.[dev,ai-test]'
python scripts/smoke_production.py
```

Lệnh smoke tự inject DB không tồn tại `127.0.0.1:1`, chỉ kiểm tra startup, CORS,
route guards và readiness lỗi; không chứng minh DB đang sẵn sàng.
Trên máy có `mysqld` local, có thể chạy `python scripts/test_isolated_mysql.py`.
Script tạo datadir tạm, cổng TCP loopback riêng, không đọc credential DB hiện có,
khởi tạo schema hai lần, chạy pytest, shutdown và xóa datadir tạm. MySQL root rỗng
chỉ dùng trong instance kiểm thử này. CI dùng MySQL 8.4 service tách biệt.

## 2. Railway MySQL và Volume

1. Người vận hành tạo project/environment staging trước; production tách riêng.
2. Thêm MySQL, chọn phiên bản tương thích đã test (mục tiêu 8.4). Không tự nâng từ
   MySQL cũ lên bản mới mà chưa dump/restore thử. Nếu dùng template, kiểm tra image
   tag thực tế thay vì giả định template luôn là 8.4.
3. Kiểm tra persistent Volume **mount `/var/lib/mysql`** của service MySQL, đúng
   environment và đúng datadir image. Volume không gắn vào service API.
4. Dùng private networking cho API↔MySQL; tắt/không tạo public TCP proxy khi không cần.
5. Tạo user runtime chỉ SELECT/INSERT/UPDATE/DELETE trên đúng database. Tài khoản
   migration riêng có CREATE/ALTER/INDEX và quyền cần cho FK; không dùng root cho API.
6. Cấu hình backup, retention, nơi lưu ngoài volume và thử restore. Volume không phải
   backup. Kiểm tra disk/quota/alerts và ngân sách trong tài khoản thật.

Không đụng vào DB hiện có trước khi có logical backup được kiểm chứng. Nếu chuyển
dữ liệu từ local: dump InnoDB bằng công cụ cùng major với server nguồn,
`--single-transaction --routines --triggers --events --no-tablespaces`; cung cấp
password qua prompt hoặc file cấu hình có quyền hạn chế, không ghi trong command
history/tài liệu. Restore vào **database staging mới**, kiểm tra row counts,
foreign keys, ký tự tiếng Việt, timezone UTC và tên bảng uppercase. Không chạy
reset/truncate hoặc restore đè dữ liệu production để thử.

## 3. Build backend và chuẩn bị schema

1. Railway service lấy source GitHub repository do người vận hành chọn.
2. Root Directory để `/` (gốc), config `railway.toml`; Dockerfile `backend/Dockerfile`.
   Docker build context là repository root. Image dùng non-root uid 10001, Python
   3.12 slim, không có ML stack/model hay frontend.
3. Inject [environment production](./environment.md). Đặt `ENVIRONMENT=production`
   ngay lần đầu. `DATABASE_URL` reference private MySQL URL với user app, không đưa
   credential vào Git. CORS origin FE dự kiến phải là HTTPS cụ thể.
4. Với database mới, readiness sẽ 503 cho tới khi schema được tạo. **Chưa bật automatic
   deploy lần đầu.** Dùng one-off job/container trong cùng private network với image
   vừa build và credential migration để chạy bước kế tiếp. Railway CLI chạy trên
   laptop thường không resolve private hostname; không nhầm `railway run` trên laptop
   với job thực sự chạy trong Railway.

Từ working directory `backend/` của container one-off:

```bash
# Đã backup và xác nhận đúng environment/database bằng kênh vận hành
python -m app.db.schema_admin --check
# exit 1 nghĩa còn thao tác thiếu, không phải lý do để reset DB
python -m app.db.schema_admin --apply
python -m app.db.schema_admin --check
```

Review danh sách thao tác trước apply. `--apply` chỉ bổ sung, nhưng ALTER/INDEX có
thể lock bảng và MySQL implicit commit. Không tự rollback DDL bằng cách drop cột.
Chạy một migration job tại một thời điểm; advisory lock bảo vệ lệnh schema_admin,
không bảo vệ công cụ khác chạy ngoài nó. Không dùng `app.db.dev_db init/seed/reset`
trên production: dev_db cố định DB `nutriplan` và ENV development.

Nhập catalog thật **một lần** trên DB mới sau khi review provenance/quality:

```bash
python -m app.db.vietfood_catalog
```

Lệnh validate KB và insert với `vietfood_food_id` ổn định; bản ghi đã có không bị
overwrite. Không chạy seed demo. Không tự bật rules chưa có nguồn. Với DB cũ đã có
danh mục, review khác biệt trước import; import không phải công cụ đồng bộ sửa dữ liệu.

5. Hạ quyền về user runtime, triển khai API; Railway cấp `PORT`; CMD tự bind
   `0.0.0.0`. Không override start command bằng localhost.
6. Tạo domain HTTPS cho API, kiểm tra `/health/live` 200 và `/health/ready` 200;
   `/health` có thể degraded vì AI chưa có và vẫn HTTP 200.
7. Xác nhận `/dev/seed-demo`, `/docs`, `/redoc` trả 404. Chưa bật http inference hoặc
   R2 nếu chưa hoàn tất [thiết kế và checklist](./storage-and-ai.md).

## 4. Vercel frontend

1. Người vận hành import GitHub repo, Root Directory `frontend`, Framework Vite,
   Node 22, build `npm run build`, output `dist`.
2. Bỏ `VITE_API_URL` cũ hoặc đặt `/api`. `BACKEND_API_ORIGIN` là HTTPS origin Railway;
   `STAGING_ACCESS_TOKEN` cùng secret Backend, chỉ ở Vercel server environment.
   FE không chứa gateway/database/R2/inference secret.
3. Review `frontend/vercel.json`; rewrite route SPA về index, giữ asset paths.
   CSP hiện cho HTTPS connect để backend domain thay đổi được; sau khi cố định domain
   nên thu hẹp `connect-src` về đúng API origin (và nơi signed image nếu bật R2).
4. Production Domain công khai theo quyết định chủ dự án, không có tester allow-list.
   Kiểm tra firewall 120 requests/60 giây/IP cho `/api/*` trên mọi domain/alias public.
   Origin/CORS không xác thực người gọi. Deploy chỉ sau phê duyệt, đối chiếu CORS BE.
   Thử truy cập thẳng và reload `/dang-nhap`, `/chup-bua-an`, `/gia-dinh`.
5. Kiểm tra trên desktop/mobile: tạo phiên, consent, member, thêm món thủ công, đọc
   bản nháp, quyền riêng tư. Không kỳ vọng xác nhận GREEN nếu rules/data chưa đủ nguồn.
   Confirm chỉ ghi nhận bữa đã ăn: RED vẫn được ghi nhật ký với cảnh báo giữ nguyên;
   không coi confirmed là an toàn sức khỏe. INSUFFICIENT_DATA vẫn giữ nháp/409.
6. Kiểm tra quy định sử dụng Vercel Hobby hiện hành trong tài khoản, đặc biệt mục
   đích thương mại; nếu không phù hợp cần đổi gói sau quyết định của chủ dự án.
   Tài liệu không xác nhận điều kiện/quota/giá tại thời điểm đăng ký.

## 5. CI/CD

Workflow `MVP checks` chạy PR/push main/workflow_dispatch, không deploy. Có ba job:
FE build + node tests + browser; BE MySQL 8.4 + migration idempotence + toàn bộ pytest;
Linux image build + real server smoke. Secrets của job MySQL là giá trị test trong
job, không trỏ đến production.

Người quản trị đặt branch protection main: PR review + cả ba job bắt buộc.
Vercel Git integration tạo preview cho PR và production sau merge main đã duyệt.
Railway Git integration chọn main, bật **Wait for CI** nếu tài khoản hỗ trợ và kiểm
tra deployment event thực tế. Nếu không có gate CI phù hợp, giữ manual promote;
không để merge trigger deploy bỏ qua checks. Không thêm deploy token/hook vào PR
không tin cậy, không dùng `pull_request_target` để chạy code PR cùng secrets.

Migration là bước riêng có backup và review, không nằm trong container CMD hoặc
automatic pre-deploy command. Với schema mới, chạy migration một lần trước release
cần schema đó; sau lần đầu giữ thay đổi kiểu expand/contract để release cũ còn chạy.
Preview FE dùng staging API/DB; không dùng DB production cho PR.

## 6. Giám sát và rollback

- Theo dõi readiness, HTTP 5xx/latency, connection count, CPU/RAM, volume disk,
  upload rejection, phí dịch vụ. AI degraded không page toàn hệ thống nếu manual còn chạy.
- Log không chứa bearer token, signed URLs, ảnh, DSN, hồ sơ sức khỏe hay body. Kiểm
  tra Railway request logs và cấu hình log retention bằng dữ liệu test không nhạy cảm.
- API rollback: chọn lại image/commit đã pass trước. FE rollback bản deployment
  Vercel đã kiểm chứng; đảm bảo API URL của bản build đó đúng environment.
- Schema additive không tự down-migrate. Nếu dữ liệu sai: dừng thao tác ghi,
  backup hiện trạng, restore snapshot vào **instance mới**, xác minh rồi chuyển
  reference có kiểm soát. Không xóa volume hay restore đè để rollback app.
- Khi nghi lộ secret: thu hồi/rotate credential cloud, DB, inference tại provider;
  cập nhật variables rồi deploy lại. Session chưa có revoke API là BLOCKED riêng.
