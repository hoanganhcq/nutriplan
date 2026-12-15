# Isolated test harness only: never uses ngrok, port 8001 or a public endpoint.
param([string]$PythonPath, [string]$RepoRoot, [int]$ApiPort, [int]$TunnelPort,
      [string]$Marker, [string]$Stub, [switch]$FailTunnel)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../VisionRuntime.ps1')
$secret = ConvertTo-SecureString ('isolated-operation-test-' + ('x' * 43)) -AsPlainText -Force
try {
    Invoke-VisionOwnedSession -StartApi {
        Start-VisionChild $PythonPath (Get-VisionApiArguments -Port $ApiPort) $RepoRoot $secret
    } -LocalReady { Test-VisionReady "http://127.0.0.1:$ApiPort/ready" $secret } -StartTunnel {
        if ($FailTunnel) { return Start-VisionChild $PythonPath @('-c', 'raise SystemExit(1)') $RepoRoot }
        Start-VisionChild $PythonPath @($Stub, [string]$TunnelPort, [string]$ApiPort) $RepoRoot
    } -PublicReady {
        # Exercise real authenticated HTTP forwarding without touching ngrok Free.
        Test-VisionReady "http://127.0.0.1:$TunnelPort/ready" $secret
    } -OnStarted {
        param($api, $tunnel)
        @{ api = $api.Id; tunnel = $tunnel.Id } | ConvertTo-Json | Set-Content -LiteralPath $Marker
    }
} finally { $secret.Dispose() }
