"""The frozen workflow boundary rejects incomplete or inconsistent requests."""
from copy import deepcopy
import json
from pathlib import Path
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from quant_research.continuity.execution import provider_call
from quant_research_signal_runtime import provider as bridge
from quant_research_signal_runtime import adapter
from quant_research_signals import model, sector


def scope():
    return {'rule': 'signal_limited_adoption_v1', 'lane': bridge.LANE, 'capability': 'weights',
            'account_model': 'fsta_adjusted_units', 'initial_cash': 100_000_000, 'concurrency': 1,
            'prepare_seconds': 120, 'task_seconds': 600, 'process_tree_rss_bytes': 2**30,
            'max_rows': 2000, 'max_sessions': 400, 'max_definitions': 2,
            'budget_basis': 'bounded engineering fixture', 'stop_rule': 'stop on failure',
            'limitations': ['engineering fixture only']}


def fixture(tmp_path):
    days = pd.bdate_range('2024-01-02', periods=300)
    dates = days.to_series().groupby(days.to_period('M')).last().to_numpy()
    codes = ['A', 'B', 'C', 'D']
    raw = pd.MultiIndex.from_product([days, codes], names=['trade_date', 'ts_code']).to_frame(index=False)
    raw['close_price'] = 10.
    raw['adj_factor'] = 1.
    basic = raw[['trade_date', 'ts_code']].copy()
    basic['total_mv'] = np.tile([2., 3., 4., 5.], len(days))
    base = pd.MultiIndex.from_product([dates, codes], names=['formation_date', 'ts_code']).to_frame(index=False)
    base['subindustry'] = np.tile(['broker', 'broker', 'bank', 'bank'], len(dates))
    base['target_weight'] = .25
    prices = raw[['trade_date', 'ts_code']].assign(open=10., close=10., is_suspended=False,
                                                 up_limit=11., down_limit=9., adv20=1e10, is_delisted=False)
    tables = {'raw_daily': raw, 'daily_basic': basic, 'prices': prices,
              'base_targets': base[base.subindustry.eq('broker')].assign(target_weight=.5),
              'financial_targets': base,
              'memberships': pd.DataFrame({'ts_code': codes, 'subindustry': ['broker', 'broker', 'bank', 'bank'],
                                           'in_date': '2020-01-01', 'out_date': None})}
    snapshot = tmp_path/'fsta'; snapshot.mkdir()
    refs, entries = {}, {}
    for name, frame in tables.items():
        path = snapshot/(name+'.parquet'); frame.to_parquet(path, index=False)
        refs[name] = bridge.reference(path)
        entries[name] = {'file': path.name, 'sha256': refs[name]['sha256']}
    (snapshot/'manifest.json').write_text(json.dumps({'entries': entries}), encoding='utf8')
    view = adapter.read_inputs(refs, {name: {'format': 'parquet'} for name in refs}, ('engineering fixture only',))
    definition = {'item_id': 'FIXTURE', 'lane': bridge.LANE, 'hypothesis': 'fixture only',
                  'formula': 'rank log total_mv', 'formula_key': 'fixture_market_cap', 'comparison': 'fixed fixture Base',
                  'round_number': 1, 'mechanism': 'fixture', 'falsifier': 'wrong fixed output',
                  'sources': ['fixture'], 'timing': 'one session lag', 'universe': 'four synthetic symbols',
                  'historical_delta': 'engineering only', 'holding_sessions': 21, 'minimum_effect': .01,
                  'max_volatility_increment': 0., 'max_drawdown_increment': 0.}
    spec = model.SignalSpec(definition, sector.market_cap_resilience, {},
        **adapter.specification_identity(view, shared_preparation=True),
        clock={'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1'},
        roles=('candidate', 'control', 'reverse', 'random', 'financial', 'bank'), limitations=view.limitations,
        preparation=adapter.prepare_sector_market, preparation_parameters={'basic_fields': ['total_mv']})
    admission = tmp_path/'fixture.json'; admission.write_text('{"purpose":"engineering_fixture"}', encoding='utf8')
    return spec, view, snapshot, [bridge.reference(admission)]


