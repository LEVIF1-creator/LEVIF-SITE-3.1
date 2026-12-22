# Actual Task Scheduler integration on disposable Windows CI only.
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_OS -ne 'Windows' -or !$env:RUNNER_TEMP) {
    throw 'This integration test requires a disposable Windows GitHub runner'
}
$tag = 'LEVIF-FLUX-TEST-' + [Guid]::NewGuid().ToString('N')
$task = $tag + '-runner'
$watch = $tag + '-watchdog'
$data = Join-Path $env:RUNNER_TEMP $tag
$installer = Join-Path $PSScriptRoot 'install-isolated-runner.ps1'
$runner = Join-Path $data 'run-factory.ps1'
$marker = Join-Path $data 'executed.marker'
$registered = @()
function Assert([bool]$condition, [string]$message) {
    if (!$condition) { throw $message }
}
function Expect-Refusal([scriptblock]$action, [string]$message) {
    $rejected = $false
    try { & $action } catch { $rejected = $true }
    Assert $rejected $message
}
New-Item -ItemType Directory -Path $data | Out-Null
try {
    Set-Content -LiteralPath $runner -Value ('Set-Content -LiteralPath ''' + $marker + ''' -Value executed')
    $prior = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/d /c exit 0'
    $me = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    foreach ($name in @($task,$watch)) {
        Register-ScheduledTask -TaskName $name -TaskPath '\' -Action $prior -User $me -RunLevel Limited | Out-Null
        $registered += $name
    }
    $argsRollback = @{Rollback=$true; RollbackDataDirectory=$data; RollbackTaskName=$task; RollbackWatchName=$watch}
    $before = Get-ScheduledTask -TaskName $task -TaskPath '\'
    Assert ($before.State -eq 'Ready') 'Disposable task is not Ready'
    $beforeRun = (Get-ScheduledTaskInfo -TaskName $task -TaskPath '\').LastRunTime
    Expect-Refusal { & $installer @argsRollback } 'Enabled watchdog must block rollback'
    Assert ((Get-ScheduledTask -TaskName $task -TaskPath '\').Actions[0].Execute -eq 'cmd.exe') 'Refusal changed the task'
    Disable-ScheduledTask -TaskName $watch -TaskPath '\' | Out-Null
    $lock = [System.IO.File]::Open((Join-Path $data 'runner.lock'),'OpenOrCreate','ReadWrite','None')
    try {
        Expect-Refusal { & $installer @argsRollback } 'Held runner lock must block rollback'
    } finally { $lock.Dispose() }
    Assert ((Get-ScheduledTask -TaskName $task -TaskPath '\').Actions[0].Execute -eq 'cmd.exe') 'Locked refusal changed task'
    Rename-Item -LiteralPath $runner -NewName 'run-factory.saved.ps1'
    Expect-Refusal { & $installer @argsRollback } 'Missing original runner must block rollback'
    Rename-Item -LiteralPath (Join-Path $data 'run-factory.saved.ps1') -NewName 'run-factory.ps1'
    & $installer @argsRollback
    $after = Get-ScheduledTask -TaskName $task -TaskPath '\'
    Assert ($after.Actions.Count -eq 1) 'Unexpected action count'
    Assert ($after.Actions[0].Execute -eq 'powershell.exe') 'Original action executable not restored'
    $expectedArgument = '-NoProfile -ExecutionPolicy Bypass -File "' + $runner + '"'
    Assert ($after.Actions[0].Arguments -eq $expectedArgument) 'Original action path not restored'
    Assert ($after.State -eq 'Ready') 'Rollback must not start task'
    Assert ((Get-ScheduledTask -TaskName $watch -TaskPath '\').State -eq 'Disabled') 'Watchdog must stay disabled'
    Assert ((Get-ScheduledTaskInfo -TaskName $task -TaskPath '\').LastRunTime -eq $beforeRun) 'Task ran during rollback'
    Assert (!(Test-Path -LiteralPath $marker)) 'Original runner was executed unexpectedly'
    Write-Host 'PASS: rollback, enabled watchdog, exclusive lock, missing original, no task launch'
} finally {
    foreach ($name in $registered) { Unregister-ScheduledTask -TaskName $name -TaskPath '\' -Confirm:$false -ErrorAction SilentlyContinue }
    Remove-Item -LiteralPath $data -Recurse -Force -ErrorAction SilentlyContinue
}
