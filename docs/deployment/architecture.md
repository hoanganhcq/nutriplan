# Cấu trúc và phụ thuộc triển khai

## Repository

| Thư mục | Vai trò và nguồn sự thật |
|---|---|
| `frontend/` | React 18, React Router 7, Vite 8; entry `index.html` → `src/main.jsx` → `App.jsx` |
| `backend/` | FastAPI, Pydantic Settings, mysql-connector, multipart; entry `app.main:app` |
| `ai/src/vision/` | Adapter detector + FoodCNN, contract `response.schema.json` |
| `ai/src/rag/` | Đọc/validate KB, mapping, tính dinh dưỡng có nguồn; không cần torch để import catalog |
| `ai/models/vietfood/` | Metadata, license và hai checkpoint; không đưa vào API image |
| `data/knowledge_base/vietfood/` | Food/clinical KB, sources, mapping, JSON schemas, báo cáo coverage/quality |
| `backend/app/db/` | Schema MySQL thực, migration bổ sung, import catalog; các lệnh dev seed/reset riêng |
| `database/`, `contracts/`, `deploy/` | Phần lớn là placeholder `.gitkeep`, không phải schema/contract/deploy đang chạy |
| `docs/`, `tests/` | Hướng dẫn cũ, kế hoạch; test backend trong `backend/tests`, FE trong `frontend/tests` |
| `runs/`, `.venv/`, caches | Tài nguyên local, không đưa vào build context |

Đã inventory toàn bộ file được theo dõi, parse 71 file Python trong backend/app và
ai/src, kiểm tra các router/service/repository, frontend API client/routes, schema,
test suites, configs và dữ liệu metadata. Không nạp checkpoint để suy luận trong
đợt kiểm tra deploy; đây không phải đánh giá chất lượng model hay kiểm chứng y khoa
từng bản ghi KB.

```mermaid
flowchart LR
  Browser[React trên Vercel] -->|HTTPS + Bearer| API[FastAPI trên Railway]
  API -->|private network| MySQL[(MySQL + Volume)]
  API --> KB[KB + AI source trong image]
  API -. consent + HTTP .-> AI[Inference độc lập - chưa triển khai]
  API -. tích hợp dự kiến .-> R2[Private Cloudflare R2]
```

FE không kết nối trực tiếp MySQL hoặc giữ secret cloud. API theo Router → Service
→ Repository → DB; một connection cho request, commit thành công/rollback ngoại lệ.
Không có ORM, Alembic hay vector DB trong runtime dù máy local có thể đã cài thêm.

`backend/app/services/vietfood.py` dùng `Path(__file__).parents[3]` để tìm gốc repo.
Container phải giữ `/app/backend`, `/app/ai/src`, `/app/data/knowledge_base/vietfood`.
Đặt Railway Root Directory chỉ là `backend/` sẽ làm mất build context; cấu hình
mới dùng gốc repository. Không cần đường dẫn tuyệt đối của máy Windows trong runtime.

Dependencies Python nằm ở `backend/pyproject.toml`, AI nặng ở `ai/requirements.txt`
và torch/torchvision cài theo device. `jsonschema` đã bổ sung vào BE vì import catalog
cần nó. Package data SQL/JSON đã khai báo để wheel không mất schema. FE có lockfile;
BE hiện còn version ranges, chưa có lock transitive đã kiểm thử Linux: cần chốt
constraints sau khi CI Linux pass để tránh drift dependency ở lần build sau.

## API contract

Backend dùng route ở **gốc origin**, không mount `/api/v1`. FE dùng bearer token,
không dùng session cookie; CORS không bật credentials. Browser gọi `/api/*` cùng
origin; Vercel server proxy bỏ `/api` khi gọi Backend và thêm gateway secret.
`VITE_API_URL` bỏ trống hoặc `/api`; upstream chỉ ở server environment. Vite local
cũng bỏ prefix `/api` bằng dev proxy. Production Domain hiện public, không phải
tester identity gate; xem [release review](mvp-release-review.md).

Snapshot [openapi.yaml](../../backend/openapi.yaml) đã export lại từ FastAPI production,
có 39 path, lưu JSON hợp lệ theo YAML 1.2. File cũ có route/prefix không khớp runtime.
Lệnh tái tạo: từ `backend/`, `python scripts/export_openapi.py`; lệnh chỉ xuất
metadata, không kết nối DB. `/openapi.json` là contract trực tiếp của instance đang
chạy; `/docs` và `/redoc` bị tắt ở production. `/rules/evaluate` vẫn có trong schema
nhưng bị environment guard trả 404 ở production.

