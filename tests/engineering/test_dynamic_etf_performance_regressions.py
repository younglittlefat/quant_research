"""Shared market and cohort formation regressions using the production wire formats."""
from collections import Counter
from datetime import date, timedelta
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import random
import subprocess
from zipfile import ZipFile

import pytest

from ops.backtest_service import form_trend_orders as formation
from ops.backtest_service.dynamic_trend_orders import account_binding, FrozenCloses
from quant_research_backtest_service.protocol import canonical_bytes
from quant_research_signal_runtime import dynamic_etf_execution as execution


def ref(raw):
    return dict(sha256=sha256(raw).hexdigest(), bytes=len(raw))


@pytest.fixture
def market(tmp_path):
    days = [(date(2024, 1, 1) + timedelta(days=i)).isoformat() for i in range(72)]
    symbols = list('ABCDEF')
    packet = tmp_path / 'original.zip'
    versions = {}
    rng = random.Random(42)
    with ZipFile(packet, 'w') as outer:
        for symbol in symbols:
            rows = []
            for day in days:
                price = rng.uniform(8., 10.)
                rows.append([day.replace('-', ''), price, price+1, price-1, price, price, 1000])
            fields = ['trade_date', 'open', 'high', 'low', 'close', 'pre_close', 'vol']
            member = BytesIO()
            with ZipFile(member, 'w') as inner:
                pages = []
                for api, columns, values in [('fund_daily', fields, rows),
                        ('etf_limit', ['trade_date','up_limit','down_limit'], [[r[0], 12., 6.] for r in rows]),
                        ('fund_div', ['div_proc','imp_anndate','record_date','ex_date','pay_date','div_cash'],
                         [['实施','20240101','20240102','20240103','20240104',0.0103]])]:
                    raw = canonical_bytes(dict(data=dict(fields=columns, items=values)))
                    inner.writestr(api, raw)
                    pages.append(dict(api=api, member=api, **ref(raw)))
                inner.writestr('pages.json', canonical_bytes(pages))
            name = symbol + '.zip'
            versions[name] = ref(member.getvalue())
            outer.writestr('raw/' + name, member.getvalue())
        outer.writestr('metadata.json', canonical_bytes(dict(source_versions=versions)))
    return packet, ref(packet.read_bytes()), days, symbols


def test_p1_fifteen_bindings_share_one_market(tmp_path, market, binary):
    from ops.backtest_service.dynamic_trend_orders import form_dynamic_study
    packet, source, days, symbols = market
    folder = tmp_path/'formed'
    paths = {source['sha256']:packet}
    def pin(value):
        raw = canonical_bytes(value)
        result = ref(raw)
        path = tmp_path/result['sha256']
        path.write_bytes(raw)
        paths[result['sha256']] = path
        return result
    class Store:
        def stage_object(self, path, digest):
            assert ref(path.read_bytes())['sha256'] == digest
            paths[digest] = path
            return dict(sha256=digest,byte_size=path.stat().st_size)
        def register_objects(self, rows):
            assert rows
        def resolve_many(self, keys, expected_sizes):
            return {k:paths[k] for k in keys if paths[k].stat().st_size==expected_sizes[k]}
    names = ['c1','c2','d1','d2','Passive-Top20-Liq-1']
    mapping = dict(zip(names,symbols))
    protocol = pin(dict(task_id='engineering',source_sha256=source['sha256'],candidate_ids=names[:2],
                        direct_controls=names[2:4],passives=['Passive-Top20-Liq'],grids=[1]))
    strategy = dict(protocol_ref=protocol,roles={r:r for r in names},candidates={r:r for r in names[:2]},
                    controls={'c1':['d1'],'c2':['d2']})
    market_ref = pin(dict(sessions=days,packet=source,cash=pin([]),splits=pin({'events':[]}),
                          payments=pin([]),opening=pin([]),post_split_cash=[]))
    target = pin({r:{days[0]:{sym:.5}} for r,sym in mapping.items()})
    proof = pin(dict(targets=target,target_manifest=pin(dict(files={'continuous.json':dict(
                    sha256=target['sha256'],byte_size=target['bytes'])}))))
    matrix = [dict(role=r,cohort='continuous',scenario=sc) for r in names for sc in ('normal','cost','delay')]
    study = dict(formation_contract='trend_round',lane='trend_following',task_id='engineering',accounts=matrix,
                 matrix_ref=pin(matrix),strategy_ref=pin(strategy),market_ref=market_ref,formation_ref=proof,
                 candidate_roles=names[:2],control_roles=names[2:4],base_roles=names[4:],
                 source_execution=dict(cohort='continuous',definition_ref=pin(strategy),runtime_ref=market_ref,
                     opening_policy='trend_observed_open_v1',cost_policy='trend_live_daily_20261204'))
    result,*_ = form_dynamic_study(study,strategy,matrix,paths[pin(study)['sha256']],lambda r:paths[r['sha256']],
                                    set(),Store(),folder,binary,None)
    files = list(folder.glob('*-input.json'))
    bindings = [json.loads(f.read_bytes()) for f in files]
    shared, = {b['market_ref']['sha256'] for b in bindings}
    packed = folder/shared
    assert len(result['accounts']) == len(files) == 15
    assert sum(p.stat().st_size for p in files) < packed.stat().st_size*1.15
    with ZipFile(packed) as archive:
        assert len(archive.namelist()) == len(names)+1


