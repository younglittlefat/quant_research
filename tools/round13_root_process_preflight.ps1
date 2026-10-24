param(
    [Parameter(Mandatory)][int]$OwnerPid,
    [Parameter(Mandatory)][string]$ReceiptPath,
    [Parameter(Mandatory)][string]$ReceiptSha256,
    [Parameter(Mandatory)][long]$ReceiptBytes,
    [Parameter(Mandatory)][string]$OutputPath,
    [switch]$BeforeOwnerLaunch
)
$ErrorActionPreference = 'Stop'
if (($BeforeOwnerLaunch -and $OwnerPid -ne 0) -or (-not $BeforeOwnerLaunch -and $OwnerPid -le 0)) {
    throw 'Before-launch requires owner PID0; before-signature requires an actual positive owner PID'
}
$receiptFile = Get-Item -LiteralPath $ReceiptPath
if ($receiptFile.Length -ne $ReceiptBytes -or
    (Get-FileHash -LiteralPath $ReceiptPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $ReceiptSha256) {
    throw 'Frozen process receipt changed'
}
$receipt = Get-Content -LiteralPath $ReceiptPath -Raw | ConvertFrom-Json -AsHashtable -DateKind String
if ($receipt.author -ne '/root' -or $receipt.future_process_authorized -ne $false -or
    $receipt.Root_actual_CIM_full_tuples_and_parent_read -ne $true) { throw 'Inspected exact receipt required' }
$target = [IO.Path]::GetFullPath($OutputPath)
if (-not $target.StartsWith('\\fnos\backtesting_archive\quant_research\tests\round13\',
        [StringComparison]::OrdinalIgnoreCase) -or (Test-Path -LiteralPath $target)) {
    throw 'Exclusive NAS fixture output required'
}
$rows = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'")
$observed = @()
foreach ($row in $rows) {
    $sha = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData(
        [Text.Encoding]::UTF8.GetBytes([string]$row.CommandLine))).ToLowerInvariant()
    $owner = [int]$row.ProcessId -eq $OwnerPid
    $matched = @($receipt.allowed_unrelated | Where-Object {
        $_.PID -eq [int]$row.ProcessId -and $_.parent_PID -eq [int]$row.ParentProcessId -and
        $_.executable -ceq $row.ExecutablePath -and $_.creation_date -ceq $row.CreationDate.ToString('o') -and
        $_.command_line_sha256 -ceq $sha
    })
    $isResearch = $row.CommandLine -match '(?i)quant[-_]research'
    $isTest = $row.CommandLine -match '(?i)(^|\s)(pytest|py\.test)(\s|$)'
    $allowed = $owner -or ($matched.Count -eq 1 -and -not $isResearch -and -not $isTest)
    $observed += [ordered]@{PID=[int]$row.ProcessId; parent_PID=[int]$row.ParentProcessId;
        executable=$row.ExecutablePath; creation_date=$row.CreationDate.ToString('o');
        command_line_sha256=$sha; current_owner=$owner; allowed=$allowed; external_test=$isTest}
}
$unknown = @($observed | Where-Object {-not $_.allowed})
$expectedOwners = if ($BeforeOwnerLaunch) { 0 } else { 1 }
$passed = $unknown.Count -eq 0 -and @($observed | Where-Object current_owner).Count -eq $expectedOwners
$proof = [ordered]@{schema='round13_Root_before_signature_exact_process_preflight';author='/root';
    observed_at=(Get-Date -Format o);owner_PID=$OwnerPid;passed=$passed;unknown_count=$unknown.Count;
    before_owner_launch=[bool]$BeforeOwnerLaunch;
    receipt_ref=@{path=$ReceiptPath;sha256=$ReceiptSha256;bytes=$ReceiptBytes};rows=$observed;
    guard_modified=$false;financial_authority_created=$false;production_writes=0}
[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target)) | Out-Null
[IO.File]::WriteAllText($target,($proof | ConvertTo-Json -Depth 8),[Text.UTF8Encoding]::new($false))
if (-not $passed) { throw "Root signature STOP: $($unknown.Count) unknown/test processes or missing owner; proof: $target" }
$proof | ConvertTo-Json -Depth 8 -Compress
