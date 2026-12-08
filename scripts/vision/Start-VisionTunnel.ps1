[CmdletBinding()]
param([string]$TunnelConfig = '')
$ErrorActionPreference = 'Stop'
if (-not (Get-Command cloudflared -ErrorAction SilentlyContinue)) { throw 'Install cloudflared and reopen PowerShell (see docs/DEPLOY_VISION_LOCAL.md).' }
if ($env:VISION_API_KEY -notmatch '^[A-Za-z0-9_-]{43,256}$') { throw 'Set VISION_API_KEY in this terminal first.' }
$ready = Invoke-RestMethod -Uri 'http://127.0.0.1:8001/ready' -Headers @{ Authorization = "Bearer $env:VISION_API_KEY" } -TimeoutSec 5
if ($ready.status -ne 'ok') { throw 'Vision is not ready; tunnel was not started.' }
if ($TunnelConfig) {
    $resolvedConfig = (Resolve-Path -LiteralPath $TunnelConfig).Path
    & cloudflared tunnel --config $resolvedConfig --no-autoupdate run
} else {
    # Quick tunnel exposes only the dedicated, authenticated Vision app.
    & cloudflared tunnel --no-autoupdate --url http://127.0.0.1:8001
}
if ($LASTEXITCODE -ne 0) { throw "cloudflared exited with code $LASTEXITCODE" }
