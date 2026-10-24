param(
    [Parameter(Mandatory=$true)][string]$BatchRoot,
    [Parameter(Mandatory=$true)][string]$Output
)
$ErrorActionPreference='Stop'
if(-not $Output.StartsWith('\\fnos\backtesting_archive\',[StringComparison]::OrdinalIgnoreCase)) {
    throw 'Review packets must be written directly to NAS'
}
if(Test-Path -LiteralPath $Output){throw 'Preserve existing review packet'}
function Read-Pinned($Reference) {
    $f=Get-Item -LiteralPath $Reference.path
    if($Reference.Contains('bytes') -and $f.Length -ne $Reference.bytes){throw 'Referenced bytes differ'}
    if((Get-FileHash -LiteralPath $Reference.path -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Reference.sha256){throw 'Referenced SHA differs'}
    return Get-Content -LiteralPath $Reference.path -Raw | ConvertFrom-Json -AsHashtable -DateKind String
}
$progressFile=Join-Path $BatchRoot 'progress.json'
if(Test-Path -LiteralPath (Join-Path $BatchRoot 'result.json')){$progressFile=Join-Path $BatchRoot 'result.json'}
$progress=Get-Content -LiteralPath $progressFile -Raw | ConvertFrom-Json -AsHashtable -DateKind String
$rows=@()
foreach($record in $progress.records){
    $summary=Read-Pinned $record.summary_ref
    $n=Read-Pinned $record.N_ref
    $observed=Read-Pinned $summary.observed_ref
    $native=Read-Pinned $summary.result_ref
    $numbers=[ordered]@{}
    foreach($role in $n.role_to_account.Keys){
        $aid=$n.role_to_account[$role]
        $account=$n.unique_accounts[$aid]
        $value=Read-Pinned $account.numeric_ref
        $numbers[$role]=[ordered]@{
            account_id=$aid;metrics=$value.metrics;ending_NAV_CNY=$value.ending_NAV_CNY
            PnL_CNY=$value.PnL_CNY;fees_CNY=$value.fees_CNY;mean_cash_weight=$value.mean_cash_weight
            mean_asset_weights=$value.mean_asset_weights;contributions_CNY=$value.contributions_CNY
            yearly=$value.yearly;filled_orders=$value.filled_orders;partial_fills=$value.partial_fills
            order_reasons=$value.order_reasons;max_participation=$value.max_participation
            max_cash_residual_CNY=$value.max_cash_residual_CNY;first_execution=$value.first_execution
            all_raw_bridges_passed=$value.all_raw_order_cash_open_close_NAV_quantity_price_fee_right_ADV_bridges_passed
            numeric_ref=$account.numeric_ref
        }
    }
    $rows+=[ordered]@{
        item=$record.item;comparison_id=$record.comparison_id;N_status=$n.status
        complete=$observed.complete;errors=$observed.errors;missing_roles=$observed.missing_roles
        implementation_status=$observed.implementation_status
        observed_pair_metrics=$observed.comparisons;numbers=$numbers
        account_summary=$observed.account_summary
        qualification=$native.qualification;deployment_allowed=$native.deployment_allowed
        inference=$native.inference;interventions=$native.interventions
        native_comparison=$native.comparison;native_cost_comparison=$native.cost_comparison
        native_delay_comparison=$native.delay_comparison;native_base_comparisons=$native.base_comparisons
        result_ref=$summary.result_ref;observed_ref=$summary.observed_ref
        summary_ref=$record.summary_ref;N_ref=$record.N_ref
    }
}
$packet=[ordered]@{schema='Root_native_batch_reading_packet_v1';author='/root';rows=$rows
    failures=$progress.failures;source_progress_path=$progressFile;Root_review_completed=$false
    decisions='Reading material only; every economic conclusion and signature must be supplied by Root.'}
[IO.File]::WriteAllText($Output,($packet | ConvertTo-Json -Depth 80),[Text.UTF8Encoding]::new($false))
[pscustomobject]@{path=$Output;rows=$rows.Count;failures=@($progress.failures).Count;bytes=(Get-Item -LiteralPath $Output).Length}|ConvertTo-Json -Compress
