param([Parameter(Mandatory=$true)][string]$Script,[string]$ArgsLine='')
$env:PYTHONPATH='D:/git/quant-research-fire-ten-20261002-09/src'
$env:PYTHONIOENCODING='utf-8'
$env:PYTHONDONTWRITEBYTECODE='1'
$runRoot='D:/git/quant-research-fire-ten-20261002-09/artifacts/research-sessions/research-8f71cf0e948e4323b0b41952c98a1ba6'
$stamp=Get-Date -Format 'yyyyMMdd-HHmmss-ffff'
$logRoot=Join-Path $runRoot 'command-logs'
New-Item -ItemType Directory -Force -Path $logRoot | Out-Null
$outPath=Join-Path $logRoot ($stamp+'-'+[IO.Path]::GetFileNameWithoutExtension($Script)+'.stdout.txt')
$errPath=Join-Path $logRoot ($stamp+'-'+[IO.Path]::GetFileNameWithoutExtension($Script)+'.stderr.txt')
$argList=@('-B',$Script)
if($ArgsLine){$argList+=$ArgsLine.Split(' ',[StringSplitOptions]::RemoveEmptyEntries)}
& D:/git/quant-research/.venv/Scripts/python.exe @argList 1> $outPath 2> $errPath
$code=$LASTEXITCODE
Get-Content -Raw -Encoding UTF8 $outPath
Get-Content -Raw -Encoding UTF8 $errPath
Write-Output ('exit_code='+$code+' stdout='+$outPath+' stderr='+$errPath)
exit $code
