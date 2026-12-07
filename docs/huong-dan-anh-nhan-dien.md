# Chụp ảnh để NutriPlan nhận diện món ăn

## Chọn ảnh

- Mỗi bữa tải tối đa 10 ảnh tĩnh định dạng JPEG, PNG hoặc WebP. Mỗi ảnh tối đa 8 MB. Model nhận ảnh tối đa 40 triệu pixel.
- Nếu cần nhiều ảnh, chụp các phần khác nhau của bữa. Cùng một món xuất hiện ở hai ảnh có thể bị cộng hai lần.
- Dùng ảnh chụp trực tiếp. Tránh ảnh ghép, ảnh chụp màn hình và bộ lọc làm đổi màu thực phẩm.

## Chụp để món dễ nhận diện

1. Lau ống kính, chọn nơi sáng đều và hạn chế bóng đổ. Chạm lấy nét vào món trước khi chụp.
2. Chụp từ trên xuống khi cần thấy từng đĩa trong mâm. Với món đựng trong tô sâu hoặc bị thành tô che, thử góc chụp xiên để thấy phần thức ăn.
3. Để mỗi món hiện rõ trong khung, hạn chế đĩa che nhau và tránh cắt mất món ở rìa ảnh. Nếu món quá nhỏ khi chụp cả mâm, đưa máy lại gần và chia bữa thành các ảnh có ít món hơn.
4. Khi có thể, tách nước chấm và món ăn kèm. Kiểm tra tên món và cách chế biến trên giao diện vì ảnh có thể chỉ cho thấy nhóm món, chẳng hạn «Rau» hoặc «Canh».

## Xử lý món bị bỏ sót

- Bấm **Khoanh món chưa nhận diện**, chọn hai góc đối diện sao cho vùng bao trọn một món và tránh đè lên đĩa bên cạnh. Trên bàn phím, dùng phím mũi tên và Enter.
- Chọn tên và cách chế biến đúng trong danh mục. Nhập lại khối lượng phần ăn được khi có thể cân hoặc khi chỉ ăn một phần đĩa. Ví dụ, nếu cân tôm cả vỏ, dùng khối lượng phần thực sự ăn được.
- Sau khi rà đủ món, bấm **Tính dinh dưỡng**. Muối, đường, dầu, nước dùng hoặc nước chấm đã dùng có thể không suy ra được từ ảnh.

## Thông số model đang dùng

VietFood xử lý chiều ảnh theo EXIF rồi chuyển sang RGB. Model nhận diện xử lý ảnh ở kích thước 640. Model khẩu phần lấy từng vùng từ ảnh gốc, nới 5% mỗi cạnh nếu còn trong ảnh và thu về 224 × 224. Khối lượng là giá trị gợi ý từ ảnh và cần xác nhận trước khi dùng tính dinh dưỡng. Các góc chụp ở trên là hướng dẫn thực hành, chưa có số liệu kiểm định so sánh hiệu năng theo góc chụp trong dự án.
