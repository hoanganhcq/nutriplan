# Tiến độ hoàn thiện Tài liệu Yêu cầu & Kiến trúc Hệ thống NutriPlan

- **Cập nhật lần cuối:** 2026-12-16
- **Trạng thái:** **HOÀN THÀNH & ĐÃ KIỂM ĐỊNH CHẤT LƯỢNG**
- **Sản phẩm chính:** `docs/requirements_architecture/NutriPlan_Requirements_Architecture.pdf` (**51 trang**)

## Danh mục công việc đã hoàn tất
- [x] **Pha 0–1 (Khảo sát & Kiểm kê mã nguồn):** Đối chiếu đề bài BTL 2026, Báo cáo tiến độ (10/2026), Chi tiết thay đổi, Báo cáo chọn mô hình Vision và mã nguồn nhánh `VAnh` (`986a59f`). Xuất đủ 5 tệp kiểm kê trong `inventory/`.
- [x] **Sửa sai lệch & đồng bộ số liệu với mã nguồn thực tế:**
  - Cập nhật số endpoint API từ `54` thành **`79`** (`70` ứng dụng + `9` Testing Console nội bộ) trên `15` tệp router (`16` `include_router`), khớp 100% với `endpoints_inventory.csv` và `backend/app/routers/*.py`.
  - Chỉnh chi tiết Hình 4 (`meals.py (22) · assess_exp (1)` và đủ đúng tên `14` tệp repository thực tế trong `backend/app/repositories/`).
  - Xác minh 4 MSSV (`24021396`, `24021372`, `24021379`, `24021513`) khớp `Bao_cao_tien_do.pdf`, 56 FR duy nhất, 51 NFR duy nhất, 0 bí mật/API key rò rỉ, số liệu T4/T5/T6/QA khớp JSON benchmark gốc.
- [x] **Sửa lỗi hiển thị PDF & Mục lục tự động:**
  - Sửa `extractDestinationPages()` trong `build_pdf.mjs` đọc đúng `/Dests` dictionary dạng PDF Name (`/sec-1 [...]`) của Chromium → điền chính xác **34/34 số trang thật** cho Mục lục, Danh mục Hình vẽ và Danh mục Bảng biểu.
  - Sửa `formatNfrStatusCell()` loại bỏ 15 badge NFR bị tràn/lặp đoạn chữ.
  - Cân chỉnh mật độ trang Mục lục để gom gọn Mục lục + Danh mục Hình + Danh mục Bảng + Hộp Tóm tắt vào trọn Trang 2 (loại trang lẻ thừa, tổng còn **51 trang** cân đối).
- [x] **Dựng & kiểm định hình học 12 sơ đồ (H1–H12):**
  - Tinh chỉnh nhãn cổng và nắn đường mũi tên trên H02, H04, H05, H06, H09 → đạt **12/12 sơ đồ `PASS` (0 lỗi chồng chữ, 0 tràn khung, 0 đường cắt qua chữ)** khi kiểm tra tự động bằng Playwright DOM bounding-box và kiểm tra trực quan từng ảnh đã nén (≤ 1200 px, JPEG ~70, < 160 KB).
  - Xuất đủ 12 cặp `.svg` + `.png` (2400×1520 px) vào `diagrams/out/` cho slide thuyết trình.
- [x] **Hoàn thiện bàn giao:** Viết `docs/requirements_architecture/README.md`, xác minh không sửa mã nguồn/dữ liệu/cấu hình của dự án và không lộ bí mật.
