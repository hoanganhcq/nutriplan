# Học liên tục từ ảnh bữa ăn

## 1. Ghi nhận món bị bỏ sót

Người dùng khoanh một món trong ảnh, chọn món trong danh mục và lưu món. Backend đối chiếu ảnh với ảnh gốc của bản nháp và ghi nhãn vào hàng đợi cùng giao dịch lưu món. Bước thu thập và duyệt chạy ở backend, không có màn hình riêng.

## 2. Thu nhận dữ liệu có mục đích rõ ràng

Áp dụng schema bằng `python -m app.db.schema_admin --apply` từ thư mục `backend`.
Đặt `CONTINUOUS_LEARNING_ENABLED=true` trong `backend/.env` khi chạy thu thập với ảnh đã được phép dùng để phát triển mô hình. Mặc định phần thu thập tắt. Chạy reviewer đa phương thức `nutriplan-yolo-review` ở `127.0.0.1:8082` cùng môi trường mạng với backend theo [hướng dẫn chạy](../RUNNING.md).

## 3. Kiểm tra trước khi đưa vào dữ liệu học

Worker xuất nhãn vào `continue_learning_raw.csv` trước khi gửi ảnh và khung khoanh cho LLM. Khi LLM xác nhận cả tên món và vị trí khung, worker xuất dòng đã duyệt vào `continue_learning.csv` và lưu ảnh JPEG đã xoay đúng chiều, bỏ EXIF. Lỗi gọi LLM giữ nhãn ở trạng thái `pending` để thử lại. Nhãn bị từ chối giữ lý do trong CSV thô.

Hai tệp CSV UTF-8 và thư mục ảnh `region_images/` nằm trong `CONTINUOUS_LEARNING_DIR`, mặc định là `data/continuous_learning/vision_dataset` tính từ gốc dự án. Mỗi dòng ghi một khung, gồm mã món, tên món, chỉ số và kích thước ảnh, tọa độ chuẩn hóa `x_min`, `y_min`, `x_max`, `y_max`, khẩu phần xác nhận và kết quả duyệt. `image_relpath` trỏ tới JPEG đã duyệt và `image_sha256` dùng để nhóm các khung từ cùng ảnh. CSV không chứa mã tài khoản, thành viên hay bữa ăn.

Nhãn chỉ xác thực vùng đã khoanh, nên cần rà các món còn sót trước khi dùng ảnh cho huấn luyện bộ phát hiện. `confirmed_grams` là lượng người dùng xác nhận, có thể bao gồm ước lượng. Chỉ dùng số cân thực tế khi đo sai số khẩu phần.

## 4. Huấn luyện theo phiên bản

Gom các nhãn đã kiểm duyệt vào từng đợt và fine-tune cùng một phần dữ liệu gốc để theo dõi suy giảm ở các lớp cũ. So sánh model mới và model hiện hành trên cùng ảnh test, với confidence 0,65 và IoU tối thiểu 0,50. Báo cáo riêng ảnh nhiều món, lớp cũ, lớp mới và nhóm sống/chín có đủ nhãn. Mục tiêu là precision và recall đều trên 80% trên ảnh mâm cơm, đồng thời precision giữ mức của phiên bản hiện hành. Mỗi lần phát hành cần ghi lại dataset, checkpoint và kết quả kiểm tra để có thể quay về phiên bản trước.
