# Fine-tune VietFood YOLO11m trên Kaggle

Để tối ưu **recall ≥ 80% với precision ≥ 80%** trên ảnh nhiều món, dùng [VietFood_Kaggle_Recall80.ipynb](VietFood_Kaggle_Recall80.ipynb). Notebook quét confidence từ 0,05 đến 0,95 và ưu tiên điểm có recall cao nhất khi precision đạt sàn. Model gốc và model fine-tune được thử ở 640 và 832 px. Ngưỡng, kích thước và model được chọn bằng validation trước khi mở tập test. Báo cáo nằm trong `/kaggle/working/vietfood_recall80/comparison.json`.

Để chạy với confidence cố định 0,65 và mục tiêu precision, recall đều trên 80%, dùng [VietFood_Kaggle_PR80_Conf065.ipynb](VietFood_Kaggle_PR80_Conf065.ipynb). Gắn lại dataset checkpoint và VietFood68, bật GPU và Internet rồi chọn **Save Version → Save & Run All**. Notebook chọn checkpoint theo `min(precision, recall)` trên ảnh validation có ít nhất hai loại thực phẩm. Mặc định dừng sớm sau 6 epoch liên tiếp mà chỉ số này không tăng ít nhất 0,1 điểm phần trăm. Kết quả nằm trong `/kaggle/working/vietfood_pr80/`.

Notebook [VietFood_Kaggle_7h.ipynb](VietFood_Kaggle_7h.ipynb) fine-tune detector từ `food_detector.pt` trong gói SDK đã cung cấp. Checkpoint có 68 lớp, được lưu ở dạng đã bỏ trạng thái optimizer. Notebook nạp trọng số, giữ thứ tự các lớp và khởi tạo optimizer mới. Báo cáo đo cả 57 lớp đang bật trong NutriPlan và 67 lớp thực phẩm có trong checkpoint.

## Chuẩn bị và chạy

