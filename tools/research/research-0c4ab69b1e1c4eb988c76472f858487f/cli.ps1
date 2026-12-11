param([Parameter(ValueFromRemainingArguments=$true)][string[]]$CommandArgs)
$env:PYTHONPATH='D:/git/quant-research-fire-ten-20261002-02/src'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
$env:PYTHONDONTWRITEBYTECODE='1'
$taskLogDir='D:/git/quant-research-fire-ten-20261002-02/artifacts/research-sessions/research-0c4ab69b1e1c4eb988c76472f858487f/stdout'
New-Item -ItemType Directory -Force -Path $taskLogDir | Out-Null
$taskLogPath=Join-Path $taskLogDir ((Get-Date -Format 'yyyyMMdd-HHmmss-fff')+'-'+$CommandArgs[0]+'.txt')
& D:/git/quant-research/.venv/Scripts/python.exe -B -m quant_research.cli @CommandArgs 2>&1 | Tee-Object -FilePath $taskLogPath
exit $LASTEXITCODE
