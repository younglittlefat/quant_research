param([Parameter(ValueFromRemainingArguments=$true)][string[]]$CommandArgs)
$env:PYTHONPATH='D:/git/quant-research-fire-ten-20261002-03/src'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
$env:PYTHONDONTWRITEBYTECODE='1'
$taskLogDir='D:/git/quant-research-fire-ten-20261002-03/artifacts/research-sessions/research-f117755a74ee4c358bc95dad9ecd0cba/stdout'
New-Item -ItemType Directory -Force -Path $taskLogDir | Out-Null
$taskLogPath=Join-Path $taskLogDir ((Get-Date -Format 'yyyyMMdd-HHmmss-fff')+'-'+$CommandArgs[0]+'.txt')
& D:/git/quant-research/.venv/Scripts/python.exe -B -m quant_research.cli @CommandArgs 2>&1 | Tee-Object -FilePath $taskLogPath
exit $LASTEXITCODE
