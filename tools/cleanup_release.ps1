param([switch]$Apply)
$ErrorActionPreference = 'Stop'
$taskRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
if ($taskRoot -ne 'D:\git\quant-research') { throw 'Cleanup allowlist belongs to this explicit project only' }
$reportRoot = Join-Path $taskRoot 'reports\second-pass-v1'
$restoreReceipt = Get-Content -LiteralPath (Join-Path $reportRoot 'archive_restore_manifest.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$wheelReceipt = Get-Content -LiteralPath (Join-Path $reportRoot 'archive_restore_verification.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if ($restoreReceipt.status -ne 'passed' -or $wheelReceipt.status -ne 'passed') { throw 'Actual archive restore and restored-wheel acceptance must pass first' }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archivedFiles = @{}
$archives = @()
foreach ($release in @('initial-v1','second-pass-v1')) {
    $receipt = Get-Content -LiteralPath (Join-Path $taskRoot "reports\$release\archive_manifest.json") -Raw -Encoding UTF8 | ConvertFrom-Json
    $actual = (Get-FileHash -LiteralPath $receipt.archive_path -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $receipt.archive_sha256) { throw "Archive identity changed: $release" }
    $archives += @{path=$receipt.archive_path;sha256=$actual}
    $zip = [IO.Compression.ZipFile]::OpenRead($receipt.archive_path)
    try {
        $reader = [IO.StreamReader]::new($zip.GetEntry('ARCHIVE_CONTENTS.json').Open())
        try { $index = $reader.ReadToEnd() | ConvertFrom-Json } finally { $reader.Dispose() }
        foreach ($property in $index.files.PSObject.Properties) { $archivedFiles[$property.Name] = $property.Value.sha256 }
    } finally { $zip.Dispose() }
}
$planned = @()
foreach ($relative in @('artifacts\canary-v1','artifacts\canary-v2','artifacts\canary-v3','artifacts\canary-v4','artifacts\preparation','artifacts\verification\post-initial-review','tools\inspect_review_inputs.py','tools\review_digest.py','tools\micro_digest.py')) {
    $planned += @{path=(Join-Path $taskRoot $relative);kind='archived_auxiliary'}
}
foreach ($relative in @('build','.pytest_cache','src\quant_research.egg-info','artifacts\verification\standalone_package','artifacts\verification\packages','artifacts\verification\release-package')) {
    $planned += @{path=(Join-Path $taskRoot $relative);kind='rebuildable'}
}
foreach ($scope in @('src','tests','tools','examples')) {
    Get-ChildItem -LiteralPath (Join-Path $taskRoot $scope) -Recurse -Directory -Filter '__pycache__' | ForEach-Object { $planned += @{path=$_.FullName;kind='rebuildable'} }
}
$restoreTargets = @('D:\bt_shared_data\quant_research\initial-v1\restore-check','D:\bt_shared_data\quant_research\second-pass-v1\restore-check')
foreach ($path in $restoreTargets) { $planned += @{path=$path;kind='verified_restore_copy'} }
$checks = @()
foreach ($entry in $planned) {
    $full = [IO.Path]::GetFullPath($entry.path)
    if (-not ($full.StartsWith($taskRoot+'\',[StringComparison]::OrdinalIgnoreCase) -or $restoreTargets.Contains($full))) { throw "Target escaped allowlist: $full" }
    if (-not (Test-Path -LiteralPath $full)) { continue }
    $item = Get-Item -LiteralPath $full -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Reparse target forbidden: $full" }
    $files = if ($item.PSIsContainer) { @(Get-ChildItem -LiteralPath $full -Recurse -File -Force) } else { @($item) }
    if ($item.PSIsContainer) {
        $reparse = @(Get-ChildItem -LiteralPath $full -Recurse -Directory -Force | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint })
        if ($reparse.Count) { throw "Reparse descendant forbidden: $full" }
    }
    if ($entry.kind -eq 'archived_auxiliary') {
        foreach ($file in $files) {
            if ($file.Extension -eq '.pyc' -or $file.FullName.Contains('\__pycache__\')) { continue }
            $relative = $file.FullName.Substring($taskRoot.Length+1).Replace('\','/')
            if (-not $archivedFiles.ContainsKey($relative)) { throw "Unarchived auxiliary: $relative" }
            if ((Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -ne $archivedFiles[$relative]) { throw "Auxiliary differs from archive: $relative" }
        }
    }
    $checks += @{path=$full;kind=$entry.kind;files=$files.Count;logical_bytes=[long](($files | Measure-Object Length -Sum).Sum)}
}
# All absolute paths and recoverability are verified before any recursive removal.
if ($Apply) {
    foreach ($entry in $checks) { Remove-Item -LiteralPath $entry.path -Recurse -Force }
    foreach ($entry in $checks) { if (Test-Path -LiteralPath $entry.path) { throw "Cleanup incomplete: $($entry.path)" } }
}
$result = @{status=$(if ($Apply) {'completed'} else {'dry_run'});targets=$checks;archives=$archives;files=($checks | Measure-Object files -Sum).Sum;logical_bytes=($checks | Measure-Object logical_bytes -Sum).Sum;note='Logical bytes include hardlinked and restored copies; not a measured physical disk-space gain. Frozen original/effective accounts, snapshots, release wheels and ZIP archives retained.'}
$name = if ($Apply) {'cleanup_manifest.json'} else {'cleanup_plan.json'}
$text = $result | ConvertTo-Json -Depth 8
[IO.File]::WriteAllText((Join-Path $reportRoot $name),$text,[Text.UTF8Encoding]::new($false))
Write-Output ($result | Select-Object status,files,logical_bytes | ConvertTo-Json)
