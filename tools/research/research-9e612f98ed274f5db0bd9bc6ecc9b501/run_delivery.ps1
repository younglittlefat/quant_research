param([Parameter(Mandatory=$true)][string]$Script,[string]$Label,[string[]]$ScriptArgs)
$ErrorActionPreference='Stop'
$taskRoot=Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
$env:PYTHONPATH=Join-Path $taskRoot 'src'
$env:PYTHONIOENCODING='utf-8'
$env:PYTHONDONTWRITEBYTECODE='1'
$taskLogs=Join-Path $taskRoot 'artifacts/research-sessions/research-9e612f98ed274f5db0bd9bc6ecc9b501-delivery-stdout'
New-Item -ItemType Directory -Path $taskLogs -Force | Out-Null
if(-not $Label){$Label=[IO.Path]::GetFileNameWithoutExtension($Script)}
$taskStamp=Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$taskStdout=Join-Path $taskLogs "$Label-$taskStamp.stdout.txt"
$taskStderr=Join-Path $taskLogs "$Label-$taskStamp.stderr.txt"
& 'D:/git/quant-research/.venv/Scripts/python.exe' -B (Join-Path $PSScriptRoot $Script) @ScriptArgs 1> $taskStdout 2> $taskStderr
$taskExit=$LASTEXITCODE
Get-Content -LiteralPath $taskStdout -Encoding utf8
Get-Content -LiteralPath $taskStderr -Encoding utf8
Write-Output "EXIT=$taskExit STDOUT=$taskStdout STDERR=$taskStderr"
if($taskExit -ne 0){exit $taskExit}
