$ErrorActionPreference = 'Stop'
$exe = 'D:\FLUX-OLLAMA\ollama-windows-amd64\ollama.exe'
$data = 'D:\LEVIF-SITE-3.1-main\TITAN-DATA'
if (!(Test-Path $exe) -or !(Test-Path 'D:\RE-ECO_LOCAL_AI\models')) { throw 'Ollama runtime or models missing' }
$runner = Join-Path $data 'run-flux-ollama.ps1'
@'
$env:OLLAMA_HOST = '127.0.0.1:11435'
$env:OLLAMA_MODELS = 'D:\RE-ECO_LOCAL_AI\models'
$env:OLLAMA_NUM_PARALLEL = '1'
$env:OLLAMA_MAX_LOADED_MODELS = '1'
$env:OLLAMA_NOPRUNE = 'true'
$env:OLLAMA_NO_CLOUD = 'true'
$env:OLLAMA_KEEP_ALIVE = '0'
$env:TEMP = 'D:\LEVIF-SITE-3.1-main\TITAN-DATA\temp'
$env:TMP = $env:TEMP
Set-Location 'D:\FLUX-OLLAMA\ollama-windows-amd64'
& .\ollama.exe serve
exit $LASTEXITCODE
'@ | Set-Content -Encoding UTF8 $runner
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -ExecutionPolicy Bypass -File "' + $runner + '"')
$trigger = New-ScheduledTaskTrigger -AtLogOn -User ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name)
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName 'LEVIF FLUX OLLAMA' -Action $action -Trigger $trigger -Settings $settings -Force
Write-Host 'Registered for next Windows sign-in. Leave current server running; do not start a second instance.'