def test_p2_six_roles_three_scenarios_read_each_member_once(monkeypatch, market):
    packet, source, days, symbols = market
    reads = Counter()
    read_bytes, zip_read, digest = Path.read_bytes, ZipFile.read, execution.sha256

    def counted_bytes(path):
        reads['packet'] += path == packet
        return read_bytes(path)

    def counted_member(archive, name, *args):
        reads[name] += 1
        return zip_read(archive, name, *args)

    def counted_hash(raw):
        reads['packet_digest'] += len(raw) == source['bytes']
        return digest(raw)

    monkeypatch.setattr(Path, 'read_bytes', counted_bytes)
    monkeypatch.setattr(ZipFile, 'read', counted_member)
    monkeypatch.setattr(execution, 'sha256', counted_hash)
    with execution.frozen_market_batch():
        for s in symbols:
            for _ in range(3):
                execution.pack_market(packet, source, days, [s], {}, [], {}, {}, {})
    assert reads['packet'] == reads['packet_digest'] == reads['metadata.json'] == 1
    assert [reads['raw/' + s + '.zip'] for s in symbols] == [1] * 6


@pytest.fixture(scope="session")
def binary():
    root = Path(__file__).resolve().parents[2]
    cargo = root / 'ops/backtest_service/cargo.cmd'
    # An integration test build includes the current non-test CLI, including on a clean checkout.
    artifacts = subprocess.check_output([cargo, 'test', '--offline', '--locked', '--manifest-path',
        'rust/backtest-service/Cargo.toml', '--test', 'trend_base_audit_check', '--no-run',
        '--message-format=json'], cwd=root)
    binary, = {r['executable'] for line in artifacts.splitlines() if line.startswith(b'{')
               and (r := json.loads(line)).get('target', {}).get('name') == 'qr-backtest' and r.get('executable')}
    return Path(binary)


def test_p4_twelve_accounts_use_one_batch_and_match_legacy_orders(tmp_path, market, monkeypatch, binary):
    packet, source, days, symbols = market
    raw, _ = execution.pack_market(packet, source, days, symbols, {}, [], {}, {}, {})
    shared = ref(raw)
    (tmp_path / shared['sha256']).write_bytes(raw)
    jobs = []
    for s in symbols[:4]:
        account = execution.projected_market(packet, source, days, [s], {}, [], {}, {}, {})
        grid = {days[0]: {s: .5}, days[3]: {}, days[5]: {s: .75}}
        for delay, bps in [(1, 25), (1, 50), (2, 25)]:
            path = tmp_path / f'{s}-{delay}-{bps}.json'
            legacy = canonical_bytes(dict(schema='qr-trend-orders-v1', account=dict(account, delay=delay, slippage_bps=bps)))
            path.write_bytes(legacy)
            decide = FrozenCloses(days, account['quotes'], delay)._decision(grid)
            trace = {}
            formation.run_live(binary, path, ref(legacy)['sha256'], decide, trace)
            bound = canonical_bytes(account_binding(shared, [s], delay, bps))
            path.write_bytes(bound)
            raw_grid = canonical_bytes({d:list(w.items()) for d,w in grid.items()})
            grid_sha = ref(raw_grid)['sha256']
            (tmp_path/grid_sha).write_bytes(raw_grid)
            jobs.append((path, ref(bound)['sha256'], decide, trace, delay, grid_sha))
    processes = []
    popen = subprocess.Popen

    def count(argv, **kwargs):
        processes.append(argv)
        return popen(argv, **kwargs)

    monkeypatch.setattr(subprocess, 'Popen', count)
    with formation.trend_batch(binary, tmp_path) as run:
        for path, digest, decide, expected, delay, grid_sha in jobs:
            _, native = run.form_grid(path,digest,grid_sha)
            assert native == {d:r['decision']['orders'] for d,r in expected.items() if r['decision']['orders']}
            trace = {}
            run(path, digest, decide, trace)
            assert trace == expected
            assert canonical_bytes(formation.standard_orders(trace, days, delay)) == canonical_bytes(
                formation.standard_orders(expected, days, delay))
    assert len(processes) == 1 and processes[0][1] == 'replay-trend-batch'


