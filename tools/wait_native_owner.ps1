param(
    [Parameter(Mandatory=$true)][string]$LaunchPath,
    [ValidateRange(1,600)][int]$TimeoutSeconds=60
)
$ErrorActionPreference='Stop'
$launch=Get-Content -LiteralPath $LaunchPath -Raw | ConvertFrom-Json -AsHashtable -DateKind String
$output=[IO.Path]::GetFullPath($launch.output_root)
$control=$output+'-owner-control'
$deadline=[DateTimeOffset]::UtcNow.AddSeconds($TimeoutSeconds)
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
