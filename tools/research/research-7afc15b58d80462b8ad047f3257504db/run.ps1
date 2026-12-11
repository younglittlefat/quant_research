param([string]$Script,[Parameter(ValueFromRemainingArguments=$true)][string[]]$ScriptArgs)
$env:PYTHONPATH='D:/git/quant-research-fire-ten-20261002-06/src'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
$env:PYTHONDONTWRITEBYTECODE='1'
$taskLogDir='D:/git/quant-research-fire-ten-20261002-06/artifacts/research-sessions/research-7afc15b58d80462b8ad047f3257504db/stdout'
New-Item -ItemType Directory -Force -Path $taskLogDir | Out-Null
$taskLogPath=Join-Path $taskLogDir ((Get-Date -Format 'yyyyMMdd-HHmmss-fff')+'-'+[IO.Path]::GetFileNameWithoutExtension($Script)+'.txt')
& D:/git/quant-research/.venv/Scripts/python.exe -B $Script @ScriptArgs 2>&1 | Tee-Object -FilePath $taskLogPath
exit $LASTEXITCODE
