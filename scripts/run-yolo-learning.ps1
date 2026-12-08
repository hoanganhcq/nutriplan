param(
    [Parameter(Mandatory)][string]$Python,
    [Parameter(Mandatory)][string]$Server,
    [Parameter(Mandatory)][string]$Model,
    [Parameter(Mandatory)][string]$Projector,
    [string]$Reference,
    [string]$Incoming,
    [string]$ReviewGold,
    [string]$Device = 'cpu',
    [switch]$Publish
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$teamData = Join-Path $repo 'data/continuous_learning'
if (-not $Reference) { $Reference = Join-Path $teamData 'reference' }
if (-not $Incoming) { $Incoming = Join-Path $teamData 'incoming' }
if (-not $ReviewGold) { $ReviewGold = Join-Path $teamData 'review-gold' }
$pythonPath = (Resolve-Path -LiteralPath $Python).Path
$serverPath = (Resolve-Path -LiteralPath $Server).Path
$modelPath = (Resolve-Path -LiteralPath $Model).Path
$projectorPath = (Resolve-Path -LiteralPath $Projector).Path
$referencePath = (Resolve-Path -LiteralPath $Reference).Path
$incomingPath = (Resolve-Path -LiteralPath $Incoming).Path
$reviewGoldPath = (Resolve-Path -LiteralPath $ReviewGold).Path
$portInUse = Get-NetTCPConnection -LocalPort 8082 -State Listen -ErrorAction SilentlyContinue
if ($portInUse) { throw 'Port 8082 is in use. Stop the other local reviewer before starting this task.' }

$state = Join-Path $env:LOCALAPPDATA 'NutriPlan/yolo-learning'
New-Item -ItemType Directory -Path $state -Force | Out-Null
$reviewerArgs = @(
    '--model', ('"{0}"' -f $modelPath), '--mmproj', ('"{0}"' -f $projectorPath),
    '--alias', 'nutriplan-yolo-review', '--host', '127.0.0.1', '--port', '8082',
    '--ctx-size', '8192', '--parallel', '1', '--no-webui', '--no-cache-prompt', '--log-disable'
)
if ($Device -ne 'cpu') { $reviewerArgs += @('--n-gpu-layers', '0', '--no-mmproj-offload') }
$workerArgs = @(
    '-m', 'ai.training.continuous_yolo', '--root', $state, 'watch', '--reference', $referencePath,
    '--incoming', $incomingPath, '--device', $Device, '--review-gold', $reviewGoldPath
)
if ($Publish) { $workerArgs += '--publish' }

Push-Location -LiteralPath $repo
try {
    $reviewer = Start-Process -FilePath $serverPath -ArgumentList $reviewerArgs `
        -WindowStyle Hidden -PassThru
    $startLimit = (Get-Date).AddMinutes(3)
    do {
        if ($reviewer.HasExited) { throw 'The visual reviewer exited during startup.' }
        try {
            $props = Invoke-RestMethod 'http://127.0.0.1:8082/props' -TimeoutSec 2
            if ($props.modalities.vision -eq $true) { break }
        } catch [System.Net.WebException] {}
        if ((Get-Date) -gt $startLimit) { throw 'The visual reviewer did not become ready.' }
        Start-Sleep -Seconds 2
    } while ($true)

    # If either process exits, stop the other so Task Scheduler can restart the pair.
    $quotedWorker = $workerArgs | ForEach-Object { '"{0}"' -f $_ }
    $worker = Start-Process -FilePath $pythonPath -ArgumentList $quotedWorker -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $state 'worker.log') `
        -RedirectStandardError (Join-Path $state 'worker.err.log') -PassThru
    while (-not ($worker.HasExited -or $reviewer.HasExited)) { Start-Sleep -Seconds 5 }
    throw 'A continuous-learning process exited. Check the local worker logs.'
} finally {
    foreach ($process in @($worker, $reviewer)) {
        if ($process -and -not $process.HasExited) { Stop-Process -Id $process.Id }
    }
    Pop-Location
}
