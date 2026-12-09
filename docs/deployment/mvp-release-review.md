# MVP NutriPlan — review trước merge PR #6

Ngày: 2026-12-05. Sau sửa R01/R03 và retest: **READY FOR COMMIT** local.
**Chưa READY TO MERGE**: R02 chưa đổi, CI Linux của code mới chưa chạy. Không
stage/commit/push/merge/deploy trong lượt này; cloud vẫn chạy revision trước fix.

## 1. Revision, PR và phạm vi

- Branch local/remote: `deploy/staging-readiness`.
- HEAD: `efaf4a8f9cb6d1247699b6012f125358acd7efe0`.
- Main: `1799a6c078a41a48bd4a4155a55f994f6566ba99`.
- [PR #6](https://github.com/hoanganhcq/nutriplan/pull/6): open, merged=false,
  mergeable=true, mergeable_state=clean theo GitHub API.
- Sau fetch: main không có commit mới ngoài lịch sử HEAD; branch ahead 7/behind 0.
  Merge-tree không có conflict markers. Chưa thay đổi branch làm việc/main.
- Diff PR: 65 files, 10,530 additions/1,140 deletions; phần lớn generated OpenAPI.
  Review theo runtime/config, migration/tooling, CI/tests, contract và tài liệu.
  Không có thay đổi schema SQL nghiệp vụ trong PR; schema_admin là công cụ riêng.
- Không đưa tài liệu planning untracked, backup, actual credentials hoặc dữ liệu
  người dùng vào thay đổi mới. Không stage/commit trong lượt review này.

## 2. Cloud: thông tin chủ dự án cung cấp, không phải audit platform độc lập

| Hạng mục | Trạng thái được báo cáo |
| --- | --- |
| Frontend | https://nutriplan-kappa-jade.vercel.app — Production Domain public |
| Backend | https://nutriplan-backend-staging.up.railway.app — FastAPI, gate bật |
| MySQL | Railway 8.4.13; nutriplanstaging; 19 bảng; 150 FOOD_ITEM; runtime CRUD |
| Luồng thủ công | Session → household → member → món thủ công → dinh dưỡng → nháp → nhật ký |
| Edge rate limit | 120 requests/60 giây/IP cho /api/* |
| Backup | mysqldump đã tải về máy cá nhân; chưa restore drill |

Chưa xác minh dashboard settings, deployment IDs/source SHA FE/BE, phạm vi firewall
trên mọi alias, phản hồi 429, checksum/khả năng restore của dump. Không mở/read dump,
không dùng cloud credentials, không gửi business request hoặc ghi Database Railway.
Web fetch FE bằng công cụ đọc web ban đầu thất bại. Kiểm tra tiếp bằng HTTP client
read-only thành công: HTML 200, Vite asset `/assets/index-BT1eaLls.js` 200, có app root;
không gặp Vercel login. Asset không có literal gateway header hoặc tên biến
STAGING_ACCESS_TOKEN. Không gọi /api, không tạo session hoặc đọc business data cloud.
AI/upload, tài khoản/khôi phục session và restore drill được tạm hoãn, không triển khai.

## 3. CI và Branch Protection đã đọc thực tế

[MVP checks run 47531043041](https://github.com/hoanganhcq/nutriplan/actions/runs/47531043041)
cho đúng HEAD efaf4a8: frontend/backend/linux-image đều success. Hoàn tất
2026-12-05 14:32:49 UTC. Đây là code đã push, KHÔNG bao gồm regression tests/docs local mới.

GitHub protection API (authenticated GET, credential chỉ trong bộ nhớ):

| Setting | Thực tế | Cần trước merge |
| --- | --- | --- |
| main protected | true | Giữ |
| Required checks contexts/checks | **rỗng / rỗng** | Chọn frontend, backend, linux-image từ GitHub Actions |
| Require up-to-date | true | Giữ, kiểm tra trên merge candidate mới nhất |
| Required PR reviews | null | Bật PR và approval theo chính sách nhóm; không dùng admin bypass |
| Enforce admins | false | Bật không-bypass nếu chính sách yêu cầu |
| Required conversation resolution | true | Giữ |
| Allow force pushes | **true** | Tắt |
| Allow branch deletions | **true** | Tắt |

Rulesets API trả array rỗng; PR reviews API chưa có review. Không sửa settings.
Việc ba job xanh không có nghĩa main đã bắt buộc đủ ba check. Vercel Preview
Comments success không thay được các job kiểm thử trên.

## 4. Kiểm thử mới trong môi trường riêng

Runner có sẵn: [test_isolated_mysql.py](../../backend/scripts/test_isolated_mysql.py).
Tạo mysqld --no-defaults với datadir mới, port loopback ngẫu nhiên; khởi tạo schema
apply → apply → check chỉ trong instance tạm; chạy pytest rồi shutdown và cleanup.
Không đọc credentials/không kết nối DB local đang có hoặc Railway.

Runtime local: Windows, Python **3.14.3**, MySQL binary **9.4**, table-name mode 2.
Không được coi run này là chứng nhận mới cho Linux/Python 3.12/MySQL 8.4 mode 0.
CI cũ chứng minh baseline 8.4, nhưng cần chạy regression mới ở CI 8.4 sau khi được duyệt.

Chạy trong backend (biến môi trường chỉ bật audit trên instance tạm):

```powershell
$env:NUTRIPLAN_RELEASE_AUDIT = 'disposable-mysql-only'
& .\.venv\Scripts\python.exe scripts/test_isolated_mysql.py
```

Không chạy các regression integration tests bằng DATABASE_URL đang có. Audit fixture
được opt-in để tránh tự ghi dữ liệu audit vào DB thường. CI hiện có marker
`NUTRIPLAN_CI_DATABASE=1` nên sẽ tự chạy audit khi tests được publish sau phê duyệt;
không bật marker trên DB thường. SQL commit/xóa test rules chỉ ở instance tạm.

Kết quả audit trước sửa: **130 passed, 3 failed**, 1 deprecation warning. Ba FAIL là lỗi consent
thật dưới đây, không xfail/không hạ assertion để tạo PASS. Lần đầu có thêm một lỗi
test dùng export csv không hợp lệ; đã sửa test sang html theo contract, retest xong.

| Kiểm tra | Kết quả thực tế |
| --- | --- |
| 30 request cross-session + 1 nested-item khác meal | PASS: 404; household/member/profile/consent/meal/assessment/menu, read/write/delete |
| List nhật ký, dữ liệu owner sau request bị từ chối | PASS: không lộ meal người khác, owner data vẫn nguyên |
| Hash session SHA-256, bearer sai | PASS: DB lưu hash; token sai 401 |
| API mới /members và /meals sau revoke | PASS: 403 CONSENT_REQUIRED |
| POST /profiles chưa consent | **FAIL: 201**, mong đợi 403 |
| POST /households/{id}/members sau revoke | **FAIL: 201**, mong đợi 403 |
| PUT /profiles/{id} sau revoke | **FAIL: 200**, mong đợi 403 |
| Manual meal, commit DB tạm, GET/journal | PASS: draft tồn tại |
| Thiếu rule evidence → assess/confirm | PASS: INSUFFICIENT_DATA; confirm 409, vẫn draft |
| Synthetic GREEN → confirm, sửa sau confirm, confirm lần hai | PASS: 200/409/409; chỉ chứng minh state machine |
| Frontend npm test | **18 PASS**, gồm public-proxy anonymous bootstrap characterization |
| OpenAPI JSON snapshot và runtime production metadata | PASS: paths/components bằng nhau, 39 paths; không mở DB |
| Public HTML và compiled JS tĩnh | 200/200, không login; không thay cho full cloud business E2E |

Synthetic GREEN test dùng rule/source có nhãn TEST ONLY trong MySQL tạm; KHÔNG phải
nguồn y khoa, không được import vào KB/cloud, không chứng minh catalog cloud có thể
confirm GREEN. Không kiểm thử AI inference hoặc restore database trong lượt này.

## 5. Findings và sửa tối thiểu được đề xuất

| ID | Trạng thái | Bằng chứng / tác động | Xử lý local / phần còn lại |
| --- | --- | --- | --- |
| R01 | **FIXED LOCAL / chưa deploy** | Ba regression 403 CONSENT_REQUIRED PASS và kiểm tra không ghi dữ liệu; ownership matrix giữ nguyên | Bulk POST /profiles bị từ chối trước INSERT vì payload không có consent cho household mới; member/update dùng consent_service.require sau ownership |
| R02 | **P1 / BLOCKED** | Main required checks rỗng; force push/deletion bật, không required review | Admin chỉnh settings như bảng trên, cung cấp GET/screenshot xác nhận; không bypass để merge |
| R03 | **RESOLVED theo quyết định chủ dự án / PASS local** | Confirm là ghi nhận bữa thực tế, RED vẫn được ghi nhưng giữ cảnh báo; không phải chứng nhận dinh dưỡng | Không sửa rule_engine/assessment algorithm; UI hiển thị cảnh báo trước/sau ghi nhận, reload và nhật ký |
| R04 | P2 / giới hạn chấp nhận có điều kiện | Session không expiry/revoke/recovery; localStorage; mất token mất truy cập | Ngoài scope tính năng; công bố rõ, không hứa phục hồi/thu hồi; không dùng dữ liệu sức khỏe thật |
| R05 | P2 / evidence gap | Rate limit và deployment source/domain coverage chưa audit; dump chưa restore | Ghi IDs/SHA, verify edge rule/429 an toàn và alias; restore tiếp tục deferred, không gọi backup đã chứng minh phục hồi |
| R06 | P2 / docs | README/runbook/API proxy docs còn yêu cầu HTTPS VITE_API_URL hoặc giả định All Deployments | Cập nhật local docs trong lượt này; không đổi cloud/rate settings |

R01 là bypass consent, KHÔNG phải bằng chứng IDOR giữa session. Ownership matrix
không phát hiện cross-session access trong các route đã thử. Không gọi đó là audit
bảo mật toàn diện hoặc kết luận không có lỗ hổng khác.

## 6. Public Frontend: ranh giới bảo vệ đúng

- Không còn giả định Vercel Authentication bảo vệ mọi người gọi. Anonymous POST
  /api/sessions là bootstrap thiết kế; người có session chỉ được truy cập dữ liệu mình.
- Gateway secret là server-to-server credential, không phải identity/allow-list tester.
  Origin và Sec-Fetch-Site chặn một số browser cross-site calls, client ngoài browser
  có thể bỏ/giả header; chúng không thay bearer auth hoặc rate limit.
- Proxy giữ upstream cố định, allow-list route/method, JSON 64 KiB, response 2 MiB,
  deadline 15s, không redirect/cookie forwarding, không expose gateway token.
- Firewall 120/60/IP phải phủ mọi Production/Preview/custom/alias công khai; không
  cho bypass URL chạm proxy ngoài rule. IP limit không phải per-user quota hoặc
  distributed-abuse/cost guarantee. Không flood site để chứng minh limit trong lượt này.
- Chỉ public production domain theo quyết định chủ dự án. Preview nên giữ bảo vệ
  hoặc áp dụng cùng mức kiểm soát; không tự đổi project settings.

## 7. Checklist trước merge

- [x] Fetch refs, xác minh PR HEAD/base; không có commit mới trên main/conflict.
- [x] Xác minh CI 3/3 thành công cho efaf4a8, không suy rộng sang local changes.
- [x] Test API ownership và draft/confirm trên instance MySQL riêng.
- [x] Sửa R01; chạy đủ baseline/regression trên mysqld tạm, không skip/xfail; 137 PASS.
- [ ] CI Linux disposable chạy đủ audit trên revision được duyệt publish, không skip consent/ownership.
- [ ] Review/publish các thay đổi local sau phê duyệt; CI Linux 3.12/MySQL 8.4 phải xanh
      trên HEAD mới, không dùng xanh efaf4a8 thay cho code mới.
- [ ] Chọn đủ 3 required checks, tắt force/deletion, review/approval đúng policy.
- [x] Chốt R03: ghi nhận bữa thực tế; RED không thành an toàn sức khỏe sau confirm.
- [x] Ghi giới hạn manual-only, chưa AI/recovery/restore-tested; chỉ phù hợp dữ liệu giả lập.
- [ ] Ghi revision/deployment IDs đang chạy FE/BE và backup metadata không nhạy cảm.
- [ ] Xác minh firewall phủ đúng aliases và không bypass origin API thiếu gateway token.
- [ ] Chủ dự án phê duyệt rõ merge PR #6; chưa xóa branch staging.

## 8. Chuyển theo dõi main — chỉ đề xuất, chưa thực hiện

1. Trước merge, ghi IDs và SHA deployment đang tốt, lưu config metadata không chứa
   secrets. Giữ branch staging và deployment cũ làm rollback anchor.
2. Sau approval và merge, ghi **merge/squash SHA M**. CI push main cho M phải PASS;
   M khác efaf4a8. Merge không đồng nghĩa đã được phép tự deploy khi setting CD có sẵn.
3. Người vận hành kiểm tra trigger hiện tại trước thao tác: Vercel có thể tự tạo
   Production deployment khi main là production branch. Chọn manual promotion nếu
   cần chờ CI; không giả định Vercel mặc định đợi đủ GitHub checks.
4. Railway Backend: sau approval, Source branch main, Root repo, Dockerfile backend/
   Dockerfile, giữ PORT/health và private DB/user CRUD/env/Volume nguyên trạng. Giữ
   pre-deploy trống; không migration/import lại; bật Wait for CI hoặc deploy thủ công.
   MySQL/migrator không theo auto-deploy source Backend.
5. Backend main deployment healthy trước khi promote FE nếu có thay đổi API. Vercel:
   Root frontend, production branch main, npm ci/build, dist, Node 22; giữ server env
   và firewall. Promote đúng build source M, xác minh domain trỏ đúng deployment.
6. Test bằng dữ liệu tổng hợp: session mới, consent, member, catalog, manual draft,
   reload/journal, 401/404, gate thiếu/sai token; kiểm tra logs không chứa secrets.
   Không reset/migrate DB, không đổi grants để test. Theo dõi 5xx/429/latency/cost.
7. Chỉ đánh dấu release accepted sau kiểm tra thực tế; giữ staging branch trong
   cửa sổ rollback, chưa tự xóa branch/tag hay tự bật auto-deploy.

Nguồn: [Railway GitHub autodeploy/Wait for CI](https://docs.railway.com/deployments/github-autodeploys),
[Vercel promote](https://vercel.com/docs/deployments/promoting-a-deployment),
[Vercel Instant Rollback](https://vercel.com/docs/instant-rollback).

## 9. Rollback, không thay database

- FE: dùng deployment Vercel đã ghi ID/known-good và rollback/promote theo khả năng
  dashboard/plan. Không xóa deployment cũ; giữ server env và firewall đúng version.
- BE: rollback Railway về deployment/image đã chạy tốt; giữ App User/private MySQL,
  không thay DB URL hoặc Volume. Xác minh readiness và manual flow trước tiếp tục ghi.
- Nếu cập nhật source cần thiết: tạo revert commit/PR trên main sau phê duyệt, không
  force-push/reset main. Dừng/kiểm soát trigger tự động để không ghi đè rollback.
- Rollback app không đảo ngược dữ liệu. Backup chưa restore-tested nên chưa đảm bảo
  recovery; không restore đè live DB để thử. Khi cần xử lý dữ liệu, lập nhiệm vụ riêng,
  restore vào instance mới và đối chiếu sau phê duyệt.

## 10. Các file được cập nhật local, chưa stage/commit/push

- [README](../../README.md): public MVP/scope, session/draft limits, sửa build /api,
  không bỏ catalog khi chạy manual-only.
- [Deployment index](README.md), [runbook](runbook.md), [readiness](readiness-report.md),
  [Vercel public boundary](vercel-staging.md), [environment](environment.md),
  [architecture](architecture.md), [acceptance](acceptance.md),
  [controlled staging](controlled-staging.md), [browser checklist](staging-e2e-checklist.md):
  sửa cấu hình mâu thuẫn, phân biệt trạng thái hiện tại và kế hoạch lịch sử.
- [Report này](mvp-release-review.md): findings, evidence, checklist/main/rollback.
- [Backend regression mới](../../backend/tests/test_mvp_release_review.py): ownership,
  consent, lưu nháp/confirm trên disposable MySQL; 3 consent regressions đã PASS sau fix.
- [profile_service](../../backend/app/services/profile_service.py),
  [household_service](../../backend/app/services/household_service.py): R01.
- [Baseline profiles](../../backend/tests/test_profiles.py),
  [baseline households](../../backend/tests/test_households.py): setup có consent;
  không bỏ assertions ownership hoặc đổi kỳ vọng cross-session.
- [Capture UI](../../frontend/src/features/meal_capture/CapturePage.jsx),
  [Diary UI](../../frontend/src/features/meal_diary/DiaryPage.jsx),
  [browser tests](../../frontend/tests/browser/deployment.spec.js): ngữ nghĩa ghi nhận
  thực tế, giữ cảnh báo RED trước/sau confirm, khi reload và trong nhật ký.
- [Proxy tests](../../frontend/tests/proxy.test.js): thêm public-bootstrap characterization.
- [Frontend env example](../../frontend/.env.example), [entry comment](../../frontend/api/index.js):
  chỉ sửa chú thích public ingress; không thay thuật toán/runtime settings.

Sau phê duyệt sửa mã, đã cập nhật hai service Backend, fixtures baseline consent,
regression và UI Capture/Diary. Không đổi schema/migration, dependencies, cloud
settings, đánh giá dinh dưỡng hoặc triển khai AI/account management.

## 11. Retest sau sửa R01/R03 (2026-12-05)

### Quyết định và compatibility

- Existing resource: ownership trước, sau đó consent_service.require, rồi mới ghi.
- Legacy POST /profiles không có householdId/consent: không có đường bulk tạo mới
  hợp lệ theo consent policy hiện tại, nên 403 CONSENT_REQUIRED trước mọi INSERT.
  Không tự grant/inherit consent, không tạo household rồi mới deny/rollback.
  URL/payload giữ nguyên; thay đổi compatibility có chủ ý là bulk creation này bị
  chặn. Luồng household → consent → member và sửa profile đã consent vẫn hoạt động.
- Baseline profile tests dựng dữ liệu bằng các API có consent thay cho bulk bypass;
  giữ tất cả asserts cross-session 404, own update 200 và delete 204, không hạ yêu cầu.
- Confirm RED giữ nguyên thuật toán; UI dùng level từ response server, tải assessment
  khi mở lại meal và hiển thị RED trong nhật ký. confirmed không tương đương GREEN.

### Kết quả thực tế

Windows/Python 3.14.3/MySQL 9.4 (mysqld mới, datadir/port riêng, tự shutdown/cleanup);
không dùng Railway hoặc DB local hiện có. Chạy toàn bộ Backend: **137 passed,
0 failed, 0 skipped, 0 xfailed**, 1 Starlette/httpx deprecation warning.

| Test/nhóm | Kết quả |
| --- | --- |
| 3 consent regressions cũ | PASS: 403 + CONSENT_REQUIRED |
| Snapshot trước/sau denial | PASS: HOUSEHOLD/MEMBER/CONSENT/CONSENT_HISTORY không thay đổi |
| Missing consent row: legacy member + update | 2 PASS, không ghi dữ liệu |
| Regrant: legacy member + profile update | PASS, 201/200 và DB có đúng dữ liệu đã consent |
| Ownership 30 requests + nested-item cross-meal | PASS, không sửa assertions |
| Manual draft commit/read/journal | PASS |
| INSUFFICIENT_DATA | PASS, confirm 409 và giữ draft |
| Synthetic GREEN | PASS, confirm 200; edit/reconfirm 409 |
| Synthetic RED | PASS, confirm 200; DB assessment/reasons, hardConstraintsPassed=false và journal RED giữ nguyên |
| Frontend unit/security | 18 PASS |
| Production build | PASS, Vite 8.3.5; Node 20.20.2 |
| Playwright Chromium | 4 PASS, 28.4s; RED fixture kiểm tra trước/sau confirm, reload và diary |
| Ruff lint + format check | PASS cho 5 Python files đã sửa |

RED/GREEN rules trong DB tạm là fixtures ghi TEST ONLY, không phải quy tắc y khoa
hoặc evidence catalog cloud. Browser fixture chỉ chứng minh UI; DB persistence và
rule engine được kiểm riêng bằng API/MySQL tạm. Không thay catalog/rules cloud.

Frontend Production Domain tiếp tục public theo quyết định chủ dự án; không yêu cầu
Vercel login. Chỉ phù hợp kiểm thử dữ liệu giả lập. AI/upload, recovery session và
restore drill tiếp tục deferred. Không đổi Branch Protection, Railway hoặc Vercel.

Chưa có commit mới hoặc CI remote cho fix. R02 giữ nguyên từ lần đọc settings trước;
READY FOR COMMIT không phải approval tự commit/push hoặc cho phép merge/deploy.

## 12. git diff --stat (tracked files so với HEAD efaf4a8)

```text
 README.md                                          | 30 ++++++++-
 backend/app/services/household_service.py          |  6 +-
 backend/app/services/profile_service.py            | 20 +++---
 backend/tests/test_households.py                   | 11 ++++
 backend/tests/test_profiles.py                     | 72 ++++++++++++++--------
 docs/deployment/README.md                          |  7 +++
 docs/deployment/acceptance.md                      | 17 ++++-
 docs/deployment/architecture.md                    |  9 ++-
 docs/deployment/controlled-staging.md              |  6 ++
 docs/deployment/environment.md                     |  5 +-
 docs/deployment/readiness-report.md                | 16 +++--
 docs/deployment/runbook.md                         | 23 +++++--
 docs/deployment/staging-e2e-checklist.md           |  9 ++-
 docs/deployment/vercel-staging.md                  | 53 +++++++++-------
 frontend/.env.example                              |  3 +-
 frontend/api/index.js                              |  2 +-
 frontend/src/features/meal_capture/CapturePage.jsx | 21 ++++---
 frontend/src/features/meal_diary/DiaryPage.jsx     |  4 +-
 frontend/tests/browser/deployment.spec.js          | 54 ++++++++++++++++
 frontend/tests/proxy.test.js                       | 18 ++++++
 20 files changed, 297 insertions(+), 89 deletions(-)
```

Chưa gồm 2 file mới untracked: report này và backend/tests/test_mvp_release_review.py.
Tổng 22 file trong phạm vi. Tài liệu planning có sẵn không sửa và không đưa vào
manifest commit đề xuất. Không stage hoặc tạo commit chỉ để tính diff stat.

## 13. Preflight trước commit — auto-deploy khi push branch

Kiểm tra read-only trong lượt được phê duyệt commit (chưa push/deploy/settings change):

- Railway CLI status của đúng project/environment cho thấy Backend active SUCCESS,
  source repo hoanganhcq/nutriplan, deployment metadata branch deploy/staging-readiness,
  commit **00f2dbc80183568d52d7cae96e1671d3fdd87758**. Đây là revision Backend đang
  active lúc kiểm tra, không được giả định nó đang chạy efaf4a8 hoặc fix local mới.
- GitHub deployments có record railway-app[bot] cho efaf4a8, environment
  nutriplan-staging / staging, tạo 2026-12-05T14:31:48Z, latest status inactive.
  Điều này cho thấy integration đã xử lý revision branch; không chứng minh cờ
  auto-deploy/Wait for CI hiện tại hoặc thời điểm rollout (có thể có waiting stage).
- GitHub check Vercel Preview Comments đến từ Vercel app. Chưa đọc được Vercel
  project settings, nên **chưa xác minh Production Branch hoặc Git deployment toggle**.
- Railway status không xuất cờ auto-deploy/Wait for CI. File railway.toml chỉ có
  watchPatterns chứa backend/**, không đủ chứng minh effective setting trên platform.
  Fix sửa backend và frontend nên có thể match trigger của cả hai integration.
- Vercel config không có git.deploymentEnabled=false. Không có bằng chứng rằng push
  chỉ chạy CI; phải coi push branch này có khả năng kích hoạt cloud deployment.
- Workflow GitHub chỉ chạy checks, không chứa deploy commands; PR #6 đang mở nên
  push cập nhật PR vẫn chạy CI. Điều đó không ngăn integrations deploy song song.

### Kiểm soát đề xuất — chỉ thực hiện sau approval riêng

1. **Trước push:** ghi deployment IDs/SHA đang tốt; người vận hành xác minh branch,
   auto-deploy và Wait for CI của Railway, Production Branch/Git deployment settings
   trên Vercel. Chưa xác minh thì chưa push khi yêu cầu không deploy trước CI.
2. Muốn không tạo bất kỳ deployment cloud nào trước CI: tạm dừng Git-triggered
   deployments của cả Railway và Vercel bằng cơ chế platform hỗ trợ; không stop/delete
   service đang chạy. Vercel git.deploymentEnabled=false là lựa chọn config-as-code
   nhưng là thay đổi riêng cần review/approval, chưa thêm vào commit R01/R03 này.
3. Sau đó mới cho phép push branch PR; chờ frontend/backend/linux-image PASS cho
   **đúng SHA mới**. Không dùng kết quả efaf4a8 thay thế, không merge để thử deployment.
4. Sau approval deploy riêng: deploy thủ công Backend đúng SHA và kiểm health/manual
   flow, rồi Vercel đúng SHA; giữ source/environment/DB CRUD/Volume, không pre-deploy
   migration hoặc import catalog lại. Chỉ resume auto-deploy khi đã chốt chính sách.
5. Nếu muốn duy trì Railway auto-deploy, bật và verify **Wait for CI** trước push;
   xác minh deployment event thực sự chờ toàn bộ Actions. Bảo vệ main không bảo vệ
   push branch staging và không tự ngăn provider nhận event.
6. Vercel tắt auto-assign domains/manual promotion chỉ chặn chuyển production traffic,
   **không** ngăn preview/staged build lên cloud trước CI; không đủ nếu yêu cầu là
   không deploy bất kỳ bản sửa nào trước checks. Không mua/nâng gói để xử lý gate.

Nguồn chính thức: [Railway autodeploys/Wait for CI](https://docs.railway.com/deployments/github-autodeploys),
[Vercel Git deployment configuration](https://vercel.com/docs/project-configuration/git-configuration),
[Vercel staged production/promotion](https://vercel.com/docs/deployments/promoting-a-deployment).