def test_p5_normal_diagnostic_matrix_excludes_parent_roles():
    from ops.backtest_service.formed_research_orders import study_matrix
    from quant_research_backtest_service.protocol import ServiceError
    variants = ['signal-low', 'signal-high']
    matrix = [dict(role=r, cohort='continuous', scenario='normal') for r in variants]
    study = dict(formation_contract='trend_diagnostic', lane='trend_following', task_id='eng-supplement',
                 accounts=matrix, candidate_roles=variants, base_roles=[], control_roles=[])
    groups = [set(variants), set(), set()]
    study_matrix(study, matrix, dynamic_inventory=groups)
    for extra in [dict(matrix[0],role='parent'), dict(matrix[0],scenario='delay')]:
        changed = matrix + [extra]
        with pytest.raises(ServiceError):
            study_matrix(dict(study,accounts=changed),changed,dynamic_inventory=groups)


def test_p5_zero_order_broad_targets_keep_one_valuation_series_and_split_evidence(tmp_path, market):
    packet, _, days, _ = market
    with ZipFile(packet) as original:
        member = original.read('raw/A.zip')
    names = ['ETF'+str(i) for i in range(300)]
    broad = tmp_path/'broad.zip'
    with ZipFile(broad, 'w') as archive:
        for name in names:
            archive.writestr('raw/'+name+'.zip', member)
        archive.writestr('metadata.json', canonical_bytes(dict(source_versions={s+'.zip':ref(member) for s in names})))
    event = dict(symbol=names[-1],first_observed_post_record_open=days[3],ratio='2',rounding='exact_integer')
    raw, prices = execution.pack_market(broad,ref(broad.read_bytes()),days,names,{},[event],{},{},{},
        scopes={'equal':set(names)},cash_scopes={'equal'})
    with ZipFile(BytesIO(raw)) as archive:
        metadata = json.loads(archive.read('metadata.json'))
        assert len(metadata['symbols']) == len(metadata['scopes']['equal']['carriers']) == 1
        assert set(metadata['scopes']['equal']['target_symbols']) == set(names)
        assert any(r['kind']=='split' and r['symbol']==names[-1] for r in metadata['corporate_actions'])
        assert metadata['split_quotes'][days[3]][names[-1]][1] == prices[days[3]][names[-1]]
        assert set(archive.namelist()) == {'metadata.json','0'}
    decision = FrozenCloses(days,None,1,close=lambda d,s:prices[d][s])._decision(
        {days[0]:dict.fromkeys(names,1/300)})(days[0],dict(holdings={},total_value=100000.))
    assert decision['orders'] == [] and len(decision['target_portfolio']['target_positions']) == 300


