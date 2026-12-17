# Ghi chú cập nhật phần 5 của NutriPlan

[Báo cáo Google Docs](https://docs.google.com/document/d/1S7Ly9NNmB9zEx3zGXXAtGFEvxGe-pQfXy_GOk1dsI7E)

[Bản sao lưu trước khi hoàn thiện phần 5](https://docs.google.com/document/d/1kcHHe6hPHkMdWoGrjtYZ3IgSw10roHTZTP0n3sJyr00/edit?usp=drivesdk)

## Đối chiếu mục 5.3–5.7

| Mục | Nội dung đã rà soát |
| --- | --- |
| 5.3 | Đối chiếu mAP trên 32 lớp, Precision, Recall và F1 với số phát hiện gốc. Làm rõ Top-1 dùng 121 vùng khớp và Top-3 dùng 288 vùng chuẩn. |
| 5.4 | Phân biệt mẫu 132 ca của chỉ số truy xuất với 200 ca của độ trễ RAG. Làm rõ cách đo warm dùng bộ đệm và phạm vi phản hồi Groq dùng để tính P95. |
| 5.5 | Đối chiếu trước và sau Phase 6 trên cùng tập v1. Làm rõ 184 ca khả thi dùng cho C-01, 183 phương án trả về dùng cho C-09 và 119 lượt warm dùng cho C-19. |
| 5.6 | Tách 197 lượt tính D-04 khỏi 3 lượt làm nóng và 1 ca bị chặn. Bổ sung cách tính D-01 theo phân vị cao nhất trong ba luồng và mẫu số 1.008 bước của D-05. |
| 5.7 | Diễn giải bảng tổng quan từ các chỉ số đã chọn ở mục 5.3–5.6. |

## Phạm vi và cách giữ bảng

- Lượt rà soát chỉ sửa phần diễn giải ở mục 5.3–5.7. Đối chiếu Google Docs xác nhận các bảng giữ đủ tên chỉ số, số liệu, hàng, cột, chú thích và định dạng hiển thị của bản trước lượt rà soát.
- D-04 dùng 197/197 lượt đủ điều kiện. Con số 200/200 trong bảng tính thêm 3 lượt làm nóng. D-05 đạt 1.007/1.008 bước. Các số chi tiết từ CSV được nêu trong phần diễn giải, giữ cách làm tròn ban đầu trong bảng.
- Các điểm lệch sẵn có về mục lục đến 5.9 và chú thích Bảng 5.1 lặp ở mục 5.2 và 5.7 vẫn thuộc bố cục gốc.

## Nguồn đối chiếu

- Kết quả tổng hợp, mã lượt và cách tính. [Bảng chỉ số](benchmarks/summary/metrics_report.csv) [Nhật ký benchmark](benchmarks/common/run_log.csv) [Mã tổng hợp](benchmarks/summary/compute_summary.py)
- Dữ liệu gốc theo bộ. [A](benchmarks/A_vision/A_results.csv) [B1](benchmarks/B_rag/B_results.csv) [B2](benchmarks/B_rag/B2_llm_results.csv) [C](benchmarks/C_menu/C_results.csv) [D](benchmarks/D_e2e/D_results.csv) [Các bước E2E](benchmarks/D_e2e/D_results_steps.csv)