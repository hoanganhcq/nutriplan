# Tài liệu Đặc tả Yêu cầu, Nguyên tắc Thiết kế & Kiến trúc Hệ thống NutriPlan

Thư mục này chứa trọn bộ sản phẩm tài liệu đặc tả **Phạm vi (In/Out-of-scope)**, **11 Nguyên tắc Thiết kế (P1–P11)**, **56 Yêu cầu Chức năng (FR)**, **51 Yêu cầu Phi chức năng (NFR)**, **12 Sơ đồ Kiến trúc & Trình tự (H1–H12)**, **Ma trận Truy vết** và **Đối chiếu Độ lệch Kế hoạch ↔ Hiện trạng** cho dự án **NutriPlan** (Nhóm 10 – học phần *Tương tác Người – Máy, INT2041_1*, ĐHQGHN – Trường ĐH Công nghệ).

---

## 1. Cấu trúc thư mục

```text
docs/requirements_architecture/
├── NutriPlan_Requirements_Architecture.pdf   # Sản phẩm chính (51 trang A4 dọc/ngang, có mục lục số trang tự động)
├── README.md                                 # Hướng dẫn dựng lại PDF và chỉnh sửa sơ đồ
├── PROGRESS.md                               # Nhật ký tiến độ biên soạn & kiểm định
├── src/
│   ├── content_data.mjs                      # Nguồn dữ liệu có cấu trúc (DOC_META, P1–P11, Scope, 56 FR, 51 NFR, 11 độ lệch, metadata H1–H12)
│   ├── generate_diagrams.mjs                 # Sinh 12 sơ đồ SVG vector (1200×760) vào diagrams/src/ & diagrams/out/
│   ├── render_diagrams.mjs                   # Kết xuất 12 sơ đồ SVG sang PNG độ phân giải cao (2400×1520, scale 2×) để dán slide
│   ├── build_pdf.mjs                         # Dựng HTML + CSS → PDF 2 lượt (Pass 1 trích /Dests số trang thật; Pass 2 nhúng mục lục)
│   └── document.html                         # Tệp HTML trung gian tự sinh bởi build_pdf.mjs
├── diagrams/
│   ├── src/                                  # Mã nguồn vector H01..H12 (.svg)
│   └── out/                                  # Bộ tệp phát hành H01..H12 (.svg + .png 2× dùng cho slide thuyết trình)
└── inventory/
    ├── codebase_inventory.md                 # Bảng kiểm kê hiện trạng mã nguồn kèm bằng chứng
    ├── endpoints_inventory.csv               # Kiểm kê đầy đủ 79 endpoint API (70 ứng dụng + 9 QA nội bộ) trên 15 tệp router
    ├── tables_inventory.csv                  # Kiểm kê 23 bảng MySQL 8.4 + 2 kho SQLite 3 phụ trợ
    ├── env_vars_inventory.csv                # Kiểm kê 70 biến môi trường (CHỈ ghi tên biến, tuyệt đối không ghi giá trị bí mật)
    └── fr_nfr_traceability.csv               # Ma trận truy vết Yêu cầu gốc → Nguyên tắc → FR/NFR → Sơ đồ → Code → Test
```

---

## 2. Yêu cầu môi trường để dựng lại

- **Node.js ≥ 18** (script dùng ESM `.mjs`).
- **Playwright + Chromium** đã cài sẵn trong `frontend/node_modules` (các script tự `createRequire` từ `frontend/package.json`, không cần cài thêm gói ngoài).
- Font tiếng Việt đầy đủ dấu (`Segoe UI` / `Consolas` trên Windows; nếu dựng trên Linux cần cài thêm `fonts-noto` hoặc `fonts-dejavu` và cập nhật `font-family` nếu muốn).

---

## 3. Cách dựng lại toàn bộ sơ đồ và PDF

Chạy từ thư mục gốc của repo (`nutriplan/`):

### Windows PowerShell
```powershell
node docs/requirements_architecture/src/generate_diagrams.mjs; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
node docs/requirements_architecture/src/render_diagrams.mjs; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
node docs/requirements_architecture/src/build_pdf.mjs
```

### Bash / Linux / macOS
```bash
node docs/requirements_architecture/src/generate_diagrams.mjs \
  && node docs/requirements_architecture/src/render_diagrams.mjs \
  && node docs/requirements_architecture/src/build_pdf.mjs
```

Sau khi chạy xong:
- 12 sơ đồ `.svg` và `.png` (2400×1520 px) được cập nhật trong `docs/requirements_architecture/diagrams/out/`.
- `docs/requirements_architecture/NutriPlan_Requirements_Architecture.pdf` được dựng lại qua 2 lượt: Pass 1 ánh xạ chính xác toàn bộ 34 đích mục lục (`/Dests`), Pass 2 điền số trang thật vào **Mục lục**, **Danh mục Hình vẽ** và **Danh mục Bảng biểu**.

---

## 4. Hướng dẫn chỉnh sửa nội dung & sơ đồ

- **Sửa văn bản FR / NFR / Phạm vi / Nguyên tắc / Độ lệch / Thành viên nhóm:** sửa `src/content_data.mjs` (và `inventory/*.csv` nếu thay đổi API/CSDL/truy vết), sau đó chạy lại `build_pdf.mjs`.
- **Sửa bố cục trang, kiểu chữ, bảng hoặc chương giới thiệu/kết luận:** sửa `src/build_pdf.mjs`, sau đó chạy lại `build_pdf.mjs`.
- **Sửa sơ đồ kiến trúc H1–H12:** sửa tọa độ/nhãn tương ứng trong `src/generate_diagrams.mjs` (các hàm `buildH01()`..`buildH12()`), sau đó chạy đủ cả 3 lệnh (`generate_diagrams.mjs` → `render_diagrams.mjs` → `build_pdf.mjs`).
- **Quy ước an toàn khi cập nhật:** tuyệt đối không đưa API key, mật khẩu hay thông tin cá nhân thật vào tài liệu; chỉ cập nhật các chỉ số `Chưa đo` (T1, T2, T3 chuyên gia, SUS/NASA-TLX) khi có tệp kết quả đo thực tế và đường dẫn nguồn đối chiếu trong kho lưu trữ.

