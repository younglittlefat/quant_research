[CmdletBinding(SupportsShouldProcess)]
param()

$ErrorActionPreference = 'Stop'
$task = Get-ScheduledTask -TaskPath '\' -TaskName 'QuantResearch-Daily-trade'
if ($task.State -eq 'Running') {
    Write-Output 'The scheduled trade worker is already running.'
    return
}
if ($task.State -ne 'Ready') { throw "Trade task state: $($task.State)" }

$config = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'schedule.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$path = Join-Path $config.engine_root 'results/daily_signal_live_state/ths_auto_trade_status.json'
$report = Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
$day = [TimeZoneInfo]::ConvertTimeBySystemTimeZoneId([DateTimeOffset]::UtcNow, 'China Standard Time').ToString('yyyyMMdd')
if ($report.execute -ne $true -or $report.run_id -notmatch "^ths_auto_trade_${day}_[0-9]{6}_[0-9a-f]{8}$") {
    throw 'No live trading attempt for the current Shanghai trading date.'
}
if ($report.status -in @('success','no_remaining_orders')) { Write-Output 'Today is already complete.'; return }
if ($report.status -notin @('partial_failed','pending_fill','timed_out','failed','blocked','recovery_pending')) {
    throw "Unresolved worker state: $($report.status). Inspect the current receipt first."
}
if ($PSCmdlet.ShouldProcess($task.TaskName, "Reconcile today's broker records and resume $($report.run_id)")) {
    Start-ScheduledTask -InputObject $task
    Write-Output "Resume requested. Check the new broker receipt under $($config.engine_root)/results/evidence/ths_trader/auto_trade."
}
