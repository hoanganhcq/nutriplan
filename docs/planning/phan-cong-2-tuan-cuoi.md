# NutriPlan — Phân công hai tuần cuối

Cập nhật: **01/12/2026**.

Kế hoạch gồm **12 task chính** để đưa lên Coreach, tập trung hoàn thiện sản phẩm, đánh giá HCI/AI và chuẩn bị bảo vệ. Mỗi task có checklist, người phụ trách, thành viên hỗ trợ và kết quả cần bàn giao.

## 1. Cách dùng kế hoạch

- **N1–N14** là ngày thứ 1 đến ngày thứ 14 của đợt hoàn thiện. Nhóm điền ngày bắt đầu và đổi sang ngày thực trước khi nhập hạn trên Coreach. Chưa mặc định ngày bảo vệ.
- Mỗi task có **một người phụ trách chính**, người hỗ trợ và kết quả phải nộp.
- Tạo task với tên `[Txx] + tên trong bảng`. Sao chép phần hướng dẫn tương ứng vào mô tả; dùng checklist để cập nhật các bước.
- Mỗi task có thể có nhiều mốc bàn giao. **Giao từng phần đúng mốc để người khác làm tiếp, không chờ đóng cả task.**
- Chỉ chuyển Done sau khi có sản phẩm, bằng chứng và người khác kiểm tra. Các task trong tài liệu chưa được tự động tạo trên Coreach.
- Đối chiếu đề bài, yêu cầu chấm điểm và tài liệu yêu cầu của nhóm trước khi bỏ chức năng bắt buộc. Các mức thử nghiệm đề xuất ở đây không thay thế yêu cầu môn học.

### Cách giao việc và kiểm tra AI

Phần **Giao việc cho AI** trong mỗi task là hướng dẫn hỗ trợ thực hiện, không phải task mới. Người phụ trách chính vẫn chịu trách nhiệm về kết quả. Giao từng phần có thể kiểm tra, ví dụ sửa thông báo lỗi hoặc viết chương trình tính chỉ số, thay vì yêu cầu AI tự hoàn thành toàn bộ task lớn.

1. **Trước khi giao:** chọn bước cụ thể và chuẩn bị theo mục **Đầu vào cụ thể và cách chọn** của task. Các prompt bên dưới đã có phần việc mặc định, tệp và ca kiểm tra cụ thể. Gửi kèm mục đầu vào, phạm vi và prompt; nếu chọn phần việc khác, thay đúng dòng được hướng dẫn trước khi gửi. Không cần tự nghĩ nội dung để điền vào dấu ngoặc.
2. **Khi thực hiện:** dùng nhánh và thư mục làm việc riêng nếu có nhiều Agent. Mỗi vùng mã chỉ có một bên đang sửa; thống nhất trước các thay đổi dùng chung. Ghi rõ tài nguyên/công cụ được dùng và điểm dừng khi thiếu dữ liệu hoặc vượt phạm vi.
3. **Khi nhận kết quả:** yêu cầu AI nêu đã sửa gì, tệp nào, đã chạy kiểm tra nào, kết quả thật và phần chưa kiểm tra. Người phụ trách đọc thay đổi, tự thử lại ca quan trọng và nhờ thành viên hỗ trợ kiểm tra chéo trước khi chuyển Done.

**Quy tắc gửi kèm mọi prompt:**

```text
Chỉ làm phần việc được giao, trong phạm vi tệp và dữ liệu đã chỉ định.
Đọc hiện trạng trước khi sửa; giữ các thay đổi của người khác.
Thiếu đầu vào thì liệt kê phần thiếu và tiếp tục phần độc lập có đủ căn cứ.
Không tự đổi yêu cầu, hợp đồng API, cấu trúc DB, model hoặc quy tắc đã chốt.
Thay đổi các phần đó, thêm thư viện, ghi DB hoặc triển khai cần người phụ trách xác nhận phạm vi trước.
Không xóa/reset dữ liệu, lộ bí mật, tạo số liệu/bằng chứng giả hoặc bỏ test để báo đạt.
Ghi riêng kết quả thật, giả lập, giả định và phần chưa chạy.
Kết thúc bằng: sản phẩm/tệp thay đổi; kiểm tra đã chạy và kết quả;
vấn đề còn lại; việc người phụ trách cần kiểm tra. Không tự chốt task Done.
```

**Ghi trên Coreach:** bổ sung ngay trong mô tả hoặc bình luận `Phần giao AI / bản mã và dữ liệu đầu vào / phạm vi / kết quả AI / người kiểm tra / bằng chứng / phần còn vướng`. Không đưa token, mật khẩu, thông tin liên hệ hay hồ sơ sức khỏe thật vào prompt/log dùng chung. Với kiểm thử, chốt kỳ vọng trước; không để AI tự thay kỳ vọng theo kết quả nó vừa tạo.

**Quy ước đầu vào:** tên gói như `T01-Yeu-cau` hoặc `T07-Phieu-quan-sat` bên dưới là nhãn đề xuất cho tài liệu/tệp đính kèm, chưa phải các tệp đã có sẵn. Có thể giữ tên tệp hiện tại và ghi rõ nó tương ứng với gói nào trong Coreach. Gói chưa có thì ghi “chưa có”; AI chỉ làm phần đủ đầu vào. Không coi ví dụ, người dùng giả định hoặc địa chỉ chạy mặc định là thông tin đã được nhóm xác nhận.

**Bản mã dùng chung:** mặc định là thư mục dự án đang mở khi giao việc. Yêu cầu AI ghi nhánh, mã commit từ `git rev-parse HEAD` và thay đổi chưa commit bằng `git status --short` trước khi làm; mã commit đơn lẻ không mô tả các thay đổi chưa commit. Với bản đóng gói T10–T12, dùng đúng bản đã chốt trong manifest, không tự chọn bản mới hơn. Các đường dẫn trong prompt tính từ thư mục gốc dự án.

## 2. Danh sách 12 task cần tạo trên Coreach

