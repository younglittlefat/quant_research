"""Saved AER account serialization keeps the original mathematical inputs exact."""
from copy import deepcopy
import json
from types import SimpleNamespace

import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.continuity.contracts import environment_identity, runtime_identity
from quant_research_signal_runtime import aer_provider
from quant_research.runner import frame_identity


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
              'base_quotes': marks[['trade_date', 'ts_code']].assign(
                  open=10., close=10., pre_close=10., volume=1000., observed_quote=True)}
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


@pytest.mark.parametrize('case', ['valid_prefix', 'nonempty', 'positive', 'earlier_positive',
                                'after_quote', 'earlier_snapshot_quote', 'eligible'])
def test_public_source_boundary_only_accepts_provably_unheld_missing_prefix(case, monkeypatch):
    from quant_research.continuity import execution
    days = pd.DatetimeIndex(pd.bdate_range('2024-01-02', periods=4).tolist())
    targets = pd.DataFrame({'A': [0., 0., .5, .5]}, index=days)
    price = pd.DataFrame({'A': [float('nan'), float('nan'), 10., 10.]}, index=days)
    eligible = pd.DataFrame({'A': [False, False, True, True]}, index=days)
    initial_positions = {}
    if case == 'nonempty':
        initial_positions = {'A': 100}
    if case == 'positive':
        targets.iloc[1, 0] = 1e-15
    if case == 'earlier_positive':
        targets.iloc[0, 0] = .01
    if case == 'after_quote':
        price.iloc[0, 0] = 10.
    if case == 'eligible':
        eligible.iloc[0, 0] = True
    raw = pd.DataFrame({'trade_date': days, 'ts_code': 'A', 'open': price.A.to_numpy(),
        'close': price.A.to_numpy(), 'pre_close': price.A.to_numpy(), 'observed_quote': price.A.notna().to_numpy()})
    if case == 'earlier_snapshot_quote':
        raw = pd.concat([raw, pd.DataFrame({'trade_date': [pd.Timestamp('2023-12-29')], 'ts_code': ['A'],
            'open': [10.], 'close': [10.], 'pre_close': [10.], 'observed_quote': [True]})], ignore_index=True)
    quotes = {key: price.copy() for key in ('open', 'close', 'pre_close')}
    quotes['volume'] = pd.DataFrame(1000., index=days, columns=['A'])
    account = SimpleNamespace(lane=aer_provider.LANE, initial_cash=50000., sources={'etf': 'frozen'},
        snapshot=SimpleNamespace(table=lambda name: raw), quotes=quotes, preflight=lambda *args: {},
        session={'clock': 'first_tradable_print', 'eligible': eligible,
                 'valuation_open': price.copy(), 'valuation_close': price.copy()})
    request = {'lane': aer_provider.LANE, 'window': {'start': '2024-01-02', 'end': '2024-01-05'},
        'execution': {'initial_cash': 50000., 'initial_positions': initial_positions}, 'constraints': {'max_gross': 1.}}
    def provider_call(provider, actual_request, workspace):
        report = aer_provider._account_source_preflight(account, targets, [], actual_request['execution'])
        return {'adapter': account, 'targets': targets, 'details': {}, 'sessions': days, 'source_preflight': report}
    monkeypatch.setattr(execution, 'provider_call', provider_call)
    if case != 'valid_prefix':
        with pytest.raises(EvidenceError, match='empty account|unresolved execution inputs'):
            execution.prepare({}, request, '.', role='base')
        return
    result = execution.prepare({}, request, '.', role='base')
    report = result['source_preflight']
    assert report['execution_inputs_ready'] and not report['quote_complete']
    assert report['original_unresolved_input_cells'] == 6 and report['unresolved_input_cells'] == 0
    assert report['provably_unheld_missing_prefix']['cells'] == 6
    assert sum(row['count'] for row in report['missing']) == 6
    assert price.iloc[:2].isna().all().all() and targets.iloc[:2].eq(0).all().all()


