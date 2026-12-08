"""P6. Rebind frozen R89 decisions to an engineering trial, run and compare all eight books."""
import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys
from threading import Event, Thread

import pandas as pd
import ctypes
import subprocess
from quant_research_signal_runtime.observation import ProcessMemory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ops.backtest_service.admit_research_orders import prepare, store_for
from ops.backtest_service.service_client import ServiceClient
from quant_research.adapters.storage import ResearchTiming
from quant_research_backtest_service.admission import publish_once
from quant_research_backtest_service.protocol import canonical_bytes

SOURCE = ROOT / 'artifacts/research-sessions/research-e8b8482bc16e41d2b8b3aeb6c739cd0b'
TABLES = {n + '.parquet' for n in ('daily_account','daily_equity','positions','fills','targets',
                                   'decisions','corporate_actions','execution_contract')}


def read(path):
    return json.loads(path.read_bytes())


def scoped_study(path, store, task, cohort, purpose=None, parent_dir=None):
    def pin(value):
        raw = canonical_bytes(value)
        key = sha256(raw).hexdigest()
        dest = path / key
        publish_once(dest, raw)
        obj = store.stage_object(dest, key)
        store.register_objects([obj])
        store.resolve_many([key], expected_sizes={key: len(raw)})
        return dict(sha256=key, bytes=len(raw))
    def load(ref):
        return read(store.resolve_many([ref['sha256']],expected_sizes={ref['sha256']:ref['bytes']})[ref['sha256']])
    frozen = load(read(SOURCE / 'phase2b-studies/studies.json')[cohort])
    strategy = load(frozen['strategy_ref'])
    protocol = load(strategy['protocol_ref'])
    proto = pin(dict(protocol,task_id=task))
    definition = pin(dict(strategy, protocol_ref=proto))
    if purpose is None:
        return pin(dict(frozen, task_id=task, strategy_ref=definition,
                        source_execution=dict(frozen['source_execution'],definition_ref=definition)))
    companion = SOURCE/'phase2b-companions'/purpose/cohort
    original = read(companion/'study.json')
    companion_strategy = load(original['strategy_ref'])
    companion_protocol = load(companion_strategy['protocol_ref'])
    assert companion_strategy['parent_strategy_ref'] == frozen['strategy_ref']
    assert companion_protocol['parent_protocol_ref'] == strategy['protocol_ref']
    supplement = pin(dict(companion_protocol,task_id=task,parent_protocol_ref=proto))
    rewritten = dict(companion_strategy,protocol_ref=supplement,parent_strategy_ref=definition)
    execution = dict(original['source_execution'])
    study = dict(original,task_id=task)
    if purpose != 'incumbent_extension':
        roles = set(original['candidate_roles'])
        matrix = [a for a in original['accounts'] if a['role'] in roles and a['scenario']=='normal']
        formation = load(original['formation_ref'])
        targets = load(formation['targets'])
        target = pin({r:targets[r] for r in sorted(roles)})
        manifest = pin(dict(files={cohort+'.json':dict(byte_size=target['bytes'],sha256=target['sha256'])}))
        rewritten['roles'] = {r:r for r in sorted(roles)}
        study.update(accounts=matrix, matrix_ref=pin(matrix),formation_contract='trend_diagnostic',
                     formation_ref=pin(dict(targets=target,target_manifest=manifest)),base_roles=[],control_roles=[])
        result = read(parent_dir/'verified.json')
        parent = {k:result[k] for k in ('artifact','run_id','trial_id')}
        parent['definition_sha256'] = read(parent_dir/'prepared.json')['definition_sha256']
        execution.update(parent_run=parent,purpose=purpose)
    definition = pin(rewritten)
    return pin(dict(study,strategy_ref=definition,source_execution=dict(execution,definition_ref=definition)))


def compare(a, b, *, roles=None):
    def matrix(receipt):
        return {(r['role'],r['cohort'],r['scenario']): r for r in receipt['accounts']}
    old, new = matrix(a), matrix(b)
    if len(old) != a['verified_accounts'] or len(new) != b['verified_accounts']:
        raise ValueError('duplicate funded accounts')
    if roles is not None:
        old = {k:v for k,v in old.items() if k[0] in roles and k[2]=='normal'}
    if old.keys() != new.keys():
        raise ValueError('different funded account matrix')
    checked = {}
    for key in old:
        tables = [{t['name']:t for t in row['tables'] if t['name'] in TABLES} for row in (old[key],new[key])]
        if any(t.keys() != TABLES for t in tables):
            raise ValueError(('incomplete ledger',key))
        checked['/'.join(key)] = {}
        for name in sorted(TABLES):
            left, right = [tab[name] for tab in tables]
            for table in (left,right):
                path = Path(table['path'])
                if path.stat().st_size!=table['bytes'] or sha256(path.read_bytes()).hexdigest()!=table['sha256']:
                    raise ValueError(('changed referenced ledger',key,name))
            pd.testing.assert_frame_equal(pd.read_parquet(left['path']), pd.read_parquet(right['path']),
                                          check_exact=True, check_like=False)
            checked['/'.join(key)][name] = right['sha256']
    return checked