| Mã | Tên task | Phụ trách chính | Người hỗ trợ | Hạn cuối | Phần cần giao sớm |
|---|---|---|---|---|---|
| [T01](#t01) | Chốt yêu cầu và danh sách việc còn thiếu | Hoàng Anh | Huy, Công, Việt Anh | N2 | Phạm vi ban đầu trong N1 |
| [T02](#t02) | Hoàn thiện bản thiết kế và cách sử dụng giao diện | Quang Huy | Hoàng Anh, Công, Việt Anh | N4 | Sơ đồ và bản mẫu N2 |
| [T03](#t03) | Chuẩn bị dữ liệu món ăn và quy tắc có nguồn | Việt Anh | Công, Huy, Hoàng Anh | N3 | Gói dữ liệu tối thiểu N2 |
| [T04](#t04) | Chạy bản chung và nối các chức năng chính | Danh Công | Huy, Việt Anh | N3 | Môi trường chung N2 |
| [T05](#t05) | Hoàn thiện giao diện ghi bữa ăn và thực đơn | Quang Huy | Công, Việt Anh, Hoàng Anh | N6 | Luồng chính N3; thông báo N4; sửa sai N5 |
| [T06](#t06) | Thử AI, sửa dữ liệu và chốt phiên bản sử dụng | Việt Anh | Công, Huy, Hoàng Anh | N11 | Kết quả ảnh N6; tình huống đề xuất N7; báo cáo N10 |
| [T07](#t07) | Cho người dùng thử và tổng hợp vấn đề | Hoàng Anh | Huy, Công, Việt Anh | N9 | Kịch bản N3; vấn đề đợt đầu N6 |
| [T08](#t08) | Sửa lỗi HCI và kiểm tra khả năng sử dụng giao diện | Quang Huy | Hoàng Anh, Công, Việt Anh | N10 | Rà giao diện lần đầu N3 |
| [T09](#t09) | Kiểm tra và sửa lỗi API, quyền truy cập và xử lý chậm | Danh Công | Huy, Việt Anh, Hoàng Anh | N10 | Kết quả API/quyền truy cập N5 |
| [T10](#t10) | Chuẩn bị bản demo, hướng dẫn chạy và dự phòng | Danh Công | Việt Anh, Huy, Hoàng Anh | N13 | Bản đóng gói và phần báo cáo kỹ thuật N11 |
| [T11](#t11) | Hoàn thiện tài liệu giao diện và kiểm tra bản cuối | Quang Huy | Hoàng Anh, Công, Việt Anh | N12 | Phần giao diện cho báo cáo N11 |
| [T12](#t12) | Hoàn thiện báo cáo, slides và diễn tập bảo vệ | Hoàng Anh | Huy, Công, Việt Anh | N14 | Báo cáo N12; slides và diễn tập N13 |

Phân công chính: **Hoàng Anh 3 task; Huy 4 task; Công 3 task; Việt Anh 2 task**. Số task không biểu thị khối lượng bằng nhau; các task được chia theo đầu ra và chuyên môn.

## 3. Hướng dẫn từng task

<a id="t01"></a>

### T01 — Chốt yêu cầu và danh sách việc còn thiếu

**Phụ trách:** Hoàng Anh. **Hạn:** N2. **Bắt đầu từ:** đề bài, yêu cầu chấm điểm, WBS và sản phẩm hiện có.

**Hỗ trợ:** Huy kiểm tra giao diện; Công kiểm tra API/database; Việt Anh xác nhận phần AI và dữ liệu làm được.

**Checklist cần làm:**

- [ ] Gom tài liệu yêu cầu, khảo sát, Figma và bằng chứng nhóm đang giữ; không làm lại tài liệu đã có và còn dùng được.
- [ ] Cùng từng thành viên chạy thử phần đã làm. Ghi rõ đã chạy đúng, chạy lỗi, chưa làm hoặc chưa có bằng chứng.
- [ ] Chốt chức năng bắt buộc và nhóm người dùng chính. Thiếu nghiên cứu thì ghi là giả định cần kiểm chứng, không ghi thành kết quả khảo sát.
- [ ] Lập một danh sách việc/lỗi còn lại, gắn vào T02–T12 và nêu cách kiểm tra. Chốt các yêu cầu giao diện ở mục 5.
- [ ] Ghi quyết định khi cần giảm phạm vi: phần bị giảm, lý do, ảnh hưởng và người xác nhận theo quy trình môn học.

**Cần nộp:** một bảng `Yêu cầu / tình trạng / task xử lý / người phụ trách / cách kiểm tra / bằng chứng`, kèm phạm vi được nhóm thống nhất. Lưu tại [khu vực kế hoạch](./) hoặc gắn đường dẫn bản chung vào Coreach.

**Xong khi:** yêu cầu bắt buộc không bị bỏ sót, mỗi việc còn lại có người nhận; cả nhóm xác nhận phần liên quan. Giao phạm vi ban đầu trong N1 để T02 và T03 bắt đầu song song.

#### Giao việc cho AI — T01

**Ngữ cảnh cần cung cấp:** đề bài/yêu cầu chấm điểm mới nhất, yêu cầu nhóm đã chốt, link hoặc bản xuất Figma, danh sách chức năng, bản mã hiện tại và bằng chứng đã có. Có thể gửi [README](../../README.md), [kiến trúc](../architecture/system-architecture.md) và tài liệu liên quan; ghi tài liệu nào còn cần đối chiếu với code.

**Phạm vi AI:** đọc tài liệu/mã, lập bảng đối chiếu và dự thảo danh sách việc còn thiếu trong [khu vực kế hoạch](./). Không sửa mã sản phẩm, tự đổi phân công, bỏ yêu cầu hoặc coi có mã là đã chạy đạt.

**Prompt mẫu:**

```text
Hỗ trợ T01 trên thư mục dự án đang mở; ghi nhánh, commit và thay đổi chưa commit.
Đối chiếu gói T01-Yeu-cau với README.md, docs/architecture/system-architecture.md
và chức năng hiện có. Dùng T01-Bang-chung để xác nhận những phần đã chạy thật.
Lập bảng: yêu cầu, bằng chứng hiện có, phần còn thiếu, task T02–T12 xử lý,
người liên quan và cách kiểm tra. Phân biệt đã thấy mã với đã có kết quả chạy.
Đánh dấu giả định, tài liệu mâu thuẫn và câu hỏi cần nhóm quyết định.
Chỉ soạn bảng/danh sách; không đổi phạm vi hay sửa mã.
Trả bản đối chiếu có vị trí bằng chứng và danh sách ưu tiên để Hoàng Anh chốt.
```

**Đầu vào cụ thể và cách chọn:**

- Hoàng Anh đính kèm **`T01-Yeu-cau`**: đề bài/yêu cầu chấm điểm bản mới nhất, chức năng bắt buộc và các quyết định phạm vi đã được nhóm đồng ý. Đánh dấu rõ phần còn chờ xác nhận; tài liệu kiến trúc không tự thay thế đề bài.
- Đính kèm **`T01-Bang-chung`**: link Figma và bảng `Chức năng / bước đã thử / kết quả / ảnh hoặc log / ngày thử / bản mã`. Chưa thử thì ghi chưa thử, không cần tạo bằng chứng cho đủ.
- Lần giao này chỉ **rà và lập bảng**, không sửa sản phẩm. AI đọc bản mã đang mở thay vì yêu cầu Hoàng Anh đoán hoặc gõ mã commit.

**Người thực hiện phải làm:** Hoàng Anh cung cấp đúng bản yêu cầu, kiểm tra từng kết luận quan trọng; nhờ Huy/Công/Việt Anh xác nhận phần chuyên môn. Quyết định phạm vi và trạng thái hoàn thành do nhóm xác nhận.

**Kết quả cần nhận từ AI:** bảng đối chiếu có nguồn/vị trí, lỗ hổng có thể kiểm tra, danh sách câu hỏi và đề xuất ưu tiên. Chưa có bằng chứng thì phải ghi chưa xác nhận.

<a id="t02"></a>

### T02 — Hoàn thiện bản thiết kế và cách sử dụng giao diện

**Phụ trách:** Quang Huy. **Hạn cuối:** N4; giao sơ đồ và bản mẫu N2. **Cần:** phạm vi ban đầu từ T01.

**Hỗ trợ:** Hoàng Anh cung cấp người dùng/kịch bản; Công kiểm tra API có đáp ứng được không; Việt Anh nêu trường hợp AI sai hoặc thiếu dữ liệu.

**Checklist cần làm:**

- [ ] Đi qua các màn hình hiện có, ghi chỗ gây nhầm và việc còn thiếu. Dùng lại thiết kế đang phù hợp, không thiết kế lại toàn bộ.
- [ ] Chia hai nhiệm vụ “ghi nhận/sửa bữa ăn” và “tạo/điều chỉnh thực đơn” thành các bước nhỏ. Ghi thứ tự, điều kiện rẽ nhánh và bước lặp; đây là phân tích nhiệm vụ HTA.
- [ ] Vẽ đường đi giữa các bước, gồm thành công, AI sai, thiếu dữ liệu, quay lại và hủy. Ghi thông tin nào được giữ khi chuyển bước.
- [ ] Cập nhật bản mẫu Figma hoặc bản phác để nhóm xem trước các nhánh quan trọng; bàn giao trong N2.
- [ ] Thống nhất tên gọi, đơn vị, nút chính/phụ/xóa, trạng thái, cách nhóm thông tin và vị trí điều khiển. Áp dụng vào các thành phần giao diện dùng chung trước N4.

**Cần nộp:** hai sơ đồ nhiệm vụ có thứ tự/điều kiện, hai luồng sử dụng, bản giao diện mẫu và bộ quy ước giao diện ngắn. Lưu/link tại [khu vực HCI](../hci/).

**Xong khi:** Hoàng Anh lần theo được các đường thành công/sửa sai; Công và Việt Anh xác nhận thiết kế phù hợp khả năng hệ thống. Người xem nhận ra đang ở bước nào và cần làm gì tiếp. Bản mẫu được phân biệt với phần đã chạy thật.

#### Giao việc cho AI — T02

**Ngữ cảnh cần cung cấp:** kết quả T01, người dùng/bối cảnh đã xác nhận, Figma hoặc ảnh màn hình hiện tại, hai nhiệm vụ chính và các giới hạn API/AI. Cho đọc [các trang chức năng](../../frontend/src/features/), [thành phần giao diện](../../frontend/src/components/) và [styles](../../frontend/src/styles/).

**Phạm vi AI:** soạn HTA, sơ đồ, bản phác và quy ước tại [khu vực HCI](../hci/). Có thể chỉnh thành phần/styles được Huy chỉ định để áp dụng quy ước; thống nhất tệp với T05 trước khi sửa. Không thêm chức năng hoặc thiết kế lại toàn bộ.

**Prompt mẫu:**

```text
Hỗ trợ T02 trên bản mã đang mở, dùng T02-Nguoi-dung và T02-Giao-dien.
Nếu nhóm chưa xác nhận chân dung người dùng, ghi rõ giả định làm việc:
người quản lý bữa ăn gia đình, chưa quen ứng dụng, dùng điện thoại.
Phân rã hai nhiệm vụ ghi bữa ăn và tạo/điều chỉnh thực đơn thành các bước,
có thứ tự, nhánh lỗi, quay lại, hủy và dữ liệu được giữ.
Đề xuất bản phác dựa trên UI hiện có và một bộ quy ước ngắn, dễ áp dụng.
So sánh phương án ở các quyết định quan trọng; ghi giả định cần dùng thử.
Lần này chỉ soạn tài liệu/bản phác tại docs/hci/, không sửa mã giao diện.
Trả sơ đồ, bản phác/quy ước, lý do lựa chọn và điểm cần Huy review.
```

**Đầu vào cụ thể và cách chọn:**

- **`T02-Nguoi-dung`** do Hoàng Anh cung cấp: ai sử dụng, mục tiêu, thiết bị, kinh nghiệm, khó khăn đã quan sát và nguồn khảo sát tương ứng. Chưa có nguồn thì giữ nhãn giả định trong prompt để kiểm chứng ở T07.
- **`T02-Giao-dien`** do Huy cung cấp: link Figma có quyền xem hoặc ảnh các bước chọn thành viên → ghi/sửa bữa → xem lại, và tạo → điều chỉnh thực đơn; kèm quy ước đang dùng. Không có Figma thì AI đọc các trang hiện có và làm bản phác, không tự nhận đã xem Figma.
- Mặc định **làm sơ đồ và bản phác trước**. Khi nhóm đã chốt thiết kế, Huy giao lượt riêng: “Áp dụng quy ước vào `frontend/src/components/Button.jsx`, `Input.jsx`, `Feedback.jsx`, `components.css`; chỉ sửa thành phần có liên quan”. Bàn giao quyền sửa các tệp này với T05 trước khi gửi.

**Người thực hiện phải làm:** Huy cung cấp tình huống cụ thể, tự đi qua từng nhánh và chọn phương án; Hoàng Anh xác nhận nhu cầu, Công/Việt Anh kiểm tra khả thi. Bản phác AI chưa có người thử không được coi là thiết kế đã chứng minh dễ dùng.

**Kết quả cần nhận từ AI:** hai HTA có kế hoạch thực hiện, hai luồng/bản phác, quy ước UI và danh sách giả định/đánh đổi; nếu có sửa mã, có danh sách tệp và ảnh kiểm tra thật.

<a id="t03"></a>

### T03 — Chuẩn bị dữ liệu món ăn và quy tắc có nguồn

**Phụ trách:** Việt Anh. **Hạn cuối:** N3; giao gói tối thiểu N2. **Cần:** phạm vi được chốt từng phần ở T01.

**Hỗ trợ:** Công thống nhất cấu trúc/cách nhập dữ liệu; Huy nêu thông tin cần hiển thị; Hoàng Anh xác nhận phạm vi.

**Checklist cần làm:**

- [ ] Chọn tập món đủ cho các tình huống demo; kiểm tra nguồn, đơn vị, cơ sở khối lượng và các chỉ số dinh dưỡng cần dùng.
- [ ] Đối chiếu tên model nhận diện với món trong dữ liệu. Ghi món chưa ghép được hoặc có nhiều biến thể để người dùng chọn.
- [ ] Với từng quy tắc, ghi nguồn, vị trí tham chiếu, đối tượng áp dụng, phạm vi theo món/bữa/ngày, phiên bản và điều kiện còn thiếu.
- [ ] Giao Công dữ liệu tối thiểu N2; giao Huy ý nghĩa điểm tin cậy, gram ước lượng, nguồn và trạng thái thiếu dữ liệu.
- [ ] Cùng Công kiểm tra dữ liệu sau nhập và quy tắc thực sự được gọi. Không tự đặt ngưỡng bệnh lý hoặc đánh dấu dữ liệu chưa kiểm chứng là đã xác minh.

**Cần nộp:** tập món/quy tắc có nguồn, gói dữ liệu để nhập, bảng thông tin cho giao diện và danh sách phần chưa hỗ trợ. Lưu/link tại [báo cáo VietFood](../reports/vietfood/).

**Xong khi:** Công nhập và dùng được dữ liệu, Huy hiểu thông tin phải hiển thị; dữ liệu chưa đủ căn cứ được giữ đúng trạng thái thiếu.

#### Giao việc cho AI — T03

**Ngữ cảnh cần cung cấp:** tập món demo đã chọn, tài liệu nguồn thực và vị trí tham chiếu, schema/đơn vị, tiêu chí đủ dữ liệu và yêu cầu nhập từ Công. Cho đọc [KB VietFood](../../data/knowledge_base/vietfood/), [schema DB](../../backend/app/db/schema.sql), [xử lý KB](../../ai/src/rag/vietfood_kb.py) và [kết nối VietFood](../../backend/app/services/vietfood.py).

**Phạm vi AI:** kiểm tra dữ liệu, lập gói đề xuất/ánh xạ và chương trình kiểm tra; lưu kết quả tại [báo cáo VietFood](../reports/vietfood/). Sửa dữ liệu nguồn chỉ trong danh sách bản ghi đã được Việt Anh kiểm tra. Không tự ghi DB, đổi cờ xác minh hoặc suy ra quy tắc y khoa.

**Prompt mẫu:**

```text
Hỗ trợ T03: kiểm tra các món Việt Anh đã chọn trong T03-Mon-demo.
Đọc data/knowledge_base/vietfood/data/model_mapping.json,
data/knowledge_base/vietfood/data/sources.json,
data/knowledge_base/vietfood/schemas/kb_schema.json
và backend/app/db/schema.sql để đối chiếu cấu trúc.
Chỉ dùng bằng chứng nguồn trong T03-Nguon; chưa có danh sách món thì chỉ rà
cấu trúc và báo cần Việt Anh chọn món, chưa tạo gói nhập dữ liệu.
Tìm trường thiếu, đơn vị/cơ sở khối lượng không rõ, bản ghi trùng và tên ghép mơ hồ.
Lập bảng từng món/quy tắc: nguồn, vị trí, phạm vi áp dụng, phiên bản,
dữ liệu còn thiếu và có đủ điều kiện cho chức năng nào.
Không điền số đoán, thay null bằng 0 hoặc tự đánh dấu verified/active.
Trả gói dữ liệu đề xuất, báo cáo lỗi và chương trình/lệnh kiểm tra đã dùng.
Tách rõ phần đủ căn cứ với phần cần Việt Anh xác minh.
```

**Đầu vào cụ thể và cách chọn:**

- **`T03-Mon-demo`**: bảng `ID món trong KB / tên món / dùng cho bữa hay thực đơn / biến thể cần chọn / bản ghi được phép sửa`. Việt Anh chọn món xuất hiện trong kịch bản demo và ca T06, ưu tiên món có nguồn phù hợp; không giao AI tự chọn món chỉ để dễ chạy.
- **`T03-Nguon`**: bản nguồn hoặc link truy cập được, trang/bảng/dòng, phiên bản, đơn vị và cơ sở tính như trên 100 g hay một khẩu phần. Cung cấp cả quy tắc/đối tượng áp dụng đã được kiểm tra nếu cần ca đánh giá thành công.
- Prompt mặc định chỉ **rà và đề xuất gói nhập**. Nếu cho sửa nguồn, Việt Anh ghi chính xác các ID được sửa trong bảng; không cho ghi DB ở lượt này.
- Khi đã kiểm tra và duyệt, Việt Anh đặt nhãn **`T03-Ban-giao`** cho gói dùng ở T04: dữ liệu, phiên bản, danh sách ID, nguồn và phần chưa hỗ trợ. Gói đề xuất chưa được duyệt không dùng nhãn bàn giao này.

**Người thực hiện phải làm:** Việt Anh mở kiểm tra nguồn, đơn vị và phạm vi các bản ghi/quy tắc sẽ dùng; chốt tập được phép nhập. Công kiểm tra cấu trúc và thử nhập theo quy trình đã xác nhận; Huy kiểm tra thông tin hiển thị.

**Kết quả cần nhận từ AI:** gói dữ liệu có thể kiểm tra lại, bảng chất lượng/nguồn, chỗ ghép món chưa rõ và kết quả kiểm tra. Bản đề xuất của AI chưa đồng nghĩa đã được xác minh.

<a id="t04"></a>

### T04 — Chạy bản chung và nối các chức năng chính

**Phụ trách:** Danh Công. **Hạn:** N3; có môi trường chung N2. **Cần:** mã hiện có và gói tối thiểu T03; không chờ đóng toàn bộ T03 mới chuẩn bị môi trường.

**Hỗ trợ:** Huy nối giao diện; Việt Anh kiểm tra model, dữ liệu và quy tắc.

**Checklist cần làm:**

- [ ] Chuẩn bị FE–backend–MySQL–VietFood theo [README](../../README.md), ghi bản mã và cấu hình không chứa bí mật. Không tự reset database.
- [ ] Kiểm tra `/health`, danh mục món và hồ sơ giả; nhờ Huy mở UI, Việt Anh chạy một ảnh thật. Đủ thư viện/model chưa đồng nghĩa nhận diện chạy đúng.
- [ ] Kiểm tra đường dữ liệu từ API đến database; thống nhất cách dùng `NUTRITION_RULE`, `HEALTH_RULE` và nguồn đi kèm. Không mặc định nhập một bảng là đủ cho mọi chức năng.
- [ ] Nối dữ liệu đã kiểm tra từ T03; bảo đảm nhập lại không tạo trùng. Cung cấp Huy dữ liệu trả về mẫu cho thành công, thiếu dữ liệu và lỗi.
- [ ] Chạy trọn một bữa ăn hợp lệ từ tạo → sửa → đánh giá → xác nhận → xem lại, và một ca thực đơn hợp lệ; thử thêm ca cần từ chối.

**Cần nộp:** bản chạy chung, thông tin phiên bản, mô tả đường dữ liệu và kết quả các ca trên; gắn bằng chứng vào Coreach.

**Xong khi:** Huy kiểm tra được qua giao diện, Việt Anh xác nhận đúng dữ liệu/rule và nhóm nhìn thấy ca thành công lẫn ca từ chối đúng. Nếu chưa đạt N3, Hoàng Anh ghi blocker và điều phối lại; không bỏ kiểm tra để ép demo thành công.

#### Giao việc cho AI — T04

**Ngữ cảnh cần cung cấp:** commit cần tích hợp, kết quả T03, request/response mẫu, lỗi tái hiện và thông tin môi trường không chứa bí mật. Cho đọc [README](../../README.md), [backend/app](../../backend/app/), [api.js](../../frontend/src/services/api.js) và [nutriplan.js](../../frontend/src/services/nutriplan.js).

**Phạm vi AI:** tìm/sửa lỗi nối luồng ở các router, service, repository và lớp gọi API được Công/Huy chỉ định. Đọc schema để đối chiếu; thay đổi schema, hợp đồng dùng chung, migration/seed hoặc ghi DB phải được Công xác nhận trước. Phần giao diện còn lại thuộc T05.

**Prompt mẫu:**

```text
Hỗ trợ T04 trên bản mã đang mở, dùng T04-Moi-truong và T04-Loi-tich-hop.
Dùng gói dữ liệu T03-Ban-giao có phiên bản và danh sách ID đã được xác nhận.
Lần này lần theo luồng tạo/sửa/đánh giá/xác nhận bữa ăn theo docs/E2E_TESTING.md.
Chỉ sửa backend/app/routers/meals.py, backend/app/services/meal_service.py
và backend/tests/test_meal_flow_integration.py khi liên quan lỗi đã tái hiện.
Giữ hợp đồng API và các điều kiện kiểm tra hiện hành.
Kiểm tra một luồng bữa ăn hợp lệ, một thực đơn hợp lệ và ca thiếu dữ liệu.
Nếu cần đổi schema/hợp đồng hoặc chạy thao tác DB ngoài phạm vi đã cho,
nêu đề xuất và phần bị chặn trước khi thực hiện.
Trả bản sửa, request/response đã che thông tin riêng, kết quả chạy và phần còn thiếu.
```

**Đầu vào cụ thể và cách chọn:**

- Công cung cấp **`T04-Moi-truong`**: URL frontend/backend thực tế, tên DB, provider AI, trạng thái dịch vụ, quyền thao tác và cách hoàn lại dữ liệu. Local theo hướng dẫn hiện có là frontend `http://127.0.0.1:5173`, backend `http://127.0.0.1:8000`; phải kiểm tra máy đang chạy đúng trước khi dùng, không gửi mật khẩu/token.
- **`T04-Loi-tich-hop`**: `Bước 1…n / request đã che bí mật / kết quả thực tế / kỳ vọng / log`. Chưa có lỗi tái hiện thì chỉ kiểm tra và ghi kết quả, không sửa mã dựa trên phỏng đoán. **`T03-Ban-giao`** là gói dữ liệu được Việt Anh chốt, không phải toàn bộ dữ liệu chưa kiểm chứng.
- Prompt mặc định xử lý **luồng bữa ăn**. Nếu lỗi ở thực đơn, thay dòng phạm vi bằng `backend/app/routers/menu_plans.py`, `backend/app/services/menu_plan_service.py`, `backend/tests/test_menu_plans.py`. Lỗi ở API adapter frontend giao Huy riêng, không đồng thời mở rộng phạm vi backend.

**Người thực hiện phải làm:** Công chỉ rõ DB/môi trường được dùng, kiểm tra thay đổi và chạy lại luồng thật; Việt Anh xác nhận rule không bị bỏ qua; Huy thao tác từ UI. Không dùng kết quả mock để chốt tích hợp model thật.

**Kết quả cần nhận từ AI:** bản sửa tập trung vào lỗi, mô tả đường dữ liệu, dữ liệu trả về mẫu và log đúng phiên bản. Với ca chưa chạy được, phải nêu nguyên nhân và đầu vào còn thiếu.

<a id="t05"></a>

### T05 — Hoàn thiện giao diện ghi bữa ăn và thực đơn

**Phụ trách:** Quang Huy. **Hạn cuối:** N6. **Cần:** bản mẫu T02, API/dữ liệu từ T03–T04 và kết quả kiểm tra từng phần của T09.

**Hỗ trợ:** Công xử lý API/lưu/hoàn tác; Việt Anh cung cấp nguồn, giới hạn và ý nghĩa kết quả AI; Hoàng Anh góp ý cách dùng/câu chữ.

**Checklist cần làm:**

- [ ] **N3:** hoàn thiện các bước chọn thành viên, ảnh/nhập tay, sửa món/gram, xem dinh dưỡng và xem lại bữa. Luôn rõ đang sửa của ai, bữa/ngày nào và đã lưu chưa.
- [ ] **N4:** có thông báo khi đang tải, thành công, lỗi, không nhận ra món, thiếu dữ liệu hoặc đánh giá cần làm lại; luôn chỉ ra bước tiếp theo. Ngăn gửi lặp và kết quả cũ ghi đè thao tác mới.
- [ ] **N5:** kiểm tra đầu vào; báo lỗi gần chỗ cần sửa, giữ dữ liệu hợp lệ khi lỗi. Hủy sửa/xóa không lưu ngoài ý muốn; hoàn tác phải đổi đúng dữ liệu máy chủ. Thao tác không thể phục hồi cần xác nhận.
- [ ] **N6:** cho người dùng chọn/sửa/bỏ gợi ý AI, chỉnh gram hoặc nhập tay; hiển thị đơn vị, nguồn và phần thiếu đúng dữ liệu thật.
- [ ] Hoàn thiện thực đơn: rõ thành viên/ngày/đầu vào; lý do lấy từ hệ thống; đổi/từ chối/khóa/hoàn tác trong phạm vi API hỗ trợ. Không tạo nguồn hay lý do giả.
- [ ] Thử AI sai, ảnh lỗi, dữ liệu thiếu và không có thực đơn phù hợp. Không báo thành công giả, không gọi điểm tin cậy là độ chính xác hay ngụ ý kết quả đã xác nhận an toàn sức khỏe.

**Cần nộp:** mã giao diện, bảng trạng thái/thông báo và ảnh hoặc video các nhánh chính, kèm kết quả kiểm tra sửa/hủy/hoàn tác. Lưu/link tại [báo cáo kiểm thử](../../tests/reports/).

**Xong khi:** Công xác nhận dữ liệu khớp máy chủ, Việt Anh kiểm tra nội dung AI và Hoàng Anh làm được nhiệm vụ từ đầu đến cuối trên bản chung. Không cần tạo task riêng cho từng màn hình, thông báo hay ô nhập.

#### Giao việc cho AI — T05

**Ngữ cảnh cần cung cấp:** bản mẫu/quy ước T02, response thật T04, metadata T03, ảnh lỗi và ca cần sửa. Cho đọc [CapturePage.jsx](../../frontend/src/features/meal_capture/CapturePage.jsx), [MenuPage.jsx](../../frontend/src/features/menu_planning/MenuPage.jsx), [DiaryPage.jsx](../../frontend/src/features/meal_diary/DiaryPage.jsx) và các hook/service liên quan.

**Phạm vi AI:** sửa các trang/hook/styles frontend được giao; giữ các thành phần dùng chung đang do T02 xử lý. Không tự đổi API/backend, dữ liệu/rule hoặc thêm thông tin giả để hoàn thiện màn hình. Chia lần giao theo một nhánh thao tác cụ thể.

**Prompt mẫu:**

```text
Thực hiện phần xử lý ảnh lỗi và chuyển sang nhập tay của T05 trên bản mã đang mở.
Dùng T05-Thiet-ke và T05-Response; chỉ sửa
frontend/src/features/meal_capture/CapturePage.jsx cùng CSS liên quan
trong frontend/src/styles/meal-flow.css; không sửa thành phần dùng chung.
Giữ thành viên, bữa và dữ liệu nhập đúng khi lỗi;
thể hiện trạng thái rõ, tránh gửi lặp và không báo thành công khi API từ chối.
Kiểm tra ảnh hợp lệ có gợi ý; file sai định dạng; nhận diện thất bại rồi nhập tay;
gram không hợp lệ; API từ chối do thiếu dữ liệu; bấm gửi hai lần và phản hồi muộn.
Phân biệt request được tiếp nhận với bữa ăn đã được đánh giá/xác nhận hợp lệ.
Không đổi hợp đồng API; thiếu trường thì liệt kê để Công/Việt Anh xác nhận.
Trả bản sửa, kết quả test/build phù hợp và ảnh/video UI nếu đã chạy thật.
```

**Đầu vào cụ thể và cách chọn:**

- **`T05-Thiet-ke`**: ảnh/bản mẫu T02 đã được Huy chốt, trạng thái và câu thông báo của nhánh ảnh lỗi → nhập tay. **`T05-Response`**: response thật đã che bí mật cho nhận diện thành công, thất bại và `INSUFFICIENT_DATA`, lấy từ Công ở T04. Không tự đặt tên trường API.
- Prompt mặc định là **ảnh lỗi và nhập tay**. Giao lượt khác bằng cách thay dòng đầu, tệp và bộ ca: **thực đơn** dùng `frontend/src/features/menu_planning/MenuPage.jsx`, thử tạo/điều chỉnh/không có kết quả phù hợp; **xem lại và sửa bữa** dùng `frontend/src/features/meal_diary/DiaryPage.jsx`, thử sửa gram/hủy/xóa và tải lại. Chỉ đưa thao tác undo vào nghiệm thu khi Công xác nhận API hỗ trợ.
- Với mỗi lượt, Huy ghi CSS/hook bổ sung nào được sửa sau khi AI chỉ ra nhu cầu; không mặc định cho sửa cả frontend. Dữ liệu giả dùng để thử phải được ghi nhãn, không thay metadata thật trên giao diện.

**Người thực hiện phải làm:** Huy chốt giao diện/kỳ vọng trước, đọc bản sửa và tự bấm thử cả đường thành công/lỗi; nhờ Công kiểm tra dữ liệu lưu và Việt Anh kiểm tra câu chữ AI. Test lớp API/build không thay bằng chứng thao tác UI.

**Kết quả cần nhận từ AI:** tệp frontend đã sửa, bảng trạng thái của phần được giao, kết quả kiểm tra và bằng chứng thực. Không có trình duyệt/công cụ thì ghi chưa kiểm tra UI, không tự tạo ảnh chứng minh đã thử.

<a id="t06"></a>

### T06 — Thử AI, sửa dữ liệu và chốt phiên bản sử dụng

**Phụ trách:** Việt Anh. **Hạn cuối:** N11. **Cần:** bản chạy T04, dữ liệu T03; lỗi quan sát từ T05/T07 được tiếp nhận trong quá trình làm.

**Hỗ trợ:** Công chạy API/nhập lại dữ liệu; Huy kiểm tra kết quả trên UI; Hoàng Anh kiểm tra cách trình bày số liệu.

**Checklist cần làm:**

- [ ] **N6:** thử ảnh thật có nhãn món rõ, gồm ảnh dễ, nhiều món, ảnh khó và món ngoài phạm vi. Ghi nguồn ảnh, dự đoán, cảnh báo, thời gian và cấu hình; phân biệt ảnh mới với ảnh đã dùng chọn model/ngưỡng.
- [ ] **N7:** thử ít nhất 10 tình huống đánh giá/đề xuất: đủ dữ liệu, thiếu nguồn/chỉ số, hồ sơ thiếu, dị ứng, bệnh lý chưa hỗ trợ, thay đổi hồ sơ/bữa và không tìm được thực đơn. Viết kỳ vọng trước khi chạy.
- [ ] Sửa lỗi ghép món, đơn vị và dữ liệu ở đúng nguồn; cùng Công kiểm tra nhập lại không trùng và thử lại các ca bị ảnh hưởng. Không đoán giá trị thiếu hoặc thay bằng 0.
- [ ] **N10:** tổng hợp kết quả nhận diện, ghép món, dinh dưỡng và giới hạn riêng biệt. Nêu số mẫu/cách tính; không tính sai số gram khi chưa có cân đo thật, không dùng test dữ liệu để tuyên bố model nhận diện tốt.
- [ ] **N11:** chốt checkpoint, cấu hình, phiên bản dữ liệu/quy tắc; giao tập ảnh/hồ sơ mẫu và kết quả mong muốn cho Công, Huy. Gửi phần AI/dữ liệu/nguồn cho báo cáo.

**Cần nộp:** bảng ảnh và kết quả, bảng ≥10 ca thử, thay đổi dữ liệu, báo cáo AI, phần viết chuyên môn và danh sách model/cấu hình/tệp bàn giao. Lưu/link tại [báo cáo VietFood](../reports/vietfood/).

**Xong khi:** Công chạy lại được một phần kết quả; Huy hiểu các thông tin cần hiển thị; số liệu có căn cứ và giới hạn được nêu rõ. Nếu đổi model/rule sau khi chốt, phải cập nhật và thử lại phần liên quan.

#### Giao việc cho AI — T06

**Ngữ cảnh cần cung cấp:** danh sách ảnh có nhãn do người xác nhận, quyền sử dụng ảnh, phân chia tập dữ liệu, cấu hình/model đã chốt, đầu vào ≥10 ca và kỳ vọng. Cho đọc [adapter AI](../../ai/src/vision/vietfood_adapter.py), [test AI](../../ai/tests/evaluation/), [báo cáo VietFood](../reports/vietfood/) và kết quả T03/T04.

**Phạm vi AI:** viết/chạy chương trình đánh giá, tổng hợp kết quả, đề xuất/sửa lỗi dữ liệu trong bản ghi đã giao và soạn manifest/phần báo cáo. Không tự đổi nhãn chuẩn, checkpoint/ngưỡng hoặc huấn luyện lại để cải thiện số đo; chạy theo tập và tài nguyên Việt Anh chỉ định.

**Prompt mẫu:**

```text
Hỗ trợ T06: đọc ai/models/vietfood/manifest.json, config.json,
release_metadata.json để ghi cấu hình thực tế, không suy phiên bản từ tên file.
Dùng T06-Anh-chuan và T06-Ca-danh-gia do Việt Anh xác nhận;
đối chiếu model/cấu hình với T06-Cau-hinh-da-chot trước khi chạy.
Thiếu hoặc khác cấu hình thì báo lại, chưa chạy phép đo mới. Giữ nguyên nhãn/cấu hình.
Viết/chạy đánh giá, lưu kết quả từng mẫu, lỗi và thời gian;
tính chỉ số phù hợp dữ liệu tham chiếu thực sự có, nêu cách tính và mẫu số.
Tách ảnh đã dùng trước, kết quả tham khảo, kết quả đo mới và ca chưa chạy.
Không suy sai số gram khi không có cân đo. Lỗi ánh xạ cần có bằng chứng trước sửa.
Trả chương trình tái chạy, dữ liệu kết quả gốc, báo cáo và manifest/giới hạn.
```

**Đầu vào cụ thể và cách chọn:**

- **`T06-Cau-hinh-da-chot`**: đường dẫn checkpoint thực, hash/phiên bản, provider, cấu hình/ngưỡng, phiên bản ánh xạ và KB, CPU/GPU được dùng. Việt Anh đối chiếu các tệp model hiện có rồi chốt; không cần đoán tên phiên bản để điền prompt.
- **`T06-Anh-chuan`**: CSV `image_id / đường dẫn / nguồn và quyền sử dụng / nhãn người xác nhận / đã dùng chọn model-ngưỡng hay chưa / gram cân thật nếu có`. Có ảnh dễ, nhiều món, ảnh khó và ngoài phạm vi. Ô gram không có cân đo để trống.
- **`T06-Ca-danh-gia`**: ít nhất 10 dòng `case_id / hồ sơ giả / món-gram / dữ liệu-rule dùng / thao tác / kỳ vọng và căn cứ`. Bao phủ đủ dữ liệu, thiếu nguồn, thiếu chỉ số, thiếu hồ sơ, dị ứng, bệnh lý chưa hỗ trợ, đổi hồ sơ, sửa bữa, không có thực đơn phù hợp và ca hợp lệ. Việt Anh xác nhận kết quả mong muốn trước; thiếu căn cứ thì chưa dùng ca đó để chấm đúng/sai.
- Có đủ ảnh/nhãn mới chạy phần nhận diện; có đủ hồ sơ/kỳ vọng mới chạy phần đánh giá/đề xuất. Có thể giao hai lượt độc lập trong cùng T06, không cần chờ đủ cả hai.
- Sau khi chốt bản sử dụng, Việt Anh bàn giao **`T06-Ban-giao`** cho T10/T11: manifest model/cấu hình/KB/rule, hash hoặc phiên bản, vị trí tệp và cách lấy, tập mẫu/kỳ vọng cùng giới hạn. Đây là kết quả T06, không phải đầu vào đã mặc định có sẵn.

**Người thực hiện phải làm:** Việt Anh chốt nhãn/kỳ vọng trước khi chạy, kiểm tra cách tính và đối chiếu một số mẫu đúng/sai; Công tái chạy một phần độc lập. Mọi sửa nhãn hoặc cấu hình cần ghi lý do/phiên bản và đánh giá lại đúng tập phù hợp.

**Kết quả cần nhận từ AI:** chương trình/lệnh, manifest, output từng ảnh/ca, bảng chỉ số, lỗi và giới hạn. Báo cáo phải truy ngược được tới dữ liệu gốc; không chỉ nhận một tỷ lệ tổng hợp.

<a id="t07"></a>

### T07 — Cho người dùng thử và tổng hợp vấn đề

**Phụ trách:** Hoàng Anh. **Hạn cuối:** N9. **Cần:** phạm vi T01, bản mẫu T02 và bản chạy tối thiểu T04/T05.

**Hỗ trợ:** Huy quan sát thao tác; Công trực môi trường; Việt Anh kiểm tra người dùng hiểu kết quả AI thế nào.

**Checklist cần làm:**

- [ ] Tuyển người từ N1; **N3** có kịch bản, phiếu ghi và lịch, mục tiêu ít nhất 5 người phù hợp. Xin đồng ý khi ghi âm/quay; dùng dữ liệu giả.
- [ ] Chọn khoảng 4–5 nhiệm vụ theo mục tiêu, không chỉ sẵn nút cần bấm. Định nghĩa cách xác định hoàn thành, thời gian, lỗi, trợ giúp và phản hồi sau tác vụ.
- [ ] **N4–N6:** tổ chức đợt đầu khoảng 3 người; ghi phiên bản. Không hướng dẫn trước; trợ giúp hoặc sự cố môi trường phải được ghi riêng. Giao vấn đề cho Huy/Công/Việt Anh ngay sau mỗi phiên.
- [ ] **Trước N9:** hoàn tất các phiên còn lại, tổng hợp hoàn thành độc lập/có hỗ trợ/thất bại, thời gian, lỗi và mức hiểu AI. Báo đúng số người thực, không tạo số liệu cho đủ mẫu.
- [ ] Xếp vấn đề theo mức nghiêm trọng 0–4 (0: không phải lỗi; 1: hình thức; 2: nhỏ; 3: lớn; 4: nghiêm trọng), chọn tối đa 3 vấn đề lớn nhất để ưu tiên; thống nhất cách thử lại với T08. Phân biệt kết quả trước/sau và ảnh hưởng do người cũ đã quen thao tác.

**Cần nộp:** kịch bản, phiếu gốc đã ẩn danh, bảng kết quả, danh sách vấn đề và ca kiểm tra lại. Lưu/link tại [khu vực usability](../hci/usability/).

**Xong khi:** từng kết luận truy được về quan sát thật; mỗi vấn đề cần sửa có người nhận. Huy kiểm tra lại ghi chép, Việt Anh kiểm tra phần hiểu AI. Không chờ hết N9 mới giao lỗi cho nhóm.

#### Giao việc cho AI — T07

**Ngữ cảnh cần cung cấp:** nhiệm vụ/người dùng từ T01/T02, phiên bản sẽ thử, tiêu chí đã chốt; sau buổi thử là phiếu quan sát đã ẩn danh và sự cố môi trường. Dùng [khu vực usability](../hci/usability/) để lưu kịch bản/kết quả được phép chia sẻ.

**Phạm vi AI:** soạn kịch bản/phiếu, kiểm tra câu hỏi dẫn dắt, tổng hợp dữ liệu đã có và đề xuất ưu tiên/retest. Không tự liên hệ người tham gia, đóng vai người thật để tạo dữ liệu, suy đoán lời nói/quan sát hoặc tự quyết định thay người điều phối.

**Prompt mẫu:**

```text
Hỗ trợ T07 ở giai đoạn chuẩn bị, dùng T07-Ke-hoach-thu và kết quả T01/T02.
Soạn 5 nhiệm vụ theo mục tiêu: tạo hồ sơ giả có đồng ý lưu;
ghi bữa từ ảnh; sửa gợi ý sai hoặc nhập tay; xử lý kết quả thiếu dữ liệu;
tạo và điều chỉnh thực đơn trong phạm vi hệ thống hỗ trợ.
Không chỉ sẵn tên nút hoặc cách bấm trong câu giao cho người tham gia.
Với mỗi nhiệm vụ, ghi dữ liệu khởi đầu, kết quả mong muốn, cách xác định
hoàn thành độc lập/có trợ giúp/thất bại và câu hỏi kiểm tra mức hiểu AI.
Trả kịch bản, phiếu quan sát trống và câu hỏi cần Hoàng Anh xác nhận;
chưa có phiên thử thì không tạo kết quả hoặc lời nhận xét của người dùng.
```

**Đầu vào cụ thể và cách chọn:**

- **Trước buổi thử — `T07-Ke-hoach-thu`:** Hoàng Anh ghi nhóm người phù hợp, thiết bị, URL/bản demo sẽ dùng, hồ sơ/ảnh giả để thử, mục tiêu 5 người và các giới hạn cần biết. Mục tiêu tuyển không phải số người đã tham gia. Nếu một nhiệm vụ chưa chạy được, ghi rõ để chờ bản sẵn sàng hoặc chọn bản mẫu phù hợp và ghi loại thử.
- **Sau buổi thử — `T07-Phieu-quan-sat`:** phiếu thật đã ẩn danh, gồm `Mã người / mã tác vụ / phiên bản / thời gian / kết quả / số lần và nội dung trợ giúp / hành vi-lời nói ghi được / sự cố`. Dùng P01, P02…; không gửi tên, liên hệ hoặc hồ sơ sức khỏe thật.
- Khi đã có phiếu thật, **thay toàn bộ prompt chuẩn bị** bằng đoạn sau. Hai lượt vẫn thuộc T07, không tạo thêm task.

```text
Hỗ trợ T07 ở giai đoạn tổng hợp, chỉ dùng T07-Phieu-quan-sat đã được Hoàng Anh duyệt.
Tổng hợp theo từng tác vụ và người tham gia; nêu số phiên thực tế và mẫu số.
Tách hoàn thành độc lập/có trợ giúp/thất bại, sự cố môi trường và dữ liệu còn thiếu.
Mỗi phát hiện dẫn về mã người, tác vụ và quan sát gốc; không đoán lời nói hoặc điền ô trống.
Đề xuất tối đa 3 vấn đề cần ưu tiên, mức nghiêm trọng 0–4, người liên quan
và cách thử lại; phân biệt kết quả trước/sau và người cũ đã quen thao tác.
Trả bảng tổng hợp, danh sách vấn đề và các kết luận cần Hoàng Anh xác nhận.
```

**Người thực hiện phải làm:** Hoàng Anh tuyển người, xin đồng ý, điều phối và xác nhận phiếu; Huy/Việt Anh quan sát theo phân công. Hoàng Anh kiểm tra lại phép tổng hợp và kết luận của AI; giữ thông tin liên hệ/dữ liệu nhạy cảm bên ngoài prompt dùng chung.

**Kết quả cần nhận từ AI:** trước buổi thử là kịch bản/phiếu; sau buổi thử là bảng tổng hợp có truy vết và đề xuất cải tiến. Hai giai đoạn giao riêng; chưa có phiếu thật thì chưa có kết quả người dùng.

<a id="t08"></a>

### T08 — Sửa lỗi HCI và kiểm tra khả năng sử dụng giao diện

**Phụ trách:** Quang Huy. **Hạn cuối:** N10. **Cần:** bản mẫu T02/bản chạy T05 và kết quả từng đợt T07; không chờ T07 đóng toàn bộ.

**Hỗ trợ:** Hoàng Anh và Việt Anh rà độc lập; Công sửa lỗi API/dữ liệu phát hiện trong quá trình thử.

**Checklist cần làm:**

- [ ] **N3:** cùng Hoàng Anh/Việt Anh rà riêng theo 10 nguyên tắc Nielsen rồi tổng hợp. Ghi đây là rà nội bộ, không tự nhận là đánh giá bởi chuyên gia.
- [ ] Đi qua hai nhiệm vụ chính, ở từng bước kiểm tra: mục tiêu phù hợp không, có thấy thao tác cần làm không, có hiểu thao tác không và có hiểu phản hồi không.
- [ ] Nhận vấn đề từ T07, sửa theo ảnh hưởng thực tế; lưu ảnh trước/sau và gắn với bản mã. Nhờ người dùng hoặc người khác làm lại nhiệm vụ để kiểm tra đã hết vướng chưa.
- [ ] Thử màn hình 390×844, 1366×768 và zoom 200%; sửa chỗ cắt/che nội dung, nút khó bấm và tên/thông báo dài. Mục tiêu vùng chạm chính 44×44 CSS px hoặc có giải trình thay thế; đo tương phản chữ thường theo mục tiêu 4,5:1.
- [ ] Dùng bàn phím hoàn thành luồng chính; kiểm tra focus, thứ tự Tab, mở/đóng hộp thoại và trả focus. Kiểm tra nhãn, tên nút biểu tượng, lỗi không chỉ dùng màu và luồng chính với trình đọc màn hình.
- [ ] Lưu kết quả công cụ tự động và kiểm tra thủ công riêng; mục chưa thử ghi chưa thử. Không suy điểm công cụ cao thành chứng nhận toàn bộ WCAG.

**Cần nộp:** phiếu rà nội bộ, danh sách lỗi đã sửa, ảnh trước/sau, kết quả thử lại và checklist mobile/bàn phím/khả năng tiếp cận. Lưu/link tại [khu vực usability](../hci/usability/) và [báo cáo kiểm thử](../../tests/reports/).

**Xong khi:** Hoàng Anh kiểm tra lại được các tác vụ chính, không còn lỗi chặn trong điều kiện đã chốt; vấn đề còn mở có lý do và ảnh hưởng rõ.

#### Giao việc cho AI — T08

**Ngữ cảnh cần cung cấp:** UI/commit cần rà, hai nhiệm vụ chính, lỗi ưu tiên từ T07, quy ước T02 và kích thước/cách kiểm tra ở checklist. Cho đọc [frontend/src](../../frontend/src/); cung cấp truy cập trình duyệt hoặc ảnh/log thật nếu cần đánh giá hình thức.

**Phạm vi AI:** rà nội bộ, ghi vấn đề, sửa UI trong các tệp Huy chỉ định và chạy kiểm tra kỹ thuật. Tránh sửa chồng với T05; giao theo danh sách lỗi hoặc bàn giao phiên bản trước khi bắt đầu. Không coi suy luận từ code/ảnh là quan sát người dùng hoặc đã thử bàn phím/screen reader.

**Prompt mẫu:**

```text
Hỗ trợ T08 trên bản UI được Huy bàn giao sau T05, dùng T08-Loi-uu-tien.
Rà hai luồng ghi/sửa bữa ăn và tạo/điều chỉnh thực đơn tại URL trong T08-Ban-thu.
Rà theo 10 Nielsen và bốn câu hỏi ở từng bước của hai nhiệm vụ;
tách vấn đề quan sát được, suy luận và phần chưa kiểm tra.
Chỉ sửa các tệp ghi ở từng lỗi trong T08-Loi-uu-tien;
chưa có danh sách tệp được Huy giao thì chỉ báo lỗi, không sửa mã.
Giữ quy ước T02 và hành vi API. Thử 390×844, 1366×768 và zoom 200%;
kiểm tra Tab/Shift+Tab, kích hoạt bằng bàn phím, đóng/mở hộp thoại và trả focus,
nhãn/tên nút, thông báo không chỉ dựa vào màu và tương phản chữ thường 4,5:1.
Với screen reader hoặc người dùng thật, ghi rõ ai/công cụ nào đã thử;
không tự kết luận đạt nếu chưa chạy. Trả lỗi, bản sửa, trước/sau và kết quả retest.
```

**Đầu vào cụ thể và cách chọn:**

- **`T08-Ban-thu`**: Huy ghi URL thực, commit/thay đổi chưa commit, thiết bị/trình duyệt, dữ liệu giả, quy ước T02 và thời điểm T05 bàn giao vùng mã. Mặc định kiểm tra hai luồng trên; lần rà đầu chưa có lỗi T07 vẫn thực hiện được.
- **`T08-Loi-uu-tien`**: bảng `Mã lỗi / mã quan sát T07 nếu có / bước tái hiện / hành vi mong muốn / mức nghiêm trọng / tệp được sửa / người kiểm tra lại`. Huy ưu tiên lỗi chặn nhiệm vụ, mất dữ liệu hoặc không thao tác bằng bàn phím trước lỗi hình thức. Không tự bịa ID T07; lỗi rà mới dùng ID HCI-01, HCI-02…
- Nếu chỉ có ảnh/code, AI chỉ được báo phát hiện hoặc nghi vấn từ nguồn đó. Huy tự thử các bước cần trình duyệt và trình đọc màn hình; NVDA trên Windows là một lựa chọn nếu máy đã có, phải ghi đúng công cụ thực dùng.

**Người thực hiện phải làm:** Huy xác nhận lỗi và phương án, tự dùng bàn phím/thiết bị kiểm tra; Hoàng Anh thử lại các tác vụ quan trọng và đối chiếu quan sát T07. Người có công cụ phù hợp thực hiện phần AI không truy cập được.

**Kết quả cần nhận từ AI:** danh sách vấn đề có bước tái hiện, tệp sửa, ảnh/số đo/log thực, kiểm tra đã chạy và phần còn thiếu. Kết quả công cụ tự động phải tách với kiểm tra thủ công và người dùng.

<a id="t09"></a>

### T09 — Kiểm tra và sửa lỗi API, quyền truy cập và xử lý chậm

**Phụ trách:** Danh Công. **Hạn cuối:** N10; giao kiểm tra API/quyền N5. **Cần:** bản tích hợp T04 và lỗi từ các đợt thử.

**Hỗ trợ:** Huy cung cấp request/UI và kiểm tra sửa sai; Việt Anh xác nhận kết quả dữ liệu/model; Hoàng Anh đối chiếu yêu cầu.

**Checklist cần làm:**

- [ ] **N5:** kiểm tra ca hợp lệ, dữ liệu thiếu, sửa hồ sơ/bữa làm đánh giá cũ mất hiệu lực, file sai và quyền sở hữu. Tách test giả lập, DB, UI và model thật; HTTP 200 chưa đủ để kết luận đạt.
- [ ] Dùng hai phiên giả A/B để kiểm tra đọc/sửa/xóa chéo; thử trước/sau khi đồng ý lưu hồ sơ. Kiểm tra cả API cũ nếu còn dùng; ẩn nút trên UI không thay kiểm tra quyền backend.
- [ ] Thử xóa dữ liệu giả, đọc lại và kiểm tra bản ghi liên quan/log. Mô tả đúng phần được xóa; không lộ token hoặc thông tin riêng.
- [ ] Thử model/API lỗi hoặc chậm, request lặp và kết quả về muộn. Thống nhất với Huy cách báo lỗi, ngừng chờ và tiếp tục; không báo backend đã hủy nếu thực tế vẫn chạy.
- [ ] Sửa lỗi ưu tiên và chạy lại ca liên quan. Xác nhận đúng database/cơ chế rollback trước test tích hợp; không chạy migration/seed và test đồng thời trên cùng DB.

**Cần nộp:** mã/test sửa lỗi và bảng `Ca thử / đầu vào / kỳ vọng / kết quả / loại kiểm tra / phiên bản / bằng chứng`; ghi rõ mục chưa chạy. Lưu/link tại [báo cáo kiểm thử](../../tests/reports/).

**Xong khi:** Huy kiểm tra hành vi trên UI, Việt Anh kiểm tra dữ liệu; không còn lỗi chặn của phạm vi đã chốt. Không bỏ kiểm tra quyền/nguồn để làm demo chạy qua.

#### Giao việc cho AI — T09

**Ngữ cảnh cần cung cấp:** lỗi tái hiện, bảng quyền/kỳ vọng nghiệp vụ đã xác nhận, request/response mẫu, commit và cấu hình kiểm thử đã che bí mật. Cho đọc [backend/tests](../../backend/tests/), [ownership.py](../../backend/app/services/ownership.py), [consent_service.py](../../backend/app/services/consent_service.py) và các service/router thuộc ca giao.

**Phạm vi AI:** viết/chạy test và sửa lỗi backend trong danh sách được Công chọn; môi trường test có dữ liệu giả và cơ chế hoàn lại được xác nhận. Không reset DB, tự bật nhóm test tạo/xóa DB, đổi chính sách quyền hoặc xóa/bỏ test để báo đạt.

**Prompt mẫu:**

```text
Hỗ trợ T09: ưu tiên quyền truy cập giữa hai phiên giả, dùng T09-Ca-kiem-thu.
Ghi baseline trước sửa, tái hiện lỗi và viết test cho hành vi cần bảo vệ.
Chỉ sửa backend/app/services/ownership.py và backend/tests/test_e2e_api.py
cho lỗi quyền đã tái hiện; lỗi ở router/service khác thì đề xuất tệp trước.
Giữ chính sách quyền và các kiểm tra nguồn/rule.
Dùng T09-Moi-truong; mặc định chạy test cô lập/mock trước, không ghi DB.
Chỉ chạy tích hợp khi Công xác nhận môi trường và rollback, tách với DB/model thật;
chưa có quyền hoặc cơ chế hoàn lại thì dừng phần ghi DB và báo thiếu điều kiện.
Không sửa kỳ vọng hay bỏ test để làm kết quả đạt.
Trả bản sửa, test, lệnh/log, kết quả trước/sau và rủi ro hoặc ca chưa kiểm tra.
```

**Đầu vào cụ thể và cách chọn:**

- **`T09-Ca-kiem-thu`**: Công chốt `Mã ca / dữ liệu giả / phiên sở hữu / phiên gọi / request / mã và nội dung phản hồi kỳ vọng / dữ liệu phải giữ nguyên / căn cứ`. Mặc định dùng phiên A tạo dữ liệu, phiên B thử xem/sửa/xác nhận/xóa của A; không được trả dữ liệu hoặc thay đổi dữ liệu ngoài quyền. Mã 403/404 cụ thể lấy từ hợp đồng đã chốt, không tự áp một mã cho mọi endpoint.
- **`T09-Moi-truong`**: URL API, DB `nutriplan` thực tế, trạng thái schema/dữ liệu, nhóm test được chạy, cơ chế rollback và thời điểm không có migration/seed. Tài liệu hiện có dùng chung DB development; không giả định đã có DB test riêng. Chưa xác nhận điều kiện thì chỉ chạy ca mock/cô lập.
- Nếu chọn **consent/xóa**, thay phạm vi thành `backend/app/services/consent_service.py`, `backend/tests/test_profiles.py`, `backend/tests/test_e2e_api.py` sau khi đọc ca liên quan. Nếu chọn **chậm/response muộn**, Công phải chỉ rõ API, thời hạn trong cấu hình và test liên quan; lỗi hiển thị response cũ giao Huy ở T05. Mỗi lượt chỉ chọn một nhóm ca, giữ nguyên kỳ vọng đã duyệt.

**Người thực hiện phải làm:** Công chốt kỳ vọng/quyền và môi trường, kiểm tra diff và tự chạy lại ca quan trọng bằng hai phiên giả; Huy kiểm tra UI, Việt Anh xác nhận kết quả dữ liệu. Kiểm tra cả thay đổi ở test, không chỉ xem số test pass.

**Kết quả cần nhận từ AI:** lỗi tái hiện được, bản sửa và test tương ứng, baseline/kết quả sau sửa, danh sách ca chưa chạy. Không chấp nhận kết quả chỉ ghi “mọi test đều đạt” mà không có lệnh và log.

<a id="t10"></a>

### T10 — Chuẩn bị bản demo, hướng dẫn chạy và dự phòng

**Phụ trách:** Danh Công. **Hạn cuối:** N13; bản đóng gói và phần viết kỹ thuật N11. **Cần:** phần sửa ổn định T09, giao diện T08 và cấu hình cuối T06.

**Hỗ trợ:** Việt Anh giao model/dữ liệu; Huy tạo bản frontend và thử thao tác; Hoàng Anh kiểm tra hướng dẫn, kịch bản chuyển dự phòng.

**Checklist cần làm:**

- [ ] **N11:** chốt bản mã, thư viện, migration, dữ liệu/rule, checkpoint và cách lấy tệp lớn; kiểm tra frontend trỏ đúng API.
- [ ] Cập nhật [README](../../README.md) và [hướng dẫn backend](../../backend/README.md): cài lần đầu, cấu hình, chạy lại, chuẩn bị dữ liệu và lỗi thường gặp. Không chứa bí mật.
- [ ] Nhờ thành viên khác chạy theo hướng dẫn; sửa những bước còn phải hỏi miệng. Giao bản đóng gói cho T11 kiểm tra.
- [ ] **N11:** gửi Hoàng Anh phần báo cáo về sơ đồ hệ thống, database, đường dữ liệu/API, kiểm thử và giới hạn; dùng đúng bản demo, không chỉ chép danh sách endpoint.
- [ ] **N13:** chuẩn bị máy/bản local dự phòng, thử khi mất mạng, ghi ai chuyển bản và tiếp tục bước nào. Nếu dùng video/giả lập, phải ghi nhãn rõ; diễn tập một lần cùng nhóm.

**Cần nộp:** bản demo, danh sách phiên bản/tệp cần dùng, hướng dẫn chạy đã thử, phương án dự phòng và phần báo cáo kỹ thuật. Lưu/link tại [khu vực demo](../demo/).

**Xong khi:** Huy hoặc Hoàng Anh chạy lại được; Việt Anh xác nhận đúng cấu hình; người khác cũng chuyển sang dự phòng được. Ghi rõ thực tế chạy local, LAN hay máy chủ.

#### Giao việc cho AI — T10

**Ngữ cảnh cần cung cấp:** commit đã ổn định, cấu hình/tệp bàn giao T06, môi trường đích, trình tự chạy đã biết và lỗi setup. Cho đọc [README](../../README.md), [backend/README.md](../../backend/README.md), [frontend/package.json](../../frontend/package.json), [backend/pyproject.toml](../../backend/pyproject.toml) và [quy trình E2E](../E2E_TESTING.md).

**Phạm vi AI:** tạo bản build và tài liệu/cấu hình mẫu không bí mật trong phạm vi được giao; lập manifest và phương án dự phòng tại [khu vực demo](../demo/). Cài thêm gói, sửa cấu hình máy, thao tác DB hoặc triển khai ra máy chủ phải được Công xác nhận. Không gom tệp chứa token/PII vào gói bàn giao.

**Prompt mẫu:**

```text
Hỗ trợ T10 đóng gói bản mã trong T10-Ban-chot cho Windows PowerShell, chạy local.
Dùng manifest T06-Ban-giao; kiểm tra checkpoint/KB/cấu hình thực tế khớp.
Mặc định frontend http://127.0.0.1:5173, API http://127.0.0.1:8000,
MySQL nutriplan trên máy demo; đối chiếu T10-May-demo trước khi dùng địa chỉ này.
Soạn hướng dẫn cài lần đầu/chạy lại, danh sách phiên bản và cách dự phòng.
Được chạy npm.cmd --prefix frontend test và npm.cmd --prefix frontend run build
nếu thư viện đã có; chưa có thì báo Công, không tự cài thêm ở lượt này.
Kiểm tra /health nếu backend đang chạy; chưa có thì ghi chưa kiểm tra kết nối.
Chỉ chỉnh README.md, backend/README.md và tài liệu tại docs/demo/;
không chỉnh dependency, mã sản phẩm hoặc cấu hình máy. Ghi bước đã thực sự chạy.
Không triển khai, reset DB hoặc đưa bí mật vào tài liệu/gói nộp.
Trả bản build nếu tạo được, manifest, hướng dẫn, kết quả kiểm tra và phần cần Công làm.
```

**Đầu vào cụ thể và cách chọn:**

- **`T10-Ban-chot`**: Công ghi commit cuối, thay đổi chưa commit nếu còn, phiên bản dữ liệu/schema và lỗi còn mở; chỉ rõ thư mục checkout dùng đóng gói. **`T06-Ban-giao`**: manifest được Việt Anh chốt gồm model/KB/rule, tệp lớn và cách lấy; không tự dùng tệp cùng tên ở máy khác.
- **`T10-May-demo`**: Windows/Python/Node/MySQL thực có, vị trí model, URL/port FE–API, tình trạng cài thư viện và thiết bị dự phòng. Mặc định chọn **local trên một máy** để có prompt dùng ngay; đây là phương án đề xuất, chưa khẳng định nhóm đã triển khai.
- Nếu cần **LAN**, Công thay môi trường và cung cấp IP thực, cấu hình API/CORS/cổng đã duyệt, máy truy cập để thử; tránh dùng `127.0.0.1` làm địa chỉ API trên máy người xem. Nếu chọn **máy chủ**, cung cấp URL/HTTPS/cấu hình đã duyệt và giao lượt triển khai riêng. Không gửi prompt với chuỗi “local/LAN/máy chủ” chưa chọn.

**Người thực hiện phải làm:** Công duyệt lệnh/thay đổi môi trường và kiểm tra gói trước chia sẻ; Việt Anh xác nhận model/dữ liệu; Huy hoặc Hoàng Anh làm theo hướng dẫn trên môi trường phù hợp. Nhóm tự diễn tập chuyển dự phòng.

**Kết quả cần nhận từ AI:** manifest tệp/phiên bản, hướng dẫn, cấu hình mẫu, log build/chạy và kế hoạch dự phòng. Chỉ ghi chạy lại/mất mạng đã đạt khi có lần thử thực tế.

<a id="t11"></a>

### T11 — Hoàn thiện tài liệu giao diện và kiểm tra bản cuối

**Phụ trách:** Quang Huy. **Hạn cuối:** N12; giao phần viết N11. **Cần:** thiết kế T02, UI T05, kết quả sửa T08 và bản đóng gói N11 từ T10/cấu hình T06.

**Hỗ trợ:** Hoàng Anh kiểm tra tài liệu; Công đối chiếu API; Việt Anh kiểm tra phần giải thích AI và ảnh thật.

**Checklist cần làm:**

- [ ] **N11:** viết hướng dẫn các bước chính, chụp ảnh bản hiện tại bằng dữ liệu giả; có cách sửa AI, nhập tay và xử lý thiếu dữ liệu.
- [ ] Ghi ít nhất 3 quyết định thiết kế: vấn đề, các phương án đã cân nhắc, tiêu chí, lựa chọn, đánh đổi và cách kiểm chứng. Đây là lập luận QOC; không bịa so sánh đã làm.
- [ ] Gom luồng/bản mẫu, quy ước UI, ảnh trước/sau và kết quả retest vào phần giao diện gửi Hoàng Anh; không viết lại các tài liệu đã có.
- [ ] **N12:** dùng phiên mới trên đúng bản demo để chạy các ca cuối ở mục 5: thành công, AI sai/nhập tay, thiếu dữ liệu, sửa/hủy/undo, quyền truy cập và bàn phím; tải lại trang để kiểm tra dữ liệu.
- [ ] Ghi từng ca đạt/lỗi/chưa chạy, bằng chứng và phiên bản; lỗi được sửa phải thử lại. Đổi model/rule/cấu hình sau đó thì kiểm tra lại phần bị ảnh hưởng.

**Cần nộp:** phần UI cho báo cáo, hướng dẫn sử dụng, hồ sơ quyết định thiết kế và kết quả kiểm tra cuối. Lưu/link tại [khu vực demo](../demo/) và [báo cáo kiểm thử](../../tests/reports/).

**Xong khi:** người khác theo hướng dẫn làm được; Công/Việt Anh xác nhận thông tin đúng bản chạy; Hoàng Anh có đủ tài liệu và kết quả để chốt bài. Không dùng test giả lập thay thử UI/ảnh thật.

#### Giao việc cho AI — T11

**Ngữ cảnh cần cung cấp:** commit/bản đóng gói T10, manifest T06, luồng và quyết định T02, kết quả T08, ảnh trước/sau và checklist mục 5. Ghi nguồn quyết định nào là thảo luận thật, nguồn nào mới là đề xuất.

**Phạm vi AI:** soạn tài liệu và thu/chạy kiểm tra trên bản bàn giao nếu có công cụ; lưu ở [khu vực demo](../demo/) hoặc [báo cáo kiểm thử](../../tests/reports/). Không sửa bản demo đã khóa; lỗi mới lập thành đề nghị sửa để owner xử lý rồi kiểm tra lại.

**Prompt mẫu:**

```text
Hỗ trợ T11 trên T10-Ban-chot, dùng URL và hướng dẫn trong T10-May-demo;
đối chiếu T06-Ban-giao trước khi thử. Đọc T11-Bang-chung-UI.
Viết hướng dẫn thao tác đúng phiên bản, gom quyết định thiết kế theo QOC
từ thảo luận/bằng chứng có thật; phần chưa rõ ghi cần Huy xác nhận.
Chạy checklist mục 5 trong khả năng công cụ; ghi từng ca đạt/lỗi/chưa chạy,
loại kiểm tra, phiên bản, dữ liệu đầu và bằng chứng thực.
Không tạo ảnh trước/sau giả, không đổi mã sản phẩm để làm checklist đạt.
Trả bộ tài liệu UI, kết quả kiểm tra cuối và danh sách lỗi cần người phụ trách nhận.
```

**Đầu vào cụ thể và cách chọn:**

- Huy lấy **`T10-Ban-chot`**, **`T10-May-demo`** và **`T06-Ban-giao`** trực tiếp từ kết quả T10/T06. Nếu máy đang chạy khác bản, dừng nghiệm thu và báo Công; không tự thay bản mới nhất cho tiện.
- **`T11-Bang-chung-UI`**: sơ đồ/quy ước T02; thảo luận thật về tối thiểu 3 quyết định thiết kế; mã lỗi/kết quả T08; ảnh trước/sau có ngày và bản mã; dữ liệu giả để tái hiện. Quyết định chưa từng thảo luận được ghi “đề xuất cần xác nhận”, không viết thành lịch sử nhóm.
- Mặc định chạy **toàn bộ ca ở mục 5**, ghi rõ đạt/lỗi/chưa chạy. Có thể giao lượt đầu chỉ biên tập tài liệu bằng cách thay dòng “Chạy checklist mục 5…” thành “Lần này chỉ soạn tài liệu; lập phiếu kiểm tra trống, chưa kết luận ca nào đạt”.

**Người thực hiện phải làm:** Huy xác nhận ảnh/hướng dẫn khớp UI và tự thử ca quan trọng; Hoàng Anh kiểm tra một lượt theo tài liệu; Công/Việt Anh xác nhận dữ liệu/API/model. Lý do thiết kế AI viết lại phải phản ánh quyết định thật, không suy thành lịch sử nhóm đã làm.

**Kết quả cần nhận từ AI:** tài liệu UI có truy vết, hướng dẫn, hồ sơ quyết định và bảng kiểm tra bản cuối; phần thiếu bằng chứng được đánh dấu thay vì tự hoàn thiện cho đủ.

<a id="t12"></a>

### T12 — Hoàn thiện báo cáo, slides và diễn tập bảo vệ

**Phụ trách:** Hoàng Anh. **Hạn cuối:** N14. **Cần:** kết quả HCI T07/T08, phần viết N11 từ T06/T10/T11 và bản demo cuối.

**Hỗ trợ:** Huy viết/trình bày giao diện; Công viết/trình bày hệ thống; Việt Anh viết/trình bày AI và giới hạn.

**Checklist cần làm:**

- [ ] Bắt đầu dàn ý từ tuần 1, phân phần chuyên môn cho từng người; không chờ hoàn tất kiểm thử mới viết báo cáo.
- [ ] **N12:** ghép báo cáo theo yêu cầu môn học, kiểm tra số liệu/nguồn, hình, phiên bản và yêu cầu chưa đạt. Tách kết quả đo mới, số liệu tham khảo và giả định.
- [ ] **N13:** chốt slides và kịch bản demo, phân vai cả bốn người; mỗi người chuẩn bị phần mình và câu hỏi phản biện.
- [ ] Diễn tập trên đúng máy/bản chạy, gồm trường hợp chuyển sang dự phòng; sửa đoạn khó hiểu hoặc vượt thời lượng.
- [ ] **N14:** kiểm tra gói nộp, quyền mở tài liệu, tên file/định dạng, bản mã/cấu hình và lỗi còn lại. Mỗi người xác nhận phần của mình; thay đổi sau lần thử cuối phải được kiểm tra lại.

**Cần nộp:** báo cáo, slides, kịch bản/phân vai, biên bản bàn giao và danh sách sản phẩm/phiên bản. Lưu/link tại [khu vực báo cáo](../reports/) và [khu vực demo](../demo/).

**Xong khi:** cả nhóm đã diễn tập, tài liệu khớp demo và bộ bài mở được. Yêu cầu bắt buộc chưa đạt được ghi rõ, không bị che bằng kết quả giả lập hoặc video.

#### Giao việc cho AI — T12

**Ngữ cảnh cần cung cấp:** yêu cầu định dạng/thời lượng, phạm vi T01, các phần viết đã được owner kiểm tra từ T06/T10/T11, kết quả dùng thử T07/T08 và manifest bản demo. Chỉ dùng tài liệu/bằng chứng được xác nhận là bản chính.

**Phạm vi AI:** biên tập, ghép báo cáo, rà mâu thuẫn, soạn nội dung slides/kịch bản và câu hỏi phản biện tại [khu vực báo cáo](../reports/) hoặc [khu vực demo](../demo/). Không tự sửa số liệu, tạo trích dẫn, đổi mức hoàn thành, nộp bài hoặc gửi tài liệu cho người khác.

**Prompt mẫu:**

```text
Hỗ trợ T12 ghép báo cáo và nội dung trình bày từ T12-Noi-dung-da-duyet.
Dùng T12-Quy-dinh-nop-bai để xác định mẫu báo cáo, định dạng và thời lượng.
Chưa có quy định thì chỉ soạn bản nháp Markdown và dàn nội dung slide,
không tự ấn định số trang, số slide hoặc thời lượng bảo vệ.
Giữ nguyên số liệu và ý nghĩa kết luận; đối chiếu T12-Danh-muc-bang-chung.
Rà mâu thuẫn về chức năng, phiên bản, cỡ mẫu, nguồn và phần chưa đạt;
thiếu bằng chứng thì đánh dấu để người viết xác nhận, không tự bổ sung số liệu.
Soạn dàn slides, lời chuyển phần, kịch bản demo/dự phòng và câu hỏi phản biện.
Trả bản biên tập, danh sách thay đổi/câu hỏi và checklist gói nộp;
không tự gửi hoặc nộp bài.
```

**Đầu vào cụ thể và cách chọn:**

- **`T12-Noi-dung-da-duyet`**: Hoàng Anh gom phần AI/dữ liệu của Việt Anh từ T06, hệ thống/kiểm thử của Công từ T10, giao diện của Huy từ T11 và kết quả dùng thử T07/T08. Ghi tên người đã duyệt và ngày duyệt từng phần; bản chưa duyệt để riêng.
- **`T12-Quy-dinh-nop-bai`**: mẫu/cấu trúc giảng viên yêu cầu, định dạng phải nộp, hạn thực tế, thời lượng trình bày và hỏi đáp, quy tắc đặt tên file. Hoàng Anh chép từ thông báo chính thức; không dùng N14 làm ngày nộp thực nếu chưa đổi lịch.
- **`T12-Danh-muc-bang-chung`**: `Nhận định hoặc số liệu / đường dẫn nguồn gốc / cỡ mẫu-cách tính / phiên bản / người xác nhận`, kèm bản demo T10 đã chốt. Mặc định AI chỉ biên tập báo cáo và **nội dung** slide; việc xuất DOCX/PDF/PPTX là lượt riêng theo định dạng thực được yêu cầu.

**Người thực hiện phải làm:** Hoàng Anh đối chiếu từng số liệu/nhận định quan trọng với bản nguồn; Huy/Công/Việt Anh đọc và xác nhận phần mình, tự chuẩn bị câu trả lời và diễn tập. Người được nhóm phân công thực hiện nộp bài.

**Kết quả cần nhận từ AI:** báo cáo biên tập, nội dung slides, kịch bản/phân vai đề xuất, câu hỏi phản biện và danh sách thiếu/mâu thuẫn. Chỉ sau review của nhóm mới là bộ bài cuối; văn bản trôi chảy không thay xác minh nội dung.

## 4. Quan hệ phụ thuộc và timeline tổng thể

### 4.1. Sơ đồ phụ thuộc giữa các task

**Mũi tên chỉ đầu ra cần bàn giao để làm bước tiếp theo, không yêu cầu task trước phải Done toàn bộ.** Tên đầy đủ, người phụ trách và checklist tương ứng nằm ở mục 2–3.

```mermaid
flowchart LR
    T01["T01 · Chốt yêu cầu"] -->|"Phạm vi ban đầu N1"| T02["T02 · Thiết kế UI"]
    T01 --> T03["T03 · Dữ liệu có nguồn"]
    T03 -->|"Gói tối thiểu N2"| T04["T04 · Tích hợp bản chung"]
    T02 -->|"Bản mẫu N2"| T05["T05 · Hoàn thiện UI"]
    T04 --> T05
    T04 --> T06["T06 · Đánh giá AI"]
    T04 --> T09["T09 · Sửa API và quyền"]
    T05 -->|"Bản dùng thử từ N4"| T07["T07 · Thử với người dùng"]
    T07 -->|"Vấn đề từng đợt"| T08["T08 · Sửa và kiểm tra HCI"]
    T06 -->|"Cấu hình chốt N11"| T10["T10 · Đóng gói và dự phòng"]
    T08 --> T10
    T09 --> T10
    T10 -->|"Bản đóng gói N11"| T11["T11 · Tài liệu UI và thử bản cuối"]
    T06 --> T12["T12 · Báo cáo, slides, bảo vệ"]
    T07 --> T12
    T10 -->|"Phần kỹ thuật N11; demo N13"| T12
    T11 -->|"Phần UI N11; kiểm tra cuối N12"| T12
```

- **Làm song song từ đầu:** T02/T03 bắt đầu khi nhận phạm vi ban đầu N1; T04 chuẩn bị môi trường từ N1 rồi tích hợp gói T03 ở N2. T07 tuyển người/soạn kịch bản và T12 dựng dàn ý từ N1, trước khi có bản chạy hoàn chỉnh.
- **Bàn giao từng phần:** T05 giao luồng chính N3 để T07 thử từ N4; tiếp tục hoàn thiện thông báo/sửa sai đến N6. T08 rà nội bộ từ N3, nhận vấn đề T07 từng đợt; T09 giao kết quả API/quyền N5 cho T05. Lỗi dữ liệu/model chuyển T06, lỗi UI chuyển T08, lỗi API/quyền chuyển T09 rồi thử lại.
- **Điều kiện đóng gói và chốt bài:** chuẩn bị T10 từ N8; chỉ chốt bản N11 khi phần sửa T08/T09 ổn định và có cấu hình T06. T11 nhận bản N11 để kiểm tra đến N12, không đợi T10 hoàn tất dự phòng N13. T12 nhận phần viết N11 để ghép báo cáo N12, sau đó nhận kết quả cuối và diễn tập N13.

### 4.2. Timeline N1–N14

Đây là lịch dự kiến, không phải tỷ lệ hoàn thành hiện tại. **N1–N7 là tuần 1; N8–N14 là tuần 2.** Mỗi ô ghi trọng tâm trong hai ngày; task có thể bàn giao và tiếp tục sửa trong cùng giai đoạn. Dấu “—” là không có phần việc chính được lên lịch, vẫn hỗ trợ nếu phát hiện lỗi liên quan.

| Task · phụ trách chính | N1–N2 | N3–N4 | N5–N6 | N7–N8 | N9–N10 | N11–N12 | N13–N14 |
|---|---|---|---|---|---|---|---|
| [T01](#t01) · Hoàng Anh | Chốt phạm vi, xong N2 | — | — | — | — | — | — |
| [T02](#t02) · Huy | HTA, bản mẫu N2 | Quy ước UI, xong N4 | — | — | — | — | — |
| [T03](#t03) · Việt Anh | Gói dữ liệu tối thiểu N2 | Chốt và bàn giao N3 | — | — | — | — | — |
| [T04](#t04) · Công | Chuẩn bị môi trường, nối dữ liệu | Chứng minh hai luồng N3 | — | — | — | — | — |
| [T05](#t05) · Huy | Nhận mẫu, chuẩn bị UI N2 | Luồng chính N3, trạng thái N4 | Sửa sai N5, hoàn thiện N6 | — | — | — | — |
| [T06](#t06) · Việt Anh | — | Chuẩn bị tập thử từ N3 | Kết quả ảnh thật N6 | Kết quả ≥10 ca N7, sửa dữ liệu | Thử lại, báo cáo N10 | Khóa cấu hình, bàn giao N11 | — |
| [T07](#t07) · Hoàng Anh | Tuyển người, chuẩn bị kịch bản | Chốt kịch bản N3, thử từ N4 | Thử đợt đầu, giao lỗi ngay | Hoàn tất các phiên còn lại | Tổng hợp và bàn giao N9 | — | — |
| [T08](#t08) · Huy | — | Rà nội bộ N3 | Nhận lỗi, sửa sau phần UI chính | Sửa và thử lại với người khác | Kiểm tra HCI, xong N10 | — | — |
| [T09](#t09) · Công | — | Chuẩn bị/chạy ca từ N3 | API/quyền N5, sửa lỗi | Sửa và kiểm tra lại | Chốt kết quả N10 | — | — |
| [T10](#t10) · Công | — | — | — | Chuẩn bị gói/hướng dẫn từ N8 | Rà điều kiện đóng gói | Build và phần kỹ thuật N11; thử chạy lại | Thử dự phòng, xong N13 |
| [T11](#t11) · Huy | — | — | — | — | Gom bằng chứng, soạn tài liệu từ N9 | Phần viết N11; thử bản cuối N12 | — |
| [T12](#t12) · Hoàng Anh | Dàn ý, chia phần báo cáo | Cập nhật nội dung đã có | Cập nhật bằng chứng | Ghép bản nháp | Rà số liệu/phần thiếu | Nhận phần viết N11, báo cáo N12 | Slides/diễn tập N13; chốt gói N14 |

**Điều phối người làm:** Huy ưu tiên thiết kế/bản mẫu N1–N2, UI N3–N6, sửa HCI N7–N10, kiểm tra cuối N11–N12. Trong giai đoạn chồng nhau, Hoàng Anh/Việt Anh hỗ trợ rà và ghi bằng chứng; Huy chỉ nhận một nhóm tệp để sửa tại một thời điểm. Công ưu tiên tích hợp N1–N3, API N4–N10, đóng gói N11–N13; phần chuẩn bị T10 ở N8–N10 là gom cấu hình/hướng dẫn, chưa thay bản đang dùng thử. Các lượt AI bám theo thứ tự này và không cùng sửa một vùng mã.

### 4.3. Các mốc chung cần theo dõi

| Mốc | Kết quả cần thấy |
|---|---|
| N2 | Chốt phạm vi; có bản mẫu hai luồng, gói dữ liệu tối thiểu và môi trường chung |
| N3 | Chứng minh ca thành công và từ chối đúng; rà HCI lần đầu; có bài dùng thử |
| N6–N7 | Giao diện chính hoàn thiện, có kết quả ảnh thật/tình huống AI và quan sát đợt đầu |
| N9–N10 | Hoàn tất tổng hợp dùng thử, sửa/retest lỗi ưu tiên, kiểm tra UI/API; dừng thêm tính năng |
| N11–N12 | Chốt cấu hình, đóng gói, nhận phần viết; chạy kiểm tra cuối và hoàn thiện báo cáo |
| N13–N14 | Diễn tập và thử dự phòng; chốt slides, kiểm tra gói nộp |

**Nếu trễ:** ưu tiên lỗi chặn nhiệm vụ, dữ liệu/quyền truy cập và kiểm thử lại; hoãn mở rộng model, thêm LLM, tính năng phụ và chỉnh trang trí. Không tự bỏ chức năng bắt buộc, bằng chứng HCI hoặc kiểm tra dữ liệu để bù tiến độ.

## 5. Yêu cầu nghiệm thu

Đây là checklist nghiệm thu, **không tạo thêm task Coreach**. Các mức mẫu/thử cụ thể dưới đây là đề xuất cho nhóm, cần đối chiếu yêu cầu môn học.

| Nhóm yêu cầu | Điều cần kiểm tra | Task chịu trách nhiệm |
|---|---|---|
| Thiết kế theo nhiệm vụ | Hai HTA có thứ tự/nhánh/lặp; hai luồng có đường thành công, sai và quay lại; chỉ rõ người dùng/bối cảnh | T01, T02 |
| Điều hướng và nhận biết | Rõ thành viên, bữa/ngày, bước hiện tại, việc được làm và đã lưu chưa; không buộc nhớ ID/thông tin từ màn hình khác | T02, T05 |
| Phản hồi và nhất quán | Nút/thuật ngữ/đơn vị/trạng thái thống nhất; đủ loading, rỗng, thành công, lỗi, thiếu dữ liệu và đánh giá cũ | T02, T05 |
| Phòng và sửa lỗi | Validate gần trường nhập; không gửi lặp; giữ dữ liệu khi lỗi; hủy/xác nhận xóa/undo đúng server; sửa bữa/hồ sơ làm đánh giá cũ mất hiệu lực | T05, T09 |
| Quyền kiểm soát AI | Chọn/sửa/bỏ gợi ý, chỉnh gram, nhập tay; không tự xác nhận; nguồn/lý do/giới hạn là dữ liệu thật; thiếu khác 0 | T03, T05, T06 |
| Khả năng tiếp cận | Luồng chính dùng bàn phím được; focus/modal/nhãn và trình đọc màn hình được thử; không chỉ dùng màu để thông báo | T08 |
| Mobile và độ dễ đọc | Thử 390×844, 1366×768, zoom 200%; mục tiêu vùng chạm chính 44×44 CSS px hoặc có giải trình; chữ thường tương phản 4,5:1 | T02, T08 |
| Đánh giá và lý do thiết kế | Rà nội bộ theo 10 Nielsen; duyệt hai nhiệm vụ theo 4 câu hỏi; ít nhất 3 quyết định QOC; có dữ liệu dùng thử và kết quả sửa/retest | T07, T08, T11 |
| Chất lượng dữ liệu/API | Ca thành công và từ chối đúng, quyền giữa hai phiên, consent/xóa dữ liệu, file sai, xử lý chậm và response muộn | T03, T04, T06, T09 |
| Bản bàn giao | Người khác chạy theo README được; có cấu hình/tệp, phần dự phòng đã thử, báo cáo/slides khớp phiên bản | T10, T11, T12 |

**Các ca cần có bằng chứng:** tạo phiên/hồ sơ và quyền lưu → ảnh thật hoặc nhập tay → sửa món/gram → đánh giá/xác nhận hợp lệ → xem lại; sinh thực đơn hợp lệ; AI sai/thiếu dữ liệu/từ chối đúng; sửa/hủy/undo; truy cập chéo phiên; chạy lại và dự phòng.

**Cách ghi kết quả:** `Ca thử / dữ liệu đầu / kỳ vọng / kết quả thật / đạt–lỗi–chưa chạy / phiên bản / bằng chứng / người kiểm tra`. Tách rõ giả lập, database, UI và model thật. Với dùng thử, ghi mã người, tác vụ, thời gian, hoàn thành độc lập/có trợ giúp/thất bại, quan sát và lời người dùng; không ghi thông tin cá nhân không cần thiết.

## 6. Tài liệu làm việc

Tài liệu làm việc: [README](../../README.md), [hướng dẫn backend](../../backend/README.md), [quy trình E2E](../E2E_TESTING.md), [kiến trúc](../architecture/system-architecture.md), [dữ liệu VietFood](../../data/knowledge_base/vietfood/) và [test AI](../../ai/tests/evaluation/). Đối chiếu tài liệu với mã đang chạy trước khi dùng làm bằng chứng hoàn thành.
