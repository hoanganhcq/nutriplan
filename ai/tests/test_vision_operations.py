"""Windows lifecycle/DPAPI checks; no existing ngrok process or production settings."""

import base64
import ctypes
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "win32", reason="Windows DPAPI/lifecycle"
)
ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "scripts/vision/VisionRuntime.ps1"


def psquote(value):
    return "'" + str(value).replace("'", "''") + "'"


def run_ps(code, timeout=25):
    utf8 = "[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false); "
    encoded = base64.b64encode((utf8 + code).encode("utf-16-le")).decode("ascii")
    result = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "RemoteSigned",
            "-EncodedCommand",
            encoded,
        ],
        check=False,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        cwd=ROOT,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result


def test_dpapi_roundtrip_acl_and_corruption(tmp_path):
    path = tmp_path / "private-key-folder" / "vision.dpapi"
    key = "isolated-operations-key-" + "x" * 43
    run_ps(f"""
    $ErrorActionPreference='Stop'
    . {psquote(RUNTIME)}
    $key = ConvertTo-SecureString {psquote(key)} -AsPlainText -Force
    Save-VisionKey -Secret $key -Path {psquote(path)}
    $saved = Read-VisionKey -Path {psquote(path)}
    if ([Net.NetworkCredential]::new('', $saved).Password -ne {psquote(key)}) {{ throw 'Roundtrip failed' }}
    if ([IO.File]::ReadAllText({psquote(path)}).Contains({psquote(key)})) {{ throw 'Plaintext leaked' }}
    if (-not (Get-Acl -LiteralPath {psquote(path)}).AreAccessRulesProtected) {{ throw 'ACL is not private' }}
    $env:VISION_API_KEY='different-environment-key-must-not-replace-saved-key-xxx'
    if ([Net.NetworkCredential]::new('', (Read-VisionKey -Path {psquote(path)})).Password -ne {psquote(key)}) {{ throw 'Stored key replaced' }}
    Set-Content -LiteralPath {psquote(path)} -Value 'corrupt-data'
    $rejected=$false
    try {{ Read-VisionKey -Path {psquote(path)} }} catch {{ $rejected=$true }}
    if (-not $rejected) {{ throw 'Corrupt DPAPI file accepted' }}
    """)


def test_native_arguments_and_child_key_isolation(tmp_path):
    output = tmp_path / "arguments.json"
    code = "import json,os,sys;from pathlib import Path;Path(sys.argv[1]).write_text(json.dumps([sys.argv[2:],os.getenv('VISION_API_KEY')]))"
    run_ps(f"""
    $ErrorActionPreference='Stop'
    . {psquote(RUNTIME)}
    $env:VISION_API_KEY='must-not-be-inherited-by-ngrok'
    $child=Start-VisionChild -Executable {psquote(sys.executable)} -WorkingDirectory {psquote(ROOT)} -Arguments @('-c', {psquote(code)}, {psquote(output)}, 'path with spaces', 'quote"inside', {psquote("trailing" + chr(92))})
    try {{ if (-not $child.WaitForExit(10000) -or $child.ExitCode -ne 0) {{ throw 'Child failed' }} }} finally {{ Stop-VisionChild $child }}
    """)
    args, key = json.loads(output.read_text())
    assert args == ["path with spaces", 'quote"inside', "trailing\\"]
    assert key is None


def test_failed_tunnel_cleans_owned_api_and_probe_checks_json(tmp_path):
    pid_file = tmp_path / "owned-pid"
    run_ps(f"""
    $ErrorActionPreference='Stop'
    . {psquote(RUNTIME)}
    $failed=$false
    try {{
        Invoke-VisionOwnedSession -StartApi {{
            $child=Start-VisionChild {psquote(sys.executable)} @('-c', 'import time;time.sleep(60)') {psquote(ROOT)}
            Set-Content -LiteralPath {psquote(pid_file)} -Value $child.Id
            return $child
        }} -StartTunnel {{ Start-VisionChild {psquote(sys.executable)} @('-c', 'raise SystemExit(1)') {psquote(ROOT)} }} -LocalReady {{ $true }} -PublicReady {{ $false }}
    }} catch {{ $failed=$true }}
    if (-not $failed) {{ throw 'Failed tunnel accepted' }}
    $ownedPid=[int](Get-Content -LiteralPath {psquote(pid_file)})
    if (Get-Process -Id $ownedPid -ErrorAction SilentlyContinue) {{ throw 'Owned API leaked' }}
    $key=ConvertTo-SecureString ('isolated-test-key-' + ('x' * 43)) -AsPlainText -Force
    function Invoke-RestMethod {{
        param($Uri,$Headers,$TimeoutSec,$MaximumRedirection,$ErrorAction)
        if ($Headers['ngrok-skip-browser-warning'] -ne '1') {{ throw 'Missing skip-warning header' }}
        if ($MaximumRedirection -ne 0) {{ throw 'Redirects enabled' }}
        return @{{ status='ok'; provider='vietfood' }}
    }}
    if (-not (Test-VisionReady 'https://fixture.invalid/ready' $key)) {{ throw 'Valid readiness rejected' }}
    function Invoke-RestMethod {{ return '<html>Browser warning</html>' }}
    if (Test-VisionReady 'https://fixture.invalid/ready' $key) {{ throw 'HTML accepted as ready' }}
    """)


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def listening(port):
    with socket.socket() as sock:
        return sock.connect_ex(("127.0.0.1", port)) == 0


