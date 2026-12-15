# Hướng dẫn Đo đạc & Benchmark Kỹ thuật NutriPlan (T1–T6)

Tài liệu này định nghĩa các chỉ số mục tiêu kỹ thuật **T1–T6**, quy trình đo trung thực và cách chạy bộ script benchmark đặt tại thư mục `benchmarks/` (tách biệt hoàn toàn khỏi Testing Console nội bộ).

## 1. Bảng mục tiêu kỹ thuật (T1–T6) & Giả định diễn giải

| # | Chỉ số | Mục tiêu | Giả định / Quy ước đo |
|---|---|---|---|
| **T1** | UC1 – Nhận diện món (**mAP@0.5**) | **≥ 80%** | Đo trên tập kiểm thử **giữ riêng (held-out)** có nhãn bounding box, chỉ gồm **57 lớp hỗ trợ** trong `ai/models/vietfood/config.json`, có kiểm tra chống rò rỉ (SHA-256) so với train/val. |
| **T2** | Sai số calo (**MAE %**) | **≤ 15–20%** (`≤ 15%` tốt; `≤ 20%` tối thiểu) | `MAE% = mean(\|kcal_dự_đoán − kcal_thật\| / kcal_thật) × 100` trên tập bữa ăn có khối lượng gram cân thật (`data/portion_ground_truth/`), tách nguồn lỗi nhận diện / khẩu phần / KB. |
| **T3** | Mức phù hợp khớp chuyên gia | **≥ 85–90%** (`≥ 90%` tốt; `≥ 85%` tối thiểu) | Bắt buộc do **chuyên gia dinh dưỡng thật** chấm trên `benchmarks/t3_expert_review_template.csv`. Chỉ số đối chiếu quy tắc KB tự động luôn gắn nhãn **`PROXY_KHONG_PHAI_CHUYEN_GIA`**. |
| **T4** | UC2 – Thực đơn thỏa ràng buộc cứng | **100%** trên kiểm thử tự động | 0% rò rỉ dị nguyên (`contains`/`possible`/`unknown` đều bị loại), đạt mọi `HEALTH_RULE` đang bật, calo trong ngưỡng, canh/súp `≤ 450 g`, không lặp món giữa trưa–tối, xử lý an toàn ca bất khả thi & xung đột hộ gia đình. |
| **T5** | Thời gian sinh thực đơn **1 ngày** | **P95 ≤ 3 giây** (báo thêm P50, max, cold) | Phạm vi là **thực đơn 1 ngày** (3 bữa), đo 1 lượt cold riêng + warm-up + tối thiểu **50 lượt** hồ sơ đa dạng (gồm đa bệnh + đa dị ứng). |
| **T6** | Chức năng chính chạy **E2E** | **P95 < 6 giây** qua HTTP thật | Tối thiểu **50 lượt** mỗi luồng chính (`Chụp → Vision → Xác nhận → Giải thích RAG+LLM` và `Lên thực đơn 1 ngày`), có phân rã từng khâu, giãn nhịp Groq để hạn chế 429, báo cáo rõ tỷ lệ fallback và **P95 riêng của request dùng LLM thật**. |

> **Bất biến an toàn không được nới lỏng:** Allergen Leakage = `0%`, Allergen-Critical Recall = `100%`, Guardrails chống bịa số liệu/chẩn đoán/chỉnh thuốc = `100%`, không lộ API key/PII, Frontend không chứa tham chiếu `/internal/testing`.

---

## 2. Cách chạy lại bộ đo đạc (`benchmarks/`)

Mọi lệnh đều ghi **nối tiếp (append-only)** vào các tệp CSV trong `benchmarks/` kèm `run_id`, `timestamp`, `commit`, `phase`, `model` và hỗ trợ `--seed`, `--limit`, `--resume` (không ghi đè kết quả cũ).

```powershell
# Chạy toàn bộ T1–T6 (yêu cầu Backend đang chạy tại http://127.0.0.1:8000)
.\backend\.venv\Scripts\python.exe benchmarks\run_benchmarks.py `
  --phase after --seed 2026 --limit 50 --groq-pace-s 5.5

# Chỉ chạy nhóm offline nhanh (T1_T2, T3 proxy, T4, T5)
.\backend\.venv\Scripts\python.exe benchmarks\run_benchmarks.py `
  --phase check --seed 2026 --limit 50 --only T1_T2 T3 T4 T5

# Tiếp tục lượt đo bị gián đoạn theo run_id cũ
.\backend\.venv\Scripts\python.exe benchmarks\run_benchmarks.py `
  --phase after --run-id <RUN_ID> --resume --only T6 --groq-pace-s 5.5
```

### Quy trình chấm T3 bởi chuyên gia thật
1. Mở [benchmarks/t3_expert_review_template.csv](../benchmarks/t3_expert_review_template.csv) (30 kịch bản phân tầng theo 4 bệnh lý, đa bệnh lý, 8 dị nguyên và ca thiếu số liệu).
2. Chuyên gia dinh dưỡng điền cột `expert_expected_assessment`, `expert_agrees_1_or_0` (`1` = đồng ý, `0` = không đồng ý), `expert_notes`, `reviewer_id`, `reviewed_at`.
3. Chạy lệnh tính điểm chính thức:
   ```powershell
   .\backend\.venv\Scripts\python.exe benchmarks\score_t3_expert.py
   ```

## 3. Các tệp dữ liệu kết quả (`benchmarks/`)
- `baseline_phase0_console.json`: ảnh chụp 31/31 ô Testing Console ở Pha 0 (trước chỉnh sửa).
- `t1_t2_vision_status.csv`: trạng thái kiểm tra tập kiểm thử giữ riêng & chống rò rỉ cho T1/T2.
- `t3_proxy_kb_alignment.csv`: chỉ số **proxy KB** (không thay thế chuyên gia).
- `t3_expert_review_template.csv`: mẫu đánh giá cho chuyên gia thật.
- `t4_hard_constraints.csv`: kết quả từng kịch bản ràng buộc cứng (100 kịch bản/lượt).
- `t5_menu_latency.csv`: độ trễ sinh thực đơn 1 ngày (cold + 50 lượt warm).
- `t6_e2e_latency.csv`: độ trễ E2E HTTP thật theo từng khâu + tỷ lệ LLM thật/fallback.

