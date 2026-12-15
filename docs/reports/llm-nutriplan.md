# LLM trong NutriPlan

Đo trên máy local ngày 08/12/2026. Báo cáo gồm luồng giải thích bữa ăn, luồng đối chiếu nhãn món ăn và cổng duyệt ảnh cho học liên tục.

## Cấu hình và điểm gọi

| Luồng | Cấu hình | Điểm gọi và điều kiện |
| --- | --- | --- |
| Nêu ý nghĩa | Qwen2.5-1.5B-Instruct GGUF Q4_K_M qua llama.cpp `b13043`, alias `nutriplan-local`, `127.0.0.1:8081`. Context 2.048 token, một slot, tối đa 24 token đầu ra, nhiệt độ 0, timeout 10 giây. Có thể đặt `LOCAL_MEDICAL_LLM_API_KEY`. | Nút **Nêu ý nghĩa** gọi `POST /assessments/{id}/explain` mỗi lần bấm. API xác minh phiên và quyền truy cập đánh giá, rồi gọi `/v1/chat/completions`. Luồng local chạy với phiên hợp lệ và không cần bật thêm quyền giải thích. |
| Đối chiếu nhãn dạng văn bản | Cùng Qwen 1.5B, tối đa 24 token đầu ra và timeout 10 giây. `VISION_FEEDBACK_ENABLED` mặc định tắt và chỉ có hiệu lực ở `development`, `dev`, `test`. | Worker FastAPI duyệt nhãn sau khi phiên nguồn kết thúc, gồm đăng xuất, hết hạn hoặc thay phiên. Chỉ nhãn thuộc tập món ứng viên của lớp YOLO mới đến bước gọi mô hình. |
| Duyệt ảnh và nhãn YOLO | Đã thử Qwen2.5-VL-3B-Instruct GGUF chạy bằng llama.cpp, alias `nutriplan-yolo-review`, `127.0.0.1:8082`. Context 8.192 token, một slot, tối đa 96 token đầu ra, nhiệt độ 0, timeout 60 giây mỗi HTTP request. | Worker `ai.training.continuous_yolo` lấy mẫu đang chờ từ SQLite. Client kiểm tra `/props` có hỗ trợ ảnh rồi mới gọi `/v1/chat/completions`. |

Điểm tích hợp trong mã nguồn gồm [launcher văn bản](../../backend/app/local_llm.py), [API giải thích](../../backend/app/routers/assessment_explanations.py), [client giải thích](../../backend/app/services/local_explanation.py), [worker đối chiếu](../../backend/app/services/vision_feedback.py) và [client duyệt ảnh](../../ai/training/learning_dataset.py).

