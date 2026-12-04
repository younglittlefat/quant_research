"""Frozen trial identity rejects unapproved source bytes and incomplete comparisons."""

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
from shutil import copytree
import subprocess
import sys
from types import SimpleNamespace

import pytest
import pandas as pd

from quant_research_backtest_service.protocol import ServiceError
from quant_research_backtest_service.trend_opening_policy import POLICY
from quant_research_backtest_service import trend_round
from quant_research_backtest_service.trend_round import _audited_participation, _audit_passed, _identity, _object, _prepare, _regimes, _scenario_contract_matches, computation_files, matrix, suite_roles
from quant_research import runner as account_runner
from quant_research.adapters.storage import content_cache
from quant_research.core.experiment import canonical_hash
from quant_research.markets import trend_opening_policy as shared_opening
from quant_research_backtest_service import trend_opening_policy as service_opening
from quant_research_backtest_service.stress_reference import collect_reference, observe_trend
from quant_research_backtest_service.trend_attribution import POLICY as ATTRIBUTION_POLICY, AttributionUnavailable
from quant_research_signal_runtime.trend_spiral import suite_binding, INDUSTRY_POOL
from quant_research_signal_runtime.trend_growth_sources import POOL as GROWTH_POOL
from quant_research_signal_runtime.trend_mature_sources import POOL as MATURE_POOL, LISTED_POOL
from quant_research_signals.trend_eight_universe import EIGHT_SYMBOLS


class Archive:
    def __init__(self, paths):
        self.paths = paths

    def resolve(self, digest):
        return self.paths[digest]


def test_frozen_pool_binding_agrees_with_service_common_roles():
    from ops.backtest_service import publish_trend_round
    assert publish_trend_round.COMMON_ROLES is trend_round.COMMON_ROLES
    shared = {'t43', 'trend58', 'family_mix', 'passive', 'cash'}
    expected = {
        None: set(),
        'eight': {'passive8'},
        INDUSTRY_POOL: {'passive8', 'passive28', 'leader28', 'leader8'},
        GROWTH_POOL: {'passive8', 'passive9'},
        MATURE_POOL: {'passive8', 'passive9', 'passive25', 'industry10'},
        LISTED_POOL: {'passive8', 'passive9', 'passive25', 'industry10', 'passive29', 'industry13'},
    }
    for pool, added in expected.items():
        declaration = {'symbols': list(EIGHT_SYMBOLS) if pool == 'eight' else [],
                       'suite_pool': pool}
        assert suite_binding(declaration)['common_roles'] == shared | added
        assert trend_round.common_roles(declaration) == shared | added


def frozen(tmp_path, runtime, definition):
    paths, refs = {}, []
    for name, value in (("runtime", runtime), ("definition", definition)):
        raw = json.dumps(value, sort_keys=True).encode()
        digest = sha256(raw).hexdigest()
        path = tmp_path / (name + ".json")
        path.write_bytes(raw)
        paths[digest] = path
        refs.append({"sha256": digest, "bytes": len(raw)})
    return Archive(paths), {"schema": "trend_round_v1", "runtime_ref": refs[0],
                            "definition_ref": refs[1], "cohort": "continuous",
                            "candidate": "TS63-batch", "initial_cash": 100000,
                            "opening_policy": POLICY}


def definition():
    candidates = {f"TS63-{number:02d}": "candidate" if number == 1 else f"candidate_{number:02d}"
                  for number in range(1, 6)}
    controls = {"TS63-01": ["turnover_unweighted"],
                "TS63-02": ["low_parent", "low_no_selection"],
                "TS63-03": ["gold_fixed", "gold_reverse"],
                "TS63-04": ["pressure_equal", "pressure_equal_gross"],
                "TS63-05": ["tail_equal_gross"]}
    all_roles = {"t43", "trend58", "family_mix", "passive", "cash", *candidates.values(),
                 *(role for owned in controls.values() for role in owned)}
    return {"candidate_id": "TS63-batch", "candidates": candidates,
            "controls": controls,
            "roles": {role: {} for role in all_roles},
            "experiments": {role: {"item_id": candidate_id} for candidate_id, role in candidates.items()}}


