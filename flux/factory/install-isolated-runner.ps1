# Activate only at a controlled stop. Never stop a running production task.
param(
    [switch]$Activate, [switch]$Rollback,
    [string]$RollbackDataDirectory = 'D:\LEVIF-SITE-3.1-main\TITAN-DATA',
    [string]$RollbackTaskName = 'LEVIF FLUX TITAN',
    [string]$RollbackWatchName = 'LEVIF FLUX TITAN Watchdog'
)
if ($Activate -and $Rollback) { throw 'Choose one operation' }
$ErrorActionPreference = 'Stop'
$repo = 'D:\FLUX-TITAN-RUNTIME'
$data = 'D:\LEVIF-SITE-3.1-main\TITAN-DATA'
$taskName = 'LEVIF FLUX TITAN'
$watchName = 'LEVIF FLUX TITAN Watchdog'
if ($Rollback) {
    $data = $RollbackDataDirectory
    $taskName = $RollbackTaskName
    $watchName = $RollbackWatchName
    if ([string]::IsNullOrWhiteSpace($taskName) -or [string]::IsNullOrWhiteSpace($watchName) -or $taskName -eq $watchName -or $taskName -match '[*?\[\]\\]' -or $watchName -match '[*?\[\]\\]') {
        throw 'Invalid or ambiguous rollback task names'
    }
}
if (!$Rollback -and !(Test-Path "$repo\flux\factory\isolated_cycle.py")) { throw 'Isolated runtime missing' }
if (!(Test-Path "$data\run-factory.ps1")) { throw 'Existing runner missing' }
$env:PYTHONDONTWRITEBYTECODE = '1'
if (!$Rollback) {
    py -3.12 "$repo\flux\factory\runtime_isolation.py" verify $repo
    if ($LASTEXITCODE -ne 0) { throw 'Isolated runtime verification failed' }
}
if (!$Activate -and !$Rollback) { Write-Host 'Verified only; no task changed.'; return }
$task = Get-ScheduledTask -TaskName $taskName -TaskPath '\'
$watch = Get-ScheduledTask -TaskName $watchName -TaskPath '\'
if ($task.State -ne 'Ready' -or $watch.State -ne 'Disabled') {
    throw 'Require stopped production task and disabled watchdog during controlled migration'
}
$lock = [System.IO.File]::Open("$data\runner.lock", 'OpenOrCreate', 'ReadWrite', 'None')
try {
    # Re-check scheduler state after securing the exclusive runner lock.
    $task = Get-ScheduledTask -TaskName $taskName -TaskPath '\'
    $watch = Get-ScheduledTask -TaskName $watchName -TaskPath '\'
    if ($task.State -ne 'Ready' -or $watch.State -ne 'Disabled') { throw 'Controlled stop changed while acquiring lock' }
    if ($Rollback) {
        $runner = Join-Path $data 'run-factory.ps1'
        $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -ExecutionPolicy Bypass -File "' + $runner + '"')
        Set-ScheduledTask -TaskName $taskName -TaskPath '\' -Action $action | Out-Null
        Write-Host 'Original action restored; re-enable watchdog and start existing task.'
        return
    }
    $runner = Join-Path $data 'run-factory-isolated.ps1'
    @'
$env:FLUX_TITAN_DATA = 'D:\LEVIF-SITE-3.1-main\TITAN-DATA'
$env:TEMP = "$env:FLUX_TITAN_DATA\temp"
$env:TMP = $env:TEMP
$env:PYTHONDONTWRITEBYTECODE = '1'
$credential = Join-Path $env:FLUX_TITAN_DATA 'catalog-token.dpapi'
if (Test-Path $credential) {
    $secure = (Get-Content $credential -Raw).Trim() | ConvertTo-SecureString -ErrorAction Stop
    $env:FLUX_CATALOG_TOKEN = [System.Net.NetworkCredential]::new('', $secure).Password
}
Start-Transcript -Path "$env:FLUX_TITAN_DATA\runner.log" -Append
$lock = $null
try {
    $lock = [System.IO.File]::Open("$env:FLUX_TITAN_DATA\runner.lock", 'OpenOrCreate', 'ReadWrite', 'None')
    while ($true) {
        $fluxCycleStarted = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() / 1000.0
        py -3.12 'D:\FLUX-TITAN-RUNTIME\flux\factory\isolated_cycle.py' --data $env:FLUX_TITAN_DATA
        $fluxCycleExit = $LASTEXITCODE
        $fluxContinue = $false
        if ($fluxCycleExit -eq 0) {
            try {
                $fluxCycle = Get-Content -LiteralPath (Join-Path $env:FLUX_TITAN_DATA 'integrated-cycle.json') -Raw -ErrorAction Stop | ConvertFrom-Json
                $fluxFlow = Get-Content -LiteralPath (Join-Path $env:FLUX_TITAN_DATA 'throughput-status.json') -Raw -ErrorAction Stop | ConvertFrom-Json
                $fluxPlan = Get-Content -LiteralPath (Join-Path $env:FLUX_TITAN_DATA 'titan-plan.json') -Raw -ErrorAction Stop | ConvertFrom-Json
                $fluxFresh = $fluxCycle.started_at -ge $fluxCycleStarted -and $fluxCycle.phase -eq 'cycle_finished' -and $fluxFlow.updated_at -ge $fluxCycle.started_at -and $fluxPlan.generated_at -ge $fluxCycle.started_at
                $fluxDesign = $fluxPlan.local_design
                $fluxProgress = $fluxFlow.delta.manufactured_products -gt 0 -or ($null -eq $fluxDesign.status -and ($fluxDesign.proposal_requests -gt 0 -or $fluxDesign.review_requests -gt 0))
                $fluxContinue = $fluxFresh -and $fluxProgress -and -not @($fluxFlow.reasons | Where-Object { $_ -match '^resource_(critical_memory_pressure|low_available_memory|low_disk|operator_pause|evaluation_backpressure)$' })
            } catch { $fluxContinue = $false }
        }
        if (-not $fluxContinue) { Start-Sleep -Seconds 300 }
    }
} finally {
    if ($null -ne $lock) { $lock.Dispose() }
    Stop-Transcript
}
'@ | Set-Content -Encoding UTF8 $runner
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -ExecutionPolicy Bypass -File "' + $runner + '"')
    Set-ScheduledTask -TaskName $taskName -TaskPath '\' -Action $action | Out-Null
} finally {
    $lock.Dispose()
}
Write-Host 'Action switched; original runner retained. Re-enable watchdog and start existing task.'
