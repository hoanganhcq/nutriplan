# Shared Windows-only operations. Dot-source this file; it does not start services.
$script:VisionNgrokUrl = 'https://tarnish-moonbeam-deeply.ngrok-free.dev'

function Get-VisionApiArguments {
    param([int]$Port = 8001)
    return @('-m', 'uvicorn', 'ai.vision_api.app:app', '--factory', '--host', '127.0.0.1', '--port', [string]$Port, '--workers', '1', '--no-access-log')
}

function Get-VisionKeyPath {
    if (-not $env:LOCALAPPDATA) { throw 'Windows LOCALAPPDATA is required.' }
    return Join-Path $env:LOCALAPPDATA 'NutriPlan/Vision/vision-api-key.dpapi'
}

function Assert-VisionKey {
    param([Security.SecureString]$Secret)
    $plain = [Net.NetworkCredential]::new('', $Secret).Password
    try {
        if ($plain -notmatch '^[A-Za-z0-9_-]{43,256}$') { throw 'The existing Vision Key must contain 43-256 URL-safe characters. No new Key was created.' }
    } finally { $plain = $null }
}

function Save-VisionKey {
    param([Security.SecureString]$Secret, [string]$Path = (Get-VisionKeyPath))
    Assert-VisionKey $Secret
    $folder = Split-Path -Parent $Path
    New-Item -ItemType Directory -Path $folder -Force | Out-Null
    # DPAPI CurrentUser + a private ACL. Never use -Key (portable encryption).
    $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User
    $folderAcl = [Security.AccessControl.DirectorySecurity]::new()
    $folderAcl.SetOwner($sid)
    $folderAcl.SetAccessRuleProtection($true, $false)
    $folderAcl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow'))
    Set-Acl -LiteralPath $folder -AclObject $folderAcl
    $encrypted = ConvertFrom-SecureString -SecureString $Secret
    Set-Content -LiteralPath $Path -Value $encrypted -Encoding ASCII
    $fileAcl = [Security.AccessControl.FileSecurity]::new()
    $fileAcl.SetOwner($sid)
    $fileAcl.SetAccessRuleProtection($true, $false)
    $fileAcl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid, 'FullControl', 'Allow'))
    Set-Acl -LiteralPath $Path -AclObject $fileAcl
}

function Read-VisionKey {
    param([string]$Path = (Get-VisionKeyPath))
    if (Test-Path -LiteralPath $Path) {
        try {
            $secret = ConvertTo-SecureString -String ([IO.File]::ReadAllText($Path).Trim()) -ErrorAction Stop
            Assert-VisionKey $secret
            return $secret
        } catch { throw 'Cannot decrypt/validate the saved Vision Key. Use the same Windows account; do not replace the Key or change Railway automatically.' }
    }
    if ($env:VISION_API_KEY) {
        $secret = ConvertTo-SecureString -String $env:VISION_API_KEY -AsPlainText -Force
    } else {
        $secret = Read-Host 'Enter the EXISTING Railway Vision API Key (not ngrok Authtoken)' -AsSecureString
    }
    Save-VisionKey -Secret $secret -Path $Path
    return $secret
}

function Test-VisionPortFree {
    param([int]$Port = 8001)
    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $Port)
    try { $listener.Start(); return $true }
    catch { return $false }
    finally { $listener.Stop() }
}