def test_trend_round_rejects_missing_peer_and_wrong_candidate(tmp_path):
    contract = definition()
    archive, execution = frozen(tmp_path, {}, contract)
    wrong = dict(execution, candidate="TS63-01")
    with pytest.raises(ServiceError, match="invalid_trend_round_suite"):
        _prepare(wrong, archive)

    contract["roles"].pop("trend58")
    archive, execution = frozen(tmp_path, {}, contract)
    with pytest.raises(ServiceError, match="invalid_trend_round_roles"):
        _prepare(execution, archive)


def test_only_declared_direct_controls_can_fund_several_comparisons():
    contract = definition()
    shared = "turnover_unweighted"
    contract["controls"]["TS63-05"].append(shared)
    with pytest.raises(ServiceError, match="invalid_trend_round_roles"):
        suite_roles(contract, contract["candidate_id"])
    contract["shared_direct_controls"] = [shared]
    _, controls = suite_roles(contract, contract["candidate_id"])
    for item in ("TS63-01", "TS63-05"):
        assert shared in trend_round._comparison_peers(contract, controls, item)
    assert sum(row["role"] == shared for row in matrix({"cohort": "continuous"}, contract)) == 3
    contract["controls"]["TS63-05"].append(shared)
    with pytest.raises(ServiceError, match="invalid_trend_round_controls"):
        suite_roles(contract, contract["candidate_id"])


def test_trend_round_rejects_missing_mapping_and_reused_control():
    contract = definition()
    assert len(contract["roles"]) == 18
    assert len(matrix({"cohort": "continuous"}, contract)) == 54
    assert len(suite_roles(contract, "TS63-batch")[0]) == 5
    contract["candidates"].pop("TS63-05")
    with pytest.raises(ServiceError, match="invalid_trend_round_suite"):
        suite_roles(contract, "TS63-batch")
    contract = definition()
    contract["controls"]["TS63-05"] = ["turnover_unweighted"]
    with pytest.raises(ServiceError, match="invalid_trend_round_roles"):
        suite_roles(contract, "TS63-batch")
    contract = definition()
    contract["experiments"]["candidate_02"]["item_id"] = "TS63-05"
    with pytest.raises(ServiceError, match="invalid_trend_round_experiments"):
        suite_roles(contract, "TS63-batch")


def test_suite_structure_accepts_new_ids_and_common_only_controls():
    contract = definition()
    old = contract["candidates"]
    contract["candidate_id"] = "future-batch"
    contract["candidates"] = {f"NEXT-{number}": role for number, role in enumerate(old.values(), 1)}
    contract["controls"] = {candidate_id: [] for candidate_id in contract["candidates"]}
    contract["roles"] = {role: {} for role in (*contract["candidates"].values(),
                                              "t43", "trend58", "family_mix", "passive", "cash")}
    contract["experiments"] = {role: {"item_id": candidate_id}
                               for candidate_id, role in contract["candidates"].items()}
    assert len(suite_roles(contract, "future-batch")[0]) == 5
    assert len(matrix({"cohort": "continuous"}, contract)) == 30


def test_account_identity_uses_shared_runner_contract():
    account = SimpleNamespace(sources={"quotes": "a" * 64}, is_fire=False, initial_cash=100000.,
                              session={"initial_positions": {}}, account_window={"start": "2020-01-02"})
    targets = pd.DataFrame({"510300.SH": [.1, .1]}, index=pd.date_range("2020-01-02", periods=2))
    details = {"receipt": pd.DataFrame({"signal": [1, 1]}),
               "decisions": pd.DatetimeIndex(targets.index)}
    files = computation_files()
    actual = _identity("normal", account, targets, details, files=files)
    expected = account_runner.account_identity(account, targets, details, cost=1., delay=1,
                                               withdrawal=False, computation_files=files)
    assert actual == expected
    assert files["markets/trend_account.py"] and files["quant_research_signal_runtime.trend_spiral"]
    assert files["markets/trend_opening_policy.py"]
    assert service_opening.opening_policy is shared_opening.opening_policy