@pytest.mark.parametrize('case', ['prefix_absent', 'later_absent', 'source_nan', 'nonbinary', 'string', 'integer'])
def test_public_prepare_distinguishes_absent_keys_from_invalid_source_flags(saved_schema, monkeypatch, case):
    from quant_research.continuity import execution
    f = saved_schema
    tables = {name: f.snapshot.table(name).copy() for name in f.refs}
    marks, raw = tables['execution_marks'], tables['base_quotes']
    first_b = marks.ts_code.eq('B') & marks.trade_date.eq(f.days[0])
    if case == 'prefix_absent':
        tables['execution_marks'] = marks.loc[~first_b].copy()
        raw_b = raw.ts_code.eq('B') & raw.trade_date.eq(f.days[0])
        raw.loc[raw_b, ['open', 'close', 'pre_close']] = float('nan')
        raw.loc[raw_b, 'observed_quote'] = False
    if case == 'later_absent':
        tables['execution_marks'] = marks.loc[~(marks.ts_code.eq('B') & marks.trade_date.eq(f.days[1]))].copy()
    if case == 'source_nan':
        marks['eligible'] = marks.eligible.astype(object)
        marks.loc[first_b, 'eligible'] = None
    if case in ('nonbinary', 'integer'):
        marks['eligible'] = marks.eligible.astype('int64')
        if case == 'nonbinary':
            marks.loc[first_b, 'eligible'] = 2
    if case == 'string':
        marks['eligible'] = marks.eligible.astype(str)
    refs = {}
    for name in ('execution_marks', 'capacity_amounts'):
        path = f.root/(case+'-'+name+'.parquet')
        tables[name].to_parquet(path, index=False)
        refs[name] = aer_provider.reference(path)
    snapshot = SimpleNamespace(identity='original-snapshot', table=tables.__getitem__,
        manifest={'entries': {name: {'sha256': ref['sha256']} for name, ref in refs.items()}})
    schema = {**f.schema, **{name+'_ref': ref for name, ref in refs.items()}}
    validated = aer_provider._account_schema(schema, f.targets, f.receipt, snapshot, f.root)
    def account(actual_snapshot, targets, initial_cash, source_refs):
        quote_frame = actual_snapshot.table('base_quotes')
        quotes = {field: quote_frame.pivot(index='trade_date', columns='ts_code', values=field).reindex(
            index=targets.index, columns=targets.columns) for field in ('open', 'close', 'pre_close', 'volume')}
        return SimpleNamespace(snapshot=actual_snapshot, quotes=quotes, initial_cash=initial_cash,
            lane=aer_provider.LANE, sources={'etf': actual_snapshot.identity}, preflight=lambda *args: {})
    monkeypatch.setattr(aer_provider.aer_actual, 'ActualDailyETF', account)
    prepared = {'adapter': SimpleNamespace(snapshot=snapshot, initial_cash=50000.), 'targets': f.targets,
                'details': {'receipt': f.receipt}, 'sessions': f.days}
    config = {key: {'path': key, 'sha256': 'frozen'} for key in
              ('decisions_ref', 'batch_result_ref', 'calendar_ref')}
    request = {'lane': aer_provider.LANE, 'window': {'start': '2024-01-02', 'end': '2024-01-04'},
               'execution': {'initial_cash': 50000.}, 'constraints': {'max_gross': 1.}}
    monkeypatch.setattr(execution, 'provider_call', lambda provider, actual_request, workspace:
        aer_provider._serialize_account(prepared, schema, validated, config, actual_request, base=True))
    if case not in ('prefix_absent', 'integer'):
        with pytest.raises(EvidenceError, match='source eligibility|session key is absent'):
            execution.prepare({}, request, f.root, role='base')
        return
    result = execution.prepare({}, request, f.root, role='base')
    report = result['source_preflight']
    assert all(dtype == bool for dtype in result['adapter'].session['eligible'].dtypes)
    if case == 'prefix_absent':
        assert report['absent_session_keys_projected_unavailable']['keys'] == 1
        assert not result['adapter'].session['eligible'].at[f.days[0], 'B']
        assert pd.isna(result['adapter'].quotes['open'].at[f.days[0], 'B'])
    else:
        assert report['absent_session_keys_projected_unavailable']['keys'] == 0


