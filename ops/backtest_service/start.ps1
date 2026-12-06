param(
    [Parameter(Mandatory)][string]$Release,
    [string]$Python = 'D:\miniconda3\envs\backtesting\python.exe',
    [switch]$AtLogon
)
$ErrorActionPreference = 'Stop'
$releaseDir = (Resolve-Path -LiteralPath $Release).Path
$hidden = Join-Path (Split-Path $Python) 'pythonw.exe'
$starter = Join-Path $PSScriptRoot '../../tools/start_hidden_task.ps1'
$actions = @('serve','worker')
$settings = Get-Content -Raw -Encoding utf8 -LiteralPath (Join-Path $releaseDir 'installation.json') | ConvertFrom-Json
$rust = $null -ne $settings.rust_engineering_root_identity
if ($rust) {
    if ($settings.environment -cne 'engineering' -or $settings.store_prefix -cnotmatch '\Aqr_bt_eng_(?:[a-z0-9_]{1,32}_)?\z' -or
        ($settings.port -isnot [int] -and $settings.port -isnot [long]) -or $settings.port -lt 1 -or $settings.port -gt 65535) {
        throw 'Rust startup requires a registered engineering installation.'
    }
    $executable = Join-Path $releaseDir 'qr-backtest.exe'
    $configuration = Join-Path $releaseDir 'config.json'
    if (!(Test-Path -LiteralPath $configuration -PathType Leaf) -or
        (Get-FileHash -LiteralPath $executable -Algorithm SHA256).Hash.ToLowerInvariant() -cne $settings.build_sha256) {
        throw 'Rust installation configuration or executable build differs.'
    }
    $arguments = @{ serve = @('serve',$configuration,[string]$settings.port); worker = @('worker',$configuration,$releaseDir) }
    $runnerSource = Join-Path $PSScriptRoot '../../tools/hidden_task_runner.py'
} else {
    $executable = $Python
    $hostScript = Join-Path $releaseDir 'host.py'
    if (!(Test-Path -LiteralPath $hostScript -PathType Leaf)) { throw 'Installed Python service host is missing.' }
    $arguments = @{ serve = @('-s','-B',$hostScript,$releaseDir,'serve'); worker = @('-s','-B',$hostScript,$releaseDir,'worker') }
    $serviceBase = Split-Path -Parent (Split-Path -Parent $releaseDir)
    if (Test-Path -LiteralPath (Join-Path $serviceBase 'active-release-four-lane.txt')) {
        $retired = Join-Path $serviceBase 'retired-python-queues.json'
        if ((Test-Path -LiteralPath $retired) -and
            ((Get-Content -Raw -Encoding utf8 -LiteralPath $retired | ConvertFrom-Json) -contains $settings.store_prefix)) {
            throw 'This Python queue is retired. Use the daily Rust service for new research.'
        }
        $arguments.serve = @('-s','-B',(Join-Path $PSScriptRoot 'legacy_service.py'),$releaseDir,'serve')
    }
    $runner = Join-Path $releaseDir 'hidden_task_runner.py'
    $hash = (Get-FileHash -LiteralPath $runner -Algorithm SHA256).Hash.ToLowerInvariant()
}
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
    if ($rust) {
        $runner = Join-Path $control.FullName 'hidden_task_runner.py'
        Copy-Item -LiteralPath $runnerSource -Destination $runner
        $hash = (Get-FileHash -LiteralPath $runner -Algorithm SHA256).Hash.ToLowerInvariant()
    }
    & $starter -TaskName $name -Executable $executable -Pythonw $hidden -WorkingDirectory $releaseDir -ControlRoot $control.FullName -RunnerPath $runner -RunnerSha256 $hash -Description "Quant Research engineering backtest $action" -ArgumentList $arguments[$action]
    if ($AtLogon) {
        $trigger = New-ScheduledTaskTrigger -AtLogOn -User ([Security.Principal.WindowsIdentity]::GetCurrent().Name)
        Set-ScheduledTask -TaskName $name -Trigger $trigger | Out-Null
    }
}