def test_implementation_audit_is_recomputed_and_failed_result_rejected(monkeypatch):
    called = []
    def inspect(tables, check, delay):
        called.append((tables, check, delay))
        return {"status": "failed", "check_sha256": "f" * 64}
    monkeypatch.setattr(trend_round, "inspect_participation", inspect)
    tables, check = {}, {"declaration": {}}
    audit = _audited_participation({"status": "passed"}, tables,
                                   {"implementation_check": check}, 2)
    assert called == [(tables, check, 2)]
    assert audit["implementation"]["status"] == "failed"
    assert not _audit_passed(audit)


def test_scenario_identity_must_match_actual_native_execution_contract():
    identity = {'delay': 2, 'cost': 1., 'initial_cash': 100000.}
    tables = {'execution_contract': pd.DataFrame([identity])}
    assert _scenario_contract_matches(tables, identity)
    for field, wrong in (('delay', 1), ('cost', 2.), ('initial_cash', 50000.)):
        altered = {'execution_contract': tables['execution_contract'].assign(**{field: wrong})}
        assert not _scenario_contract_matches(altered, identity)

    live = dict(identity, slippage_bps=25)
    new_tables = {'execution_contract': pd.DataFrame([live])}
    assert _scenario_contract_matches(new_tables, live)
    assert not _scenario_contract_matches(tables, live)
    assert not _scenario_contract_matches(new_tables, identity)


def test_live_daily_cost_policy_binds_all_three_scenarios_and_rejects_other_values():
    execution = {'cost_policy': trend_round.LIVE_DAILY_COST}
    assert {scenario: trend_round.execution_options(execution, scenario) for scenario in trend_round.SCENARIOS} == {
        'normal': {'slippage_bps': 25}, 'cost': {'slippage_bps': 50}, 'delay': {'slippage_bps': 25},
    }
    assert trend_round.execution_options({}, 'normal') == {}
    with pytest.raises(ServiceError, match='invalid_trend_round_cost_policy'):
        trend_round.execution_options({'cost_policy': 'unadmitted'}, 'normal')


def test_minimum_trade_trial_preserves_exits_and_risk_reductions():
    from quant_research_signal_runtime.trend_spiral import minimum_trade_rule

    day = '2026-01-05'
    orders = [
        {'symbol': 'A', 'action': 'buy', 'shares': 100, 'reason': 'declared_rebalance'},
        {'symbol': 'B', 'action': 'sell', 'shares': 100, 'reason': 'target_exit'},
        {'symbol': 'C', 'action': 'sell', 'shares': 100, 'reason': 'risk cut'},
        {'symbol': 'D', 'action': 'buy', 'shares': 200, 'reason': 'declared_rebalance'},
    ]
    portfolio = {'holdings': {'B': {'shares': 100}, 'C': {'shares': 200}}}
    floor = minimum_trade_rule(lambda *_: {'orders': orders}, {(day, row['symbol']): 5. for row in orders}, 1000)
    decision = floor(day, portfolio)
    assert [row['symbol'] for row in decision['orders']] == ['B', 'C', 'D']
    assert [row['symbol'] for row in decision['minimum_trade_deferred']] == ['A']
    with pytest.raises(ServiceError, match='invalid_trend_round_minimum_rebalance_notional'):
        trend_round.execution_options({'minimum_rebalance_notional': 1000}, 'normal')


