# Account: CI image gate và nâng cấp MySQL staging

## Nguyên nhân và phạm vi sửa

Job `linux-image`, bước `Verify image schema, package data and repository-relative KB`,
trước đây thực thi:

```python
assert len(_catalog()[2]) == 150
assert len(schema_statements()) == 19
```

Schema trước Account có 19 bảng. Schema mới có 20 bảng: assertion thứ hai sai.
`check_ci_database.py` lấy danh sách mong đợi từ `schema.sql`, không hardcode 19;
vì thế nó in đủ 20 bảng, kể cả ACCOUNT, rồi câu lệnh kế tiếp mới thất bại.
Readiness đạt không thay thế được gate package/KB. Railway dừng do Wait for CI là
đúng; không tắt gate này.

Workflow nay chạy [check_ci_image_assets.py](../../backend/scripts/check_ci_image_assets.py):

- Đọc, parse schema và yêu cầu có ACCOUNT, không chốt số lượng bảng bằng hằng số.
- So sánh `schema.sql`, `rules.seed.json` đã cài trong distribution với dữ liệu
  runtime; phát hiện thiếu package data hoặc wheel/schema bị cũ.
- Giữ nguyên điều kiện 150 món và validation schema JSON, source references,
  mapping/ID của KB thông qua `_catalog()`. Không gọi model hay tải checkpoint.
- Giữ nguyên MySQL 8.4, uppercase case-sensitive, non-root UID, pip check,
  staging gate và readiness khi DB dừng.

Backend CI còn diễn tập nâng cấp trên database CI **rỗng, dùng một lần** bằng
[check_account_upgrade.py](../../backend/scripts/check_account_upgrade.py).
Script tạo hình dạng schema trước Account (các bảng hiện tại trừ ACCOUNT và
SESSION.expires_at), thêm dữ liệu mẫu session/family/member/meal, rồi chạy
apply hai lần và check. So sánh các hàng trước/sau và kiểm tra FK/unique indexes.
Đây là diễn tập delta Account, không phải bản sao đầy đủ mọi schema lịch sử.
**Không chạy script diễn tập này trên Railway hay database local đang dùng.**

## Migration đã có — không cần tạo lại database

Entry point có sẵn: [schema_admin.py](../../backend/app/db/schema_admin.py),
[migrate_e2e.py](../../backend/app/db/migrate_e2e.py) và
[schema.sql](../../backend/app/db/schema.sql). Không cần migration SQL thứ hai
trùng lặp. Không có DML backfill, seed, reset, DROP hay TRUNCATE trong apply.

Với staging ở release 19 bảng trước Account, kế hoạch chỉ gồm:

```text
CREATE TABLE ACCOUNT
ALTER TABLE SESSION ADD COLUMN expires_at
```

Chi tiết thay đổi:

| Đối tượng | DDL / ràng buộc | Tác động dữ liệu cũ |
| --- | --- | --- |
| ACCOUNT | Các cột account_id, household_id, username, password_hash, display_name, email, phone_number, role, is_active, failed_login_count, locked_until, last_login_at, policy_version_accepted, terms_accepted_at, created_at, updated_at | Bảng mới rỗng, không tự tạo account hay mật khẩu |
| ACCOUNT indexes | PK account_id; UNIQUE username, household_id, email, phone_number | Email/SĐT có thể NULL; uniqueness cho giá trị không NULL |
| ACCOUNT FK | household_id → HOUSEHOLD.household_id, ON DELETE CASCADE | Chỉ ràng buộc bảng mới; migration không xóa household |
| ACCOUNT CHECK | role IN ('owner', 'member') | Không đổi nghiệp vụ phân quyền |
| SESSION.expires_at | DATETIME NULL | Hàng/session cũ nhận NULL, không cập nhật token_hash |
| ACCOUNT.phone_number (nếu ACCOUNT đã tồn tại ở phiên bản trung gian) | ADD COLUMN VARCHAR(20) NULL UNIQUE nếu thiếu | Không ghi đè account hay hash hiện có |

Không thêm account_id vào HOUSEHOLD/SESSION; luồng hiện tại dùng ACCOUNT.household_id
và HOUSEHOLD.session_id. Không cần sửa type hoặc khóa ngoại của các bảng cũ cho
delta này. Migration chung có thể báo các cột/index khác nếu staging cũ hơn baseline;
phải review toàn bộ plan trước apply.

`CREATE TABLE IF NOT EXISTS` không sửa một ACCOUNT bị tạo thủ công sai cấu trúc.
Nếu ACCOUNT đã tồn tại, kiểm tra `SHOW CREATE TABLE ACCOUNT` trước: đủ cột trên,
unique indexes (đặc biệt phone_number) và FK. Nếu thiếu constraint/index ở một cột
đã có hoặc thiếu cột Account khác, **dừng và chuẩn bị migration riêng sau khi kiểm
tra dữ liệu**. Không tự sửa/chuẩn hóa email/SĐT trùng, không tắt foreign_key_checks.

