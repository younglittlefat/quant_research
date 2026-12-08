param([Parameter(Mandatory)][string]$Release)
$ErrorActionPreference = 'Stop'
$base = Join-Path $env:LOCALAPPDATA 'QuantResearch/BacktestEngineering'
$pointer = Join-Path $base 'active-release.txt'
$new = (Resolve-Path -LiteralPath $Release).Path
$configuration = Get-Content -LiteralPath (Join-Path $new 'installation.json') -Raw | ConvertFrom-Json
$taskPrefix = 'QuantResearch-BacktestEngineering'
if ($configuration.store_prefix -ne 'qr_bt_eng_') {
    if ($configuration.store_prefix -notmatch '^qr_bt_eng_([a-z0-9_]+)_$') { throw 'Invalid engineering queue name' }
    $instance = $Matches[1].Replace('_', '-')
    $taskPrefix += "-$instance"
    $pointer = Join-Path $base "active-release-$instance.txt"
}
$dailyPointer = Join-Path $base 'active-release-four-lane.txt'
if ($configuration.store_prefix -eq 'qr_bt_eng_rust_four_lane_' -and (Test-Path -LiteralPath $dailyPointer)) {
    $pointer = $dailyPointer
}
$old = if (Test-Path -LiteralPath $pointer) { (Get-Content -LiteralPath $pointer -Raw).Trim() }
if (!$old -and $configuration.store_prefix -ne 'qr_bt_eng_') {
    $running = Get-ScheduledTask -TaskName "$taskPrefix-serve" -ErrorAction SilentlyContinue
    if ($running) { $old = (Resolve-Path -LiteralPath $running.Actions.WorkingDirectory).Path }
}
if ($old) {
    # Persisted CLI paths may use forward slashes; task actions use native paths.
    $old = (Resolve-Path -LiteralPath $old).Path
    $previous = Get-Content -LiteralPath (Join-Path $old 'installation.json') -Raw | ConvertFrom-Json
    if ($previous.store_prefix -ne $configuration.store_prefix) {
        throw 'The old and new releases must serve the same queue'
    }
}
if ($new -eq $old) { throw 'This engineering release is already active' }
$python = 'D:/miniconda3/envs/backtesting/python.exe'
function Confirm-ServiceOnline([string]$Directory) {
    $settings = Get-Content -LiteralPath (Join-Path $Directory 'installation.json') -Raw | ConvertFrom-Json
    $url = "http://127.0.0.1:$($settings.port)/runs"
    $deadline = [DateTime]::UtcNow.AddSeconds(45)
    do {
        try {
            # An unauthenticated request must reach the new listener and be rejected.
            try {
                $response = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 2
            } catch [System.Net.WebException] {
                $response = $_.Exception.Response
            } catch {
                if ($null -eq $_.Exception.Response) { throw }
                $response = $_.Exception.Response
            }
            $hostTasks = @('serve','worker') | ForEach-Object {
                $task = Get-ScheduledTask -TaskName "$taskPrefix-$_"
                $task.State -eq 'Running' -and $task.Actions.Arguments.Contains($Directory)
            }
            if ([int]$response.StatusCode -eq 401 -and $hostTasks -notcontains $false) { return }
        } catch { }
        Start-Sleep -Seconds 1
    } while ([DateTime]::UtcNow -lt $deadline)
    throw "Engineering service did not become available at $url"
}
if ($configuration.rust_engineering_root_identity) {
    & (Join-Path $PSScriptRoot '../verify_gate.ps1') -Full
    if ($LASTEXITCODE -ne 0) { throw 'Rust release verification failed' }
    & (Join-Path $new 'qr-backtest.exe') initialize (Join-Path $new 'config.json')
} else {
    & $python -s -B (Join-Path $new 'host.py') $new initialize
}
if ($LASTEXITCODE -ne 0) { throw 'Unable to verify/initialize new engineering release' }
$oldDefinitions = @{}
if ($old) {
    foreach($kind in @('serve','worker')) {
        $task = Get-ScheduledTask -TaskName "$taskPrefix-$kind"
        if (-not $task.Actions.Arguments.Contains($old)) { throw 'The registered task does not belong to the active engineering release' }
        $oldDefinitions[$kind] = Export-ScheduledTask -TaskName $task.TaskName
    }
    $apiName = "$taskPrefix-serve"
    Stop-ScheduledTask -TaskName $apiName
    try {
        $env:PYTHONPATH = (Resolve-Path (Join-Path $PSScriptRoot '../../src')).Path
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
    Stop-ScheduledTask -TaskName "$taskPrefix-worker"
    foreach($kind in @('serve','worker')) {
        Unregister-ScheduledTask -TaskName "$taskPrefix-$kind" -Confirm:$false
    }
}
try {
    & (Join-Path $PSScriptRoot 'start.ps1') -Release $new -AtLogon
    Confirm-ServiceOnline $new
    $next = "$pointer.$PID.next"
    Set-Content -LiteralPath $next -Value $new -Encoding utf8
    if (Test-Path -LiteralPath $pointer) {
        [IO.File]::Replace($next,$pointer,"$next.bak")
        Remove-Item -LiteralPath "$next.bak" -ErrorAction SilentlyContinue
    } else {
        [IO.File]::Move($next,$pointer)
    }
} catch {
    $failure = $_
    foreach ($kind in @('serve','worker')) {
        $name = "$taskPrefix-$kind"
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