1. Trong Kaggle, tạo một **Dataset riêng tư** và chỉ tải lên [food_detector.pt](../models/vietfood/models/food_detector.pt), khoảng 40,6 MB. Notebook kiểm tra SHA-256 và đọc danh sách lớp từ trọng số. Nếu đã có Dataset chứa ZIP SDK gốc hoặc thư mục SDK đã giải nén, dùng luôn Dataset đó.
2. Tạo **Notebook riêng tư**, import file `VietFood_Kaggle_7h.ipynb`, rồi gắn Dataset checkpoint và [VietFood68](https://www.kaggle.com/datasets/thomasnguyen6868/vietfood68) qua **Add Input**. VietFood68 có sẵn trên Kaggle. Kiểm tra đường dẫn được in ở bước chuẩn bị. Nếu notebook không tự tìm được dataset, điền `PUBLIC_ROOT` bằng thư mục chứa các split ảnh và nhãn.
3. Chọn **GPU T4 ×2** nếu còn quota. Notebook cũng hỗ trợ một GPU và đặt batch theo số GPU. Bật **Internet** để cài Ultralytics phiên bản 8.3.253. Chọn **Save Version → Save & Run All** để Kaggle chạy và lưu output của phiên.

Kiểm tra phiên bản đã được xếp hàng hoặc đang chạy trong **Versions**. Sau khi Kaggle nhận job, có thể đóng trình duyệt hoặc tắt máy. Kaggle chạy phiên bản trên máy chủ và lưu đầu ra khi hoàn thành.

Nếu có ảnh bữa ăn đã gán bounding box, gắn thêm Dataset riêng tư và đặt `REAL_DATA_YAML` ở ô đầu. YAML cần `names` theo đúng 68 ID gốc, cùng ba thư mục ảnh `train`, `val`, `test` theo [định dạng YOLO detection](https://docs.ultralytics.com/datasets/detect/). Mỗi ảnh có tệp nhãn tương ứng, kể cả tệp rỗng cho ảnh nền hoặc món ngoài danh mục. Chia theo bữa ăn hoặc buổi chụp, loại ảnh trùng và gần trùng giữa các split. Ảnh thực tế trong `train` được thêm vào fine-tune, `val` dùng chọn ngưỡng, `test` được báo cáo riêng.

## Ngân sách 7 giờ

| Mốc từ khi notebook bắt đầu | Công việc |
|---|---|
| 0:00–0:20 dự kiến | Cài thư viện, xác minh checkpoint, kiểm tra dữ liệu và lấy mẫu với seed cố định. Đọc nhãn của tối đa 48.000 ảnh train VietFood68 để xếp ưu tiên. |
| Đến 5:30 | Fine-tune ở 640 px, tối đa 16.000 ảnh VietFood68 và 4.000 ảnh thực tế nếu có. Lấy mẫu ưu tiên nhẹ lớp hiếm và ảnh nhiều món, dùng augmentation màu và hình học nhẹ, lưu theo validation. |
| 5:30–5:45 | Dành thời gian cho validation và ghi checkpoint cuối. Notebook dừng tiến trình train ở mốc 5:45 và thử dùng checkpoint đã ghi nếu cần. |
| Đến 6:55 | Hiệu chỉnh ngưỡng trên tối đa 1.500 ảnh validation, rồi so sánh hai checkpoint trên cùng tập test, tối đa 4.000 ảnh mỗi nguồn. |
| 6:55–7:00 | Dự phòng để ghi báo cáo và Kaggle thu thập output. |

Số epoch thực tế phụ thuộc vào GPU và tốc độ đọc dữ liệu. Nếu cần giảm thời gian mỗi epoch ở lần chạy sau, ưu tiên giảm `TRAIN_LIMIT` và giữ nguyên các tập đánh giá. Mốc 7 giờ tính từ ô đầu tiên, ngoài thời gian xếp hàng và khởi tạo phiên của Kaggle.

## Đọc kết quả

Trong `/kaggle/working/vietfood_7h`, `candidate.pt` là checkpoint đem đi đánh giá. `comparison.json` ghi ngưỡng chọn trên validation, kết quả tổng và kết quả riêng cho ảnh có từ hai loại món. Kiểm tra `scores.multi_dish` theo từng phương án trong nhóm 57 lớp của ứng dụng. `all_food_scores` báo riêng 67 lớp thực phẩm và 10 lớp thực phẩm hiện bị app lọc, ví dụ cà rốt, dưa leo, đậu hũ và tôm. Các file `*_per_class.csv` ghi TP, FP, FN, precision, recall và F1 theo lớp. `train/results.csv` có các chỉ số validation của Ultralytics theo epoch, gồm mAP.

Các nhãn như `Ca`, `Tom` và `Thit heo` có thể xuất hiện ở nhiều trạng thái chế biến. Để đo khả năng nhận diện theo trạng thái, tạo các nhóm kiểm tra riêng cho nguyên liệu sống và món chín, ghi trạng thái theo từng box và giữ ID lớp tương thích. Nếu ứng dụng phải trả tên phân biệt như “tôm sống” và “tôm luộc”, cần bổ sung nhãn trạng thái hoặc lớp tương ứng vào dữ liệu gán nhãn.

So sánh `candidate_tuned` với cả `old_current` và `old_tuned`. Nếu checkpoint cũ sau hiệu chỉnh đạt kết quả tương đương hoặc cao hơn, kết quả đó ủng hộ việc điều chỉnh ngưỡng trước khi thay trọng số. Dùng cả hai chỉ số precision và recall của bounding box, đồng thời xem kết quả theo loại món và nhóm nhiều món trước khi quyết định tích hợp. Nếu notebook hết ngân sách đánh giá, `comparison.json` ghi trạng thái `partial_time_budget` và chỉ chứa các phép so sánh test đã hoàn thành.

VietFood68 đã được dùng trong đợt phát triển trước, nên test của dataset là mốc tham khảo. Dùng tập ảnh mâm cơm độc lập để xác nhận chất lượng trên ảnh người dùng. Giữ các món ngoài danh mục như lạp xưởng trong tập kiểm tra âm tính nếu mục tiêu là giảm dự đoán nhầm. Để nhận diện đúng tên món ngoài danh mục, cần thêm nhãn và cập nhật danh mục ở một đợt riêng.

Bản công khai đã kiểm tra có 161.733 ảnh train, 6.602 ảnh validation và 3.284 ảnh test. Gắn dataset qua **Add Input** để Kaggle mount dữ liệu sẵn, vì ZIP đầy đủ khoảng 26 GB.

[Dataset VietFood68 và nguồn công bố](https://github.com/nvhnam/FoodDetector) · [Fine-tune với Ultralytics](https://docs.ultralytics.com/modes/train) · [Cấu hình chạy Kaggle](https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels_metadata.md)

## Thử nghiệm mở rộng có sàn precision

[recall_experiment.py](recall_experiment.py) dùng checkpoint gốc, một mẫu VietFood67 và ZIP [Vietnamese StreetFood](https://huggingface.co/datasets/HoagMin/Vietnamese_StreetFood_Dataset). Khi kiểm tra ZIP, mình thấy nhãn polygon YOLO. Script lấy hình chữ nhật bao quanh polygon, giữ nguyên 68 ID cũ của checkpoint và thử ba ID mới cho bánh giò, bún thịt nướng và cốm. Ảnh có nhãn cơm rang chung được bỏ qua vì có thể chồng nghĩa với các lớp cơm chiên hiện tại. Script kiểm tra ảnh trùng và ảnh có chữ ký ảnh gần nhau giữa các tập, đồng thời ưu tiên giữ ảnh thuộc tập đánh giá.

Ngưỡng được chọn trên validation để tăng recall ảnh nhiều món, với điều kiện precision của các nhóm so sánh trên cả hai nguồn bằng hoặc cao hơn checkpoint gốc. Test được dùng để kiểm tra lại điều kiện này. Báo cáo `comparison.json` cũng ghi so sánh cùng ngưỡng và kết quả của checkpoint cũ khi chỉ hiệu chỉnh ngưỡng. Một lớp mới cần có ít nhất 15 dự đoán đúng và precision ít nhất 90% trên cả validation lẫn test để được đánh dấu đã qua kiểm tra. `dataset_audit.json` ghi số ảnh, số box theo lớp và số ảnh nhiều loại món.

Để chạy trên GPU, cài Ultralytics 8.3.253 và PyTorch có CUDA tương ứng. Trỏ `--reference` đến thư mục VietFood có `images/{train,valid,test}` và `labels/{train,valid,test}`. Trỏ `--street-zip` đến ZIP nguyên bản và đưa checkpoint gốc vào `--checkpoint`.

```bash
python ai/training/recall_experiment.py --reference /path/to/vietfood/dataset \
  --street-zip /path/to/Vietnamese_StreetFood_14Class.zip \
  --checkpoint /path/to/food_detector.pt --out /path/to/recall_run
```

- [Food Data trên Roboflow](https://universe.roboflow.com/truongvo/food-data-e2kl5-vqaqp/dataset/1) công bố 8.205 ảnh detection và 31 lớp. Cá kho tộ, canh chua, nem chua và bánh bột lọc là ứng viên mở rộng. Các lớp món cụ thể cần quy ước rõ khi chồng nghĩa với lớp tổng quát như cá, canh hoặc xôi.
- [Open Images V7](https://docs.ultralytics.com/datasets/detect/open-images-v7) có bounding box cho lớp nguyên liệu như cà rốt, bông cải và dưa leo. Cần xác định trạng thái sống/chín trước khi dùng ảnh để đánh giá riêng theo trạng thái.
- [Nghiên cứu khay cơm Việt](https://link.springer.com/chapter/10.1007/978-3-031-92545-0_43) mô tả 1.356 ảnh đã gán nhãn. Công bố không kèm bản tải công khai trong phần truy cập được. ZIP StreetFood dùng trong thử nghiệm không có ảnh được gán từ hai loại món trở lên, nên cần tập mâm cơm gia đình riêng để xác nhận mức cải thiện ngoài VietFood67.
