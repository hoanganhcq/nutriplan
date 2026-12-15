# Học liên tục từ ảnh bữa ăn

## 1. Ghi nhận món bị bỏ sót

Người dùng khoanh một món trong ảnh, chọn món trong danh mục và xác nhận gram. FoodCNN có thể gợi ý gram từ vùng đã chọn. Người dùng có thể nhập gram ngay hoặc sửa gợi ý trước khi xác nhận. Vùng khoanh hiển thị trong phiên làm việc hiện tại. Tính năng này xử lý ảnh theo yêu cầu trong phiên và chưa thu nhận ảnh hoặc vùng khoanh làm dữ liệu huấn luyện.

## 2. Thu nhận dữ liệu có mục đích rõ ràng

Thêm tùy chọn chia sẻ dữ liệu huấn luyện riêng, mặc định tắt và có thể rút lại. Chỉ tạo bản ghi khi người dùng chủ động đồng ý và xác nhận món. Lưu ảnh hoặc vùng ảnh theo phạm vi đã đồng ý, tọa độ chuẩn hóa sau xoay EXIF, mã món, trạng thái sống/chín nếu người dùng biết, phiên bản model và nguồn của gram. Xác định thời hạn giữ dữ liệu và cơ chế xóa ảnh, nhãn cùng các bản xuất chưa dùng. Loại bỏ EXIF, định danh và thông tin hồ sơ sức khỏe khỏi dữ liệu đưa vào quy trình huấn luyện.

## 3. Kiểm tra trước khi đưa vào dữ liệu học

- Kiểm duyệt nhãn món và bounding box. Đánh dấu các ảnh chưa rà hết các món, vì món chưa gán nhãn có thể bị coi là nền khi train.
- Chuẩn hóa tên bằng mã lớp ổn định. Xem xét riêng món chưa có trong danh mục và nhãn sống/chín chưa rõ.
- Phân biệt gram cân thực tế, gram người dùng ước lượng và gram từ model. Chỉ dùng số gram cân thực tế cho phép đo sai số khẩu phần. Gợi ý của model và số đã được người dùng chấp nhận vẫn giữ nguồn gốc riêng.
- Giữ các góc chụp của cùng một bữa trong cùng một tập. Dò ảnh trùng và gần trùng trước khi chia train, validation và test.

## 4. Huấn luyện theo phiên bản

Gom các nhãn đã kiểm duyệt vào từng đợt và fine-tune cùng một phần dữ liệu gốc để theo dõi suy giảm ở các lớp cũ. So sánh model mới và model hiện hành trên cùng ảnh test, với confidence 0,65 và IoU tối thiểu 0,50. Báo cáo riêng ảnh nhiều món, lớp cũ, lớp mới và nhóm sống/chín có đủ nhãn. Mục tiêu là precision và recall đều trên 80% trên ảnh mâm cơm, đồng thời precision giữ mức của phiên bản hiện hành. Mỗi lần phát hành cần ghi lại dataset, checkpoint và kết quả kiểm tra để có thể quay về phiên bản trước.
