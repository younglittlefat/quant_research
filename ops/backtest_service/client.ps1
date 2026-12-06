param([Parameter(ValueFromRemainingArguments=$true)][string[]]$Arguments)
$entryTime = [DateTimeOffset]::UtcNow
$processArgs = [Environment]::GetCommandLineArgs()
$fileIndex = [Array]::FindIndex($processArgs, [Predicate[string]]{param($arg) $arg -ieq '-File'})
if ($fileIndex -ge 0 -and $fileIndex + 1 -lt $processArgs.Length -and
    [IO.Path]::GetFullPath($processArgs[$fileIndex + 1]) -eq $PSCommandPath) {
    $entryTime = [DateTimeOffset]([Diagnostics.Process]::GetCurrentProcess().StartTime.ToUniversalTime())
}
$clockStart = $entryTime.ToString('yyyy-MM-ddTHH:mm:ss.ffffffzzz')
$ErrorActionPreference = 'Stop'
$serviceRoot = Join-Path $env:LOCALAPPDATA 'QuantResearch/BacktestEngineering'
if ($env:QR_BACKTEST_INSTANCE -and $env:QR_BACKTEST_RELEASE_NAME) {
    throw 'Select one service instance or one pinned release.'
}
if ($env:QR_BACKTEST_RELEASE_NAME) {
    if ($env:QR_BACKTEST_RELEASE_NAME -notmatch '^[A-Za-z0-9][A-Za-z0-9_-]*$') {
        throw 'QR_BACKTEST_RELEASE_NAME requires an installed release name.'
    }
    $release = Join-Path $serviceRoot "releases/$env:QR_BACKTEST_RELEASE_NAME"
} elseif ($env:QR_BACKTEST_INSTANCE) {
    if ($env:QR_BACKTEST_INSTANCE -notmatch '^[a-z0-9][a-z0-9-]*$') {
        throw 'QR_BACKTEST_INSTANCE requires a named engineering service.'
    }
    $pointer = Join-Path $serviceRoot "active-release-$env:QR_BACKTEST_INSTANCE.txt"
    $release = (Get-Content -Raw -Encoding utf8 -LiteralPath $pointer).Trim()
} else {
    $env:PYTHONPATH = (Resolve-Path (Join-Path $PSScriptRoot '../../src')).Path
    if ($Arguments[0] -in @('status','result','verify')) {
        & D:/miniconda3/envs/backtesting/python.exe -s -B (Join-Path $PSScriptRoot 'routing.py') --clock-start $clockStart $serviceRoot @Arguments
        exit $LASTEXITCODE
    }
    if ($Arguments[0] -eq 'plans') {
        & D:/miniconda3/envs/backtesting/python.exe -s -B (Join-Path $PSScriptRoot 'routing.py') $serviceRoot list-default @($Arguments | Select-Object -Skip 1)
        exit $LASTEXITCODE
    }
    $release = & D:/miniconda3/envs/backtesting/python.exe -s -B (Join-Path $PSScriptRoot 'routing.py') $serviceRoot @Arguments
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
$settings = Get-Content -Raw -Encoding utf8 -LiteralPath (Join-Path $release 'installation.json') | ConvertFrom-Json
if ($Arguments[0] -in @('submit','submit-orders','prepare-orders') -and $env:QR_BACKTEST_EXPECT_SUBMIT_BUILD -and
    $settings.build_sha256 -cne $env:QR_BACKTEST_EXPECT_SUBMIT_BUILD) {
    throw 'Active engineering build differs from the pinned submission release.'
}
$env:QR_BACKTEST_URL = "http://127.0.0.1:$($settings.port)"
if ($null -ne $settings.client_token_file) {
    if ($settings.client_token_file -isnot [string] -or
        $settings.client_token_file -notmatch '\A(?:[A-Z]:[\\/]|\\\\[^\\/]+[\\/][^\\/]+[\\/])') {
        throw 'installation.json client_token_file requires an absolute Windows path.'
    }
    $env:QR_BACKTEST_TOKEN_FILE = $settings.client_token_file
} else {
    $privateDirectory = Split-Path -Parent $settings.key_file
    $env:QR_BACKTEST_TOKEN_FILE = Join-Path $privateDirectory 'client.token'
}
$clientSource = Join-Path $release 'src'
if ($null -ne $settings.client_release) {
    if ($settings.client_release -isnot [string] -or $settings.client_release -cnotmatch '\A[A-Za-z0-9][A-Za-z0-9_-]*\z') {
        throw 'installation.json client_release requires an installed release name.'
    }
    $clientRelease = Join-Path (Split-Path -Parent $release) $settings.client_release
    $clientSource = Join-Path $clientRelease 'src'
    foreach ($path in @($clientRelease, $clientSource)) {
        $directory = Get-Item -LiteralPath $path -ErrorAction SilentlyContinue
        if (!$directory.PSIsContainer -or ($directory.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'The configured client release requires a local installed source directory.'
        }
    }
    if (!(Test-Path -LiteralPath (Join-Path $clientSource 'quant_research/cli.py') -PathType Leaf) -or
        !(Test-Path -LiteralPath (Join-Path $clientSource 'quant_research_backtest_service/protocol.py') -PathType Leaf)) {
        throw 'The configured client release is missing the installed Python client source.'
    }
}
$env:PYTHONPATH = $clientSource
$clockArgs = @()
if ($Arguments[0] -in @('prepare-orders','submit-orders','submit') -and (Test-Path -LiteralPath (Join-Path $release 'qr-backtest.exe'))) {
    $env:PYTHONPATH = (Resolve-Path (Join-Path $PSScriptRoot '../../src')).Path
    $clockArgs = @('--clock-release', $release, '--clock-start', $clockStart)
}
$env:PYTHONUTF8 = '1'
$python = 'D:/miniconda3/envs/backtesting/python.exe'
$retiredList = Join-Path $serviceRoot 'retired-python-queues.json'
$archived = (Test-Path -LiteralPath $retiredList) -and
    ((Get-Content -Raw -Encoding utf8 -LiteralPath $retiredList | ConvertFrom-Json) -contains $settings.store_prefix)
if ($archived -and $Arguments[0] -in @('submit','prepare-orders','submit-orders','prepare-dividend')) {
    throw 'This Python queue is retired. Submit new research via the default Rust order service.'
}
if ($Arguments.Count -ge 1 -and $Arguments[0] -eq 'plans') {
    $filters = @($Arguments | Select-Object -Skip 1)
    $native = Join-Path $release 'qr-backtest.exe'
    if (Test-Path -LiteralPath $native -PathType Leaf) {
        & $native plans $release @filters
    } else {
        & $python -s -B (Join-Path $PSScriptRoot 'plans.py') $release @filters
    }
    exit $LASTEXITCODE
} elseif (($Arguments.Count -eq 4 -or ($Arguments.Count -eq 5 -and $Arguments[4] -eq '--tables')) -and $Arguments[0] -eq 'verify') {
    $verifyArgs = @($Arguments | Select-Object -Skip 1)
    $verifyArgs += @('--clock-start', $clockStart)
    if ($archived) { $verifyArgs += '--archived' }
    & $python -B (Join-Path $PSScriptRoot 'verify.py') $release @verifyArgs
    exit $LASTEXITCODE
} elseif ($Arguments.Count -gt 0 -and $Arguments[0] -eq 'prepare-orders') {
    & $python -s -B (Join-Path $PSScriptRoot 'submit_orders.py') --prepare-only @clockArgs @($Arguments | Select-Object -Skip 1)
    exit $LASTEXITCODE
} elseif ($Arguments.Count -gt 0 -and $Arguments[0] -eq 'submit-orders') {
    & $python -s -B (Join-Path $PSScriptRoot 'submit_orders.py') @clockArgs @($Arguments | Select-Object -Skip 1)
    exit $LASTEXITCODE
} elseif ($Arguments[0] -eq 'submit' -and $clockArgs.Count) {
    & $python -s -B (Join-Path $PSScriptRoot 'routing.py') --clock-start $clockStart registered-submit $release @Arguments
    exit $LASTEXITCODE
} elseif ($archived -and $Arguments[0] -in @('status','result')) {
    & $python -s -B (Join-Path $PSScriptRoot 'legacy_service.py') $release @Arguments
    exit $LASTEXITCODE
} elseif ($Arguments.Count -gt 0 -and $Arguments[0] -in @('submit','status','result','prepare-dividend')) {
    & $python -s -B -m quant_research.cli backtest @Arguments
    exit $LASTEXITCODE
} else {
    throw 'Use plans, prepare-orders --spec FILE, submit-orders --spec FILE, prepare-dividend --definition FILE, submit --trial-id ID --definition-sha256 SHA --idempotency-key KEY, status RUN, result RUN, or verify RUN TRIAL DEFINITION_SHA.'
}
