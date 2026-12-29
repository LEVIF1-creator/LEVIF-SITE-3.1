# Invoked ONLY by the existing exact-idle PowerShell cutover helper after its checks.
# Retain shared cycle byte lock and runner exclusive lock across action change.
function Invoke-FluxHeadlessMigration($c,[string]$runner,[int]$runnerPid,$runnerCreated) {
 $cycleLock=$null;$runnerLock=$null;$savedAction=$null;$newAction=$null;$newActions=$null;$changed=$false;$rolledBack=$false
 $taskName='LEVIF FLUX TITAN';$taskPath='\'
 if ($c.fixture) {
   if ($env:GITHUB_ACTIONS -ne 'true' -or $c.task -notmatch '^FLUX-HEADLESS-RECOVERY-FIXTURE-[a-f0-9]{32}$' -or [IO.Path]::GetFileName([string]$c.state) -notmatch '^flux-headless-recovery-[a-f0-9]{32}$' -or (Get-Content -LiteralPath (Join-Path $c.state 'fixture.marker') -Raw) -ne 'DISPOSABLE-FLUX-RECOVERY-FIXTURE') {return}
   $taskName=[string]$c.task
 }
 function FixtureStage([string]$s) {if($c.fixture){[IO.File]::WriteAllText((Join-Path $c.state 'migration-fixture-stage.txt'),$s)}}
 function Key-Action($a) {return @([string]$a.Execute,[string]$a.Arguments,[string]$a.WorkingDirectory) -join "`n"}
 function Key-Actions($actions) {return @($actions|ForEach-Object {Key-Action $_})-join "`n--`n"}
 function BytesSha([byte[]]$data) {$sha=[Security.Cryptography.SHA256]::Create();try{return [BitConverter]::ToString($sha.ComputeHash($data)).Replace('-','').ToLowerInvariant()}finally{$sha.Dispose()}}
 function Durable-NewFile([string]$path,[byte[]]$raw) {
   # Never overwrite existing recovery plan. Publish same-directory with write-through.
   if(Test-Path -LiteralPath $path){throw 'recovery receipt already exists'}
   $tmp=$path+'.'+[Guid]::NewGuid().ToString('N')+'.pending'
   $f=[IO.File]::Open($tmp,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
   try {$f.Write($raw,0,$raw.Length);$f.Flush($true)} finally {$f.Dispose()}
   Add-Type @"
using System;
using System.Runtime.InteropServices;
public class FluxHeadlessDurableMove {
 [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)] public static extern bool MoveFileEx(string from, string to, int flags);
}
"@
   if(![FluxHeadlessDurableMove]::MoveFileEx($tmp,$path,8)){throw 'durable recovery receipt publication failed'}
   if((Hash-LocalLeaf $path 65536) -cne (BytesSha $raw)){throw 'recovery receipt readback mismatch'}
 }
 function Stable-TaskXml($xml) {
   $doc=[xml]$xml
   return @($doc.Task.Principals.OuterXml,$doc.Task.Settings.OuterXml,$doc.Task.Triggers.OuterXml) -join "`n"
 }
 function Check-Task([string]$state,[string]$key,[string]$stable) {
   $task=Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
   if (@($task).Count -ne 1 -or @($task.Actions).Count -notin @(1,2) -or $task.State -ne $state -or
       [string]$task.Settings.MultipleInstances -ne 'IgnoreNew' -or (Key-Actions $task.Actions) -cne $key) {return $null}
   $me=[System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
   $u=[string]$task.Principal.UserId; $sid=if($u -match '^S-1-'){$u}else{([System.Security.Principal.NTAccount]::new($u)).Translate([System.Security.Principal.SecurityIdentifier]).Value}
   if ($sid -ne $me -or (Stable-TaskXml (Export-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop)) -cne $stable) {return $null}
   return $task
 }
 function Exact-LocalLeaf([string]$path,[int]$limit) {
   $p=Get-Item -LiteralPath $path -ErrorAction Stop
   if ($p.PSIsContainer -or $p.Length -gt $limit -or ($p.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $p.FullName -ine $path) {throw 'invalid local file'}
   $q=$p.Directory
   while($q) {if ($q.Attributes -band [IO.FileAttributes]::ReparsePoint) {throw 'invalid local directory'};$q=$q.Parent}
 }
 function Hash-LocalLeaf([string]$path,[int]$limit) {
   Exact-LocalLeaf $path $limit
   $s=[IO.File]::Open($path,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
   try {$sha=[Security.Cryptography.SHA256]::Create();try{return [BitConverter]::ToString($sha.ComputeHash($s)).Replace('-','').ToLowerInvariant()}finally{$sha.Dispose()}}finally{$s.Dispose()}
 }
 try {
   FixtureStage 'initial_identity'
   if (!$c.headless -or !$c.memory -or !$c.cadence -or $runner -ine (Join-Path $c.state 'run-factory.ps1')) {Save 'headless_unverified';return}
   FixtureStage 'inspect_legacy'
   if ((Inspect-Task) -ine $runner) {Save 'headless_unverified';return}
   FixtureStage 'legacy_metadata'
   $old=Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
   $savedAction=$old.Actions[0];$oldKey=Key-Action $savedAction
   if ([string]$old.Principal.LogonType -ne 'Interactive' -or ![string]::IsNullOrWhiteSpace([string]$savedAction.WorkingDirectory)) {Save 'headless_unverified';return}
   FixtureStage 'legacy_xml'
   $xml=Export-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
   if ([string]::IsNullOrWhiteSpace($xml)){throw 'backup unavailable'}
   $stable=Stable-TaskXml $xml
   if ([string]::IsNullOrWhiteSpace($stable)) {throw 'task settings unverifiable'}
   FixtureStage 'headless_receipt'
   $rec=Join-Path $c.state 'flux-headless-receipt.json';$entry=Join-Path $c.state 'flux-headless-entry.py'
   if ((Hash-LocalLeaf $rec 16384) -ine $c.headless_sha){throw 'receipt changed'}
   FixtureStage 'headless_artifact_checks'
   $r=Get-Content -LiteralPath $rec -Raw -Encoding UTF8 | ConvertFrom-Json
   $gui=Join-Path ([IO.Path]::GetDirectoryName([string]$c.exe)) 'pythonw.exe'
   if ($r.schema -ne 1 -or $r.state -ine $c.state -or $r.gui -ine $gui -or $r.python -ine $c.exe -or
       $r.runner_sha -ine $c.fingerprint -or (Hash-LocalLeaf $runner 65536) -ine $r.runner_sha -or
       (Hash-LocalLeaf $entry 65536) -ine $r.entry_sha -or (Hash-LocalLeaf $gui 33554432) -ine $r.gui_sha -or
       (Hash-LocalLeaf $c.exe 33554432) -ine $r.python_sha) {throw 'target identity changed'}
   FixtureStage 'target_action'
   $targetArgs='-E -s -S -B "'+$entry+'" '+$c.headless_sha
   $params=@{Execute=$gui;Argument=$targetArgs}
   if (![string]::IsNullOrWhiteSpace([string]$savedAction.WorkingDirectory)) {$params.WorkingDirectory=[string]$savedAction.WorkingDirectory}
   $newAction=New-ScheduledTaskAction @params
   FixtureStage 'rollback_template'
   $rollbackSource=Join-Path ([IO.Path]::GetDirectoryName($c.guard_file)) 'headless_rollback.ps1'
   if ((Hash-LocalLeaf $rollbackSource 65536) -ine $c.headless_rollback_hash){throw 'rollback template changed'}
   $rollbackTemplate=Get-Content -LiteralPath $rollbackSource -Raw -Encoding UTF8
   # This is the SAME byte lock used by factory.acquire_cycle_lock via msvcrt.
   # Open existing persistent lock only, never truncate/unlink/create.
   FixtureStage 'cycle_lock'
   $cyclePath=Join-Path $c.state 'cycle.lock';Exact-LocalLeaf $cyclePath 1048576
   $cycleLock=[IO.File]::Open($cyclePath,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::ReadWrite)
   try {$cycleLock.Lock(0,1)}catch{Save 'headless_cycle_busy';return}
   FixtureStage 'locked_task_identity'
   if (!(Check-Task 'Running' $oldKey $stable)) {Save 'headless_task_changed';return}
   # Recheck parent PID/creation date, fresh completed cycle and user pause UNDER lock.
   FixtureStage 'parent_identity'
   $p=Get-CimInstance Win32_Process -Filter "ProcessId=$runnerPid" -OperationTimeoutSec 5 -ErrorAction Stop
   if (!$p -or $p.CreationDate -ne $runnerCreated -or ([string]$p.CommandLine).IndexOf($runner,[StringComparison]::OrdinalIgnoreCase) -lt 0) {Save 'headless_task_changed';return}
   FixtureStage 'idle_cycle'
   $finished=Get-Content -LiteralPath (Join-Path $c.state 'integrated-cycle.json') -Raw | ConvertFrom-Json
   $age=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()-[double]$finished.updated_at
   if ($finished.pid -ne $c.worker -or $finished.phase -ne 'cycle_finished' -or $finished.current_stage -or $finished.paused -or $finished.invalid_control -or $age -lt 0 -or $age -gt 90) {Save 'headless_not_idle';return}
   $controlFile=Join-Path $c.state 'factory-control.json'
   if (Test-Path -LiteralPath $controlFile -PathType Leaf) {
      $latestControl=Get-Content -LiteralPath $controlFile -Raw | ConvertFrom-Json
      if ($latestControl.paused -ne $false) {Save 'headless_not_idle';return}
   }
   FixtureStage 'worker_absence'
   $workers=Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe' OR Name='py.exe' OR Name='pyw.exe'" -OperationTimeoutSec 5 -ErrorAction Stop
   if (@($workers|Where-Object {$_.CommandLine -match '(?i)[\\/]flux[\\/]factory[\\/](factory|isolated_cycle)\.py(?:["\s]|$)'}).Count -gt 0) {Save 'headless_active_worker';return}
   FixtureStage 'memory_guard'
   $osInfo=Get-CimInstance Win32_OperatingSystem -Property FreePhysicalMemory -OperationTimeoutSec 5 -ErrorAction Stop
   if (!$osInfo -or $null -eq $osInfo.FreePhysicalMemory) {Save 'headless_deferred';return}
   if ([int64]$osInfo.FreePhysicalMemory*1024 -ge [int64]$c.memory_reserve) {Save 'headless_memory_recovered';return}
   FixtureStage 'backup_xml'
   $backup=Join-Path $c.state ('flux-headless-action-backup-'+[Guid]::NewGuid().ToString('N')+'.xml')
   # Persist backup before mutation. No credentials in interactive task XML.
   $backupStream=[IO.File]::Open($backup,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
   try {$raw=[Text.Encoding]::UTF8.GetBytes($xml);$backupStream.Write($raw,0,$raw.Length);$backupStream.Flush($true)} finally {$backupStream.Dispose()}
   if ([IO.File]::ReadAllText($backup,[Text.Encoding]::UTF8) -cne $xml) {throw 'backup readback failed'}
   # Embedded fallback has no dependency on the GUI launcher or a separate script.
   $owner=[System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
   $recovery=Join-Path $c.state 'flux-headless-recovery.json'
   FixtureStage 'recovery_receipt'
   $recoveryData=[ordered]@{schema=1;state=[string]$c.state;task=$taskName;owner_sid=$owner;stable_sha=(BytesSha ([Text.Encoding]::UTF8.GetBytes($stable)));backup=$backup;backup_sha=(Hash-LocalLeaf $backup 1048576);old=@{execute=[string]$savedAction.Execute;arguments=[string]$savedAction.Arguments;work=[string]$savedAction.WorkingDirectory};first=@{execute=$gui;arguments=$targetArgs;work=''};gui=$gui;gui_sha=[string]$r.gui_sha;python=[string]$c.exe;python_sha=[string]$r.python_sha;runner_sha=[string]$r.runner_sha;receipt_sha=[string]$c.headless_sha;entry_sha=[string]$r.entry_sha;rollback_template_sha=[string]$c.headless_rollback_hash}
   $recoveryRaw=[Text.Encoding]::UTF8.GetBytes(($recoveryData|ConvertTo-Json -Depth 4 -Compress))
   FixtureStage 'durable_recovery'
   Durable-NewFile $recovery $recoveryRaw
   $recoverySha=BytesSha $recoveryRaw
   $rollbackConfig=[ordered]@{state=[string]$c.state;task=$taskName;recovery_sha=$recoverySha}
   $encoded=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($rollbackConfig|ConvertTo-Json -Compress)))
   FixtureStage 'rollback_encoding'
   $rollbackCode=$rollbackTemplate.Replace('__RECOVERY_CONFIG__',$encoded)
   $rollbackArgs='-NoProfile -NonInteractive -EncodedCommand '+[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($rollbackCode))
   if($rollbackArgs.Length -gt 32000){throw 'rollback action exceeds Windows limit'}
   $system=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
   FixtureStage 'rollback_action'
   $rollbackAction=New-ScheduledTaskAction -Execute $system -Argument $rollbackArgs
   $newActions=@($newAction,$rollbackAction);$newKey=Key-Actions $newActions
   if (!(Check-Task 'Running' $oldKey $stable) -or (Inspect-Task) -ine $runner) {Save 'headless_task_changed';return}
   FixtureStage 'idle_stop'
   # LastRunTime supplements process/lock checks: a new scheduler invocation
   # after our idle stop must not be mistaken for the original invocation.
   $oldRunTime=(Get-ScheduledTaskInfo -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop).LastRunTime
   if (!(Check-Task 'Running' $oldKey $stable)) {Save 'headless_task_changed';return}
   Save 'headless_restart_requested'
   # Every production cycle is barred by cycleLock. Do not terminate any direct worker;
   # this stops only the verified idle task. A racing worker cannot acquire cycleLock.
   Stop-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
   FixtureStage 'wait_ready'
   $deadline=[DateTime]::UtcNow.AddSeconds(12)
   do {
     $current=Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
     if ($current.State -eq 'Ready') {break}
     Start-Sleep -Milliseconds 100
   } while ([DateTime]::UtcNow -lt $deadline)
   # If watchdog has already restarted old task, fail closed. No task action changed.
   if (!(Check-Task 'Ready' $oldKey $stable)) {Save 'headless_watchdog_race';return}
   FixtureStage 'runner_lock'
   $runnerPath=Join-Path $c.state 'runner.lock';Exact-LocalLeaf $runnerPath 1048576
   # Scheduler Ready can precede termination of the old PowerShell process and
   # release of its exclusive file handle. Keep the cycle barred throughout.
   # Only retry this bounded interval if the exact original action is still Ready,
   # no new invocation or runner is seen and no production worker is present.
   function Check-IdleHandoff {
     if (!(Check-Task 'Ready' $oldKey $stable) -or (Get-ScheduledTaskInfo -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop).LastRunTime -ne $oldRunTime) {return 'changed'}
     $ps=@(Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" -OperationTimeoutSec 5 -ErrorAction Stop|Where-Object {([string]$_.CommandLine).IndexOf($runner,[StringComparison]::OrdinalIgnoreCase) -ge 0})
     if (@($ps|Where-Object {[int]$_.ProcessId -ne $runnerPid -or $_.CreationDate -ne $runnerCreated}).Count -gt 0) {return 'changed'}
     $workers=Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe' OR Name='py.exe' OR Name='pyw.exe'" -OperationTimeoutSec 5 -ErrorAction Stop
     if (@($workers|Where-Object {$_.CommandLine -match '(?i)[\\/]flux[\\/]factory[\\/](factory|isolated_cycle)\.py(?:["\s]|$)'}).Count -gt 0) {return 'changed'}
     if ($ps.Count -gt 0) {return 'old_present'}
     # Query the exact PID too: a reused PID or unreadable command line must
     # not turn an ambiguous process into proof of its absence.
     if (Get-CimInstance Win32_Process -Filter "ProcessId=$runnerPid" -OperationTimeoutSec 5 -ErrorAction Stop) {return 'changed'}
     return 'clear'
   }
   $deadline=[DateTime]::UtcNow.AddSeconds(12)
   $lockReason='old_present'
   do {
     $handoff=Check-IdleHandoff
     if ($handoff -eq 'changed') {Save 'headless_watchdog_race';return}
     $lockReason=$handoff
     if ($handoff -eq 'clear') {
       try {$runnerLock=[IO.File]::Open($runnerPath,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)}catch [System.IO.IOException] {$lockReason='lock_busy'}
       if ($runnerLock) {break}
     }
     Start-Sleep -Milliseconds 250
   } while ([DateTime]::UtcNow -lt $deadline)
   if (!$runnerLock) {FixtureStage ('runner_lock_'+$lockReason);Save 'headless_watchdog_race';return}
   # Both locks held: old/new scheduler start can't enter loop or production.
   if ((Check-IdleHandoff) -ne 'clear') {Save 'headless_watchdog_race';return}
   FixtureStage 'locked_artifacts'
   if ((Hash-LocalLeaf $recovery 65536) -ine $recoverySha -or (Hash-LocalLeaf $backup 1048576) -ine $recoveryData.backup_sha -or (Hash-LocalLeaf $rollbackSource 65536) -ine $c.headless_rollback_hash -or (Hash-LocalLeaf $rec 16384) -ine $c.headless_sha -or (Hash-LocalLeaf $entry 65536) -ine $r.entry_sha -or (Hash-LocalLeaf $runner 65536) -ine $r.runner_sha -or (Hash-LocalLeaf $gui 33554432) -ine $r.gui_sha -or (Hash-LocalLeaf $c.exe 33554432) -ine $r.python_sha) {Save 'headless_target_changed';return}
   FixtureStage 'action_swap'
   if ((Check-IdleHandoff) -ne 'clear') {Save 'headless_watchdog_race';return}
   Set-ScheduledTask -TaskName $taskName -TaskPath $taskPath -Action $newActions -ErrorAction Stop | Out-Null
   $changed=$true
   FixtureStage 'action_readback'
   $after=Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
   if (@($after.Actions).Count -ne 2 -or (Key-Actions $after.Actions) -cne $newKey -or (Stable-TaskXml (Export-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop)) -cne $stable) {throw 'action readback failed'}
   Save 'headless_action_verified'
 } catch {
   if($c.fixture){
     $kind=$_.Exception.GetType().Name
     if($kind -notin @('IOException','UnauthorizedAccessException','ItemNotFoundException','RuntimeException','CimException','MethodInvocationException','ParameterBindingException','InvalidOperationException','ArgumentException','CmdletInvocationException')){$kind='OtherException'}
     Write-Host ('headless recovery fixture caught '+$kind)
   }
   if ($newActions -and $savedAction) {
     # Action call may apply before an exception; restore only OUR known action,
     # never overwrite a third-party task action, never restore during active cycle.
     try {
       $now=Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
       if ($runnerLock -and @($now.Actions).Count -eq 2 -and (Key-Actions $now.Actions) -ceq $newKey) {
         Set-ScheduledTask -TaskName $taskName -TaskPath $taskPath -Action $savedAction -ErrorAction Stop|Out-Null
         $back=Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
         if (@($back.Actions).Count -eq 1 -and (Key-Action $back.Actions[0]) -ceq (Key-Action $savedAction)) {$rolledBack=$true;Save 'headless_rolled_back';return}
       }
     } catch {}
   }
   Save 'headless_deferred'
 } finally {
   if ($runnerLock) {$runnerLock.Dispose()}
   if ($cycleLock) {$cycleLock.Dispose()}
   # Existing verified watchdog starts the same named task when Ready; do not disable it.
   # Attempt a direct start only after action verified; scheduler IgnoreNew remains unchanged.
   if ($changed) {try {if ((Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop).State -eq 'Ready') {Start-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop}}catch{}}
 }
 # Action readback alone is not proof of startup. Observe actual GUI + child,
 # then return promptly. If the task fails to start and becomes Ready, revert
 # only the exact attempted action under both locks; never stop a new cycle.
 if ($changed -and !$rolledBack) {
   FixtureStage 'observe_start'
   $deadline=[DateTime]::UtcNow.AddSeconds(25)
   $observed=$false
   do {
     try {
       $candidate=Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
       if (@($candidate.Actions).Count -eq 1 -and (Key-Action $candidate.Actions[0]) -ceq $oldKey -and (Stable-TaskXml (Export-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop)) -ceq $stable) {Save 'headless_rolled_back';return}
       if (@($candidate.Actions).Count -ne 2 -or (Key-Actions $candidate.Actions) -cne $newKey) {Save 'headless_task_changed';return}
       if ($candidate.State -eq 'Running') {
         $g=@(Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" -OperationTimeoutSec 3 -ErrorAction Stop|Where-Object {$_.ExecutablePath -ieq $gui -and ([string]$_.CommandLine).EndsWith((' '+$targetArgs),[StringComparison]::Ordinal)})
         if ($g.Count -eq 1) {
           $psExe=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
           $child=@(Get-CimInstance Win32_Process -Filter ('ParentProcessId='+[int]$g[0].ProcessId) -OperationTimeoutSec 3 -ErrorAction Stop|Where-Object {$_.ExecutablePath -ieq $psExe -and ([string]$_.CommandLine).IndexOf($runner,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and $_.CreationDate -ge $g[0].CreationDate})
           if ($child.Count -eq 1) {$observed=$true;break}
         }
       }
     } catch {}
     Start-Sleep -Milliseconds 400
   } while ([DateTime]::UtcNow -lt $deadline)
   if ($observed) {Save 'headless_start_observed';return}
   # Inline action #2 alone decides deterministic startup rollback; no ambiguous restart.
   Save 'headless_start_unconfirmed'
 }
}
