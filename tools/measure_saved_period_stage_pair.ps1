param(
    [Parameter(Mandatory)][ValidateSet('N','PUBLIC')][string]$Phase,
    [Parameter(Mandatory)][ValidateSet('AER244-01','AER244-02')][string]$Item,
    [Parameter(Mandatory)][ValidateRange(1,5)][int]$Pair,
    [Parameter(Mandatory)][string]$Tag,
    [Parameter(Mandatory)][string]$Root,
    [Parameter(Mandatory)][string]$GuardReceipt,
    [string]$NMeasurement,
    [string]$Harness='tools/benchmark_round13_stages.py'
)
$ErrorActionPreference='Stop'
if($Tag -notmatch '^[a-zA-Z0-9-]+$'){throw 'A simple immutable tag is required'}
$rootPath=[IO.Path]::GetFullPath($Root)
if(-not $rootPath.StartsWith('\\fnos\backtesting_archive\quant_research\',[StringComparison]::OrdinalIgnoreCase)){throw 'NAS only'}
if((Get-Location).Path -cne 'D:\git\quant-research'){throw 'One main workspace required'}
$python='D:\miniconda3\envs\backtesting\python.exe'
$harness=$Harness
if($Harness -cne 'tools/benchmark_round13_stages.py'){
    $harness=[IO.Path]::GetFullPath($Harness)
    if(-not $harness.StartsWith('\\fnos\backtesting_archive\quant_research\',[StringComparison]::OrdinalIgnoreCase) -or
       [IO.Path]::GetExtension($harness) -cne '.py' -or -not (Test-Path -LiteralPath $harness -PathType Leaf)){
        throw 'Explicit engineering harness must be a saved NAS Python input'
    }
}
$env:PYTHONPATH='D:\git\quant-research\src'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONHASHSEED='20261020'
$env:PYTHONIOENCODING='utf-8'
$env:OMP_NUM_THREADS=$env:OPENBLAS_NUM_THREADS=$env:MKL_NUM_THREADS=$env:NUMEXPR_NUM_THREADS='1'
$env:TEMP=$env:TMP=$rootPath
$canonical=Join-Path (Join-Path (Join-Path $rootPath 'combined-paired-canonical') $Item) $Phase
[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($canonical))|Out-Null
$order=if($Pair%2 -eq 1){@('A','B')}else{@('B','A')}
$sealed=[Collections.Generic.List[string]]::new()
foreach($arm in $order){
    if(Test-Path -LiteralPath $canonical){throw 'Preserve the prior stage before dispatch; no overwrite or automatic retry'}
    $armRoot=Join-Path $rootPath ($Tag+'-'+$Phase+'-'+$Item+'-p'+$Pair+'-'+$arm)
    if(Test-Path -LiteralPath $armRoot){throw 'Preserve prior arm'}
    [IO.Directory]::CreateDirectory($armRoot)|Out-Null
    $arguments=@('-u','-B',$harness,('--'+$Phase+'-arm'),$arm,'--output',$canonical,
        '--protocol',(Join-Path $rootPath 'combined-stage-fixture-baseline-attempt01\protocol.json'),
        '--guard-receipt',$GuardReceipt,'--case',$Item,
        '--current-profiles',(Join-Path $rootPath 'current186-original-reader-stage-profiles'))
    if($Phase -eq 'PUBLIC'){
        if(-not $NMeasurement){throw 'A pinned successful generated N is required'}
        $arguments+=@('--N-arm-result',$NMeasurement,'--include-closure')
    }
    $watch=[Diagnostics.Stopwatch]::StartNew()
    & $python @arguments *> (Join-Path $armRoot 'command.log')
    $code=$LASTEXITCODE
    $watch.Stop()
    [IO.File]::WriteAllText((Join-Path $armRoot 'command-clock.json'),
        (@{wall_seconds=$watch.Elapsed.TotalSeconds;exit_code=$code;formal_PUBLIC_calls=0;
            financial_replays=0;guarded_owner_has_exited=$true;stage=$Phase;arm=$arm}|ConvertTo-Json)+[char]10,
        [Text.UTF8Encoding]::new($false))
    if($code -ne 0){Get-Content -LiteralPath (Join-Path $armRoot 'command.log') -Tail 25;throw 'Stage STOP; preserve and diagnose; no automatic retry'}
    $sealRoot=Join-Path $rootPath ($Tag+'-'+$Phase+'-'+$Item+'-p'+$Pair+'-'+$arm+'-sealed')
    $watch=[Diagnostics.Stopwatch]::StartNew()
    & $python -u -B $harness --seal-phase $Phase --phase-input $canonical --phase-measurement (Join-Path $canonical 'result.json') --output $sealRoot *> (Join-Path $armRoot 'seal.log')
    $code=$LASTEXITCODE
    $watch.Stop()
    [IO.File]::WriteAllText((Join-Path $armRoot 'seal-command-clock.json'),
        (@{wall_seconds=$watch.Elapsed.TotalSeconds;exit_code=$code;scope='post-owner preservation, excluded from stage speed'}|ConvertTo-Json)+[char]10,
        [Text.UTF8Encoding]::new($false))
    if($code -ne 0){Get-Content -LiteralPath (Join-Path $armRoot 'seal.log') -Tail 25;throw 'Preservation STOP; no next arm'}
    $sealed.Add((Join-Path $sealRoot 'result.json'))
    Write-Output ('completed '+$Phase+' '+$Item+' '+$arm+'; all originals preserved')
}
$comparison=Join-Path $rootPath ($Tag+'-'+$Phase+'-'+$Item+'-p'+$Pair+'-comparison')
& $python -u -B $harness --compare-phase @($sealed.ToArray()) --output $comparison
if($LASTEXITCODE -ne 0){throw 'Full-field pair comparison STOP'}
Write-Output ('Pair exact; three complete interleaved pairs are required for admission: '+$comparison)
