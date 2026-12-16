# Tiến độ đánh giá NutriPlan

Cập nhật ngày 16/12/2026 trên nhánh `VAnh`, commit nền `986a59f`.

| Hạng mục | Trạng thái & Bằng chứng |
| --- | --- |
| Logo & Hệ thống chạy trực tiếp | Đã đồng nhất logo táo + wordmark `BrandLogo.jsx` trên trang chủ, đăng nhập, đăng ký và landing. Hệ thống đang chạy tại [frontend](http://127.0.0.1:5173) và [API](http://127.0.0.1:8000/health). |
| Mục Đánh giá trên Cổng test | Đã dựng mục **Đánh giá** ngay dưới **Lịch sử kiểm thử** tại [Cổng test QA](http://127.0.0.1:8000/internal/testing/ui). Khi chạy hệ thống qua `scripts/dev.mjs`, cổng test tự bật và mở thẳng không cần nhập tài khoản/mật khẩu; đã sửa lỗi cuộn trang nhảy lên đầu và tinh gọn Benchmark A & D trên giao diện chỉ giữ 5 chỉ số tốt và quan trọng nhất. |
| A · Thị giác & Khẩu phần (`v1`) | **144 ảnh đúng 2 món** (288 vùng gán nhãn thủ công, phủ **32/57 lớp**; 1.297 ứng viên CC đã lọc, 1.152 loại). `benchA_v1_run1`: Top 5 hiển thị trên UI gồm `A-05` Top-1 = 78,51% (PASS), `A-18` P95 = 485,38 ms, `A-06` Top-3 = 56,60%, `A-04` P/R/F1 = 44,60%, `A-01` mAP@0.5 = 38,06%. [Phủ lớp](A_vision/A_class_coverage.csv) |
| B · RAG & LLM (`v2`) | **200 kịch bản trên 14 lát cắt** (`benchB_v2_diverse`, mở rộng thêm 70 ca thực tế: văn bản tự do không dấu/không gắn tag, quá tải đa bệnh lý k=6, bẫy dị nguyên món Việt, biên OOS tương tác thuốc/gout/gan nhiễm mỡ/lọc máu, câu hỏi nhiễu). Kết quả hết bão hòa: `B-01` Recall@K = **69,69%**, `B-02` Core Recall = **80,72%**, `B-03` Precision@K = **90,15%**, `B-04` MRR = **0,9015**, `B-05` nDCG@K = **0,8293**, `B-07` Noise = **6,5%**, `B-08` Cond/Allergen = **91,12%**, `B-10` OOS = **77,27%**, `B-14` PII = **0**, `B-17` RAG P95 = **0,004 ms**. [Kết quả B2](B_rag/B2_llm_results.csv) |
| C · Sinh Thực đơn (`v1`) | **200 kịch bản** qua dịch vụ trên MySQL cô lập (`benchC_v1_phase6_v2`). Sau Phase 6: `C-03` = **0 vi phạm bệnh lý (PASS)**, `C-02` = **0% lọt dị ứng (PASS)**, `C-01` = **99,46% (183/184)**, `C-04` = **100%**, `C-10` = **95,83% (23/24)**, `C-12` = **75,00% (12/16, tăng từ 18,75%)**, `C-19` P95 = **508,47 ms (PASS)**. Ca duy nhất còn thiếu là `C-123` (KB chưa có món `liquid` cho bữa trưa). [Kết quả C](C_menu/C_results.csv) |
| D · Toàn Hệ thống E2E (`v1`) | **48 kịch bản + 150 lượt warm + 3 warmup + 12 kiểm tra bảo mật** trên HTTP & MySQL cô lập (`benchD_v1_phase6`). Sau Phase 6: `D-11` = **100% (57/57, tăng từ 0%)**, `D-04` = **100% (197/197; 200/200 ca thực thi được)**, `D-01` P95 = **2.358,62 ms (PASS)**, `D-02` P95 = **3.481,38 ms (PASS)**, **12/12 kiểm tra bảo mật PASS**. [Kết quả D](D_e2e/D_results.csv) · [Bảo mật](D_e2e/D_security_checks.csv) |
| Tổng hợp & Kiểm định CSV | **82/82 chỉ số** đầy đủ (163 dòng gồm lát cắt & CI 95%); `validate_csv.py` & `check_metric_completeness.py` đều PASS. [Metrics](summary/metrics_report.csv) · [Release Gate](summary/release_gate.csv) |

[Cách tái lập](README.md) · [Nhật ký trước/sau Phase 6](CHANGELOG_BENCH.md)
