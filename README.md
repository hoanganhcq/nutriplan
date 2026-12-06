# NutriPlan

## Chạy frontend và backend cùng nhau

Chạy từ thư mục gốc dự án:

```powershell
npm.cmd run dev
```

Giao diện mặc định: **http://127.0.0.1:5173**. Swagger:
**http://127.0.0.1:8000/docs**. Lệnh trên khởi động cả Vite và FastAPI;
nếu cổng đã được sử dụng sẽ chọn cổng trống và in địa chỉ thực tế.
Frontend gọi API qua proxy `/api`; tạo phiên gia đình tại màn hình bắt đầu và
giữ token trên trình duyệt.

Xem [hướng dẫn chạy hệ thống](./docs/RUNNING.md) để cài dependency, cấu hình MySQL
và cấu hình model local. Giao diện đã nối quản lý gia đình, quyền đồng ý, bữa ăn thủ
công/ảnh, đánh giá, nhật ký và thực đơn với API. `VISION_PROVIDER=vietfood` chạy
hai checkpoint trong thư mục AI trực tiếp trên CPU của backend;
đánh giá và tạo thực đơn cần nguồn dinh dưỡng cùng luật đã xác minh.

Khung dự án hệ thống AI phân tích bữa ăn và đề xuất thực đơn cá nhân hóa theo bệnh lý cho từng thành viên trong gia đình, dựa trên báo cáo tiến độ, WBS và sơ đồ kiến trúc tổng quan.

Backend hiện dùng một database MySQL `nutriplan` cho phát triển, kiểm thử và
demo. Xem [hướng dẫn backend](./backend/README.md) để khởi tạo schema, seed dữ
liệu mẫu, chạy API và reset có xác nhận; xem [hướng dẫn E2E](./docs/E2E_TESTING.md)
để chạy kiểm thử với giao dịch rollback.


## Cấu trúc thư mục

```text
nutriplan/
├── ai/
│   ├── config/
│   ├── experiments/
│   ├── src/
│   │   ├── vision/
│   │   ├── portion_estimation/
│   │   ├── rag/
│   │   └── llm/
│   └── tests/
│       └── evaluation/
├── backend/
│   ├── app/
│   │   ├── routers/
│   │   ├── services/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── db/
│   │   └── core/
│   ├── tests/
│   ├── .env.example
│   ├── .gitignore
│   ├── pyproject.toml
│   └── README.md
├── contracts/
│   ├── examples/
│   ├── openapi/
│   └── schemas/
├── data/
│   ├── food_images/
│   ├── portion_ground_truth/
│   ├── nutrition/
│   ├── medical_rules/
│   ├── knowledge_base/
│   └── synthetic_profiles/
├── database/
│   ├── schemas/
│   ├── migrations/
│   ├── seeds/
│   └── vector_store/
├── deploy/
│   ├── local/
│   ├── demo/
│   └── offline/
├── docs/
│   ├── architecture/
│   ├── planning/
│   ├── hci/
│   │   ├── personas/
│   │   ├── wireframes/
│   │   └── usability/
│   ├── reports/
│   └── demo/
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── features/
│   │   │   ├── family_profiles/
│   │   │   ├── meal_capture/
│   │   │   ├── meal_review/
│   │   │   ├── meal_assessment/
│   │   │   ├── meal_diary/
│   │   │   ├── menu_planning/
│   │   │   └── privacy/
│   │   ├── layouts/
│   │   ├── mocks/
│   │   ├── services/
│   │   └── styles/
│   └── tests/
├── tests/
│   ├── e2e/
│   ├── fixtures/
│   ├── integration/
│   └── reports/
├── .env.example
├── .gitignore
└── README.md
```

## Phạm vi từng nhóm

| Thư mục | Mục đích |
| --- | --- |
| `ai/` | Nhận diện món, ước lượng khẩu phần, RAG, tích hợp LLM và đánh giá AI trên tập kiểm thử riêng. |
| `backend/` | API và điều phối luồng phân tích; hồ sơ, nhật ký, quyền truy cập, sự đồng ý, xử lý ảnh; tính dinh dưỡng, áp dụng luật bệnh lý, sinh thực đơn và xuất PDF. |
| `contracts/` | Đặc tả API, schema dữ liệu trao đổi và ví dụ dùng chung giữa frontend, backend và AI. |
| `data/` | Ảnh món ăn, khẩu phần đo thực tế, dữ liệu dinh dưỡng, luật có nguồn, tài liệu cho RAG và hồ sơ giả lập. |
| `database/` | Schema lưu trữ, migration, dữ liệu khởi tạo/demo và vùng lưu vector phục vụ truy xuất. |
| `deploy/` | Chuẩn bị chạy cục bộ, trình diễn và phương án demo khi mất mạng. |
| `docs/` | Kiến trúc, kế hoạch/phân công, persona, wireframe, đánh giá khả dụng, báo cáo và tài liệu demo. |
| `frontend/` | PWA: chụp/tải ảnh, sửa và xác nhận kết quả AI, đánh giá theo thành viên, nhật ký, chỉnh thực đơn và quản lý quyền riêng tư. |
| `tests/` | Kiểm thử tích hợp, kiểm thử đầu-cuối, dữ liệu kiểm thử và báo cáo chung; kiểm thử riêng từng thành phần nằm trong thư mục tương ứng. |

`backend/src/services/nutrition/`, `rule_engine/` và `menu_planning/` dành cho tính toán và xử lý ràng buộc. `ai/src/` dành cho nhận diện, ước lượng, truy xuất và giải thích. `data/knowledge_base/` dành cho tài liệu nguồn; `database/vector_store/` dành cho dữ liệu vector phục vụ RAG.

`.env.example` hiện để trống, dành cho danh sách biến môi trường sau khi thống nhất công nghệ.


markdown
# NutriPlan – Frontend

## Yêu cầu
- Node.js bản LTS (kiểm tra: `node -v`)

## Cách chạy

cd frontend
npm install
npm run dev

Mở http://localhost:5173 trên trình duyệt.

Để tự mở trang demo component khi khởi động frontend, chạy `npm run dev:demo`.
Nếu server chọn cổng khác, dùng địa chỉ hiển thị trong terminal và thêm `/demo` (ví dụ: `http://localhost:5174/demo`). Trang chủ cũng có liên kết tới demo.