@contextmanager
def worker_memory(executable):
    quit_event = Event()
    peaks = []
    command = """Get-CimInstance Win32_Process -Filter "Name='qr-backtest.exe'" |
        Where-Object {$_.CommandLine -match ' worker ' } | Select-Object ProcessId,ExecutablePath | ConvertTo-Json -Compress"""
    raw = subprocess.check_output(['powershell.exe','-NoProfile','-Command',command])
    procs = json.loads(raw)
    pid, = [p['ProcessId'] for p in (procs if isinstance(procs,list) else [procs])
            if Path(p['ExecutablePath']) == executable]
    monitor = ProcessMemory()
    handle = monitor.kernel.OpenProcess(0x0400 | 0x0010, False, pid)
    if not handle:
        raise OSError('cannot sample default worker memory')
    def sample():
        counters = monitor.Counters()
        counters.cb = ctypes.sizeof(counters)
        while not quit_event.is_set():
            if monitor.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                peaks.append(counters.ws)
            quit_event.wait(.25)
    thread = Thread(target=sample)
    thread.start()
    try:
        yield peaks
    finally:
        quit_event.set()
        thread.join()
        monitor.kernel.CloseHandle(handle)


def prepare_benchmark(client, directory, label):
    purpose, cohort = label.split('/') if '/' in label else (None,label)
    build = client.settings['build_sha256']
    task = directory.name
    if not task.startswith('eng-perf-r89-' + build[:12]):
        raise ValueError('engineering trial directory must identify active build')
    trial = task + '-' + label.replace('_','-').replace('/','-')
    dest = directory / label
    dest.mkdir(parents=True,exist_ok=True)
    summary_path = dest/'summary.json'
    if summary_path.exists():
        return lambda: lambda: read(summary_path)
    source = scoped_study(dest, store_for(client.settings), task, cohort, purpose, directory/cohort)
    old_dir = SOURCE/'phase2b-companions'/purpose/cohort/'service' if purpose else SOURCE/'phase2b-service'/cohort
    prior = read(old_dir/'verified.json')
    clock = ResearchTiming(dest/'timing.jsonl',run_id=task,lane='trend_following',trial_id=trial)
    args = argparse.Namespace(source_release=client.release, release=client.release, output=dest,
        trial_id=None, definition_sha256=None, candidate=None, cohort=None, order_trial=trial,
        formed_study_sha256=source['sha256'])
    def checkpoint(name, call):
        path = dest/(name+'.json')
        if path.exists():
            return read(path)
        result = call()
        publish_once(path,canonical_bytes(result))
        return result
    spec = dest/'formation/admitted-spec.json'
    if not spec.exists():
        prepare(args,timer=clock)
    def register():
        with clock.stage('order_register'):
            return client.prepare_orders(spec)
    plan = checkpoint('prepared',register)
    def submit_job():
        def submit():
            with clock.stage('order_submit'):
                return client.submit(plan)
        job = checkpoint('submitted',submit)
        return lambda: verify_job(job)

    def verify_job(job):
        with ServiceClient(client.release) as reader:
            state = reader.poll_until_done(job['run_id'])
            with clock.stage('order_readback'):
                result = checkpoint('verified',lambda: reader.verify(job['run_id'],trial,plan['definition_sha256'],tables=True))
        diagnostic = purpose in ('event_exclusion','parameter_neighborhood','single_asset_exclusion')
        roles = read(old_dir.parent/'study.json')['candidate_roles'] if diagnostic else None
        checked = compare(prior,result,roles=roles)
        publish_once(dest/'exact.json',canonical_bytes(checked))
        bindings = list((dest/'formation').glob('*-input.json'))
        markets = {read(p)['market_ref']['sha256']:read(p)['market_ref']['bytes'] for p in bindings}
        timings = [json.loads(line) for line in clock.path.read_text().splitlines()]
        totals = {}
        for t in timings:
            if t['event']=='finished':
                totals[t['phase']]=totals.get(t['phase'],0.) + t['wall_seconds']
        from quant_research.adapters.order_timing import job_event_rows, checked_events, queue_spans
        events = list(checked_events(job_event_rows(client.settings,job['run_id'])))
        worker_spans = list(queue_spans(events,job['run_id'],task,'trend_following',trial))
        for span in worker_spans:
            totals[span['phase']] = span['wall_seconds']
        out = dict(build_sha256=build, run_id=job['run_id'],archive=result['artifact'], historical_run=prior['run_id'],
                   historical_archive=prior['artifact'], exact_tables=sum(map(len,checked.values())),
                   accounts=len(checked), market_bytes=sum(markets.values()), shared_markets=len(markets),
                   input_bytes=sum(p.stat().st_size for p in bindings)+sum(markets.values()), stages=totals,
                   machine_spans=[(r['started_at'],r['finished_at']) for r in timings+worker_spans
                        if r.get('event')=='finished' and r['phase'] in WALL_PHASES], service=state)
        publish_once(summary_path,canonical_bytes(out))
        print(cohort,out['exact_tables'],out['input_bytes'],out['run_id'],flush=True)
        return out
    return submit_job



