param(
    [Parameter(Mandatory=$true)][string]$LaunchPath,
    [ValidateRange(1,600)][int]$TimeoutSeconds=60,
    [string]$AcknowledgedCellStopsPath
)
$ErrorActionPreference='Stop'
$launch=Get-Content -LiteralPath $LaunchPath -Raw | ConvertFrom-Json -AsHashtable -DateKind String
$output=[IO.Path]::GetFullPath($launch.output_root)
$control=$output+'-owner-control'
$deadline=[DateTimeOffset]::UtcNow.AddSeconds($TimeoutSeconds)
$acknowledged=@{}
if($AcknowledgedCellStopsPath){
    $receipt=Get-Content -LiteralPath $AcknowledgedCellStopsPath -Raw | ConvertFrom-Json -AsHashtable -DateKind String
    foreach($ref in $receipt.failure_refs){
        if(-not $ref.path -or $ref.sha256 -notmatch '^[0-9a-f]{64}$'){throw 'Invalid acknowledged cell STOP reference'}
        $acknowledged[[IO.Path]::GetFullPath($ref.path)]=$ref.sha256
    }
}
$nextCellCheck=[DateTimeOffset]::MinValue
$owner=Get-Process -Id $launch.pid -ErrorAction SilentlyContinue
if($owner -and ([DateTimeOffset]$owner.StartTime).UtcTicks -ne ([DateTimeOffset]$launch.birth_utc).UtcTicks){
    $owner=$null
}
do{
    $stop=Join-Path $output 'STOP.json'
    $fatal=if(Test-Path -LiteralPath $output){@(Get-ChildItem -LiteralPath $output -File -Filter 'owner-STOP-*.json' | Select-Object -First 1)}else{@()}
    $endPath=Join-Path $control 'owner-end.json'
    if(Test-Path -LiteralPath $stop){
        [ordered]@{event='STOP';path=$stop;utc=[DateTimeOffset]::UtcNow.ToString('o')} | ConvertTo-Json -Compress
        return
    }
    if($fatal.Count){
        [ordered]@{event='STOP';path=$fatal[0].FullName;utc=[DateTimeOffset]::UtcNow.ToString('o')} | ConvertTo-Json -Compress
        return
    }
    if([DateTimeOffset]::UtcNow -ge $nextCellCheck){
        # Isolated cell failures do not end the owner. Read only its known
        # stage outputs; never enumerate another project's processes or files.
        $cellPaths=[Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
        foreach($stage in @('prepare_contract','prepare_pool')){
            $folder=Join-Path $output "$stage/output"
            if(Test-Path -LiteralPath $folder){
                foreach($file in Get-ChildItem -LiteralPath $folder -File -Filter '*STOP.json'){
                    [void]$cellPaths.Add($file.FullName)
                }
                if($stage -eq 'prepare_contract'){
                    foreach($cell in Get-ChildItem -LiteralPath $folder -Directory){
                        $cellStop=Join-Path $cell.FullName 'STOP.json'
                        if(Test-Path -LiteralPath $cellStop){[void]$cellPaths.Add($cellStop)}
                    }
                }
            }
        }
        foreach($relativeProgress in @('compute_batch/output/progress.json','stage-output/progress.json')){
          $progressPath=Join-Path $output $relativeProgress
          if(Test-Path -LiteralPath $progressPath){
            # Progress is rewritten by the owner; a partial JSON read is not
            # a failed financial stage. The next bounded poll reads it again.
            try{$progress=Get-Content -LiteralPath $progressPath -Raw | ConvertFrom-Json -AsHashtable -DateKind String}catch{$progress=$null}
            if($progress){foreach($failure in $progress.failures){
                if($failure.failure_ref.path){[void]$cellPaths.Add([IO.Path]::GetFullPath($failure.failure_ref.path))}
            }}
          }
        }
        foreach($path in $cellPaths){
            $sha=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
            if(-not $acknowledged.ContainsKey($path) -or $acknowledged[$path] -ne $sha){
                [ordered]@{event='cell_STOP';path=$path;sha256=$sha;utc=[DateTimeOffset]::UtcNow.ToString('o')} | ConvertTo-Json -Compress
                return
            }
        }
        $nextCellCheck=[DateTimeOffset]::UtcNow.AddSeconds(15)
    }
    if(Test-Path -LiteralPath $endPath){
        $end=Get-Content -LiteralPath $endPath -Raw | ConvertFrom-Json -AsHashtable -DateKind String
        [ordered]@{event=$end.status;path=$endPath;utc=[DateTimeOffset]::UtcNow.ToString('o')} | ConvertTo-Json -Compress
        return
    }
    foreach($name in @('result.json','awaiting-Root-review.json','awaiting-fresh-preparation-owner.json')){
        $path=Join-Path $output $name
        if(Test-Path -LiteralPath $path){
            [ordered]@{event='completed_or_Root_signature';path=$path;utc=[DateTimeOffset]::UtcNow.ToString('o')} | ConvertTo-Json -Compress
            return
        }
    }
    if($null -eq $owner -or $owner.HasExited){
        [ordered]@{event='STOP_owner_exited_without_final_receipt';output_root=$output;utc=[DateTimeOffset]::UtcNow.ToString('o')} | ConvertTo-Json -Compress
        return
    }
    $remaining=[int][Math]::Ceiling(($deadline-[DateTimeOffset]::UtcNow).TotalMilliseconds)
    if($remaining -le 0){break}
    # Wait only this registered owner's handle; never enumerate other tasks.
    $owner.WaitForExit([Math]::Min(1000,$remaining)) | Out-Null
}while([DateTimeOffset]::UtcNow -lt $deadline)
[ordered]@{event='timeout_owner_running';output_root=$output;wait_seconds=$TimeoutSeconds;utc=[DateTimeOffset]::UtcNow.ToString('o')} | ConvertTo-Json -Compress
