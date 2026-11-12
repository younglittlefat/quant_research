"""Saved AER account serialization keeps the original mathematical inputs exact."""
from copy import deepcopy
import json
from types import SimpleNamespace

import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError
from quant_research.continuity.contracts import environment_identity, runtime_identity
from quant_research_signal_runtime import aer_provider


@pytest.fixture
def saved_schema(tmp_path):
    days = pd.DatetimeIndex(pd.bdate_range('2024-01-02', periods=3).tolist())
    targets = pd.DataFrame({'A': [.5, .6, .7]}, index=days)
    receipt = pd.DataFrame({'formation_date': days, 'gross': [.5, .6, .7]})
    saved_targets = targets.assign(B=0.).rename_axis('formation_date').reset_index()
    saved_receipt = receipt.assign(source_qualified=1)
    marks = pd.DataFrame([{'trade_date': date, 'ts_code': code, 'eligible': True,
                           'valuation_open': 10., 'valuation_close': 10.}
                          for date in days for code in ('A', 'B')])
    history = pd.bdate_range('2023-11-01', periods=50)
    amounts = pd.DataFrame([{'trade_date': date, 'ts_code': code, 'amount': 1000.}
                           for date in history for code in ('A', 'B')])
    tables = {'base_targets': saved_targets, 'base_receipt': saved_receipt,
              'execution_marks': marks, 'capacity_amounts': amounts,
              'base_quotes': marks[['trade_date', 'ts_code']]}
    refs = {}
    for name, frame in tables.items():
        path = tmp_path/(name+'.parquet')
        frame.to_parquet(path, index=False)
        refs[name] = aer_provider.reference(path)
    snapshot = SimpleNamespace(identity='frozen-snapshot', table=tables.__getitem__,
        manifest={'entries': {name: {'sha256': ref['sha256']} for name, ref in refs.items()}})
    schema = {'schema': 'aer_saved_account_schema_v1', **{name+'_ref': refs[name] for name in
              ('base_targets', 'base_receipt', 'execution_marks', 'capacity_amounts')}}
    return SimpleNamespace(days=days, targets=targets, receipt=receipt, schema=schema,
                           snapshot=snapshot, refs=refs, root=tmp_path)


def test_saved_schema_binds_exact_common_values_and_zero_extra_carriers(saved_schema):
    f = saved_schema
    before = f.targets.copy(deep=True)
    result = aer_provider._account_schema(f.schema, f.targets, f.receipt, f.snapshot, f.root)
    assert result['columns'] == ['A', 'B']
    pd.testing.assert_frame_equal(result['receipt'], f.receipt.assign(source_qualified=1), check_exact=True)
    pd.testing.assert_frame_equal(f.targets, before, check_exact=True)
    changed = f.targets.copy()
    changed.iloc[0, 0] += 1e-15
    with pytest.raises(AssertionError):
        aer_provider._account_schema(f.schema, changed, f.receipt, f.snapshot, f.root)


def test_nonzero_extra_carrier_is_rejected_even_with_a_valid_saved_hash(saved_schema):
    f = saved_schema
    path = f.root/'nonzero.parquet'
    f.targets.assign(B=.01).rename_axis('formation_date').reset_index().to_parquet(path, index=False)
    schema = {**f.schema, 'base_targets_ref': aer_provider.reference(path)}
    with pytest.raises(EvidenceError, match='exact float64 zeros'):
        aer_provider._account_schema(schema, f.targets, f.receipt, f.snapshot, f.root)


@pytest.mark.parametrize('column,value', [('source_qualified', 0), ('unknown', 1)])
def test_saved_receipt_cannot_manufacture_other_fields_or_qualification(saved_schema, column, value):
    f = saved_schema
    path = f.root/'changed-receipt.parquet'
    f.receipt.assign(**{column: value}).to_parquet(path, index=False)
    schema = {**f.schema, 'base_receipt_ref': aer_provider.reference(path)}
    with pytest.raises(EvidenceError, match='original constant one|unknown Base receipt'):
        aer_provider._account_schema(schema, f.targets, f.receipt, f.snapshot, f.root)


