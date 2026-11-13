"""Negative checks at the real public/frozen boundary, plus causal PIT cases."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime import adapter
from quant_research_signals import model, native, operators, pit
from quant_research.continuity.contracts import environment_identity
from quant_research.continuity.execution import provider_call
from quant_research.continuity.financial_identity import financial_runtime


def ref(path):
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size}


def frozen(tmp_path, scale):
    root = tmp_path / str(scale)
    root.mkdir()
    mappings = {}
    for name in adapter.source_identity():
        source = Path(__import__(name, fromlist=["__file__"]).__file__)
        raw = source.read_text(encoding="utf-8")
        if name.endswith(".operators"):
            raw = raw.replace("return float(np.sqrt(max(0., weights @ covariance @ weights)))",
                              f"return {scale} * float(np.sqrt(max(0., weights @ covariance @ weights)))")
        target = root / (name+".py")
        target.write_text(raw, encoding="utf-8")
        mappings[name] = ref(target)
    entry = root / "entry.py"
    entry.write_text("from quant_research_signal_runtime import adapter\n"
                     "from quant_research_signals import operators\nimport numpy as np\n"
                     "def prepare(request):\n"
                     "    adapter.verify_code(request['config']['code_files'], operators.covariance_sigma)\n"
                     "    return {'value': operators.covariance_sigma(np.array([1.]), np.array([[4.]]))}\n", encoding="utf-8")
    return {"entrypoint": ref(entry), "function": "prepare", "config": {
                "code_files": {k: v["sha256"] for k, v in mappings.items()}},
            "dependency_mode": "frozen", "dependency_modules": mappings,
            "dependencies": list(mappings.values())}


def test_frozen_old_new_old_with_actual_provider_loader(tmp_path):
    before = financial_runtime()
    first, second = frozen(tmp_path, 1), frozen(tmp_path, 2)
    req = {"require_dependency_modules": True}
    assert provider_call(first, req, tmp_path)["value"] == 2.
    assert provider_call(second, req, tmp_path)["value"] == 4.
    assert provider_call(first, req, tmp_path)["value"] == 2.
    assert financial_runtime() == before
    assert operators.covariance_sigma(np.array([1.]), np.array([[4.]])) == 2.


@pytest.mark.parametrize('missing', ['quant_research_signals.model', 'quant_research_signal_runtime.release'])
def test_missing_transitive_dependency_and_wrong_sha_refused(tmp_path, missing):
    provider = frozen(tmp_path, 1)
    provider["config"]["code_files"].pop(missing)
    with pytest.raises(ValueError, match="unreported transitive"):
        provider_call(provider, {"require_dependency_modules": True}, tmp_path)
    provider = frozen(tmp_path, 2)
    provider["config"]["code_files"]["quant_research_signals.operators"] = "0"*64
    with pytest.raises(ValueError, match="actual dependency differs"):
        provider_call(provider, {"require_dependency_modules": True}, tmp_path)


def test_runtime_package_identity_is_mandatory(tmp_path):
    provider = frozen(tmp_path, 1)
    provider['config']['code_files'].pop('quant_research_signal_runtime')
    with pytest.raises(ValueError, match='missing mechanism/adapter/package identity'):
        provider_call(provider, {'require_dependency_modules': True}, tmp_path)


def test_new_declared_signal_member_loads_without_a_second_manual_import_list(monkeypatch):
    import sys
    identity = adapter.source_identity()
    member = 'quant_research_signals.fire_deployed'
    monkeypatch.delitem(sys.modules, member, raising=False)
    adapter.verify_code(identity, native.trend_confirmation)
    assert member in sys.modules


@pytest.mark.parametrize('member', ['quant_research_signals.fire_deployed',
                                  'quant_research_signals.missing_dependency',
                                  'quant_research_signals...outside'])
def test_lazy_member_rejects_changed_or_undeclared_bytes_before_import(monkeypatch, member):
    import sys
    identity = adapter.source_identity()
    monkeypatch.delitem(sys.modules, member, raising=False)
    identity[member] = '0'*64
    with pytest.raises(ValueError, match='undeclared or changed signal dependency'):
        adapter.verify_code(identity, native.trend_confirmation)
    assert member not in sys.modules


def releases():
    return pd.DataFrame({"asset": "X", "series": "claims", "period": pd.to_datetime([
        "2025-01-01", "2025-01-08", "2025-01-08"], utc=True), "release_id": ["a", "b", "b2"],
        "available_at": pd.to_datetime(["2025-01-09", "2025-01-16", "2025-01-23"], utc=True),
        "collected_at": [None]*3, "revision": [0, 0, 1], "value": [1., 2., 20.], "source_ref": ["sha-a", "sha-b", "sha-b2"]})


def test_visibility_filters_before_revision_selection_and_distinct_period_count():
    frame = releases()
    before = pit.visible_releases(frame, "2025-01-17T00:00Z", count=2)
    pd.testing.assert_frame_equal(before, frame.iloc[:2], check_exact=True)
    after = pit.visible_releases(frame, "2025-01-24T00:00Z", count=2)
    assert after.value.tolist() == [1., 20.]
    assert pit.visible_releases(frame, "2025-01-24T00:00Z", count=2, mode="events").value.tolist() == [2., 20.]
    pd.testing.assert_frame_equal(before, pit.visible_releases(frame.iloc[:2], "2025-01-17T00:00Z", count=2))


def test_pit_conflicts_timezone_and_exact_expiry_boundary():
    f = releases()
    with pytest.raises(ValueError, match="ambiguous"):
        pit.visible_releases(pd.concat([f, f.iloc[[0]]]), "2025-01-24T00:00Z", count=2)
    with pytest.raises(ValueError, match="timezone"):
        pit.visible_releases(f, "2025-01-24", count=2)
    v = pit.visible_releases(f, "2025-01-24T00:00Z", count=2, max_age="15d")
    assert v.value.tolist() == [1., 20.]
    assert pit.visible_releases(f, "2025-01-24T00:00:01Z", count=2, max_age="15d").value.tolist() == [20.]


def test_fingerprint_and_diagnostics_respect_actual_decisions():
    t = pd.DataFrame({"A": [0., 1., 1., 0.]}, index=pd.date_range("2025-01-01", periods=4))
    d = t.index[[1, 2]]
    assert adapter.diagnostics({"x": t}, d)["x"]["target_change_count"] == 0
    assert adapter.fingerprint(t) != adapter.fingerprint(t.astype("float32"))
    assert adapter.fingerprint(t) != adapter.fingerprint(t.iloc[::-1])


def admitted(tmp_path):
    source = tmp_path/'input.json'
    source.write_text('{"fixture":"admitted deterministic panel"}', encoding='utf-8')
    # Actual admitted exchange calendars carry explicit sessions, not a pandas
    # BusinessDay generator frequency (which also ignores exchange holidays).
    days = pd.DatetimeIndex(pd.bdate_range('2021-07-01', periods=40).to_numpy())
    codes = pd.Index(list('ABCDEF'))
    panel = pd.DataFrame(np.tile(np.arange(6, dtype=float), (len(days), 1)), index=days, columns=codes)
    values = {'calendar': days, 'codes': codes, 'family': pd.Series(list('abcdef'), index=codes),
              'features': {'driver': panel}, 'eligible': panel.notna(), 'score': panel*.1,
              'mom': panel+1., 'mom126': panel+1.}
    definition = {'item_id': 'fixture', 'lane': 'trend_following', 'hypothesis': 'fixture only',
                  'formula': 'rank and fixed family cap', 'formula_key': 'fixture:driver', 'comparison': 'same inputs'}
    references = {'source': ref(source)}
    spec = model.SignalSpec(definition, native.trend_confirmation, {'key': 'driver'},
                            {'source': references['source']['sha256'], 'prepared_values': adapter.fingerprint(values)},
                            adapter.source_identity(), {'timezone': 'Asia/Shanghai', 'information_cutoff': '15:00', 'execution': 'next open'},
                            ('candidate', 'control', 'reverse'), ('fixture',), environment=environment_identity())
    return spec, model.AdmittedInput(values, references, ('fixture',))


def test_public_api_exact_roles_and_no_decision_is_not_exit(tmp_path):
    spec, view = admitted(tmp_path)
    result = adapter.build_signal(spec, view)
    assert len(result.decisions) == 8
    target = result.targets['candidate']
    pd.testing.assert_series_equal(target.iloc[0], target.iloc[1], check_names=False, check_exact=True)
    assert result.explanation['diagnostics']['candidate']['actual_turnover'] is None
    assert result.identity['executed_parameters'] == {'key': 'driver'}


@pytest.mark.parametrize('change,pattern', [
    ({'schema': 99}, 'schema'), ({'environment': {}}, 'environment'),
    ({'capability': 'policy_inputs'}, 'stateful'), ({'definition': {}}, 'definition'),
    ({'clock': {'timezone': 'Asia/Shanghai'}}, 'clock'),
    ({'parameters': {'key': 'driver', 'misspelled': 1}}, 'unexpected keyword'),
])
def test_direct_call_cannot_omit_contract_checks(tmp_path, change, pattern):
    from dataclasses import replace
    spec, view = admitted(tmp_path)
    with pytest.raises((ValueError, TypeError), match=pattern):
        adapter.build_signal(replace(spec, **change), view)


def test_mutated_inputs_missing_reference_and_claimed_pass_are_not_authority(tmp_path):
    from dataclasses import replace
    spec, view = admitted(tmp_path)
    view.values['score'].iloc[0, 0] += 1
    with pytest.raises(ValueError, match='prepared input changed'):
        adapter.build_signal(spec, view)
    # An arbitrary caller certificate cannot substitute for the bound input.
    view.values['passed'] = True
    with pytest.raises(ValueError, match='prepared input changed'):
        adapter.build_signal(spec, view)
    with pytest.raises(ValueError, match='input declaration'):
        adapter.build_signal(replace(spec, input_hashes={}), view)


def test_public_identity_builder_is_not_a_mutation_certificate(tmp_path):
    from dataclasses import replace
    spec, view = admitted(tmp_path)
    bound = adapter.specification_identity(view)
    spec = replace(spec, **bound)
    adapter.build_signal(spec, view)
    view.values['score'].iloc[0, 0] += 1
    with pytest.raises(ValueError, match='prepared input changed'):
        adapter.build_signal(spec, view)


def test_loaded_function_must_match_declared_disk_source(tmp_path, monkeypatch):
    # Simulate code edited after import. The old guard (file SHA only) would
    # incorrectly certify these old function objects as the changed source.
    changed = tmp_path/'operators.py'
    text = Path(operators.__file__).read_text(encoding='utf-8')
    changed.write_text(text.replace('return float(np.sqrt(max(0., weights @ covariance @ weights)))',
                                    'return 2 * float(np.sqrt(max(0., weights @ covariance @ weights)))'), encoding='utf-8')
    identity = adapter.source_identity()
    identity['quant_research_signals.operators'] = ref(changed)['sha256']
    monkeypatch.setattr(operators, '__file__', str(changed))
    with pytest.raises(ValueError, match='loaded function differs'):
        adapter.verify_code(identity, operators.covariance_sigma)


def test_future_append_cannot_change_fixed_range_and_source_gap_refuses(tmp_path):
    spec, view = admitted(tmp_path)
    original = native.trend_confirmation(view.values, key='driver', end='2021-07-30')
    extended = dict(view.values)
    tail = pd.bdate_range('2021-09-01', periods=10)
    for name in ('eligible', 'score', 'mom', 'mom126'):
        f = view.values[name]
        extra = pd.DataFrame(999 if name != 'eligible' else True, index=tail, columns=f.columns)
        extended[name] = pd.concat([f, extra])
    extended['calendar'] = view.values['calendar'].append(tail)
    f = view.values['features']['driver']
    extended['features'] = {'driver': pd.concat([f, pd.DataFrame(-999., index=tail, columns=f.columns)])}
    later = native.trend_confirmation(extended, key='driver', end='2021-07-30')
    for role in original.targets:
        pd.testing.assert_frame_equal(original.targets[role], later.targets[role], check_exact=True)
        pd.testing.assert_frame_equal(original.receipts[role], later.receipts[role], check_exact=True)
    broken = dict(view.values)
    broken['features'] = {'driver': f*np.nan}
    with pytest.raises(ValueError, match='too few source-qualified'):
        native.trend_confirmation(broken, key='driver')


def test_list_valued_provenance_is_hashed_by_value_not_object_address():
    a = pd.DataFrame({'proofs': [np.array(['a', 'b'], dtype=object)]})
    b = pd.DataFrame({'proofs': [np.array(['a', 'b'], dtype=object)]})
    assert adapter.fingerprint(a) == adapter.fingerprint(b)
    b.iloc[0, 0][0] = 'different'
    assert adapter.fingerprint(a) != adapter.fingerprint(b)


def test_batch_and_single_use_same_validation_and_keep_receipts_separate(tmp_path):
    from dataclasses import replace
    spec, view = admitted(tmp_path)
    variant = replace(spec, mechanism=native.etf_rotation)
    batches = adapter.build_signals((spec, variant), view)
    for item, one in zip(batches, (spec, variant)):
        separate = adapter.build_signal(one, view)
        for role in one.roles:
            pd.testing.assert_frame_equal(item.targets[role], separate.targets[role], check_exact=True)
            pd.testing.assert_frame_equal(item.receipts[role], separate.receipts[role], check_exact=True)
    with pytest.raises(ValueError, match='schema'):
        adapter.build_signals((spec, replace(variant, schema=0)), view)
    target, details = adapter.legacy_output(batches[0], 'candidate')
    target.iloc[0, 0] = 999
    details['receipt'].iloc[0, 1] = -999
    assert batches[0].targets['candidate'].iloc[0, 0] != 999
    assert batches[0].receipts['candidate'].iloc[0, 1] != -999


def test_role_implementation_preserves_absence_and_default_at_legacy_boundary(tmp_path):
    from dataclasses import replace
    spec, view = admitted(tmp_path)
    bundle = adapter.build_signal(spec, view)
    default = {'version': 2}
    candidate = {'version': 2, 'required_instruments': ['511260.SH']}
    bundle = replace(bundle, implementation=default,
                     role_implementation={'candidate': candidate, 'control': None})
    assert adapter.legacy_output(bundle, 'candidate')[1]['implementation'] == candidate
    assert 'implementation' not in adapter.legacy_output(bundle, 'control')[1]
    assert adapter.legacy_output(bundle, 'reverse')[1]['implementation'] == default
    with pytest.raises(ValueError, match='unknown bundle role'):
        adapter.legacy_output(bundle, 'unknown')

    invalid = replace(spec, mechanism=lambda values, **kw: replace(
        native.trend_confirmation(values, **kw), role_implementation={'unknown': {}}))
    with pytest.raises(ValueError, match='role implementation'):
        adapter._calculate(invalid, view)


def test_common_cap_zero_vol_conventions_are_explicit():
    raw = {'a': np.array([.4, .1]), 'b': np.array([.2, .3])}
    base, covariance = np.array([.4, .1]), np.zeros((2, 2))
    default, _ = operators.common_risk_cap(raw, base, covariance)
    retained, _ = operators.common_risk_cap(raw, base, covariance, zero_vol_scale=1., gross_limit=1.)
    assert not default['a'].any()
    np.testing.assert_array_equal(retained['a'], raw['a'])


def test_equal_targets_different_receipts_must_have_different_account_identity(tmp_path):
    from types import SimpleNamespace
    from quant_research.runner import account_identity
    spec, view = admitted(tmp_path)
    bundle = adapter.build_signal(spec, view)
    target, details = adapter.legacy_output(bundle, 'control')
    account = SimpleNamespace(sources={'fixture': 'sha'}, is_fire=False, initial_cash=50000.)
    one = account_identity(account, target, details, cost=1., delay=1, withdrawal=False, computation_files=spec.code_files)
    details['receipt'].iloc[0, details['receipt'].columns.get_loc('feature_std')] += 1.
    two = account_identity(account, target, details, cost=1., delay=1, withdrawal=False, computation_files=spec.code_files)
    assert one['targets'] == two['targets']
    assert one['formation_receipt'] != two['formation_receipt']
