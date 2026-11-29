# Thành phần RAG của NutriPlan

Tài liệu mô tả phần triển khai từ nhánh `Vanh` trên nhánh `rag`.

## Chức năng chính

RAG (*Retrieval-Augmented Generation*) sử dụng thông tin truy xuất từ kho tri thức để tạo hoặc chọn nội dung trả về. Luồng **Gợi ý dinh dưỡng theo hồ sơ** của NutriPlan lọc KB y khoa theo mã bệnh và chất dinh dưỡng liên quan. Backend tính số liệu, kiểm tra điều kiện áp dụng, chọn nội dung và đính kèm nguồn. Nếu bật LLM, mô hình chọn giữa bản tiêu chuẩn và bản ngắn đã soạn bằng tiếng Việt trong KB. Ứng dụng hoạt động với bản tiêu chuẩn khi chạy cục bộ. [Dịch vụ gợi ý y khoa](backend/app/services/medical_advice.py) · [Bộ gọi LLM](backend/app/services/medical_llm.py)

Luồng web dùng các mục có cấu trúc trong JSON. Mô-đun thử nghiệm riêng nhận câu hỏi mẫu, tìm đoạn tài liệu theo từ khóa và chuẩn bị ngữ cảnh. Hai luồng dùng KB y khoa riêng và truy xuất trực tiếp từ JSON. [Mô-đun thử nghiệm](ai/src/rag/vietfood_kb.py)

## Kết nối với các thành phần khác

| Thành phần | Vai trò trong luồng bữa ăn |
| --- | --- |
| Frontend | Nhận ảnh, hiển thị vùng và gợi ý từ model, cho sửa món và gram, bổ sung món thủ công. Nút **Tính dinh dưỡng** mở kết quả và khởi động phần gợi ý theo hồ sơ. [Trang Chụp bữa ăn](frontend/src/features/meal_capture/CapturePage.jsx) |
| Model VietFood | YOLO nhận diện vùng và nhãn, FoodCNN ước lượng gram. Backend nhận tối đa 3 ảnh, trả khung cho từng ảnh và gộp các vùng cùng nhãn. [Dịch vụ VietFood](backend/app/services/vietfood.py) · [Bộ dự đoán](ai/src/vision/vietfood_adapter.py) |
| Ánh xạ món và MySQL | `model_mapping.json` liên kết nhãn model với mã ứng viên trong `food_kb.json`. Người dùng chọn biến thể và xác nhận gram. MySQL lưu bữa ăn, món, gram và thành viên. [Ánh xạ model](data/knowledge_base/vietfood/data/model_mapping.json) · [Danh mục dinh dưỡng](data/knowledge_base/vietfood/data/food_kb.json) |
| Dịch vụ dinh dưỡng | Quy đổi số liệu theo 100 g sang gram đã xác nhận. Khung dinh dưỡng có thể hiển thị số **≈** kèm phương pháp, số mẫu và nguồn. Khung y khoa dùng giá trị gốc của đúng biến thể và để trống tổng của một chất khi có món thiếu chất đó. [Dịch vụ dinh dưỡng](backend/app/services/nutrition_service.py) · [Dữ liệu ước tính](data/knowledge_base/vietfood/data/nutrition_estimates.json) |
| Hồ sơ và quyền riêng tư | Backend xác thực phiên, kiểm tra bữa và thành viên cùng hộ, thành viên đã gắn với bữa, quyền lưu hồ sơ sức khỏe và phiên bản bữa nếu được gửi. Quyền gọi LLM được kiểm tra riêng. [API bữa ăn](backend/app/routers/meals.py) · [Cài đặt](frontend/src/features/privacy/SettingsPage.jsx) |
| KB y khoa | `meal_advice_kb.json` phiên bản 1.1.0 có 4 mục và 4 nguồn. Mỗi mục có mã, nhóm bệnh, chất liên quan, thẻ, nội dung, hai cách diễn đạt, nguồn và ngưỡng nếu có. Schema kiểm tra mã trùng, mã nguồn và đơn vị của ngưỡng. [KB y khoa đang dùng](data/knowledge_base/vietfood/data/meal_advice_kb.json) |
| LLM tùy chọn | Nhận mã mục, số liệu dinh dưỡng liên quan và hai cách viết. Backend dùng JSON trả về để xác định mục nào dùng bản ngắn. [Bộ gọi LLM](backend/app/services/medical_llm.py) |

