param(
    [Parameter(Mandatory)][string]$ActualPathsJSON,
    [Parameter(Mandatory)][string]$OutNAS
)
$ErrorActionPreference='Stop'
if(-not $OutNAS.StartsWith('\\') -or (Test-Path -LiteralPath $OutNAS)){throw 'Fresh NAS output only'}
$map=Get-Content -LiteralPath $ActualPathsJSON -Raw|ConvertFrom-Json -AsHashtable
$workspace=[IO.Path]::GetFullPath($map.workspace).TrimEnd('\')
$rootPrefix=$workspace+'\'
$runtimeKeys=@('native','registry','execution','pool','helper','stock_entry','stock_test','stock_template')
if(@($map.runtime_paths.Keys).Count -ne 8 -or @($runtimeKeys|Where-Object{-not $map.runtime_paths.ContainsKey($_)}).Count){throw 'Exactly8 runtime path keys required'}
function GetActualInstalledTaskRef([string]$Declared){
    $full=if([IO.Path]::IsPathRooted($Declared)){[IO.Path]::GetFullPath($Declared)}else{[IO.Path]::GetFullPath((Join-Path $workspace $Declared))}
    if(-not $full.StartsWith($rootPrefix,[StringComparison]::OrdinalIgnoreCase)){throw ('Not an installed Main path: '+$full)}
    $file=Get-Item -LiteralPath $full -Force
    if($file.PSIsContainer){throw 'Installed source must be a regular file'}
    $node=$file
    while($null -ne $node){
        if(($node.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0){throw ('No installed runtime symlink/junction substitute: '+$node.FullName)}
        if($node.FullName.TrimEnd('\') -ieq $workspace){break}
        $node=if($node -is [IO.FileInfo]){$node.Directory}else{$node.Parent}
    }
    [ordered]@{path=$full;sha256=(Get-FileHash -LiteralPath $full -Algorithm SHA256).Hash.ToLower();bytes=[long]$file.Length}
}
$runtime=[ordered]@{}
foreach($key in $runtimeKeys){$runtime[$key]=GetActualInstalledTaskRef $map.runtime_paths[$key]}
$registryExpected=Join-Path (Split-Path $runtime.native.path -Parent) 'native_execution_rule_profiles.json'
if($runtime.registry.path -ine $registryExpected){throw 'Actual native adjacent registry must match runtime manifest'}
$constant=[regex]::Match([IO.File]::ReadAllText($runtime.native.path),'(?m)^REGISTRY_SHA\s*=\s*["'']([0-9a-f]{64})["'']')
if(-not $constant.Success -or $constant.Groups[1].Value -cne $runtime.registry.sha256){throw 'REGISTRY_SHA is not actual installed registry SHA; finish one-time metadata/hash correction before freeze14'}
$code=[ordered]@{
    bridge=(GetActualInstalledTaskRef $map.case14_paths.bridge)
    harness=(GetActualInstalledTaskRef $map.case14_paths.harness)
    rules=$runtime.native
    registry=$runtime.registry
}
$launcher=GetActualInstalledTaskRef $map.case14_paths.launcher
$projectionDriver=GetActualInstalledTaskRef $map.projection_driver_path
New-Item -ItemType Directory -Path $OutNAS -ErrorAction Stop|Out-Null
function SaveInstalledTaskJSON([string]$Name,$Value){
    $p=Join-Path $OutNAS $Name
    if(Test-Path -LiteralPath $p){throw 'Immutable manifest already exists'}
    [IO.File]::WriteAllText($p,($Value|ConvertTo-Json -Depth 12),[Text.UTF8Encoding]::new($false))
    [ordered]@{path=$p;sha256=(Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLower();bytes=(Get-Item -LiteralPath $p).Length}
}
$runtimeRef=SaveInstalledTaskJSON 'installed-runtime-manifest.json' $runtime
$codeRef=SaveInstalledTaskJSON 'case14-effective-code-pins.json' $code
SaveInstalledTaskJSON 'installed-byte-inventory.json' ([ordered]@{
    schema='Root_actual_installed_Main_small_code_byte_inventory_v1'
    installed_runtime_manifest_ref=$runtimeRef
    case14_effective_code_pins_ref=$codeRef
    case14_launcher_ref=$launcher
    projection_driver_ref=$projectionDriver
    normal_Python_module_identity_not_yet_tested=$true
    source_refs_generated_from_actual_Main_bytes=$true
    expected_NAS_candidate_SHA_not_used_as_actual_Main=$true
    Source_Pure_financial_research_authority=$false
    Python_compile_prepare_replay_started=$false
})|ConvertTo-Json -Depth 6