def frozen(tmp_path):
    spec, view, snapshot, refs = fixture(tmp_path)
    provider = bridge.freeze([spec], view, snapshot_root=snapshot, scope=scope(),
                             destination=tmp_path/'frozen', source_refs=refs,
                             cohorts={'2024': {'start': '2024-01-02', 'end': '2024-12-31'}})
    provider['function'] = 'load'
    request = {'lane': bridge.LANE, 'execution': {'initial_cash': 100_000_000},
               'require_dependency_modules': True}
    return provider, request


def alter(provider, change):
    provider = deepcopy(provider)
    path = Path(provider['config']['packet_ref']['path'])
    body = json.loads(path.read_bytes()); change(body)
    path = path.with_name('altered.json'); path.write_text(json.dumps(body), encoding='utf8')
    provider['config']['packet_ref'] = bridge.reference(path)
    provider['dependencies'].append(bridge.reference(path))
    return provider


def test_real_frozen_loader_and_public_batch(tmp_path):
    provider, request = frozen(tmp_path)
    packet, snapshot, specs, bundles, measured = provider_call(provider, request, tmp_path)
    assert specs[0].definition['item_id'] == 'FIXTURE' and measured['definitions'] == 1
    candidate = bundles[0].targets['candidate']
    assert candidate[candidate.ts_code.eq('B')].target_weight.gt(.5).all()
    assert snapshot.identity == packet['snapshot_identity']