def test_reference_key_requires_exact_frozen_inputs_finance_and_registered_mechanism():
    from quant_research_backtest_service.trend_reference_books import input_digest
    from quant_research_signals.trend_spiral import SYMBOLS

    sources = {key: {'sha256': str(idx) * 64, 'bytes': idx}
               for idx, key in enumerate(('quotes', 'events', 'calendar', 'event_proofs'), 1)}
    runtime = {'sources': sources}
    execution = {'cohort': 'cash_start_2025', 'opening_policy': POLICY}
    policy = {'mechanism': 't43_reference', 'parameters': {}}
    contract = {'roles': {'t43': policy, 'uncertain': policy}, 'clock': {'execution': 'next raw open'},
                'constraints': {'assets': list(SYMBOLS), 'holding_sessions': [20, 20], 'max_gross': 1.}}
    account = SimpleNamespace(assets=list(SYMBOLS), mode='weights', native=None,
                              sources={name: ref['sha256'] for name, ref in sources.items()})
    identity = {'sources': account.sources, 'targets': 'targets', 'formation_receipt': 'receipt',
                'initial_cash': 100000, 'delay': 1, 'cost': 1., 'withdrawal': False,
                'execution_session': {'initial_positions': {}, 'calendar': 'calendar'},
                'implementation_check': {'status': 'passed', 'constraints_sha256': 'old'}}
    code = {'t43': 'a' * 64}
    key = input_digest(execution, runtime, contract, 't43', account, identity, code)
    assert key is not None
    assert input_digest(execution, runtime, contract, 'uncertain', account, identity, code) is None

    for field, value in {'targets': 'different weights', 'formation_receipt': 'changed receipt',
                         'initial_cash': 200000, 'cost': 2., 'delay': 2, 'withdrawal': True,
                         'execution_session': {'initial_positions': {'510300.SH': 100}}}.items():
        assert input_digest(execution, runtime, contract, 't43', account, {**identity, field: value}, code) != key
    for field, value in {'cohort': 'cash_start_2026', 'opening_policy': 'different_opening_rule'}.items():
        assert input_digest({**execution, field: value}, runtime, contract, 't43', account, identity, code) != key
    assert input_digest(execution, runtime, contract, 't43', account, identity, {'t43': 'b' * 64}) != key
    assert input_digest(execution, runtime, contract, 't43', account,
                        {**identity, 'computation_files': {'unrelated': 'b' * 64}}, code) == key

    changed_runtime = deepcopy(runtime)
    changed_runtime['sources']['event_proofs']['bytes'] += 1
    assert input_digest(execution, changed_runtime, contract, 't43', account, identity, code) != key
    changed_contract = deepcopy(contract)
    changed_contract['roles']['t43'] = {'mechanism': 't43_no_trend', 'parameters': {}}
    assert input_digest(execution, runtime, changed_contract, 't43', account, identity, code) is None


