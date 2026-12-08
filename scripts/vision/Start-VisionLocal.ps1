[CmdletBinding()]
param([string]$PythonPath = '', [string]$TunnelConfig = '')
$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
if (-not $PythonPath) { $PythonPath = Join-Path $repoRoot 'backend/.venv/Scripts/python.exe' }
$PythonPath = (Resolve-Path -LiteralPath $PythonPath).Path
if ($env:VISION_API_KEY -notmatch '^[A-Za-z0-9_-]{43,256}$') { throw 'Set VISION_API_KEY in this terminal first.' }
if (-not (Get-Command cloudflared -ErrorAction SilentlyContinue)) { throw 'Install cloudflared first.' }
if (Get-NetTCPConnection -LocalPort 8001 -State Listen -ErrorAction SilentlyContinue) { throw 'Port 8001 is already in use; no process was stopped.' }
$logDir = Join-Path $repoRoot '.dev-logs'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$apiProcess = Start-Process -FilePath $PythonPath -ArgumentList @('-m', 'uvicorn', 'ai.vision_api.app:app', '--factory', '--host', '127.0.0.1', '--port', '8001', '--workers', '1', '--no-access-log') -WorkingDirectory $repoRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logDir 'vision.out.log') -RedirectStandardError (Join-Path $logDir 'vision.err.log')
try {
    $isReady = $false
    for ($attempt = 0; $attempt -lt 120; $attempt++) {
        if ($apiProcess.HasExited) { throw 'Vision exited; inspect .dev-logs/vision.err.log.' }
        try {
            $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8001/ready' -Headers @{ Authorization = "Bearer $env:VISION_API_KEY" } -TimeoutSec 1
            if ($health.status -eq 'ok') { $isReady = $true; break }
        } catch { }
        Start-Sleep -Seconds 1
    }
    if (-not $isReady) { throw 'Model did not become ready; inspect .dev-logs/vision.err.log.' }
    & (Join-Path $PSScriptRoot 'Start-VisionTunnel.ps1') -TunnelConfig $TunnelConfig
} finally {
    # Only stop the exact process created above, never a process found by port/name.
    if (-not $apiProcess.HasExited) { $apiProcess.Kill(); $apiProcess.WaitForExit() }
    $apiProcess.Dispose()
}