def test_frozen_batch_starts_in_a_clean_interpreter(tmp_path):
    provider, request = frozen(tmp_path)
    spec = tmp_path/'call.json'; spec.write_text(json.dumps([provider, request]), encoding='utf8')
    code = ('import json,sys; from quant_research.continuity.execution import provider_call; '
            'p,r=json.load(open(sys.argv[1],encoding="utf8")); '
            'result=provider_call(p,r,sys.argv[2]); assert len(result[3])==1')
    result = subprocess.run([sys.executable, '-B', '-c', code, str(spec), str(tmp_path)],
        capture_output=True, text=True, timeout=60,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize('change,match', [
    (lambda p: p['scope'].pop('process_tree_rss_bytes'), 'positive adoption budget'),
    (lambda p: p['scope'].update(prepare_seconds=float('inf')), 'positive adoption budget'),
    (lambda p: p['scope'].update(max_rows=1), 'row budget'),
    (lambda p: p.update(runtime={}), 'runtime or environment'),
    (lambda p: p['specifications'][0].update(capability='policy_inputs'), 'definition leaves scope'),
    (lambda p: p['specifications'][0]['code_files'].pop('quant_research_signals.operators'), 'transitive dependency'),
    (lambda p: p['specifications'][0]['input_hashes'].update(prepared_values='buffers-v2:'+'0'*64), 'prepared input changed'),
])
def test_rejected_at_frozen_public_boundary(tmp_path, change, match):
    provider, request = frozen(tmp_path)
    provider = alter(provider, change)
    with pytest.raises(ValueError, match=match):
        provider_call(provider, request, tmp_path)


def test_freeze_does_not_generate_targets_and_rejects_snapshot_alias(tmp_path, monkeypatch):
    spec, view, snapshot, refs = fixture(tmp_path)
    monkeypatch.setattr(adapter, 'build_signals', lambda *a: pytest.fail('freeze generated targets'))
    bridge.freeze([spec], view, snapshot_root=snapshot, scope=scope(),
                  destination=tmp_path/'first', source_refs=refs,
                  cohorts={'2024': {'start': '2024-01-02', 'end': '2024-12-31'}})
    manifest = json.loads((snapshot/'manifest.json').read_bytes())
    # A different account file with a valid own SHA still cannot replace the signal input.
    path = snapshot/'other.parquet'
    pd.read_parquet(snapshot/'prices.parquet').assign(close=10.1).to_parquet(path, index=False)
    manifest['entries']['prices'] = {'file': path.name, 'sha256': bridge.reference(path)['sha256']}
    (snapshot/'manifest.json').write_text(json.dumps(manifest), encoding='utf8')
    with pytest.raises(ValueError, match='differs from account snapshot'):
        bridge.freeze([spec], view, snapshot_root=snapshot, scope=scope(),
                      destination=tmp_path/'second', source_refs=refs,
                      cohorts={'2024': {'start': '2024-01-02', 'end': '2024-12-31'}})


def test_actual_cohort_entry_and_request_mismatch(tmp_path):
    provider, request = frozen(tmp_path)
    provider['function'] = 'prepare'
    provider['config'].update(item_id='FIXTURE', role='candidate', cohort='2024')
    request['window'] = {'start': '2024-01-02', 'end': '2024-12-31'}
    result = provider_call(provider, request, tmp_path)
    assert result['adapter'].initial_cash == 100_000_000
    assert result['sessions'][0] == pd.Timestamp('2024-01-02')
    assert result['sessions'][-1] == pd.Timestamp('2024-12-31')
    assert result['details']['implementation']['signal_start'] == '2024-01-31'
    assert len(result['details']['decisions']) == 11
    assert result['adapter'].preflight(result['targets'], result['details'])['standalone_support_passed'] is False
    request['window']['end'] = '2024-12-30'
    with pytest.raises(ValueError, match='frozen cohort'):
        provider_call(provider, request, tmp_path)


def test_formal_entry_rejects_legacy_base_before_signal_work(tmp_path):
    provider, request = frozen(tmp_path)
    provider['function'] = 'prepare'
    provider['config'].update(item_id='FIXTURE', role='candidate', cohort='2024')
    request['mandate'] = {'purpose': 'research', 'target': 'research_base', 'benchmarks': {
        'research_base': {'strategy_id': 'fsta_nonbank_equal_weight_control_v1',
                          'entrypoint': {'sha256': '0'*64}, 'function': 'prepare', 'config': {}}}}
    # There is deliberately no window. The legacy Base must be rejected first.
    with pytest.raises(ValueError, match='legacy tools cannot execute'):
        provider_call(provider, request, tmp_path)


def test_formal_entry_requires_committed_release_before_targets(tmp_path, monkeypatch):
    provider, request = frozen(tmp_path)
    provider['function'] = 'prepare'
    provider['config'].update(item_id='FIXTURE', role='control')
    request['window'] = {'start': '2024-01-02', 'end': '2024-12-31'}
    request['mandate'] = {'purpose': 'research', 'target': 'research_base', 'benchmarks': {
        'research_base': {**deepcopy(provider), 'strategy_id': 'fsta_nonbank_equal_weight_control_v1'}}}
    monkeypatch.setattr(adapter, 'build_signals', lambda *a, **k: pytest.fail('uncommitted source generated targets'))
    with pytest.raises(ValueError, match='committed execution source release required'):
        provider_call(provider, request, tmp_path)


def test_base_can_select_only_an_exact_frozen_cohort(tmp_path, monkeypatch):
    # This fixture isolates cohort selection. Source provenance has its own real-Git tests.
    from quant_research_signal_runtime import release
    monkeypatch.setattr(release, 'verify_release', lambda *args, **kwargs: {'fixture': 'cohort boundary'})
    monkeypatch.setattr(release, 'runtime_paths', lambda *args: set())
    provider, request = frozen(tmp_path)
    provider = alter(provider, lambda packet: packet.update(source_release={'fixture': 'cohort boundary'}))
    provider['function'] = 'prepare'
    provider['config'].update(item_id='FIXTURE', role='control')
    request['window'] = {'start': '2024-01-02', 'end': '2024-12-31'}
    request['mandate'] = {'purpose': 'research', 'target': 'research_base', 'benchmarks': {
        'research_base': {**deepcopy(provider), 'strategy_id': 'fsta_nonbank_equal_weight_control_v1'}}}
    result = provider_call(provider, request, tmp_path)
    assert result['adapter'].account_window == request['window']
    assert 'cohort' not in provider['config']
    request['window']['end'] = '2024-12-30'
    with pytest.raises(ValueError, match='select one frozen cohort'):
        provider_call(provider, request, tmp_path)


def test_base_matches_only_an_existing_frozen_experiment_source_scope(tmp_path):
    from dataclasses import replace
    spec, view, snapshot, refs = fixture(tmp_path)
    second = replace(spec, definition={**spec.definition, 'item_id': 'SECOND'})
    provider = bridge.freeze([spec, second], view, snapshot_root=snapshot, scope=scope(),
        destination=tmp_path/'frozen', source_refs=refs,
        cohorts={'2024': {'start': '2024-01-02', 'end': '2024-12-31'}})
    provider['config'].update(item_id='FIXTURE', role='control', match_experiment=True)
    request = {'lane': bridge.LANE, 'execution': {'initial_cash': 100_000_000},
        'window': {'start': '2024-01-02', 'end': '2024-12-31'},
        'require_dependency_modules': True, 'experiment': second.definition}
    actual = provider_call(provider, request, tmp_path)
    assert actual['adapter'].specs[0].item_id == 'SECOND'
    assert actual['targets'].target_weight.eq(.5).all()
    assert provider['config']['item_id'] == 'FIXTURE'
    with pytest.raises(ValueError, match='definition absent'):
        provider_call(provider, {**request, 'experiment': {'item_id': 'UNKNOWN'}}, tmp_path)
    provider['config']['role'] = 'candidate'
    with pytest.raises(ValueError, match='only the true Base'):
        provider_call(provider, request, tmp_path)


def test_limited_serial_dispatch_is_frozen_and_does_not_relax_legacy_tasks(tmp_path):
    from datetime import datetime, timezone
    from quant_research.continuity.provider_binding import require_binding
    provider, _ = frozen(tmp_path)
    window = {'start': '2024-01-02', 'end': '2024-12-31'}
    market = tmp_path/'market.json'
    market.write_text(json.dumps({'schema': 'signal_fsta_market_v1', 'cohorts': {'2024': {'window': window}}}), encoding='utf8')
    provider = alter(provider, lambda packet: packet.update(market_ref=bridge.reference(market)))
    provider.update(function='prepare', strategy_id='fsta_nonbank_equal_weight_control_v1')
    provider['config'].update(item_id='FIXTURE', role='control')
    mandate = {'purpose': 'research', 'lane': bridge.LANE, 'target': 'research_base',
        'benchmarks': {'research_base': provider}, 'execution': {'initial_cash': 100_000_000},
        'period_coverage_policy': {'required': True},
        'efficiency_policy': {'execution_mode': 'signal_limited_serial_v1'}}
    task = {'scope': 'research', 'lane': bridge.LANE, 'started_at': datetime.now(timezone.utc).isoformat()}
    assert require_binding(task, mandate, tmp_path, dispatch=True) is None
    legacy = deepcopy(mandate); legacy['efficiency_policy'] = {}
    with pytest.raises(ValueError, match='pool binding is required'):
        require_binding(task, legacy, tmp_path, dispatch=True)
    with pytest.raises(ValueError, match='conflicts with the task'):
        require_binding({**task, 'scope': 'historical_supplement'}, mandate, tmp_path, dispatch=True)
    mandate['efficiency_policy']['require_provider_pool'] = True
    with pytest.raises(ValueError, match='conflicts with the task'):
        require_binding(task, mandate, tmp_path, dispatch=True)
    mandate['efficiency_policy'].pop('require_provider_pool')
    task['started_at'] = '2020-01-01T00:00:00+00:00'
    with pytest.raises(ValueError, match='time budget exhausted'):
        require_binding(task, mandate, tmp_path, dispatch=True)
    assert require_binding(task, mandate, tmp_path, dispatch=False) is None  # finish already completed work