def test_reference_dependency_scope_across_installed_builds(tmp_path):
    from quant_research_backtest_service import trend_reference_books

    actual = Path(trend_reference_books.__file__).resolve().parents[1]
    installed = tmp_path / 'src'
    for package in ('quant_research', 'quant_research_backtest_service',
                    'quant_research_signal_runtime', 'quant_research_signals'):
        copytree(actual / package, installed / package,
                 ignore=lambda _, names: [name for name in names if name == '__pycache__'])
    command = ('import json; from quant_research_backtest_service.worker import runtime_build_sha256; '
               'from quant_research_backtest_service.trend_reference_books import dependency_digests; '
               'print(json.dumps([runtime_build_sha256(), dependency_digests()]))')
    env = {**os.environ, 'PYTHONPATH': str(installed)}

    def fingerprints():
        return json.loads(subprocess.check_output([sys.executable, '-B', '-s', '-c', command],
                                                 cwd=tmp_path, env=env))

    baseline_build, baseline = fingerprints()
    assert set(baseline) == {'t43', 'trend58', 'passive'}
    candidate = installed / 'quant_research_signals/trend_test_extra.py'
    candidate.write_text('from quant_research_signals.trend_spiral import passive_seven\n\n'
                         'def extra_candidate(values, **parameters):\n'
                         '    return passive_seven(values, **parameters)\n', encoding='utf-8')
    runtime = installed / 'quant_research_signal_runtime/trend_spiral.py'
    text = runtime.read_text(encoding='utf-8').replace('from quant_research_signals.model import',
        'from quant_research_signals import trend_test_extra\nfrom quant_research_signals.model import')
    text = text.replace('MECHANISMS = {function.__name__: function for function in (\n',
                        'MECHANISMS = {function.__name__: function for function in (\n    trend_test_extra.extra_candidate,\n')
    runtime.write_text(text, encoding='utf-8')
    next_build, next_reference = fingerprints()
    assert next_build != baseline_build and next_reference == baseline

    signals = installed / 'quant_research_signals/trend_spiral.py'
    original = signals.read_text(encoding='utf-8')
    old_rule = "view['momentum252'].loc[day].gt(0)"
    assert old_rule in original
    signals.write_text(original.replace(old_rule, "view['momentum252'].loc[day].gt(.01)", 1), encoding='utf-8')
    _, changed = fingerprints()
    assert changed['t43'] != baseline['t43']
    assert changed['passive'] == baseline['passive'] and changed['trend58'] == baseline['trend58']
    signals.write_text(original, encoding='utf-8')

    for file, old, new in (('trend_account.py', 'ROUND_FLOOR', 'ROUND_HALF_UP'),
                           ('trend_opening_policy.py', '_EPSILON = 1e-9', '_EPSILON = 1e-8')):
        financial = installed / 'quant_research/markets' / file
        original = financial.read_text(encoding='utf-8')
        assert old in original
        financial.write_text(original.replace(old, new), encoding='utf-8')
        _, changed = fingerprints()
        assert all(changed[role] != baseline[role] for role in baseline)
        financial.write_text(original, encoding='utf-8')


def test_stress_fault_requires_cash_audit_but_not_required_instrument_participation(monkeypatch):
    def no_participation(*args):
        raise AssertionError("stress replay must not apply the normal implementation gate")
    monkeypatch.setattr(trend_round, "inspect_participation", no_participation)
    daily = pd.DataFrame({"trade_date": ["2026-01-02"], "daily_return": [0.]})
    class Account:
        def __init__(self, status):
            self.status = status
        def replay(self, targets, details, **kwargs):
            assert kwargs["fault"]("2026-01-02", "518880.SH", True)
            return {"daily_equity": daily}, {"status": self.status}
    args = (None, None, 1., 1, "account-id", lambda day, symbol, buy: True)
    assert trend_round._stress_daily(Account("passed"), *args) is daily
    with pytest.raises(ServiceError, match="trend_round_stress_audit_failed"):
        trend_round._stress_daily(Account("failed"), *args)


def test_replay_and_verify_use_bounded_collection_scope(monkeypatch, tmp_path):
    seen = []
    def stop_at_prepare(*args):
        seen.append(tuple(content_cache(kind) is not None for kind in ("source", "market", "signal")))
        raise RuntimeError("end fixture")
    monkeypatch.setattr(trend_round, "_prepare", stop_at_prepare)
    with pytest.raises(RuntimeError, match="end fixture"):
        trend_round.replay({}, tmp_path, None, None)
    assert all(content_cache(kind) is None for kind in ("source", "market", "signal"))
    with pytest.raises(RuntimeError, match="end fixture"):
        trend_round.verify({}, tmp_path, {"execution_sha256": canonical_hash({})}, None, None)
    assert seen == [(True, True, True), (True, True, True)]
    assert all(content_cache(kind) is None for kind in ("source", "market", "signal"))


