param([Parameter(Mandatory)][string]$Release)
$ErrorActionPreference = 'Stop'
$base = Join-Path $env:LOCALAPPDATA 'QuantResearch/BacktestEngineering'
$pointer = Join-Path $base 'active-release.txt'
$new = (Resolve-Path -LiteralPath $Release).Path
$old = if (Test-Path -LiteralPath $pointer) { (Get-Content -LiteralPath $pointer -Raw).Trim() }
if ($new -eq $old) { throw 'This engineering release is already active' }
$python = 'D:/miniconda3/envs/backtesting/python.exe'
function Confirm-ServiceOnline([string]$Directory) {
    $settings = Get-Content -LiteralPath (Join-Path $Directory 'installation.json') -Raw | ConvertFrom-Json
    $url = "http://127.0.0.1:$($settings.port)/runs"
    $deadline = [DateTime]::UtcNow.AddSeconds(45)
    do {
        try {
            # An unauthenticated request must reach the new listener and be rejected.
            $response = Invoke-WebRequest -Uri $url -SkipHttpErrorCheck -TimeoutSec 2
            $hostTasks = @('serve','worker') | ForEach-Object {
                $task = Get-ScheduledTask -TaskName "QuantResearch-BacktestEngineering-$_"
                $task.State -eq 'Running' -and $task.Actions.Arguments.Contains($Directory)
            }
            if ($response.StatusCode -eq 401 -and $hostTasks -notcontains $false) { return }
        } catch { }
        Start-Sleep -Seconds 1
    } while ([DateTime]::UtcNow -lt $deadline)
    throw "Engineering service did not become available at $url"
}
& $python -s -B (Join-Path $new 'host.py') $new initialize
if ($LASTEXITCODE -ne 0) { throw 'Unable to verify/initialize new engineering release' }
$oldDefinitions = @{}
if ($old) {
    foreach($kind in @('serve','worker')) {
        $task = Get-ScheduledTask -TaskName "QuantResearch-BacktestEngineering-$kind"
        if (-not $task.Actions.Arguments.Contains($old)) { throw 'The registered task does not belong to the active engineering release' }
        $oldDefinitions[$kind] = Export-ScheduledTask -TaskName $task.TaskName
    }
    $apiName = 'QuantResearch-BacktestEngineering-serve'
    Stop-ScheduledTask -TaskName $apiName
    try {
        $env:PYTHONPATH = Join-Path $old 'src'
        @'
import json,sys,time
from pathlib import Path
from quant_research.adapters.central import CentralStore
settings=json.loads((Path(sys.argv[1])/"installation.json").read_bytes())
store=CentralStore(prefix=settings["store_prefix"],archive_root=settings["archive_root"])
while True:
    with store.connection() as conn, conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM {store.prefix}backtest_job WHERE environment=%s AND state IN ('queued','replaying','verifying','sealing')",
                    (settings["environment"],))
        if cur.fetchone()[0] == 0:
            break
    time.sleep(2)
'@ | & $python -s -B - $old
        if ($LASTEXITCODE -ne 0) { throw 'Unable to confirm old queue drained' }
    } catch {
        Start-ScheduledTask -TaskName $apiName
        throw
    }
    Stop-ScheduledTask -TaskName 'QuantResearch-BacktestEngineering-worker'
    foreach($kind in @('serve','worker')) {
        Unregister-ScheduledTask -TaskName "QuantResearch-BacktestEngineering-$kind" -Confirm:$false
    }
}
try {
    & (Join-Path $PSScriptRoot 'start.ps1') -Release $new -AtLogon
    Confirm-ServiceOnline $new
    $next = "$pointer.$PID.next"
    Set-Content -LiteralPath $next -Value $new -Encoding utf8
    [IO.File]::Move($next,$pointer,$true)
} catch {
    $failure = $_
    foreach ($kind in @('serve','worker')) {
        $name = "QuantResearch-BacktestEngineering-$kind"
        $task = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
        if ($task -and $task.Actions.Arguments.Contains($new)) {
            Stop-ScheduledTask -TaskName $name
            Unregister-ScheduledTask -TaskName $name -Confirm:$false
        }
        if ($oldDefinitions.ContainsKey($kind)) {
            Register-ScheduledTask -TaskName $name -Xml $oldDefinitions[$kind] | Out-Null
            Start-ScheduledTask -TaskName $name
        }
    }
    if ($old) { Confirm-ServiceOnline $old }
    throw $failure
}