function ConvertTo-VisionNativeArgument {
    param([string]$Value)
    # Windows CRT argument escaping, including paths with spaces/trailing slashes.
    $builder = [Text.StringBuilder]::new('"')
    $slashes = 0
    foreach ($character in $Value.ToCharArray()) {
        if ($character -eq '\') { $slashes++; continue }
        if ($character -eq '"') {
            [void]$builder.Append(('\' * (2 * $slashes + 1)))
        } else { [void]$builder.Append(('\' * $slashes)) }
        [void]$builder.Append($character)
        $slashes = 0
    }
    [void]$builder.Append(('\' * (2 * $slashes)))
    [void]$builder.Append('"')
    return $builder.ToString()
}

function Start-VisionChild {
    param([string]$Executable, [string[]]$Arguments, [string]$WorkingDirectory,
          [Security.SecureString]$ApiKey)
    $info = [Diagnostics.ProcessStartInfo]::new()
    $info.FileName = $Executable
    $info.Arguments = (($Arguments | ForEach-Object { ConvertTo-VisionNativeArgument $_ }) -join ' ')
    $info.WorkingDirectory = $WorkingDirectory
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    # ngrok never needs the Vision Key; only the API child receives it.
    $info.EnvironmentVariables.Remove('VISION_API_KEY')
    if ($ApiKey) { $info.EnvironmentVariables['VISION_API_KEY'] = [Net.NetworkCredential]::new('', $ApiKey).Password }
    $process = [Diagnostics.Process]::new()
    $process.StartInfo = $info
    try { [void]$process.Start() }
    finally { $info.EnvironmentVariables.Remove('VISION_API_KEY') }
    return $process
}

function Stop-VisionChild {
    param([Diagnostics.Process]$Process)
    if ($null -ne $Process) {
        # Process objects are retained from Start(), never discovered by PID/port.
        if (-not $Process.HasExited) { $Process.Kill(); [void]$Process.WaitForExit(5000) }
        $Process.Dispose()
    }
}

function Test-VisionReady {
    param([string]$Url, [Security.SecureString]$ApiKey)
    $headers = @{ Authorization = 'Bearer ' + [Net.NetworkCredential]::new('', $ApiKey).Password }
    if ($Url.StartsWith('https://')) { $headers['ngrok-skip-browser-warning'] = '1' }
    try {
        $response = Invoke-RestMethod -Uri $Url -Headers $headers -TimeoutSec 5 -MaximumRedirection 0 -ErrorAction Stop
        return ($response.status -eq 'ok' -and $response.provider -eq 'vietfood')
    } catch { return $false }
    finally { $headers.Clear() }
}

function Invoke-VisionOwnedSession {
    param([scriptblock]$StartApi, [scriptblock]$StartTunnel,
          [scriptblock]$LocalReady, [scriptblock]$PublicReady,
          [scriptblock]$OnStarted = {}, [scriptblock]$KeepRunning = { $true })
    $api = $null
    $tunnel = $null
    try {
        $api = & $StartApi
        $ready = $false
        for ($attempt = 0; $attempt -lt 60; $attempt++) {
            if ($api.HasExited) { throw 'Vision API exited before readiness. Check dependencies, checkpoints, device and API Key.' }
            if (& $LocalReady) { $ready = $true; break }
            Start-Sleep -Seconds 2
        }
        if (-not $ready) { throw 'Vision model did not become ready. No tunnel was started.' }
        $tunnel = & $StartTunnel
        $ready = $false
        # At most three external requests on startup. No ongoing tunnel polling.
        foreach ($delay in @(2, 5, 10)) {
            Start-Sleep -Seconds $delay
            if ($tunnel.HasExited) { throw 'ngrok exited. Check its existing Authtoken, account limits and static domain ownership.' }
            if (& $PublicReady) { $ready = $true; break }
        }
        if (-not $ready) { throw 'ngrok readiness failed (Key/domain/network/quota). Railway settings and API Key were not changed.' }
        & $OnStarted $api $tunnel
        Write-Host 'VietFood + ngrok ready. Press Ctrl+C to stop only this session.'
        while (& $KeepRunning) {
            if ($api.HasExited -or $tunnel.HasExited) { throw 'A session process exited; stopping its owned companion.' }
            Start-Sleep -Milliseconds 250
        }
    } finally {
        try { Stop-VisionChild $tunnel }
        finally { Stop-VisionChild $api }
    }
}
