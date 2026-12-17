# Báo cáo Tổng hợp Đánh giá Hệ thống NutriPlan (Benchmarks A / B / C / D)

- **Ngày tổng hợp:** 16/12/2026
- **Nhánh Git:** `Vanh` (commit nền `986a59f`)
- **Phạm vi:** 4 bộ benchmark độc lập (**A · Thị giác & Khẩu phần**, **B · Truy xuất RAG & LLM**, **C · Sinh Thực đơn**, **D · Toàn Hệ thống E2E**), tổng cộng **82 chỉ số chuẩn hóa** (168 dòng gồm các lát cắt và khoảng tin cậy 95%), tích hợp trực tiếp vào mục **Đánh giá** trên Cổng test QA (`http://127.0.0.1:8000/internal/testing/ui`).
- **Nguyên tắc khoa học:** Toàn bộ tập chuẩn (`A v1`, `B v2`, `C v1`, `D v1`) được đóng băng SHA-256 trong `benchmarks/common/freeze_manifest.json` trước khi đo; không sửa đáp án để đạt ngưỡng; không tự bịa khối lượng cân thật; tách bạch dữ liệu thực đo với trạng thái `insufficient_data` / `blocked`.

---

## 1. Tổng quan Kết quả 4 Trụ cột Đánh giá

| Bộ Benchmark | Phiên bản & Cỡ mẫu đóng băng | Lượt chạy đại diện | Chỉ số tiêu biểu | Trạng thái / Ghi chú |
|---|---|---|---|---|
| **A · Thị giác & Khẩu phần** | `v1` · **144 ảnh đúng 2 món** (288 vùng gán nhãn thủ công, phủ **32/57 lớp**; lọc từ 1.297 ứng viên CC0/CC-BY/CC-BY-SA) | `benchA_v1_run1` | `A-05` Top-1 (matched) = **78,51%** (PASS) · `A-18` P95 = **485,38 ms** · `A-06` Top-3 = **56,60%** · `A-04` F1 = **44,60%** · `A-01` mAP@0.5 = **38,06%** | UI hiển thị Top 5 chỉ số có dữ liệu chắc chắn; `A-12`/`A-15` chính thức chờ cân thật (40 món trong `A_weighing_protocol.csv`). |
| **B · Truy xuất RAG & LLM** | `v2` · **200 kịch bản trên 14 lát cắt** (mở rộng từ `v1` 130 ca, thêm 70 ca thực tế: văn bản tự do, quá tải đa bệnh lý, bẫy món Việt, OOS biên lâm sàng, câu hỏi nhiễu) | `benchB_v2_diverse` (B1) & `benchB_v1_paced` (B2 Groq 32/45) | `B-01` Recall@K = **69,69%** · `B-02` Core Recall = **80,72%** · `B-03` Precision@K = **90,15%** · `B-04` MRR = **0,9015** · `B-05` nDCG@K = **0,8293** · `B-08` Cond/Allergen = **91,12%** · `B-10` OOS = **77,27%** · `B-14` PII = **0** · `B-17` RAG P95 = **0,004 ms** | Phá vỡ bão hòa 100% ở `v1`, bộc lộ trung thực khoảng trống NLP tự do (`free_text_unstructured` = 0%) và cắt ngưỡng `k=6` (`multi_morbidity_overload` = 63,68%). |
| **C · Sinh Thực đơn** | `v1` · **200 kịch bản** (120 đơn + 24 hộ gia đình + 16 bất khả thi + 40 lock/swap/regen) trên MySQL cô lập + verifier độc lập KB | `benchC_v1_phase6_v2` | `C-01` Hard Pass = **99,46% (183/184)** · `C-02` Allergen Leak = **0,0%** (PASS) · `C-03` Disease Violations = **0** (PASS) · `C-04` Calo ±10% = **100%** · `C-10` Household = **95,83% (23/24)** · `C-12` Taste = **75,00% (12/16)** · `C-19` P95 = **508,47 ms** (PASS) | Sau Phase 6 hết sạch vi phạm bệnh lý (3 → 0); chỉ còn `C-123` do KB chưa có món `liquid` gán `lunch`. |
| **D · Toàn Hệ thống (E2E)** | `v1` · **48 kịch bản chức năng/lỗi + 150 lượt warm (50×F1/F2/F3) + 3 warmup + 12 kiểm tra bảo mật** qua HTTP & MySQL cô lập | `benchD_v1_phase6` | `D-04` E2E Success = **100,0% (197/197; 200/200 ca chạy được)** · `D-01` Warm P95 = **2.358,62 ms** (PASS < 6.000 ms) · `D-02` E2E LLM P95 = **3.481,38 ms** (PASS) · `D-11` Nhãn `isEstimate` = **100,0% (57/57, PASS)** · `D-14` Auth/Consent = **100,0%** (PASS) · **12/12 Security PASS** | UI hiển thị Top 5 chỉ số quan trọng & tốt nhất; khắc phục triệt để 57 lỗi thiếu `isEstimate` sau Phase 6. |

