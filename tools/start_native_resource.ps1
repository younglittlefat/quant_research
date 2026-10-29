param(
    [Parameter(Mandatory=$true)][string]$SamplerPath,
    [Parameter(Mandatory=$true)][string]$BatchPrefix,
    [Parameter(Mandatory=$true)][string]$OutputRoot
)
$ErrorActionPreference = 'Stop'
$workspace = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$nasRoot = '\\fnos\backtesting_archive\'
$sampler = [IO.Path]::GetFullPath($SamplerPath)
$prefix = [IO.Path]::GetFullPath($BatchPrefix)
$output = [IO.Path]::GetFullPath($OutputRoot)
foreach ($path in @($sampler, $prefix, $output)) {
    if (-not $path.StartsWith($nasRoot, [StringComparison]::OrdinalIgnoreCase)) { throw 'Resource inputs and output must be on the research NAS' }
}
if (-not (Test-Path -LiteralPath $sampler -PathType Leaf)) { throw 'Resource sampler not found' }
$samplerHash = (Get-FileHash -LiteralPath $sampler -Algorithm SHA256).Hash.ToLowerInvariant()
$control = $output + '-task-launch'
if ((Test-Path -LiteralPath $output) -or (Test-Path -LiteralPath $control)) { throw 'Use a new resource output directory' }
New-Item -ItemType Directory -Path $control | Out-Null
$runner = Join-Path $control 'hidden-task-runner.py'
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'hidden_task_runner.py') -Destination $runner
$runnerHash = (Get-FileHash -LiteralPath $runner -Algorithm SHA256).Hash.ToLowerInvariant()
$name = 'QuantResearch-Resource-' + [Guid]::NewGuid().ToString('N')
$exe = (Get-Process -Id $PID).Path
$arguments = @('-NoProfile', '-File', $sampler, '-BatchPrefix', $prefix, '-OutputRoot', $output)
& (Join-Path $PSScriptRoot 'start_hidden_task.ps1') -TaskName $name -Executable $exe -ArgumentList $arguments -WorkingDirectory $workspace -ControlRoot $control -RunnerPath $runner -RunnerSha256 $runnerHash -Description 'Read-only resource measurement; no process guard.' | Out-Null
[ordered]@{
    task_name=$name; sampler_sha256=$samplerHash; utc=[DateTimeOffset]::UtcNow.ToString('o')
    control_root=$control; runner_path=$runner; runner_sha256=$runnerHash
} | ConvertTo-Json -Depth 4