def test_p9_round_prefix_blinds_and_diagnostic_boundary(tmp_path):
    import numpy as np
    import pandas as pd
    from quant_research_signal_runtime.dynamic_etf_round import form_round, supplemental_purposes
    dates = pd.bdate_range('2015-01-02',periods=600)
    matrix = pd.DataFrame(np.arange(1200).reshape(600,2),columns=['A','B'],index=dates)
    panels = {k:matrix.copy() for k in ('price','open','close','amount','liquidity')}
    panels['eligible'] = matrix>=0
    panels['eligible'].loc[dates[:30],'B'] = False
    panels['eligible'].loc[dates[70:],'A'] = False
    panels['liquidity'] = matrix.where(panels['eligible'])
    roles = list('ijklm')
    spec = dict(candidate_ids=roles,direct_controls=[r+'-control' for r in roles],passives=['Passive-Full-Equal'],
                grids=[5],signals={r:dict(step=5,lookback=2) for r in roles},
                periods={str(i):(dates[3+i*60],dates[55+i*60]) for i in range(9)})
    def select(price,opens,closes,amount,eligible,*,prior,control):
        return {price.iloc[-1][eligible].idxmax()}
    functions = dict.fromkeys(roles,select)
    formed,samples = form_round(spec,panels,functions)
    assert form_round(spec, panels, functions, workers=1) == (formed, samples)
    assert len(set().union(*map(set,samples.values())))==50
    assert formed['0']['i'][str(dates[3].date())]=={'A':1}
    assert formed['8']['i'][str(dates[483].date())]=={'B':1}
    functions['i'] = lambda **inputs: {'A'} if 'A' in inputs['price'] else set()
    with pytest.raises(ValueError,match='blind formation differs'):
        form_round(spec,panels,functions)
    flags = dict(C3=dict(unrounded_return_margin=.02,bootstrap_se=.02),C2=dict(top_asset_share=.5))
    assert supplemental_purposes(.1,flags)==()
    assert supplemental_purposes(.10001,flags)==('parameter_neighborhood','event_exclusion')
    flags['C3']['unrounded_return_margin'] = .021
    flags['C2']['top_asset_share'] = .51
    assert 'single_asset_exclusion' in supplemental_purposes(-.1,flags)


def test_p6_published_r89_exact_and_timing_floors():
    """Check real evidence in the gate. Regenerating it requires the installed service and NAS."""
    from dynamic_etf_r89_benchmark import assert_performance, union_seconds

    root = Path(__file__).resolve().parents[2]
    evidence = json.loads((root/'reports/dynamic-etf-10x-benchmark-20261208/summary.json').read_bytes())
    gold, = [r for r in evidence['runs'] if r['label']=='continuous_2020']
    assert gold['historical_archive']['sha256'] == '044a055a19cfa3814644a6d3c59f00d3888c29eb0107d57ced33d8e4330add83'
    assert gold['accounts']==42 and gold['exact_tables']==336
    assert len(evidence['runs'])==13 and evidence['exact_tables']==3288
    assert all(r['exact_tables']==8*r['accounts'] and r['service']['state']=='succeeded'
               and r['service']['formation_authenticated'] for r in evidence['runs'])
    assert sum(r['input_bytes'] for r in evidence['runs'])==evidence['after']['input_bytes']
    wall = union_seconds(span for r in evidence['runs'] for span in r['machine_spans'])
    assert wall==evidence['after']['service_machine_wall']
    assert evidence['checks']['whole_service_ratio']==evidence['before']['service_machine_wall']/wall
    assert evidence['checks']['gold_wall_ratio']==evidence['gold_baseline_service_seconds']/union_seconds(gold['machine_spans'])
    assert_performance(evidence)
    for failed in (dict(gold_exact=False),dict(gold_input_ratio=19.99),dict(whole_service_ratio=9.99)):
        with pytest.raises(AssertionError):
            assert_performance(dict(checks={**evidence['checks'],**failed}))

