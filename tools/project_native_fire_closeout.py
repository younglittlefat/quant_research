"""Project a completed FIRE batch's original receipts; never write a ledger.

All counts come from verified native receipts. Financial books and successful
accounts are neither calculated nor changed here. Large proof indexes stay NAS.
"""
import argparse
import csv
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re


def read(path):
    return json.loads(Path(path).read_bytes().decode('utf-8-sig'))


def reference(path):
    path = Path(path)
    data = path.read_bytes()
    return dict(path=str(path), sha256=hashlib.sha256(data).hexdigest(),
                bytes=len(data))


def checked(ref):
    actual = reference(ref['path'])
    assert all(actual[key] == value for key, value in ref.items())
    return read(ref['path'])


def save(path, value):
    path = Path(path)
    data = (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf8')
    if path.exists():
        assert path.read_bytes() == data, 'Different immutable projection: ' + str(path)
        return reference(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return reference(path)


def instant(value):
    value = re.sub(r'(\.\d{6})\d+(?=[+-]\d\d:\d\d$)', r'\1',
                   value.replace('Z', '+00:00'))
    return datetime.fromisoformat(value)


def maximum(rows, key):
    values = [row[key] for row in rows if row.get(key) is not None]
    return max(values) if values else None


def sampled_mean(rows, key):
    values = [row[key] for row in rows if row.get(key) is not None]
    return sum(values)/len(values) if values else None


def project(args):
    prefix = args.prefix
    batch = prefix.name.removeprefix('batch')
    root = prefix.parent
    mnroot = prefix.with_name(prefix.name + '-M-N')
    publicroot = prefix.with_name(prefix.name + '-PUBLIC')
    reviewroot = prefix.with_name(prefix.name + '-Root-review')
    output = args.output_root or prefix.with_name(prefix.name + '-closeout')
    state_path = args.status
    state_bytes = state_path.read_bytes()
    state = read(state_path)
    public_end = read(publicroot.with_name(publicroot.name + '-owner-control') / 'owner-end.json')
    assert public_end['status'] == 'completed'
    result = read(publicroot / 'result.json')
    assert result['status'] == 'passed_original_FIRE_batch_PUBLIC_and_native'
    native = checked(result['native_ref'])
    public = checked(result['PUBLIC_ref'])
    assert native['status'] == 'passed_original_batch_native_closure_checks'
    assert public['status'] == checked(public['archive_ref'])['status'] == 'passed'
    cells = native['cells']
    count = len(cells)
    assert count == native['newly_closed'] == public['closed'] == result['formal_closed_cells']
    assert all(not row['already_in_prior_index'] for row in cells)
    assert native['prior_closure_index_ref'] == state['closure_index_ref']
    outer = read(mnroot / 'result.json')
    computed = checked(outer['M_N_result_ref'])
    assert len(computed['records']) == count
    assert args.planned == count + len(computed['failures'])
    ceiling = state['execution']['admitted_worker_ceiling']
    assert ceiling in (3, 5), 'Unknown admitted ceiling; preserve the receipts'
    configured_workers = checked(read(mnroot/'owner-input-ref.json'))['max_workers']
    assert 1 <= configured_workers <= ceiling
    assert not computed['failures'], 'Classify per-cell STOP evidence before changing remaining-workload categories'
    failures = [checked(row['failure_ref']) for row in computed['failures']]
    execution_failures = sum(row.get('stage') in ('M', 'N') for row in failures)
    unknown_failures = sum(row.get('stage') not in ('M','N','prepare_contract','prepare_pool')
        and not any(part in str(entry['failure_ref']['path']) for part in ('prepare_contract','prepare_pool'))
        for row,entry in zip(failures,computed['failures']))
    assert unknown_failures == 0, 'Classify unknown STOP before projecting'
    assert not any(row['normal_sample'] for row in cells), 'Handle normal qualification explicitly'
    authority_ref = reference(reviewroot / 'authority.json')
    authority = checked(authority_ref)
    assert authority['M_N_result_ref'] == outer['M_N_result_ref']
    assert authority['actual_Root_all_summaries_and_exceptions_reviewed'] is True
    assert {row['item'] for row in authority['economic_reviews']} == {row['item'] for row in cells}
    old_index = checked(state['closure_index_ref'])
    fire = checked(old_index['latest_lane_closure_indexes']['FIRE'])
    prior_rows = fire['historical_native_closures']
    prior_keys = {row['cell_key'] for row in prior_rows}
    new_keys = {row['cell_key'] for row in cells}
    assert len(prior_keys) == fire['closed'] == state['lanes']['FIRE']['closed']
    assert len(new_keys) == count and not prior_keys & new_keys
    prior = save(output / 'prior-status.json', state)
    new_fire = dict(schema=fire['schema'],
        historical_native_closures=prior_rows + cells,
        prior_closure_index_ref=old_index['latest_lane_closure_indexes']['FIRE'],
        latest_native_ref=result['native_ref'], closed=fire['closed'] + count)
    fire_ref = save(output / 'FIRE-closure-index.json', new_fire)
    report_relative = args.report.as_posix()
    for target in (state['lanes']['FIRE'], state['machine_verified_closure']['FIRE']):
        target['closed'] += count
        target['remaining'] -= count
        if 'confirmed' in target:
            target['confirmed'] = target['closed']
    state['confirmed'] += count
    state['remaining'] -= count
    state['machine_verified_closure'].update(global_closed=state['confirmed'],
        global_remaining=state['remaining'], report=report_relative)
    index = deepcopy(old_index)
    index.update(previous_closure_index_ref=state['closure_index_ref'],
        prior_projection_ref=prior, machine_verified_closure=deepcopy(state['machine_verified_closure']),
        new_native_closures=cells, latest_batch_ref=result['native_ref'])
    index['latest_lane_closure_indexes']['FIRE'] = fire_ref
    index_ref = save(output / 'closure-index-native-bound.json', index)
    mnlaunch = read(prefix.with_name(prefix.name + '-M-N-launch.json'))
    publaunch = read(prefix.with_name(prefix.name + '-PUBLIC-launch.json'))
    launch_time = lambda launch: instant(launch.get('launched_at', launch['birth_utc']))
    start, pubstart = launch_time(mnlaunch), launch_time(publaunch)
    mnend = instant(read(mnroot.with_name(mnroot.name + '-owner-control') / 'owner-end.json')['ended_at'])
    end = instant(public_end['ended_at'])
    compute = Path(outer['M_N_result_ref']['path']).parent
    preparation_parts = {}
    phase_root = mnroot
    if outer.get('cached_binding_result_ref'):
        binding = checked(outer['cached_binding_result_ref'])
        assert binding['status'] == 'passed_original_FIRE_cached_runtime_binding_chain'
        phase_root = mnroot/'first-batch'
        for name in ('prepare_runtime_binding', 'install_runtime_binding'):
            preparation_parts[name] = read(mnroot/name/'phase-clock.json')['wall_seconds']
    contract_receipt = None
    preparation_dispatch_gap = None
    if 'family_binding_result_ref' in outer:
        binding = checked(outer['family_binding_result_ref'])
        assert binding['status'] == 'passed_FIRE_execution_family_binding'
        contract_root = Path(outer['contract_ref']['path']).parents[1]
        contract_result = read(contract_root/'result.json')
        assert contract_result['stage_result_ref'] == outer['contract_ref']
        contract_launch = read(contract_root.with_name(contract_root.name+'-launch.json'))
        start = launch_time(contract_launch)
        contract_end = read(contract_root.with_name(contract_root.name+'-owner-control')/'owner-end.json')
        assert contract_end['status'] == 'completed'
        preparation_dispatch_gap = (launch_time(mnlaunch)-instant(contract_end['ended_at'])).total_seconds()
        assert preparation_dispatch_gap >= 0
        contract_receipt = checked(contract_result['production_receipt_ref'])
        preparation_parts['contract_stage'] = checked(outer['contract_ref'])['wall_seconds']
        for phase in ('prepare_family', 'install_family'):
            preparation_parts[phase] = read(mnroot/phase/'phase-clock.json')['wall_seconds']
        preparation_parts['retained_preparation_read'] = read(mnroot/'first-batch/retained-preparation.json')['wall_seconds']
    else:
        for phase in ('prepare_contract', 'prepare_pool'):
            preparation_parts[phase] = read(phase_root/phase/'phase-clock.json')['wall_seconds']
    clocks = lambda name: sum(read(compute/'items'/row['item']/name)['wall_seconds']
                              for row in computed['records'])
    nclock = compute/'N-batch-clock.json'
    seconds = dict(preparation=sum(preparation_parts.values()),
        M=clocks('M-clock.json'), N=read(nclock)['wall_seconds'] if nclock.exists() else clocks('N-clock.json'),
        M_archive_readback=read(compute/'M-readback-clock.json')['wall_seconds'],
        PUBLIC=read(publicroot/'publish_batch/phase-clock.json')['wall_seconds'],
        closure=native['wall_seconds'], Root_review_and_dispatch=(pubstart-mnend).total_seconds(),
        whole_batch=(end-start).total_seconds(), M_N_owner=outer['owner_wall_seconds'])
    if outer.get('cached_binding_result_ref'):
        seconds['one_time_runtime_binding'] = sum(preparation_parts[name] for name in
            ('prepare_runtime_binding', 'install_runtime_binding'))
    if preparation_dispatch_gap is not None:
        seconds['preparation_to_M_owner_Root_dispatch'] = preparation_dispatch_gap
    timing_ref = save(output/'phase-clocks.json', dict(
        schema='native_FIRE_measured_phase_clocks_v1', seconds=seconds,
        preparation_parts=preparation_parts,
        start_time=start.isoformat(),
        launch_clock_basis='Recorded launched_at, or OS process birth where launched_at was not recorded; original launch files unchanged.',
        whole_timing_complete=True, phase_timing_complete=False,
        N_scope='Full parallel N batch span' if nclock.exists() else 'Sum of original serial N clocks',
        scope='Production preparation owner start through PUBLIC completion; family admission included when applicable; wrapper/cache/packet residual unassigned.'))
    telemetry = root/('resource-batch'+batch)
    samples = [json.loads(line) for line in (telemetry/'samples.jsonl').read_bytes().splitlines() if line.strip()]
    samples = [row for row in samples if start <= instant(row['utc']) <= end]
    assert samples
    meta = read(telemetry/'metadata.json')
    peaks = read(telemetry/'end.json').get('process_peaks') or samples[-1]['process_peaks']
    workers = [row for row in peaks if row['role'] == 'python_worker' and instant(row['birth_utc']) >= start]
    owners = [row for row in peaks if row['role'] == 'owner' and row['pid'] in (mnlaunch['pid'], publaunch['pid'])]
    assert workers and owners
    worker_peak = max(max(row['peak_working_set_bytes'], row['peak_paged_memory_bytes']) for row in workers)
    available = min(row['interval_min_available_bytes'] for row in samples)
    events = [json.loads(line) for line in (compute/'resource-dispatch-events.jsonl').read_bytes().splitlines() if line.strip()]
    connections = dict(M_N_parent=checked(outer['production_receipt_ref'])['central_connections'],
        PUBLIC_native_parent=checked(result['production_receipt_ref'])['central_connections'])
    if contract_receipt is not None:
        connections['contract_parent'] = contract_receipt['central_connections']
    connections['sum_not_simultaneous'] = sum(row['connections'] for row in connections.values())
    connections['scope'] = 'Listed parent instances only; independent worker connections excluded; not simultaneous sockets. Resource owner peaks cover M/N and PUBLIC owners only.'
    full_samples = [row for row in samples if not row.get('final_partial_interval')]
    assert full_samples, 'No complete resource sample'
    last = full_samples[-1]
    resources = dict(schema='native_batch_resource_summary_v1',
        scope='Production launch through PUBLIC completion; sampled.', logical_processors=meta['logical_processors'],
        total_memory_bytes=meta['total_memory_bytes'], samples=len(samples),
        sampled_min_available_bytes=available, sampled_min_available_fraction=available/meta['total_memory_bytes'],
        cpu_mean_pct=sampled_mean(samples, 'interval_cpu_mean_pct'),
        cpu_samples_available=sum(row.get('interval_cpu_mean_pct') is not None for row in samples),
        cpu_samples_missing=sum(row.get('interval_cpu_mean_pct') is None for row in samples),
        cpu_mean_scope='Mean of available sampled intervals; missing samples remain unknown, never zero.',
        cpu_peak_pct=maximum(samples,'interval_cpu_peak_pct'),
        external_5min_last_cpu_cores=last['external_cpu_mean_cores'],
        external_5min_last_working_set_bytes=last['external_working_set_mean_bytes'],
        night_5min_last_cpu_cores=last['night_cpu_mean_cores'],
        night_5min_last_working_set_bytes=last['night_working_set_mean_bytes'],
        night_scope='Path/command proxy may be incomplete; null means unidentified.',
        max_sampled_concurrent_workers=maximum(samples,'observed_python_workers'),
        worker_peak_bytes_for_formula=worker_peak, worker_peaks=workers, owner_peaks=owners,
        owner_peak_bytes=max(max(row['peak_working_set_bytes'],row['peak_paged_memory_bytes']) for row in owners),
        system_TCP_peak=maximum(samples,'interval_peak_tcp'),
        system_mysql_established_peak=maximum(samples,'interval_peak_mysql_system'),
        owner_tree_mysql_established_peak=maximum(samples,'sampled_owner_mysql_established'),
        parent_CentralStore_connections=connections,
        dispatch_cap_counts=dict(Counter(str(row['cap']) for row in events if 'cap' in row)),
        downshifts=[row for row in events if row['event'] == 'downshift'],
        dispatch_memory_margin_bytes=available-worker_peak-meta['total_memory_bytes']*.20,
        current_admitted_max_workers=ceiling, configured_M_workers=configured_workers,
        N_workers=2 if nclock.exists() else 1,
        samples_ref=reference(telemetry/'samples.jsonl'), process_peaks_ref=reference(telemetry/'end.json'),
        limitations='2s memory/CPU/TCP,5s process,15s database samples; working sets may share memory. Configured ceiling is not sampled active workers; this is a production measurement, not paired A/B.')
    resource_ref = save(output/'resource-summary.json', resources)
    work = checked(outer['M_workload_ref'])
    baseline = state['resources']['baseline_comparison_ref']
    if args.baseline_report:
        old = read(args.baseline_report)
        old_work = checked(old['M_normalization'])
        old_resources = checked(old['resource_ref'])
        assert old['blocked'] == 0 and old['closed'] == count
        old_native = checked(old['native_ref'])
        assert {row['cohort'] for row in [*cells, *old_native['cells']]} == {'cash_start_2025'}
        assert work['newly_computed_NI_days'] == 243*work['newly_computed_NI']
        assert old_work['newly_computed_NI_days'] == 243*old_work['newly_computed_NI']
        baseline = save(output/'same-class-worker-baseline.json', dict(
            schema='native_FIRE_adjacent_batch_timing_comparison_v1',
            baseline_ref=reference(args.baseline_report), current_timing_ref=timing_ref,
            baseline_workers=old_resources.get('configured_M_workers', old_resources.get('current_admitted_max_workers')),
            current_workers=configured_workers, baseline_seconds=old['seconds'], current_seconds=seconds,
            ratios_current_over_baseline={key:seconds[key]/old['seconds'][key]
                for key in ('M','N','whole_batch')},
            baseline_new_NI_days=old_work['newly_computed_NI_days'], current_new_NI_days=work['newly_computed_NI_days'],
            normalized_M_ratio=work['M_seconds_per_new_NI_day']/old_work['M_seconds_per_new_NI_day'],
            baseline_resource_ref=old['resource_ref'], current_resource_ref=resource_ref,
            scope='FIRE ordinary cash_start_2025, 243 sessions, same account-role contract; adjacent different candidates.',
            limitations='Not paired A/B or a causal worker-count estimate. Source, cache mix, external load and one-time binding differ; all actual time remains included.'))
    milestone = dict(schema='Root_FIRE_batch_closure_milestone_v1', author='/root', batch='FIRE-'+batch,
        Source=native['source_version'], planned=args.planned, closed=count, blocked=len(computed['failures']),
        execution_failures=execution_failures, global_closed=state['confirmed'], remaining=state['remaining'],
        qualification='Descriptive-limited closure;zero scientific promotions.',
        native_ref=result['native_ref'], PUBLIC_ref=result['PUBLIC_ref'], Root_authority_ref=authority_ref,
        Root_read_observations_ref=reference(reviewroot/'observations.json'),
        Root_full_sample_ref=reference(reviewroot/'full-review-read-receipt.json'),
        FIRE_closure_index_ref=fire_ref, closure_index_ref=index_ref, timing_ref=timing_ref,
        seconds=seconds, M_normalization=outer['M_workload_ref'], resource_ref=resource_ref,
        baseline_comparison_ref=baseline, prior_status_ref=prior,
        UTC=end.isoformat(), projection_entry_ref=reference(__file__),
        limitations='Actual original PUBLIC/archive/native checks and Root review; not a3/6 or parallel-N speed claim.')
    if args.prior_incident:
        milestone['prior_preparation_incident_ref'] = reference(args.prior_incident)
    save(output/'milestone.json', milestone)
    save(args.report, milestone)
    state.update(closure_index_ref=index_ref, research_state='FIRE_Source'+str(native['source_version'])+'_batch'+batch+'_closed',
        last_milestone='FIRE'+batch+':'+str(count)+' descriptive closures.', last_updated_at=milestone['UTC'])
    state['execution']['batches_since_full_check'] += 1
    state['qualification']['descriptive_limited_closed'] += count
    state['lane_workloads']['FIRE']['requires_new_M'] -= count
    state['remaining_workload']['requires_new_M'] -= count
    state['round13']['next_action'] = 'Continue prepared FIRE batches; cumulative check at lane end.'
    state['failure_counts'] = dict(current_batch=dict(scope='FIRE'+batch+' production',
        execution_failures=execution_failures, STOP_cells=len(computed['failures']), successful_N=count), details=report_relative)
    state['last_batch'] = dict(id='FIRE-'+batch, cells=args.planned, closed=count, blocked=len(computed['failures']),
        seconds={key:round(value,3) for key,value in seconds.items()},
        M_workload=dict(new_NI=work['newly_computed_NI'],requested_NI=work['distinct_requested_NI'],
            new_NI_days=work['newly_computed_NI_days'],logical_NI_days=work['logical_requested_NI_days'],
            seconds_per_logical_NI_day=seconds['M']/work['logical_requested_NI_days'],
            seconds_per_new_NI_day=work['M_seconds_per_new_NI_day']),
        whole_timing_complete=True,phase_timing_complete=False,timing_ref=timing_ref,report=report_relative)
    state['resources'] = dict(scope='FIRE'+batch+' production;sampled',logical_processors=meta['logical_processors'],
        total_memory_bytes=meta['total_memory_bytes'],min_available_bytes=available,
        cpu_mean_pct=round(resources['cpu_mean_pct'],2) if resources['cpu_mean_pct'] is not None else None,
        cpu_peak_pct=round(resources['cpu_peak_pct'],2) if resources['cpu_peak_pct'] is not None else None,
        cpu_missing_samples=resources['cpu_samples_missing'],
        external_5min_cpu_cores=last['external_cpu_mean_cores'],external_5min_memory_bytes=last['external_working_set_mean_bytes'],
        night_cpu_cores=last['night_cpu_mean_cores'],night_memory_bytes=last['night_working_set_mean_bytes'],
        owner_peak_bytes=resources['owner_peak_bytes'],worker_peak_bytes=worker_peak,
        observed_workers=resources['max_sampled_concurrent_workers'],
        dispatch_memory_margin_bytes=resources['dispatch_memory_margin_bytes'],
        TCP_peak=resources['system_TCP_peak'],mysql_peak_system=resources['system_mysql_established_peak'],
        mysql_peak_owner=resources['owner_tree_mysql_established_peak'],parent_connections=connections['sum_not_simultaneous'],
        ref=resource_ref,baseline_comparison_ref=baseline)
    assert state['confirmed']+state['remaining'] == 3840
    assert sum(state['remaining_workload'][key] for key in ('requires_new_M','evidence_blocked','NAS_recoverable')) == state['remaining']
    assert sum(state['machine_verified_closure'][lane]['closed'] for lane in ('AER','FIRE','trend','stocks','FSTA')) == state['confirmed']
    data = json.dumps(state,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf8')
    assert len(data) < 10000 and state_path.read_bytes() == state_bytes
    csv_path = args.report.parent/'batch-timings.csv'
    csv_exists = csv_path.exists()
    fields = ['batch','cells','closed','blocked','preparation_seconds','M_seconds','N_seconds',
        'PUBLIC_seconds','closure_seconds','whole_seconds','recovery_seconds','M_workers','N_workers',
        'worker_peak_bytes','min_available_bytes','CPU_mean_pct','global_closed','remaining']
    if csv_exists:
        with csv_path.open(encoding='utf8',newline='') as stream:
            old_csv = list(csv.DictReader(stream))
        assert not any(row['batch'] == 'FIRE-'+batch for row in old_csv), 'Batch already in timing CSV'
    state_path.write_bytes(data)
    with csv_path.open('a',encoding='utf8',newline='') as stream:
        writer = csv.writer(stream)
        if not csv_exists:
            writer.writerow(fields)
        writer.writerow(['FIRE-'+batch,args.planned,count,len(computed['failures']),seconds['preparation'],
            seconds['M'],seconds['N'],seconds['PUBLIC'],seconds['closure'],seconds['whole_batch'],'',
            configured_workers,resources['N_workers'],worker_peak,available,resources['cpu_mean_pct'],
            state['confirmed'],state['remaining']])
    if args.milestone:
        with args.readme.open('a',encoding='utf8') as output_stream:
            output_stream.write('\n'+milestone['UTC'][:10]+' FIRE'+batch+'：'+str(count)+'格描述性闭合，累计'+str(state['confirmed'])+'/3840；阶段、NI工作量与资源原件见 '+args.report.name+'；0科学晋升。\n')
    print(json.dumps(dict(closed=state['confirmed'],remaining=state['remaining'],seconds=seconds,
        worker_peak_GiB=worker_peak/2**30,min_available_GiB=available/2**30,
        cpu_mean_pct=resources['cpu_mean_pct'],workers=resources['max_sampled_concurrent_workers'],
        parent_connections=connections['sum_not_simultaneous'],status_bytes=len(data)),ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefix',type=Path,required=True)
    parser.add_argument('--planned',type=int,required=True)
    parser.add_argument('--status',type=Path,default=Path('reports/native-period-status.json'))
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--baseline-report',type=Path,help='Completed same-size ordinary FIRE cash2025 batch for an explicitly unpaired timing comparison')
    parser.add_argument('--output-root',type=Path,help='Independent NAS output for saved-receipt projection checks')
    parser.add_argument('--readme',type=Path,default=Path('reports/round13-production-integration-20261021/README.md'))
    parser.add_argument('--prior-incident',type=Path)
    parser.add_argument('--milestone',action='store_true',help='Append README only for a milestone or incident')
    project(parser.parse_args())
