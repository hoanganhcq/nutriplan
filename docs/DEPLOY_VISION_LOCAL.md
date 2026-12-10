# Vận hành VietFood Vision Local: ngrok chính, Cloudflare dự phòng

## Cài đặt từ đầu sau khi clone code (Windows)

Phần này làm **một lần trên mỗi máy/tài khoản Windows mới**. Sau khi thiết lập
xong, mỗi lần bật AI chỉ chạy `Start-VisionNgrok.ps1`, không cài lại thư viện,
không tạo Key/domain mới và không sửa Railway Variables.

Đây là cách chạy **riêng Vision local** phục vụ website Vercel/Backend Railway.
**Không cần Node.js, frontend local, MySQL local, backend port 8000, migration,
seed hoặc `DATABASE_URL` trên máy chạy model.** `backend/.venv` chỉ là vị trí venv
được launcher tái sử dụng; không cần sao chép `backend/.env` từ người khác.

### Bước 0 — chuẩn bị quyền truy cập và máy

- Windows 10/11 **x64**, PowerShell 5.1 trở lên, Internet để tải dependencies và
  kết nối ngrok. Luồng mặc định dùng CPU; không cần GPU/CUDA.
- Git for Windows và Python x64 có `pip` cùng Python Launcher `py`. Các lệnh bên
  dưới dùng **Python 3.12**. Nếu đã có venv Vision chạy tốt thì giữ nguyên, không
  tạo lại chỉ để đổi phiên bản. Môi trường hiện có Python 3.14 đã được kiểm thử;
  người dùng 3.14 có thể thay `py -3.12` bằng `py -3.14` khi tạo venv mới.
- Authtoken của **đúng ngrok account sở hữu static domain đang dùng** và
  **VISION_API_KEY cũ đang dùng trên Railway**, lấy từ nơi lưu secrets được phép.
  Hai loại Key này khác nhau. Không gửi qua chat, commit hoặc đặt vào file README.
- Một thời điểm chỉ cho **một máy/phiên** phục vụ static domain này. Nếu đang
  chuyển sang máy khác, người vận hành phải chủ động dừng phiên trên máy cũ trước
  khi bật tunnel trên máy mới. Launcher không tự dừng máy/phiên khác.