def central_batch_fixture(root, monkeypatch, original=None):
    """Measure session I/O with a local SQLite head, local CAS and frozen account observations."""
    import sqlite3
    from time import perf_counter
    from types import SimpleNamespace
    from quant_research.adapters.central import CentralStore
    from quant_research.core.experiment import canonical_hash
    from quant_research.continuity import session, delivery, campaign_delivery
    from ops.backtest_service.dynamic_etf_round import deliver_review_batch

    root.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(root/'fixture.sqlite')
    db.execute('create table if not exists state(body text, revision text)')
    db.execute('create table if not exists objects(digest text primary key, size integer)')
    calls = Counter()
    class Store(CentralStore):
        def get(self, domain, key):
            body, revision = db.execute('select body, revision from state').fetchone()
            return json.loads(body), revision

        def put(self, domain, key, body, expected=None):
            revision = canonical_hash(body)
            with db:
                row = db.execute('select revision from state').fetchone()
                assert row is None or row[0] == expected
                db.execute('delete from state')
                db.execute('insert into state values (?,?)', (json.dumps(body),revision))
            calls['save'] += 1
            return revision

        def register_objects(self, items):
            with db:
                db.executemany('insert or ignore into objects values (?,?)',
                               [(r['sha256'],r['byte_size']) for r in items])

    store = Store(archive_root=root/'cas')
    ledger = SimpleNamespace(store=store, workspace=root, status=lambda:dict(state={'lane':'fixture'},sha256='fixed'),
                             mandate=lambda state:{})
    state = dict(status='active', run_id='fixture', lane='fixture', scope='research', comparisons=[], deliveries=[],
                 timing_path=str(root/'timing.jsonl'))
    path = root/'session.json'
    pointer = session._pointer(ledger, 'fixture')
    pointer.parent.mkdir(parents=True, exist_ok=True)
    pointer.write_text(json.dumps(dict(path=str(path))))
    report = root/'analysis.md'
    report.write_text('Measured engineering fixture.')
    evidence = session.reference(report)
    inventory, facts, campaigns = {}, {}, []
    if original:
        record = json.loads((original/'session.json').read_bytes())['record']
    for i in range(9):
        plan = root/f'plan-{i}.json'
        plan.write_text(json.dumps(dict(lane='fixture',experiments=[i])))
        group = []
        for j in range(5):
            k = i*5+j
            spec = dict(comparison_id=f'c{k}',candidate_id=f'role{j}')
            observed = dict(backtested=True,complete=True,missing_roles=[],errors=[],comparisons={},cohorts={},
                            account_summary={'version':2})
            if original:
                frozen = record['comparisons'][k]
                spec.update(frozen)
                spec.pop('formed_service_study')
                archived = json.loads((Path(frozen['result_path']).parent/'economic-review.json').read_bytes())
                observed = {n:archived[n] for n in observed}
            workload = root/f'work-{k}.json'
            spec.update(kind='fixture', result_path=str(root/f'result-{k}.json'))
            workload.write_text(json.dumps(spec))
            work = session.reference(workload)
            inventory[work['sha256']] = spec
            facts[spec['comparison_id']] = dict(observed,account_refs=[evidence])
            group.append((work,root))
        campaigns.append((session.reference(plan),group))
    def comparison(state,plan,work,book,workspace):
        return json.loads(Path(work['path']).read_bytes())
    monkeypatch.setattr(campaign_delivery,'comparison_spec',comparison)
    monkeypatch.setattr(delivery,'inspect_comparison',lambda spec,*a,**kw:(facts[spec['comparison_id']],True,None))
    def register(batch):
        if batch:
            return session.register_campaign_batch(ledger,campaigns)
        specs = []
        for plan, workloads in campaigns:
            session.register_campaign(ledger,plan_ref=plan)
            for work,book in workloads:
                specs.append(session.register_campaign_comparison(ledger,plan_ref=plan,workload_ref=work,account_root=book))
        return specs

    # Seed the same immutable objects before both arms. A cache hit must not copy them.
    for plan, works in campaigns:
        for obj in [plan, *[w for w,_ in works]]:
            store.register_objects([store.stage_object(Path(obj['path']),obj['sha256'])])
    import shutil
    copy = shutil.copyfile
    def counted(source,destination,*args,**kw):
        if Path(destination).is_relative_to(store.archive_root):
            calls['cas_copies'] += 1
        return copy(source,destination,*args,**kw)
    monkeypatch.setattr(shutil,'copyfile',counted)
    previous, measurements = None, {}
    for batch in (False, True):
        db.execute('delete from state')
        for spec in inventory.values():
            Path(spec['result_path']).unlink(missing_ok=True)
        session._save(ledger,state,path)
        calls.clear()
        start = perf_counter()
        specs = register(batch)
        requests, deliveries = [], []
        for k,spec in enumerate(specs):
            result = Path(spec['result_path'])
            result.write_text(json.dumps(dict(delivery_comparison_id=spec['comparison_id'])))
            requests.append(dict(comparison_id=spec['comparison_id'],report_ref=evidence,
                analysis={n:'Fixture observation '+n for n in delivery.ANALYSIS_FIELDS},
                evidence_refs=[evidence],output=str(root/f'review-{k}.json')))
            deliveries.append(dict(item_id=f'item{k}',classification='variant',status='completed',
                comparison_id=spec['comparison_id'],result_ref=session.reference(result)))
        width = 45 if batch else 5
        for i in range(0,45,width):
            deliver_review_batch(ledger,requests[i:i+width],deliveries[i:i+width])
        seconds = perf_counter()-start
        actual,revision = store.get('research_session','fixture/fixture')
        assert len(actual['comparisons']) == len(actual['deliveries']) == 45
        if batch:
            assert actual == previous
        previous = actual
        measurements['batch' if batch else 'individual'] = dict(seconds=seconds,writes=calls['save'],
            cas_hit_copies=calls['cas_copies'],revision=revision)
    db.close()
    return measurements