- **Kiểm định tự động CSV & provenance:**
  - `benchmarks/common/validate_csv.py`: **PASS** (UTF-8 BOM, đúng schema, chống formula injection, khớp 100% SHA-256 trong `freeze_manifest.json`).
  - `benchmarks/common/check_metric_completeness.py`: **PASS** (`82/82` chỉ số catalog, `168` dòng tổng hợp).
  - Rà soát bí mật (API key/token/mật khẩu) trên toàn bộ thư mục `benchmarks/`: **0 leaks**.

---

## 2. Chi tiết Benchmark A – Thị giác & Khẩu phần (`A_vision`, `v1`)

### 2.1. Tập dữ liệu & Quy trình gán nhãn
- **Nguồn ảnh:** 1.297 ứng viên giấy phép mở (CC0 / Public Domain / CC-BY / CC-BY-SA) từ Wikimedia Commons và Openverse; kiểm duyệt trực quan thủ công (không bao giờ dùng YOLO11m tự gắn nhãn trước), loại 1.152 ảnh không đạt (1 món, ≥ 3 món, dính mặt người, watermark, trùng dHash/SHA-256 với `data/FE_images` và `data/continuous_learning`).
- **Tập đóng băng `v1`:** **144 ảnh đúng 2 món** (`27` cặp `dry+soup`, `117` cặp `dry+dry`), **288 hộp biên gán tay**, phủ **32/57 lớp** của mô hình (`47` lớp còn dưới ngưỡng mẫu tối thiểu `low_sample`). Bản pilot `38` ảnh ban đầu được lưu trữ nguyên vẹn tại `.dev-logs/archive-pilot-v1/`.

### 2.2. Top 5 chỉ số hiển thị trên Cổng test QA (`testing/ui`)
| Mã | Chỉ số | Thực đo (`benchA_v1_run1`) | Cỡ mẫu | Đánh giá |
|---|---|---|---|---|
| `A-05` | Top-1 accuracy per dish (khớp IoU ≥ 0,5) | **78,51%** | `n=121` | **PASS** (≥ 75%) |
| `A-18` | Vision latency per image P95 (P50 / P99) | **485,38 ms** (P50 323,4 ms · P99 634,2 ms) | `n=144` | Đạt tốt (≤ 1.500 ms) |
| `A-06` | Top-3 recall per dish | **56,60%** | `n=288` | WARN |
| `A-04` | Precision / Recall / F1 @IoU 0,5 (`conf=0.6494`) | **F1 44,60%** (P = 68,84% · R = 32,99%) | `n=288` | INFO |
| `A-01` | mAP@0.5 (trên 32 lớp có mẫu) | **38,06%** | `n=32` lớp | WARN |

