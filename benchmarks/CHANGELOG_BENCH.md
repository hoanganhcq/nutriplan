# Nhật ký thay đổi benchmark

## 16/12/2026 · VAnh, commit nền `986a59f` (Phase 6 & Benchmark A `v1`)

### 1. Bảng đối chiếu Trước → Sau (Phase 6 trên cùng tập đóng băng `v1`)

| Bộ | Chỉ số | Trước (Baseline `v1` / Pilot) | Sau (Phase 6 / Full `v1`) | Thay đổi code / tập dữ liệu |
| --- | --- | --- | --- | --- |
| **A · Vision** | Tập chuẩn & Phủ lớp | `pilot-v1`: 38 ảnh (76 vùng), 21/57 lớp | **`v1`: 144 ảnh (288 vùng), 32/57 lớp** | Mở rộng thu thập & kiểm duyệt thủ công 1.297 ứng viên CC0/CC-BY/CC-BY-SA, lưu trữ `pilot-v1` vào `.dev-logs/archive-pilot-v1/`, đóng băng `v1` trước khi đo `benchA_v1_run1`. |
| **A · Vision** | `A-01` mAP@0.5 (lớp có mẫu) | 50,65% (`benchA_pilot1`, 21 lớp) | **38,06%** (`benchA_v1_run1`, 32 lớp) | Bổ sung nhiều món Việt & lớp lệch miền (`Ca` tẩm bột 2,97%, `Canh` Âu 0%, `Thit ga` 11,29%); món Việt đặc trưng giữ cao (`Banh xeo` 95,05%, `Bo kho` 75,25%, `Bun bo Hue` 75,25%, `Cha gio` 69,87%). |
| **A · Vision** | `A-05` Top-1 (matched IoU≥0.5) | 81,58% (`n=38`) | **78,51%** (`n=121`, **PASS ≥ 75%**) | Giữ ổn định khi tăng gấp 3 lần số vùng khớp. |
| **A · Vision** | `A-09` Recall dị nguyên | 44,44% (`24/54`, FAIL) | **37,64%** (`67/178`, FAIL) | Phản ánh trung thực ngưỡng tin cậy production `0.6494` + lệch miền cá chiên/canh. Không hạ ngưỡng trái hợp đồng test. |
| **A · Vision** | `A-12` / `A-15` (cân thật) | `INSUFFICIENT` (`n=0`) | **`INSUFFICIENT` (`n=0`)** | Giữ trung thực tuyệt đối; ước lượng proxy báo cáo riêng và giữ sẵn `A_weighing_protocol.csv` (40 món). |
| **B · RAG/LLM** | Mở rộng đa dạng `v1` → `v2` | `v1` (130 ca có sẵn tag bệnh/dị ứng): nhiều chỉ số bão hòa 100% | **`v2` (200 ca, 14 lát cắt, `benchB_v2_diverse`)**: `B-01` 69,69%, `B-02` 80,72%, `B-03` 90,15%, `B-04` MRR 0,9015, `B-05` nDCG 0,8293, `B-07` Noise 6,5%, `B-08` 91,12%, `B-10` OOS 77,27% | Thêm 70 kịch bản thực tế (`free_text_unstructured` 20 ca, `multi_morbidity_overload` 15 ca, `subtle_hidden_trap` 15 ca, `borderline_oos_clinical` 12 ca, `noisy_mixed_intent` 8 ca) để bộc lộ trung thực khoảng trống NLP tự do & cắt ngưỡng `k=6`. Lưu trữ `v1` tại `.dev-logs/archive-benchB-v1/`. |
| **C · Menu** | `C-03` Vi phạm ngưỡng bệnh lý | 3 vi phạm (`C-129`, `C-136`, FAIL) | **0 vi phạm (PASS)** (`benchC_v1_phase6_v2`) | Sửa `backend/app/services/household_meal_service.py`: áp dụng trần `HEALTH_RULE` theo bữa (`_meal_upper_limits`, `_scaled_grams_for_profile`, `_meal_rule_violations`). |
| **C · Menu** | `C-01` Đạt ràng buộc cứng | 98,37% (`181/184`) | **99,46% (`183/184`)** | Chỉ còn 1 ca `C-123` (yêu cầu `texture=liquid` cho bữa trưa trong khi `food_attributes.json` có 0 món `liquid` gán `lunch`). |
| **C · Menu** | `C-10` Hộ gia đình đa thành viên | 87,50% (`21/24`) | **95,83% (`23/24`)** | Hết vi phạm dinh dưỡng trên bữa chung gia đình. |
| **C · Menu** | `C-12` Độ nhạy khẩu vị | 18,75% (`3/16`) | **75,00% (`12/16`)** | Sửa `backend/app/services/menu_plan_service.py`: đọc cột DB `preferences`, bổ sung `already_has_taste` và áp lực natri chung (`rule_pressure`). Đạt 12/12 (100%) các ca có món an toàn dị ứng trong KB; 4 ca `sour` còn lại đi kèm dị ứng `milk`/`soy` mà KB chưa xác minh `absent_in_recipe` cho món chính vị chua. |
| **D · E2E** | `D-11` Nhãn ước lượng `isEstimate` | 0,0% (`0/57`, FAIL) | **100,0% (`57/57`, PASS)** (`benchD_v1_phase6`) | Sửa `backend/app/services/meal_service.py` `detail()`: trả `"isEstimate": any(...) or bool(recognition)` khi vừa hoàn tất `/meals/analyze` chưa chốt món. |
| **D · E2E** | `D-04` Tỷ lệ thành công E2E | 71,57% (`141/197`) | **100,0% (`197/197`, 200/200 ca chạy được)** | Khắc phục dứt điểm toàn bộ 57 lỗi thiếu `isEstimate`; 12/12 kiểm tra bảo mật PASS; `D-01` P95 = 2.358,62 ms (< 6.000 ms PASS). |

### 2. Lịch sử phương pháp nền (16/12/2026)

- `benchA_pilot1` (38 ảnh) là lượt pilot ban đầu; toàn bộ artifact pilot được lưu trữ nguyên vẹn tại `.dev-logs/archive-pilot-v1/` trước khi đóng băng bản đầy đủ `v1` (144 ảnh) cho `benchA_v1_run1`.
- `benchC_v1_run1` → `benchC_v1_verified` → `benchC_v1_phase6` → `benchC_v1_phase6_v2`: chuyển sang chạy trên MySQL cô lập qua dịch vụ công khai (`generate` & `suggest`) và đối chiếu bằng `verifier.py` độc lập đọc trực tiếp KB & `rules.seed.json`.
- `benchD_v1_run1` → `benchD_v1_checked` → `benchD_v1_phase6`: mở rộng đủ bước chức năng, chấm DTO theo schema, đo 50 lượt warm + 1 warmup cho mỗi luồng F1/F2/F3 trên HTTP & MySQL cô lập.

[Nhật ký lượt chạy](common/run_log.csv) · [Bảng đầy đủ](summary/metrics_report.csv) · [Release Gate](summary/release_gate.csv)
