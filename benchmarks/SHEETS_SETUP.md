# Đối chiếu benchmark trên Google Sheets

1. Tạo bảng tính riêng. Nhập từng CSV bằng **Tệp → Nhập → Tải lên → Chèn trang tính mới**. Chọn dấu phẩy làm dấu phân cách. Đặt locale Hoa Kỳ nếu dùng nguyên các công thức dưới đây. Phân quyền người xem theo dữ liệu benchmark nội bộ.
2. Đặt tên tab theo tên file, bỏ `.csv`. Giữ một hàng tiêu đề và giữ nguyên `row_id`, `metric_id`, `run_id`. Nối chi tiết với kết quả bằng cả `run_id` và `row_id`. `A_instances_gt` nối vào A qua `row_id` của cùng bản dữ liệu.
3. Tạo tab `run_control`. Nhập mã lượt D vào `B2`, lượt C vào `B3`, lượt B vào `B4`. Điền mã lượt theo `run_log` để đối chiếu dữ liệu đã chọn lọc.

| Mục | Công thức mẫu |
| --- | --- |
| Số lượt warm của F1 | `=COUNTIFS(D_results!B:B,run_control!B2,D_results!C:C,"F1",D_results!D:D,"latency",D_results!E:E,"warm")` |
| D-01, P95 của F1 (ms) | `=PERCENTILE(FILTER(D_results!F2:F,D_results!B2:B=run_control!B2,D_results!C2:C="F1",D_results!D2:D="latency",D_results!E2:E="warm"),0.95)` |
| D-02, P95 riêng nhóm có LLM thật | `=PERCENTILE(FILTER(D_results!F2:F,D_results!B2:B=run_control!B2,D_results!D2:D="latency",D_results!E2:E="warm",D_results!J2:J="llm"),0.95)` |
| C, kcal trung bình ca sinh được | `=AVERAGEIFS(C_results!G2:G,C_results!B2:B,run_control!B3,C_results!E2:E,TRUE,C_results!C2:C,"single")` |
| B, kiểm tra số lượt PII dương tính | `=COUNTIFS(B_results!B:B,run_control!B4,B_results!AB:AB,TRUE)` |
| Lượt B2 theo provider | `=QUERY(FILTER(B2_llm_results!E2:E,B2_llm_results!B2:B=run_control!B4,B2_llm_results!D2:D="live_llm"),"select Col1,count(Col1) group by Col1 label count(Col1) 'n'",0)` |
| Trung bình có trọng số theo số mẫu, ví dụ hai cột tự chọn | `=SUMPRODUCT(A2:A4,B2:B4)/SUM(B2:B4)` |

## Tổng hợp và Release Gate

Dùng `metrics_report` cho 82 chỉ số chính, `summary_metrics` khi cần các slice, và `release_gate` cho các ngưỡng. Trong `summary_metrics`, `J=TRUE` là dòng chính. Chỉ lấy mẫu số và khoảng tin cậy từ đúng dòng hoặc slice đang xem. Cột `status` cho biết phép đo có đủ dữ liệu hay bị chặn.

Có thể tạo cột kiểm tra ngưỡng của Sheets trong tab sao chép `release_gate`. Công thức dưới đây xác thực một dòng đã đủ dữ liệu, đối chiếu lại `thresholds` theo `metric_id`. A-12 cần cả hai nhóm dry và soup, nên dùng trực tiếp hàng gate xuất bởi Python cho chỉ số đó. Với pilot A, giữ trạng thái thiếu mẫu do runner xuất.

```text
=IF(OR(O2="blocked",O2="insufficient_data",B2="A-12"),J2,
  LET(op,SUBSTITUTE(TO_TEXT(XLOOKUP(B2,thresholds!A:A,thresholds!G:G)),CHAR(39),""),
      t,XLOOKUP(B2,thresholds!A:A,thresholds!H:H),
      si,XLOOKUP(B2,thresholds!A:A,thresholds!J:J),
      kind,XLOOKUP(B2,thresholds!A:A,thresholds!F:F),
      IF(OR(si="proposed",kind="report_only"),"INFO",
        IF(SWITCH(op,"==",D2=t,"<=",D2<=t,"<",D2<t,">=",D2>=t,">",D2>t,FALSE),
          "PASS",IF(kind="hard_gate","FAIL","WARN")))))
```

Quy tắc toàn bộ gate là `FAIL` khi có hàng `hard_gate` thất bại. Chỉ `PASS` nếu mọi hàng bắt buộc đều `PASS`. Công thức đếm trực tiếp trong CSV gốc:

```text
=IF(COUNTIFS(release_gate!K2:K,"hard_gate",release_gate!J2:J,"FAIL")>0,"FAIL",
  IF(AND(COUNTIF(release_gate!K2:K,"hard_gate")>0,
      COUNTIFS(release_gate!K2:K,"hard_gate",release_gate!J2:J,"PASS")=
      COUNTIF(release_gate!K2:K,"hard_gate")),"PASS","INSUFFICIENT"))
```

## Thêm lượt chạy mới

Runner ghi thêm kết quả chi tiết vào CSV đang có. Khi đã nhập lịch sử cũ, lọc CSV theo mã lượt mới và thêm các dòng dữ liệu dưới tiêu đề cũ trong Sheets. Đối chiếu số hàng sau khi thêm. `summary_metrics`, `metrics_report` và `release_gate` là ảnh chụp tại thời điểm tổng hợp. Có thể nhập vào tab mới theo ngày hoặc thay tab hiện tại trong khi vẫn giữ các tab kết quả chi tiết. Kiểm tra `PERCENTILE` với P95 của Python sau mỗi lần cập nhật.