WALL_PHASES = {'order_form','order_register','order_submit','order_readback','order_replay','order_audit','order_seal'}


def union_seconds(spans):
    merged = []
    for left, right in sorted((datetime.fromisoformat(a),datetime.fromisoformat(b)) for a,b in spans):
        if right < left:
            raise ValueError('machine clock reversed')
        if merged and left <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1],right)
        else:
            merged.append([left,right])
    return sum((b-a).total_seconds() for a,b in merged)


def acceptance(directory):
    """Use measured nonoverlapping service stages on the same before/after boundary."""
    history_path = ROOT/'reports'/SOURCE.name
    main = set(read(SOURCE/'phase2b-studies/studies.json'))
    supplements = {f'{p.parent.parent.name}/{p.parent.name}' for p in
                   (SOURCE/'phase2b-companions').glob('*/*/study.json')}
    old_sizes = {s['trial_id']:sum(r['bytes'] for n,r in s['objects'].items() if n.endswith('-input.json'))
                 for s in read(history_path/'service-cleanup.json')['studies']}
    raw_stages = read(history_path/'closeout.json')['final_timing']['overview'][0]['wall_breakdown']
    old = raw_stages['exclusive_machine_stages']
    new = Counter()
    runs = []
    end_to_end = 0.
    for label in sorted(main | supplements):
        folder = directory/label
        row = read(folder/'summary.json')
        exact = read(folder/'exact.json')
        if len(exact) != row['accounts'] or any(set(tab)!=TABLES for tab in exact.values()):
            raise ValueError('incomplete exact comparison for '+label)
        expected = (42 if label in main else 10 if label.startswith('parameter_neighborhood') else
                    5 if label.startswith('event_exclusion') else 9)
        if row['accounts'] != expected or row['exact_tables'] != 8*expected or row['shared_markets']!=1:
            raise ValueError('R89 account, market or ledger count differs for '+label)
        stamps = [json.loads(line) for line in (folder/'timing.jsonl').read_bytes().splitlines()]
        finished = [r for r in stamps if r['event']=='finished' and r['status']=='completed']
        start, = [datetime.fromisoformat(r['started_at']) for r in finished if r['phase']=='order_form']
        end, = [datetime.fromisoformat(r['finished_at']) for r in finished if r['phase']=='order_readback']
        row['queue_inclusive_wall_seconds'] = (end-start).total_seconds()
        row['service_machine_wall_seconds'] = row['queue_inclusive_wall_seconds']-row['stages']['queue_wait']
        end_to_end += row['service_machine_wall_seconds']
        before = (SOURCE/'phase2b-service'/label if label in main else SOURCE/'phase2b-companions'/label/'service')
        trial = read(before/'verified.json')['trial_id']
        row.update(label=label,baseline_input_bytes=old_sizes[trial])
        new.update(row['stages'])
        runs.append(row)
    if all(r.get("machine_spans") for r in runs):
        end_to_end = union_seconds(span for r in runs for span in r["machine_spans"])
        for r in runs:
            r["service_machine_wall_seconds"] = union_seconds(r["machine_spans"])
    gold = next(r for r in runs if r['label']=='continuous_2020')
    if (gold['historical_run'] != '880b7f45cc57484bb82ab6a3a059f0d1' or
            gold['historical_archive']['sha256'] != '044a055a19cfa3814644a6d3c59f00d3888c29eb0107d57ced33d8e4330add83'):
        raise ValueError('R89 continuous gold identity differs')
    phases = dict(formation=['order_form','order_stateful_decisions'],
                  input_archive_and_register=['order_input_archive','order_register'],
                  replay_and_audit=['order_replay','order_audit'])
    before = {k:sum(old[n] for n in names) for k,names in phases.items()}
    after = {k:sum(new[n] for n in names) for k,names in phases.items()}
    after['formation'] = new['order_form']-new['order_input_archive']
    before['service_machine_wall'] = sum(x for name,x in old.items() if name.startswith('order_'))
    after['service_machine_wall'] = end_to_end
    before['input_bytes'] = sum(r['baseline_input_bytes'] for r in runs)
    after['input_bytes'] = sum(r['input_bytes'] for r in runs)
    old_continuous = Counter()
    trial = 'r89-formed-continuous-2020'
    for file in [SOURCE/'machine.jsonl', SOURCE/('order-'+gold['historical_run']+'-complete.jsonl')]:
        for line in file.read_bytes().splitlines():
            event = json.loads(line)
            if event.get('event')=='finished' and event.get('trial_id')==trial:
                old_continuous[event['phase']]+=event['wall_seconds']
    base_wall = sum(old_continuous[k] for k in ('order_form','order_register','order_submit','order_replay',
                                                'order_audit','order_seal','order_readback'))
    checks = dict(gold_exact=gold['exact_tables']==336, gold_input_ratio=gold['baseline_input_bytes']/gold['input_bytes'],
                  gold_wall_ratio=base_wall/gold['service_machine_wall_seconds'],
                  whole_service_ratio=before['service_machine_wall']/end_to_end,
                  input_under_150MB=after['input_bytes'] < 150_000_000, service_under_510s=end_to_end<=510)
    return dict(build_sha256=gold['build_sha256'],environment='engineering',runs=runs,history=read(directory/'history.json'),
                before=before,after=after,checks=checks,gold_baseline_service_seconds=base_wall,
                baseline_all_machine_seconds=raw_stages['by_category_seconds']['machine'],
                baseline_stages=old,after_stages=dict(new),
                exact_tables=sum(r['exact_tables'] for r in runs),accounts=sum(r['accounts'] for r in runs))


