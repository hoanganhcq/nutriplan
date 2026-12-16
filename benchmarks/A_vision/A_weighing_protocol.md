# Quy trình cân thật khẩu phần (Benchmark A – Ground Truth `weighed`)

Để đánh giá chính thức chỉ số **A-12 (Portion MAE)** và **A-15 (Kcal MAE % – mục tiêu T2 ≤ 15–20%)**,
hệ thống yêu cầu ground truth **đã cân thật** (`portion_gt_source = weighed`), không dùng ước lượng mặc định.

## Các bước thực hiện (40 phần món đề xuất trong `A_weighing_protocol.csv`)
1. Đặt bát/đĩa rỗng lên cân bếp điện tử (độ chia 1 g), nhấn **TARE** về `0 g`.
2. Cho món ăn vào bát/đĩa và ghi **khối lượng ròng (g)** vào cột `weighed_g` (với món nước: cân tổng phần ăn gồm cái + nước dùng thường ăn).
3. Đặt **2 món thuộc 57 lớp** cùng nhau trên bàn, kèm **vật tham chiếu** (đũa/thìa 18 cm hoặc bát ăn cơm 11.5 cm).
4. Chụp ảnh bằng điện thoại ở góc chụp tự nhiên (`top_down` hoặc `angled` ~45°), tránh dính mặt người/thông tin cá nhân.
5. Lưu ảnh vào `benchmarks/A_vision/images_user_supplied/` và điền tên file vào cột `dish_photo_filename`.
6. Chạy lại `run_bench_a.py` và `compute_summary.py` với phiên bản `v2` (giữ nguyên bộ `v1` đã đóng băng).
