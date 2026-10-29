param(
    [Parameter(Mandatory=$true)][string]$BatchPrefix,
    [Parameter(Mandatory=$true)][string]$OutputRoot,
    [int]$SampleSeconds = 2,
    [int]$ProcessSeconds = 5,
    [int]$DatabaseOwnerSeconds = 15,
    [int]$TCPOwnerSeconds = 60
)

# Read-only measurement only.  It never blocks an owner, scans for a guard,
# changes another process, or connects to the database.  JSONL is on NAS.
$ErrorActionPreference = 'Stop'
if ($SampleSeconds -lt 1 -or $ProcessSeconds -lt $SampleSeconds -or $DatabaseOwnerSeconds -lt $ProcessSeconds) { throw 'Invalid measurement interval' }
if (-not $OutputRoot.StartsWith('\\fnos\backtesting_archive\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Measurement output must be on the research NAS' }
if (Test-Path -LiteralPath $OutputRoot) { throw 'Measurement output already exists' }
New-Item -ItemType Directory -Path $OutputRoot | Out-Null

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class NativeResourceObservation {
    [StructLayout(LayoutKind.Sequential)] public struct FileTime { public UInt32 low; public UInt32 high; public UInt64 Value { get { return ((UInt64)high << 32) | low; } } }
    [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Auto)] public class MemoryStatus {
        public UInt32 length = (UInt32)Marshal.SizeOf(typeof(MemoryStatus));
        public UInt32 load; public UInt64 total; public UInt64 available;
        public UInt64 totalPage; public UInt64 availablePage; public UInt64 totalVirtual;
        public UInt64 availableVirtual; public UInt64 availableExtendedVirtual;
    }
    [DllImport("kernel32.dll", SetLastError=true)] static extern bool GlobalMemoryStatusEx([In, Out] MemoryStatus m);
    [DllImport("kernel32.dll", SetLastError=true)] static extern bool GetSystemTimes(out FileTime idle, out FileTime kernel, out FileTime user);
    public static UInt64[] Memory() { var m = new MemoryStatus(); if (!GlobalMemoryStatusEx(m)) throw new System.ComponentModel.Win32Exception(); return new UInt64[]{m.total,m.available}; }
    public static UInt64[] Times() { FileTime i,k,u; if (!GetSystemTimes(out i,out k,out u)) throw new System.ComponentModel.Win32Exception(); return new UInt64[]{i.Value,k.Value,u.Value}; }
}
'@