def test_market_reference_must_name_the_original_snapshot_entry(saved_schema):
    f = saved_schema
    schema = {**f.schema, 'execution_marks_ref': f.refs['base_targets']}
    with pytest.raises(EvidenceError, match='frozen execution snapshot'):
        aer_provider._account_schema(schema, f.targets, f.receipt, f.snapshot, f.root)


@pytest.mark.parametrize('use_schema', [False, True])
def test_public_base_prepare_applies_schema_after_the_original_inputs(saved_schema, monkeypatch, use_schema):
    f = saved_schema
    receipt = f.receipt.assign(instruction_status='RETURNED_ORIGINAL_TARGET', actual_target_event=True)
    old = SimpleNamespace(snapshot=f.snapshot, initial_cash=50000.)
    prepared = {'adapter': old, 'targets': f.targets, 'details': {'decisions': f.days, 'receipt': receipt},
                'sessions': f.days}
    calls = []
    def account(snapshot, targets, initial_cash, refs):
        calls.append(targets.copy())
        quotes = {name: pd.DataFrame(10., index=targets.index, columns=targets.columns)
                  for name in ('open', 'close', 'pre_close', 'volume')}
        return SimpleNamespace(snapshot=snapshot, quotes=quotes, initial_cash=initial_cash,
                               sources={'etf': snapshot.identity})
    monkeypatch.setattr(aer_provider.aer_actual, 'ActualDailyETF', account)
    monkeypatch.setattr(aer_provider.aer_actual, 'prepare', lambda request: deepcopy(prepared))
    monkeypatch.setattr(aer_provider.adapter, 'read_inputs', lambda *args: SimpleNamespace(values={}))
    scope = {'rule': 'signal_limited_adoption_v1', 'lane': aer_provider.LANE, 'capability': 'weights',
        'account_model': 'aer_actual_daily_etf', 'initial_cash': 50000., 'concurrency': 1,
        'budget_basis': 'fixture', 'stop_rule': 'fixture', 'limitations': ['fixture'], 'prepare_seconds': 30,
        'task_seconds': 60, 'process_tree_rss_bytes': 2**30, 'max_rows': 100, 'max_sessions': 30, 'max_definitions': 2}
    window = {'start': '2024-01-02', 'end': '2024-01-04'}
    config = {key: {'path': key, 'sha256': 'frozen'} for key in
              ('decisions_ref', 'batch_result_ref', 'calendar_ref')}
    config['finite_c889_representation'] = {'base_preparation_ref': {'path': 'original-proof', 'sha256': 'frozen'}}
    cohort = {'window': window, 'base_config': config, 'roles': {}, 'dependencies': [],
              'references': {}, 'formats': {}, 'limitations': []}
    if use_schema:
        cohort['account_schema'] = f.schema
    packet = {'schema': aer_provider.SCHEMA, 'scope': scope, 'runtime': runtime_identity(),
              'environment': environment_identity(), 'source_refs': [], 'cohorts': {'fixture': cohort}}
    path = f.root/'packet.json'
    path.write_text(json.dumps(packet), encoding='utf8')
    request = {'workspace': str(f.root), 'lane': aer_provider.LANE, 'execution': {'initial_cash': 50000.},
        'window': window, 'config': {'packet_ref': aer_provider.reference(path), 'cohort': 'fixture', 'role': 'base'}}
    result = aer_provider.prepare(request)
    pd.testing.assert_frame_equal(f.targets, prepared['targets'], check_exact=True)
    if use_schema:
        assert len(calls) == 1 and list(result['targets']) == ['A', 'B']
        assert result['targets'].B.eq(0).all()
        pd.testing.assert_frame_equal(result['targets'][['A']], f.targets, check_exact=True)
        pd.testing.assert_frame_equal(result['details']['receipt'], f.receipt.assign(source_qualified=1), check_exact=True)
        pd.testing.assert_frame_equal(result['details']['source_receipt'], receipt, check_exact=True)
        assert result['account_schema_provenance']['finite_c889_representation'] == config['finite_c889_representation']
        assert result['adapter'].execution_sources == {'etf': f.snapshot.identity}
        assert result['adapter'].adv.iloc[-1].eq(1000000.).all()
    else:
        assert not calls
        pd.testing.assert_frame_equal(result['targets'], f.targets, check_exact=True)
        pd.testing.assert_frame_equal(result['details']['receipt'], receipt, check_exact=True)