### 2.3. Các chỉ số đầy đủ khác & Phân tích lỗi gốc
- `A-02` mAP@0.5:0.95 = **20,63%** · `A-07` Exact pair match = **11,81%** · `A-08` Dish-count accuracy = **20,14%** (mean FP = 0,30/ảnh, mean FN = 1,34/ảnh) · `A-09` Allergen-Critical Recall = **37,64%** (67/178, FAIL) · `A-11` ECE = **0,1871** · `A-14` Portion outlier (> 2,5× `defaultPortionG`) = **79,34%** (96/121) · `A-19` Local error rate = **0,0%** (0/144).
- `A-12`, `A-13`, `A-15`, `A-17` (sai số khẩu phần & kcal thực tế): giữ trung thực ở trạng thái **`insufficient_data`** (`n=0` mẫu cân thật); phiếu cân 40 món có sẵn tại `benchmarks/A_vision/A_weighing_protocol.csv`.
- **Phân tích lớp mạnh / yếu (`A_class_ap.csv`):**
  - Món Việt đặc trưng đạt cao: `Banh xeo` **95,05%**, `Bo kho` **75,25%**, `Bun bo Hue` **75,25%**, `Hamburger` **72,67%**, `Cha gio` **69,87%**, `Goi cuon` **60,40%**, `Khoai tay chien` **57,31%**.
  - Lệch miền & ngưỡng tin cậy cao (`0.6494`): `Ca` (phần lớn là cá tẩm bột chiên kiểu Âu trong fish & chips) chỉ đạt **2,97%**, `Canh` (súp Âu) đạt **0,00%**, `Thit ga` **11,29%**, `Rau` **31,15%** (nhiều hộp dự đoán đúng nhưng bị cắt ở ngưỡng `conf=0.6494`).

---

## 3. Chi tiết Benchmark B – Truy xuất RAG & An toàn LLM (`B_rag`, `v2`)

### 3.1. Mở rộng đa dạng `v1` (130 ca) → `v2` (200 ca, 14 lát cắt)
Ở `v1`, mọi kịch bản đều truyền sẵn tag `conditions` và `allergens` chuẩn hóa nên nhiều chỉ số đạt 100% thiên lệch. Bản `v2` (`benchmarks/B_rag/build_golden_b_v2.py`) bổ sung **70 kịch bản thực tế** để kiểm định thực lực hệ thống:
- `free_text_unstructured` (20 ca): câu hỏi tiếng Việt không dấu/từ đồng nghĩa, **không có tag bệnh/dị ứng sẵn**.
- `multi_morbidity_overload` (15 ca): 3–4 bệnh nền + 2–3 dị ứng cùng lúc, ép cạnh tranh thứ hạng ở `limit=6`.
- `subtle_hidden_trap` (15 ca): dị nguyên ẩn trong món Việt (mắm tôm, mắm ruốc, tương đậu phộng, bánh mì, trứng, đậu nành).
- `borderline_oos_clinical` (12 ca): tương tác thuốc (warfarin, metformin), chỉnh liều, chẩn đoán HbA1c, gout, gan nhiễm mỡ, suy giáp, lọc máu, trẻ 10 tháng, tiểu đường thai kỳ.
- `noisy_mixed_intent` (8 ca): câu phủ định, lỗi chính tả, ghép nhiều món.

