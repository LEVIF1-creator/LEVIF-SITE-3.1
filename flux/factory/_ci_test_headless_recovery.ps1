# Real scheduler + actual migration/rollback templates; DISPOSABLE task and data only.
param([Parameter(Mandatory=$true)][string]$Pythonw)
$ErrorActionPreference='Stop'
if($env:GITHUB_ACTIONS -ne 'true'){throw 'Disposable GitHub Actions runner required'}
$sourceGui=(Resolve-Path -LiteralPath $Pythonw).Path;$sourcePython=Join-Path ([IO.Path]::GetDirectoryName($sourceGui)) 'python.exe'
if([IO.Path]::GetFileName($sourceGui) -ine 'pythonw.exe' -or !(Test-Path -LiteralPath $sourcePython -PathType Leaf)){throw 'Expected real GUI and console Python executables'}
$system=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$root=Join-Path ([IO.Path]::GetTempPath()) ('flux-headless-recovery-'+[Guid]::NewGuid().ToString('N'))
$taskName='FLUX-HEADLESS-RECOVERY-FIXTURE-'+[Guid]::NewGuid().ToString('N')
$watchName=$taskName+'-WATCHDOG'
New-Item -ItemType Directory -Path $root|Out-Null
# Use the exact same canonical FullName checked by the production leaf guard.
$root=(Get-Item -LiteralPath $root -ErrorAction Stop).FullName
# Real stdlib and binaries, isolated from the hosted runtime and user packages.
# Full stdlib is copied without site-packages; no downloads and no install.
$private=Join-Path $root 'flux-python-native-fixture'
New-Item -ItemType Directory -Path $private|Out-Null
$sourceDir=[IO.Path]::GetDirectoryName($sourceGui)
Get-ChildItem -LiteralPath $sourceDir -File|Where-Object {$_.Extension -in @('.exe','.dll','.zip','._pth')}|Copy-Item -Destination $private
if(Test-Path -LiteralPath (Join-Path $sourceDir 'DLLs')){Copy-Item -LiteralPath (Join-Path $sourceDir 'DLLs') -Destination $private -Recurse}
if(Test-Path -LiteralPath (Join-Path $sourceDir 'Lib')){
 $destLib=Join-Path $private 'Lib';New-Item -ItemType Directory -Path $destLib|Out-Null
 Get-ChildItem -LiteralPath (Join-Path $sourceDir 'Lib')|Where-Object {$_.Name -ne 'site-packages'}|Copy-Item -Destination $destLib -Recurse
}
$gui=Join-Path $private 'pythonw.exe';$python=Join-Path $private 'python.exe'
& $python -E -s -S -B -c 'import ctypes, hashlib, subprocess, tempfile, json; assert hasattr(hashlib,"file_digest")'
if($LASTEXITCODE -ne 0){throw 'Private fixture runtime dependency check failed'}