## Thao tác thủ công trên Railway (chủ dự án thực hiện)

1. Tạo và tải bản backup MySQL nhất quán **trước khi sửa schema**; xác nhận có thể
   đọc/khôi phục trên database tạm riêng. Ghi lại revision backend và DB đích.
   Chọn thời gian ít ghi dữ liệu vì DDL có thể lấy metadata lock.
2. Dùng checkout/image của **revision mới có Account** làm
   môi trường bảo trì, với `DATABASE_URL` đúng staging do người vận hành cấu hình
   riêng. Trong container, thư mục làm việc là `/app/backend`. Không chạy lệnh trên
   một image cũ chưa có Account: nó sẽ không biết migration mới.
   Không đưa URL/mật khẩu vào Git hoặc log; nếu dùng kết nối ngoài Railway, dùng
   public TCP endpoint và cấu hình TLS phù hợp, không hostname private nội bộ.
3. Xác minh DB đích bằng các truy vấn read-only:

   ```sql
   SELECT DATABASE(), VERSION(), @@lower_case_table_names;
   SHOW TABLES;
   SHOW CREATE TABLE SESSION;
   SHOW CREATE TABLE HOUSEHOLD;
   -- Chỉ khi ACCOUNT đã tồn tại:
   SHOW CREATE TABLE ACCOUNT;
   ```

4. Chạy từ môi trường bảo trì đã cấu hình (trên Windows dùng Python venv tương ứng):

   ```sh
   python -m app.db.schema_admin --check
   ```

   Exit code **1** cùng danh sách pending là bình thường **trước** migration.
   Review kế hoạch, so với hai thao tác ở trên. `--check` không ghi dữ liệu.
5. Khi backup và plan đã được chủ dự án xác nhận, áp dụng thủ công:

   ```sh
   python -m app.db.schema_admin --apply
   python -m app.db.schema_admin --check
   ```

   Sau apply, check phải không in pending và exit **0**. Apply giữ advisory lock
   `nutriplan_schema_admin`. MySQL DDL có implicit commit: không thể dựa vào
   transaction rollback nếu dừng giữa chừng. Nếu lỗi, giữ backup, kiểm tra metadata
   rồi chạy lại các thao tác còn thiếu; không reset DB hay xóa bảng để thử lại.
6. Xác minh `SHOW CREATE TABLE ACCOUNT`, `SHOW INDEX FROM ACCOUNT`,
   `SHOW COLUMNS FROM SESSION LIKE 'expires_at'`; so sánh số hàng/dữ liệu các bảng
   cũ với snapshot trước bảo trì. Readiness chưa kiểm tra toàn bộ Account contract,
   vì vậy không chỉ dựa vào HTTP 200.
7. Cho phép backend revision mới deploy/redeploy sau khi CI đạt (giữ **Wait for CI**).
   Nếu Railway đã đánh dấu deployment cũ là skipped, người vận hành cần chọn lại
   revision đã có CI xanh; không giả định sửa source local làm lần chạy cũ xanh.
8. Qua Vercel, thử đăng ký email/SĐT bằng tài khoản kiểm thử, đăng nhập lại, email/SĐT
   trùng, sai mật khẩu và thao tác gia đình/nhật ký/menu. Giữ staging access token ở
   server proxy, không đưa vào frontend. Không dùng pytest với credentials Railway.

Các hộ gia đình ẩn danh cũ không bị xóa. Frontend lưu bản backup phiên cũ rồi yêu
cầu đăng nhập; đăng ký account hiện tại tạo **hộ gia đình mới**, không tự liên kết
với hộ cũ. Nếu cần gắn account vào hộ cũ, đó là workflow dữ liệu riêng phải review;
không backfill tùy tiện trong migration schema này.

Rollback schema không yêu cầu xóa ACCOUNT hoặc expires_at. Không có down migration
phá dữ liệu. Backend trước Account bỏ qua expiry và trạng thái account, nên sau khi
đã cấp token Account không rollback về bản đó như một bản auth an toàn; dùng revision
Account-aware đã kiểm thử hoặc chặn luồng auth trong lúc xử lý sự cố.

## Rà soát rollout (2026-12-08)

**READY TO PREPARE / chưa xác nhận READY TO DEPLOY trên cloud.** Diff hiện tại chỉ
sửa gate CI, scripts/tests liên quan và tài liệu/template; không sửa migration hoặc
nghiệp vụ. Backend cũ tại baseline trước Account dùng INSERT SESSION với danh sách
cột rõ ràng và SELECT trả thêm một cột nullable không làm hỏng luồng cũ. Đây là
expand migration tương thích khi backend cũ tiếp tục phục vụ **trước khi sử dụng
Account mới**, không phải bảo đảm có thể rollback auth về bản cũ sau rollout.

