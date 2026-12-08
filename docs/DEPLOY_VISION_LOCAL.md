# VietFood local Windows → Cloudflare Tunnel → Railway

## Trạng thái và phạm vi

Đây là bộ chuẩn bị triển khai, **không tự thay đổi Railway/Vercel production**, không
tạo Railway service, không thay đổi schema, không huấn luyện model. API riêng không
import Backend, không có credential MySQL. Frontend không biết URL tunnel/API Key.

```mermaid
sequenceDiagram
    participant U as React / Vercel
    participant P as Vercel proxy
    participant B as FastAPI / Railway
    participant T as Cloudflare Tunnel
    participant V as Windows 127.0.0.1:8001
    U->>P: POST /api/meals/analyze (multipart + session)
    P->>B: POST /meals/analyze (session + gateway token)
    B->>B: Kiểm tra ownership và consent
    B->>T: POST /predict (JSON base64 + Bearer Vision Key)
    T->>V: Chỉ Vision API
    V-->>B: Nhãn/class ID, confidence, gram thử nghiệm
    B->>B: Ánh xạ KB → ứng viên, chưa thêm món xác nhận
    B-->>U: Bữa nháp + recognition
    U->>B: Người dùng chọn món và xác nhận gram
```

Tái sử dụng nguyên vẹn `FoodAdapter`, YOLO food detector và FoodCNN V2 trong
[pipeline](../ai/src/vision/vietfood_adapter.py), cùng hai checkpoint:

- `ai/models/vietfood/models/food_detector.pt` (40,617,452 bytes).
- `ai/models/vietfood/models/portion_foodcnn_v2.pt` (1,743,663 bytes).
- Manifest SHA-256 được adapter kiểm tra khi khởi động; model chỉ load một lần và
  warm-up trước readiness. Không tự download model hoặc cài gói lúc nhận request.

Phần gram vẫn **experimental**: [báo cáo](./reports/vietfood/portion_metrics.csv)
ghi MAE V2 khoảng 61.54 g; [thí nghiệm](./reports/vietfood/portion_experiment.json)
chưa xác thực crop món Việt/khối lượng ăn thực tế. Không xem đây là cân thực phẩm.
KB hiện chỉ có ứng viên cho 31/57 lớp đầu ra. Với lớp chưa có ứng viên, giao diện
cho tìm món thủ công; không tự gán một món khác để có kết quả.

## 1. Chuẩn bị Python và dependencies

Chạy PowerShell tại thư mục gốc repo. Các lệnh mặc định dưới đây dùng đúng venv đã
có của Backend trên máy này, **không dùng `.venv` ở gốc đang trống dependencies**:

```powershell
Set-Location C:\Users\Admin\Desktop\nutriplan
$visionPython = (Resolve-Path .\backend\.venv\Scripts\python.exe).Path
& $visionPython -m pip install -r .\ai\requirements-vision.txt
& $visionPython -c "import torch, torchvision, ultralytics; print(torch.__version__, torchvision.__version__, ultralytics.__version__)"
```

Trên máy này đã kiểm thử bằng Python 3.14.3, torch `2.15.0+cpu`, torchvision
`0.29.2+cpu`, ultralytics `8.3.253` và checkpoint thật. Không cần cài lại torch nếu
import đang thành công. `ai/requirements-vision.txt` tái sử dụng AI requirements
sẵn có, không cài lại Backend/MySQL.

Để tách môi trường trên máy mới, cài Python 3.12 64-bit rồi chạy (không xóa venv cũ):

```powershell
py -3.12 -m venv .vision-venv
$visionPython = (Resolve-Path .\.vision-venv\Scripts\python.exe).Path
& $visionPython -m pip install --upgrade pip
& $visionPython -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
& $visionPython -m pip install -r .\ai\requirements-vision.txt
```

