param([string]$Script,[Parameter(ValueFromRemainingArguments=$true)][string[]]$ScriptArgs)
$env:PYTHONPATH='D:/git/quant-research-fire-ten-20261002-08/src'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
$env:PYTHONDONTWRITEBYTECODE='1'
$taskDeliveryDir='D:/git/quant-research-fire-ten-20261002-08/artifacts/research-sessions/research-31231ff314a84afaa4bb40fb610b9a4b-delivery-stdout'
New-Item -ItemType Directory -Force -Path $taskDeliveryDir | Out-Null
$taskDeliveryPath=Join-Path $taskDeliveryDir ((Get-Date -Format 'yyyyMMdd-HHmmss-fff')+'-'+[IO.Path]::GetFileNameWithoutExtension($Script)+'.txt')
& D:/git/quant-research/.venv/Scripts/python.exe -B $Script @ScriptArgs 2>&1 | Tee-Object -FilePath $taskDeliveryPath
exit $LASTEXITCODE
