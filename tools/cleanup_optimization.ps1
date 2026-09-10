$ErrorActionPreference = 'Stop'
$taskRoot = (Resolve-Path -LiteralPath 'D:\git\quant-research').ProviderPath
$reportRoot = Join-Path $taskRoot 'reports\optimization-v1'
$receiptPath = Join-Path $reportRoot 'cleanup_receipt.json'
if (Test-Path -LiteralPath $receiptPath) { throw 'Do not overwrite prior cleanup receipt' }
$archiveReceipt = Get-Content -LiteralPath (Join-Path $reportRoot 'archive_manifest.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$restoreReceipt = Get-Content -LiteralPath (Join-Path $reportRoot 'archive_restore_manifest.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$verification = Get-Content -LiteralPath (Join-Path $reportRoot 'restore_verification.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$cacheVerification = Get-Content -LiteralPath (Join-Path $reportRoot 'restored_cache.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if ($restoreReceipt.status -ne 'passed' -or $verification.status -ne 'passed') { throw 'Restore acceptance required' }
if ($cacheVerification.status -ne 'passed' -or $cacheVerification.shared_cache_present -ne $false -or $cacheVerification.tables_exact -ne 70) { throw 'Independent restored cache acceptance required' }
if ($restoreReceipt.archive_sha256 -ne $archiveReceipt.archive_sha256) { throw 'Restore archive identity mismatch' }
if ((Get-FileHash -LiteralPath $archiveReceipt.archive_path -Algorithm SHA256).Hash.ToLowerInvariant() -ne $archiveReceipt.archive_sha256) { throw 'Archive bytes changed' }
$restoreRoot = [IO.Path]::GetFullPath('D:\bt_shared_data\quant_research\optimization-v1\restore-check')
if ([IO.Path]::GetFullPath($restoreReceipt.restored_directory) -ne $restoreRoot) { throw 'Unexpected restore directory' }
$relativeTargets = @('build', '.pytest_cache', 'artifacts\optimization-v1\shared-cache',
    'artifacts\optimization-v1\package-check', 'artifacts\optimization-v1\package-final', 'artifacts\optimization-v1\package-verified')
foreach ($runName in @('before-1','before-2','after-1','after-2','warm')) {
    $relativeTargets += ('artifacts\optimization-v1\' + $runName + '\accounts')
}
$targets = @($relativeTargets | ForEach-Object { [IO.Path]::GetFullPath((Join-Path $taskRoot $_)) }) + @($restoreRoot)
$removed = @()
$plans = @()
$pytestAliases = @()
foreach ($target in $targets) {
    if (-not $target.StartsWith($taskRoot + '\', [StringComparison]::OrdinalIgnoreCase) -and $target -ne $restoreRoot) { throw ('Outside task scope: ' + $target) }
    if (-not (Test-Path -LiteralPath $target)) { continue }
    $resolvedTarget = (Resolve-Path -LiteralPath $target).ProviderPath
    if ($resolvedTarget -ne $target) { throw ('Resolved path differs: ' + $target) }
    $entry = Get-Item -LiteralPath $target -Force
    if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Refuse reparse-point target' }
    $entries = @(Get-ChildItem -LiteralPath $target -Recurse -Force)
    foreach ($link in @($entries | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint })) {
        $linkDestination = [IO.Path]::GetFullPath($link.Target)
        if ($link.LinkType -ne 'SymbolicLink' -or -not $link.PSIsContainer -or $link.Name -notlike '*current' -or
            -not $link.FullName.Contains('\test-temp\') -or
            -not $linkDestination.StartsWith($target + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Unrecognized or external nested link' }
        $pytestAliases += [ordered]@{ path=$link.FullName; destination=$linkDestination }
    }
    $files = @($entries | Where-Object { -not $_.PSIsContainer })
    $bytes = ($files | Measure-Object -Property Length -Sum).Sum
    $plans += [ordered]@{ path=$target; files=$files.Count; logical_bytes=[long]$bytes }
}
$cleanupPlan = [ordered]@{ targets=$plans; pytest_aliases=$pytestAliases; archive_sha256=$archiveReceipt.archive_sha256 }
[IO.File]::WriteAllText((Join-Path $reportRoot 'cleanup_plan.json'), ($cleanupPlan | ConvertTo-Json -Depth 12), [Text.UTF8Encoding]::new($false))
foreach ($link in $pytestAliases) {
    # Non-recursive removal of an inspected pytest alias, never its destination.
    Remove-Item -LiteralPath $link.path -Force
}
foreach ($plan in $plans) {
    Remove-Item -LiteralPath $plan.path -Recurse -Force
    if (Test-Path -LiteralPath $plan.path) { throw ('Cleanup incomplete: ' + $plan.path) }
    $removed += $plan
}
$receipt = [ordered]@{
    status='passed'; archive_sha256=$archiveReceipt.archive_sha256; removed=$removed
    files=($removed | ForEach-Object { $_['files'] } | Measure-Object -Sum).Sum
    logical_bytes=($removed | ForEach-Object { $_['logical_bytes'] } | Measure-Object -Sum).Sum
    removed_pytest_aliases=$pytestAliases.Count
    earlier_attempt=[ordered]@{
        stopped_at='Safety check found pytest current symlinks; their targets were inspected before retry'
        removed_paths=@('build','.pytest_cache','artifacts/optimization-v1/shared-cache','artifacts/optimization-v1/package-check','artifacts/optimization-v1/package-final')
        counts='First partial-attempt counts were not persisted; files/logical_bytes above cover the measured remaining cleanup only'
    }
    retained='Formal sources, historical runs, all prior archives, 0.3/0.4 wheels, benchmark measurements/events, learning journal and new verified archive'
    scope='Exact task-owned temporary paths after actual extraction and restored-wheel validation; logical bytes are not measured physical free space'
}
[IO.File]::WriteAllText($receiptPath, ($receipt | ConvertTo-Json -Depth 12), [Text.UTF8Encoding]::new($false))
[pscustomobject]$receipt | Select-Object status,files,logical_bytes | ConvertTo-Json