def test_trend_round_rejects_source_mutation_and_extra_ref_fields(tmp_path):
    path = tmp_path / "source.json"
    path.write_text("{}", encoding="utf8")
    digest = sha256(path.read_bytes()).hexdigest()
    archive = Archive({digest: path})
    with pytest.raises(ServiceError, match="invalid_trend_source_ref"):
        _object(archive, {"sha256": digest, "bytes": 2, "path": str(path)})
    path.write_text('{"changed":true}', encoding="utf8")
    with pytest.raises(ServiceError, match="trend_source_ref_changed"):
        _object(archive, {"sha256": digest, "bytes": 2})


def test_trend_attribution_reads_frozen_registry_with_global_episode(tmp_path):
    dates = pd.to_datetime(["2020-01-02", "2020-01-03"])
    labels = pd.DataFrame({"trade_date": dates, "ts_code": ["ETF", "ETF"],
                           "regime": ["unknown", "unknown"],
                           "episode_id": ["ETF:unknown:2020-01-02"] * 2,
                           "episode_start": [dates[0]] * 2})
    label_path = tmp_path / "labels.parquet"
    labels.to_parquet(label_path, index=False)
    label_ref = {"sha256": sha256(label_path.read_bytes()).hexdigest(),
                 "bytes": label_path.stat().st_size}
    provenance = {"sha256": "a" * 64, "bytes": 1}
    manifest = {"policy": ATTRIBUTION_POLICY, "source_refs": {"quotes": provenance},
                "calendar_ref": provenance, "labels_ref": label_ref,
                "coverage": {"start": "2020-01-02", "end": "2020-01-03", "symbols": ["ETF"]},
                "as_of": "2020-01-03"}
    manifest["hash"] = canonical_hash(manifest)
    raw = json.dumps(manifest).encode()
    manifest_path = tmp_path / "registry.json"
    manifest_path.write_bytes(raw)
    ref = {"sha256": sha256(raw).hexdigest(), "bytes": len(raw)}
    archive = Archive({label_ref["sha256"]: label_path, ref["sha256"]: manifest_path})
    formed = {"candidate": (SimpleNamespace(sessions=pd.DatetimeIndex([dates[1]]), assets=['ETF']), None, None)}
    result = _regimes({"trend_attribution": {"registry_ref": ref}}, formed, archive)
    assert len(result) == 1
    assert result.iloc[0].episode_start == dates[0]
    assert result.iloc[0].episode_end == dates[1]
    assert result.iloc[0].ongoing
    with pytest.raises(AttributionUnavailable, match="registry reference missing"):
        _regimes({}, formed, archive)


def test_trend_fault_probe_only_runs_on_latest_annual_cohort():
    rows = [{"role": "candidate", "cohort": year, "scenario": "normal"}
            for year in ("cash_start_2025", "cash_start_2026")]
    days = pd.date_range("2026-01-02", periods=3, freq="B")
    book = {"daily_equity": pd.DataFrame({"trade_date": days, "daily_return": [0., 0., 0.]}),
            "daily_account": pd.DataFrame({"trade_date": days, "reported_nav": [100000.] * 3}),
            "fills": pd.DataFrame({"trade_date": [days[1]], "ts_code": ["510300.SH"],
                                   "fill_quantity": [100]})}
    calls = []
    def replay(fault):
        calls.append(fault)
        return book["daily_equity"]
    with collect_reference(rows[:1]) as stress:
        observe_trend(rows[0], book, replay)
        assert not calls
        assert stress.faults[("candidate", "cash_start_2025", "normal")]["status"] == "unavailable"
    with collect_reference(rows[1:]) as stress:
        observe_trend(rows[1], book, replay)
        assert calls


def test_all_registered_trend_signal_modules_are_frozen_in_account_identity():
    from quant_research_backtest_service.trend_round import computation_files
    from quant_research_signal_runtime.trend_spiral import MECHANISMS
    modules = {fn.__module__ for fn in MECHANISMS.values() if fn.__module__.startswith("quant_research_signals.")}
    assert modules <= computation_files().keys()
