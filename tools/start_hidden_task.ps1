param(
    [Parameter(Mandatory=$true)][ValidatePattern('^QuantResearch-[A-Za-z0-9-]+$')][string]$TaskName,
    [Parameter(Mandatory=$true)][string]$Executable,
    [Parameter(Mandatory=$true)][string[]]$ArgumentList,
    [Parameter(Mandatory=$true)][string]$WorkingDirectory,
    [Parameter(Mandatory=$true)][string]$ControlRoot,
    [Parameter(Mandatory=$true)][string]$RunnerPath,
    [Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-f]{64}$')][string]$RunnerSha256,
    [Parameter(Mandatory=$true)][string]$Description,
    [string]$Pythonw = 'D:\miniconda3\envs\backtesting\pythonw.exe'
)
$ErrorActionPreference = 'Stop'

function Quote([string]$Value) {
    if ($Value.Contains('"') -or $Value.Contains("`n") -or $Value.Contains("`r")) { throw 'Invalid scheduled-task argument' }
    $withoutTrailing = $Value.TrimEnd([char]'\')
    $trailingCount = $Value.Length - $withoutTrailing.Length
    return '"' + $withoutTrailing + ('\' * (2 * $trailingCount)) + '"'
}

function Test-FullyQualifiedWindowsPath([string]$Path) {
    $root = [IO.Path]::GetPathRoot($Path)
    return ($root -match '^(?:[A-Z]:[\\/]|[\\/]{2}[^\\/]+[\\/][^\\/]+)')
}

foreach ($path in @($Executable, $Pythonw, $RunnerPath)) {
    if (-not (Test-FullyQualifiedWindowsPath $path) -or -not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Executable or runner not found: $path" }
}
foreach ($path in @($WorkingDirectory, $ControlRoot)) {
    if (-not (Test-FullyQualifiedWindowsPath $path) -or -not (Test-Path -LiteralPath $path -PathType Container)) { throw "Directory not found: $path" }
}
if ((Get-FileHash -LiteralPath $RunnerPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $RunnerSha256) { throw 'Frozen hidden-task runner changed' }
$stdout = Join-Path $ControlRoot 'scheduled-launcher.stdout.log'
$stderr = Join-Path $ControlRoot 'scheduled-launcher.stderr.log'
if ((Test-Path -LiteralPath $stdout) -or (Test-Path -LiteralPath $stderr)) { throw 'Refusing to reuse scheduled-launcher logs' }

$parts = @('-B', $RunnerPath, '--stdout', $stdout, '--stderr', $stderr, '--sha256', $RunnerSha256, '--', $Executable) + @($ArgumentList)
$arguments = ($parts | ForEach-Object { Quote $_ }) -join ' '
$action = New-ScheduledTaskAction -Execute $Pythonw -Argument $arguments -WorkingDirectory $WorkingDirectory
$principal = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $TaskName -Action $action -Principal $principal -Settings $settings -Description $Description | Out-Null
Start-ScheduledTask -TaskName $TaskName
[ordered]@{ task_name=$TaskName; runner_path=$RunnerPath; runner_sha256=$RunnerSha256; stdout=$stdout; stderr=$stderr }
