# Windows-only disposable task fixture. Never points to actual FLUX task/data.
# Run as current desktop user on a disposable Windows CI runner.
param([Parameter(Mandatory=$true)][string]$Pythonw)
$ErrorActionPreference='Stop'
if ($env:GITHUB_ACTIONS -ne 'true') {throw 'Disposable GitHub Actions runner required'}
$root=Join-Path ([IO.Path]::GetTempPath()) ('flux-headless-fixture-'+[Guid]::NewGuid().ToString('N'))
$taskName='FLUX-HEADLESS-FIXTURE-'+[Guid]::NewGuid().ToString('N')
$watchName=$taskName+'-WATCHDOG'
New-Item -ItemType Directory -Path $root | Out-Null
[IO.File]::WriteAllText((Join-Path $root 'fixture.marker'),'DISPOSABLE-FLUX-FIXTURE')
$runner=Join-Path $root 'fixture-runner.ps1'
@'
$ErrorActionPreference='Stop'
$root=$env:FLUX_HEADLESS_FIXTURE
if ((Get-Content -LiteralPath (Join-Path $root 'fixture.marker') -Raw) -ne 'DISPOSABLE-FLUX-FIXTURE') {exit 98}
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class HeadlessFixture { [DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow(); }
"@
if ([HeadlessFixture]::GetConsoleWindow() -ne [IntPtr]::Zero) {exit 99}
Start-Transcript -Path (Join-Path $root 'fixture-transcript.log') -Append | Out-Null
$lock=[IO.File]::Open((Join-Path $root 'runner.lock'),'OpenOrCreate','ReadWrite','None')
try {
 $secret=ConvertTo-SecureString ((Get-Content -LiteralPath (Join-Path $root 'fixture-credential.dpapi') -Raw).Trim())
 $value=[System.Net.NetworkCredential]::new('', $secret).Password
 if ($value -ne 'disposable-fixture-only') {exit 97}
 [IO.File]::WriteAllText((Join-Path $root 'running'),'locked')
 Write-Output 'flux-fixture-start'
 [Console]::Error.WriteLine('flux-fixture-stderr')
 $deadline=[DateTime]::UtcNow.AddSeconds(25)
 while (!(Test-Path -LiteralPath (Join-Path $root 'release'))) {
  if ([DateTime]::UtcNow -gt $deadline) {exit 96}
  Start-Sleep -Milliseconds 100
 }
 [IO.File]::WriteAllText((Join-Path $root 'completed'),'clean')
} finally {$lock.Dispose();Stop-Transcript | Out-Null}
exit 0
'@ | Set-Content -LiteralPath $runner -Encoding UTF8
(ConvertTo-SecureString 'disposable-fixture-only' -AsPlainText -Force | ConvertFrom-SecureString) | Set-Content -LiteralPath (Join-Path $root 'fixture-credential.dpapi')
$launcher=Join-Path $PSScriptRoot '_ci_headless_fixture_launcher.py'
$runnerHash=(Get-FileHash -LiteralPath $runner -Algorithm SHA256).Hash.ToLowerInvariant()
$launcherHash=(Get-FileHash -LiteralPath $launcher -Algorithm SHA256).Hash.ToLowerInvariant()
$pythonwFull=(Resolve-Path -LiteralPath $Pythonw).Path
if ([IO.Path]::GetFileName($pythonwFull) -ine 'pythonw.exe') {throw 'Expected real GUI Python executable'}
$oldAction=New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -NonInteractive -Command "exit 0"') -WorkingDirectory $root
$newArgs='-E -s -S -B "'+$launcher+'" "'+$root+'" '+$runnerHash
$newAction=New-ScheduledTaskAction -Execute $pythonwFull -Argument $newArgs -WorkingDirectory $root
$owner=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal=New-ScheduledTaskPrincipal -UserId $owner -LogonType Interactive
$settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 2)
function Assert-True([bool]$value,[string]$reason) {if (!$value) {throw $reason}}
function Wait-File([string]$name,[int]$seconds=20) {
 $deadline=[DateTime]::UtcNow.AddSeconds($seconds)
 while (!(Test-Path -LiteralPath (Join-Path $root $name))) {
  if ([DateTime]::UtcNow -gt $deadline) {throw "Fixture timeout: $name"}
  Start-Sleep -Milliseconds 100
 }
}
function Wait-TaskReady {
 $deadline=[DateTime]::UtcNow.AddSeconds(20)
 while ((Get-ScheduledTask -TaskName $taskName -TaskPath '\').State -ne 'Ready') {
  if ([DateTime]::UtcNow -gt $deadline) {throw 'Fixture not Ready'}
  Start-Sleep -Milliseconds 100
 }
}
function Owner-Sid([string]$name) {
 if ($name -match '^S-1-') {return $name}
 return ([System.Security.Principal.NTAccount]::new($name)).Translate([System.Security.Principal.SecurityIdentifier]).Value
}
function Assert-Action($expected) {
 $current=Get-ScheduledTask -TaskName $taskName -TaskPath '\'
 Assert-True (@($current.Actions).Count -eq 1) 'Action count'
 Assert-True ([string]$current.Actions[0].Execute -ieq [string]$expected.Execute) 'Action executable'
 Assert-True ([string]$current.Actions[0].Arguments -ceq [string]$expected.Arguments) 'Exact action arguments'
 Assert-True ([string]$current.Actions[0].WorkingDirectory -ieq $root) 'Working directory'
 Assert-True ((Owner-Sid ([string]$current.Principal.UserId)) -eq (Owner-Sid ([string]$principal.UserId))) 'Principal SID'
 Assert-True ([string]$current.Principal.LogonType -eq 'Interactive') 'Logon type'
 Assert-True ([string]$current.Settings.MultipleInstances -eq 'IgnoreNew') 'Singleton'
}
# Native interop with the ACTUAL factory entry point. Production lock never touched.
$pythonExe=Join-Path ([IO.Path]::GetDirectoryName($pythonwFull)) 'python.exe'
$cyclePath=Join-Path $root 'cycle.lock'
[IO.File]::WriteAllText($cyclePath,'fixture-lock-sentinel')
$hashBefore=(Get-FileHash -LiteralPath $cyclePath -Algorithm SHA256).Hash
$prevData=$env:FLUX_TITAN_DATA;$env:FLUX_TITAN_DATA=$root
$cycleHandle=[IO.File]::Open($cyclePath,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::ReadWrite)
try {
 $cycleHandle.Lock(0,1)
 # This must return before any cycle, production or report write.
 & $pythonExe -B (Join-Path $PSScriptRoot 'factory.py') --progressive
 Assert-True ($LASTEXITCODE -eq 75) 'Windows FileStream.Lock did not exclude real factory worker'
 Assert-True (!(Test-Path -LiteralPath (Join-Path $root 'integrated-cycle.json'))) 'Blocked worker wrote a cycle report'
} finally {$cycleHandle.Dispose();$env:FLUX_TITAN_DATA=$prevData}
Assert-True ((Get-FileHash -LiteralPath $cyclePath -Algorithm SHA256).Hash -eq $hashBefore) 'Persistent lock file changed'
# Reverse direction: Python's msvcrt lock must block .NET acquisition.
$holdCode=Join-Path $root 'hold-cycle.py'
@'
import os,sys,time
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from factory import acquire_cycle_lock
root=Path(sys.argv[2])
with acquire_cycle_lock(root):
    (root/'python-lock-held').write_text('held')
    end=time.monotonic()+15
    while not (root/'python-lock-release').exists() and time.monotonic()<end:
        time.sleep(.05)
'@ | Set-Content -LiteralPath $holdCode -Encoding UTF8
$holding=Start-Process -FilePath $pythonExe -ArgumentList ('-B "'+$holdCode+'" "'+$PSScriptRoot+'" "'+$root+'"') -PassThru -NoNewWindow
try {
 Wait-File 'python-lock-held'
 $cycleHandle=[IO.File]::Open($cyclePath,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::ReadWrite)
 try {$blocked=$false;try{$cycleHandle.Lock(0,1)}catch{$blocked=$true};Assert-True $blocked 'Python msvcrt did not exclude FileStream.Lock'} finally {$cycleHandle.Dispose()}
} finally {
 [IO.File]::WriteAllText((Join-Path $root 'python-lock-release'),'release')
 if (!$holding.WaitForExit(20000)) {throw 'Disposable lock fixture failed to exit'}
}
$cycleHandle=[IO.File]::Open($cyclePath,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::ReadWrite)
try {$cycleHandle.Lock(0,1)} finally {$cycleHandle.Dispose()}
Assert-True ((Get-FileHash -LiteralPath $cyclePath -Algorithm SHA256).Hash -eq $hashBefore) 'Persistent lock changed after interop'
Write-Output 'cross-runtime cycle lock verified, blocked real entry points return 75'

try {
 Register-ScheduledTask -TaskName $taskName -TaskPath '\' -Action $oldAction -Principal $principal -Settings $settings | Out-Null
 Assert-Action $oldAction
 $xml=Export-ScheduledTask -TaskName $taskName -TaskPath '\'
 Assert-True (![string]::IsNullOrWhiteSpace($xml)) 'Backup XML'
 # Controlled fixture Ready state: no production stop, no force, retain original identity.
 Wait-TaskReady
 Set-ScheduledTask -TaskName $taskName -TaskPath '\' -Action $newAction | Out-Null
 Assert-Action $newAction
 Assert-True ((Get-FileHash -LiteralPath $launcher -Algorithm SHA256).Hash -ieq $launcherHash) 'Launcher hash changed'
 # Register an isolated watchdog that may only start the fixture when Ready.
 $watchCommand='if ((Get-ScheduledTask -TaskName '''+$taskName+''' -TaskPath ''\'').State -eq ''Ready'') { Start-ScheduledTask -TaskName '''+$taskName+''' -TaskPath ''\'' }'
 $watchAction=New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -NonInteractive -Command "'+$watchCommand+'"')
 Register-ScheduledTask -TaskName $watchName -TaskPath '\' -Action $watchAction -Principal $principal -Settings $settings | Out-Null
 # Start using watchdog; then verify lock is held and IgnoreNew prevents duplicate invocation.
 Start-ScheduledTask -TaskName $watchName -TaskPath '\'
 Wait-File 'running'
 Assert-True ((Get-ScheduledTask -TaskName $taskName -TaskPath '\').State -eq 'Running') 'Fixture not running'
 $blocked=$false
 try {$h=[IO.File]::Open((Join-Path $root 'runner.lock'),'Open','ReadWrite','None');$h.Dispose()}catch{$blocked=$true}
 Assert-True $blocked 'Exclusive runner lock not held'
 Start-ScheduledTask -TaskName $taskName -TaskPath '\'
 [IO.File]::WriteAllText((Join-Path $root 'release'),'cooperative')
 Wait-File 'completed'
 Wait-TaskReady
 $info=Get-ScheduledTaskInfo -TaskName $taskName -TaskPath '\'
 Assert-True ($info.LastTaskResult -eq 0) 'Scheduled launcher return code'
 $log=(Get-Content -LiteralPath (Join-Path $root 'fixture-output.log') -Raw)
 Assert-True (($log -split 'flux-fixture-start').Count -eq 2) 'Duplicate fixture'
 Assert-True ($log.Contains('flux-fixture-stderr')) 'stderr not preserved'
 Assert-True ((Get-Item -LiteralPath (Join-Path $root 'fixture-transcript.log')).Length -gt 0) 'Transcript missing'
 # Test action rollback without task deletion/re-creation or changing principal.
 Set-ScheduledTask -TaskName $taskName -TaskPath '\' -Action $oldAction | Out-Null
 Assert-Action $oldAction
 Write-Output 'fixture complete: native scheduler, same owner, DPAPI, lock, headless output, watchdog, cooperative exit, action rollback'
} finally {
 # Release cooperative fixture if interrupted. Only unique fixture names are cleaned up.
 [IO.File]::WriteAllText((Join-Path $root 'release'),'cleanup')
 if (Get-ScheduledTask -TaskName $watchName -TaskPath '\' -ErrorAction SilentlyContinue) { Unregister-ScheduledTask -TaskName $watchName -TaskPath '\' -Confirm:$false }
 if (Get-ScheduledTask -TaskName $taskName -TaskPath '\' -ErrorAction SilentlyContinue) { Wait-TaskReady; Unregister-ScheduledTask -TaskName $taskName -TaskPath '\' -Confirm:$false }
 # Keep fixture logs in temporary directory for investigation. No real data or credentials touched.
}


# Expected negative native child exit codes must not poison successful CI step.
exit 0
