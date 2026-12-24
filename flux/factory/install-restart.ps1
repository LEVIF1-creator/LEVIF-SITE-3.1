# Run once as the Windows user who owns the factory. No secrets stored.
$ErrorActionPreference = 'Stop'
$repo = 'D:\LEVIF-SITE-GITHUB'
$data = 'D:\LEVIF-SITE-3.1-main\TITAN-DATA'
if (!(Test-Path "$repo\flux\factory\factory.py")) { throw 'Factory repository missing' }
New-Item -ItemType Directory -Force "$data\temp" | Out-Null
$runner = Join-Path $data 'run-factory.ps1'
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
Set-Location 'D:\LEVIF-SITE-GITHUB'
$lock = $null
try {
    $lock = [System.IO.File]::Open("$env:FLUX_TITAN_DATA\runner.lock", 'OpenOrCreate', 'ReadWrite', 'None')
    while ($true) {
        git pull --ff-only --quiet
        $fluxCycleStarted = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() / 1000.0
        py -3.12 flux/factory/factory.py --progressive
        $status = @{ utc = [DateTime]::UtcNow.ToString('o'); exit_code = $LASTEXITCODE }
        $status | ConvertTo-Json | Set-Content -Encoding UTF8 "$env:FLUX_TITAN_DATA\runner-status.json"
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
$trigger = New-ScheduledTaskTrigger -AtLogOn -User ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name)
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName 'LEVIF FLUX TITAN' -Action $action -Trigger $trigger -Settings $settings -Description 'Resume local FLUX production at Windows sign-in' -Force
Write-Host 'Installed. Stop the previous manual loop before starting this task. Publication credentials must be configured separately.'

# Independent periodic recovery: never terminate a running factory.
$watch = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -NonInteractive -Command "if ((Get-ScheduledTask -TaskName ''LEVIF FLUX TITAN'' -ErrorAction Stop).State -eq ''Ready'') { Start-ScheduledTask -TaskName ''LEVIF FLUX TITAN'' }"'
$watchTrigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 2)
$watchSettings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName 'LEVIF FLUX TITAN Watchdog' -Action $watch -Trigger $watchTrigger -Settings $watchSettings -Description 'Recover stopped FLUX runner; does not kill active cycles' -Force