## Các luồng sử dụng

~~~mermaid
flowchart LR
    A["Ảnh bữa ăn"] --> B["VietFood nhận diện và ước lượng"]
    B --> C["Ánh xạ nhãn sang món ứng viên"]
    C --> D["Người dùng chốt món và gram"]
    M["Nhập thủ công hoặc mở bữa từ Nhật ký"] --> D
    D --> E["Tính dinh dưỡng"]
    E --> F["Hiển thị 11 chỉ số"]
    E --> G["Đối chiếu số liệu gốc với hồ sơ và KB y khoa"]
    G --> H["Nội dung mặc định của KB"]
    G --> I["LLM chọn cách viết nếu đủ điều kiện"]
    H --> J["Gợi ý có mã và nguồn"]
    I --> J
~~~

### 1. Nhận diện ảnh, chốt món và xem gợi ý

1. Người dùng chọn thành viên và gửi ảnh qua `POST /meals/analyze`. Với VietFood, backend tra ánh xạ nhãn, trả món ứng viên và tạo bữa nháp. Giai đoạn này dùng bảng ánh xạ và danh mục dinh dưỡng.
2. Người dùng chọn biến thể, xác nhận hoặc sửa gram, xử lý gợi ý và có thể thêm món từ danh mục `GET /dishes`. Nút **Tính dinh dưỡng** khả dụng khi bữa có món, gram đã xác nhận và các gợi ý đã được xử lý.
3. Frontend gọi `GET /meals/{mealId}/nutrition?revision=...`. Khi có kết quả và bữa có thành viên, khung gợi ý gọi `POST /meals/{mealId}/medical-advice` với `memberId` và cùng `revision`.
4. Backend lọc KB theo nhóm bệnh, lấy số liệu liên quan và đối chiếu ngưỡng nếu áp dụng được. Bấm mã cuối gợi ý để xem nội dung KB và mở tài liệu gốc. Sửa món hoặc gram sẽ ẩn kết quả cũ đến lần tính tiếp theo. [API bữa ăn](backend/app/routers/meals.py) · [Khung gợi ý](frontend/src/features/meal_capture/MedicalAdvicePanel.jsx)

### 2. Nhập thủ công hoặc mở lại từ Nhật ký

- **Nhập món không dùng ảnh** tạo bữa qua `POST /meals`. Sau khi chốt món và gram, nút **Tính dinh dưỡng** dùng cùng API dinh dưỡng và gợi ý như luồng ảnh. [Trang Chụp bữa ăn](frontend/src/features/meal_capture/CapturePage.jsx)
- **Mở bản nháp** hoặc **Xem bữa ăn** trong Nhật ký dẫn về màn hình Chụp bữa ăn. Bấm **Tính dinh dưỡng** để truy xuất lại. Nút **Chi tiết** trong Nhật ký chỉ lấy danh sách món và đánh giá đã lưu. [Trang Nhật ký](frontend/src/features/meal_diary/DiaryPage.jsx) · [Dịch vụ frontend](frontend/src/services/nutriplan.js)

### 3. Gọi API gợi ý trực tiếp

Client có phiên hợp lệ có thể gọi `POST /meals/{mealId}/medical-advice` với nội dung như ví dụ dưới đây. Backend tự đọc bữa và hồ sơ rồi tính lại từ số liệu gốc. Kết quả RAG được trả theo lần gọi và chưa có bước lưu riêng vào Nhật ký. [API bữa ăn](backend/app/routers/meals.py) · [Dịch vụ gợi ý](backend/app/services/medical_advice.py)

~~~json
{"memberId": 1, "revision": 3}
~~~

Khi `revision` được gửi và bữa đã đổi, API trả `409`. Hồ sơ dưới 18 tuổi hoặc thiếu nhóm bệnh trong phạm vi nhận `out_of_scope`. Khi thiếu gram hoặc thiếu số liệu, API trả `insufficient_data`. Mục đủ dữ liệu vẫn có thể xuất hiện nếu một mục khác còn thiếu. `ready` cho biết phần đối chiếu có đủ số liệu cần dùng. [Dịch vụ bữa ăn](backend/app/services/meal_service.py) · [Dịch vụ gợi ý](backend/app/services/medical_advice.py)

