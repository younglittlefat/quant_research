param(
    [Parameter(Mandatory)][string]$Release,
    [string]$Python = 'D:\miniconda3\envs\backtesting\python.exe',
    [switch]$AtLogon
)
$ErrorActionPreference = 'Stop'
$releaseDir = (Resolve-Path -LiteralPath $Release).Path
$hostScript = Join-Path $releaseDir 'host.py'
$runner = Join-Path $releaseDir 'hidden_task_runner.py'
$hash = (Get-FileHash -LiteralPath $runner -Algorithm SHA256).Hash.ToLowerInvariant()
$hidden = Join-Path (Split-Path $Python) 'pythonw.exe'
$starter = Join-Path $PSScriptRoot '../../tools/start_hidden_task.ps1'
$actions = @('serve','worker')
$settings = Get-Content -Raw -Encoding utf8 -LiteralPath (Join-Path $releaseDir 'installation.json') | ConvertFrom-Json
$taskPrefix = 'QuantResearch-BacktestEngineering'
if ($settings.store_prefix -ne 'qr_bt_eng_') {
    if ($settings.store_prefix -notmatch '^qr_bt_eng_([a-z0-9_]+)_$') { throw 'Invalid engineering queue name' }
    $taskPrefix += '-' + $Matches[1].Replace('_', '-')
}
foreach ($action in $actions) {
    $name = "$taskPrefix-$action"
    if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
        throw "Task already registered. Drain the existing engineering service before upgrading: $name"
    }
}
foreach ($action in $actions) {
    $name = "$taskPrefix-$action"
    $logDirectory = Join-Path $releaseDir "$action-logs"
    if (Test-Path -LiteralPath $logDirectory -PathType Container) {
        # Reactivating an installed release keeps the previous launch evidence.
        $logDirectory = Join-Path $logDirectory ([Guid]::NewGuid().ToString('N'))
    }
    $control = New-Item -ItemType Directory -Path $logDirectory
    & $starter -TaskName $name -Executable $Python -Pythonw $hidden -WorkingDirectory $releaseDir -ControlRoot $control.FullName -RunnerPath $runner -RunnerSha256 $hash -Description "Quant Research engineering backtest $action" -ArgumentList @('-s','-B',$hostScript,$releaseDir,$action)
    if ($AtLogon) {
        $trigger = New-ScheduledTaskTrigger -AtLogOn -User ([Security.Principal.WindowsIdentity]::GetCurrent().Name)
        Set-ScheduledTask -TaskName $name -Trigger $trigger | Out-Null
    }
}
