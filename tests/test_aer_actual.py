"""Failure-boundary tests on captured real daily decisions, not eligibility fixtures."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from quant_research.adapters.storage import file_hash,write_json
from quant_research.core.experiment import EvidenceError
from quant_research.lanes.aer_actual import load_prefixes

CAPTURE=Path(__file__).resolve().parents[1]/'artifacts/aer-cohorts-v1/probe/decisions.jsonl'


@pytest.fixture
def prefix_rows():
    if not CAPTURE.exists(): pytest.skip('real daily capture is not restored')
    return [json.loads(line) for line in CAPTURE.read_text(encoding='utf-8').splitlines()]


def config(tmp_path,rows):
    path=tmp_path/'decisions.jsonl'
    path.write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf-8')
    result=tmp_path/'result.json'
    write_json(result,{'complete':True,'worker':{'completed_dates':len(rows)}})
    return {'decisions_ref':{'path':str(path),'sha256':file_hash(path)},
            'batch_result_ref':{'path':str(result),'sha256':file_hash(result)}}


def test_real_prefix_targets_and_freshness_preserved(tmp_path,prefix_rows):
    targets,receipts=load_prefixes(config(tmp_path,prefix_rows),tmp_path)
    assert targets.loc['2021-07-01','513500.SH']==.75
    assert targets.loc['2026-09-10','511260.SH']==1.
    assert len(targets)==8
    assert (receipts.basis_date<=receipts.formation_date).all()


@pytest.mark.parametrize('fault',['future_input','future_score','wrong_model','duplicate_day','extra_leverage'])
def test_actual_prefix_semantic_faults_rejected_even_with_valid_hash(tmp_path,prefix_rows,fault):
    rows=deepcopy(prefix_rows)
    if fault=='future_input': rows[0]['input_max_dates'][0]['max_date']='2021-07-02'
    elif fault=='future_score': rows[0]['decision']['metadata']['model_score_date']='2021-07-02'
    elif fault=='wrong_model': rows[0]['decision']['metadata']['source_model']='engineering_fixture'
    elif fault=='duplicate_day': rows.insert(1,deepcopy(rows[0]))
    elif fault=='extra_leverage': rows[0]['decision']['target_weights']['513500.SH']=1.
    with pytest.raises(EvidenceError): load_prefixes(config(tmp_path,rows),tmp_path)


def test_partial_worker_cannot_claim_complete_base(tmp_path,prefix_rows):
    c=config(tmp_path,prefix_rows)
    result=Path(c['batch_result_ref']['path'])
    write_json(result,{'complete':False,'worker':{'completed_dates':len(prefix_rows)}})
    c['batch_result_ref']['sha256']=file_hash(result)
    with pytest.raises(EvidenceError,match='incomplete'): load_prefixes(c,tmp_path)


def test_actual_provider_loads_its_preflight_without_package_context(tmp_path, monkeypatch):
    """Exercise the same source loader as real CLI run, using in-memory inputs."""
    import pandas as pd
    import quant_research.lanes.aer_actual as actual
    from quant_research.continuity.execution import provider_call

    days = pd.bdate_range('2024-01-02', periods=2)
    prices = pd.DataFrame({'trade_date': days, 'ts_code': ['ETF']*2,
                          'open': [10., 10.], 'close': [10., 10.],
                          'pre_close': [10., 10.], 'volume': [10000., 10000.]})
    class FakeSnapshot:
        identity = 'fixture-source'
        def __init__(self, path): pass
        def table(self, name): return prices
    class FakeAdapter:
        def __init__(self, snapshot, targets, initial_cash, refs):
            self.sources = {'fixture': snapshot.identity}
            self.quotes = {field: prices.pivot(index='trade_date', columns='ts_code', values=field)
                           for field in ['open', 'close', 'pre_close', 'volume']}
    monkeypatch.setattr('quant_research.adapters.storage.Snapshot', FakeSnapshot)
    source = Path(actual.__file__).read_text(encoding='utf-8')
    # Override only the expensive capture/account constructors; retain the
    # actual prepare function and imports under the real source loader.
    fixture = tmp_path/'provider.py'
    fixture.write_text(source+'\nfrom fixture_parts import FakeAdapter as ActualDailyETF, prefixes as load_prefixes\n', encoding='utf-8')
    import types, sys
    parts = types.ModuleType('fixture_parts')
    parts.FakeAdapter = FakeAdapter
    parts.prefixes = lambda c, w: (pd.DataFrame(.5, index=days, columns=['ETF']),
                                  pd.DataFrame({'formation_date': days}))
    monkeypatch.setitem(sys.modules, 'fixture_parts', parts)
    calendar = tmp_path/'calendar.json'
    write_json(calendar, {'rows': [{'cal_date': str(d.date()), 'is_open': 1} for d in days]})
    provider = {'entrypoint': {'path': str(fixture), 'sha256': file_hash(fixture)},
                'function': 'prepare', 'dependencies': [], 'config': {
                    'snapshot_root': str(tmp_path), 'snapshot_identity': 'fixture-source',
                    'calendar_ref': {'path': str(calendar), 'sha256': file_hash(calendar)},
                    'decisions_ref': {}, 'batch_result_ref': {}, 'execution_codes': ['ETF']}}
    result = provider_call(provider, {'window': {'start': '2024-01-02', 'end': '2024-01-03'},
        'execution': {'initial_cash': 50000.}, 'constraints': {'assets': ['ETF']}}, tmp_path)
    assert result['source_preflight']['execution_inputs_ready']