| Mục trong KB | Số liệu đối chiếu | Hành vi hiện tại |
| --- | --- | --- |
| `HTN_SODIUM` | Natri cho hồ sơ tăng huyết áp | Gắn **Nên cẩn trọng** nếu riêng bữa đã chạm hoặc vượt mốc tham khảo 2.000 mg/ngày của quy tắc. Mốc này có phạm vi cả ngày. Hồ sơ đồng mắc bệnh thận được loại khỏi phép so này. [Viện Dinh dưỡng](https://viendinhduong.vn/vi/nutritional-issues/benh-khong-lay-nhiem/69ba84d64bf37fcbdd0230a3) |
| `DM_CARB` | Carbohydrate cho hồ sơ đái tháo đường | Hiển thị nội dung tham khảo. Hồ sơ hiện thiếu thông tin về típ bệnh và mục tiêu carbohydrate cá nhân để đặt ngưỡng. [KB y khoa](data/knowledge_base/vietfood/data/meal_advice_kb.json) |
| `CKD_K`, `CKD_P` | Kali và phốt pho cho hồ sơ bệnh thận | Hiển thị nội dung tham khảo theo từng chất khi đủ số liệu. Ngưỡng theo giai đoạn bệnh, điều trị và xét nghiệm nằm ngoài quy tắc hiện tại. [KB y khoa](data/knowledge_base/vietfood/data/meal_advice_kb.json) |

Giao diện có màu cho nhiều mức cảnh báo. Với KB hiện tại, mức phát sinh khi chạm ngưỡng là **Nên cẩn trọng**. Mục còn lại có thể hiện **Tham khảo** hoặc **Chưa đủ căn cứ**. [Khung gợi ý](frontend/src/features/meal_capture/MedicalAdvicePanel.jsx)

### 4. Truy xuất y khoa trong demo AI

Demo đọc JSON bữa và hồ sơ mẫu, tính dinh dưỡng, đối chiếu mục tiêu ngày đã khai báo khi đủ điều kiện rồi tìm đoạn KB phù hợp với câu hỏi. Chạy từ thư mục gốc nếu đã cài thư viện dự án. [Mô-đun VietFood](ai/src/rag/vietfood_kb.py) · [Dữ liệu mẫu](data/knowledge_base/vietfood/examples/meal_request.json)

~~~powershell
& .\backend\.venv\Scripts\python.exe -m ai.src.rag.vietfood_kb demo
~~~

`retrieve_clinical()` lọc theo bệnh và bối cảnh, ví dụ típ đái tháo đường, giai đoạn bệnh thận hoặc lọc máu nếu mục KB yêu cầu. Kết quả xếp theo mức trùng từ khóa và ưu tiên giữ bằng chứng cho mỗi nhóm bệnh phù hợp khi đồng mắc. `prepare_rag()` xuất số liệu, đoạn bằng chứng, ngưỡng tham chiếu và mã trích dẫn hợp lệ. Demo kết thúc ở JSON và chưa nối vào API gợi ý trên web. `clinical_kb.json` có 24 đoạn và 8 ngưỡng tham chiếu. `medical_alert_kb.json` là thiết kế ở trạng thái nháp. [Mô-đun demo](ai/src/rag/vietfood_kb.py) · [KB lâm sàng](data/knowledge_base/vietfood/data/clinical_kb.json) · [KB cảnh báo nháp](data/knowledge_base/vietfood/data/medical_alert_kb.json)

### Các chức năng liên quan

| Chức năng | Cách xử lý hiện tại |
| --- | --- |
| Điều kiện lưu và xác nhận bữa | `/meals/{mealId}/assessments` và `/meals/{mealId}/confirm` chạy bộ quy tắc MySQL riêng. Bộ này hiện chưa hỗ trợ đánh giá theo bệnh lý và có thể giữ bữa ở trạng thái nháp dù đã có gợi ý. [Dịch vụ đánh giá](backend/app/services/assessment_service.py) · [Bộ quy tắc](backend/app/services/rule_engine.py) |
| Giải thích đánh giá đã lưu | `/assessments/{assessmentId}/explain` dùng mẫu câu theo kết quả đánh giá. [API giải thích](backend/app/routers/assessment_explanations.py) |
| Thực đơn và API quy tắc | Dùng danh mục và quy tắc MySQL qua các dịch vụ riêng. [Dịch vụ thực đơn](backend/app/services/menu_plan_service.py) · [API quy tắc](backend/app/routers/rules.py) |
| Gia đình và Cài đặt | Quản lý hồ sơ và quyền dùng dữ liệu. Thay đổi có hiệu lực khi backend đọc lại hồ sơ hoặc quyền. [API thành viên](backend/app/routers/members.py) · [API quyền riêng tư](backend/app/routers/consents.py) |

## Đề xuất dùng LLM API

Giữ **KB cục bộ** làm mặc định cho demo. Nếu nhóm cần trình diễn tùy chọn LLM, có thể chọn model nhỏ hỗ trợ **Chat Completions**, **JSON mode** và xác thực **Bearer**. **OpenAI `gpt-4.1-mini`** là một lựa chọn theo tài liệu nhà cung cấp. Luồng LLM đã được kiểm tra bằng phản hồi mô phỏng. Nhóm cần xác nhận kết nối trực tiếp bằng hồ sơ giả lập trước khi sử dụng khóa cho dữ liệu thật. [Tài liệu model OpenAI](https://developers.openai.com/api/docs/models/gpt-4.1-mini) · [Tài liệu JSON mode](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat#json-mode)

Nếu đã có khóa tương thích, đặt các biến dưới đây ở môi trường backend hoặc `backend/.env`. Tệp môi trường đã được Git bỏ qua. [Cấu hình backend](backend/app/core/config.py) · [Tài liệu khóa API](https://developers.openai.com/api/docs/guides/api-keys)

~~~dotenv
MEDICAL_LLM_URL=https://api.openai.com/v1/chat/completions
MEDICAL_LLM_MODEL=gpt-4.1-mini
MEDICAL_LLM_API_KEY=YOUR_PROJECT_API_KEY
~~~

- Sau khi nạp lại cấu hình, `/health` báo `services.llm = configured` khi đủ tham số. Trạng thái này phản ánh cấu hình. Lần gọi thực tế mới xác nhận được khóa và khả năng phản hồi. [Dịch vụ kiểm tra trạng thái](backend/app/services/health_service.py)
- LLM chỉ được gọi khi có quyền `store_health_profile`, `llm_explanation`, kết quả `ready` và có gợi ý. Payload gồm mã mục, số liệu liên quan và hai cách viết. Mã mục có thể cho biết nhóm bệnh. Ảnh, tên, mã hồ sơ và token phiên nằm ngoài payload. Nhóm cần rà chính sách lưu dữ liệu của nhà cung cấp trước khi bật cho hồ sơ thật. [Dịch vụ gợi ý](backend/app/services/medical_advice.py) · [Kiểm soát dữ liệu API](https://developers.openai.com/api/docs/guides/your-data)
- LLM trả `{"shortIds":["HTN_SODIUM"]}`. Backend xác thực mã theo kết quả truy xuất rồi chọn cách viết. Số liệu, cảnh báo và nguồn do backend quyết định. Khi thiếu cấu hình hoặc quyền, quá thời gian chờ 8 giây, hoặc phản hồi lỗi, ứng dụng dùng lại cách viết mặc định. [Bộ gọi LLM](backend/app/services/medical_llm.py)

## Giới hạn và kiểm thử

- Độ phủ theo món quyết định số chỉ số có thể đối chiếu. Dữ liệu bổ sung có 206 giá trị ước tính trên 107 món trong danh mục 163 món và chỉ phục vụ hiển thị. Gram từ model cần người dùng rà lại, nhất là khi nhiều ảnh chụp cùng một phần ăn. [Danh mục](data/knowledge_base/vietfood/data/food_kb.json) · [Dữ liệu ước tính](data/knowledge_base/vietfood/data/nutrition_estimates.json)
- Với hỏi đáp tự do, mô-đun demo có thể dùng để đánh giá chất lượng tìm đoạn, phạm vi áp dụng và độ đúng của trích dẫn trước khi nối vào ứng dụng. [Mô-đun thử nghiệm](ai/src/rag/vietfood_kb.py)
- Nhánh này có các bài kiểm thử chung cho truy xuất, API và luồng bữa ăn. Bộ kiểm thử cục bộ dùng 10 hồ sơ giả lập và phản hồi LLM mô phỏng được giữ trên máy phát triển. [Kiểm thử truy xuất](ai/tests/evaluation/test_vietfood_nutrition.py) · [Kiểm thử luồng bữa ăn](backend/tests/test_meal_flow_integration.py)
