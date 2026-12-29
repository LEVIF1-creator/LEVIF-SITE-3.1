# Inline action #2 of the exact FLUX scheduled task. Rollback only; never runs a worker or stops a task.
$ErrorActionPreference='Stop'
$c=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('__RECOVERY_CONFIG__'))|ConvertFrom-Json
function DigestBytes([byte[]]$data) {
 $sha=[Security.Cryptography.SHA256]::Create();try{return [BitConverter]::ToString($sha.ComputeHash($data)).Replace('-','').ToLowerInvariant()}finally{$sha.Dispose()}
}
function LocalFileState([string]$path,[string]$expected,[int]$limit) {
 try {
  if (!(Test-Path -LiteralPath $path -PathType Leaf)) {
   # Distinguish an actual missing path from denied/ambiguous access.
   try {Get-Item -LiteralPath $path -ErrorAction Stop|Out-Null}catch [System.Management.Automation.ItemNotFoundException]{return 'missing'}catch{return 'unknown'}
   return 'changed'
  }
  $f=Get-Item -LiteralPath $path -ErrorAction Stop
  if($f.FullName -ine $path -or $f.Length -gt $limit -or ($f.Attributes -band [IO.FileAttributes]::ReparsePoint)){return 'changed'}
  $dir=$f.Directory;while($dir){if($dir.Attributes -band [IO.FileAttributes]::ReparsePoint){return 'changed'};$dir=$dir.Parent}
  $s=[IO.File]::Open($path,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
  try {$sha=[Security.Cryptography.SHA256]::Create();try{$actual=[BitConverter]::ToString($sha.ComputeHash($s)).Replace('-','').ToLowerInvariant()}finally{$sha.Dispose()}}finally{$s.Dispose()}
  if($actual -ceq $expected){return 'ok'}else{return 'changed'}
 }catch{return 'unknown'}
}
function StableSha($xml) {
 $doc=[xml]$xml
 return DigestBytes ([Text.Encoding]::UTF8.GetBytes((@($doc.Task.Principals.OuterXml,$doc.Task.Settings.OuterXml,$doc.Task.Triggers.OuterXml)-join "`n")))
}
function ActionMatches($a,$e) {
 return ([string]$a.Execute -ieq [string]$e.execute -and [string]$a.Arguments -ceq [string]$e.arguments -and [string]$a.WorkingDirectory -ceq [string]$e.work)
}
function SaveStatus([string]$value){
 # Fixed local state for encrypted health only; no paths or identifiers in report.
 try {$p=Join-Path $c.state 'headless-cutover.json';$tmp=$p+'.rollback.tmp';@{status=$value;updated_at=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()}|ConvertTo-Json -Compress|Set-Content -LiteralPath $tmp -Encoding UTF8;Move-Item -LiteralPath $tmp -Destination $p -Force}catch{}
}
$cycle=$null;$runnerLock=$null
try {
 $state=[string]$c.state
 if ($c.task -ne 'LEVIF FLUX TITAN') {
    if ($c.task -notmatch '^FLUX-HEADLESS-RECOVERY-FIXTURE-[a-f0-9]{32}$' -or [IO.Path]::GetFileName($state) -notmatch '^flux-headless-recovery-[a-f0-9]{32}$' -or ([IO.Path]::GetDirectoryName($state).TrimEnd('\') -ine [IO.Path]::GetTempPath().TrimEnd('\')) -or (Get-Content -LiteralPath (Join-Path $state 'fixture.marker') -Raw) -ne 'DISPOSABLE-FLUX-RECOVERY-FIXTURE') {exit 0}
 }
 $taskName=[string]$c.task;$taskPath='\'
 $recovery=Join-Path $state 'flux-headless-recovery.json'
 if ((LocalFileState $recovery $c.recovery_sha 65536) -ne 'ok'){exit 0}
 $r=Get-Content -LiteralPath $recovery -Raw -Encoding UTF8|ConvertFrom-Json
 if ($r.schema -ne 1 -or $r.state -ine $state -or $r.task -cne $taskName -or $r.owner_sid -cne [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value){exit 0}
 $runner=Join-Path $state 'run-factory.ps1';$receipt=Join-Path $state 'flux-headless-receipt.json';$entry=Join-Path $state 'flux-headless-entry.py'
 if ([IO.Path]::GetFileName([string]$r.old.execute) -ine 'powershell.exe' -or $r.old.arguments -ine ('-NoProfile -ExecutionPolicy Bypass -File "'+$runner+'"') -or ![string]::IsNullOrWhiteSpace([string]$r.old.work)){exit 0}
 if ($r.first.execute -ine $r.gui -or $r.first.arguments -cne ('-E -s -S -B "'+$entry+'" '+$r.receipt_sha) -or ![string]::IsNullOrWhiteSpace([string]$r.first.work)){exit 0}
 if ([IO.Path]::GetDirectoryName([string]$r.backup) -ine $state -or [IO.Path]::GetFileName([string]$r.backup) -notmatch '^flux-headless-action-backup-[a-f0-9]{32}\.xml$' -or (LocalFileState $r.backup $r.backup_sha 1048576) -ne 'ok'){exit 0}
 $backupXml=Get-Content -LiteralPath $r.backup -Raw -Encoding UTF8
 $backupDoc=[xml]$backupXml
 if (@($backupDoc.Task.Actions.Exec).Count -ne 1 -or [string]$backupDoc.Task.Actions.Exec.Command -ine $r.old.execute -or [string]$backupDoc.Task.Actions.Exec.Arguments -cne $r.old.arguments -or [string]$backupDoc.Task.Actions.Exec.WorkingDirectory -cne $r.old.work -or (StableSha $backupXml) -cne $r.stable_sha){exit 0}
 # The old runner and Python must still be exact and usable before rollback.
 if ((LocalFileState $runner $r.runner_sha 65536) -ne 'ok' -or (LocalFileState $r.python $r.python_sha 33554432) -ne 'ok'){exit 0}
 $self=Get-CimInstance Win32_Process -Filter "ProcessId=$PID" -OperationTimeoutSec 5 -ErrorAction Stop
 $system=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
 if (!$self -or $self.ExecutablePath -ine $system){exit 0}
 function CheckCurrent {
  $task=Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
  if (@($task).Count -ne 1 -or @($task.Actions).Count -ne 2 -or $task.State -ne 'Running' -or [string]$task.Settings.MultipleInstances -ne 'IgnoreNew' -or [string]$task.Principal.LogonType -ne 'Interactive'){return $null}
  $u=[string]$task.Principal.UserId;$sid=if($u -match '^S-1-'){$u}else{([System.Security.Principal.NTAccount]::new($u)).Translate([System.Security.Principal.SecurityIdentifier]).Value}
  $a=$task.Actions[1]
  if ($sid -cne $r.owner_sid -or !(ActionMatches $task.Actions[0] $r.first) -or [string]$a.Execute -ine $system -or ![string]::IsNullOrWhiteSpace([string]$a.WorkingDirectory) -or ([string]$a.Arguments) -notmatch '^-NoProfile -NonInteractive -EncodedCommand [A-Za-z0-9+/=]+$' -or !([string]$self.CommandLine).EndsWith((' '+[string]$a.Arguments),[StringComparison]::Ordinal) -or (StableSha (Export-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop)) -cne $r.stable_sha){return $null}
  return $task
 }
 function StartupFailed {
  # Deterministic bad/missing target dependency, not mere absence of a process.
  $states=@((LocalFileState $r.gui $r.gui_sha 33554432),(LocalFileState $entry $r.entry_sha 65536),(LocalFileState $receipt $r.receipt_sha 16384))
  if (@($states|Where-Object {$_ -in @('missing','changed')}).Count -gt 0){return $true}
  if (@($states|Where-Object {$_ -ne 'ok'}).Count -gt 0){return $false}
  # Explicit launcher failure to start PowerShell, fresh for current invocation.
  # Normal return, worker failure, operator pause, or ambiguous/missing marker do not roll back.
  try {
   $markerPath=Join-Path $state 'headless-start-status.json';$m=Get-Item -LiteralPath $markerPath -ErrorAction Stop
   if($m.Length -gt 4096 -or ($m.Attributes -band [IO.FileAttributes]::ReparsePoint)){return $false}
   $marker=Get-Content -LiteralPath $markerPath -Raw -Encoding UTF8|ConvertFrom-Json
   $last=(Get-ScheduledTaskInfo -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop).LastRunTime
   $started=([DateTimeOffset]$last).ToUnixTimeMilliseconds()/1000.0;$now=[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()/1000.0
   $selfStarted=([DateTimeOffset]$self.CreationDate).ToUnixTimeMilliseconds()/1000.0
   return ($marker.status -ceq 'start_failed' -and $marker.receipt_sha -ceq $r.receipt_sha -and [double]$marker.t -ge $started -and [double]$marker.t -le ($selfStarted+1) -and $now-[double]$marker.t -ge 0 -and $now-[double]$marker.t -le 120)
  }catch{return $false}
 }
 if (!(CheckCurrent) -or !(StartupFailed)){exit 0}
 # Same two persistent locks used by the production launch and cycle. No stop.
 $cyclePath=Join-Path $state 'cycle.lock';$runnerPath=Join-Path $state 'runner.lock'
 foreach($path in @($cyclePath,$runnerPath)){$f=Get-Item -LiteralPath $path -ErrorAction Stop;if($f.PSIsContainer -or ($f.Attributes -band [IO.FileAttributes]::ReparsePoint)){exit 0}}
 $cycle=[IO.File]::Open($cyclePath,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::ReadWrite);$cycle.Lock(0,1)
 $runnerLock=[IO.File]::Open($runnerPath,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
 if (!(CheckCurrent) -or !(StartupFailed) -or (LocalFileState $recovery $c.recovery_sha 65536) -ne 'ok' -or (LocalFileState $r.backup $r.backup_sha 1048576) -ne 'ok' -or (LocalFileState $runner $r.runner_sha 65536) -ne 'ok' -or (LocalFileState $r.python $r.python_sha 33554432) -ne 'ok'){exit 0}
 $old=New-ScheduledTaskAction -Execute $r.old.execute -Argument $r.old.arguments
 Set-ScheduledTask -TaskName $taskName -TaskPath $taskPath -Action $old -ErrorAction Stop|Out-Null
 $after=Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop
 if (@($after.Actions).Count -eq 1 -and (ActionMatches $after.Actions[0] $r.old) -and (StableSha (Export-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction Stop)) -ceq $r.stable_sha) {SaveStatus 'headless_rolled_back'}
 else {SaveStatus 'headless_start_unconfirmed'}
 # No Start here. Existing watchdog starts exact old action after this task exits Ready.
} catch {SaveStatus 'headless_start_unconfirmed'} finally {
 if($runnerLock){$runnerLock.Dispose()};if($cycle){$cycle.Dispose()}
}
exit 0
