# Bộ đánh giá NutriPlan

Mở **Đánh giá** ngay dưới **Lịch sử kiểm thử** ở [cổng test QA](http://127.0.0.1:8000/internal/testing/ui). Nút **Tính lại tổng hợp** đọc lại kết quả đã lưu. Các runner bên dưới tạo số đo mới. [Thiết lập cổng test](../docs/testing_console.md)

| Bộ | Tập đầu vào | Phạm vi |
| --- | --- | --- |
| A · Vision | `v1`, 144 ảnh và 288 vùng gán nhãn | 2 món tách biệt thuộc 57 lớp trong mỗi ảnh (đạt chuẩn 140–160 ảnh). Phủ 32/57 lớp model; bản pilot 38 ảnh được lưu trữ riêng. |
| B · RAG và LLM | `v1`, 130 kịch bản | Truy xuất và payload từ KB. B2 có 32 phản hồi Groq thật trong 45 lượt gọi, thêm 6 ca kiểm tra guardrail độc lập. |
| C · Thực đơn | `v1`, 200 kịch bản | Thực đơn một ngày, bữa gia đình, ca bất khả thi, khóa, đổi món và sinh lại. Verifier đọc KB và quy tắc sức khỏe từ nguồn dữ liệu. |
| D · E2E | `v1`, 48 kịch bản | F1 nhận ảnh đến nhật ký. F2 thực đơn đến chỉnh sửa và xuất PDF. F3 giải thích đánh giá. Mỗi luồng có 50 lượt warm, với kết quả theo từng bước. |

## Báo cáo và tệp nguồn

```text
benchmarks/
  A_vision/  A_golden.csv, A_instances_gt.csv, A_image_manifest.csv,
             A_class_coverage.csv, A_weighing_protocol.csv, ATTRIBUTION.md,
             A_results*.csv, A_class_ap.csv, A_confusion_top10.csv, images/, labels_yolo/
  B_rag/     B_golden.csv, B_results.csv, B2_llm_results.csv
  C_menu/    C_scenarios.csv, C_results.csv, C_results_items.csv, verifier.py
  D_e2e/     D_scenarios.csv, D_results.csv, D_results_steps.csv, D_security_checks.csv
  common/    thresholds.csv, metrics_catalog.csv, freeze_manifest.json, run_log.csv
  summary/   metrics_report.csv, summary_metrics.csv, release_gate.csv
```

- [Bảng 82 chỉ số và ngưỡng](summary/metrics_report.csv) nối số đo chính, cỡ mẫu, nguồn ngưỡng, kết luận và ghi chú. [Các lát cắt và khoảng tin cậy](summary/summary_metrics.csv) ghi mẫu số theo từng phép đo, ví dụ mAP dùng số lớp có ảnh còn độ chính xác theo món dùng số vùng.
- [Release Gate](summary/release_gate.csv) yêu cầu mọi tiêu chí bắt buộc đều đạt. Một thất bại bắt buộc làm gate thất bại. Ngưỡng đề xuất chỉ hiện để tham khảo. Ngưỡng có nguồn người dùng, tài liệu kiến trúc hoặc đề xuất, lưu trong [thresholds.csv](common/thresholds.csv).
- [Nhật ký chạy](common/run_log.csv) lưu mã lượt, phiên bản dữ liệu, commit nền, thời gian và model. [Nhật ký thay đổi](CHANGELOG_BENCH.md) ghi các thay đổi về phương pháp và kết quả trước/sau. [Hướng dẫn Google Sheets](SHEETS_SETUP.md) có công thức đối chiếu CSV.

## Phương pháp và giới hạn

**A.** Dùng [model config](../ai/models/vietfood/config.json) và [bảng ánh xạ KB](../data/knowledge_base/vietfood/data/model_mapping.json) để xác định 57 lớp. Cơm trắng, bánh mì và đĩa rau ăn kèm đáng kể được tính là món riêng nếu hiện rõ thành phần. Nước chấm, đồ uống và trang trí nhỏ được coi là vật phụ. Loại ảnh có thêm món hoặc món hỗn hợp không tách được. `object_size=small` khi một trong hai hộp chiếm dưới 10% diện tích ảnh. Hộp gán thủ công trên ảnh thu nhỏ, tọa độ chuẩn hóa và bản YOLO cùng đi kèm ảnh. Có **144 ảnh** `v1` (27 cặp `dry+soup`, 117 cặp `dry+dry`) được chọn từ **1.297 ứng viên** Wikimedia Commons/Openverse (1.152 bị loại, 1 chờ duyệt). Tập ảnh đã chọn được so SHA-256 và dHash với ảnh mẫu repo cùng dữ liệu học cục bộ. `leakage_check=not_possible` ghi việc thiếu bản huấn luyện và validation gốc của model. Cỡ mẫu nhỏ nhất theo lớp là 3, hoặc 8 nếu KB gắn dị nguyên (32/57 lớp có ảnh, 47 lớp còn dưới mức chuẩn). [Phủ lớp](A_vision/A_class_coverage.csv) · [Nguồn và giấy phép](A_vision/ATTRIBUTION.md)

**A · Khẩu phần.** Gram tham chiếu theo KB tạo các hàng `proxy_reference_estimate`. Chỉ dùng `weighed` hoặc `source_stated` cho A-12 và A-15 chính thức. Có 40 phần trong quy trình cân. Khi bổ sung, lưu bản golden `v2` mới theo phiên bản và giữ nguyên hash `v1`. Chuyên gia nên kiểm tra ngẫu nhiên 15–20% (~22–30 ảnh `v1`) cùng hộp và nhãn. [Hướng dẫn cân](A_vision/A_weighing_protocol.md) · [Phiếu ghi 40 phần](A_vision/A_weighing_protocol.csv)

**B.** Golden lấy chunk đích từ thuộc tính bệnh, dị nguyên, loại chunk và các quan hệ của chỉ mục KB. Mẫu âm tính và ngoài phạm vi có cách chấm riêng. B2 ghi provider theo log của lượt gọi. Các probe guardrail và lượt fallback có trạng thái riêng. Kết quả là trên các kịch bản tổng hợp trong benchmark. [An toàn câu trả lời và độ trễ](B_rag/B2_llm_results.csv)

**C.** Runner dùng dịch vụ sinh thực đơn và gợi ý bữa gia đình qua MySQL tạm. Hồ sơ, khẩu vị và seed lấy từ kịch bản đã đóng băng. Verifier độc lập đọc `nutrition.csv`, `food_attributes.json`, `food_allergens.csv` và `rules.seed.json`. Bộ C đo lựa chọn thực đơn của hệ thống trên các hồ sơ tổng hợp. Phép đo hộ gia đình sử dụng các quy tắc có phạm vi bữa. [Lượt đo thực đơn](C_menu/C_results.csv)

**D.** Runner khởi động HTTP thật và MySQL tạm trên loopback. Lượt warm chạy lại một kịch bản chức năng của mỗi luồng. F1 lặp với ảnh `v1` A-001 khi ảnh có sẵn. F1 và F3 gọi LLM theo nhịp cài đặt, đồng thời ghi riêng `llm`, `kb_fallback` và `none`. `warmup` là lượt thử đầu sau khi server đã sẵn sàng. Kiểm tra bảo mật gồm bản build, xác thực, consent và ranh giới cổng test. Bằng chứng phạm vi của các check, chỉ số khởi động lạnh, telemetry và các ca chưa mô phỏng nằm trong phần ghi chú của báo cáo. [Từng bước](D_e2e/D_results_steps.csv) · [Kiểm tra bảo mật](D_e2e/D_security_checks.csv)

## Chạy lại

Từ gốc repo, dùng Python của backend đã cài thư viện. C và D cần `mysqld` cài trên máy. Chuẩn bị `frontend/dist` bằng `npm run build` trong `frontend/` để kiểm tra bundle của D. Lượt B2 và D có LLM thật cần provider được cấu hình trong backend. Sử dụng mã khác cho mỗi lượt mới.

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

Giữ cùng seed, bộ lọc và giới hạn mẫu khi tiếp tục một lượt với `--resume`. `compute_summary.py` nhận `--run-a`, `--run-b`, `--run-c`, `--run-d` để chọn lượt lịch sử. Các CSV kết quả ghi thêm theo `run_id`. Giữ nguyên dữ liệu đầu vào đã đóng băng để so sánh. Trên Linux, thay `$py` bằng Python của môi trường backend. CI chỉ xác nhận cấu trúc, provenance hash và đủ 82 chỉ số đã ghi.
