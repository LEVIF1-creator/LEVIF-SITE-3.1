# Disposable native diagnostic: does Scheduler run action #2 after a failed/missing #1?
# NOT a production fallback implementation. No real task or data touched.
param([Parameter(Mandatory=$true)][string]$Pythonw)
$ErrorActionPreference='Stop'
if ($env:GITHUB_ACTIONS -ne 'true') {throw 'Disposable GitHub Actions runner required'}
$root=Join-Path ([IO.Path]::GetTempPath()) ('flux-headless-fallback-'+[Guid]::NewGuid().ToString('N'))
$taskName='FLUX-HEADLESS-FALLBACK-FIXTURE-'+[Guid]::NewGuid().ToString('N')
New-Item -ItemType Directory -Path $root|Out-Null
$pythonwFull=(Resolve-Path -LiteralPath $Pythonw).Path
if ([IO.Path]::GetFileName($pythonwFull) -ine 'pythonw.exe'){throw 'Expected GUI CPython'}
$owner=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal=New-ScheduledTaskPrincipal -UserId $owner -LogonType Interactive
$settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 2)
function Wait-Finished {
 $deadline=[DateTime]::UtcNow.AddSeconds(35)
 do {Start-Sleep -Milliseconds 250;$t=Get-ScheduledTask -TaskName $taskName -TaskPath '\'}while($t.State -eq 'Running' -and [DateTime]::UtcNow -lt $deadline)
 # If launch has not yet started, wait for LastRunTime to change (task service is asynchronous).
 $startDeadline=[DateTime]::UtcNow.AddSeconds(10)
 while((Get-ScheduledTaskInfo -TaskName $taskName -TaskPath '\').LastRunTime -le $script:priorRun -and [DateTime]::UtcNow -lt $startDeadline){Start-Sleep -Milliseconds 250}
 $deadline=[DateTime]::UtcNow.AddSeconds(35)
 while((Get-ScheduledTask -TaskName $taskName -TaskPath '\').State -eq 'Running' -and [DateTime]::UtcNow -lt $deadline){Start-Sleep -Milliseconds 250}
 if ((Get-ScheduledTask -TaskName $taskName -TaskPath '\').State -ne 'Ready'){throw 'Fixture not Ready'}
 if ((Get-ScheduledTaskInfo -TaskName $taskName -TaskPath '\').LastRunTime -le $script:priorRun){throw 'Fixture run not observed'}
}
function New-MarkerAction([string]$name) {
 $marker=Join-Path $root $name
 $command="[IO.File]::WriteAllText('"+$marker.Replace("'","''")+"','second action executed')"
 return New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -NonInteractive -Command "'+$command+'"')
}
try {
 $launcher=Join-Path $root 'flux-headless-entry.py'
 Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'headless_entry.py') -Destination $launcher
 # Actual candidate rejects the invalid receipt without running a worker.
 [IO.File]::WriteAllText((Join-Path $root 'flux-headless-receipt.json'),'invalid fixture receipt')
 $bad=New-ScheduledTaskAction -Execute $pythonwFull -Argument ('-E -s -S -B "'+$launcher+'" '+('0'*64))
 $second=New-MarkerAction 'after-bad-receipt'
 Register-ScheduledTask -TaskName $taskName -TaskPath '\' -Action @($bad,$second) -Principal $principal -Settings $settings|Out-Null
 $script:priorRun=(Get-ScheduledTaskInfo -TaskName $taskName -TaskPath '\').LastRunTime
 Start-ScheduledTask -TaskName $taskName -TaskPath '\';Wait-Finished
 $badContinued=Test-Path -LiteralPath (Join-Path $root 'after-bad-receipt')
 # Register an existing disposable copy, remove it only after action registration.
 # This models a deterministic executable-not-found before Pythonw begins.
 $missing=Join-Path $root 'vanishing-fixture.exe'
 Copy-Item -LiteralPath $pythonwFull -Destination $missing
 $first=New-ScheduledTaskAction -Execute $missing -Argument '-E -s -S -B -c "raise SystemExit(91)"'
 $second=New-MarkerAction 'after-missing-executable'
 Set-ScheduledTask -TaskName $taskName -TaskPath '\' -Action @($first,$second)|Out-Null
 Remove-Item -LiteralPath $missing -Force # only the disposable copy created above
 Start-Sleep -Seconds 2 # LastRunTime can have one-second resolution
 $script:priorRun=(Get-ScheduledTaskInfo -TaskName $taskName -TaskPath '\').LastRunTime
 Start-ScheduledTask -TaskName $taskName -TaskPath '\';Wait-Finished
 $missingContinued=Test-Path -LiteralPath (Join-Path $root 'after-missing-executable')
 Write-Output "sequential fallback fixture: invalid receipt=$badContinued; missing executable=$missingContinued"
 if (!$badContinued -or !$missingContinued) {throw 'Sequential fallback insufficient; migration must remain disabled and watchdog recovery is required'}
} finally {
 if (Get-ScheduledTask -TaskName $taskName -TaskPath '\' -ErrorAction SilentlyContinue) {Unregister-ScheduledTask -TaskName $taskName -TaskPath '\' -Confirm:$false}
}

# Expected negative native child exit codes must not poison successful CI step.
exit 0
