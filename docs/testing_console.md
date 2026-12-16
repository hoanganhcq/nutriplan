# Cổng kiểm thử NutriPlan

Cổng được phục vụ trực tiếp bởi FastAPI tại `/internal/testing/ui`. Cây thành phần lấy từ [registry của backend](../backend/app/testing/registry.py). Các mục trình duyệt, bản dựng và proxy báo kết quả tại cùng cổng.

## Bật và đăng nhập

Chạy trên checkout mã nguồn dành cho QA với các phụ thuộc dev của backend. Trong `frontend/`, chạy `npm ci` và `npx playwright install chromium` để chuẩn bị nhóm trình duyệt. Runner tìm `mysqld` trên `PATH` hoặc trong thư mục cài MySQL Server chuẩn của Windows, rồi tự tạo database tạm cho mỗi lượt tích hợp.

1. Tạo token riêng bằng `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
2. Đặt `TESTING_CONSOLE_ENABLED=true` và `TESTING_CONSOLE_TOKEN` trong cấu hình backend của môi trường QA. Có thể đổi `TESTING_CONSOLE_DIR` để đặt lịch sử trong một thư mục riêng có quyền ghi.
3. Từ `backend/`, chạy `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. Mở `http://127.0.0.1:8000/internal/testing/ui`, dùng tên `qa` và token làm mật khẩu. Cổng qua mạng cần HTTPS và ranh giới truy cập của môi trường QA.

Đặt `TESTING_CONSOLE_ENABLED=false` rồi khởi động lại để bỏ đăng ký router. Khi staging ingress được bật, yêu cầu vẫn đi qua kiểm tra staging trước kiểm tra quyền QA. Frontend Proxy từ chối toàn bộ tiền tố `/internal/testing`.

Các API cùng tiền tố nhận `Authorization: Bearer <QA_TOKEN>` hoặc HTTP Basic. Khi gọi API ghi, gửi thêm `X-NutriPlan-Testing: 1`. Các endpoint gồm `registry`, `run`, `runs/{run_id}`, `runs/{run_id}/stream`, `runs/{run_id}/cancel`, `history`, `gate`, `evaluation` và `evaluation/recompute`.

**Đánh giá**, ngay dưới **Lịch sử kiểm thử**, đọc số liệu của bốn bộ A–D theo `run_id`. Mỗi bộ có cỡ mẫu, chi tiết nhóm mẫu, các chỉ số và ngưỡng. **Tính lại tổng hợp** tính lại CSV tổng hợp từ kết quả đã ghi. Để lấy số đo mới, chạy bộ đo tương ứng trên máy QA. [Hướng dẫn benchmark](../benchmarks/README.md)

## Kiểm thử và đọc kết quả

Chọn ô trong cây để xem lệnh đã đăng ký, chạy từng ô, nhóm, luồng hoặc toàn hệ thống. Phần tiến độ đếm các ô đã xử lý và cho phép hủy lượt đang chạy. Mỗi checkout dùng một lịch sử SQLite riêng, mặc định tại `tests/reports/testing-console/`, với 30 lượt gần nhất. Báo cáo lưu trạng thái, ca kiểm thử, vị trí mã rút gọn và thời gian. Tiến trình con dùng môi trường tối giản, thư mục tạm, giới hạn thời gian và ưu tiên thấp hơn. Console giữ nhật ký vòng đời và kết quả đã trích xuất, loại bỏ stdout/stderr thô.

**Bị chặn** nghĩa là runner thiếu tiền điều kiện. **Cảnh báo** cho biết lượt kiểm thử có kết quả một phần, chẳng hạn có ca bị bỏ qua. Panel chi tiết hiển thị lý do, bước cần làm và nhóm nguyên nhân. L1 là lỗi trong mã hoặc runner, L2 là thiếu điều kiện có thể bổ sung trong dự án, L3 là giới hạn của môi trường hay tài khoản bên ngoài.

| Ô | Điều kiện và phạm vi |
| --- | --- |
| `vision_local_yolo` | Chạy YOLO11m và FoodCNNv2 trên CPU với ảnh mẫu có sẵn trong `data/FE_images/` và MySQL tạm. Nếu thiếu tệp hoặc thư viện, panel nêu tên và cách bổ sung. |
| `backend_mysql`, `ai_contract_ci`, `vision_http_providers` | Runner tự bật ca model thật khi có cùng ảnh mẫu, checkpoint và thư viện Vision. Kiểm thử vòng đời Windows dùng PowerShell `RemoteSigned` ở tiến trình kiểm thử. |
| `e2e_browser` | Dùng Chromium và Vite preview với các fixture trình duyệt. Các ca dùng dịch vụ thật nằm trong ô `e2e_live`. |
| `e2e_live` | Dựng API, MySQL tạm và Vite preview trên loopback. Cần checkpoint VietFood, Chromium và `GROQ_API_KEY` trong `backend/.env`. Runner nhập danh mục và giao tiếp với Groq bằng dữ liệu tổng hợp. |
| `linux_image` | Dùng Docker Linux cục bộ để dựng ảnh API và mở MySQL 8.4 trong mạng riêng. Runner kiểm tra schema, staging gate, asset trong ảnh và readiness sau khi dừng database tạm. Nếu máy QA thiếu Docker Linux, dùng job `linux-image` trong CI. |

Với `VISION_PROVIDER=http`, đặt `VISION_HTTP_FALLBACK_LOCAL=true` nếu máy có checkpoint VietFood. Backend dùng model đã nạp tại máy khi dịch vụ Vision HTTP gặp lỗi và ghi `fallback_reason` trong log backend.

**LLM live smoke** trong nhóm **RAG & Guardrails** gửi một lời nhắc tổng hợp đến nhà cung cấp ưu tiên. Cổng ghi nguồn, model và thời gian phản hồi. Khi thiếu khóa API, ô báo **Bị chặn**. Lời gọi sinh nội dung chỉ chạy khi chọn ô hoặc chạy cả nhóm RAG & Guardrails. Lần đầu với Groq có thêm một yêu cầu đọc danh sách model.

Mở **Chạy Release Gate** để xem sáu bước từ cùng một lượt chạy.

| Bước | Bằng chứng đọc từ |
| --- | --- |
| Kiểm định dữ liệu và schema | `vietfood_kb.py validate` |
| Phân tích tĩnh backend | `ruff check backend/` |
| Kiểm thử AI và tính dinh dưỡng | `pytest ai/tests -q` |
| Hợp đồng Frontend và bản dựng | Test proxy, Node test và Vite build hiện có |
| Backend với MySQL dùng một lần | Migration và pytest qua `backend/scripts/test_isolated_mysql.py` |
| An toàn dữ kiện và dị nguyên | Test RAG/guardrail, bộ lọc dị nguyên của thực đơn |

## Thêm ô kiểm thử

Thêm một `TestNode` vào `backend/app/testing/registry.py`, đưa ID vào nhóm hoặc luồng tương ứng, và chọn lệnh có sẵn trong `execution.py`. Khai báo tầng, điều kiện và thời hạn theo test đang được tái sử dụng. Test có thao tác MySQL phải đi qua launcher MySQL dùng một lần.