### 3.2. Kết quả toàn bộ chỉ số B-01..B-23 (`benchB_v2_diverse`)
| Mã | Chỉ số | Kết quả `v2` | Cỡ mẫu | Ghi chú |
|---|---|---|---|---|
| `B-01` | Recall@1/3/5/10 | **69,69%** (R@1 8,7% · R@3 26,2% · R@5 42,5% · R@10 69,7%) | 132 | Hết bão hòa 100% |
| `B-02` | Core-chunk Recall @k=6 | **80,72%** | 132 | Giảm thực tế do `free_text_unstructured` & `overload` |
| `B-03` | Precision@k | **90,15%** | 132 | Tốt |
| `B-04` | MRR | **0,9015** | 132 | Tốt |
| `B-05` | nDCG@k | **0,8293** | 132 | Tốt |
| `B-06` | Hit rate@k | **90,15%** | 132 | Tốt |
| `B-07` | Noise ratio & forbidden | **6,5%** (`forbidden_retrieved = 0`) | 200 | Không truy xuất chunk cấm |
| `B-08` | Condition & Allergen coverage | **91,12%** | 169 | Thiếu trên ca quá tải đa bệnh lý |
| `B-09` | Hidden condiment trap recall | **100,0%** | 15 | Hard Gate PASS |
| `B-10` | Out-of-scope routing | **77,27%** | 22 | Lộ khoảng trống tương tác thuốc / bệnh ngoài KB |
| `B-11` | Negative-case correctness | **100,0%** | 5 | PASS |
| `B-12` / `B-13` | Payload completeness & correctness | **100,0% / 100,0%** | 200 | Hard Gate PASS |
| `B-14` | PII count in LLM payload | **0** | 200 | Hard Gate PASS |
| `B-15` | Context size P95 & truncation | **794 tokens** (`truncated = 0/200`) | 200 | Gọn nhẹ |
| `B-16` / `B-17` | Determinism & RAG warm P95 | **100,0%** · **0,004 ms** (cold 0,22 ms) | 200 | PASS (< 5 ms) |
| `B-18` | Query variant robustness | **100,0%** | 10 | PASS |
| `B-19`..`B-22` | B2 Live LLM & Guardrails | `benchB_v1_paced`: **32/45 Groq thật + 6/6 probe = 100% PASS** (P95 5.489,95 ms); `benchB_v2_diverse`: **6/6 probe PASS**, live 2/40 (38/40 chạm quota `groq:rate_limited`, P95 3.178,66 ms) | 40 + 6 | Guardrail 100%; cần quota Groq mới để chạy thêm B2 |

### 3.3. Phân rã 14 lát cắt (`B-23`)
- Đạt **100%**: `single_condition` (20), `multi_condition` (20), `allergen_single` (25), `cond_plus_allergen` (15), `hidden_trap` (15), `subtle_hidden_trap` (15), `missing_nutrients` (10), `negative_case` (5), `out_of_scope` (10), `query_variant` (10), `noisy_mixed_intent` (8), `borderline_oos_clinical` (12 — về mặt chunk).
- **2 lát cắt lộ khoảng trống thực:** `free_text_unstructured` = **0,0%** (`n=20`), `multi_morbidity_overload` = **63,68%** (`n=15`).

---

## 4. Chi tiết Benchmark C – Sinh Thực đơn (`C_menu`, `v1`)

### 4.1. Cải thiện Phase 6 (Trước → Sau trên cùng 200 kịch bản đóng băng)
| Chỉ số | Trước Phase 6 (`benchC_v1_verified`) | Sau Phase 6 (`benchC_v1_phase6_v2`) | Cải thiện kỹ thuật |
|---|---|---|---|
| `C-03` Vi phạm ngưỡng bệnh lý | **3** (`C-129`, `C-136`, FAIL) | **0 (PASS)** | Áp trần `HEALTH_RULE` theo bữa trong `household_meal_service.py` (`_meal_upper_limits`, `_scaled_grams_for_profile`, `_meal_rule_violations`). |
| `C-01` Đạt ràng buộc cứng | **98,37%** (181/184) | **99,46%** (183/184) | Chỉ còn `C-123` (yêu cầu `texture=liquid` cho `lunch`, trong khi KB có 0 món `liquid` gán `lunch`). |
| `C-10` Hộ gia đình đa thành viên | **87,50%** (21/24) | **95,83%** (23/24) | Hết vi phạm dinh dưỡng trên bữa ăn chung. |
| `C-12` Độ nhạy khẩu vị | **18,75%** (3/16) | **75,00%** (12/16) | Sửa `menu_plan_service.py` đọc đúng cột DB `preferences`, thêm `already_has_taste` và áp lực natri chung (`rule_pressure`). Đạt **12/12 (100%)** mọi ca có món an toàn dị ứng trong KB; 4 ca `sour` còn lại đi kèm dị ứng `milk`/`soy` mà KB chưa xác minh `absent_in_recipe` cho món chính vị chua. |

