# Invoked ONLY by the existing exact-idle PowerShell cutover helper after its checks.
# Retain shared cycle byte lock and runner exclusive lock across action change.
function Invoke-FluxHeadlessMigration($c,[string]$runner,[int]$runnerPid,$runnerCreated) {
 $cycleLock=$null;$runnerLock=$null;$savedAction=$null;$newAction=$null;$changed=$false;$rolledBack=$false
 $taskName='LEVIF FLUX TITAN';$taskPath='\'
 function Key-Action($a) {return @([string]$a.Execute,[string]$a.Arguments,[string]$a.WorkingDirectory) -join "`n"}
 function Stable-TaskXml($xml) {
   $doc=[xml]$xml
   return @($doc.Task.Principals.OuterXml,$doc.Task.Settings.OuterXml,$doc.Task.Triggers.OuterXml) -join "`n"
 }
 function Check-Task([string]$state,[string]$key,[string]$stable) {
   $task=Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
   if (@($task).Count -ne 1 -or @($task.Actions).Count -ne 1 -or $task.State -ne $state -or
       [string]$task.Settings.MultipleInstances -ne 'IgnoreNew' -or (Key-Action $task.Actions[0]) -cne $key) {return $null}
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
   if (!$c.headless -or !$c.memory -or !$c.cadence -or $runner -ine (Join-Path $c.state 'run-factory.ps1')) {Save 'headless_unverified';return}
   if ((Inspect-Task) -ine $runner) {Save 'headless_unverified';return}
   $old=Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
   $savedAction=$old.Actions[0];$oldKey=Key-Action $savedAction
   if ([string]$old.Principal.LogonType -ne 'Interactive' -or ![string]::IsNullOrWhiteSpace([string]$savedAction.WorkingDirectory)) {Save 'headless_unverified';return}
   $xml=Export-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
   if ([string]::IsNullOrWhiteSpace($xml)){throw 'backup unavailable'}
   $stable=Stable-TaskXml $xml
   if ([string]::IsNullOrWhiteSpace($stable)) {throw 'task settings unverifiable'}
   $rec=Join-Path $c.state 'flux-headless-receipt.json';$entry=Join-Path $c.state 'flux-headless-entry.py'
   if ((Hash-LocalLeaf $rec 16384) -ine $c.headless_sha){throw 'receipt changed'}
   $r=Get-Content -LiteralPath $rec -Raw | ConvertFrom-Json
   $gui=Join-Path ([IO.Path]::GetDirectoryName([string]$c.exe)) 'pythonw.exe'
   if ($r.schema -ne 1 -or $r.state -ine $c.state -or $r.gui -ine $gui -or $r.python -ine $c.exe -or
       $r.runner_sha -ine $c.fingerprint -or (Hash-LocalLeaf $runner 65536) -ine $r.runner_sha -or
       (Hash-LocalLeaf $entry 65536) -ine $r.entry_sha -or (Hash-LocalLeaf $gui 33554432) -ine $r.gui_sha -or
       (Hash-LocalLeaf $c.exe 33554432) -ine $r.python_sha) {throw 'target identity changed'}
   $targetArgs='-E -s -S -B "'+$entry+'" '+$c.headless_sha
   $params=@{Execute=$gui;Argument=$targetArgs}
   if (![string]::IsNullOrWhiteSpace([string]$savedAction.WorkingDirectory)) {$params.WorkingDirectory=[string]$savedAction.WorkingDirectory}
   $newAction=New-ScheduledTaskAction @params;$newKey=Key-Action $newAction
   # This is the SAME byte lock used by factory.acquire_cycle_lock via msvcrt.
   # Open existing persistent lock only, never truncate/unlink/create.
   $cyclePath=Join-Path $c.state 'cycle.lock';Exact-LocalLeaf $cyclePath 1048576
   $cycleLock=[IO.File]::Open($cyclePath,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::ReadWrite)
   try {$cycleLock.Lock(0,1)}catch{Save 'headless_cycle_busy';return}
   if (!(Check-Task 'Running' $oldKey $stable)) {Save 'headless_task_changed';return}
   # Recheck parent PID/creation date, fresh completed cycle and user pause UNDER lock.
   $p=Get-CimInstance Win32_Process -Filter "ProcessId=$runnerPid" -OperationTimeoutSec 5 -ErrorAction Stop
   if (!$p -or $p.CreationDate -ne $runnerCreated -or ([string]$p.CommandLine).IndexOf($runner,[StringComparison]::OrdinalIgnoreCase) -lt 0) {Save 'headless_task_changed';return}
   $finished=Get-Content -LiteralPath (Join-Path $c.state 'integrated-cycle.json') -Raw | ConvertFrom-Json
   $age=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()-[double]$finished.updated_at
   if ($finished.pid -ne $c.worker -or $finished.phase -ne 'cycle_finished' -or $finished.current_stage -or $finished.paused -or $finished.invalid_control -or $age -lt 0 -or $age -gt 90) {Save 'headless_not_idle';return}
   $controlFile=Join-Path $c.state 'factory-control.json'
   if (Test-Path -LiteralPath $controlFile -PathType Leaf) {
      $latestControl=Get-Content -LiteralPath $controlFile -Raw | ConvertFrom-Json
      if ($latestControl.paused -ne $false) {Save 'headless_not_idle';return}
   }
   $workers=Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe' OR Name='py.exe' OR Name='pyw.exe'" -OperationTimeoutSec 5 -ErrorAction Stop
   if (@($workers|Where-Object {$_.CommandLine -match '(?i)[\\/]flux[\\/]factory[\\/](factory|isolated_cycle)\.py(?:["\s]|$)'}).Count -gt 0) {Save 'headless_active_worker';return}
   $osInfo=Get-CimInstance Win32_OperatingSystem -Property FreePhysicalMemory -OperationTimeoutSec 5 -ErrorAction Stop
   if (!$osInfo -or $null -eq $osInfo.FreePhysicalMemory) {Save 'headless_deferred';return}
   if ([int64]$osInfo.FreePhysicalMemory*1024 -ge [int64]$c.memory_reserve) {Save 'headless_memory_recovered';return}
   $backup=Join-Path $c.state ('flux-headless-action-backup-'+[Guid]::NewGuid().ToString('N')+'.xml')
   # Persist backup before mutation. No credentials in interactive task XML.
   $backupStream=[IO.File]::Open($backup,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
   try {$raw=[Text.Encoding]::UTF8.GetBytes($xml);$backupStream.Write($raw,0,$raw.Length);$backupStream.Flush($true)} finally {$backupStream.Dispose()}
   if ([IO.File]::ReadAllText($backup,[Text.Encoding]::UTF8) -cne $xml) {throw 'backup readback failed'}
   if (!(Check-Task 'Running' $oldKey $stable) -or (Inspect-Task) -ine $runner) {Save 'headless_task_changed';return}
   Save 'headless_restart_requested'
   # Every production cycle is barred by cycleLock. Do not terminate any direct worker;
   # this stops only the verified idle task. A racing worker cannot acquire cycleLock.
   Stop-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
   $deadline=[DateTime]::UtcNow.AddSeconds(12)
   do {
     $current=Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
     if ($current.State -eq 'Ready') {break}
     Start-Sleep -Milliseconds 100
   } while ([DateTime]::UtcNow -lt $deadline)
   # If watchdog has already restarted old task, fail closed. No task action changed.
   if (!(Check-Task 'Ready' $oldKey $stable)) {Save 'headless_watchdog_race';return}
   $runnerPath=Join-Path $c.state 'runner.lock';Exact-LocalLeaf $runnerPath 1048576
   try {$runnerLock=[IO.File]::Open($runnerPath,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)}catch{Save 'headless_watchdog_race';return}
   # Both locks held: old/new scheduler start can't enter loop or production.
   if (!(Check-Task 'Ready' $oldKey $stable)) {Save 'headless_watchdog_race';return}
   if ((Hash-LocalLeaf $rec 16384) -ine $c.headless_sha -or (Hash-LocalLeaf $entry 65536) -ine $r.entry_sha -or (Hash-LocalLeaf $runner 65536) -ine $r.runner_sha -or (Hash-LocalLeaf $gui 33554432) -ine $r.gui_sha -or (Hash-LocalLeaf $c.exe 33554432) -ine $r.python_sha) {Save 'headless_target_changed';return}
   Set-ScheduledTask -TaskName $taskName -TaskPath $taskPath -Action $newAction -ErrorAction Stop | Out-Null
   $changed=$true
   $after=Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
   if (@($after.Actions).Count -ne 1 -or (Key-Action $after.Actions[0]) -cne $newKey -or (Stable-TaskXml (Export-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop)) -cne $stable) {throw 'action readback failed'}
   Save 'headless_action_verified'
 } catch {
   if ($newAction -and $savedAction) {
     # Action call may apply before an exception; restore only OUR known action,
     # never overwrite a third-party task action, never restore during active cycle.
     try {
       $now=Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
       if ($runnerLock -and @($now.Actions).Count -eq 1 -and (Key-Action $now.Actions[0]) -ceq (Key-Action $newAction)) {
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
   $deadline=[DateTime]::UtcNow.AddSeconds(25)
   $observed=$false
   do {
     try {
       $candidate=Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
       if (@($candidate.Actions).Count -ne 1 -or (Key-Action $candidate.Actions[0]) -cne $newKey) {Save 'headless_task_changed';return}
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
   # The helper itself can be lost with a task stop: old/new action files were
   # prepared beforehand, and existing watchdog stays enabled. No false proof.
   $lockA=$null;$lockB=$null
   try {
     if (!(Check-Task 'Ready' $newKey $stable)) {Save 'headless_start_unconfirmed';return}
     $lockA=[IO.File]::Open($cyclePath,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::ReadWrite);$lockA.Lock(0,1)
     $lockB=[IO.File]::Open($runnerPath,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
     if (!(Check-Task 'Ready' $newKey $stable)) {Save 'headless_start_unconfirmed';return}
     Set-ScheduledTask -TaskName $taskName -TaskPath $taskPath -Action $savedAction -ErrorAction Stop|Out-Null
     $back=Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
     if (@($back.Actions).Count -eq 1 -and (Key-Action $back.Actions[0]) -ceq $oldKey -and (Stable-TaskXml (Export-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop)) -ceq $stable) {Save 'headless_rolled_back'}else{Save 'headless_start_unconfirmed'}
   } catch {Save 'headless_start_unconfirmed'} finally {
     if ($lockB) {$lockB.Dispose()};if ($lockA) {$lockA.Dispose()}
   }
 }
}
