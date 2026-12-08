"""Shared market and cohort formation regressions using the production wire formats."""
from collections import Counter
from datetime import date, timedelta
from hashlib import sha256
from io import BytesIO
import json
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


def test_round_prefix_blinds_and_diagnostic_boundary():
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
