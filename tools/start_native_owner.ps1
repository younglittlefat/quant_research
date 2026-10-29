param(
    [Parameter(Mandatory=$true,ParameterSetName='Launch')][string]$InputPath,
    [Parameter(ParameterSetName='Launch')][ValidateSet('run_native_fire_batch.py','run_native_aer_batch.py')][string]$Entry='run_native_fire_batch.py',
    [Parameter(Mandatory=$true,ParameterSetName='Execute')][string]$ExecuteManifest,
    [Parameter(Mandatory=$true,ParameterSetName='Execute')][string]$ManifestSha256
)
$ErrorActionPreference='Stop'
$utf8=[Text.UTF8Encoding]::new($false)
function Ref([string]$Path){
    $full=[IO.Path]::GetFullPath($Path)
    [ordered]@{path=$full;sha256=(Get-FileHash -LiteralPath $full -Algorithm SHA256).Hash.ToLowerInvariant();bytes=(Get-Item -LiteralPath $full).Length}
}
function Save([string]$Path,$Value){
    if(Test-Path -LiteralPath $Path){throw "Refusing to replace launch evidence: $Path"}
    [IO.File]::WriteAllText($Path,($Value|ConvertTo-Json -Depth 20),$utf8)
}
function CheckRef($Expected){
    $actual=Ref $Expected.path
    if($actual.sha256 -ne $Expected.sha256 -or $actual.bytes -ne $Expected.bytes){throw "Launch input changed: $($Expected.path)"}
}
function Quote([string]$Value){
    if($Value.Contains('"') -or $Value.Contains("`n") -or $Value.Contains("`r")){throw 'Invalid quoted launch argument'}
    '"'+$Value+'"'
}
function StartTask([string]$Name,[string]$Exe,[string[]]$Arguments,[string]$Workspace,[string]$Control,$RunnerRef,[string]$Pythonw){
    & (Join-Path $Workspace 'tools/start_hidden_task.ps1') -TaskName $Name -Executable $Exe -ArgumentList $Arguments -WorkingDirectory $Workspace -ControlRoot $Control -RunnerPath $RunnerRef.path -RunnerSha256 $RunnerRef.sha256 -Pythonw $Pythonw -Description 'On-demand quant research owner; NAS evidence; no automatic retry.' | Out-Null
}

if($PSCmdlet.ParameterSetName -eq 'Execute'){
    if((Ref $ExecuteManifest).sha256 -ne $ManifestSha256){throw 'Frozen launch manifest changed'}
    $m=Get-Content -LiteralPath $ExecuteManifest -Raw|ConvertFrom-Json -AsHashtable -DateKind String
    try{
        foreach($key in @('request_ref','entry_ref','owner_ref','python_ref','pythonw_ref','launcher_ref','hidden_runner_ref')){CheckRef $m[$key]}
        if([IO.Path]::GetFullPath($PSCommandPath) -ne $m.launcher_ref.path){throw 'Unexpected launch carrier'}
        Set-Location -LiteralPath $m.workspace
        foreach($key in $m.environment.Keys){[Environment]::SetEnvironmentVariable($key,$m.environment[$key],'Process')}
        $pythonRoot=Split-Path $m.python_ref.path
        $env:PATH=$pythonRoot+';'+(Join-Path $pythonRoot 'Library/bin')+';'+(Join-Path $pythonRoot 'Scripts')+';'+$env:PATH
        $arguments='-u '+(Quote $m.owner_ref.path)+' --entry '+(Quote $m.entry_ref.path)+' --input '+(Quote $m.request_ref.path)
        $owner=Start-Process -FilePath $m.python_ref.path -ArgumentList $arguments -WorkingDirectory $m.workspace -WindowStyle Hidden -RedirectStandardOutput (Join-Path $m.control_root 'stdout.log') -RedirectStandardError (Join-Path $m.control_root 'stderr.log') -PassThru
        Save $m.launch_path ([ordered]@{pid=$owner.Id;birth_utc=([DateTimeOffset]$owner.StartTime).ToUniversalTime().ToString('o');output_root=$m.output_root;request_ref=$m.request_ref;task_name=$m.task_name;launcher_pid=$PID;launch_manifest_ref=(Ref $ExecuteManifest)})
        $owner.WaitForExit()
        Save (Join-Path $m.control_root 'scheduled-owner-end.json') ([ordered]@{exit_code=$owner.ExitCode;utc=[DateTimeOffset]::UtcNow.ToString('o');status='Read original owner-end and stage result; launch success is not closure.'})
        exit $owner.ExitCode
    }catch{
        if($m.control_root){Save (Join-Path $m.control_root 'scheduled-STOP.json') ([ordered]@{status='STOP';error=$_.ToString();utc=[DateTimeOffset]::UtcNow.ToString('o');automatic_retry=$false})}
        throw
    }
}

