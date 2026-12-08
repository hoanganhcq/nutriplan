# Dữ liệu học liên tục VietFood

Nhóm có thể dùng ba thư mục nội bộ này để nộp cặp ảnh và nhãn YOLO, kiểm chứng
cổng LLM và chuẩn bị tập tham chiếu. Mỗi thành viên làm việc trong thư mục riêng
theo mã thành viên hoặc mã lô. Để chạy chung, đồng bộ dữ liệu qua thư mục riêng
đã được cấp quyền cho nhóm rồi dùng một worker đọc bản dữ liệu chung. Git lưu
cấu trúc và tệp mẫu. Ảnh, nhãn thật và đáp án kiểm chứng được loại khỏi Git.

| Thư mục | Công việc của nhóm |
| --- | --- |
| `incoming/images` và `incoming/labels` | Nộp ảnh đã được phép sử dụng và tệp nhãn có cùng đường dẫn tương đối. Ví dụ `images/nhom-a/anh-001.jpg` đi cùng `labels/nhom-a/anh-001.txt`. Hoàn tất cả hai tệp trước khi đưa vào. Worker phát hiện cặp mới tự động. |
| `reference/images` và `reference/labels` | Dùng ba nhóm `train`, `val`, `test` riêng. Một người khác soát lại nhãn và phạm vi khung. Đặt ảnh gần giống nhau hoặc cùng nguồn trong một nhóm duy nhất. Tập `test` được giữ cố định khi so sánh các trọng số. |
| `review-gold/images`, `review-gold/labels` và `review-gold/cases.json` | Kiểm tra LLM duyệt ảnh bằng bộ ảnh độc lập. Tạo `cases.json` từ [mẫu đáp án](review-gold/cases.example.json). Ghi đáp án `expected`, người thu thập, người kiểm chứng và lý do. Chỉ đưa ảnh chưa dùng ở `incoming` hoặc `reference` vào tập này. |

Mỗi dòng tệp nhãn là `class_id x_center y_center width height`. Các tọa độ và
kích thước được chuẩn hóa theo ảnh sau khi xoay đúng chiều, trong khoảng từ 0
đến 1. Dùng mã lớp từ [danh mục lớp VietFood](../../ai/models/vietfood/classes.json).
Vẽ một khung cho mỗi món nhận diện được trong phạm vi của danh mục lớp.

Với `review-gold`, kiểm chứng viên đánh dấu `true` khi ảnh phù hợp và mọi món có
lớp, khung đúng. Dùng `false` cho các ví dụ sai lớp, khung lệch, sót món hoặc ảnh
ngoài phạm vi. Tệp nhãn của ca `false` vẫn có cú pháp YOLO hợp lệ để đến được bước
LLM duyệt. Phép thử phát hành yêu cầu ít nhất 10 ảnh đúng và 10 ảnh sai độc lập.
Tệp mẫu chỉ minh họa cấu trúc. Điền các ca đã soát thực tế trước khi chạy kiểm định.

Chạy từ thư mục gốc dự án sau khi khởi động reviewer ở cổng `8082`.

```powershell
& backend/.venv/Scripts/python.exe -m ai.training.continuous_yolo review-eval data/continuous_learning/review-gold
& backend/.venv/Scripts/python.exe -m ai.training.continuous_yolo watch --review-gold data/continuous_learning/review-gold
& backend/.venv/Scripts/python.exe -m ai.training.continuous_yolo status
```

Các cặp bị từ chối có thể nộp lại với tệp nhãn đã sửa. Worker chỉ xóa bản sao
trong hàng đợi, còn tệp nguồn để nhóm kiểm tra lại. Nếu có hai người cùng thêm
ca kiểm chứng, phân công một người tổng hợp `cases.json` trước khi chạy đo để
tránh ghi đè. Xem [hướng dẫn chạy nền và phát hành](../../docs/deployment/storage-and-ai.md#triển-khai-vietfood-và-tự-phát-hành-checkpoint).

Khi cập nhật ảnh hoặc nhãn của một ca kiểm chứng, cập nhật dòng tương ứng trong
`cases.json`. Worker tự chạy lại kiểm định khi nội dung tệp này thay đổi.
