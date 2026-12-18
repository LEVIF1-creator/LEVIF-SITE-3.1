param(
 [Parameter(Mandatory=$true)][string]$Model,
 [Parameter(Mandatory=$true)][string]$SharedDirectory
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force -Path $SharedDirectory | Out-Null
python -m unittest discover -s . -v
if ($LASTEXITCODE -ne 0) { throw 'ECC tests failed' }
python continuous.py --staging (Join-Path $PSScriptRoot 'staging') --model $Model --db (Join-Path $PSScriptRoot 'queue.sqlite3') --shared-lock (Join-Path $SharedDirectory 'ollama.lock.sqlite3') --riko-priority-file (Join-Path $SharedDirectory 'riko.priority')
exit $LASTEXITCODE