@pytest.mark.parametrize('use_schema', [False, True])
@pytest.mark.parametrize('role', ['base', 'candidate', 'control:matched'])
def test_public_prepare_applies_schema_after_the_original_inputs(saved_schema, monkeypatch, use_schema, role):
    f = saved_schema
    math_columns = ['A', *[f'MATH_{number:02d}' for number in range(43)]]
    account_columns = [*math_columns, 'B', *[f'SERIAL_{number:02d}' for number in range(6)]]
    f.targets = f.targets.reindex(columns=math_columns, fill_value=0.)
    tables, market_refs = {}, {}
    for name in ('base_quotes', 'execution_marks', 'capacity_amounts'):
        source = f.snapshot.table(name)
        template = source.loc[source.ts_code.eq('A')]
        tables[name] = pd.concat([template.assign(ts_code=code) for code in account_columns], ignore_index=True)
        path = f.root/('wire51-'+name+'.parquet')
        tables[name].to_parquet(path, index=False)
        market_refs[name] = aer_provider.reference(path)
    saved_targets = f.targets.reindex(columns=account_columns, fill_value=0.)
    path = f.root/'wire51-base-targets.parquet'
    saved_targets.rename_axis('formation_date').reset_index().to_parquet(path, index=False)
    f.schema = {**f.schema, 'base_targets_ref': aer_provider.reference(path),
        **{name+'_ref': market_refs[name] for name in ('execution_marks', 'capacity_amounts')}}
    f.snapshot = SimpleNamespace(identity='frozen-snapshot-51', table=tables.__getitem__,
        manifest={'entries': {name: {'sha256': ref['sha256']} for name, ref in market_refs.items()}})
    declaration = {'version': 2, 'signal_start': str(f.days[0].date()),
                   'required_instruments': ['A'], 'participation': {'A': 'new_trade'}}
    constraints = {'assets': math_columns, 'holding_sessions': [1, 252], 'max_gross': 1.}
    receipt = f.receipt.assign(instruction_status='RETURNED_ORIGINAL_TARGET', actual_target_event=True)
    old = SimpleNamespace(snapshot=f.snapshot, initial_cash=50000., lane=aer_provider.LANE)
    native_targets = f.targets.rename_axis('formation_date')
    prepared = {'adapter': old, 'targets': native_targets, 'details': {'decisions': f.days, 'receipt': receipt},
                'sessions': f.days}
    calls = []
    def account(snapshot, targets, initial_cash, refs):
        calls.append(targets.copy())
        quotes = {name: pd.DataFrame(10., index=targets.index, columns=targets.columns)
                  for name in ('open', 'close', 'pre_close', 'volume')}
        return SimpleNamespace(snapshot=snapshot, quotes=quotes, initial_cash=initial_cash,
                               lane=aer_provider.LANE, sources={'etf': snapshot.identity})
    monkeypatch.setattr(aer_provider.aer_actual, 'ActualDailyETF', account)
    monkeypatch.setattr(aer_provider.aer_actual, 'prepare', lambda request: deepcopy(prepared))
    monkeypatch.setattr(aer_provider.adapter, 'read_inputs', lambda *args: SimpleNamespace(values={}))
    monkeypatch.setattr(aer_provider, 'specification', lambda body: SimpleNamespace(
        preparation=lambda values, **kwargs: {'base': f.targets.copy()}, preparation_parameters={}, roles=('information',)))
    monkeypatch.setattr(aer_provider.adapter, 'build_signal_once', lambda *args: SimpleNamespace(identity={}))
    monkeypatch.setattr(aer_provider.adapter, 'legacy_output', lambda *args: (
        f.targets.copy(), {'decisions': f.days, 'receipt': f.receipt.copy(),
                           'implementation': deepcopy(declaration)}))
    scope = {'rule': 'signal_limited_adoption_v1', 'lane': aer_provider.LANE, 'capability': 'weights',
        'account_model': 'aer_actual_daily_etf', 'initial_cash': 50000., 'concurrency': 1,
        'budget_basis': 'fixture', 'stop_rule': 'fixture', 'limitations': ['fixture'], 'prepare_seconds': 30,
        'task_seconds': 60, 'process_tree_rss_bytes': 2**30, 'max_rows': 100, 'max_sessions': 30, 'max_definitions': 2}
    window = {'start': '2024-01-02', 'end': '2024-01-04'}
    config = {key: {'path': key, 'sha256': 'frozen'} for key in
              ('decisions_ref', 'batch_result_ref', 'calendar_ref')}
    config['finite_c889_representation'] = {'base_preparation_ref': {'path': 'original-proof', 'sha256': 'frozen'}}
    cohort = {'window': window, 'base_config': config,
              'roles': {'candidate': {}, 'control:matched': {}}, 'dependencies': [],
              'references': {}, 'formats': {}, 'limitations': []}
    if use_schema:
        cohort['account_schema'] = f.schema
    packet = {'schema': aer_provider.SCHEMA, 'scope': scope, 'runtime': runtime_identity(),
              'environment': environment_identity(), 'source_refs': [], 'cohorts': {'fixture': cohort}}
    path = f.root/'packet.json'
    path.write_text(json.dumps(packet), encoding='utf8')
    request = {'workspace': str(f.root), 'lane': aer_provider.LANE, 'execution': {'initial_cash': 50000.},
        'window': window, 'constraints': constraints,
        'config': {'packet_ref': aer_provider.reference(path), 'cohort': 'fixture', 'role': role}}
    result = aer_provider.prepare(request)
    pd.testing.assert_frame_equal(prepared['targets'], native_targets, check_exact=True)
    if use_schema:
        assert len(calls) == 1 and list(result['targets']) == account_columns
        assert result['targets'].shape[1] == 51
        assert result['targets'].B.eq(0).all()
        pd.testing.assert_frame_equal(result['targets'][math_columns], f.targets, check_exact=True)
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
    assert f.targets.shape[1] == 44 and request['constraints'] == constraints
    assert set(request['constraints']['assets']) == set(math_columns)
    assert not set(account_columns[44:]).intersection(request['constraints']['assets'])
    if role != 'base':
        check = result['details']['_implementation_check']
        assert check['status'] == 'passed' and check['declaration'] == declaration
        assert check['targets_sha256'] == frame_identity(result['targets'])
        assert check['receipt_sha256'] == frame_identity(result['details']['receipt'])
        assert check['constraints_sha256'] == canonical_hash(constraints)
        assert check['required_target_schedule']['A'] == [
            [str(day.date()), float(weight)] for day, weight in f.targets.A.items()]
