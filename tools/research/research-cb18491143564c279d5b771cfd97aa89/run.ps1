param([string]$Script,[Parameter(ValueFromRemainingArguments=$true)][string[]]$ScriptArgs)
$env:PYTHONPATH='D:/git/quant-research-fire-ten-20261002-04/src'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
$env:PYTHONDONTWRITEBYTECODE='1'
$taskLogDir='D:/git/quant-research-fire-ten-20261002-04/artifacts/research-sessions/research-cb18491143564c279d5b771cfd97aa89/stdout'
New-Item -ItemType Directory -Force -Path $taskLogDir | Out-Null
$taskLogPath=Join-Path $taskLogDir ((Get-Date -Format 'yyyyMMdd-HHmmss-fff')+'-'+[IO.Path]::GetFileNameWithoutExtension($Script)+'.txt')
& D:/git/quant-research/.venv/Scripts/python.exe -B $Script @ScriptArgs 2>&1 | Tee-Object -FilePath $taskLogPath
exit $LASTEXITCODE
