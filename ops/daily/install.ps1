param([switch]$Probe, [switch]$Stage)
$ErrorActionPreference = 'Stop'
$config = Get-Content -Raw -LiteralPath "$PSScriptRoot/schedule.json" | ConvertFrom-Json
$root = (Resolve-Path "$PSScriptRoot/../..").Path
$runner = (Resolve-Path "$root/tools/hidden_task_runner.py").Path
$hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $runner).Hash.ToLowerInvariant()
$python = (Resolve-Path $config.python).Path
$pythonw = (Resolve-Path (Join-Path (Split-Path $python) pythonw.exe)).Path
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$logDir = (New-Item -ItemType Directory -Force -Path "$root/artifacts/daily-ops/logs").FullName
if ([TimeZoneInfo]::Local.Id -ne 'China Standard Time') { throw 'Expected Asia/Shanghai host time' }
if (!$Probe -and !$Stage) {
    foreach ($legacy in 'BacktestingDailyOpsWakeWindows','BacktestingDailySignalBackendStart0850','BacktestingThsAutoTradeDailySignals0935') {
        if ((Get-ScheduledTask -TaskPath '\' -TaskName $legacy -ErrorAction SilentlyContinue).Settings.Enabled) {
            throw "Use -Stage during migration; previous task is still active: $legacy"
        }
    }
}
foreach ($job in $config.jobs.psobject.Properties) {
    $key = $job.Name
    $name = "QuantResearch-Daily-$key"
    $mode = '--apply'
    if ($Probe) { $name += '-Probe'; $mode = '--dry-run' }
    $current = Get-ScheduledTask -TaskPath '\' -TaskName $name -ErrorAction SilentlyContinue
    if ($current -and $current.State -eq 'Running') { throw "$name is running" }
    $taskLogDir = $logDir
    $dateLogs = ''
    if ($key -eq 'trade' -and !$Probe) {
        $taskLogDir = "$($config.engine_root)/results/evidence/ths_trader/auto_trade_workers/launcher"
        $dateLogs = ' --date-log-dir'
    }
    $argsLine = "-B `"$runner`" --stdout `"$taskLogDir/$name.out.log`" --stderr `"$taskLogDir/$name.err.log`" --sha256 $hash$dateLogs -- `"$python`" -B `"$PSScriptRoot/run.py`" $key $mode"
    $action = New-ScheduledTaskAction -Execute $pythonw -Argument $argsLine -WorkingDirectory $root
    $level = if ($key -eq 'wake') { 'Limited' } else { 'Highest' }
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel $level
    $settingsArgs = @{
        MultipleInstances = 'IgnoreNew'
        ExecutionTimeLimit = [TimeSpan]::FromMinutes($job.Value.limit_minutes)
        WakeToRun = $true
        StartWhenAvailable = $key -in @('trade','backend','wake')
        Disable = $Stage.IsPresent
    }
    if ($key -in @('pcf','refresh','signals','after-close')) {
        $settingsArgs.AllowStartIfOnBatteries = $true
        $settingsArgs.DontStopIfGoingOnBatteries = $true
    }
    $options = @{
        TaskName = $name; TaskPath = '\'; Action = $action; Principal = $principal
        Settings = (New-ScheduledTaskSettingsSet @settingsArgs)
        Description = "quant-research daily operations ($key, $mode)"
    }
    if (!$Probe) {
        $options.Trigger = @(foreach ($hhmm in $job.Value.times) {
            $at = [DateTime]::Today.Add([TimeSpan]::Parse($hhmm))
            New-ScheduledTaskTrigger -Weekly -WeeksInterval 1 -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At $at
        })
    }
    Register-ScheduledTask @options -Force | Out-Null
    Write-Output $name
}
