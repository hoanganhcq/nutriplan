# Cổng kiểm thử NutriPlan

Cổng được phục vụ trực tiếp bởi FastAPI tại `/internal/testing/ui`. Cây thành phần lấy từ [registry của backend](../backend/app/testing/registry.py). Các mục trình duyệt, bản dựng và proxy báo kết quả tại cùng cổng.

## Bật và đăng nhập

Chạy trên checkout mã nguồn dành cho QA với các phụ thuộc dev của backend. Để chạy nhóm Frontend cần cài dependencies trong `frontend/` và Chromium cho Playwright. Các ca tích hợp cần `mysqld` trên `PATH` để launcher của dự án tự tạo một MySQL mới.

1. Tạo token riêng bằng `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
2. Đặt `TESTING_CONSOLE_ENABLED=true` và `TESTING_CONSOLE_TOKEN` trong cấu hình backend của môi trường QA. Có thể đổi `TESTING_CONSOLE_DIR` để đặt lịch sử trong một thư mục riêng có quyền ghi.
3. Từ `backend/`, chạy `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. Mở `http://127.0.0.1:8000/internal/testing/ui`, dùng tên `qa` và token làm mật khẩu. Cổng qua mạng cần HTTPS và ranh giới truy cập của môi trường QA.

Đặt `TESTING_CONSOLE_ENABLED=false` rồi khởi động lại để bỏ đăng ký router. Khi staging ingress được bật, yêu cầu vẫn đi qua kiểm tra staging trước kiểm tra quyền QA. Frontend Proxy từ chối toàn bộ tiền tố `/internal/testing`.

Các API cùng tiền tố nhận `Authorization: Bearer <QA_TOKEN>` hoặc HTTP Basic. Khi gọi API ghi, gửi thêm `X-NutriPlan-Testing: 1`. Các endpoint gồm `registry`, `run`, `runs/{run_id}`, `runs/{run_id}/stream`, `runs/{run_id}/cancel`, `history`, `benchmarks/{id}/latest` và `gate`.

## Kiểm thử và đọc kết quả

Chọn ô trong cây để xem lệnh đã đăng ký, chạy từng ô, nhóm, luồng hoặc toàn hệ thống. Phần tiến độ đếm các ô đã xử lý và cho phép hủy lượt đang chạy. Mỗi checkout dùng một lịch sử SQLite riêng, mặc định tại `tests/reports/testing-console/`, với 30 lượt gần nhất. Báo cáo lưu trạng thái, ca kiểm thử, vị trí mã rút gọn và thời gian. Tiến trình con dùng môi trường tối giản, thư mục tạm, giới hạn thời gian và ưu tiên thấp hơn. Console giữ nhật ký vòng đời và kết quả đã trích xuất, loại bỏ stdout/stderr thô.

**Bị chặn** nghĩa là thiếu một điều kiện như `mysqld`, checkpoint, tập vàng hoặc runner đã có. **Bỏ qua** nghĩa là bộ test đã báo skip. **Cảnh báo** biểu thị kết quả một phần. Kiểm thử fixture chỉ xác nhận hành vi fixture. Ảnh Docker CI và browser E2E có dịch vụ thật hiện yêu cầu bằng chứng từ môi trường được cô lập riêng.

Release Gate hiển thị sáu bước trong `testing_and_benchmark_architecture.md`. Mở một lượt **Chạy Release Gate** để xem kết quả trên cùng lượt chạy.

| Bước | Bằng chứng đọc từ |
| --- | --- |
| Kiểm định dữ liệu và schema | `vietfood_kb.py validate` |
| Phân tích tĩnh backend | `ruff check backend/` |
| Kiểm thử AI và tính dinh dưỡng | `pytest ai/tests -q` |
| Hợp đồng Frontend và bản dựng | Node test và Vite build hiện có |
| Backend với MySQL dùng một lần | `backend/scripts/test_isolated_mysql.py` |
| Stress thực đơn và Benchmark ngoại tuyến | `scratch/stress_test_menus.py` và Benchmark A/B khi có runner chuẩn |

Benchmark A/B/C hiển thị ngưỡng trong tài liệu kiến trúc và trạng thái thiếu runner khi chưa có tập đo tương ứng. Báo cáo detector và FoodCNN đã lưu được đánh dấu là số liệu lưu trữ, với tên chỉ số gốc. Benchmark D dùng kết quả proxy, migration MySQL và các số liệu tổng hợp trong `dataset_card.json`. Phân bố provider là ảnh chụp hiện tại, có thể so sánh với các lượt D đã lưu khi có nhiều lần đo. Cổng chỉ đánh dấu đạt một ngưỡng khi có số đo đúng định nghĩa.

## Thêm ô kiểm thử hoặc tập vàng

Thêm một `TestNode` vào `backend/app/testing/registry.py`, đưa ID vào nhóm hoặc luồng tương ứng, và chọn lệnh có sẵn trong `execution.py`. Khai báo tầng, điều kiện và thời hạn theo test đang được tái sử dụng. Test có thao tác MySQL phải đi qua launcher MySQL dùng một lần.

Đối với bộ duyệt ảnh VietFood, bổ sung các ca đã được phép sử dụng và kiểm chứng độc lập theo [hướng dẫn tập vàng](../data/continuous_learning/README.md). Dùng `cases.json` với ảnh và nhãn nội bộ cùng thư mục `review-gold`, rồi chọn ô **Tập vàng cho bộ duyệt ảnh** khi reviewer local ở cổng `8082` đã sẵn sàng. Ô này chạy evaluator đã có của VietFood và giữ các chỉ số theo cùng hợp đồng. Khi đội QA có runner A/B/C chuẩn, đăng ký nguồn kết quả cùng các ngưỡng đã được định nghĩa trong tài liệu kiến trúc.
