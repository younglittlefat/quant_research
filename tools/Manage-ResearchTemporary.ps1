param(
    [Parameter(Mandatory)][ValidateSet('Create','Inspect','Clean')][string]$Action,
    [Parameter(Mandatory)][string]$Workspace,
    [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]{1,80}$')][string]$Owner,
    [string]$Root,
    [string[]]$ProtectedPath = @(),
    [switch]$Verified
)
$ErrorActionPreference = 'Stop'
$workspacePath = (Resolve-Path -LiteralPath $Workspace).Path
$artifactPath = [IO.Path]::GetFullPath((Join-Path $workspacePath 'artifacts'))
if ($Action -eq 'Create') {
    if (-not (Test-Path -LiteralPath $artifactPath)) { New-Item -ItemType Directory -Path $artifactPath | Out-Null }
    if ((Get-Item -LiteralPath $artifactPath -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Artifact root is a reparse point' }
    $Root = Join-Path $artifactPath ('tmp-' + $Owner + '-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $Root | Out-Null
    @{schema=1; owner=$Owner; root=$Root; purpose='test'; retention='until verification and ownership checks pass'} |
        ConvertTo-Json | Set-Content -LiteralPath (Join-Path $Root '.temporary-owner.json') -Encoding utf8
    @{status='created';root=$Root} | ConvertTo-Json -Compress
    exit 0
}
if (-not $Root) { throw 'Root is required' }
$targetPath = [IO.Path]::GetFullPath($Root)
$prefix = $artifactPath.TrimEnd([char[]]'\/') + [IO.Path]::DirectorySeparatorChar
if (-not $targetPath.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)) { throw 'Target leaves workspace artifacts' }
$cursor = $targetPath
while ($cursor.Length -ge $workspacePath.Length) {
    if ((Get-Item -LiteralPath $cursor -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Target ancestry contains a reparse point' }
    if ($cursor -eq $workspacePath) { break }
    $cursor = Split-Path -Parent $cursor
}
$marker = Join-Path $targetPath '.temporary-owner.json'
$record = Get-Content -LiteralPath $marker -Raw -Encoding utf8 | ConvertFrom-Json
if ($record.schema -ne 1 -or $record.owner -cne $Owner -or $record.root -cne $targetPath -or $record.purpose -ne 'test') { throw 'Temporary ownership does not match' }
$blocked = [Collections.Generic.List[string]]::new()
foreach ($protected in $ProtectedPath) {
    $absolute = [IO.Path]::GetFullPath($protected)
    if ($absolute -eq $targetPath -or $absolute.StartsWith($targetPath+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) { $blocked.Add('formal_reference') }
}
$pending = [Collections.Generic.Queue[string]]::new(); $pending.Enqueue($targetPath)
[long]$bytes = 0; $files = 0
while ($pending.Count) {
    foreach ($entry in Get-ChildItem -LiteralPath $pending.Dequeue() -Force) {
        if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) { $blocked.Add('reparse_point'); continue }
        if ($entry.PSIsContainer) { $pending.Enqueue($entry.FullName) }
        else { $bytes += $entry.Length; $files++ }
    }
}
$status = if ($blocked.Count) {'blocked'} else {'eligible_after_verification'}
if ($Action -eq 'Clean' -and -not $blocked.Count) {
    if (-not $Verified) { throw 'Verification completion is required' }
    # Paths and every descendant were checked in this shell. No shell switch,
    # external target enumeration, age-based deletion or link following.
    try {
        Remove-Item -LiteralPath $targetPath -Recurse -Force
        $status = if (Test-Path -LiteralPath $targetPath) {'retained'} else {'cleaned'}
    } catch { $status='blocked'; $blocked.Add('deletion_denied') }
}
@{status=$status;root=$targetPath;owner=$Owner;regular_bytes=$bytes;files=$files;blocked_reasons=@($blocked)} | ConvertTo-Json -Compress
