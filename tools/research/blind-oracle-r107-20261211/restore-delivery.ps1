param(
    [Parameter(Mandatory = $true)]
    [string]$Destination,

    [string]$RepositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path,

    [string]$Python = 'D:\miniconda3\envs\backtesting\python.exe'
)

$ErrorActionPreference = 'Stop'
$bundleSha256 = '05fa67f42f4a120b295cb84daba3ebaf1b7b77d8f58eedd5e0f68bbc4e23c380'
$env:PYTHONPATH = "$RepositoryRoot;$RepositoryRoot\src"

$restoreCode = @'
import json
import sys
from pathlib import Path
from quant_research_backtest_service.daily import daily_release
from ops.backtest_service.admit_research_orders import store_for

destination = Path(sys.argv[2])
settings = json.loads((daily_release() / 'installation.json').read_bytes())
store = store_for(settings)
result = store.restore_tree(sys.argv[1], destination)
print(json.dumps(result, ensure_ascii=False, indent=2))
'@

& $Python -B -c $restoreCode $bundleSha256 $Destination
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
