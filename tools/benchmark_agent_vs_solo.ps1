# Explicit engineering experiment entry. No formal research or Central dispatch.
[CmdletBinding()]
param(
    [ValidateSet('prepare', 'begin', 'run', 'accept', 'summarize')][string]$Phase,
    [ValidatePattern('^\d{8}$')][string]$ExperimentDate = '20261021',
    [ValidateRange(1, 99)][int]$Attempt = 1,
    [ValidateSet('A1', 'B1', 'B2', 'A2', 'A3', 'B3')][string]$Arm,
    [switch]$SoloNoRunningSubagent,
    [switch]$ResumeCommonPreparation,
    [switch]$PrintCommand
)
$ErrorActionPreference = 'Stop'
if (-not $Phase) {
    Write-Output 'DEFAULT STOP: explicit engineering phase required; no files or runtime opened'
    return
}
$needsArm = $Phase -in @('begin', 'run', 'accept')
if ($needsArm -ne [bool]$Arm) { throw 'Arm is required only for begin, run, accept' }
if ($SoloNoRunningSubagent -and ($Phase -ne 'begin' -or $Arm -notlike 'A*')) {
    throw 'Solo attestation belongs only to begin A; caller must inspect live agents first'
}
if ($ResumeCommonPreparation -and $Phase -ne 'prepare') { throw 'Resume applies only to prepare' }
$workspace = Split-Path -Parent $PSScriptRoot
$taskRoot = Join-Path '\\fnos\backtesting_archive\quant_research\maintenance' (
    'agent-vs-solo-efficiency-{0}\attempt{1:d2}' -f $ExperimentDate, $Attempt
)
$python = 'D:/miniconda3/envs/backtesting/python.exe'
$arguments = @('-B', (Join-Path $PSScriptRoot 'benchmark_agent_vs_solo.py'), '--phase', $Phase, '--root', $taskRoot)
if ($Arm) { $arguments += @('--arm', $Arm) }
if ($SoloNoRunningSubagent) { $arguments += '--solo-no-running-subagent' }
if ($ResumeCommonPreparation) { $arguments += '--resume-common-preparation' }
$environment = @{
    PYTHONPATH = Join-Path $workspace 'src'; PYTHONDONTWRITEBYTECODE = '1'; PYTHONHASHSEED = '20261020'
    OMP_NUM_THREADS = '1'; OPENBLAS_NUM_THREADS = '1'; MKL_NUM_THREADS = '1'; NUMEXPR_NUM_THREADS = '1'
    TEMP = $taskRoot; TMP = $taskRoot
}
if ($PrintCommand) {
    @{python = $python; arguments = $arguments; environment = $environment; engineering_only = $true} |
        ConvertTo-Json -Depth 4
    return
}
$required = if ($Phase -eq 'prepare') { 'worktree-inventory-before-AB.json' } else { 'protocol.json' }
if (-not (Test-Path -LiteralPath (Join-Path $taskRoot $required) -PathType Leaf)) {
    throw "Missing NAS prerequisite: $required; no local fallback or automatic new attempt"
}
foreach ($name in $environment.Keys) { [Environment]::SetEnvironmentVariable($name, $environment[$name], 'Process') }
& $python @arguments
if ($LASTEXITCODE -ne 0) { throw "Engineering phase failed with exit $LASTEXITCODE; keep the original clock and failure" }