Luôn truyền `-PythonPath $visionPython` nếu không dùng venv mặc định. Nếu thiếu
checkpoint/KB, khôi phục bản bàn giao tin cậy theo manifest, không tải file `.pt`
không rõ nguồn. Model YOLO có thể sử dụng pickle khi load checkpoint.

GPU tùy chọn: dùng cặp torch/torchvision tương thích driver CUDA theo
[PyTorch](https://pytorch.org/get-started/locally/), kiểm tra
`& $visionPython -c "import torch; print(torch.cuda.is_available())"`, rồi đặt
`$env:VISION_DEVICE='cuda:0'`. Sai CUDA sẽ làm `/ready` trả 503, không âm thầm đổi
thiết bị. Mặc định CPU; có thể đặt `$env:VISION_CPU_THREADS='2'`.

## 2. Cài cloudflared

```powershell
winget install --id Cloudflare.cloudflared --exact
```

Mở lại PowerShell sau khi cài; đặt lại `$visionPython` nếu là terminal mới.

```powershell
cloudflared --version
```

Tham khảo [cài cloudflared trên Windows](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/).
Không cần mở port router/firewall inbound. Tunnel là kết nối outbound từ PC.

## 3. API Key và khởi động

Sinh key vào biến môi trường của terminal, không ghi vào tệp tracked/command line:

```powershell
$env:VISION_API_KEY = & $visionPython -c "import secrets; print(secrets.token_urlsafe(48))"
$env:VISION_DEVICE = 'cpu'
```

Giữ key này trong password manager để tái sử dụng cho Railway và các lần chạy sau.
Nếu cần đưa key cũ vào terminal, nhập kín, không gõ literal secret trong history:

```powershell
$visionSecret = Read-Host 'Vision API Key' -AsSecureString
$env:VISION_API_KEY = [System.Net.NetworkCredential]::new('', $visionSecret).Password
Remove-Variable visionSecret
```

Chạy cả API và quick tunnel (một terminal, Ctrl+C để dừng):

```powershell
.\scripts\vision\Start-VisionLocal.ps1 -PythonPath $visionPython
```

Script chỉ bind **127.0.0.1:8001**, một worker, không reload; API log nằm trong
`.dev-logs/vision.err.log`. Nó chờ model ready rồi mới chạy cloudflared. API Key
được truyền qua environment, không qua argument, không in ra log. Nếu port 8001
đã dùng thì script dừng, không kill tiến trình khác.

Hoặc chạy hai terminal riêng, cả hai phải có cùng `VISION_API_KEY`:

```powershell
# Terminal A
.\scripts\vision\Start-VisionApi.ps1 -PythonPath $visionPython
# Terminal B
.\scripts\vision\Start-VisionTunnel.ps1
```

Quick tunnel sẽ in URL `https://<random>.trycloudflare.com`. URL đổi sau khi tạo lại
tunnel. [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)
chỉ phục vụ thử nghiệm, không có cam kết uptime. Nếu có `config.yaml` trong thư
mục `.cloudflared`, xem giới hạn quick tunnel trong tài liệu Cloudflare; không tự
xóa cấu hình tunnel hiện có để chạy thử.

## 4. Contract và kiểm tra local/tunnel

Tất cả ba endpoint đều yêu cầu `Authorization: Bearer <VISION_API_KEY>`:

| Endpoint | Ý nghĩa |
|---|---|
| `GET /health` | Process sống; không dùng làm readiness |
| `GET /ready` | 200 chỉ sau load/hash/warm-up thành công, nếu không 503 |
| `POST /predict` | HTTP Vision contract: JSON `images`, `referenceObject`, `portionMethod` |

Không có Swagger/OpenAPI, upload tệp, endpoint Backend hoặc quyền truy cập MySQL.
Không cấu hình CORS cho browser; browser chỉ gọi Vercel/Backend.

Từ terminal khác có key:

```powershell
$visionHeaders = @{ Authorization = "Bearer $env:VISION_API_KEY" }
Invoke-RestMethod http://127.0.0.1:8001/health -Headers $visionHeaders
Invoke-RestMethod http://127.0.0.1:8001/ready -Headers $visionHeaders
$visionOrigin = 'https://REPLACE_WITH_TUNNEL_HOST'
Invoke-RestMethod "$visionOrigin/ready" -Headers $visionHeaders -TimeoutSec 5

$imagePath = (Resolve-Path .\data\FE_images\an-gi-94-16715878747321412948503.jpg).Path
$visionBody = @{
    images = @(@{ mimeType = 'image/jpeg'; base64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes($imagePath)) })
    referenceObject = $null
    portionMethod = 'reference_object'
} | ConvertTo-Json -Depth 5 -Compress
Invoke-RestMethod "$visionOrigin/predict" -Method Post -Headers $visionHeaders -ContentType 'application/json' -Body $visionBody -TimeoutSec 45
```

Response tương thích provider hiện có, thêm class ID tùy chọn:

```json
{"detections":[{"name":"Canh","entityType":"DISH","grams":102.66,"confidence":0.83,"vietfoodClassId":21}],"warnings":["PORTION_UNVALIDATED","KB_MAPPING_UNRESOLVED"]}
```

Đây là hình dạng minh họa, không phải đảm bảo món/gram trong ảnh của bạn. Backend
kiểm tra label/class theo KB của chính Backend, trả `recognition` để người dùng
chọn ứng viên; không tin remote dish ID, không tự thêm gram AI thành món xác nhận.
Generic HTTP providers không có class ID vẫn dùng contract cũ.

Giới hạn: 1 ảnh JPEG/PNG/WebP ≤3 MiB, ≤16 triệu pixel, ảnh tĩnh; kiểm tra base64,
format thực tế và MIME phải khớp. Request JSON tối đa 4 MiB +64 KiB. Một inference
đồng thời; request tiếp theo trả 429 ngay, không xếp hàng. Slot bao trùm cả đọc body;
upload quá 10 giây trả 408. Model lỗi trả 503, dữ liệu sai 422, quá cỡ 413.
Health/readiness không bị chặn bởi inference. Không lưu ảnh xuống đĩa.

## 5. Cấu hình Railway — CHƯA áp dụng production

Sau khi kiểm tra tunnel bằng key thành công, áp dụng thủ công vào **Backend đã có**
ở môi trường test được phép. Không tạo service khác, không đổi database/schema:

```dotenv
VISION_PROVIDER=http
VISION_URL=https://REPLACE_WITH_TUNNEL_HOST/predict
VISION_HEALTH_URL=https://REPLACE_WITH_TUNNEL_HOST/ready
VISION_API_KEY=<cùng key đang dùng trên Windows>
VISION_HEALTH_TIMEOUT_SECONDS=2
VISION_TIMEOUT_SECONDS=40
```

Có sẵn [env mẫu](./deployment/vision-railway.env.example). Giữ nguyên các biến khác
(`DATABASE_URL`, CORS, gateway token...). Không đặt Key/URL tunnel trong `VITE_*`.
Railway không dùng `backend/.env` từ PC. Đặt health URL **/ready**, không phải /health.
Sau khi Railway restart, `/api/services/vision` trên frontend phải trả
`status: available`, `provider: http`. Cần cấp consent `send_image_to_ai_provider`
ở giao diện: ảnh đi từ Railway qua Cloudflare tới máy người vận hành, không phải
xử lý trên máy của người dùng cuối.

Quick URL đổi: giữ nguyên key, thay **cả** `VISION_URL` và `VISION_HEALTH_URL` trong
Railway, rồi chờ cấu hình mới được triển khai. Không tự sửa Railway từ script.
Muốn quay lại nhập thủ công: `VISION_PROVIDER=unavailable`, giữ nguyên phần còn lại.

## 6. Vercel proxy và upload

Thay đổi source đã chuẩn bị cho `/api/meals/analyze` POST multipart, giữ nguyên
boundary/bytes và session, chỉ upstream tới Backend cố định; gateway token không
lọt ra browser. Các route khác vẫn chỉ JSON 64 KiB. Không mở proxy tùy ý.

Proxy upload tối đa **4 MiB toàn request**, UI tối đa **3 MiB/ảnh**, nhằm nằm dưới
giới hạn mặc định 4.5 MB của [Vercel Functions](https://vercel.com/docs/functions/limitations)
và chừa multipart overhead. Không phụ thuộc beta large-body hoặc gói nâng cấp.
Vẫn chặn request chunked quá lớn. Các ảnh 8 MB trước đây phải giảm dung lượng.
Proxy analyze timeout 50 giây, các route khác 15 giây; Vercel source `maxDuration`
chuẩn bị thành 60 giây, Backend Vision timeout 40 giây. Hãy kiểm tra RAM/latency
CPU thật trước khi mở cho nhiều người; nếu chậm, giảm kích thước ảnh.

Chỉ khi được phép triển khai: đưa source mới lên Vercel và Railway. Không cần đưa
model/PyTorch lên Railway; image Backend nhẹ hiện tại được giữ nguyên. Duy trì
edge rate limit trên `/api/*`, đặc biệt analyze. API Key không thay rate limiting.

## 7. Named tunnel với URL ổn định (tùy chọn)

Nếu đã có Cloudflare account và domain:

```powershell
cloudflared tunnel login
cloudflared tunnel create nutriplan-vision
cloudflared tunnel route dns nutriplan-vision vision.YOUR_DOMAIN
```

Sao chép [config mẫu](../scripts/vision/cloudflared.example.yml) ra ngoài repo, ví dụ
`$env:USERPROFILE\.cloudflared\nutriplan-vision.yml`; điền UUID, credentials-file,
hostname thật. Giữ nguyên service **127.0.0.1:8001** và catch-all `http_status:404`.
Không trỏ tunnel tới 8000/5173/MySQL. Không lưu credentials JSON/cert.pem/token vào
repo. Hướng dẫn [locally managed tunnels](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/local-management/create-local-tunnel/).

```powershell
.\scripts\vision\Start-VisionLocal.ps1 -PythonPath $visionPython -TunnelConfig "$env:USERPROFILE\.cloudflared\nutriplan-vision.yml"
```

URL Railway khi đó là `https://vision.YOUR_DOMAIN/predict` và `/ready`. Không bật
Cloudflare Access interactive login trên hostname này nếu chưa tích hợp service
token: Backend hiện chỉ gửi Bearer Vision Key. Redirect bị chặn để không rò Key.
API Key dài vẫn bắt buộc ngay cả khi hostname chỉ chia sẻ nội bộ.

## 8. Mất kết nối, bảo mật, dừng

- Máy tắt/ngủ, mất mạng, cloudflared dừng: probe trả unavailable, UI kiểm tra lại
  mỗi 30 giây. Upload đang chạy có thể trả `VISION_UNAVAILABLE`/proxy timeout;
  UI tắt nhận diện và vẫn hiện danh mục thủ công. Không tạo bữa từ lỗi AI.
- `/health/ready` của Backend chỉ phụ thuộc DB/schema; AI không quyết định Railway
  restart/deploy readiness. Các chức năng khác không gọi model. Không tự retry POST.
- Timeout HTTP không hủy được kernel inference đang chạy. Slot được giữ cho đến
  khi thread thực sự xong; nếu model treo, restart Vision process. Không tăng workers
  để né treo vì mỗi worker sẽ load một model và nhân RAM.
- Key sai trả 401, không lộ chi tiết. Không theo redirect chứa Bearer. Không log
  payload/key/ảnh. Giữ PC cập nhật, hạn chế quyền user chạy model và dùng checkpoint
  tin cậy. Public tunnel vẫn có thể bị spam; đặt rate limit tại Cloudflare khi dùng
  domain riêng. Giới hạn inference chỉ bảo vệ tài nguyên model, không bảo đảm uptime.
- Rotate key: dừng tunnel, đổi key trong môi trường Windows và Railway, restart
  Vision, thử `/ready`, mở lại tunnel. Không sinh key mới mỗi lần chạy nếu chưa cập
  nhật Railway.
- Dừng script tổng bằng **Ctrl+C**: cloudflared foreground dừng và `finally` dừng
  đúng Vision process do script tạo. Nếu chạy hai script riêng, Ctrl+C ở cả hai
  terminal. Nếu đóng cưỡng bức cửa sổ, kiểm tra port trước khi chạy lại:

```powershell
Get-NetTCPConnection -LocalPort 8001 -State Listen -ErrorAction SilentlyContinue
Remove-Item Env:VISION_API_KEY -ErrorAction SilentlyContinue
```

Chỉ dừng PID do bạn xác định là Vision; không kill mọi `python`/`cloudflared` của máy.
Không cần xóa model, MySQL hay cấu hình khác để dừng dịch vụ.

## 9. Kiểm thử và nghiệm thu

Cài test dependencies nếu venv mới: `& $visionPython -m pip install pytest httpx`.
Các test sau không dùng production DB; fixture HTTP/database được cô lập:

```powershell
# Từ gốc repo; chạy checkpoint thật, không huấn luyện.
$env:RUN_VISION_REAL='1'
& $visionPython -m pytest ai/tests/test_vision_api.py -q -s -p no:cacheprovider
Remove-Item Env:RUN_VISION_REAL

$env:PYTHONPATH="$pwd/backend;$pwd"
$env:DATABASE_URL='mysql://test:test@127.0.0.1:3306/nutriplan'
$env:ENVIRONMENT='test'
$env:RUN_VISION_REAL='1'
& $visionPython -m pytest backend/tests/test_vision_http.py backend/tests/test_vietfood_local.py backend/tests/test_health.py backend/tests/test_e2e_unit.py ai/tests/test_vision_api.py -q -p no:cacheprovider
# Đây chỉ là biến của terminal test, không chạy Backend sử dụng URL giả này.
Remove-Item Env:DATABASE_URL, Env:ENVIRONMENT, Env:PYTHONPATH, Env:RUN_VISION_REAL

Push-Location frontend
# Tương đương npm test, nhưng tương thích Node Windows chưa mở rộng quoted glob.
$testFiles = Get-ChildItem -LiteralPath tests -File | Where-Object { $_.Name -match '\.test\.(js|mjs)$' } | ForEach-Object { $_.FullName }
& node --test @testFiles
npm.cmd run build
npx.cmd playwright test
Pop-Location
```

Test API: auth đúng/sai/thiếu key; health, readiness khi load thất bại; ảnh sai
MIME/base64/pixel/bytes; busy và phục hồi slot; exception không lộ thông tin.
Test HTTP bridge: multipart qua Node proxy → socket loopback → FastAPI router →
HTTP provider → Vision app → Backend KB; chạy cả fixture có ứng viên và checkpoint
thật khi bật `RUN_VISION_REAL=1`. Database/session được cô lập bằng test doubles,
không kiểm tra persistence MySQL production. Giữ món/gram chưa xác nhận, consent,
provider offline/timeout và chặn redirect.
Test proxy: multipart bytes/boundary, route/method, request quá cỡ, timeout,
không làm lộ gateway. Browser test dùng fixture cô lập, không xác nhận cloud E2E.

**Cloud E2E chỉ nghiệm thu sau khi người vận hành cho phép cấu hình test:**

1. `/ready` qua tunnel với key trả 200; không key 401; `/docs` trả 404.
2. Railway `/services/vision` available, frontend hiện dịch vụ sẵn sàng.
3. Đăng nhập tài khoản test, chọn thành viên, cấp consent, upload ảnh ≤3 MiB.
4. Thấy nhãn, confidence, gram gợi ý; chọn món/gram rồi mới thêm. Với nhãn chưa có
   KB candidate, tìm danh mục thủ công, không coi nhãn đó đã xác minh.
5. Dừng tunnel và thử lại: unavailable trong vòng probe; đang upload lỗi rõ ràng;
   thêm món thủ công, gia đình, nhật ký và thực đơn vẫn hoạt động.
6. Mở lại tunnel, cập nhật hai URL nếu dùng quick tunnel; probe tự phục hồi.

Không coi inference một ảnh thành công là bằng chứng độ chính xác lâm sàng hay
khả năng chịu tải. Cloud E2E không được tự chạy bằng việc thay production env.

## 10. Kết quả kiểm thử trong đợt chuẩn bị này

- **40 Python tests passed**, gồm checkpoint CPU thật và E2E proxy/Backend/Vision
  cô lập; không gọi MySQL production. Có một cảnh báo deprecation của Starlette
  TestClient/httpx trong môi trường có sẵn, không phải lỗi inference.
- **42 frontend unit/proxy tests passed**; **8 Playwright browser tests passed**
  (4 test giao diện Vision mới, 4 test hồi quy có sẵn).
- Frontend production build, Ruff trên các module Python thay đổi, PowerShell AST
  parsing cả ba script và `git diff --check`: passed.
- Checkpoint giữ nguyên. Ảnh thử thật có kết quả nhãn `Canh`; không dùng ảnh này để
  kết luận độ chính xác của model. Phần gram vẫn cần kiểm tra thủ công.
- Chưa cài/chạy cloudflared, chưa mở tunnel public, chưa thay production env,
  chưa thực hiện cloud E2E, chưa kiểm chứng GPU hoặc tải nhiều người dùng.
- `npm test` có sẵn thất bại vì quoted wildcard trên Node Windows hiện tại;
  đã dùng lệnh PowerShell liệt kê đúng toàn bộ test phía trên (42 passed), không
  thay package/dependency ngoài phạm vi để khắc phục vấn đề có sẵn này.

## 11. Danh sách tệp mới/chỉnh sửa

| Nhóm | Tệp |
|---|---|
| Vision độc lập (mới) | [app](../ai/vision_api/app.py), [package](../ai/vision_api/__init__.py), [dependencies](../ai/requirements-vision.txt), [env mẫu](../ai/.env.example) |
| Backend (sửa) | [vision_service](../backend/app/services/vision_service.py), [vietfood](../backend/app/services/vietfood.py), [meal_service](../backend/app/services/meal_service.py), [health_service](../backend/app/services/health_service.py) |
| HTTP bảo vệ Key (mới) | [vision_http](../backend/app/core/vision_http.py) |
| Frontend (sửa) | [proxy](../frontend/server/api-proxy.js), [CapturePage](../frontend/src/features/meal_capture/CapturePage.jsx), [API messages](../frontend/src/services/api.js), [Vercel source config](../frontend/vercel.json) |
| Windows (mới) | [Start-VisionLocal](../scripts/vision/Start-VisionLocal.ps1), [Start-VisionApi](../scripts/vision/Start-VisionApi.ps1), [Start-VisionTunnel](../scripts/vision/Start-VisionTunnel.ps1), [named tunnel mẫu](../scripts/vision/cloudflared.example.yml) |
| Kiểm thử (mới/sửa) | [Vision API](../ai/tests/test_vision_api.py), [HTTP/E2E](../backend/tests/test_vision_http.py), [proxy unit](../frontend/tests/proxy.test.js), [Node E2E client](../frontend/tests/fixtures/vision-proxy-client.mjs), [browser Vision](../frontend/tests/browser/vision.spec.js) |
| Tài liệu/cấu hình | [hướng dẫn này](./DEPLOY_VISION_LOCAL.md), [Railway env mẫu](./deployment/vision-railway.env.example), [gitignore](../.gitignore) |