DDL hiện có hợp lệ cho MySQL 8.4: InnoDB, cùng kiểu INT có dấu cho FK household_id,
utf8mb4_unicode_ci, UNIQUE cho contact nullable và CHECK role được MySQL 8.4 hỗ trợ.
Không thay collation/type của bảng cũ. DDL có implicit commit/metadata lock, không
gọi nó là transaction có thể rollback toàn bộ. Chưa truy cập staging để xác minh
schema, grants, phiên bản server hoặc chứng chỉ thực tế.

Ảnh thiết kế ACCOUNT do chủ dự án cung cấp khớp schema, **ngoại trừ schema/code mới
còn có phone_number VARCHAR(20) NULL UNIQUE**. Giữ cột này cho đăng ký/login SĐT;
không copy riêng DDL trong ảnh và bỏ qua cột phone_number hay SESSION.expires_at.

Các điều kiện còn thiếu: CI Linux/MySQL 8.4 cho đúng SHA mới; backup/restore rehearsal;
TCP endpoint/database staging được chủ dự án đối chiếu; CA/hostname TLS; migration
và E2E cloud thực tế. Docker Desktop Linux daemon local hiện không khả dụng.

## PowerShell: migration local → Railway TCP Proxy

**Các lệnh dưới đây chỉ là hướng dẫn cho người vận hành, chưa được agent chạy.**
Mở PowerShell riêng, không bật Start-Transcript, không in Get-ChildItem Env:, không
chia sẻ ảnh Variables/DSN. Không đổi DATABASE_URL của service API thành public URL;
public URL chỉ dùng cho CLI local. Không dùng `railway run` như thể nó chạy từ mạng
private Railway; môi trường local cần hostname/port TCP Proxy public.

### 1. Chuẩn bị biến môi trường trong terminal riêng

Lấy public proxy host/port và tên database **từ MySQL service đúng project/environment**,
không lấy HTTP domain FastAPI hay mặc định port 3306 public. Không đoán tên DB từ
template. Có thể dùng MYSQL_PUBLIC_URL làm mẫu định dạng, nhưng credential nên là
user migration được cấp quyền tạm, không phải user runtime API.

```powershell
Set-Location 'C:\Users\Admin\Desktop\nutriplan\backend'
$NutriPython = 'C:\Users\Admin\Desktop\nutriplan\backend\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $NutriPython)) { throw 'Python venv not found' }

$env:NUTRIPLAN_EXPECTED_DB = Read-Host 'Ten database staging dung tren Railway'
$env:NUTRIPLAN_EXPECTED_TCP_HOST = Read-Host 'TCP Proxy public hostname (khong kem port)'
$env:NUTRIPLAN_EXPECTED_TCP_PORT = Read-Host 'TCP Proxy public port'

# Dán URL mysql://... đã dùng username/password URL-encoded; input không hiển thị.
# Chỉ chấp nhận URL database, không thêm sslmode/sslaccept vào query string.
$nutriSecureUrl = Read-Host 'Migration DATABASE_URL qua TCP Proxy (input hidden)' -AsSecureString
$nutriUrlPtr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($nutriSecureUrl)
try {
    $env:DATABASE_URL = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($nutriUrlPtr)
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($nutriUrlPtr)
    $nutriSecureUrl.Dispose()
}
$env:ENVIRONMENT = 'production'
$env:VISION_PROVIDER = 'unavailable'
$env:DATABASE_CONNECT_TIMEOUT_SECONDS = '10'
$env:PYTHONDONTWRITEBYTECODE = '1'
$nutriFrontendOrigin = Read-Host 'Origin HTTPS chinh xac cua Vercel (khong slash cuoi)'
$env:CORS_ORIGINS = ConvertTo-Json -InputObject @($nutriFrontendOrigin) -Compress
$env:DATABASE_SSL_CA = Read-Host 'Duong dan PEM CA tin cay tren may local'
if (-not (Test-Path -LiteralPath $env:DATABASE_SSL_CA -PathType Leaf)) {
    throw 'STOP: trusted MySQL CA file required for this public-TCP procedure'
}
```

Không sửa .env hay commit biến thật. `schema_admin` chỉ chạy CLI, không mở HTTP
server; giữ nguyên cấu hình staging gate trên Railway/Vercel. Các cặp biến gate
có sẵn trong terminal/.env local phải hợp lệ nếu Settings đọc chúng. Nếu config
validation lỗi, dừng và kiểm tra local config riêng, không tắt gate trên service.

### 2. TLS: điều kiện phải xác minh

