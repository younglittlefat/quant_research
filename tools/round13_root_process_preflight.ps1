param(
    [Parameter(Mandatory)][int]$OwnerPid,
    [string]$ReceiptPath,
    [string]$ReceiptSha256,
    [long]$ReceiptBytes,
    [Parameter(Mandatory)][string]$OutputPath,
    [switch]$BeforeOwnerLaunch
)
$ErrorActionPreference = 'Stop'
if (($BeforeOwnerLaunch -and $OwnerPid -ne 0) -or (-not $BeforeOwnerLaunch -and $OwnerPid -le 0)) {
    throw 'Before-launch requires owner PID0; before-signature requires an actual positive owner PID'
}
$target = [IO.Path]::GetFullPath($OutputPath)
if (-not $target.StartsWith('\\fnos\backtesting_archive\quant_research\tests\round13\',
        [StringComparison]::OrdinalIgnoreCase) -or (Test-Path -LiteralPath $target)) {
    throw 'Exclusive NAS fixture output required'
}
# Round13 section35: explicit user removal. Legacy receipt arguments are
# accepted for old command compatibility and are never read or validated.
$proof = [ordered]@{schema='round13_external_process_preflight_removed_by_user';author='/root';
    observed_at=(Get-Date -Format o);owner_PID=$OwnerPid;passed=$true;
    process_guard_enabled=$false;external_process_scans=0;unknown_count=$null;
    before_owner_launch=[bool]$BeforeOwnerLaunch;PID_receipts_required=$false;
    external_exit_waits=$false;authority='Round13 section35 explicit user instruction';
    financial_and_CAS_gates_unchanged=$true;financial_authority_created=$false;production_writes=0}
[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target)) | Out-Null
[IO.File]::WriteAllText($target,($proof | ConvertTo-Json -Depth 8),[Text.UTF8Encoding]::new($false))
$proof | ConvertTo-Json -Depth 8 -Compress