$memory = [NativeResourceObservation]::Memory()
$ips = @()
$mysqlPort = if ($env:MYSQL_PORT) { [int]$env:MYSQL_PORT } else { 3306 }
if ($env:MYSQL_HOST) { try { $ips = @([Net.Dns]::GetHostAddresses($env:MYSQL_HOST) | ForEach-Object { $_.ToString() }) } catch {} }
$metadata = [ordered]@{
    schema='native_resource_observation_v1'; started_utc=[DateTimeOffset]::UtcNow.ToString('o')
    batch_prefix=$BatchPrefix; logical_processors=[Environment]::ProcessorCount; total_memory_bytes=$memory[0]
    memory_cpu_tcp_interval_seconds=$SampleSeconds; process_interval_seconds=$ProcessSeconds
    database_owner_interval_seconds=$DatabaseOwnerSeconds; mysql_port=$mysqlPort
    mysql_host_resolved=($ips.Count -gt 0); interpretation='All peaks/minima are sampled; processes shorter than the process interval may be missed. Process working sets can share memory.'
    external_scope='All accessible processes other than the currently identified owner tree and this monitor; descendant links require a child birth no earlier than its observed parent. Unreadable or reparented processes may remain in the external aggregate; no commands or credentials are recorded.'
    night_walker_scope='Python or named night-walker executables with a night_walker/ultralytics-main command or path, plus birth-checked observed descendants; group proxy may be incomplete.'
    owner_db_scope='Established TCP connections to configured MySQL host/port attributed to sampled owner tree; sampled peak, not total connections opened.'
    no_guard_or_process_mutation=$true; script_sha256=(Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash.ToLowerInvariant()
}
$metadata | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $OutputRoot 'metadata.json') -Encoding utf8
Copy-Item -LiteralPath $PSCommandPath -Destination (Join-Path $OutputRoot 'executed-measure-native-resources.ps1')
$writer = [IO.StreamWriter]::new((Join-Path $OutputRoot 'samples.jsonl'), $false, [Text.UTF8Encoding]::new($false))
$writer.AutoFlush = $true
$lastTimes = [NativeResourceObservation]::Times(); $lastAt = [DateTimeOffset]::UtcNow
$lastProcessAt = $null; $nextProcess = $lastAt; $nextDatabase = $lastAt
$previousProcesses = @{}; $externalWindows = [Collections.Generic.List[object]]::new()
$peaks = @{}; $ownerIds = @{}; $intervalMin = $memory[1]; $intervalTcpMax = 0; $intervalDbMax = 0
$cpuBusySeconds = 0.0; $cpuTimeSeconds = 0.0; $cpuPeakPct = 0.0; $dbOwnerMax = $null; $sampleCount = 0
$start = [DateTimeOffset]::UtcNow; $failure = $null
$nextTcpOwners=$start; $tcpOwnerPeak=0; $tcpAlertRecorded=$false
try {
    while ($true) {
        $now=[DateTimeOffset]::UtcNow; $mem=[NativeResourceObservation]::Memory(); $times=[NativeResourceObservation]::Times()
        $seconds=($now-$lastAt).TotalSeconds
        $totalDelta=([double]$times[1]-[double]$lastTimes[1])+([double]$times[2]-[double]$lastTimes[2])
        $idleDelta=[double]$times[0]-[double]$lastTimes[0]
        if ($seconds -gt 0 -and $totalDelta -gt 0) { $busy=[Math]::Clamp(1.0-$idleDelta/$totalDelta,0.0,1.0); $cpuBusySeconds += $busy*$seconds; $cpuTimeSeconds += $seconds; $cpuPeakPct=[Math]::Max($cpuPeakPct,100*$busy) }
        $lastTimes=$times; $lastAt=$now; $intervalMin=[Math]::Min([double]$intervalMin,[double]$mem[1]); $sampleCount++
        $tcp=[Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpConnections()
        $intervalTcpMax=[Math]::Max($intervalTcpMax,$tcp.Count)
        if ($now -ge $nextTcpOwners -or ($tcp.Count -gt 12000 -and -not $tcpAlertRecorded)) {
            try {
                $tcpStarted=[DateTimeOffset]::UtcNow
                $owned=@(Get-NetTCPConnection -ErrorAction Stop)
                $identities=@{}
                Get-CimInstance Win32_Process -Property ProcessId,Name,ExecutablePath,CreationDate | ForEach-Object {
                    $identities[[int]$_.ProcessId]=[ordered]@{name=$_.Name;executable=$_.ExecutablePath;started_at=$_.CreationDate}
                }
                $groups=@($owned | Group-Object OwningProcess | ForEach-Object {
                    $ownerNumber=[int]$_.Name
                    [pscustomobject]@{pid=$ownerNumber;connections=$_.Count;identity=if($ownerNumber -eq 0){$null}else{$identities[$ownerNumber]};
                        states=@($_.Group|Group-Object State|ForEach-Object{@{state=$_.Name;count=$_.Count}});
                        remote_ports=@($_.Group|Group-Object RemotePort|Sort-Object Count -Descending|Select-Object -First 8|ForEach-Object{@{port=$_.Name;count=$_.Count}})}
                } | Sort-Object connections -Descending)
                $activeCount=@($owned|Where-Object {$_.State -notin @('Listen','Bound')}).Count
                $distribution=[ordered]@{utc=$now.ToString('o');all_states=$owned.Count;active_without_listen_or_bound=$activeCount;
                    fast_sample_active=$tcp.Count;query_seconds=([DateTimeOffset]::UtcNow-$tcpStarted).TotalSeconds;processes=$groups;
                    note='Read-only; PID0 TIME_WAIT cannot be attributed to a live process. Active count matches the earlier sampler scope; query times differ.'}
                $distribution|ConvertTo-Json -Depth 8 -Compress|Add-Content -LiteralPath (Join-Path $OutputRoot 'TCP-owners.jsonl') -Encoding utf8
                if (($tcp.Count -gt 12000 -or $owned.Count -gt 12000) -and -not $tcpAlertRecorded) {
                    $alertPath=Join-Path $OutputRoot 'TCP-over12000.json'
                    $distribution|ConvertTo-Json -Depth 8|Set-Content -LiteralPath $alertPath -Encoding utf8
                    $decision=Join-Path (Get-Location).Path 'reports/round13-production-integration-20261021/overnight-decisions-20261025.md'
                    Add-Content -LiteralPath $decision -Encoding utf8 -Value "`n$($now.ToString('o')) TCP超过12000：active=$($tcp.Count)，全部状态=$($owned.Count)；OwningProcess证据 $alertPath。建议用户检查主要占用者；未终止外部进程、不阻断研究。"
                    $tcpAlertRecorded=$true
                }
                $tcpOwnerPeak=[Math]::Max($tcpOwnerPeak,$owned.Count)
            } catch {
                [ordered]@{utc=$now.ToString('o');error=$_.Exception.Message}|ConvertTo-Json -Compress|Add-Content -LiteralPath (Join-Path $OutputRoot 'TCP-observation-errors.jsonl') -Encoding utf8
            }
            $nextTcpOwners=[DateTimeOffset]::UtcNow.AddSeconds($TCPOwnerSeconds)
        }
        if ($ips.Count -gt 0) { $db=@($tcp | Where-Object { $_.State -eq 'Established' -and $_.RemoteEndPoint.Port -eq $mysqlPort -and $ips -contains $_.RemoteEndPoint.Address.ToString() }).Count; $intervalDbMax=[Math]::Max($intervalDbMax,$db) }
        if ($now -ge $nextProcess) {
            $launches=@("$BatchPrefix-M-N-launch.json", "$BatchPrefix-PUBLIC-launch.json")
            $ownerIds=@{}
            foreach ($f in $launches) {
                if (-not (Test-Path -LiteralPath $f)) { continue }
                try { $l=Get-Content -Raw -LiteralPath $f | ConvertFrom-Json -AsHashtable -DateKind String; $pr=Get-Process -Id $l.pid -ErrorAction Stop; if (([DateTimeOffset]$pr.StartTime).UtcTicks -eq ([DateTimeOffset]$l.birth_utc).UtcTicks) { $ownerIds[[int]$l.pid]='owner' } } catch {}
            }
            $cim=@(Get-CimInstance Win32_Process -Property ProcessId,ParentProcessId,CreationDate,Name,CommandLine,ExecutablePath)
            $night=@{}; $processCommand=@{}; $birthTicks=@{}
            foreach ($p in $cim) {
                $processCommand[[int]$p.ProcessId]=$p.CommandLine
                if ($null -ne $p.CreationDate) { try { $birthTicks[[int]$p.ProcessId]=([DateTimeOffset]$p.CreationDate).UtcTicks } catch {} }
                $candidateExecutable = ($p.Name -match '(?i)^pythonw?(?:[0-9.]*)?\.exe$|night[_-]?walker')
                if ($candidateExecutable -and (($p.CommandLine -match '(?i)night[_-]?walker|ultralytics-main') -or ($p.ExecutablePath -match '(?i)ultralytics-main'))) { $night[[int]$p.ProcessId]=$true }
            }
            $changed=$true
            while ($changed) { $changed=$false; foreach ($p in $cim) { $id=[int]$p.ProcessId; $parent=[int]$p.ParentProcessId; if (-not $birthTicks.ContainsKey($id) -or -not $birthTicks.ContainsKey($parent) -or $birthTicks[$id] -lt $birthTicks[$parent]) { continue }; if ($ownerIds.ContainsKey($parent) -and -not $ownerIds.ContainsKey($id)) { $ownerIds[$id]='child'; $changed=$true }; if ($night.ContainsKey($parent) -and -not $night.ContainsKey($id)) { $night[$id]=$true; $changed=$true } } }
            $next=@{}; $externalCpu=0.0; $nightCpu=0.0; $externalMemory=0.0; $nightMemory=0.0; $nightCount=0; $missingCpu=0; $workerCount=0
            foreach ($pr in @(Get-Process -ErrorAction SilentlyContinue)) {
                try {
                    $id=[int]$pr.Id; $birth=([DateTimeOffset]$pr.StartTime).UtcTicks; $key="$id/$birth"
                    $secondsCpu=$pr.TotalProcessorTime.TotalSeconds; $working=[double]$pr.WorkingSet64
                    $delta=0.0
                    if ($previousProcesses.ContainsKey($key)) { $delta=[Math]::Max(0.0,$secondsCpu-$previousProcesses[$key]) }
                    elseif ($null -ne $lastProcessAt -and ([DateTimeOffset]$pr.StartTime).ToUniversalTime() -ge $lastProcessAt) { $delta=$secondsCpu }
                    $next[$key]=$secondsCpu
                    if ($ownerIds.ContainsKey($id)) {
                        $role=if ($ownerIds[$id] -eq 'owner') {'owner'} elseif (($pr.ProcessName -match '(?i)^python') -and ($processCommand[$id] -match 'multiprocessing\.spawn.*spawn_main')) {'python_worker'} elseif ($pr.ProcessName -match '(?i)^python') {'python_child_unknown'} else {'owner_child'}
                        if ($role -eq 'python_worker') { $workerCount++ }
                        $peak=[double]$pr.PeakWorkingSet64
                        if (-not $peaks.ContainsKey($key)) { $peaks[$key]=[ordered]@{pid=$id;birth_utc=([DateTimeOffset]$pr.StartTime).ToUniversalTime().ToString('o');role=$role;peak_working_set_bytes=$peak;peak_paged_memory_bytes=[double]$pr.PeakPagedMemorySize64} }
                        else { $peaks[$key].peak_working_set_bytes=[Math]::Max($peaks[$key].peak_working_set_bytes,$peak); $peaks[$key].peak_paged_memory_bytes=[Math]::Max($peaks[$key].peak_paged_memory_bytes,[double]$pr.PeakPagedMemorySize64) }
                    } elseif ($id -ne $PID) {
                        $externalCpu += $delta; $externalMemory += $working
                        if ($night.ContainsKey($id)) { $nightCpu += $delta; $nightMemory += $working; $nightCount++ }
                    }
                } catch { $missingCpu++ }
            }
            $previousProcesses=$next
            if ($null -ne $lastProcessAt) { $externalWindows.Add([pscustomobject]@{start=$lastProcessAt;end=$now;seconds=($now-$lastProcessAt).TotalSeconds;external_cpu=$externalCpu;night_cpu=$nightCpu;external_memory=$externalMemory;night_memory=$nightMemory;night_count=$nightCount}) }
            $lastProcessAt=$now
            $cutoff=$now.AddSeconds(-300)
            while ($externalWindows.Count -gt 0 -and $externalWindows[0].end -le $cutoff) { $externalWindows.RemoveAt(0) }
            $dur=0.0;$ext=0.0;$nightTotal=0.0;$extMem=0.0;$nightMem=0.0;$nightSeen=0
            foreach ($w in $externalWindows) {
                $segmentStart=if($w.start -lt $cutoff){$cutoff}else{$w.start}
                $segment=($w.end-$segmentStart).TotalSeconds; $fraction=$segment/$w.seconds
                $dur += $segment; $ext += $w.external_cpu*$fraction; $nightTotal += $w.night_cpu*$fraction
                $extMem += $w.external_memory*$segment; $nightMem += $w.night_memory*$segment
                $nightSeen=[Math]::Max($nightSeen,$w.night_count)
            }
            if ($now -ge $nextDatabase -and $ownerIds.Count -gt 0 -and $ips.Count -gt 0) {
                try { $connections=@(Get-NetTCPConnection -State Established -RemotePort $mysqlPort -ErrorAction SilentlyContinue | Where-Object { $ips -contains $_.RemoteAddress -and $ownerIds.ContainsKey([int]$_.OwningProcess) }); $dbOwnerMax=$connections.Count } catch { $dbOwnerMax=$null }
                $nextDatabase=$now.AddSeconds($DatabaseOwnerSeconds)
            }
            $row=[ordered]@{utc=$now.ToString('o');seconds_since_monitor_start=($now-$start).TotalSeconds;interval_min_available_bytes=[long]$intervalMin;interval_cpu_seconds=$cpuTimeSeconds;interval_cpu_mean_pct=if($cpuTimeSeconds -gt 0){100*$cpuBusySeconds/$cpuTimeSeconds}else{$null};interval_cpu_peak_pct=if($cpuTimeSeconds -gt 0){$cpuPeakPct}else{$null};interval_peak_tcp=$intervalTcpMax;interval_peak_mysql_system=if($ips.Count -gt 0){$intervalDbMax}else{$null};sampled_owner_mysql_established=$dbOwnerMax;observed_owner_count=@($ownerIds.Values|Where-Object{$_ -eq 'owner'}).Count;observed_python_workers=$workerCount;external_window_seconds=$dur;external_cpu_mean_cores=if($dur -ge 299.9){$ext/$dur}else{$null};external_working_set_mean_bytes=if($dur -ge 299.9){$extMem/$dur}else{$null};night_cpu_mean_cores=if($dur -ge 299.9 -and $nightSeen -gt 0){$nightTotal/$dur}else{$null};night_working_set_mean_bytes=if($dur -ge 299.9 -and $nightSeen -gt 0){$nightMem/$dur}else{$null};night_matching_processes=$nightCount;night_seen_in_window=$nightSeen;unreadable_processes=$missingCpu;process_peaks=@($peaks.Values)}
            $writer.WriteLine(($row | ConvertTo-Json -Depth 9 -Compress))
            $intervalMin=$mem[1];$intervalTcpMax=0;$intervalDbMax=0;$cpuBusySeconds=0.0;$cpuTimeSeconds=0.0;$cpuPeakPct=0.0;$dbOwnerMax=$null;$nextProcess=$now.AddSeconds($ProcessSeconds)
        }
        $end="$BatchPrefix-PUBLIC-owner-control/owner-end.json"
        if ((Test-Path -LiteralPath $end) -or (Test-Path -LiteralPath (Join-Path $OutputRoot 'STOP-MONITOR'))) {
            if ($cpuTimeSeconds -gt 0) {
                $tail=[ordered]@{utc=$now.ToString('o');seconds_since_monitor_start=($now-$start).TotalSeconds;final_partial_interval=$true;interval_min_available_bytes=[long]$intervalMin;interval_cpu_seconds=$cpuTimeSeconds;interval_cpu_mean_pct=100*$cpuBusySeconds/$cpuTimeSeconds;interval_cpu_peak_pct=$cpuPeakPct;interval_peak_tcp=$intervalTcpMax;interval_peak_mysql_system=if($ips.Count -gt 0){$intervalDbMax}else{$null};process_peaks=@($peaks.Values)}
                $writer.WriteLine(($tail | ConvertTo-Json -Depth 9 -Compress))
            }
            break
        }
        Start-Sleep -Seconds $SampleSeconds
    }
} catch {
    $failure=$_.Exception.Message
    throw
} finally {
    $writer.Dispose()
    [ordered]@{ended_utc=[DateTimeOffset]::UtcNow.ToString('o');status=if($failure){'STOP'}else{'completed'};error=$failure;samples=$sampleCount;process_peaks=@($peaks.Values);note='Sampled measurement only; consult samples.jsonl for per-interval and five-minute observations.'} | ConvertTo-Json -Depth 9 | Set-Content -LiteralPath (Join-Path $OutputRoot 'end.json') -Encoding utf8
}
