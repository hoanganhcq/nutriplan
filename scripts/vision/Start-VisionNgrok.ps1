[CmdletBinding()]
param([string]$PythonPath = '', [string]$TunnelUrl = $env:VISION_NGROK_URL, [switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'VisionRuntime.ps1')
if (-not $CheckOnly -or $TunnelUrl) {
    $parsedUrl = $null
    if (-not [Uri]::TryCreate($TunnelUrl, [UriKind]::Absolute, [ref]$parsedUrl) -or
        $parsedUrl.Scheme -ne 'https' -or $parsedUrl.IsLoopback -or
        $parsedUrl.AbsolutePath -ne '/' -or $parsedUrl.Query -or $parsedUrl.Fragment -or $parsedUrl.UserInfo) {
        throw 'Set VISION_NGROK_URL or -TunnelUrl to your named HTTPS ngrok origin.'
    }
    $TunnelUrl = $parsedUrl.GetLeftPart([UriPartial]::Authority)
}
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
if (-not $PythonPath) { $PythonPath = Join-Path $repoRoot 'backend/.venv/Scripts/python.exe' }
$PythonPath = (Resolve-Path -LiteralPath $PythonPath).Path
$ngrok = Get-Command ngrok -CommandType Application -ErrorAction Stop
$portFree = Test-VisionPortFree
$ngrokRunning = @(Get-Process -Name ngrok -ErrorAction SilentlyContinue).Count -gt 0
if (-not $CheckOnly -and (-not $portFree -or $ngrokRunning)) {
    throw 'Port 8001 or ngrok is already in use. Existing processes were left untouched. Stop your old session manually before starting this launcher.'
}
# These commands only validate local configuration; they never create a tunnel.
$version = & $ngrok.Source version 2>&1
if ($LASTEXITCODE -ne 0) { throw 'Cannot run ngrok. Check your Windows installation.' }
$helpText = (& $ngrok.Source http --help 2>&1) -join "`n"
if ($helpText -notmatch '--url' -or $helpText -notmatch '--inspect') { throw 'ngrok must support --url and --inspect=false.' }
$configResult = & $ngrok.Source config check 2>&1
if ($LASTEXITCODE -ne 0) { throw 'Existing ngrok configuration is invalid. No Authtoken was printed or changed.' }
Push-Location $repoRoot
try {
    & $PythonPath -m ai.vision_api.preflight
    if ($LASTEXITCODE -ne 0) { throw 'Vision preflight failed. See the safe diagnostics above; dependencies are not installed automatically.' }
    if ($CheckOnly) {
        Write-Host "Preflight passed. Port8001Free=$portFree; ExistingNgrok=$ngrokRunning; SavedKey=$(Test-Path -LiteralPath (Get-VisionKeyPath)). No services started/stopped."
        return
    }
    $mutex = [Threading.Mutex]::new($false, 'Local\NutriPlan.VisionNgrok')
    $ownsMutex = $false
    try {
        try { $ownsMutex = $mutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $ownsMutex = $true }
        if (-not $ownsMutex) { throw 'Another NutriPlan ngrok launcher is active.' }
        # Recheck after acquiring the lock, before prompting for or decrypting a Key.
        if (-not (Test-VisionPortFree) -or @(Get-Process -Name ngrok -ErrorAction SilentlyContinue).Count) { throw 'Another Vision/ngrok process started. Nothing was stopped.' }
        $key = Read-VisionKey
        try {
            Invoke-VisionOwnedSession -StartApi {
                Start-VisionChild -Executable $PythonPath -Arguments (Get-VisionApiArguments) -WorkingDirectory $repoRoot -ApiKey $key
            } -StartTunnel {
                Start-VisionChild -Executable $ngrok.Source -WorkingDirectory $repoRoot -Arguments @('http', 'http://127.0.0.1:8001', "--url=$TunnelUrl", '--inspect=false', '--log=stdout', '--log-format=json', '--log-level=warn')
            } -LocalReady { Test-VisionReady 'http://127.0.0.1:8001/ready' $key } -PublicReady { Test-VisionReady "$TunnelUrl/ready" $key }
        } finally { if ($key) { $key.Dispose() } }
    } finally {
        if ($ownsMutex) { $mutex.ReleaseMutex() }
        $mutex.Dispose()
    }
} finally { Pop-Location }