Bản deploy Vercel báo `provider: template`, `usesLlm: false` tại thời điểm kiểm tra. Nhánh local hiện kết nối mô hình giải thích qua loopback. Trên Railway, địa chỉ này trỏ về container API và cần một tiến trình llama.cpp có thể truy cập trên kết nối đó. Khi dịch vụ văn bản local gặp lỗi, nút **Nêu ý nghĩa** nhận `503 LLM_UNAVAILABLE`. [Trạng thái công khai của bản deploy](https://nutriplan-kappa-jade.vercel.app/api/services/explanation).

## Dữ liệu đưa vào mô hình và cách sử dụng kết quả

| Luồng | Dữ liệu gửi vào | Ứng dụng kết quả |
| --- | --- | --- |
| Nêu ý nghĩa | Mã `RED`, `YELLOW`, `GREEN` hoặc `INSUFFICIENT_DATA` và hai câu tiếng Việt viết sẵn. | Mô hình trả về chỉ số của một câu trong số hai lựa chọn. Backend xác minh chỉ số rồi lấy nguyên văn câu tương ứng. Điểm đánh giá, lý do, dinh dưỡng và dị ứng do bộ quy tắc cùng dữ liệu đã xác minh xử lý. |
| Đối chiếu nhãn | Tên lớp YOLO, tên món người dùng đã chọn, danh sách biến thể trong danh mục. | `accepted` góp vào thứ tự gợi ý biến thể cho lần nhận diện sau. `needs_review` không góp vào xếp hạng. Nếu mô hình lỗi hoặc JSON sai, worker có thể thử lại. Luồng này dùng văn bản và không sửa trọng số YOLO. |
| Duyệt ảnh và nhãn YOLO | Ảnh đã bỏ metadata, ảnh với các khung đánh số và tên lớp cho từng khung. | `food_only`, `all_boxes_correct` và `all_food_annotated` cùng phải đúng. Một cờ sai loại bản sao ảnh và nhãn khỏi hàng đợi huấn luyện. Lỗi kết nối, thiếu khả năng đọc ảnh hoặc JSON sai giữ mẫu ở trạng thái chờ để thử lại. |

Hai luồng văn bản dùng danh mục và trạng thái, không gửi ảnh, hồ sơ sức khỏe hoặc dữ liệu cá nhân. Luồng duyệt ảnh dùng kho nội bộ riêng và dữ liệu được đưa vào có chủ đích. Checkpoint YOLO được đánh giá riêng bằng mAP50–95 và recall trên tập ảnh có nhãn cố định.

## Kết quả tập kiểm tra local

Đo tuần tự trên máy AMD Ryzen 7 8745H có RTX 4060 Laptop 8 GiB, với bản llama.cpp Vulkan nêu trên. Tệp mô hình văn bản có dung lượng 1.117.320.736 byte và SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`. Độ trễ đo từ lúc Python gọi API loopback đến lúc đọc xong JSON, không gồm trình duyệt, mạng production hoặc truy vấn MySQL. Máy sẵn sàng nhận request sau khoảng 2,03 giây kể từ khi khởi chạy tiến trình.

| Tập kiểm tra | Kết quả đầu ra | Trung vị | p95 |
| --- | --- | --- | --- |
| Giải thích bữa ăn, 4 trạng thái × 5 lần, cache prompt tắt | 20/20 trả về một câu đúng trong danh sách của trạng thái tương ứng. `RED` dùng cả hai câu hợp lệ. | 0,256 giây | 0,390 giây |
| Đối chiếu nhãn, 4 cặp khớp và 4 cặp lệch viết tay, gọi trực tiếp `_moderate` | 7/8 phản hồi hợp lệ. Đúng 3/8 tính cả lỗi kỹ thuật. 0/4 cặp khớp được chấp nhận, 3/4 cặp lệch bị đưa vào `needs_review`, còn 1/4 cặp lệch không có quyết định hợp lệ. | 0,326 giây | 0,376 giây |
| Cổng duyệt ảnh YOLO, 6 cặp thăm dò với mô hình thật | 6/6 phản hồi đúng cấu trúc. Đúng 4/6 so với đáp án thăm dò. Loại 4/4 cặp sai, nhưng cũng loại 2/2 cặp được đánh dấu đúng. | 1,290 giây | 6,535 giây |

Các cặp khớp của phép thử đối chiếu gồm cơm trắng, phở gà, rau muống luộc và trứng ốp la. Các cặp lệch lần lượt ghép cùng những lớp đó với phở bò, kem dừa, cà phê đen và canh cải. Tập viết tay thăm dò riêng bước suy luận ngôn ngữ. Trong luồng thực, backend đã chặn từ trước các món nằm ngoài danh sách ứng viên. Kết quả thấp trên các cặp khớp cho thấy cần đo thêm trước khi dùng việc xếp hạng từ mô hình văn bản rộng hơn.

Tỷ lệ 20/20 xác nhận lựa chọn câu đúng phạm vi trên các đầu vào lặp. Phép thử chưa đo người dùng có hiểu đúng câu giải thích hay bộ quy tắc có đánh giá đúng về dinh dưỡng.

Phép thử VLM dùng Qwen2.5-VL-3B Q4_K_M và bộ chiếu ảnh Q8_0, llama.cpp `b13043` trên RTX 4060 qua `Vulkan0`, khởi động trong 4,157 giây. Sáu cặp gồm hai ảnh minh họa được gán thử nhãn bún riêu và rau, cùng các ca gán món sai, khung quá nhỏ, ảnh có người và ảnh trắng. Có ca dùng lại ảnh để thay nhãn. Khi thử một prompt khác có thêm trường mô tả, mô hình chấp nhận cả hai ca bún riêu bị gán sai lớp hoặc sai khung. Prompt thử đó chưa được đưa vào worker.

Hai tệp benchmark đa phương thức nằm ngoài repo tại `D:/NutriPlan-local-models/yolo-review`. SHA-256 của trọng số là `d02fe9b69ad8cadbbd228e387667af66612c44bed29ffc8eb1e7caf9ac486c12` và của bộ chiếu ảnh là `980c9b2f78c04e6cff93d277ada09e768394f112d75db3b4e9dea8a69f9fb904`. [Revision của gói GGUF dùng trong phép thử](https://huggingface.co/ggml-org/Qwen2.5-VL-3B-Instruct-GGUF/tree/5037fcf163dd95d1e41d1974465f0898ed108ca2).

Kết quả VLM trên tập nhỏ này chưa đủ để phát hành tự động. Tập độc lập cần có nhãn đúng, nhầm món, khung sai, thiếu khung và ảnh ngoài phạm vi. Nhóm có thể chuẩn bị trong [thư mục dữ liệu học liên tục](../../data/continuous_learning/README.md). Worker yêu cầu ít nhất 80% cặp đúng được duyệt và loại tất cả cặp sai trên tập kiểm tra trước khi chạy huấn luyện có phát hành. p95 ở bảng được tính theo hạng gần nhất, nên với sáu mẫu nó trùng lần có độ trễ cao nhất.

Tài liệu mô hình gồm [Qwen 1.5B GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF), [Qwen2.5-VL 3B GGUF](https://huggingface.co/ggml-org/Qwen2.5-VL-3B-Instruct-GGUF) và [llama.cpp đa phương thức](https://github.com/ggml-org/llama.cpp/blob/master/docs/multimodal.md).
