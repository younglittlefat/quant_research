param(
    [Parameter(Mandatory)][ValidateSet('materialize','prepare-oracle','run')][string]$Phase,
    [Parameter(Mandatory)][string]$OutputNAS,
    [string]$InputsJSON,
    [Parameter(Mandatory)][string]$CaptureNAS,
    [Parameter(Mandatory)][string]$InstalledRuntimeManifest,
    [Parameter(Mandatory)][string]$CodePinsJSON
)
$ErrorActionPreference='Stop'
if(-not $OutputNAS.StartsWith('\\') -or -not $CaptureNAS.StartsWith('\\')){throw 'Explicit NAS outputs and captures required'}
if(Test-Path -LiteralPath $CaptureNAS){throw 'New capture required; no automatic retry'}
$pinfile=$CodePinsJSON
$pin=Get-Content -LiteralPath $pinfile -Raw|ConvertFrom-Json -AsHashtable
$installed=Get-Content -LiteralPath $InstalledRuntimeManifest -Raw|ConvertFrom-Json -AsHashtable
$bindings=@{rules='native';registry='registry'}
foreach($key in $bindings.Keys){
    foreach($field in @('path','sha256','bytes')){
        if($pin[$key][$field] -cne $installed[$bindings[$key]][$field]){throw 'Code pins and installed-runtime manifest disagree'}
    }
}
foreach($r in @($pin.harness,$pin.bridge,$pin.rules,$pin.registry)){
    $taskMainPath=[IO.Path]::GetFullPath('D:\git\quant-research').TrimEnd('\')+'\'
    if(-not [IO.Path]::GetFullPath($r.path).StartsWith($taskMainPath,[StringComparison]::OrdinalIgnoreCase)){throw 'Effective code must be installed inside Main'}
    $f=Get-Item -LiteralPath $r.path
    if($f.Length -ne $r.bytes -or (Get-FileHash -LiteralPath $r.path -Algorithm SHA256).Hash.ToLower() -cne $r.sha256){throw ('Code pin differs: '+$r.path)}
}
New-Item -ItemType Directory -Path $CaptureNAS -ErrorAction Stop|Out-Null
$psi=[Diagnostics.ProcessStartInfo]::new()
$psi.FileName='D:\miniconda3\envs\backtesting\python.exe'
$psi.WorkingDirectory='D:\git\quant-research'
$psi.UseShellExecute=$false;$psi.CreateNoWindow=$true
$psi.RedirectStandardOutput=$true;$psi.RedirectStandardError=$true
$psi.ArgumentList.Add('-B');$psi.ArgumentList.Add($pin.harness.path)
$psi.ArgumentList.Add('--phase');$psi.ArgumentList.Add($Phase)
$psi.ArgumentList.Add('--out');$psi.ArgumentList.Add($OutputNAS)
$psi.ArgumentList.Add('--installed-runtime-manifest');$psi.ArgumentList.Add($InstalledRuntimeManifest)
if($Phase -eq 'materialize'){$psi.ArgumentList.Add('--bridge');$psi.ArgumentList.Add($pin.bridge.path)}
if($Phase -eq 'prepare-oracle'){
    if(-not $InputsJSON.StartsWith('\\')){throw 'Explicit frozen NAS inputs required'}
    $psi.ArgumentList.Add('--inputs');$psi.ArgumentList.Add($InputsJSON)
}
$psi.Environment['PYTHONPATH']='D:\git\quant-research\src;D:\git\quant-research\tools'
$psi.Environment['PYTHONDONTWRITEBYTECODE']='1';$psi.Environment['PYTHONHASHSEED']='20261020'
$psi.Environment['QR_STORAGE_BACKEND']='offline'
foreach($key in @('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')){$psi.Environment[$key]='1'}
$std=[IO.File]::Open((Join-Path $CaptureNAS 'complete-stdout.log'),[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::Read)
$err=[IO.File]::Open((Join-Path $CaptureNAS 'complete-stderr.log'),[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::Read)
$owner=[Diagnostics.Process]::new();$owner.StartInfo=$psi
$watch=[Diagnostics.Stopwatch]::StartNew();$started=[DateTime]::UtcNow.ToString('o');$exitStatus=$null;$cpuSeconds=$null;$actualChild=$null
try {
    if(-not $owner.Start()){throw 'Engineering process did not start'}
    $actualChild=$owner.Id
    $copyOut=$owner.StandardOutput.BaseStream.CopyToAsync($std)
    $copyErr=$owner.StandardError.BaseStream.CopyToAsync($err)
    $owner.WaitForExit()
    $copyOut.GetAwaiter().GetResult();$copyErr.GetAwaiter().GetResult()
    $exitStatus=$owner.ExitCode;$cpuSeconds=$owner.TotalProcessorTime.TotalSeconds
} finally {
    $watch.Stop();$std.Dispose();$err.Dispose();$owner.Dispose()
    $clock=[ordered]@{schema='Original42_case14_engineering_entire_launch_clock_v1';phase=$Phase;actual_PID=$actualChild;started_UTC=$started;finished_UTC=[DateTime]::UtcNow.ToString('o');wall_seconds=$watch.Elapsed.TotalSeconds;CPU_seconds=$cpuSeconds;human_seconds=$null;exit_code=$exitStatus;research_Source_Pure_M_N_PUBLIC_calls=0;engineering_account_replays_possible_only_after_explicit_Root_launch=$true;automatic_retry=$false;includes_interpreter_import_and_all_phase_work=$true}
    [IO.File]::WriteAllText((Join-Path $CaptureNAS 'complete-launch-through-exit-clock.json'),($clock|ConvertTo-Json -Depth 5),[Text.UTF8Encoding]::new($false))
}
if($exitStatus -ne 0){throw ('Engineering phase failed and original outputs remain; exit='+$exitStatus)}