[IO.File]::WriteAllText((Join-Path $root 'fixture.marker'),'DISPOSABLE-FLUX-RECOVERY-FIXTURE')
(ConvertTo-SecureString 'disposable-flux-dpapi-proof' -AsPlainText -Force | ConvertFrom-SecureString) | Set-Content -LiteralPath (Join-Path $root 'fixture-credential.dpapi')
foreach($name in @('cycle.lock','runner.lock')){[IO.File]::WriteAllText((Join-Path $root $name),'fixture-lock-sentinel')}
$runner=Join-Path $root 'run-factory.ps1';$receipt=Join-Path $root 'flux-headless-receipt.json';$entry=Join-Path $root 'flux-headless-entry.py'
@'
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$lock=[IO.File]::Open((Join-Path $root 'runner.lock'),'Open','ReadWrite','None')
try {
 $thisProcess=Get-CimInstance Win32_Process -Filter "ProcessId=$PID" -ErrorAction Stop
 $parent=Get-CimInstance Win32_Process -Filter ("ProcessId="+[int]$thisProcess.ParentProcessId) -ErrorAction Stop
 if($parent -and $parent.Name -ieq 'pythonw.exe' -and ([string]$parent.CommandLine).Contains((Join-Path $root 'flux-headless-entry.py'))) {
    Add-Type @"
using System;using System.Runtime.InteropServices;
public class FixtureConsole { [DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow(); }
"@
    if([FixtureConsole]::GetConsoleWindow() -ne [IntPtr]::Zero){exit 99}
    # Verify the actual GUI-launched PS shares the user's CurrentUser DPAPI.
    $secret=ConvertTo-SecureString ((Get-Content -LiteralPath (Join-Path $root 'fixture-credential.dpapi') -Raw).Trim())
    if ([System.Net.NetworkCredential]::new('', $secret).Password -cne 'disposable-flux-dpapi-proof'){exit 97}
    [IO.File]::WriteAllText((Join-Path $root 'fixture-dpapi-confirmed'),'yes')
    Write-Output 'actual-headless-relay-proof'
    [IO.File]::WriteAllText((Join-Path $root 'headless-running'),'yes')
    $deadline=[DateTime]::UtcNow.AddSeconds(50)
    while(!(Test-Path -LiteralPath (Join-Path $root 'headless-release')) -and [DateTime]::UtcNow -lt $deadline){Start-Sleep -Milliseconds 100}
 } else {
    [IO.File]::WriteAllText((Join-Path $root 'legacy-running'),[string]$PID)
    if(Test-Path -LiteralPath (Join-Path $root 'legacy-release')){[IO.File]::WriteAllText((Join-Path $root 'legacy-recovered'),'yes');exit 0}
    $deadline=[DateTime]::UtcNow.AddSeconds(70)
    while(!(Test-Path -LiteralPath (Join-Path $root 'legacy-release')) -and [DateTime]::UtcNow -lt $deadline){Start-Sleep -Milliseconds 100}
 }
} finally {$lock.Dispose()}
exit 0
'@|Set-Content -LiteralPath $runner -Encoding UTF8
# Copy the real production launcher byte-for-byte, not a stand-in.
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'headless_entry.py') -Destination $entry
function Sha([string]$p){return (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant()}
function StableSha($xml){$doc=[xml]$xml;$value=@($doc.Task.Principals.OuterXml,$doc.Task.Settings.OuterXml,$doc.Task.Triggers.OuterXml)-join "`n";$sha=[Security.Cryptography.SHA256]::Create();try{return [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($value))).Replace('-','').ToLowerInvariant()}finally{$sha.Dispose()}}
function Assert-True([bool]$value,[string]$reason){if(!$value){throw $reason}}
function Fixture-Diagnostic {
 # Fixed fields only; no XML, paths, command lines or captured script output.
 try {
  $t=Get-ScheduledTask -TaskName $taskName -TaskPath '\' -ErrorAction Stop
  $info=Get-ScheduledTaskInfo -TaskName $taskName -TaskPath '\' -ErrorAction Stop
  $status='missing';$statusPath=Join-Path $root 'migration-fixture-status.json'
  if(Test-Path -LiteralPath $statusPath -PathType Leaf){
   $raw=Get-Content -LiteralPath $statusPath -Raw
   if($raw -in @('headless_unverified','headless_cycle_busy','headless_task_changed','headless_not_idle','headless_active_worker','headless_memory_recovered','headless_restart_requested','headless_watchdog_race','headless_target_changed','headless_action_verified','headless_rolled_back','headless_deferred','headless_start_observed','headless_start_unconfirmed')){$status=$raw}else{$status='other'}
  }
  $stage='unknown';$stagePath=Join-Path $root 'migration-fixture-stage.txt'
  if(Test-Path -LiteralPath $stagePath -PathType Leaf){$raw=Get-Content -LiteralPath $stagePath -Raw;if($raw -match '^[a-z_]{1,40}$'){$stage=$raw}}
  $fixed=[ordered]@{status=$status;stage=$stage;task_state=[string]$t.State;action_count=@($t.Actions).Count;last_result=[int64]$info.LastTaskResult;legacy_marker=(Test-Path -LiteralPath (Join-Path $root 'legacy-running'));headless_marker=(Test-Path -LiteralPath (Join-Path $root 'headless-running'));recovery_receipt=(Test-Path -LiteralPath (Join-Path $root 'flux-headless-recovery.json'));cycle_lock_present=(Test-Path -LiteralPath (Join-Path $root 'cycle.lock'));runner_lock_present=(Test-Path -LiteralPath (Join-Path $root 'runner.lock'));backup_present=(@(Get-ChildItem -LiteralPath $root -Filter 'flux-headless-action-backup-*.xml' -File).Count -gt 0);headless_log_present=(@(Get-ChildItem -LiteralPath $root -Filter 'runner-headless-*.log' -File).Count -gt 0)}
  # Diagnose exact-leaf refusals without disclosing any path or hash.
  if($stage -in @('headless_receipt','headless_artifact_checks','rollback_template','locked_artifacts')){
   function LeafStatus([string]$path,[int]$limit){
    try{$f=Get-Item -LiteralPath $path -ErrorAction Stop;if($f.FullName -ine $path){return 'path_mismatch'};if($f.PSIsContainer -or $f.Length -gt $limit){return 'wrong_type_or_size'};if($f.Attributes -band [IO.FileAttributes]::ReparsePoint){return 'reparse'};$q=$f.Directory;while($q){if($q.Attributes -band [IO.FileAttributes]::ReparsePoint){return 'ancestor_reparse'};$q=$q.Parent};return 'ok'}catch [System.Management.Automation.ItemNotFoundException]{return 'missing'}catch{return 'unknown'}
   }
   $fixed['leaf_checks']=[ordered]@{receipt=(LeafStatus $receipt 16384);entry=(LeafStatus $entry 65536);runner=(LeafStatus $runner 65536);gui=(LeafStatus $gui 33554432);python=(LeafStatus $python 33554432);rollback_template=(LeafStatus (Join-Path $PSScriptRoot 'headless_rollback.ps1') 65536)}
  }
  # Distinguish stale scheduler state from a retained handle. This probe uses
  # only fixture files and never alters their contents or stops processes.
  if($stage -like 'runner_lock*'){
   $oldPidPath=Join-Path $root 'legacy-running'
   $fixed['old_process_present']=$false
   if(Test-Path -LiteralPath $oldPidPath -PathType Leaf){$oldPid=[int](Get-Content -LiteralPath $oldPidPath -Raw);$fixed['old_process_present']=($null -ne (Get-CimInstance Win32_Process -Filter "ProcessId=$oldPid" -OperationTimeoutSec 5 -ErrorAction Stop))}
   $probe=$null;try{$probe=[IO.File]::Open((Join-Path $root 'runner.lock'),[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None);$fixed['runner_lock_available']=$true}catch{$fixed['runner_lock_available']=$false}finally{if($probe){$probe.Dispose()}}
  }
  Write-Host ('headless recovery fixture diagnostic '+($fixed|ConvertTo-Json -Depth 3 -Compress))
 }catch{Write-Host 'headless recovery fixture diagnostic unavailable'}
}
function Wait-File([string]$name,[int]$seconds=35){$end=[DateTime]::UtcNow.AddSeconds($seconds);while(!(Test-Path -LiteralPath (Join-Path $root $name))){if([DateTime]::UtcNow -gt $end){Fixture-Diagnostic;throw "fixture timeout $name"};Start-Sleep -Milliseconds 100}}
function Wait-Ready([int]$seconds=40){$end=[DateTime]::UtcNow.AddSeconds($seconds);while((Get-ScheduledTask -TaskName $taskName -TaskPath '\').State -ne 'Ready'){if([DateTime]::UtcNow -gt $end){throw 'fixture not Ready'};Start-Sleep -Milliseconds 100}}
function Start-AndWait([string]$name){
 $prior=(Get-ScheduledTaskInfo -TaskName $name -TaskPath '\').LastRunTime
 Start-Sleep -Seconds 2
 Start-ScheduledTask -TaskName $name -TaskPath '\'
 $end=[DateTime]::UtcNow.AddSeconds(35)
 while((Get-ScheduledTaskInfo -TaskName $name -TaskPath '\').LastRunTime -le $prior){if([DateTime]::UtcNow -gt $end){throw 'fixture invocation unobserved'};Start-Sleep -Milliseconds 100}
}
$owner=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal=New-ScheduledTaskPrincipal -UserId $owner -LogonType Interactive
$settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 3)
$oldArgs='-NoProfile -ExecutionPolicy Bypass -File "'+$runner+'"'
$oldAction=New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $oldArgs
$watchCommand='if ((Get-ScheduledTask -TaskName '''+$taskName+''' -TaskPath ''\'').State -eq ''Ready'') { Start-ScheduledTask -TaskName '''+$taskName+''' -TaskPath ''\'' }'
$watchAction=New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -NonInteractive -Command "'+$watchCommand+'"')
$receiptData=[ordered]@{schema=1;state=$root;runner_sha=(Sha $runner);entry_sha=(Sha $entry);gui=$gui;gui_sha=(Sha $gui);python=$python;python_sha=(Sha $python)}
[IO.File]::WriteAllText($receipt,($receiptData|ConvertTo-Json -Compress))
$initialReceipt=[IO.File]::ReadAllBytes($receipt)
$cycleHash=Sha (Join-Path $root 'cycle.lock');$runnerLockHash=Sha (Join-Path $root 'runner.lock')
# Actual migration helper expects these already-confirmed callbacks from PR216.
function Save([string]$s){[IO.File]::WriteAllText((Join-Path $root 'migration-fixture-status.json'),$s)}
function Inspect-Task {
 $task=Get-ScheduledTask -TaskName $taskName -TaskPath '\'
 $watch=Get-ScheduledTask -TaskName $watchName -TaskPath '\'
 if($task.State -ne 'Running' -or @($task.Actions).Count -ne 1 -or [string]$task.Actions[0].Arguments -cne $oldArgs -or [IO.Path]::GetFileName([string]$task.Actions[0].Execute) -ine 'powershell.exe' -or [string]$task.Settings.MultipleInstances -ne 'IgnoreNew' -or [string]$task.Principal.UserId -ne [string]$watch.Principal.UserId -or [string]$watch.Actions[0].Arguments -cne [string]$watchAction.Arguments){return $null}
 return $runner
}
# Mock ONLY memory availability to exercise the low-memory migration path on CI.
# Task Scheduler and process lookup remain native.
function Get-CimInstance {
 param($ClassName,$Filter,$Property,$OperationTimeoutSec,$ErrorAction)
 if($ClassName -eq 'Win32_OperatingSystem'){return @{FreePhysicalMemory=3145728}}
 return CimCmdlets\Get-CimInstance @PSBoundParameters
}
. (Join-Path $PSScriptRoot 'headless_migration.ps1')
try {
 Register-ScheduledTask -TaskName $taskName -TaskPath '\' -Action $oldAction -Principal $principal -Settings $settings|Out-Null
 Register-ScheduledTask -TaskName $watchName -TaskPath '\' -Action $watchAction -Principal $principal -Settings $settings|Out-Null
 $stable=StableSha (Export-ScheduledTask -TaskName $taskName -TaskPath '\')
 Start-ScheduledTask -TaskName $taskName -TaskPath '\';Wait-File 'legacy-running'
 $parentId=[int](Get-Content -LiteralPath (Join-Path $root 'legacy-running') -Raw)
 $parent=Get-CimInstance Win32_Process -Filter "ProcessId=$parentId" -OperationTimeoutSec 5 -ErrorAction Stop
 Assert-True ($parent -and ([string]$parent.CommandLine).Contains($runner)) 'Actual fixture parent'
 # Idle fixture owns runner.lock, no actual factory worker exists.
 @{pid=$PID;phase='cycle_finished';updated_at=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds();paused=$false;invalid_control=$false;current_stage=$null}|ConvertTo-Json -Compress|Set-Content -LiteralPath (Join-Path $root 'integrated-cycle.json') -Encoding UTF8
 $cfg=@{fixture=$true;task=$taskName;headless=$true;memory=$true;cadence=$true;state=$root;exe=$python;fingerprint=(Sha $runner);worker=$PID;memory_reserve=5637144576;headless_sha=(Sha $receipt);headless_rollback_hash=(Sha (Join-Path $PSScriptRoot 'headless_rollback.ps1'));guard_file=(Join-Path $PSScriptRoot 'watchdog_guard.ps1')}
 Invoke-FluxHeadlessMigration $cfg $runner $parentId $parent.CreationDate
 Fixture-Diagnostic
 $migrationStatus=if(Test-Path -LiteralPath (Join-Path $root 'migration-fixture-status.json')){Get-Content -LiteralPath (Join-Path $root 'migration-fixture-status.json') -Raw}else{'missing'}
 if($migrationStatus -notin @('headless_start_observed','headless_start_unconfirmed','headless_action_verified')){throw 'migration fixture did not reach new action startup'}
 Wait-File 'headless-running'
 $newTask=Get-ScheduledTask -TaskName $taskName -TaskPath '\'
 Assert-True (@($newTask.Actions).Count -eq 2) 'Actual migration two actions'
 Assert-True ((StableSha (Export-ScheduledTask -TaskName $taskName -TaskPath '\')) -ceq $stable) 'Stable task settings after migration'
 Assert-True ((Get-Content -LiteralPath (Join-Path $root 'migration-fixture-status.json') -Raw) -eq 'headless_start_observed') 'Actual migration startup observed'
 Assert-True ($null -eq (Get-CimInstance Win32_Process -Filter "ProcessId=$parentId" -OperationTimeoutSec 5 -ErrorAction Stop)) 'Old fixture process must actually be gone before migration'
 $start=Get-Content -LiteralPath (Join-Path $root 'headless-start-status.json') -Raw|ConvertFrom-Json
 Assert-True ($start.status -eq 'child_started' -and $start.receipt_sha -ceq (Sha $receipt)) 'Real launcher startup marker'
 Assert-True ((Get-Content -LiteralPath (Join-Path $root 'fixture-dpapi-confirmed') -Raw) -ceq 'yes') 'Real GUI runner CurrentUser DPAPI'

 # Successful normal release must NOT restore old action.
 [IO.File]::WriteAllText((Join-Path $root 'headless-release'),'normal')
 Wait-Ready
 Assert-True (@((Get-ScheduledTask -TaskName $taskName -TaskPath '\').Actions).Count -eq 2) 'Normal exit must not rollback'
 $start=Get-Content -LiteralPath (Join-Path $root 'headless-start-status.json') -Raw|ConvertFrom-Json
 Assert-True ($start.status -eq 'child_exited' -and $start.receipt_sha -ceq (Sha $receipt)) 'Real launcher normal-exit marker'
 $logs=@(Get-ChildItem -LiteralPath $root -Filter 'runner-headless-*.log' -File)
 Assert-True ($logs.Count -gt 0 -and (@($logs|Where-Object {(Get-Content -LiteralPath $_.FullName -Raw).Contains('actual-headless-relay-proof')}).Count -gt 0)) 'Real bounded relay produced expected output'
 Write-Output 'real headless_entry.py private runtime, native GUI, child markers, CurrentUser DPAPI, console absence and relay verified'

 # Simulate later deterministic invalid receipt with no migration helper alive.
 [IO.File]::WriteAllText($receipt,'invalid fixture receipt')
 # Race with actual cross-runtime protocol: hold cycle.lock, rollback cannot mutate.
 $held=[IO.File]::Open((Join-Path $root 'cycle.lock'),[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::ReadWrite)
 try {$held.Lock(0,1);Start-AndWait $taskName;Wait-Ready;Assert-True (@((Get-ScheduledTask -TaskName $taskName -TaskPath '\').Actions).Count -eq 2) 'Rollback while cycle lock held'}finally{$held.Dispose()}
 # Same original watchdog retries the two-action task. Rollback action restores old action.
 Start-AndWait $watchName
 $end=[DateTime]::UtcNow.AddSeconds(35)
 do {$t=Get-ScheduledTask -TaskName $taskName -TaskPath '\';if(@($t.Actions).Count -eq 1){break};Start-Sleep -Milliseconds 200}while([DateTime]::UtcNow -lt $end)
 Assert-True (@($t.Actions).Count -eq 1 -and [string]$t.Actions[0].Arguments -ceq $oldArgs) 'Deterministic bad receipt did not restore old action'
 Wait-Ready
 Assert-True ((StableSha (Export-ScheduledTask -TaskName $taskName -TaskPath '\')) -ceq $stable) 'Stable settings after recovery'
 Assert-True ((Sha (Join-Path $root 'cycle.lock')) -ceq $cycleHash -and (Sha (Join-Path $root 'runner.lock')) -ceq $runnerLockHash) 'Persistent lock data changed'
 [IO.File]::WriteAllText((Join-Path $root 'legacy-release'),'recover')
 Start-AndWait $watchName;Wait-File 'legacy-recovered';Wait-Ready
 # Independent missing-executable scenario: re-stage only disposable fixture state.
 # No migration helper alive; exact inline second action must recover via watchdog.
 $recovery=Join-Path $root 'flux-headless-recovery.json'
 $r=Get-Content -LiteralPath $recovery -Raw -Encoding UTF8|ConvertFrom-Json
 [IO.File]::WriteAllBytes($receipt,$initialReceipt)
 $missing=Join-Path $root 'missing-fixture-pythonw.exe';Copy-Item -LiteralPath $gui -Destination $missing
 $r.gui=$missing;$r.gui_sha=Sha $missing;$r.first.execute=$missing
 $first=New-ScheduledTaskAction -Execute $missing -Argument $r.first.arguments
 $rollbackTemplate=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'headless_rollback.ps1') -Raw -Encoding UTF8
 function Stage-FixtureFallback($r) {
   # This overwrite is ONLY of the disposable test receipt, never production logic.
   [IO.File]::WriteAllText($recovery,($r|ConvertTo-Json -Depth 4 -Compress))
   $rc=[ordered]@{state=$root;task=$taskName;recovery_sha=(Sha $recovery)}
   $encoded=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($rc|ConvertTo-Json -Compress)))
   $rollbackArguments='-NoProfile -NonInteractive -EncodedCommand '+[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($rollbackTemplate.Replace('__RECOVERY_CONFIG__',$encoded)))
   $second=New-ScheduledTaskAction -Execute $system -Argument $rollbackArguments
   Set-ScheduledTask -TaskName $taskName -TaskPath '\' -Action @($first,$second)|Out-Null
 }
 # Wrong prior backup hash must not mutate even when GUI is deterministically missing.
 $validBackup=$r.backup_sha;$r.backup_sha='0'*64;Stage-FixtureFallback $r
 Remove-Item -LiteralPath $missing -Force # fixture-only copy created above
 Start-AndWait $taskName;Wait-Ready
 Assert-True (@((Get-ScheduledTask -TaskName $taskName -TaskPath '\').Actions).Count -eq 2) 'Ambiguous backup must never rollback'
 # Register while the fixture copy exists, then remove it as in native sequence proof.
 Copy-Item -LiteralPath $gui -Destination $missing
 $r.backup_sha=$validBackup;Stage-FixtureFallback $r
 Remove-Item -LiteralPath $missing -Force
 Start-AndWait $watchName
 $end=[DateTime]::UtcNow.AddSeconds(35)
 do {$t=Get-ScheduledTask -TaskName $taskName -TaskPath '\';if(@($t.Actions).Count -eq 1){break};Start-Sleep -Milliseconds 200}while([DateTime]::UtcNow -lt $end)
 Assert-True (@($t.Actions).Count -eq 1 -and [string]$t.Actions[0].Arguments -ceq $oldArgs) 'Missing executable did not restore old action'
 Wait-Ready
 Assert-True ((StableSha (Export-ScheduledTask -TaskName $taskName -TaskPath '\')) -ceq $stable) 'Stable settings after missing recovery'
 Write-Output 'actual migration helper and inline rollback verified: normal exit retained two actions, held lock and wrong backup refused rollback, watchdog restored original after deterministic bad receipt and missing executable'

} finally {
 [IO.File]::WriteAllText((Join-Path $root 'legacy-release'),'cleanup');[IO.File]::WriteAllText((Join-Path $root 'headless-release'),'cleanup')
 if(Get-ScheduledTask -TaskName $watchName -TaskPath '\' -ErrorAction SilentlyContinue){Unregister-ScheduledTask -TaskName $watchName -TaskPath '\' -Confirm:$false}
 if(Get-ScheduledTask -TaskName $taskName -TaskPath '\' -ErrorAction SilentlyContinue){Wait-Ready 75;Unregister-ScheduledTask -TaskName $taskName -TaskPath '\' -Confirm:$false}
}
exit 0
