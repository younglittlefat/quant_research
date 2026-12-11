param([string]$Script,[Parameter(ValueFromRemainingArguments=$true)][string[]]$ScriptArgs)
$env:PYTHONPATH='D:/git/quant-research-fire-ten-20261002-07/src'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
$env:PYTHONDONTWRITEBYTECODE='1'
$taskLogDir='D:/git/quant-research-fire-ten-20261002-07/artifacts/research-sessions/research-4f336a16ee924bf885421c11ba8b3b7d/stdout'
New-Item -ItemType Directory -Force -Path $taskLogDir | Out-Null
$taskLogPath=Join-Path $taskLogDir ((Get-Date -Format 'yyyyMMdd-HHmmss-fff')+'-'+[IO.Path]::GetFileNameWithoutExtension($Script)+'.txt')
& D:/git/quant-research/.venv/Scripts/python.exe -B $Script @ScriptArgs 2>&1 | Tee-Object -FilePath $taskLogPath
exit $LASTEXITCODE