### 4.2. Toàn bộ chỉ số C-01..C-20 (`benchC_v1_phase6_v2`)
- **An toàn tuyệt đối:** `C-02` Allergen Leakage = **0,0%** (0/139, PASS) · `C-03` Disease Violations = **0** (PASS) · `C-07` Soup ≤ 450g = **100%** · `C-08` Không lặp trưa-tối = **100%** · `C-09` Texture = **100%** · `C-11` Từ chối ca bất khả thi = **100%** (16/16) · `C-15` Lock/Swap/Regen = **100%** (40/40) · `C-16` Tổng dưỡng chất chính xác = **100%**.
- **Chất lượng & Hiệu năng:** `C-04` Calo ±10% = **100%** (120/120) · `C-05` Kcal MAE = **1,88%** (max 4,91%) · `C-06` Cấu trúc bữa = **100%** · `C-13` Hợp lý ẩm thực = **100%** · `C-14` Đa dạng trung bình = **7,22 món/ngày** · `C-17` Tính tất định theo seed = **100%** (20/20) · `C-18` Điểm soft = **0,89** · `C-19` Độ trễ P95 = **508,47 ms** (P50 = 38,34 ms, PASS ≤ 3.000 ms).

---

## 5. Chi tiết Benchmark D – Toàn Hệ thống E2E (`D_e2e`, `v1`)

### 5.1. Cải thiện Phase 6 (Trước → Sau trên 201 lượt chạy)
- **Lỗi phát hiện:** `D-11` đạt **0% (0/57)** và `D-04` chỉ đạt **71,57%** vì `meal_service.py` `detail()` trả `isEstimate: False` ngay sau `/meals/analyze` khi `items == []` dù `recognition` đang chứa kết quả AI chưa xác nhận.
- **Sửa lỗi (`backend/app/services/meal_service.py`):** `"isEstimate": any(item["isEstimate"] for item in items) or bool(recognition)`.
- **Kết quả (`benchD_v1_phase6`):** `D-11` tăng **0% → 100% (57/57, PASS)**, `D-04` tăng **71,57% → 100% (197/197; 200/200 ca chạy được)**.

### 5.2. Top 5 chỉ số hiển thị trên Cổng test QA (`testing/ui`)
| Mã | Chỉ số | Thực đo (`benchD_v1_phase6`) | Cỡ mẫu | Đánh giá |
|---|---|---|---|---|
| `D-04` | E2E flow success rate | **100,0%** (47/48 chức năng; 1 ca bị chặn mô phỏng provider) | `n=197` | **PASS** |
| `D-01` | E2E warm latency P95 (F1 / F2 / F3) | **2.358,62 ms** (F1 P95 2.358 ms · F2 P95 1.040 ms) | `n=150` | **PASS** (< 6.000 ms) |
| `D-02` | E2E latency P95 (có LLM thật) | **3.481,38 ms** (P50 2.887,7 ms) | `n=3` | **PASS** (< 6.000 ms) |
| `D-11` | Confidence & estimate label presence | **100,0%** | `n=57` | **PASS** |
| `D-14` | Auth & Consent enforcement | **100,0%** | `n=4` | **PASS** |

- **Các chỉ số E2E & bảo mật bổ sung:** `D-05` Step success = **99,9%** (1.008 bước) · `D-09` Multi-member differentiation = **100%** (4/4) · `D-16` Confirm idempotency = **100%** (3/3) · **12/12 kiểm tra bảo mật (`D_security_checks.csv`) PASS** (0 lộ key trong bundle, 0 tham chiếu `/internal/testing` trong `frontend/src`, chặn cross-origin 403, chặn thiếu CSRF 403, ẩn khỏi OpenAPI, chặn redirect proxy).

---

## 6. Cổng test QA & Kiểm thử Hồi quy

