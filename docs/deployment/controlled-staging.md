# Staging có kiểm soát: GitHub → MySQL → Backend → Frontend

> Kế hoạch bootstrap 2026-12-04 bên dưới được giữ làm lịch sử. Trạng thái mới nhất
> là [release review 2026-12-05](mvp-release-review.md): cloud đã hoạt động theo chủ
> dự án, Production Domain public không All Deployments, có edge rate limit được
> báo cáo. Không chạy lại bootstrap trên DB hiện có; consent đã sửa/PASS local,
> chưa deploy; protection/CI revision mới còn chặn merge. Chỉ dùng dữ liệu giả lập.

Ngày rà soát: **2026-12-04**. Đây là hướng dẫn để người vận hành thực hiện tuần tự;
**chưa tạo/deploy dịch vụ, chạy DDL/import trên cloud hoặc phát sinh chi phí cloud**.
Chỉ dùng dữ liệu thử không gắn với người thật. AI inference và R2 không nằm trong đợt này.

## 0. Kết quả review và revision

| Nội dung | Bằng chứng vừa kiểm tra lại |
|---|---|
| PR | [#6](https://github.com/hoanganhcq/nutriplan/pull/6), open, merged=false, auto_merge=null, mergeable=true |
| Source branch | `deploy/staging-readiness` |
| Source commit đã qua CI | `acc40d0e1dc8b02fcd13d42c7efbfd67253a3c8e` |
| Checkout merge SHA của CI | `c181e72d159598e5d4e5f262d8aac91bc800863a`; không phải đã merge main |
| CI | [47174397366, attempt 1](https://github.com/hoanganhcq/nutriplan/actions/runs/47174397366), completed/success; frontend/backend/linux-image đều success |
| Main | `1799a6c078a41a48bd4a4155a55f994f6566ba99`, không phải revision staging |
| Branch protection hiện tại | API trả `404 Branch not protected`; repository rulesets `[]` |
| Local | Không có thay đổi tracked trước đợt hướng dẫn này; tài liệu planning cá nhân vẫn untracked |

**Revision gate đã kiểm chứng: `f89045b66a25ba95067d3ced6c4ead1f0b6c0671`,**
[run 47181643141](https://github.com/hoanganhcq/nutriplan/actions/runs/47181643141)
PASS 3/3. Commit tài liệu staging riêng: `9316caf`. Sau mỗi lần cập nhật branch,
chỉ chọn HEAD mới khi cả ba checks PASS; không deploy main cũ hoặc SHA merge tạm.
Trong UI chọn branch trên và đối chiếu full SHA trong deployment. Tắt auto-deploy;
nếu branch đã tiến lên revision khác, phải review/CI lại trước khi dùng revision đó.
Bộ hướng dẫn/env example được commit có chọn lọc vào branch PR #6 theo phê duyệt;
chưa được áp dụng lên cloud. Kết quả CI cho thay đổi mới phải đọc ở Checks của PR.

## 1. GitHub: required checks và lưu evidence

### 1.1 Bảo vệ main, chưa merge PR

1. Repository → **Settings → Branches → Add classic branch protection rule**.
2. Branch name pattern: `main`; bật **Require a pull request before merging**.
3. Bật **Require status checks to pass before merging** và **Require branches to be
   up to date before merging**. Chọn đúng ba check từ GitHub Actions: `frontend`,
   `backend`, `linux-image`; UI có thể trình bày kèm tên workflow `MVP checks`.
4. Nếu có reviewer khác, yêu cầu một approval và resolve conversations. Nếu chỉ có
   một maintainer, không đặt một approval mà không có reviewer có thể duyệt: tác giả
   không tự approve PR của mình. Giữ yêu cầu PR và cả ba checks; ghi nhận review thủ công.
5. Không bật force push/deletion. Chỉ bật áp dụng cho admin khi đã kiểm tra workflow
   hoạt động; không dùng bypass để thay thế checks. Save và mở lại rule để đối chiếu.
6. Giữ PR #6 open. Không cần merge để chuẩn bị staging từ revision đã test.

Public repository có thể dùng branch protection trên GitHub Free; không cần nâng gói
cho bước này. [Nguồn GitHub](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/managing-a-branch-protection-rule).

### 1.2 Lưu artifacts

- Mở [run cuối](https://github.com/hoanganhcq/nutriplan/actions/runs/47174397366),
  phần **Artifacts**, tải `frontend-linux-evidence`, `backend-linux-evidence`,
  `image-linux-evidence`; tải thêm run logs nếu cần. Workflow giữ artifacts 7 ngày.
- Agent đã lưu ba ZIP nguyên bản cùng manifest tại thư mục Git-ignored
  `.deployment-evidence/47174397366/` ở repo root; SHA256 khớp metadata GitHub.
  Sao lưu thư mục này vào nơi lưu evidence riêng; không commit ZIP/logs vào repo.
- `manifest.json` có run/job URLs, source/merge SHA, hashes và thời hạn artifacts.
  Trên PowerShell có thể kiểm lại bằng `Get-FileHash -Algorithm SHA256 <ZIP>`.
  Không lưu HAR, bearer/session token hoặc biến cloud thật cùng evidence chia sẻ.

[Hướng dẫn tải chính thức](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts).

**Gate G0:** đã review PR, lưu evidence và xác nhận ba checks bắt buộc. Chưa có bằng
chứng Settings đã được người vận hành áp dụng; không tự đánh dấu G0 hoàn tất.

## 2. Duyệt cấu hình và chi phí trước cloud

| Mục | Giá trị dự kiến, phải đối chiếu trong tài khoản |
|---|---|
| Project mới | `nutriplan-staging`, tách khỏi mọi project/DB đang có |
| Environment | `staging`, tạo rỗng, không clone variables/data production |
| Region | Cùng region cho MySQL/API/bootstrap; ưu tiên region gần người thử nếu có |
| Service | `mysql`, `api`, một `bootstrap` tạm thời để chạy schema |
| Public networking ban đầu | Không tạo HTTP domain hoặc TCP proxy cho cả ba |
| Volume | Chỉ MySQL, mount `/var/lib/mysql`; dung lượng/quota cần chủ dự án duyệt |
| API | Một replica, không autoscale/multi-region, AI unavailable |
| Chi phí | Kiểm tra subscription, RAM/CPU/Volume/backup; alerts không được coi là hard cap |

**Không bấm Apply/Deploy/Create dịch vụ có tính phí trước khi chủ dự án duyệt**
workspace, region, dung lượng và ngân sách. Việc có hướng dẫn không phải agent đã
được phép mua/nâng gói hoặc tạo tài nguyên. [Staged Changes](https://docs.railway.com/deployments/staged-changes).

### Cập nhật Railway cần lưu ý

Tài liệu hiện hành cho biết Config as Code `railway.toml/json` deprecated; service
mới không opt-in, legacy có hạn cutoff 2027-01-01. Đợt này dùng **Dashboard settings**,
không tự thêm SDK/IaC, không chạy config apply. File [railway.toml](../../railway.toml)
trong source đã test là tham chiếu cấu hình API, không phải bằng chứng Railway mới
sẽ áp dụng đúng. [Nguồn Railway](https://docs.railway.com/config-as-code).

Kiểm tra Effective Configuration/Deployment Details trước release: builder/path,
start command và healthcheck phải khớp bảng dưới. Nếu root TOML vẫn bị tự đọc và
override settings hoặc service mới từ chối config, **dừng**, ghi nguyên thông báo;
cần patch cấu hình riêng rồi review/CI lại. Không xóa TOML trên remote hoặc đổi
healthcheck của API sang liveness để vượt lỗi bootstrap.

## 3. MySQL trước: tạo instance và kiểm tra storage/network

Sau khi duyệt G1 (chi phí):

1. Railway → New Project → Empty Project, đặt tên dự kiến; chọn environment `staging` rỗng.
2. Thêm service từ **official Docker image `mysql:8.4`**. Trước deploy xem tag thực tế;
   không mặc định template `latest` là 8.4. Giữ nguyên entrypoint/start command MySQL.
3. Variables cho instance mới: `MYSQL_DATABASE=nutriplanstaging`,
   `MYSQL_ROOT_PASSWORD=<secret riêng được tạo/lưu tại provider>`,
   `MYSQL_ROOT_HOST=localhost`. Không đặt root rỗng. Không dùng `MYSQL_USER` để tạo
   app user vì cách init image có thể cấp quyền rộng; tạo users riêng ở bước 4.
4. Gắn Volume **trước lần khởi động đầu**, mount `/var/lib/mysql`, đúng environment.
   Không gắn volume vào API/bootstrap. Không thay/xóa volume để sửa startup lỗi.
5. Settings → Networking: ghi hostname private thực tế, ví dụ `mysql.railway.internal`.
   **Không tạo Public TCP Proxy**. MySQL/API/bootstrap phải cùng project/environment.
6. Review staged changes, chỉ deploy MySQL; đọc log đến khi server sẵn sàng.
7. Chọn service → Copy SSH Command. CLI cần đăng nhập và SSH key được đăng ký;
   trên Windows có thể cài `@railway/cli` qua npm khi người vận hành lựa chọn.
   Dùng đúng project/environment/service trong command được Dashboard cung cấp.
8. Trong SSH shell của MySQL: `mysql --user=root --password`. Nhập password qua
   prompt; không dùng `-pPASSWORD`, không gửi secret vào chat/ảnh/log.

SQL chỉ đọc trong phiên mysql:

```sql
SELECT VERSION() AS version, @@lower_case_table_names AS table_case,
       @@datadir AS datadir, @@character_set_server AS charset,
       @@collation_server AS collation, @@global.time_zone AS global_timezone;
SHOW DATABASES;
SELECT COUNT(*) AS tables_before_init
FROM information_schema.TABLES WHERE TABLE_SCHEMA = 'nutriplanstaging';
```

Gate G2: version đã test là **8.4.13**, `table_case=0`, charset utf8mb4,
datadir thuộc mount đã chọn, database mới `nutriplanstaging` có 0 bảng. Nếu patch
khác, ghi rõ và kiểm chứng compatibility; không ghi đã test đúng patch. Nếu DB đã
có bảng/dữ liệu không mong đợi, **dừng** và kiểm tra project/volume, không reset.
Private networking không khả dụng trong build; laptop không tự resolve internal DNS.

Nguồn: [MySQL Railway](https://docs.railway.com/databases/mysql),
[Volumes](https://docs.railway.com/volumes),
[Private networking](https://docs.railway.com/networking/private-networking/how-it-works),
[SSH](https://docs.railway.com/cli/ssh),
[MySQL container initialization](https://dev.mysql.com/doc/refman/8.4/en/docker-mysql-more-topics.html).

## 4. Database users: chỉ trên instance staging mới

Trong phiên mysql root sau khi G2 đúng, chạy từng statement, thay password riêng
bằng secret quản lý tại provider. Không ghi SQL đã chứa secret vào repo/history.
Nếu user đã tồn tại thì dừng review; không tự ALTER/DROP user để ghi đè quyền cũ.

```sql
CREATE USER 'nutriplan_app'@'%' IDENTIFIED BY '<APP_PASSWORD_RIENG>';
GRANT SELECT, INSERT, UPDATE, DELETE ON nutriplanstaging.* TO 'nutriplan_app'@'%';

CREATE USER 'nutriplan_migrator'@'%' IDENTIFIED BY '<MIGRATOR_PASSWORD_RIENG>';
GRANT SELECT, CREATE, ALTER, INDEX, REFERENCES ON nutriplanstaging.*
TO 'nutriplan_migrator'@'%';

SHOW GRANTS FOR 'nutriplan_app'@'%';
SHOW GRANTS FOR 'nutriplan_migrator'@'%';
```

App không có DDL, GRANT, CREATE DATABASE hoặc quyền global. Migrator không có
DROP/DELETE/GRANT và không tạo database; DB đã được MySQL image init. DDL additive
vẫn có implicit commit/lock; quyền này không thay thế review/backup. Catalog sẽ
import bằng app account trong API sau schema; không cấp root cho API.

## 5. Bootstrap schema riêng, không bật API sớm

Tạo một service `bootstrap` tạm, cùng environment, source branch/commit ở mục 0.
Giữ auto-deploy tắt, không public domain/proxy, không Volume. Settings:

| Settings | Bootstrap | API (bước kế tiếp) |
|---|---|---|
| Root / build context | Gốc repo `/` | Gốc repo `/` |
| Builder / Dockerfile | Dockerfile / `backend/Dockerfile` | Dockerfile / `backend/Dockerfile` |
| Start command | `sleep infinity` | Để trống, dùng CMD trong image |
| Healthcheck | Không cấu hình vì chỉ chạy shell quản trị | `/health/ready`, timeout 120s |
| Restart | Never | On failure, tối đa 3 lần |
| Variables DB | DSN `nutriplan_migrator` | DSN `nutriplan_app` |
| Public ingress | Không | Chưa tạo cho tới G5 |

Bootstrap giữ process thật chỉ để SSH chạy quản trị; **không phải API** và không
được báo là DB/API healthy. Kiểm Effective Configuration để root TOML không áp
`/health/ready` lên service chỉ chạy sleep; nếu không bỏ được healthcheck thì dừng
xử lý cấu hình, không dùng endpoint giả trả 200. Chi phí service tạm cần có trong G1.

Copy [env staging](./staging-backend.env.example) vào Variables, thay DATABASE_URL
bằng **migration DSN private** riêng. CORS placeholder HTTPS dùng được trong giai
đoạn chưa có FE vì service không public. Không thêm root credential vào env này.

Deploy bootstrap sau review; SSH vào đúng deployment, CWD `/app/backend`. Chạy
chỉ đọc và xác minh đích trước:

```bash
python -c 'from app.db.database import get_connection; db=get_connection(); print(db.execute("SELECT DATABASE() AS db, CURRENT_USER() AS db_user, VERSION() AS version, @@lower_case_table_names AS table_case").fetchone()); db._connection.close()'
python -m app.db.schema_admin --check
```

`--check` exit 1 vì thiếu schema là kỳ vọng của DB mới. Review output, xác nhận DB
`nutriplanstaging` và user migrator. Sau xác nhận của người vận hành mới chạy:

```bash
python -m app.db.schema_admin --apply
python -m app.db.schema_admin --apply
python -m app.db.schema_admin --check
```

Hai apply và check cuối phải exit 0; check cuối không còn pending operations. Không
chạy `dev_db init/seed/reset`, pytest, hoặc `check_ci_database.py` trên Railway:
script CI cố ý chỉ cho DB test loopback tên nutriplan. Không đổi guard để chạy staging.
Chụp metadata/exit codes, không chụp DSN/secrets. Chưa có bằng chứng remote DDL trong đợt này.

## 6. API private và catalog VietFood

1. Tạo service `api` theo bảng bước 5, cùng source SHA và region. Set Variables từ
   [example](./staging-backend.env.example) với DSN **app user**. Không giữ migrator
   hoặc root secret trong API. `ENVIRONMENT=production`, `VISION_PROVIDER=unavailable`.
2. Giữ CMD Dockerfile; Railway inject `PORT`. Không sửa start command thành localhost.
   Kiểm actual config có `/health/ready`; deploy API private khi schema đã sẵn sàng.
3. SSH API và probe bên trong container bằng stdlib, không cần cài curl:

   ```bash
   python -c 'import os,urllib.request; base="http://127.0.0.1:"+os.environ["PORT"]; print(urllib.request.urlopen(base+"/health/live",timeout=10).status); print(urllib.request.urlopen(base+"/health/ready",timeout=10).status)'
   ```

   Cả hai phải 200. Railway readiness chưa chứng minh catalog có dữ liệu.
4. Trước import, validate catalog bằng source trong image, không chạy model:

   ```bash
   python -c 'from app.services.vietfood import _catalog; _,_,foods,sources=_catalog(); print({"foods":len(foods),"sources":len(sources)}); assert len(foods)==150; assert len(sources)==11'
   ```

   Review provenance/quality hiện có, rồi người vận hành chạy **trên DB staging mới**:

   ```bash
   python -m app.db.vietfood_catalog
   ```

5. Lệnh validate KB và import bằng `vietfood_food_id`, transaction commit khi thành
   công. Duplicate chỉ lấy lại ID, không overwrite metadata; dòng `ready: 150 foods`
   là số records trong KB, **không phải số rows vừa insert**. Đối chiếu DB thực:

   ```sql
   SELECT COUNT(*) AS total, COUNT(DISTINCT vietfood_food_id) AS vietfood_ids
   FROM nutriplanstaging.FOOD_ITEM;
   SELECT COUNT(*) AS missing_source FROM nutriplanstaging.FOOD_ITEM
   WHERE vietfood_food_id IS NOT NULL AND (source_name IS NULL OR source_name = '');
   ```

   DB mới riêng cho đợt này kỳ vọng 150 unique VietFood IDs, không thiếu source_name.
   Không sửa allergen_verified/rules hoặc thêm seed giả để mở GREEN/confirm/menu.
6. Đối chiếu runtime `SHOW GRANTS` không có DDL. Dừng service bootstrap khi xong để
   tránh chạy idle có phí; không xóa DB/Volume. Giữ migration credential trong kho
   quản trị riêng, không trong API. Backup trước khi có test writes; lên lịch phù
   hợp ngân sách và thử restore vào instance mới khi được duyệt, không restore đè.

Gate G3: schema ready + catalog đúng + API private live/ready 200 bằng evidence thật.
AI unavailable có thể làm `/health.status=degraded`, nhưng DB phải ok. `GET /docs`,
`GET /redoc`, `POST /dev/seed-demo` phải 404; `/openapi.json` hiện vẫn tồn tại nên
không giả định nó đã bị chặn. [Healthcheck Railway](https://docs.railway.com/deployments/healthchecks)
chỉ gate deployment; vẫn cần monitoring sau release. [Backups](https://docs.railway.com/volumes/backups).

## 7. Gate G5: giới hạn truy cập trước khi tạo domain API/FE

**Backend gate đã PASS Linux/MySQL/image ở run 47181643141.** CORS/session/URL
khó đoán không phải allow-list người thử; identity gateway chưa triển khai.
Khi chưa có lựa chọn đã xác minh, MySQL/API vẫn private và Frontend chưa deploy.

Phương án khuyến nghị cho đợt manual-only nếu chưa có VPN/gateway sẵn:

1. FE và API proxy cùng project Vercel, bật **Vercel Authentication → All Deployments**.
2. Thêm proxy function chỉ chuyển tiếp những route API cố định; FE gọi cùng origin.
   Token gateway chỉ ở env server Vercel, không có `VITE_*`, JS bundle hoặc localStorage.
3. Backend thêm lớp staging gate, yêu cầu token gateway riêng ở header khác
   `Authorization` (giữ nguyên bearer session); từ chối token thiếu/sai. Railway
   health endpoints tối thiểu được xử lý riêng, không mở business endpoints bypass.
4. Chặn gọi thẳng Railway API khi thiếu token gateway; proxy không nhận upstream URL
   từ client, bỏ headers spoof/cookies không cần, giới hạn body/timeouts. Manual-only
   dùng body nhỏ; không coi proxy này đã đáp ứng upload 8 MiB cho giai đoạn AI sau.
5. Test browser ngoài allow-list và direct API từ bên ngoài đều bị chặn trước khi
   cho nhóm thử nghiệm vào. Cần review riêng, CI và E2E cho code proxy/gate mới.

**Gate Backend đã được implement; proxy FE đã có mã nguồn local nhưng chưa được
deploy/xác minh trên Vercel.** Xem [hướng dẫn Vercel staging](vercel-staging.md).
Trên image HEAD mới sau CI PASS, bật `STAGING_ACCESS_ENABLED=true` và secret
`STAGING_ACCESS_TOKEN` URL-safe 43–256 ký tự từ ít nhất 32 random bytes. Gửi token
chỉ từ gateway/admin client qua `X-NutriPlan-Staging-Token`; bearer session vẫn
riêng. Thiếu/sai/duplicate token trả 403, trước CORS/body parsing. Chỉ GET chính xác
`/health/live` và `/health/ready` được miễn; readiness vẫn phản ánh DB/schema thật.
Không coi gate shared-secret là định danh tester hoặc giải pháp rate limit/session.
Nếu có VPN/IP cố định hoặc gateway identity đã vận hành, có thể chọn
phương án đó thay thế nhưng phải kiểm tra origin bypass, CORS/preflight, session
bearer và trusted proxy trước. WAF chống bot không mặc nhiên là tester allow-list.

Vercel docs hiện cho Authentication/All Deployments trên các plans; Password
Protection không có trên Hobby, external access có giới hạn Hobby. Kiểm tài khoản
thực và quyền tester, không tự nâng gói hoặc dùng bypass links công khai.
[Protection](https://vercel.com/docs/deployment-protection),
[Authentication/access requests](https://vercel.com/docs/deployment-protection/methods-to-protect-deployments/vercel-authentication).

## 8. Frontend chỉ sau G3 + G5

1. Sau phê duyệt tạo project/deploy: Vercel project staging riêng, Git repo NutriPlan,
   Root `frontend`, Vite, Node 22, install `npm ci`, build `npm run build`, output `dist`.
2. Bảo vệ **All Deployments**, thử tab ẩn danh và mọi generated/branch URL; không chỉ
   bảo vệ Preview rồi để production domain staging mở. Không promote sang public.
3. Chọn đúng source SHA đã review/CI. Có thể dùng Create Deployment với git SHA
   trong Dashboard; đối chiếu deployment source và environment variables.
   [Nguồn Vercel](https://vercel.com/changelog/manually-create-deployments-by-commit-or-branch-in-the-dashboard).
4. Dùng proxy cùng origin theo [hướng dẫn hiện tại](vercel-staging.md), cập nhật
   revision/CI. Bỏ `VITE_API_URL` cũ hoặc đặt `/api`; cấu hình upstream và gateway
   token chỉ ở server environment Vercel. Không đưa secrets vào biến VITE.
5. Backend ban đầu có CORS placeholder fail-closed. Sau khi biết URL FE thật, thay
   JSON array bằng đúng origin đang được nhóm dùng, không slash cuối/wildcard.
   Redeploy BE theo review; đổi VITE_API_URL thì rebuild FE. CORS không thay G5.
6. Chạy [checklist trình duyệt](./staging-e2e-checklist.md), ghi deployment IDs,
   source SHA, origins, thời gian/owner và từng kết quả thực tế. Chưa chạy checklist
   trên cloud thì ghi NOT_RUN/BLOCKED, không dùng CI smoke thay cloud acceptance.

## 9. Các checkpoint cần người vận hành phản hồi

| Gate | Trạng thái ở thời điểm chuẩn bị | Bằng chứng cần có |
|---|---|---|
| G0 GitHub | CI PASS; settings chưa được áp dụng | Required checks screenshot/metadata; evidence backup |
| G1 Cloud approval | Chưa duyệt cấu hình tài khoản/region/budget thực | Workspace/region/limits/budget được chủ dự án duyệt |
| G2 MySQL | NOT_RUN | Version, Volume/datadir, private host, DB mới và grants |
| G3 Bootstrap/API/catalog | NOT_RUN | DDL/check exit codes, row counts, private HTTP probes, deployment SHA |
| G4 Railway config | Cần kiểm tra platform thực | Effective settings không bị TOML cũ override; giữ migration riêng |
| G5 Restricted access | Backend gate có sẵn; proxy có mã nguồn local, chưa deploy/xác minh Vercel | Chưa mở browser access; cần All Deployments protection và kiểm tra thực tế |
| G6 FE/E2E | NOT_RUN, phụ thuộc G3/G5 | Vercel protection, browser/API/DB thật và persistent data sau restart |

Không cần gửi password/token/DSN thật. Mỗi lần phản hồi chỉ cần metadata không nhạy
cảm của gate vừa làm; nếu fail dừng tại gate đó, không làm các bước cloud phụ thuộc.
