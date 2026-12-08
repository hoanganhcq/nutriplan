[CmdletBinding()]
param([string]$PythonPath = '')
$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
if (-not $PythonPath) { $PythonPath = Join-Path $repoRoot 'backend/.venv/Scripts/python.exe' }
if (-not (Test-Path -LiteralPath $PythonPath -PathType Leaf)) { throw 'Python not found. Pass -PythonPath with the Vision venv interpreter.' }
if ($env:VISION_API_KEY -notmatch '^[A-Za-z0-9_-]{43,256}$') { throw 'Set VISION_API_KEY in this terminal first (see docs/DEPLOY_VISION_LOCAL.md).' }
if (-not $env:VISION_DEVICE) { $env:VISION_DEVICE = 'cpu' }
Push-Location $repoRoot
try {
    # Single process: one model instance. Never bind to 0.0.0.0 or use --reload.
    & $PythonPath -m uvicorn ai.vision_api.app:app --factory --host 127.0.0.1 --port 8001 --workers 1 --no-access-log
    if ($LASTEXITCODE -ne 0) { throw "Vision API exited with code $LASTEXITCODE" }
} finally { Pop-Location }