def assert_performance(evidence):
    checks = evidence['checks']
    if not (checks['gold_exact'] and checks['gold_input_ratio']>=20 and checks['gold_wall_ratio']>=10
            and checks['whole_service_ratio']>=10 and checks['input_under_150MB'] and checks['service_under_510s']):
        raise AssertionError(checks)


def verify_history(client, directory):
    history = []
    for run,trial,definition in (
        ('880b7f45cc57484bb82ab6a3a059f0d1','r89-formed-continuous-2020',
         '512bcc898c3b46d9085c254aa1f0945c6dc6b909a7cea9239e5ceda71624af36'),
        ('f430c2d7117e4c73a312bd961ceb7408','cutover-trend-20261206',
         'a0d29d192d8b19a26d7f689f81d715a31367c412702e08be385afccf09a9a673'),
    ):
        receipt = client.verify(run,trial,definition,tables=True)
        history.append({k:receipt[k] for k in ('run_id','trial_id','artifact','verified_accounts','build_sha256')})
    publish_once(directory/'history.json',canonical_bytes(history))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('directory',type=Path)
    cli.add_argument('cohorts',nargs='+')
    cli.add_argument('--check',action='store_true',help='Validate frozen P6 totals after all jobs are available')
    args=cli.parse_args()
    cohorts = args.cohorts
    if cohorts == ['all']:
        cohorts = ['continuous_2020','incumbent_extension/continuous_2020','early_2015_2019',
                   *['cash_start_'+str(year) for year in range(2020,2027)],
                   'incumbent_extension/cash_start_2026','parameter_neighborhood/continuous_2020',
                   'event_exclusion/continuous_2020']
    from quant_research_signal_runtime.dynamic_etf_execution import frozen_market_batch
    with ServiceClient() as client, frozen_market_batch():
        from quant_research_signal_runtime.dynamic_etf_round import funded_pipeline
        def form(label):
            return prepare_benchmark(client,args.directory,label)
        def submit(label,submit_job):
            return submit_job()
        def verify(label,verify_job):
            return verify_job()
        with worker_memory(client.release/'qr-backtest.exe') as memory:
            # The signed parent receipt is required before forming diagnostic variants.
            ordinary = [c for c in cohorts if not c.startswith(('parameter_neighborhood/','event_exclusion/'))]
            supplements = [c for c in cohorts if c not in ordinary]
            for batch in (ordinary,supplements):
                list(funded_pipeline(batch,form,submit,verify))
        memory_path = args.directory/'worker-memory.json'
        if not memory_path.exists():
            publish_once(memory_path,canonical_bytes(dict(peak_bytes=max(memory))))
        if args.check:
            verify_history(client,args.directory)
            assert_performance(acceptance(args.directory))
