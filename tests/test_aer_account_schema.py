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


def test_additional_quote_keys_require_exact_frozen_base_quotes():
    days = pd.DatetimeIndex(pd.bdate_range('2024-01-02', periods=3).tolist())
    quotes = pd.DataFrame({'trade_date': days, 'ts_code': 'ETF', 'raw_open': [1., 2., 3.],
        'raw_close': [1., 2., 3.], 'raw_pre_close': [1., 2., 3.], 'raw_volume': [100., 200., 300.],
        'observed_quote': True, 'eligible': True})
    base = quotes.rename(columns={'raw_open': 'open', 'raw_close': 'close',
                                 'raw_pre_close': 'pre_close', 'raw_volume': 'volume'}).drop(columns='eligible')
    marks = quotes[['trade_date', 'ts_code', 'eligible']].copy()
    before = quotes.copy(deep=True)
    aer_provider._quote_subset(quotes, quotes.iloc[:1], fallback_base_quotes=base, fallback_execution_marks=marks)
    pd.testing.assert_frame_equal(quotes, before, check_exact=True)
    with pytest.raises(EvidenceError, match='keys leave'):
        aer_provider._quote_subset(quotes, quotes.iloc[:1])
    wrong = base.copy()
    wrong.loc[1, 'open'] += 1e-15
    with pytest.raises(AssertionError):
        aer_provider._quote_subset(quotes, quotes.iloc[:1], fallback_base_quotes=wrong, fallback_execution_marks=marks)
    with pytest.raises(EvidenceError, match='source coverage'):
        aer_provider._quote_subset(quotes, quotes.iloc[:1], fallback_base_quotes=base.iloc[:1], fallback_execution_marks=marks)
    changed_shared = quotes.copy()
    changed_shared.loc[0, 'eligible'] = False
    with pytest.raises(AssertionError):
        aer_provider._quote_subset(changed_shared, quotes.iloc[:1], fallback_base_quotes=base, fallback_execution_marks=marks)
    changed_extra = quotes.copy()
    changed_extra.loc[1, 'eligible'] = False
    with pytest.raises(AssertionError):
        aer_provider._quote_subset(changed_extra, quotes.iloc[:1], fallback_base_quotes=base, fallback_execution_marks=marks)
    with pytest.raises(EvidenceError, match='formation eligibility'):
        aer_provider._quote_subset(quotes, quotes.iloc[:1], fallback_base_quotes=base)


@pytest.mark.parametrize('use_schema', [False, True])
@pytest.mark.parametrize('role', ['base', 'candidate'])
def test_public_prepare_applies_schema_after_the_original_inputs(saved_schema, monkeypatch, use_schema, role):
    f = saved_schema
    receipt = f.receipt.assign(instruction_status='RETURNED_ORIGINAL_TARGET', actual_target_event=True)
    old = SimpleNamespace(snapshot=f.snapshot, initial_cash=50000.)
    native_targets = f.targets.rename_axis('formation_date')
    prepared = {'adapter': old, 'targets': native_targets, 'details': {'decisions': f.days, 'receipt': receipt},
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
    monkeypatch.setattr(aer_provider, 'specification', lambda body: SimpleNamespace(
        preparation=lambda values, **kwargs: {'base': f.targets.copy()}, preparation_parameters={}, roles=('information',)))
    monkeypatch.setattr(aer_provider.adapter, 'build_signal_once', lambda *args: SimpleNamespace(identity={}))
    monkeypatch.setattr(aer_provider.adapter, 'legacy_output', lambda *args: (
        f.targets.copy(), {'decisions': f.days, 'receipt': f.receipt.copy()}))
    from quant_research.continuity import implementation
    monkeypatch.setattr(implementation, 'prepare_check', lambda *args: {'status': 'passed'})
    scope = {'rule': 'signal_limited_adoption_v1', 'lane': aer_provider.LANE, 'capability': 'weights',
        'account_model': 'aer_actual_daily_etf', 'initial_cash': 50000., 'concurrency': 1,
        'budget_basis': 'fixture', 'stop_rule': 'fixture', 'limitations': ['fixture'], 'prepare_seconds': 30,
        'task_seconds': 60, 'process_tree_rss_bytes': 2**30, 'max_rows': 100, 'max_sessions': 30, 'max_definitions': 2}
    window = {'start': '2024-01-02', 'end': '2024-01-04'}
    config = {key: {'path': key, 'sha256': 'frozen'} for key in
              ('decisions_ref', 'batch_result_ref', 'calendar_ref')}
    config['finite_c889_representation'] = {'base_preparation_ref': {'path': 'original-proof', 'sha256': 'frozen'}}
    cohort = {'window': window, 'base_config': config, 'roles': {'candidate': {}}, 'dependencies': [],
              'references': {}, 'formats': {}, 'limitations': []}
    if use_schema:
        cohort['account_schema'] = f.schema
    packet = {'schema': aer_provider.SCHEMA, 'scope': scope, 'runtime': runtime_identity(),
              'environment': environment_identity(), 'source_refs': [], 'cohorts': {'fixture': cohort}}
    path = f.root/'packet.json'
    path.write_text(json.dumps(packet), encoding='utf8')
    request = {'workspace': str(f.root), 'lane': aer_provider.LANE, 'execution': {'initial_cash': 50000.},
        'window': window, 'constraints': {},
        'config': {'packet_ref': aer_provider.reference(path), 'cohort': 'fixture', 'role': role}}
    result = aer_provider.prepare(request)
    pd.testing.assert_frame_equal(prepared['targets'], native_targets, check_exact=True)
    if use_schema:
        assert len(calls) == 1 and list(result['targets']) == ['A', 'B']
        assert result['targets'].B.eq(0).all()
        pd.testing.assert_frame_equal(result['targets'][['A']], f.targets, check_exact=True)
        if role == 'base':
            pd.testing.assert_frame_equal(result['details']['receipt'], f.receipt.assign(source_qualified=1), check_exact=True)
            pd.testing.assert_frame_equal(result['details']['source_receipt'], receipt, check_exact=True)
        else:
            pd.testing.assert_frame_equal(result['details']['receipt'], f.receipt, check_exact=True)
        assert result['account_schema_provenance']['finite_c889_representation'] == config['finite_c889_representation']
        assert result['adapter'].execution_sources == {'etf': f.snapshot.identity}
        assert result['adapter'].adv.iloc[-1].eq(1000000.).all()
    else:
        assert not calls
        pd.testing.assert_frame_equal(result['targets'], f.targets, check_exact=True)
        pd.testing.assert_frame_equal(result['details']['receipt'], receipt if role == 'base' else f.receipt, check_exact=True)
