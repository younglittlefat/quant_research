param([switch]$Staged, [switch]$Full, [string[]]$Paths)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = 'D:/miniconda3/envs/backtesting/python.exe'
$cargo = Join-Path $root 'ops/backtest_service/cargo.cmd'
$clock = [Diagnostics.Stopwatch]::StartNew()
$stages = @()

function Invoke-Stage($name, $command, $arguments) {
    Write-Host "[gate] $name"
    $start = $clock.Elapsed
    & $command @arguments
    if ($LASTEXITCODE -ne 0) { throw "$name failed (exit $LASTEXITCODE)" }
    Write-Host ('[gate] {0} passed in {1:F2}s' -f $name, ($clock.Elapsed - $start).TotalSeconds)
}

Push-Location -LiteralPath $root
$oldPythonPath = $env:PYTHONPATH
$oldEncoding = [Console]::OutputEncoding
try {
    $env:PYTHONPATH = 'src;.'
    [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
    $changed = @($Paths | Where-Object { $_ })
    if (!$Paths -or $Full) {
        $diff = @('diff', '--name-only', '--diff-filter=ACMR', '-z')
        if ($Staged) { $diff += '--cached' } else { $diff += 'HEAD' }
        $names = & git @diff
        if ($LASTEXITCODE -ne 0) { throw 'git diff failed' }
        $changed += @($names -split '\x00' | Where-Object { $_ })
        if (!$Staged) {
            $names = & git ls-files --others --exclude-standard -z
            if ($LASTEXITCODE -ne 0) { throw 'git ls-files failed' }
            $changed += @($names -split '\x00' | Where-Object { $_ })
        }
    }
    $changed = @($changed | ForEach-Object {
        $path = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($_)
        if ($path.StartsWith("$root\", [StringComparison]::OrdinalIgnoreCase)) {
            $path = $path.Substring($root.Length + 1)
        }
        $path.Replace('\','/')
    } | Sort-Object -Unique)
    $docs = @($changed -like '*.md')
    if ($Full) {
        $docs += 'AGENTS.md', 'docs/README.md', 'docs/research-framework/anti-lookahead-governance-requirements.md',
                 'docs/research-framework/live-strategy-nomination.md', 'tests/engineering/README.md'
    }
    if ($docs.Count) {
        $stages += 'docs'
        $docArgs = @('ops/verify_docs.py')
        if ($Staged) { $docArgs += '--staged' }
        Invoke-Stage 'docs' $python ($docArgs + '--' + @($docs | Sort-Object -Unique))
    }
    $code = @($changed -match '^(src|ops|tests)/.*\.(py|json)$')
    if ($Full -or ($code -like 'src/quant_research/*')) {
        $stages += 'inventory'
        Invoke-Stage 'inventory' $python @('-c', 'from quant_research.continuity.financial_identity import financial_runtime; financial_runtime()')
    }
    $dynamicRound = $changed -match '(dynamic_etf|dynamic_round_|dynamic_trend_orders|formed_research_orders|admit_research_orders|form_trend_orders|worker_orders|trend_shared_market|trend_order_evaluation|native_sealing|continuity/(session|formed_service_delivery)\.py|/account_checks\.py)'
    if ($dynamicRound -or $Full -or $code.Count -or ($changed -match 'rust/backtest-service/src/(worker_orders|trend_shared_market)') -or ($changed -match '^(ops/verify_gate.ps1|ops/githooks/pre-commit)$')) {
        $stages += 'python'
        $suite = @(
            'tests/test_anti_lookahead_conformance.py', 'tests/test_wave1_anti_lookahead.py',
            'tests/test_wave2_execution_and_wealth.py', 'tests/test_wave3_diagnostics_and_precommitment.py',
            'tests/test_performance_anti_patterns.py', 'tests/test_spiral_errata_shield.py', 'tests/test_verify_gate.py'
        )
        if ($Full) { $suite += 'tests/test_four_lane_order_regression.py', 'tests/test_submit_orders_client.py' }
        if ($Full -or ($changed -match 'stock_(cash|trend|order|shared)|dynamic_stock|resource_governor')) {
            $suite += 'tests/engineering/test_dynamic_stock_engine.py', 'tests/engineering/test_dynamic_stock_round.py', 'tests/engineering/test_dynamic_stock_leaders.py', 'tests/engineering/test_dynamic_stock_performance.py'
        }
        if ($Full -or ($changed -match 'dynamic_stock|r99_identity_observer|dynamic_round_delivery|continuity/(session|formed_service_delivery)\.py')) {
            $suite += 'tests/engineering/test_dynamic_stock_tier_a.py'
        }
        if ($Full -or $dynamicRound) {
            $suite += 'tests/engineering/test_dynamic_etf_performance_regressions.py'
        }
        if (($Full -or ($code -match '^(src/quant_research_blind_oracle|ops/blind_oracle|tests/engineering/blind_oracle)/')) -and (Test-Path 'tests/engineering/blind_oracle')) {
            $suite += 'tests/engineering/blind_oracle'
        }
        $suite += @($code -match '^tests/test_[^/]+\.py$')
        Invoke-Stage 'python' $python (@('-m', 'pytest', '-q') + @($suite | Sort-Object -Unique))
    }
    if ($Full -or ($changed -notlike '*.md' -like 'rust/backtest-service/*')) {
        $stages += 'rust'
        $cargoArgs = @('test', '--offline', '--locked', '--manifest-path', 'rust/backtest-service/Cargo.toml')
        if (!$Full) {
            $cargoArgs += '--bin', 'qr-backtest', '--', 'resource_governor', 'u5_pre_open', 'u14_manual', 'parallel_order_replay_and_audit'
        }
        Invoke-Stage 'rust' $cargo $cargoArgs
    }
    if (!$stages.Count) { $stages += 'no matching paths' }
    Write-Host ('[gate] PASS ({0}) {1:F2}s' -f ($stages -join ', '), $clock.Elapsed.TotalSeconds)
} catch {
    [Console]::Error.WriteLine(('[gate] FAIL ({0}) {1:F2}s: {2}' -f ($stages -join ', '), $clock.Elapsed.TotalSeconds, $_))
    exit 1
} finally {
    [Console]::OutputEncoding = $oldEncoding
    $env:PYTHONPATH = $oldPythonPath
    Pop-Location
}
exit 0