Nếu chưa có Git/Python, cài Git từ [Git for Windows](https://git-scm.com/download/win)
và Python x64 theo [hướng dẫn Python trên Windows](https://docs.python.org/3.12/using/windows.html).
Chọn cài Python Launcher/pip, mở lại PowerShell sau khi cài. Kiểm tra:

```powershell
git --version
py -0p
py -3.12 --version
```

Nếu `py -3.12` không tìm thấy runtime, cài đúng runtime hoặc chọn bản đã cài tương
thích, không tiếp tục bằng một lệnh `python` không rõ interpreter.

### Bước 1 — clone đúng bản code và đứng tại thư mục gốc

Chỉ chạy đoạn clone dưới đây nếu máy **chưa có** thư mục dự án:

```powershell
Set-Location ([Environment]::GetFolderPath('Desktop'))
git clone https://github.com/hoanganhcq/nutriplan.git
Set-Location .\nutriplan
```

Nếu đã có checkout, mở terminal tại thư mục gốc đó; kiểm tra `git status` trước
khi cập nhật, không clone đè/xóa venv hoặc reset công việc của người khác.
Chọn branch/commit đã chứa launcher ngrok. Kiểm tra:

```powershell
Test-Path .\scripts\vision\Start-VisionNgrok.ps1
Test-Path .\scripts\vision\VisionRuntime.ps1
Test-Path .\ai\requirements-vision.txt
```

Cả ba cần là `True`. Nếu thiếu launcher thì revision đang clone chưa có thay đổi
ngrok; cập nhật đúng branch/release đã được người quản lý publish. Không sửa tên
script Cloudflare để thay thế. Các tệp đang sửa local chưa commit/push sẽ không
tự xuất hiện trong bản clone mới.

### Bước 2 — tạo venv đúng đường dẫn

Chạy từ gốc repo. **Không chạy lại lệnh tạo venv trên môi trường đang sử dụng**:

```powershell
if (-not (Test-Path .\backend\.venv\Scripts\python.exe)) {
    py -3.12 -m venv .\backend\.venv
    if ($LASTEXITCODE -ne 0) { throw 'Không tạo được venv; kiểm tra Python đã cài.' }
}
$visionPython = (Resolve-Path .\backend\.venv\Scripts\python.exe).Path
& $visionPython --version
& $visionPython -m pip --version
```

Không cần `Activate.ps1`; mọi lệnh dùng interpreter đầy đủ để tránh cài nhầm vào
`.venv` ở gốc hoặc Python hệ thống. Không copy venv từ máy khác; venv chứa đường
dẫn/runtime riêng của máy. Nếu venv có sẵn hỏng, xử lý riêng sau khi đã dừng phiên
của mình, không xóa nó theo hướng dẫn cài đặt thông thường này.

### Bước 3 — cài PyTorch CPU và dependencies Vision

Đây là các lệnh **cài lần đầu**, có thể tải nhiều dữ liệu và mất vài phút:

```powershell
& $visionPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'Cài pip thất bại.' }
& $visionPython -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
if ($LASTEXITCODE -ne 0) { throw 'Cài PyTorch CPU thất bại.' }
& $visionPython -m pip install -r .\ai\requirements-vision.txt
if ($LASTEXITCODE -ne 0) { throw 'Cài dependencies Vision thất bại.' }
& $visionPython -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependencies chưa tương thích; xử lý trước khi chạy model.' }
& $visionPython -c "import torch, torchvision, ultralytics, fastapi, uvicorn, PIL, jsonschema; print('torch:', torch.__version__); print('torchvision:', torchvision.__version__); print('ultralytics:', ultralytics.__version__); print('Vision imports OK')"
```

`requirements-vision.txt` đã bao gồm `ai/requirements.txt`; không cần cài hai lần,
không cần cài `backend[dev]` để chỉ chạy Vision. Model mặc định chạy CPU kể cả khi
`torch.cuda.is_available()` là `False`; đó không phải lỗi. Máy đã chạy tốt không
cần upgrade/cài lại mỗi lần mở máy. Nếu chọn GPU, dùng bộ torch/torchvision/CUDA
tương thích từ [PyTorch](https://pytorch.org/get-started/locally/), không trộn wheel
CPU và CUDA. Hướng dẫn chính này không yêu cầu GPU.

### Bước 4 — kiểm tra checkpoint gốc

```powershell
Get-Item .\ai\models\vietfood\models\food_detector.pt,
         .\ai\models\vietfood\models\portion_foodcnn_v2.pt |
    Select-Object Name, Length
& $visionPython -m ai.vision_api.preflight
if ($LASTEXITCODE -ne 0) { throw 'Preflight chưa đạt; không khởi động tunnel.' }
```

Hai checkpoint hiện có lần lượt **40,617,452 bytes** và **1,743,663 bytes**. Chúng
đang là tệp tracked trong Git của dự án (dù đường dẫn có trong `.gitignore`), nên
clone đầy đủ revision hiện tại phải có chúng. Nếu bản bàn giao của bạn không kèm
weights thì lấy **đúng bản gốc được phép** từ người quản lý dự án, đặt vào hai
đường dẫn trên; không huấn luyện lại hoặc tải checkpoint tùy ý từ Internet.
Không sửa manifest/hash để vượt kiểm tra. Preflight phải in `PREFLIGHT OK`, kiểm
tra cả SHA-256 của checkpoint/config/class metadata và import các thư viện.

### Bước 5 — cài ngrok và nạp Authtoken có sẵn một lần

Theo [ngrok cho Windows](https://ngrok.com/download/windows?tab=install):

```powershell
winget install ngrok -s msstore
```

Mở **PowerShell mới**, quay lại thư mục gốc repo rồi chạy `ngrok version`. Nếu ngrok
đã cài/đang cấu hình tốt thì bỏ qua bước cài; không update/gỡ bản đang chạy.
Trên máy mới, nhập kín Authtoken **của account có domain hiện tại** để lưu vào cấu
hình ngrok ngoài repo (chỉ làm một lần):

```powershell
$ngrokSecret = Read-Host 'ngrok Authtoken có sẵn (không phải Vision API Key)' -AsSecureString
try {
    ngrok config add-authtoken ([Net.NetworkCredential]::new('', $ngrokSecret).Password) | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Không lưu được ngrok Authtoken.' }
} finally { $ngrokSecret.Dispose(); Remove-Variable ngrokSecret }
ngrok config check
```

Token không xuất hiện dưới dạng literal trong PowerShell history; lệnh setup
ngrok chính thức vẫn truyền token tạm qua argument của tiến trình cấu hình. Các
lần **chạy launcher** không truyền token qua argument. Cấu hình mặc định Windows
ở `%LOCALAPPDATA%\ngrok\ngrok.yml` do ngrok quản lý; đây **không phải** kho DPAPI
của Vision Key. Không copy config vào repo, không dùng `ngrok config edit`/in
config ra màn hình chia sẻ, không tạo token/domain mới nếu đã có credential được cấp.
Tham khảo [cấu hình ngrok](https://ngrok.com/docs/gateway/agent/config/v3).

Đặt `VISION_NGROK_URL` trong terminal thành URL HTTPS của static domain đã cấp cho
tài khoản ngrok, ví dụ `https://your-domain.ngrok-free.dev`. Có thể truyền
`-TunnelUrl` cho launcher để dùng URL của phiên đó. Launcher tắt inspection.

### Bước 6 — kiểm tra toàn bộ mà chưa mở tunnel

```powershell
.\scripts\vision\Start-VisionNgrok.ps1 -CheckOnly
```

Kết quả mong đợi trên máy mới chưa chạy dịch vụ:
`Preflight passed. Port8001Free=True; ExistingNgrok=False; SavedKey=False`.
`SavedKey=False` bình thường trước lần lưu Key đầu. Nếu cổng bận/ngrok đang chạy,
xác định phiên của mình; không kill các process Python/ngrok theo tên để dọn máy.
`-CheckOnly` không xác thực Authtoken với server ngrok, không chứng minh domain
thuộc đúng account; bước chạy thật bên dưới mới kiểm tra kết nối/readiness public.

Nếu PowerShell báo execution policy chặn script, có thể cho phép script local
trong **terminal hiện tại**, không thay policy toàn máy:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

Chỉ áp dụng khi bạn đã tin cậy source; không bypass chính sách của tổ chức. Nếu
mở terminal mới thì scope Process không được giữ lại.

### Bước 7 — chạy thật lần đầu, lưu Vision Key bằng DPAPI

Đảm bảo người vận hành đã dừng phiên cũ trên máy/account đang phục vụ cùng domain.
Chạy:

```powershell
.\scripts\vision\Start-VisionNgrok.ps1
```

Nếu script hỏi Key, nhập **VISION_API_KEY cũ đang cấu hình trên Backend Railway**,
không nhập ngrok Authtoken. Script lưu DPAPI theo user/máy hiện tại, tự load model,
chờ `/ready` local, mở đúng domain rồi kiểm tra `/ready` public. Không cần tự copy
file `.env`, tạo API Key mới hoặc sửa Railway/Vercel. File DPAPI không đi theo Git;
máy/user Windows mới phải nhập lại cùng Key cũ để có bản mã hóa riêng của mình.

Thành công khi terminal in **`VietFood + ngrok ready. Press Ctrl+C to stop only this session.`**
Giữ terminal mở khi muốn dùng AI. Website có thể mất tối đa khoảng 6 phút để cập
nhật trạng thái nếu bản tối ưu cache/polling đã được triển khai; không đổi Railway
Variables hoặc restart Railway chỉ để ép refresh. Thử một ảnh ≤3 MiB và kiểm tra
món/gram gợi ý; Ctrl+C dừng phiên khi xong.

### Những lần sau: không làm lại Bước 0–6

Mở PowerShell tại gốc repo và chỉ chạy:

```powershell
.\scripts\vision\Start-VisionNgrok.ps1
```

Nếu vừa `git pull` có thay đổi requirements, đọc ghi chú release rồi cập nhật đúng
dependencies theo Bước 3; không upgrade toàn bộ gói mỗi lần khởi động.

### Lỗi thường gặp khi cài mới

| Hiện tượng | Cách xử lý |
|---|---|
| `py`/runtime không tìm thấy | Cài Python x64 + Launcher, mở terminal mới; kiểm tra `py -0p`. |
| `No module named torch/uvicorn/...` | Cài bằng đúng `backend/.venv/Scripts/python.exe`, không dùng pip hệ thống. |
| `No matching distribution` | Kiểm tra Python/Windows x64 và wheel hỗ trợ; không trộn CPU/CUDA; dùng lệnh từ PyTorch. |
| `WinError 126/127`, lỗi DLL hoặc `torchvision::nms` | Kiểm tra bộ torch/torchvision tương thích và Windows runtime; không tải DLL lạ hoặc chép DLL vào repo. |
| Preflight báo thiếu/hash sai | Kiểm tra checkpoint đúng revision, metadata LF theo `.gitattributes`; không sửa hash để bỏ qua. |
| `ngrok` không tìm thấy | Mở PowerShell mới sau cài; kiểm tra `Get-Command ngrok`. |
| Domain đang online ở máy khác | Người vận hành dừng phiên cũ trước; không tạo URL mới hoặc bật pooling. |
| `/ready` public thất bại | Kiểm tra Internet/quota/account có domain và **Key cũ**; không xoay Key hoặc sửa Railway tùy ý. |
| DPAPI không giải mã sau chuyển máy/user | Không copy kho DPAPI giữa máy; nạp lại cùng Key từ nơi lưu secrets được phép. |

## Quy trình chính hiện tại — ngrok Free, một lệnh

URL đã có và không được tạo lại:
`https://your-domain.ngrok-free.dev`.
Railway đã trỏ `VISION_URL` tới `/predict`, `VISION_HEALTH_URL` tới `/ready` và
dùng cùng Key với Vision local. Giữ nguyên các biến đó trong mọi lần chạy lại.
Không cần tạo domain, Authtoken, API Key hay service mới; không thay MySQL/model.

### Lần đầu dùng launcher mới

1. Giữ phiên đang chạy cho đến khi bạn chủ động muốn chuyển. Script mới **không
   nhận quyền sở hữu, chiếm cổng hoặc kill phiên cũ**; nếu port 8001 hay ngrok đang
   chạy, nó báo bận và thoát trước khi giải mã/lưu Key.
2. Khi bạn đã dừng phiên cũ bằng Ctrl+C, từ gốc repo chạy:

```powershell
.\scripts\vision\Start-VisionNgrok.ps1
```

3. Nếu chưa lưu Key bằng DPAPI, script dùng `VISION_API_KEY` hiện có trong terminal;
   nếu không có thì hỏi **Key cũ đang dùng trên Railway**, nhập kín bằng Read-Host.
   Đây không phải ngrok Authtoken. Script không sinh Key mới, không gửi Key lên chat.
4. Key được mã hóa bằng Windows DPAPI CurrentUser tại
   `%LOCALAPPDATA%\NutriPlan\Vision\vision-api-key.dpapi`, ngoài repository. Folder
   và file có ACL chỉ user hiện tại. Lần sau cùng tài khoản Windows trên cùng PC
   tự giải mã. Không lưu plaintext vào repo, User environment hoặc command line.
   File DPAPI hỏng/khác user sẽ bị từ chối; không âm thầm đổi Key/Railway.

### Mỗi lần bật AI — chỉ một lệnh

```powershell
.\scripts\vision\Start-VisionNgrok.ps1
```

Chạy từ gốc repo; hoặc gọi script bằng đường dẫn tuyệt đối từ nơi khác. Không
cần activate venv, nhập Key, sửa Railway hay chạy hai terminal sau lần lưu Key đầu.

Launcher kiểm tra `backend/.venv/Scripts/python.exe`, import dependencies, checksum
manifest/checkpoints gốc, ngrok CLI/config và cổng 8001. Không tự cài gói/update
ngrok. Nó tái sử dụng command Vision hiện có, bind **127.0.0.1:8001**, một worker,
chờ model load/warm-up và `/ready` thành công rồi mới mở ngrok:

```text
ngrok http http://127.0.0.1:8001 --url=https://your-domain.ngrok-free.dev --inspect=false
```

Không truyền Authtoken hoặc Vision Key trong argument. Authtoken dùng cấu hình
ngrok ngoài repo đã thiết lập; tiến trình ngrok không nhận biến `VISION_API_KEY`.
`--inspect=false` tắt HTTP inspection ở agent, không phải bỏ qua việc nhà cung cấp
tunnel xử lý traffic. API vẫn bắt buộc Bearer Key, không mở toàn bộ Backend local.
Thông tin chính thức: [ngrok CLI](https://ngrok.com/docs/gateway/agent/cli),
[HTTP inspection](https://ngrok.com/docs/gateway/agent/config/v2).

Script xác minh `/ready` public tối đa **3 lần** với Bearer Key và
`ngrok-skip-browser-warning: 1`; chặn redirect và yêu cầu JSON status/provider đúng,
không coi trang HTML warning trả 200 là model ready. Sau đó chỉ theo dõi tiến trình
local, không tiếp tục polling ngrok. Không sửa HTTP inference provider đang hoạt động.

### Dừng, khởi động lại và lỗi

- **Ctrl+C** trong terminal launcher: `finally` dừng tunnel trước rồi API, chỉ hai
  process object mà chính launcher vừa tạo. Không tìm và kill theo tên/port.
- Nếu một child chết hoặc startup/readiness thất bại: child còn lại của phiên này
  được dọn; Key/domain/variables không đổi. Có thể chạy lại cùng lệnh.
- Không đóng cưỡng bức terminal/Task Manager thay cho Ctrl+C; Windows kill/power loss
  không bảo đảm chạy `finally`. Nếu còn child mồ côi, launcher sau sẽ từ chối khởi
  động, không tự kill. Xác định và dừng phiên của mình trước khi chạy lại.
- Không chạy nhiều launcher, ngrok hoặc tunnel thứ hai cho cùng domain. Ngrok
  Free/quota/network/auth lỗi: sửa nguyên nhân, không tự tạo domain khác hay nâng gói.
- Nếu Key sai, dùng lại Key gốc trong password manager. Chỉ khi cần thay **bản lưu
  local** (không thay Key trên Railway), dừng phiên của mình, dot-source helper rồi
  nhập kín Key cũ vào `Save-VisionKey`:

```powershell
. .\scripts\vision\VisionRuntime.ps1
$existingKey = Read-Host 'Existing Railway Vision API Key' -AsSecureString
try { Save-VisionKey -Secret $existingKey } finally { $existingKey.Dispose() }
```

Không chạy lệnh này thường xuyên hoặc truyền Key literal. DPAPI không thay thế
password manager; không commit cả file mã hóa lẫn ngrok config/credentials.

### Kiểm tra không làm gián đoạn phiên đang chạy

```powershell
.\scripts\vision\Start-VisionNgrok.ps1 -CheckOnly
```

Chỉ kiểm tra local dependencies/checkpoints/ngrok config, thông báo cổng bận và có
bản lưu Key hay chưa. Không đọc Key, không prompt/lưu Key, không start/stop process,
không gọi ngrok public, không thay Authtoken/config. Không cần dừng phiên để chạy.

## Polling và hạn mức ngrok Free

Trước đây một tab trên trang chụp ảnh gọi readiness mỗi 30 giây, tương đương khoảng
86,400 request/30 ngày nếu mở liên tục; mỗi tab có thể gây thêm một probe qua tunnel.
[ngrok Free](https://ngrok.com/docs/pricing-limits/free-plan-limits) hiện công bố
20,000 HTTP requests/tháng; ảnh inference còn dùng data transfer quota.

Source mới chuẩn bị (chưa triển khai production trong tác vụ này):

- Frontend kiểm tra mỗi 60 giây **chỉ khi tab hiển thị**, kiểm tra khi quay lại tab,
  không tạo request chồng nhau. Browser vẫn chỉ gọi `/api/services/vision`.
- Backend coalesce/cache readiness HTTP **300 giây**, cả online/offline, dùng chung
  cho `/services/vision` và `/health`. Không có background probe. Một worker luôn
  có traffic tối đa xấp xỉ **8,640 probe/30 ngày**, thay vì nhân theo số tab. N worker
  có thể nhân N lần; quota này dùng chung với inference và traffic khác trong account.
- `/health/ready` của Railway vẫn chỉ phụ thuộc DB/schema, không gọi tunnel.
- Trạng thái UI có thể chậm tối đa khoảng **5 phút + 1 phút polling** khi bật/tắt AI.
  Nếu cache còn báo online nhưng máy đã tắt, upload có thể lỗi; nhập món thủ công
  vẫn có sẵn. Nếu vừa bật, chờ cache hết hạn; không restart Railway để ép refresh.
- Cache chỉ áp dụng health; không cache ảnh hoặc kết quả predict, không đổi timeout
  hay thuật toán model. Việc bật optimization trên website cần release source mới
  sau review; tác vụ này không tự deploy/cập nhật production variables.

Đây là giới hạn kỹ thuật theo cấu hình một worker, không phải cam kết luôn đủ quota.
Không cần mua gói hoặc bổ sung dịch vụ.

## Kiểm thử vận hành Windows (cô lập)

```powershell
$visionPython = (Resolve-Path .\backend\.venv\Scripts\python.exe).Path
$env:RUN_VISION_LIFECYCLE='1'
& $visionPython -m pytest ai/tests/test_vision_operations.py -q -p no:cacheprovider
Remove-Item Env:RUN_VISION_LIFECYCLE
```

Test dùng Key giả/DPAPI trong thư mục tạm riêng, model thật trên cổng ngẫu nhiên,
tunnel HTTP loopback giả và console test ẩn riêng. Không dùng ngrok Authtoken,
không giữ/kill process đang chạy, không tiêu quota public, không chạm Railway.
Gồm mã hóa/ACL/Key hỏng, argument Windows có khoảng trắng/quote, ngrok child không
nhận Key, readiness, Ctrl+C cleanup và restart. Test không chứng minh ngrok public
restart trong account thật; nghiệm thu bước đó khi người vận hành chủ động dừng
phiên cũ và dùng launcher mới. `/ready`/`predict` ngrok hiện tại đã được người dùng
xác nhận chạy thành công trước tác vụ này.

Kết quả đợt bổ sung ngrok: test DPAPI/ACL/corruption, argument/key isolation,
startup failure cleanup, header/JSON readiness đều passed; lifecycle model thật
qua **2 lượt start → Ctrl+C → restart**, cả hai cổng test được giải phóng. Backend
**38 passed, 1 skipped** (checkpoint E2E opt-in), browser **9 passed**, frontend
build/Ruff/PowerShell parse/diff check passed. `-CheckOnly` và thử launcher khi cổng
bận xác nhận không đụng phiên ngrok đang chạy. Chưa khởi động lại ngrok public
thật do yêu cầu giữ nguyên phiên hiện tại; không lưu Key thật thay người vận hành.

Tệp thay đổi trong đợt này: launcher [Start-VisionNgrok](../scripts/vision/Start-VisionNgrok.ps1),
helper [VisionRuntime](../scripts/vision/VisionRuntime.ps1), dùng chung argument tại
[Start-VisionApi](../scripts/vision/Start-VisionApi.ps1), [preflight](../ai/vision_api/preflight.py),
cache tại [health_service](../backend/app/services/health_service.py) và
[health router](../backend/app/routers/health.py), polling tại
[CapturePage](../frontend/src/features/meal_capture/CapturePage.jsx), bảo vệ file tại
[gitignore](../.gitignore), [test Windows](../ai/tests/test_vision_operations.py),
[harness](../scripts/vision/tests/SessionHarness.ps1),
[test cache](../backend/tests/test_vision_readiness_cache.py),
[browser test](../frontend/tests/browser/vision.spec.js), và tài liệu này.

## Cloudflare dự phòng

Giữ nguyên các script Cloudflare và config named tunnel bên dưới. Không tự failover:
Railway đang giữ URL ngrok, nên chuyển sang Cloudflare cần người vận hành chủ động
đổi hai URL một lần. Không mở Cloudflare cùng launcher ngrok trên port 8001.
Hướng dẫn phần dưới là tài liệu nền của bản Cloudflare ban đầu, không phải cách
khởi động chính; các kết quả/trạng thái lịch sử không mô tả phiên ngrok đang chạy.

---

## Phụ lục: triển khai Cloudflare ban đầu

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

Dùng lại Key đã lưu DPAPI, không sinh Key mới khi chuyển phương án dự phòng:

```powershell
. .\scripts\vision\VisionRuntime.ps1
$fallbackKey = Read-VisionKey
try { $env:VISION_API_KEY = [Net.NetworkCredential]::new('', $fallbackKey).Password } finally { $fallbackKey.Dispose() }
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

Có sẵn [env mẫu](./deployment/vision-railway.env.example). Đặt
`ENABLE_VISION_UPLOAD=1` trong biến môi trường của Vercel Function để bật chuyển
tiếp multipart. Backend dùng `VISION_HTTP_CONTRACT=vietfood-v1` với VietFood
Vision API và lấy ứng viên từ danh mục local. Giữ nguyên các biến khác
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

Proxy chuyển ảnh multipart cho `/api/meals/analyze` và
`/api/meals/{id}/portion-estimate` khi bật `ENABLE_VISION_UPLOAD=1`. Hai route
giữ boundary, nội dung và phiên đăng nhập khi chuyển đến Backend đã cấu hình.
Các yêu cầu JSON có giới hạn 64 KiB.

Proxy upload tối đa **4 MiB toàn request**, UI tối đa **3 MiB/ảnh**, nhằm nằm dưới
giới hạn mặc định 4.5 MB của [Vercel Functions](https://vercel.com/docs/functions/limitations)
và chừa multipart overhead. Không phụ thuộc beta large-body hoặc gói nâng cấp.
Vẫn chặn request chunked quá lớn. Các ảnh 8 MB trước đây phải giảm dung lượng.
Proxy dùng timeout 50 giây cho phân tích ảnh, ước lượng vùng, giải thích và gợi ý
thực đơn. Các route còn lại dùng 15 giây. Vercel có `maxDuration=60` giây và cấu
hình Railway mẫu dùng timeout Vision 40 giây. Hãy kiểm tra RAM/latency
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