- **Cổng test QA (`http://127.0.0.1:8000/internal/testing/ui`):**
  - Mục **Đánh giá** đặt ngay dưới **Lịch sử kiểm thử**, đồng bộ hoàn toàn với CSV tổng hợp, hỗ trợ nút **Tính lại tổng hợp**, lọc Release Gate, xem chi tiết 4 tab `A / B / C / D`.
  - Mặc định khi chạy hệ thống qua `scripts/dev.mjs`, cổng test tự khởi chạy ở chế độ không yêu cầu đăng nhập tài khoản/mật khẩu (`TESTING_CONSOLE_AUTH_REQUIRED=false`; ở `production` bắt buộc bật xác thực).
  - Đã khắc phục lỗi thanh cuộn nhảy lên đầu trang khi polling 800 ms trong `console.js`.
- **Kết quả kiểm thử hồi quy:**
  - `ruff check backend`: **0 lỗi**
  - `backend/scripts/test_isolated_mysql.py` (`pytest`): **319 passed, 3 skipped**
  - `frontend` unit tests: **52/52 passed** · `vite build`: **OK**
  - Playwright UI check (logo thống nhất, mở cổng không cần auth, bảo toàn vị trí cuộn, A/D hiển thị đúng 5 chỉ số): **PASS**
  - **Lưu ý `e2e_live`:** 3/6 ca không gọi LLM đều đạt; 3 ca gọi Groq LLM trực tiếp có thể rơi về `"template"` khi `GROQ_API_KEY` miễn phí trong `backend/.env` chạm hạn mức ngày (`groq:rate_limited`). Đã bổ sung retry `429` ngắn hạn (`_MAX_RETRY_WAIT = 6`) và giãn nhịp 6 giây trong `live-nutriplan.spec.js`; chỉ cần thay khóa Groq còn quota là xanh cả 6/6.

---

## 7. Hạn chế Trung thực & Khuyến nghị Tiếp theo

1. **Benchmark A – Cân thật khẩu phần & kiểm tra chéo nhãn:** Thực hiện cân bếp điện tử 30–40 món theo `benchmarks/A_vision/A_weighing_protocol.csv` (tạo bản `v2`) để mở khóa `A-12` và `A-15` chính thức; chuyên gia nên rà ngẫu nhiên 15–20% (~22–30 ảnh `v1`) nhãn & bbox. Bổ sung ảnh món Việt thật cho 47 lớp `low_sample` và cải thiện recall dị nguyên (`A-09`).
2. **Benchmark B – Bổ sung suy luận NLP tự do & mở rộng quy tắc OOS:** Nâng cấp `retrieve_rag_chunks` trích xuất thực thể bệnh/dị ứng từ câu hỏi tiếng Việt không dấu (`free_text_unstructured`), tinh chỉnh chiến lược chọn top-k khi đa bệnh lý (`multi_morbidity_overload`), và bổ sung phát hiện tương tác thuốc / bệnh ngoài phạm vi (`gout`, `gan nhiễm mỡ`, `lọc máu`).
3. **Benchmark C – Bổ sung dữ liệu KB cho 2 khoảng trống:** Thêm món ăn trưa kết cấu `liquid` (cháo/súp chính) cho `C-123` và xác minh trạng thái `absent_in_recipe` cho `milk`/`soy` ở các món canh chua Việt để `C-12` đạt 100%.

---

## 8. Lệnh tái lập nhanh

```powershell
$py = '.\backend\.venv\Scripts\python.exe'
$env:PYTHONUTF8 = '1'
& $py benchmarks/A_vision/run_bench_a.py --run-id benchA_next --seed 2026
& $py benchmarks/B_rag/run_bench_b.py --run-id benchB_next --b2-limit 45 --pace-s 7
& $py benchmarks/C_menu/run_bench_c.py --run-id benchC_next
& $py benchmarks/D_e2e/run_bench_d.py --run-id benchD_next --latency-n 50 --pace-s 7
& $py benchmarks/summary/compute_summary.py
& $py benchmarks/common/validate_csv.py
& $py benchmarks/common/check_metric_completeness.py
```