def signal_isolated_console(pid):
    # A disposable helper attaches ONLY to the test PowerShell's new hidden
    # console; no event is sent to the user's VS Code/PowerShell/ngrok consoles.
    code = """
import ctypes,sys,time
k=ctypes.WinDLL('kernel32',use_last_error=True)
k.FreeConsole()
assert k.AttachConsole(int(sys.argv[1])), ctypes.get_last_error()
k.SetConsoleCtrlHandler(None,True)
assert k.GenerateConsoleCtrlEvent(0,0), ctypes.get_last_error()
time.sleep(.5)
k.FreeConsole()
"""
    subprocess.run([sys.executable, "-c", code, str(pid)], check=True, timeout=5)


@pytest.mark.skipif(
    os.getenv("RUN_VISION_LIFECYCLE") != "1", reason="opt-in real model lifecycle"
)
def test_ctrl_c_stop_and_restart_owned_processes_only(tmp_path):
    stub = tmp_path / "tunnel_fixture.py"
    stub.write_text("""
import sys,urllib.request
from http.server import BaseHTTPRequestHandler,HTTPServer
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        req=urllib.request.Request('http://127.0.0.1:'+sys.argv[2]+self.path,headers={'Authorization':self.headers.get('Authorization','')})
        with urllib.request.urlopen(req,timeout=5) as response:
            body=response.read()
        self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(body)
HTTPServer(('127.0.0.1',int(sys.argv[1])),Handler).serve_forever()
""")
    ports = [free_port(), free_port()]
    for cycle in range(2):
        marker = tmp_path / f"started-{cycle}.json"
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 0
        proc = subprocess.Popen(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "RemoteSigned",
                "-File",
                str(ROOT / "scripts/vision/tests/SessionHarness.ps1"),
                "-PythonPath",
                sys.executable,
                "-RepoRoot",
                str(ROOT),
                "-ApiPort",
                str(ports[0]),
                "-TunnelPort",
                str(ports[1]),
                "-Marker",
                str(marker),
                "-Stub",
                str(stub),
            ],
            creationflags=subprocess.CREATE_NEW_CONSOLE,
            startupinfo=startup,
            cwd=ROOT,
        )
        children = None
        try:
            deadline = time.monotonic() + 60
            while (
                not marker.exists()
                and proc.poll() is None
                and time.monotonic() < deadline
            ):
                time.sleep(0.2)
            assert marker.exists(), f"Session failed to start: {proc.poll()}"
            children = json.loads(marker.read_text(encoding="utf-8-sig"))
            assert all(listening(port) for port in ports)
            signal_isolated_console(proc.pid)
            proc.wait(timeout=15)
            deadline = time.monotonic() + 5
            while (
                any(listening(port) for port in ports) and time.monotonic() < deadline
            ):
                time.sleep(0.1)
            assert not any(listening(port) for port in ports), children
        finally:
            if proc.poll() is None:
                signal_isolated_console(proc.pid)
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
            # Emergency cleanup is restricted to child PIDs recorded by this test.
            if children and any(listening(port) for port in ports):
                kernel = ctypes.WinDLL("kernel32", use_last_error=True)
                kernel.OpenProcess.restype = ctypes.c_void_p
                kernel.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
                kernel.CloseHandle.argtypes = [ctypes.c_void_p]
                for pid in children.values():
                    handle = kernel.OpenProcess(1, False, pid)
                    if handle:
                        kernel.TerminateProcess(handle, 1)
                        kernel.CloseHandle(handle)