def test_p7_batched_session_and_cas_match_individual(tmp_path, monkeypatch):
    result = central_batch_fixture(tmp_path, monkeypatch)
    assert result['individual']['writes'] == 63  # Economic reviews read the session without saving it.
    assert result['batch']['writes'] <= 4
    assert result['batch']['cas_hit_copies'] == 0
    assert result['individual']['revision'] == result['batch']['revision']


def test_p7_projection_rechecks_changed_cas_bytes(tmp_path, monkeypatch):
    from quant_research.adapters import central
    from quant_research.core.experiment import EvidenceError
    store = central.CentralStore(archive_root=tmp_path/'cas')
    source = tmp_path/'account'
    source.write_bytes(b'original bytes')
    digest = sha256(source.read_bytes()).hexdigest()
    store.stage_object(source, digest)
    target = store.object_path(digest)
    observed = Counter()
    identity = central.artifact_file_identity
    def read_file(path):
        observed[path] += 1
        return identity(path)
    monkeypatch.setattr(central,'artifact_file_identity',read_file)
    with store.verified_cas_scope():
        for _ in range(3):
            store.stage_object(source, digest)
        assert observed[target] == 1
        stamp = target.stat()
        target.write_bytes(b'Original bytes')
        os.utime(target, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        with pytest.raises(EvidenceError,match='archive object is corrupt'):
            store.stage_object(source, digest)
        stamp = source.stat()
        source.write_bytes(b'Original bytes')
        os.utime(source, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        with pytest.raises(EvidenceError, match='source hash differs'):
            store.stage_object(source, digest)
    assert observed[target] == 2


@pytest.mark.parametrize("stock", [False, True])
def test_p7_collector_registers_all_nine_groups_together(tmp_path, monkeypatch, stock):
    from types import SimpleNamespace
    from ops.backtest_service import dynamic_round_delivery as delivery
    from quant_research.adapters.central import CentralStore
    from quant_research.continuity.session import reference
    from quant_research.core.experiment import canonical_hash

    root = tmp_path/'fixture'
    def save(path, body):
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(canonical_bytes(body))
        return reference(path)
    studies = root/'studies'
    index = save(studies/'studies.json', {})
    roles = [f'r{i}' for i in range(5)]
    proposal = root/'proposal.md'
    proposal.write_text('formula',encoding='utf8')
    save(root/'protocol-freeze.json', dict(proposal_ref=reference(proposal),candidate_ids=roles,round_number=1,
         source_sha256='source',signals={r:dict(formula='formula',mechanism=r) for r in roles},
         **(dict(formation_contract='trend_stock_round_v1',candidate_roles=roles) if stock else {})))
    timing = root/'timing.jsonl'
    save(timing, dict(evidence_kind='targets',evidence_refs=[index],at='2020'))
    save(studies/'strategy.json', {})
    save(tmp_path/'installation.json', dict(environment='fixture',archive_root=str(tmp_path/'cas'),store_prefix='qr_fixture_'))
    bundle = root/'bundle.json'
    artifact = save(bundle,dict(files={}))
    jobs = {}
    cohorts = [f'period{i}' for i in range(9)]
    for c in cohorts:
        for kind in ('study','market','targets'):
            save(studies/(c+'-'+kind+'.json'),{})
        folder = root/'service'/c
        plan = dict(execution=dict(source_execution={}))
        save(folder/'service-plan.json',plan)
        save(folder/'submitted.json',dict(run_id=c))
        save(folder/'verified.json',dict(run_id=c,artifact=artifact))
        jobs[c] = dict(state='succeeded',created_at='2021',plan_sha256=canonical_hash(plan),
                       attestation=dict(manifest=dict(artifact_ref=artifact,evaluation=dict(qualification={}))))
    class Local(CentralStore):
        def archive_evidence(self, *args):
            pass
        def resolve(self, digest):
            assert digest == artifact['sha256']
            return bundle
    store = Local(archive_root=tmp_path/'cas')
    ledger = SimpleNamespace(store=store,status=lambda:dict(state=dict(versions=[dict(sha256='mandate')])))
    task = dict(run_id=root.name,scope='research',status='active',timing_path=str(timing),
                lane='fixture',mandate_sha256='mandate',period_plan_ref={})
    monkeypatch.setattr(delivery,'MySQLResearchLedger',lambda *a,**kw:ledger)
    monkeypatch.setattr(delivery,'load_session',lambda *a,**kw:(task,None,None))
    monkeypatch.setattr(delivery,'daily_release',lambda:tmp_path)
    monkeypatch.setattr(delivery,'CentralStore',Local)
    monkeypatch.setattr(delivery,'MySQLJobs',lambda *a:jobs)
    monkeypatch.setattr(delivery,'bind_delivery',lambda *a:None)
    monkeypatch.setattr(delivery,'_project_original',lambda *a:None)
    monkeypatch.setattr(delivery,'verified_accounts',lambda *a:{})
    batches = []
    def register(owner, groups):
        assert owner is ledger
        batches.append([len(works) for _,works in groups])
        return [dict(comparison_id=ref['sha256']) for _,works in groups for ref,_ in works]
    monkeypatch.setattr(delivery,'register_campaign_batch',register)
    delivery.collect(root,cohorts)
    assert batches == [[5]*9]
    assert len(list((root/'central').glob('*/*/result.json'))) == 45


def test_p8_lpt_and_concurrent_prepare():
    from threading import Event, get_ident
    from quant_research_signal_runtime.dynamic_etf_round import funded_pipeline
    counts = {**{f'cash-{i}':40+i for i in range(7)}, 'continuous_2020':900, 'early_2015_2019':600}
    verify_started, second_preparing = Event(), Event()
    owner = get_ident()
    def prepare(label):
        if label == 'early_2015_2019':
            assert verify_started.wait(10)
            second_preparing.set()
        return label
    def submit(label, formed):
        assert label == formed and get_ident() == owner
        return formed
    def verify(label, submitted):
        assert get_ident() == owner
        if label == 'continuous_2020':
            verify_started.set()
            assert second_preparing.wait(10)
        return submitted
    order = list(funded_pipeline(counts,prepare,submit,verify,session_counts=counts,prepare_workers=2))
    assert [k for k,v in order] == sorted(counts,key=counts.get,reverse=True)


def test_p9_price_only_physical_prefixes(tmp_path):
    import numpy as np
    import pandas as pd
    from quant_research_signals import dynamic_etf_event_regime as module
    from quant_research_signal_runtime.dynamic_etf_round import form_round
    from ops.backtest_service.dynamic_round_report import audit_secular_prefixes
    class Forbidden(pd.DataFrame):
        @property
        def iloc(self):
            raise AssertionError('unused price input was sliced')
        @property
        def loc(self):
            raise AssertionError('unused price input was sliced by date')
    dates = pd.bdate_range('2015-01-02', periods=620)
    price = pd.DataFrame(np.arange(1,1241).reshape(620,2),index=dates,columns=['a','b'])
    roles = list('abcde')
    rule = dict(step=5,lookback=21,parameters={'h':1},function=module.__name__+'.positive_blocks',
                source_sha256=sha256(Path(module.__file__).read_bytes()).hexdigest())
    spec = dict(candidate_ids=roles,direct_controls=[r+'-control' for r in roles],passives=[],grids=[],
                signals=dict.fromkeys(roles,rule), periods={str(i):(dates[24+65*i],dates[84+65*i]) for i in range(9)})
    panels = dict(price=price,eligible=price>0,liquidity=price,**dict.fromkeys(('open','close','amount'),Forbidden(price)))
    functions = dict.fromkeys(roles,module.positive_blocks)
    expected = form_round(spec,panels,functions,workers=1)
    assert form_round(spec,panels,functions) == expected
    (tmp_path/'studies').mkdir()
    for c,(start,end) in spec['periods'].items():
        (tmp_path/'studies'/(c+'-market.json')).write_text(json.dumps(dict(sessions=dates[(dates>=start)&(dates<=end)].strftime('%Y-%m-%d').tolist())))
    counts = audit_secular_prefixes(spec,tmp_path,panels,expected[0],workers=1)
    assert audit_secular_prefixes(spec,tmp_path,panels,expected[0]) == counts
    assert sum(sum(v.values()) for v in counts.values()) == 1080


def test_p10_report_verified_book_scope(tmp_path, monkeypatch):
    import pandas as pd
    from ops.backtest_service import dynamic_round_report as report
    path = tmp_path/'account.parquet'
    baseline = pd.DataFrame({'nav':[100000.,100121.]})
    baseline.to_parquet(path)
    row = dict(tables=[dict(name='daily_account.parquet',path=str(path),**ref(path.read_bytes()))])
    calls = Counter()
    def read(source):
        assert isinstance(source, BytesIO)
        calls['parquet'] += 1
        return decode(source)
    def digest(raw):
        calls['sha'] += 1
        return sha256(raw)
    panels = dict(price=baseline)
    def consume(root,spec,supplied,output):
        assert report.report_panels(root,spec,supplied) is panels
        for _ in range(5):
            pd.testing.assert_frame_equal(report.book(row,'daily_account'),baseline,check_exact=True)
    decode = pd.read_parquet
    monkeypatch.setattr(report.pd,'read_parquet',read)
    monkeypatch.setattr(report,'sha256',digest)
    monkeypatch.setattr(report,'_write_report',consume)
    report.write_report(tmp_path,{},panels)
    assert calls == {'parquet':1,'sha':1}
    report.write_report(tmp_path,{},panels)
    assert calls == {'parquet':2,'sha':2}


def test_p8_verified_passive_selection_excludes_only_matching_accounts(tmp_path):
    from types import SimpleNamespace
    from ops.backtest_service.dynamic_etf_round import (RoundInputs, comparison_books, verified_passives)
    from ops.backtest_service.admit_research_orders import immutable
    bases = ['Passive-Top20-Liq-1','Passive-Full-Equal-1']
    roles = ['candidate', 'control', *bases]
    market = ref(b'market')
    grids = dict.fromkeys(roles,{'2024-02-01':{'A':1.}})
    frozen = tmp_path/'old-targets.json'
    immutable(frozen,grids)
    class Inputs(RoundInputs):
        def save(self, name, value):
            path = tmp_path/(name+'.json')
            immutable(path,value)
            return ref(path.read_bytes())
    inputs = Inputs.__new__(Inputs)
    inputs.service = SimpleNamespace(resolve=lambda digest:frozen)
    key = ref(frozen.read_bytes())['sha256']
    terms = dict(runtime_ref=market,cohort='period',initial_cash=100000,cost_policy='trend_live_daily_20261204',
                 opening_policy='trend_observed_open_v1')
    accounts, bindings = [], []
    for role in roles:
        for sc in ('normal','delay','cost'):
            row = dict(role=role,cohort='period',scenario=sc)
            contents = ['fills','decisions','execution_contract','corporate_actions','daily_equity','daily_account','positions','targets']
            tables = [dict(name=t+'.parquet',path=str(tmp_path/t),**ref((role+sc+t).encode())) for t in contents]
            aid = sha256((role+sc).encode()).hexdigest()
            accounts.append(dict(row,computation_id=aid,tables=tables))
            bindings.append(dict(row,account_identity=dict(account_id=aid,identity=dict(targets=key))))
    plan = dict(build_sha256='installed',execution=dict(accounts=bindings,source_execution=terms,formation_contract='trend_round'))
    parent = dict(run_id='run',trial_id='trial',definition_sha256='def',artifact=ref(b'archive'))
    def verify(run,trial,definition,*,tables,include_plan):
        assert (run,trial,definition)==('run','trial','def') and tables and include_plan
        return dict(verified_plan=plan,accounts=accounts,formation_authenticated=True,artifact=parent['artifact'],
                    build_sha256='installed')
    client = SimpleNamespace(verify=verify,settings=dict(passive_reference_builds=[],build_sha256='installed'))
    assert verified_passives(client,inputs,None,'period',market,grids,bases) is None
    assert verified_passives(client,inputs,parent,'period',ref(b'other market'),grids,bases) is None
    assert verified_passives(client,inputs,parent,'period',market,{**grids,bases[0]:{}},bases) is None
    reference, prior = verified_passives(client,inputs,parent,'period',market,grids,bases)
    inputs.study(dict(round_id='round',task_id='task'),'period',ref(b'strategy'),market,grids,
                 (['candidate'],bases,['control']),passive_reference=reference)
    matrix = json.loads((tmp_path/'period-matrix.json').read_bytes())
    assert len(matrix)==6 and {r['role'] for r in matrix}=={'candidate','control'}
    immutable(tmp_path/'service-plan.json',dict(execution=dict(source_execution=dict(passive_reference=reference))))
    immutable(tmp_path/'passive-verified.json',prior)
    active = dict(accounts=[a for a in accounts if a['role'] not in bases])
    assert comparison_books(tmp_path,active)['accounts']==accounts
    prior['accounts'][0]['tables'][0]['sha256']='0'*64
    (tmp_path/'passive-verified.json').write_text(json.dumps(prior))
    with pytest.raises(ValueError,match='receipt differs'):
        comparison_books(tmp_path,active)