[Railway TCP Proxy](https://docs.railway.com/networking/tcp-proxy) chuyển tiếp raw
TCP, không phải bảo đảm CA/hostname của MySQL. `DATABASE_SSL_CA` trong code bật cả
ssl_verify_cert và ssl_verify_identity. CA phải tin cậy và certificate phải khớp
**public proxy hostname đang dùng**. Không giả định chứng chỉ HTTPS Railway là CA
của MySQL. Không commit CA bundle hoặc khóa riêng; không cần private key server.

Nếu server dùng chứng chỉ tự ký không khớp hostname, quy trình strict này sẽ dừng.
Không thêm `?sslmode=...` vào DSN (code hiện không hỗ trợ), không tắt verification
để chạy tiếp. Chủ dự án cần xác lập CA/certificate phù hợp hoặc một đường quản trị
bảo mật đã được duyệt và điều chỉnh runbook trước khi dùng. Không có CA chưa đủ
cơ sở để nói TLS đang tắt: Connector/Python mặc định có thể mã hóa nhưng fallback
plaintext, và mã hóa không đồng nghĩa xác thực danh tính server.
[Connector/Python options](https://dev.mysql.com/doc/connector-python/en/connector-python-connectargs.html),
[MySQL 8.4 TLS/identity](https://dev.mysql.com/doc/refman/8.4/en/connection-options.html).

### 3. Preflight read-only: đúng đích, MySQL 8.4 và TLS

```powershell
$NutriPreflight = @'
import json, os, sys
from urllib.parse import urlsplit, unquote
try:
    from app.core.config import settings
    from app.db.database import get_connection
    u = urlsplit(settings.database_url)
    expected = os.environ['NUTRIPLAN_EXPECTED_DB']
    if (u.hostname != os.environ['NUTRIPLAN_EXPECTED_TCP_HOST']
        or (u.port or 3306) != int(os.environ['NUTRIPLAN_EXPECTED_TCP_PORT'])
        or unquote(u.path.lstrip('/')) != expected):
        raise RuntimeError('TARGET_MISMATCH')
    if not settings.database_ssl_ca:
        raise RuntimeError('CA_REQUIRED')
    with get_connection() as db:
        meta = db.execute('SELECT DATABASE() AS db, VERSION() AS version, '
            '@@server_uuid AS server_uuid, @@lower_case_table_names AS table_case').fetchone()
        tls = db.execute("SHOW SESSION STATUS LIKE 'Ssl_cipher'").fetchone()
        if meta['db'] != expected or not meta['version'].startswith('8.4.'):
            raise RuntimeError('DATABASE_OR_VERSION_MISMATCH')
        if meta['table_case'] != 0:
            raise RuntimeError('EXPECTED_LINUX_UPPERCASE_TABLES')
        if not tls or not tls['Value']:
            raise RuntimeError('TLS_NOT_NEGOTIATED')
        meta['tls_cipher'] = tls['Value']
        engines = db.execute('SELECT DISTINCT ENGINE AS engine '
            'FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() '
            "AND TABLE_TYPE='BASE TABLE'").fetchall()
        if not engines or any(row['engine'] != 'InnoDB' for row in engines):
            raise RuntimeError('REVIEW_BACKUP_FOR_NON_INNODB_OR_EMPTY_DATABASE')
        print(json.dumps(meta))
except Exception:
    # Không echo exception/URL/credential. Kiểm tra host/port/grants/CA riêng nếu lỗi.
    print('STOP: preflight failed; review target/config/MySQL version/TLS privately.')
    sys.exit(2)
'@
& $NutriPython -c $NutriPreflight 2>$null
if ($LASTEXITCODE -ne 0) { throw 'STOP: staging preflight failed' }
```

Đối chiếu tên database, project/environment và server_uuid với metadata/backup
đáng tin cậy của staging. Tên DB trùng không chứng minh duy nhất đúng server.
Output trên chỉ có metadata, không có user/password/DSN hay token.

### 4. Backup và lưu baseline (trước mọi DDL)

Quyền migrator cần SELECT metadata/GET_LOCK, CREATE/ALTER/INDEX và REFERENCES trên
schema đích; không dùng user API có quyền DDL. Backup user còn cần SELECT/SHOW VIEW/
TRIGGER, và quyền cho routines/events nếu có. Không chạy SHOW GRANTS ra log chia sẻ.
Không chạy DDL song song lúc dump; dùng cửa sổ bảo trì ít/không có ghi dữ liệu.

```powershell
$NutriDump = (Get-Command mysqldump.exe -ErrorAction Stop).Source
$NutriMysql = (Get-Command mysql.exe -ErrorAction Stop).Source
# Máy hiện có client 9.4. Ưu tiên client 8.4 được duyệt, hoặc bắt buộc thử restore
# dump tạo bằng client 9.4 trên MySQL 8.4 tạm trước khi tin cậy backup.
$nutriUri = [Uri]$env:DATABASE_URL
$nutriUser = [Uri]::UnescapeDataString(($nutriUri.UserInfo -split ':', 2)[0])
$nutriSqlArgs = @('--no-defaults', '--no-login-paths', '--protocol=TCP',
    "--host=$env:NUTRIPLAN_EXPECTED_TCP_HOST", "--port=$env:NUTRIPLAN_EXPECTED_TCP_PORT",
    "--user=$nutriUser", '--password', '--ssl-mode=VERIFY_IDENTITY',
    "--ssl-ca=$env:DATABASE_SSL_CA")
$nutriBackupDir = Join-Path $env:USERPROFILE 'NutriPlan-staging-backups'
New-Item -ItemType Directory -Path $nutriBackupDir -Force | Out-Null
$nutriStamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$nutriBackupFile = Join-Path $nutriBackupDir "before-account-$nutriStamp.sql"
if (Test-Path -LiteralPath $nutriBackupFile) { throw 'Backup file already exists' }
& $NutriDump @nutriSqlArgs --single-transaction --quick --no-tablespaces `
    --set-gtid-purged=OFF --skip-add-drop-table --routines --events --triggers `
    "--result-file=$nutriBackupFile" $env:NUTRIPLAN_EXPECTED_DB
if ($LASTEXITCODE -ne 0) { throw 'Backup failed: file may be incomplete; do not migrate' }
if ((Get-Item -LiteralPath $nutriBackupFile).Length -eq 0) { throw 'Empty backup' }
Get-FileHash -LiteralPath $nutriBackupFile -Algorithm SHA256
```

`--password` hỏi kín trong client, không truyền password trong arguments. Không
redirect stderr của client tương tác để người vận hành nhìn được prompt; lỗi client
có thể chứa hostname/username, chỉ xem riêng, không transcript/chia sẻ log. Dùng
`--result-file` để tránh encoding UTF-16 do PowerShell redirection. Backup chứa dữ
liệu nhạy cảm: giữ ngoài repo, hạn chế quyền truy cập, bảo vệ bản lưu; không mở nội
dung ra chat/log. Hash/kích thước không thay cho thử restore. Khôi phục thử chỉ vào
MySQL 8.4 **tạm riêng**, không vào staging đang tồn tại; không tự động tạo service
Railway mới. Nếu không đủ quyền dump routines/events, xử lý quyền với chủ dự án,
không bỏ qua lỗi và gọi đó là backup đầy đủ.
[mysqldump 8.4](https://dev.mysql.com/doc/refman/8.4/en/mysqldump.html).

Lưu số hàng trước/sau bằng truy vấn read-only dưới đây. Không dùng TABLE_ROWS của
information_schema làm số hàng chính xác. Có thể mở client tương tác:

```powershell
& $NutriMysql @nutriSqlArgs "--database=$env:NUTRIPLAN_EXPECTED_DB"
```

```sql
SELECT 'SESSION' AS table_name, COUNT(*) AS row_count FROM SESSION
UNION ALL SELECT 'HOUSEHOLD', COUNT(*) FROM HOUSEHOLD
UNION ALL SELECT 'MEMBER', COUNT(*) FROM MEMBER
UNION ALL SELECT 'FOOD_ITEM', COUNT(*) FROM FOOD_ITEM
UNION ALL SELECT 'MEAL', COUNT(*) FROM MEAL
UNION ALL SELECT 'MEAL_ITEM', COUNT(*) FROM MEAL_ITEM
UNION ALL SELECT 'MEAL_REVISION_HISTORY', COUNT(*) FROM MEAL_REVISION_HISTORY
UNION ALL SELECT 'ASSESSMENT', COUNT(*) FROM ASSESSMENT
UNION ALL SELECT 'MENU_PLAN', COUNT(*) FROM MENU_PLAN
UNION ALL SELECT 'MENU_ITEM', COUNT(*) FROM MENU_ITEM
UNION ALL SELECT 'MENU_PLAN_REVISION_HISTORY', COUNT(*) FROM MENU_PLAN_REVISION_HISTORY
UNION ALL SELECT 'CONSENT', COUNT(*) FROM CONSENT
UNION ALL SELECT 'CONSENT_HISTORY', COUNT(*) FROM CONSENT_HISTORY
UNION ALL SELECT 'MEAL_MEMBER', COUNT(*) FROM MEAL_MEMBER
UNION ALL SELECT 'NUTRITION_RULE', COUNT(*) FROM NUTRITION_RULE
UNION ALL SELECT 'RULE_SOURCE', COUNT(*) FROM RULE_SOURCE
UNION ALL SELECT 'HEALTH_RULE', COUNT(*) FROM HEALTH_RULE
UNION ALL SELECT 'USAGE_EVENT', COUNT(*) FROM USAGE_EVENT
UNION ALL SELECT 'DEMO_DATASET', COUNT(*) FROM DEMO_DATASET;
```

Nếu bảng baseline đã thiếu, dừng review plan; không seed/reset để bù. Giữ baseline
và IDs QA đã biết để kiểm tra nội dung qua UI riêng sau migration; số hàng bằng nhau
chưa chứng minh toàn bộ giá trị giống nhau. Nếu có ghi đồng thời, phân biệt thay
đổi hợp lệ với mất dữ liệu trước khi kết luận. Thoát client bằng `exit`.

### 5. Check → review → apply → check

Chỉ tiếp tục sau backup/restore và preflight đạt, đúng staging và đã review diff.

```powershell
& $NutriPython -m app.db.schema_admin --check 2>$null
$nutriPlanExit = $LASTEXITCODE
if ($nutriPlanExit -notin @(0, 1)) { throw 'Schema check failed' }
```

`--check` exit 1 cũng có thể là lỗi Python/DB, không chỉ pending. Chỉ coi là plan
hợp lệ nếu stdout đúng các thao tác dự kiến; lỗi stderr đã ẩn để không lộ thông tin
kết nối. Với staging trước Account mong đợi hai thao tác đã nêu; stdout rỗng + exit 1
là lỗi, **không** phải sẵn sàng apply. Nếu Account đã có, kiểm tra cấu trúc trước.

**Dừng ở đây để người vận hành xác nhận backup và từng thao tác.** Khối tiếp theo
không tự được gọi khi chạy preflight/check:

```powershell
& $NutriPython -c $NutriPreflight 2>$null
if ($LASTEXITCODE -ne 0) { throw 'STOP: staging preflight failed' }
& $NutriPython -m app.db.schema_admin --apply 2>$null
if ($LASTEXITCODE -ne 0) { throw 'Migration failed; inspect state before retry; do not reset' }
& $NutriPython -m app.db.schema_admin --check 2>$null
if ($LASTEXITCODE -ne 0) { throw 'Schema still pending or check failed' }
```

Không chạy `check_account_upgrade.py`, `test_isolated_mysql.py`, pytest, dev_db,
seed/reset hoặc CI database gate với credential Railway.

### 6. SQL xác minh sau migration (trước khi phát hành Account)

```sql
SELECT DATABASE(), VERSION(), @@server_uuid, @@lower_case_table_names;
SHOW SESSION STATUS LIKE 'Ssl_cipher';
SHOW CREATE TABLE ACCOUNT;
SHOW INDEX FROM ACCOUNT;
SHOW COLUMNS FROM SESSION LIKE 'expires_at';
SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'ACCOUNT'
ORDER BY ORDINAL_POSITION;
SELECT k.COLUMN_NAME, k.REFERENCED_TABLE_NAME, k.REFERENCED_COLUMN_NAME,
       r.UPDATE_RULE, r.DELETE_RULE
FROM information_schema.KEY_COLUMN_USAGE k
JOIN information_schema.REFERENTIAL_CONSTRAINTS r
 ON r.CONSTRAINT_SCHEMA=k.CONSTRAINT_SCHEMA
 AND r.TABLE_NAME=k.TABLE_NAME AND r.CONSTRAINT_NAME=k.CONSTRAINT_NAME
WHERE k.TABLE_SCHEMA=DATABASE() AND k.TABLE_NAME='ACCOUNT';
SELECT c.CHECK_CLAUSE, t.ENFORCED
FROM information_schema.CHECK_CONSTRAINTS c
JOIN information_schema.TABLE_CONSTRAINTS t
 ON t.CONSTRAINT_SCHEMA=c.CONSTRAINT_SCHEMA AND t.CONSTRAINT_NAME=c.CONSTRAINT_NAME
WHERE t.TABLE_SCHEMA=DATABASE() AND t.TABLE_NAME='ACCOUNT';
SELECT COUNT(*) AS account_rows FROM ACCOUNT;
SELECT COUNT(*) AS orphan_accounts FROM ACCOUNT a
LEFT JOIN HOUSEHOLD h ON h.household_id=a.household_id WHERE h.household_id IS NULL;
SELECT COUNT(*) AS sessions_with_expiry FROM SESSION WHERE expires_at IS NOT NULL;
```

ACCOUNT ban đầu rỗng, orphan_accounts=0, sessions_with_expiry=0 trước khi backend
mới cấp phiên Account; `expires_at` nullable DATETIME, không đổi token_hash cũ.
FK household → HOUSEHOLD có DELETE_RULE CASCADE, PK account_id, unique từng cột
username/household_id/email/phone_number, CHECK role có ENFORCED=YES. Chạy lại SQL
baseline 19 bảng và kiểm tra dữ liệu/IDs cũ trong cửa sổ không ghi. Không SELECT *
từ ACCOUNT/SESSION ra log vì có password_hash/token_hash.

Sau thao tác, đóng PowerShell riêng để giải phóng môi trường; có thể xóa biến trong
phiên hiện tại trước khi đóng (không xóa file backup hoặc .env):

```powershell
Remove-Item Env:DATABASE_URL, Env:DATABASE_SSL_CA -ErrorAction SilentlyContinue
$nutriUri = $null
$nutriUser = $null
$nutriSqlArgs = $null
```

## Biến môi trường và proxy Account

| Nơi | Biến | Yêu cầu |
| --- | --- | --- |
| CLI migration local | DATABASE_URL | DSN MySQL TCP public, đúng DB, user migrator; chỉ trong process environment |
| CLI migration local | DATABASE_SSL_CA | Đường dẫn CA local; certificate phải khớp public hostname |
| CLI migration local | ENVIRONMENT, VISION_PROVIDER, CORS_ORIGINS | production, unavailable, JSON array origin HTTPS hợp lệ; không khởi chạy API |
| CLI migration local | DATABASE_CONNECT_TIMEOUT_SECONDS | 10 trong ví dụ; hợp lệ 1–30 |
| CLI preflight, không phải app setting | NUTRIPLAN_EXPECTED_DB / NUTRIPLAN_EXPECTED_TCP_HOST / NUTRIPLAN_EXPECTED_TCP_PORT | Lấy từ dashboard đúng environment |
| Railway API | DATABASE_URL | Giữ DSN private tới MySQL hiện tại và user runtime không DDL |
| Railway API | DATABASE_SSL_CA | Chỉ nếu có CA được mount đúng đường dẫn trong container, khớp hostname private; không copy đường dẫn C: từ local lên đây |
| Railway API | AUTH_TOKEN_TTL_SECONDS | Mặc định 86400 (1 ngày), >=60 |
| Railway API | AUTH_MAX_FAILURES / AUTH_LOCK_SECONDS | Mặc định 5 / 900 giây, >=1 |
| Railway API | AUTH_POLICY_VERSION | 0.1 khớp RegisterPage hiện tại; đổi riêng backend sẽ từ chối đăng ký 422 |
| Railway API | ENVIRONMENT / CORS_ORIGINS / VISION_PROVIDER / PORT | production / origin FE hiện hành / unavailable theo staging đang dùng / Railway inject PORT |
| Railway API | STAGING_ACCESS_ENABLED / STAGING_ACCESS_TOKEN | Giữ true / secret hiện hành; không xoay secret trong đợt sửa CI này |
| Vercel Function | BACKEND_API_ORIGIN | HTTPS origin API hiện tại, không path /api ở cuối |
| Vercel Function | STAGING_ACCESS_TOKEN | Khớp Railway; server-only, không VITE_ |
| Browser | VITE_API_URL | /api nếu đang khai báo; code hiện gọi same-origin /api |

Bốn AUTH_* đã có default nên không bắt buộc tạo mới chỉ để service khởi động;
template staging bổ sung chúng để vận hành rõ ràng. Không cần JWT secret, SMTP,
SMS/OTP provider hay service mới cho tính năng hiện tại. Không có email verification,
OTP hoặc quên mật khẩu được triển khai chỉ bằng việc thêm Account.

[api-proxy.js](../../frontend/server/api-proxy.js) đã allow POST /auth/login và
/auth/register; [vercel.json](../../frontend/vercel.json) rewrite /api/* tới Function.
Không cần đổi routing/proxy env/Dockerfile/railway.toml để thêm Account. Kết luận này
dựa trên source, chưa kiểm chứng Effective Configuration của Vercel/Railway.
Proxy JSON chuyển tiếp status 201/200/409/401/429 và details.retryAfter; chưa chuyển
header Retry-After. Không yêu cầu browser biết gateway secret.

## Commit / CI / triển khai theo thứ tự

1. Người vận hành review toàn bộ `git diff` **và ba file untracked**, kiểm tra không
   stage backup/.env/DSN, rồi commit vào một nhánh fix và push nhánh đó/tạo PR tới
   main. Xác minh Railway đang theo main, không auto-deploy nhánh fix.
2. Đợi cả frontend/backend/linux-image xanh cho đúng SHA PR. Nếu main có thay đổi
   mới, cập nhật nhánh và kiểm tra lại; không coi run xanh của revision cũ là đủ.
3. Trước khi merge/push main có thể tự deploy: backup + preflight + migration
   staging **thủ công** theo trên, khi backend cũ vẫn chạy. Verify schema và dữ liệu.
4. Merge PR vào main; main CI phải đạt, **giữ Wait for CI**. Railway build/deploy
   đúng SHA mới, health /health/ready đạt. Không tắt Wait for CI để vượt deployment
   skipped; kiểm tra Deployment Source/commit và trạng thái run mới.
5. Không cần đổi Vercel proxy env nếu origin/gateway không đổi. Xác minh FE revision
   có /dang-ky và proxy Account; lưu riêng SHA FE/BE nếu khác nhau.
6. Chạy [checklist E2E Account](./staging-e2e-checklist.md#f-nghiệm-thu-account-sau-migration--backend-deployment-mới).
   Chỉ GO khi các mục đã có evidence; ghi NOT_RUN/BLOCKED trung thực cho expiry
   chưa chờ đủ, dữ liệu legacy chưa có workflow liên kết, hoặc cloud chưa triển khai.

Nếu chọn commit/push **trực tiếp main**, phải hoàn tất migration trước push có thể
kích hoạt auto-deploy, không dựa vào thời gian CI để tranh thủ migration. Thay đổi
Variables Railway cũng có thể kích hoạt deployment: review staged changes và
thời điểm apply, không xoay secrets hoặc đổi env không cần thiết trong đợt này.

Danh sách stage theo diff hiện tại (không dùng `git add .`):

```text
.github/workflows/ci.yml
backend/scripts/check_ci_database.py
backend/scripts/check_ci_image_assets.py
backend/scripts/check_account_upgrade.py
backend/scripts/test_isolated_mysql.py
backend/tests/test_ci_checks.py
backend/tests/test_schema_admin.py
frontend/tests/proxy.test.js
docs/deployment/README.md
docs/deployment/account-schema-upgrade.md
docs/deployment/staging-backend.env.example
docs/deployment/staging-e2e-checklist.md
```

Commit message đề xuất:

```text
fix(ci): validate Account schema and document safe staging rollout
```

Không có code mới cần stage trong schema.sql/migrate_e2e.py: migration Account đã
ở main. Không thêm SQL migration trùng và không thay nghiệp vụ auth trong đợt này.

## Kiểm thử local

```sh
cd backend
python -m pytest -q tests/test_ci_checks.py tests/test_schema_admin.py
python scripts/test_isolated_mysql.py
```

Lệnh cuối tạo **mysqld/datadir/database mới dùng một lần**, không dùng credential
DB đang chạy. Diễn tập Account chạy trước apply và toàn bộ backend test suite.
MySQL/OS/Python local không thay thế gate Docker Linux + MySQL 8.4 + Python 3.12.

### Kết quả thực hiện local (2026-12-08)

| Kiểm tra | Kết quả |
| --- | --- |
| CI/schema/auth unit (không integration) | 28 passed, 7 integration deselected |
| Diễn tập delta Account trên mysqld tạm | PASS: đúng hai DDL, giữ nguyên toàn bộ hàng cũ, Account rỗng, FK/unique indexes đúng, apply hai lần/check đạt |
| Toàn bộ backend suite trên mysqld tạm | 219 passed, 1 skipped |
| AI evaluation / contract / KB (không neural inference) | 34 passed |
| Frontend suite, gồm 5 regression cases proxy Account mới | 45 passed |
| Cú pháp 8 khối PowerShell trong runbook (7 vận hành + 1 local test) | PASS; chỉ parse, không thực thi các khối trong tài liệu |
| Ruff trên sáu file Python được thêm/sửa | PASS |
| git diff --check | PASS |
| Chạy lại image Linux / GitHub Actions / Railway | Chưa thực hiện; Docker daemon local không khả dụng; không push/deploy |

Runtime local: Windows, Python 3.14.3, MySQL 9.4; không tuyên bố tương đương
Linux/Python 3.12/MySQL 8.4. Có một deprecation warning từ Starlette/httpx trong
backend suite, không phải nguyên nhân assertion này. Không kết nối database Railway.
Lần rà soát cuối đã chạy lại backend/AI/frontend với các kết quả trên. Node local
v20.20.2 không expand quoted wildcard như script test trên Node 22 CI, nên local
enumerate file test bằng PowerShell rồi truyền danh sách cho `node --test`:

```powershell
Set-Location 'C:\Users\Admin\Desktop\nutriplan\frontend'
$nutriTestFiles = @(Get-ChildItem -LiteralPath tests -File |
    Where-Object { $_.Name -like '*.test.js' -or $_.Name -like '*.test.mjs' } |
    ForEach-Object { $_.FullName })
node --test @nutriTestFiles
```

Khối local test này không dùng biến môi trường Railway; chạy trong terminal riêng
khác terminal migration. Có 7 khối PowerShell vận hành và một khối local test.