$workspace=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$inputRef=Ref $InputPath
$q=Get-Content -LiteralPath $inputRef.path -Raw|ConvertFrom-Json -AsHashtable -DateKind String
if($q.author -ne '/root'){throw 'Only the existing Root request can launch'}
$output=[IO.Path]::GetFullPath($q.output_root)
if(-not $output.StartsWith('\\fnos\backtesting_archive\',[StringComparison]::OrdinalIgnoreCase)){throw 'Owner output must be NAS'}
$control=$output+'-task-launch'
if((Test-Path -LiteralPath $control) -or (Test-Path -LiteralPath ($output+'-launch.json')) -or (Test-Path -LiteralPath $output)){throw 'Use a new output directory after an interrupted attempt'}
New-Item -ItemType Directory -Path $control|Out-Null
$copy=Join-Path $control 'executed-launcher.ps1'
Copy-Item -LiteralPath $PSCommandPath -Destination $copy
$runner=Join-Path $control 'hidden-task-runner.py'
Copy-Item -LiteralPath (Join-Path $workspace 'tools/hidden_task_runner.py') -Destination $runner
$runnerRef=Ref $runner
$pythonw='D:/miniconda3/envs/backtesting/pythonw.exe'
$name='QuantResearch-Owner-'+[Guid]::NewGuid().ToString('N')
$exe=(Get-Process -Id $PID).Path
$environment=[ordered]@{PYTHONPATH=(Join-Path $workspace 'src')+';'+(Join-Path $workspace 'tools');PYTHONDONTWRITEBYTECODE='1';PYTHONIOENCODING='utf-8';PYTHONHASHSEED='20261020';OMP_NUM_THREADS='1';OPENBLAS_NUM_THREADS='1';MKL_NUM_THREADS='1';NUMEXPR_NUM_THREADS='1';BT_ARCHIVE_ROOT='\\fnos\backtesting_archive'}
$manifest=[ordered]@{schema='native_scheduled_owner_launch_v1';task_name=$name;workspace=$workspace;output_root=$output;control_root=$control;launch_path=$output+'-launch.json';request_ref=$inputRef;entry_ref=(Ref (Join-Path $workspace ('tools/'+$Entry)));owner_ref=(Ref (Join-Path $workspace 'tools/run_native_owner.py'));python_ref=(Ref 'D:/miniconda3/envs/backtesting/python.exe');pythonw_ref=(Ref $pythonw);launcher_ref=(Ref $copy);hidden_runner_ref=$runnerRef;environment=$environment;created_at=[DateTimeOffset]::UtcNow.ToString('o');automatic_retry=$false}
$manifestPath=Join-Path $control 'manifest.json'
Save $manifestPath $manifest
$arguments=@('-NoLogo','-NoProfile','-NonInteractive','-WindowStyle','Hidden','-File',$copy,'-ExecuteManifest',$manifestPath,'-ManifestSha256',(Ref $manifestPath).sha256)
StartTask $name $exe $arguments $workspace $control $runnerRef $pythonw
[ordered]@{task_name=$name;manifest_ref=(Ref $manifestPath);launch_path=$manifest.launch_path;status='scheduled; verify owner receipt before assuming execution'}|ConvertTo-Json -Depth 6
