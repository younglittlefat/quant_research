# Only PS reads and new local evidence projections. No Python/API/Central/NAS writes.
$ErrorActionPreference='Stop'
$WA='D:/git/quant-research-period-history-scopes-20261006'
$Report=$WA+'/reports/all-lane-period-coverage-20261006/native-AER-after24101-selection-static-20261013'
New-Item -ItemType Directory -Path $Report -Force | Out-Null
function Read-TaskJson([string]$p){return (Get-Content -LiteralPath $p -Raw | ConvertFrom-Json -AsHashtable -DateKind String)}
function Task-Ref([string]$p){$v=Get-Item -LiteralPath $p;return @{path=$v.FullName;sha256=(Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant();bytes=$v.Length}}
function Save-TaskJson([string]$p,$v){if(Test-Path -LiteralPath $p){throw "Preserve existing bytes: $p"};[IO.File]::WriteAllText($p,($v|ConvertTo-Json -Depth 80)+"`n",[Text.UTF8Encoding]::new($false))}
$Verified=@{}
function Verify-TaskRef($r){
    $key=$r.path+'|'+$r.sha256
    if($Verified.ContainsKey($key)){return $Verified[$key]}
    if(-not(Test-Path -LiteralPath $r.path)){throw "Missing exact referenced bytes: $($r.path)"}
    $v=Task-Ref $r.path
    if($v.sha256 -ne $r.sha256){throw "SHA mismatch: $($r.path)"}
    if($r.Contains('bytes') -and $v.bytes -ne $r.bytes){throw "Byte count mismatch: $($r.path)"}
    $Verified[$key]=$v;return $v
}
$OldSelectionPath='D:/git/quant-research-period-pilot-gaps-20261008/reports/all-lane-period-coverage-20261006/native-AER-after23904-original-selection-20261013/selection.json'
$Old=Read-TaskJson $OldSelectionPath
$CatalogRef=Verify-TaskRef $Old.catalog_ref
if($CatalogRef.sha256 -ne 'bdc51dc6476fe1367500235f9524bb06bc27d456e676f18e6ddd828329246ac2'){throw 'catalog pin differs'}
$Catalog=Read-TaskJson $CatalogRef.path
$ScopePath=$WA+'/reports/all-lane-period-coverage-20261006/native-scope-20261013/native-definition-members.json'
$PeriodPath=$WA+'/reports/all-lane-period-coverage-20261006/native-scope-20261013/native-period-members.json'
$Scope=Read-TaskJson $ScopePath;$Periods=Read-TaskJson $PeriodPath
$Native=@($Scope.members|Where-Object {$_.lane -eq 'adaptive_etf_rotation'})
if($Native.Count -ne 209){throw 'native209 manifest differs'}
$ProviderRef=Verify-TaskRef $Old.Source180_snapshot_only.current_provider_ref
$Provider=Read-TaskJson $ProviderRef.path
$ProviderInputsRef=Verify-TaskRef @{path='D:/git/quant-research-period-coverage-20261006/artifacts/all-lane-period-coverage-20261006/aer-provider-inputs/manifest.json';sha256='0968dfed2d8ee9cff73be85a156a8d03c654cfab76ffdf9be4faf651726ac67e'}
$Inputs=Read-TaskJson $ProviderInputsRef.path
$PinRef=Verify-TaskRef $Old.Source180_snapshot_only.Public_pin_proof_ref
$Pins=Read-TaskJson $PinRef.path;$AssemblyRef=Verify-TaskRef $Pins.assembly_ref;$Assembly=Read-TaskJson $AssemblyRef.path
$Names=@('AER241-02','AER241-03','AER241-04','AER241-05','AER242-01','AER242-02','AER242-03')
$Definitions=@();$Cases=@();$Roles=@();$BaseScopes=@()
foreach($Cohort in @('cash_start_2025','cash_start_2026')){
    $Base=@($Assembly.scopes|Where-Object {$_.cohort -eq $Cohort})
    if($Base.Count -ne 1){throw 'ambiguous exact annual Base proof'}
    $BR=Verify-TaskRef $Base[0].proof_ref;$BP=Read-TaskJson $BR.path
    if($BP.original_math_execution_codes.Count -ne 44){throw 'not actual44 mathematical Base'}
    $BT=Verify-TaskRef $BP.base_targets_ref;$BC=Verify-TaskRef $BP.base_receipt_ref
    $BaseScopes+=,@{cohort=$Cohort;proof_ref=$BR;base_targets_ref=$BT;base_receipt_ref=$BC;window=$BP.window;official_sessions=$BP.official_sessions;original_math_execution_codes=$BP.original_math_execution_codes;physical_catalog_codes=$Catalog.codes;frames_parsed_by_PS=$false;original_Base_full_frame_parity_and_receipt_contract_pending_actual_Pure=$true}
}
foreach($Name in $Names){
    $Item=$Catalog.items[$Name];$CID=$Item.candidate_id
    $Member=@($Native|Where-Object {$_.candidate_id -eq $CID})
    if($Member.Count -ne 1){throw 'not unique full nativeCID'}
    $Design=$Provider.config.previous_provider.config.previous_config.original_design_hashes[$CID]
    if(-not $Design){throw 'Source180 does not admit full original definition'}
    $Definition=@{item_id=$Name;candidate_id=$CID;native_member=$Member[0];full_experiment=$Item.experiment;original_definition=$Item.definition;original_controls=$Item.controls;original_execution_codes=$Item.original_execution_codes;provider_roles=$Item.providers;complete_experiment_sha256_from_saved_Source180=$Design;PS_recomputed_canonical_identity=$false;Root_actual_canonical_full_experiment_check_required=$true;formula_changed=$false;imported_or_alias_as_new_CID=$false}
    $Definitions+=,$Definition
    foreach($Cohort in @('cash_start_2025','cash_start_2026')){
        $Cell=@($Periods.cells|Where-Object {$_.lane -eq 'adaptive_etf_rotation' -and $_.candidate_id -eq $CID -and $_.cohort -eq $Cohort})
        if($Cell.Count -ne 1 -or $Cell[0].status -ne 'no_registered_comparison'){throw 'old snapshot already registered/ambiguous'}
        $Cases+=,@{item_id=$Name;candidate_id=$CID;cohort=$Cohort;window=$Cell[0].window;C1169_snapshot_status=$Cell[0].status;C1169_attempt_count=$Cell[0].attempts.Count;current_Central_missing_certified=$false;Root_fresh_current_exact_CID_window_exclusion_required=$true;Source_version_proposed=180;initial_cash=50000;full_frame_Pure_executed=$false;financial_calls=0;actual_agent_reviews=0;scientific_promotion=$false}
        foreach($Role in @('candidate','matched')){
            $ProviderID=$Item.providers[$Role];$Rec=$Catalog.cohorts[$Cohort].providers[$ProviderID]
            if($Rec.status -ne 'prepared'){throw "saved source gap: $Name/$Cohort/$Role"}
            if(@($Rec.uses|Where-Object {$_.candidate_id -eq $CID -and $_.role -eq $Role}).Count -ne 1){throw 'provider use not completeCID/role'}
            $TR=Verify-TaskRef $Rec.target_ref;$RR=Verify-TaskRef $Rec.receipt_ref;$DR=Verify-TaskRef $Rec.details_ref;$WR=Verify-TaskRef $Rec.warnings_ref
            $Details=Read-TaskJson $DR.path;$Warnings=Read-TaskJson $WR.path
            $Window=$Catalog.cohorts[$Cohort].window
            if($Details.decisions.Count -ne $Rec.sessions -or $Details.decisions[0].Substring(0,10) -ne $Window.start -or $Details.decisions[-1].Substring(0,10) -ne $Window.end){throw 'saved decisions not exact annual boundary'}
            $Original=$Inputs.providers[$ProviderID]
            $Expected=if($Role -eq 'candidate'){$Item.definition.candidate}else{$Item.definition.controls[$Role]}
            if($Original.original_provider.entrypoint.sha256 -ne $Expected.entrypoint.sha256){throw 'original code binding differs'}
            $Code=Verify-TaskRef $Original.local_entrypoint
            if($Code.sha256 -ne $Expected.entrypoint.sha256){throw 'restored code changed'}
            $Deps=@($Original.local_dependencies|ForEach-Object {Verify-TaskRef $_})
            if(@($Expected.dependencies|Where-Object {$_.sha256 -notin $Deps.sha256}).Count){throw 'original dependency not restored'}
            $LocalInputs=@{}
            foreach($Key in $Original.local_inputs.Keys){$Input=Verify-TaskRef $Original.local_inputs[$Key];if($Input.sha256 -ne $Expected.config[$Key].sha256){throw 'exact original input byte binding differs'};$LocalInputs[$Key]=$Input}
            $Roles+=,@{item_id=$Name;candidate_id=$CID;cohort=$Cohort;role=$Role;provider_id=$ProviderID;saved_record_status=$Rec.status;sessions=$Rec.sessions;first_decision=$Details.decisions[0];last_decision=$Details.decisions[-1];target_ref=$TR;receipt_ref=$RR;details_ref=$DR;warnings_ref=$WR;warning_count=$Warnings.Count;implementation_minimum=$Details.implementation;original_provider_metadata_ref=$ProviderInputsRef;original_entrypoint_ref=$Expected.entrypoint;exact_byte_restored_entrypoint_ref=$Code;original_dependencies=$Expected.dependencies;exact_byte_restored_dependencies=$Deps;exact_byte_restored_input_refs=$LocalInputs;Parquet_frame_schema_dates_values_not_parsed_in_PS=$true;Root_actual_Pure_full_parity_source_feasibility_and_NI_still_required=$true}
        }
    }
}
$TailNames=@($Catalog.items.Keys|Where-Object {$_ -match '^AER(241-0[2-5]|24[2-9]-\d+|25[0-4]-\d+)$'})
$TailCIDs=@($TailNames|ForEach-Object {$Catalog.items[$_].candidate_id}|Where-Object {$_ -in $Native.candidate_id}|Sort-Object -Unique)
$Tail=@($Periods.cells|Where-Object {$_.lane -eq 'adaptive_etf_rotation' -and $_.candidate_id -in $TailCIDs})
$TailSummary=@($Tail|Group-Object status|ForEach-Object {@{C1169_snapshot_status=$_.Name;cells=$_.Count}})
Save-TaskJson ($Report+'/selection-PROPOSED14.json') @{schema='native_AER_after24101_proposed14_static_selection_v1';authority='read-only historical projection; not Central status or admission';status='STOP_pending_Root_current_exclusion_original_source_read_and_actual_Pure';case_count=14;definition_count=7;native_total=209;imported_definitions_included=0;catalog_ref=$CatalogRef;native_manifest_ref=(Task-Ref $ScopePath);C1169_period_projection_ref=(Task-Ref $PeriodPath);saved_Source180_provider_ref=$ProviderRef;definitions=$Definitions;cases=$Cases;Source181_required_claimed=$false;Python=0;API=0;Source_changes=0;financial_calls=0}
Save-TaskJson ($Report+'/source-material-read.json') @{schema='native_AER_after24101_PS_saved_byte_read_v1';source_roles=$Roles;role_count=$Roles.Count;saved_target_receipt_detail_warning_sets=$Roles.Count;annual_Base_source_chain=@($PinRef,$AssemblyRef);annual_Base_scopes=$BaseScopes;source_code_and_input_hashes_checked=$true;current_Pure_or_source_ready_certified=$false;all_economic_implementation_PIT_capacity_science_and_qualification_pending=$true;tail_native_definitions=$TailCIDs.Count;tail_snapshot_cells=$Tail.Count;tail_C1169_status_counts=$TailSummary;verified_distinct_refs=$Verified.Count;verified_refs=@($Verified.Values);raw_financial_accounts_read=0;Python=0;API=0;Source_changes=0;financial_calls=0;NAS_writes=0}
Save-TaskJson ($Report+'/Root-PURE-investigation.FALSE-template.json') @{schema='Root_after24101_proposed14_source_Pure_request_FALSE_v1';author=$null;Parent_actual_original_formula_source_roles_and_fullCID_read=$false;current_missing_verified_by_fresh_Central=$false;actual_Source180_full_preflight_passed=$false;Pure_authorized=$false;financial_authorized=$false;Source181_authorized=$false;selection_ref=(Task-Ref ($Report+'/selection-PROPOSED14.json'));source_material_ref=(Task-Ref ($Report+'/source-material-read.json'));freshCP=$null;current_provider_ref=$null;runtime_ref=$null;environment_ref=$null;guard_ref=$null;Root_actual_source_adoption_ref=$null;NAS_output_leaf=$null;note='Static scope only; no caller, no admission and no automatic execution.'}
[pscustomobject]@{proposed_cases=$Cases.Count;definitions=$Definitions.Count;role_material_sets=$Roles.Count;verified_refs=$Verified.Count;tail_definitions=$TailCIDs.Count;tail_cells=$Tail.Count;tail_old_snapshot_counts=$TailSummary;output=$Report}|ConvertTo-Json -Depth 5