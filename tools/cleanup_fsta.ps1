param([switch]$Apply)
$ErrorActionPreference='Stop'
$taskRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
if ($taskRoot -ne 'D:\git\quant-research') { throw 'This allowlist belongs to the named project only' }
$reportRoot=Join-Path $taskRoot 'reports\fsta-round02'
$archive=Get-Content -LiteralPath (Join-Path $reportRoot 'archive_manifest.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$restore=Get-Content -LiteralPath (Join-Path $reportRoot 'archive_restore_manifest.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$replay=Get-Content -LiteralPath (Join-Path $reportRoot 'archive_restore_verification.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if ($restore.status -ne 'passed' -or $replay.status -ne 'passed') { throw 'Actual restored-wheel acceptance must pass first' }
if ((Get-FileHash -LiteralPath $archive.archive_path -Algorithm SHA256).Hash.ToLowerInvariant() -ne $archive.archive_sha256) { throw 'Archive changed' }
$restoreTarget='D:\bt_shared_data\quant_research\fsta-round02\restore-check'
if ([IO.Path]::GetFullPath($restore.restored_directory) -ne $restoreTarget -or [IO.Path]::GetFullPath($replay.evidence_root) -ne $restoreTarget) { throw 'Wrong restored evidence target' }
$planned=@()
foreach($relative in @('build','artifacts\verification\fsta-package','artifacts\verification\fsta-admission-probe',
    'artifacts\fsta-preparation\performance\before\profile.bin','artifacts\fsta-preparation\performance\after\profile.bin')) {
    $planned+=@{path=(Join-Path $taskRoot $relative);kind='rebuildable_temporary'}
}
foreach($scope in @('src','tests','tools','examples')) {
    Get-ChildItem -LiteralPath (Join-Path $taskRoot $scope) -Directory -Recurse -Filter '__pycache__' | ForEach-Object { $planned+=@{path=$_.FullName;kind='bytecode_cache'} }
}
$planned+=@{path=$restoreTarget;kind='verified_restore_copy'}
$checks=@()
foreach($entry in $planned) {
    $full=[IO.Path]::GetFullPath($entry.path)
    if (-not ($full.StartsWith($taskRoot+'\',[StringComparison]::OrdinalIgnoreCase) -or $full -eq $restoreTarget)) { throw 'Cleanup target escapes allowlist roots' }
    if (-not (Test-Path -LiteralPath $full)) { continue }
    $item=Get-Item -LiteralPath $full
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Reparse target forbidden' }
    $files=@()
    if ($item.PSIsContainer) {
        $descendants=@(Get-ChildItem -LiteralPath $full -Recurse -Force)
        if (@($descendants | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }).Count) { throw 'Reparse descendant forbidden' }
        $files=@($descendants | Where-Object { -not $_.PSIsContainer })
    } else { $files=@($item) }
    $checks+=@{path=$full;kind=$entry.kind;files=$files.Count;logical_bytes=[long](($files | Measure-Object Length -Sum).Sum)}
}
# Every final absolute target is verified before any recursive removal.
if ($Apply) {
    foreach($entry in $checks) { Remove-Item -LiteralPath $entry.path -Recurse -Force }
    foreach($entry in $checks) { if (Test-Path -LiteralPath $entry.path) { throw 'Cleanup incomplete' } }
}
$result=@{status=$(if($Apply){'completed'}else{'dry_run'});targets=$checks;archive_sha256=$archive.archive_sha256;
    files=($checks | Measure-Object files -Sum).Sum;logical_bytes=($checks | Measure-Object logical_bytes -Sum).Sum;
    note='Canonical snapshots, accounts, source corrections, reviews, wheels and ZIP remain; logical bytes are not measured physical space recovered.'}
$name=if($Apply){'cleanup_receipt.json'}else{'cleanup_plan.json'}
[IO.File]::WriteAllText((Join-Path $reportRoot $name),($result | ConvertTo-Json -Depth 7),[Text.UTF8Encoding]::new($false))
$result | Select-Object status,files,logical_bytes | ConvertTo-Json