| Nhóm | Contract chính | Auth/quyền |
|---|---|---|
| Health | `GET /health`, `/health/live`, `/health/ready`, `/services/vision` | Public; không trả DSN/secrets |
| Session | `POST /sessions` → `{session_id, token}` | Public; tạo token ngẫu nhiên 256 bit, DB chỉ hash SHA-256 |
| Household | `POST/GET /households`, `GET /households/{id}` | Bearer + ownership |
| Profiles/member | `/profiles`, `/profiles/{id}`, `/members`, `/households/{id}/members` | Bearer; alias legacy dùng snake_case và response khác FE mới |
| Consent | `GET/PUT /consents` | Household thuộc session, policy version `0.1`, mặc định false |
| Dishes | `GET /dishes`, `/dishes/{id}` | Bearer; đọc catalog chung |
| Meal | `POST /meals` nhập tay; `POST /meals/analyze` multipart; CRUD item, undo, assessment, confirm, journal | Bearer + household/member/meal ownership |
| Menu | `/menu-plans`, `/menu-plans/generate`, item/lock/alternative/regenerate/undo/validate/export | Bearer + member/plan ownership |
| Explain | `POST /assessments/{id}/explain` | Ownership; explanation template, chưa có LLM |
| Rules | `GET /rules`, `/rules/{ruleId}` | Public read; không có API public sửa rule |
| Events | `POST /events` | Bearer + analytics consent; allow-list metadata |
| Dev | `POST /dev/seed-demo` | Không đăng ký trong production |

Response hiện có cả raw `{session_id, token}`/household lẫn `{data, meta}`; FE đã
xử lý cả hai, không chuẩn hóa lại để tránh đổi nghiệp vụ. Lỗi dùng
`{"error":{"code","message","details"?}}`. Pagination cursor, limit 1–100; upload
1–5 JPEG/PNG/WebP, 8 MiB mỗi ảnh. Kiểm tra MIME và magic bytes, chưa decode toàn bộ
ảnh tại API. Inference HTTP và VietFood adapter có contract khác nhau, xem
[AI](./storage-and-ai.md).

## MySQL

Nguồn schema: [schema.sql](../../backend/app/db/schema.sql), **19 bảng**, InnoDB,
utf8mb4. Các nhóm:

- `SESSION → HOUSEHOLD → MEMBER`; mọi dữ liệu riêng truy ngược về `session_id`.
- `FOOD_ITEM` catalog dùng chung; `MEAL → MEAL_ITEM`, `MEAL_MEMBER`,
  `MEAL_REVISION_HISTORY`, `ASSESSMENT` (meal/member/revision/profile/ruleset).
- `MENU_PLAN → MENU_ITEM`, `MENU_PLAN_REVISION_HISTORY`, thuộc member.
- `CONSENT`, `CONSENT_HISTORY`; `NUTRITION_RULE`, `RULE_SOURCE`, `HEALTH_RULE`.
- `USAGE_EVENT`, `DEMO_DATASET` cho analytics và môi trường demo.

Không có session expiry/revocation, bảng account, object_key, migration-version
ledger hay R2 outbox hiện tại. `MEAL.image_path` là field legacy chưa dùng.
Linux MySQL phân biệt hoa thường tên bảng; các truy vấn runtime dùng uppercase
khớp schema. Không copy MySQL datadir Windows sang Railway. Dùng logical dump và
restore thử vào instance staging trước; kiểm tra `lower_case_table_names` và tên bảng.

`schema_admin --check` mặc định chỉ đọc, exit 1 nếu thiếu; `--apply` dùng advisory
lock và chỉ CREATE/ADD/CREATE INDEX của schema/migrate_e2e. Chạy lại không seed,
không reset, không drop/truncate. DDL MySQL có implicit commit: backup và maintenance
window bắt buộc trong quy trình vận hành; không hứa rollback toàn bộ bằng transaction.
Migration chưa sửa kiểu/collation/FK sai của schema legacy hoặc kiểm tra drift đầy đủ.

Readiness kiểm tra DB connect + sự hiện diện các bảng/cột schema; không khẳng định
catalog đã nhập, quy tắc đã xác minh, indexes hoàn hảo hay clinical data đầy đủ.
Khởi động ứng dụng không tự migration hay seed. Dữ liệu và volume phải được backup
độc lập với deploy app.
