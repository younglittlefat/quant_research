"""Frozen, role-scoped source checks for a single ETF extension comparison."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from quant_research.continuity.trend_single_etf_contract import execution_sources
from quant_research.core.experiment import EvidenceError, canonical_hash


SYMBOLS = ['510300.SH', '159920.SZ', '513520.SH', '518880.SH',
           '159980.SZ', '159981.SZ', '159985.SZ', '513500.SH']


def _ref(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True) + '\n').encode()
    path.write_bytes(raw)
    return {'path': str(path), 'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}


def _contract(tmp_path, *, old_mechanism='trend_joint_holding_shortfall', listed_arm=None):
    original = {name: {'sha256': name[0] * 64} for name in
                ('quotes', 'events', 'calendar', 'event_proofs')}
    addition = {name: {'sha256': name[-1] * 64} for name in original}
    runtime = {'initial_cash': 100000., 'sources': original, 'configuration': {'pool': 'fixed20'},
               'eight_asset_extension': {'symbol': '513500.SH', 'sources': addition,
                   'manifest_ref': {'sha256': 'a' * 64},
                   'old_prefix_quotes_ref': {'sha256': 'b' * 64},
                   'full_calendar_ref': {'sha256': 'c' * 64}}}
    item_id = 'NEXT-01'
    definition_market = {'symbols': SYMBOLS}
    market_refs, market_roles = {}, {}
    candidate_mechanism = 'trend_global_class_strength'
    extended_role, extended_mechanism = 'eight_control', 'trend_global_class_equal'
    if listed_arm:
        from quant_research_signal_runtime import trend_growth_sources, trend_mature_sources
        from quant_research_signals.trend_listed_industries import SYMBOLS as LISTED_SYMBOLS

        growth = {key: {'sha256': canonical_hash(['growth', key])} for key in trend_growth_sources._INPUTS}
        sector = {key: {'sha256': canonical_hash(['sector', key])} for key in trend_mature_sources.KEYS}
        runtime['growth_market_extension'] = {'asset': trend_growth_sources.SYMBOL, **growth}
        runtime['mature_sector_extension'] = sector
        market_refs = {**{'growth_' + k: v for k, v in growth.items()},
                       **{'sector_' + k: v for k, v in sector.items()}}
        definition_market = {'symbols': list(LISTED_SYMBOLS), 'suite_pool': trend_mature_sources.LISTED_POOL}
        market_roles = {**trend_growth_sources.REFERENCES, **trend_mature_sources.references(definition_market)}
        item_id, candidate_mechanism, extended_mechanism = {
            'open': ('TS87-04', 'trend_overseas_open_followthrough', 'trend_overseas_positive_open_control'),
            'amount': ('TS88-05', 'trend_equity_high_amount_repair', 'trend_equity_high_amount_price_control'),
        }[listed_arm]
        extended_role = 'listed_control'
    runtime_ref = _ref(tmp_path/'runtime.json', runtime)
    core = {name: ref['sha256'] for name, ref in original.items()}
    extended = {**core, 'eight_manifest': 'a' * 64, 'eight_old_prefix_quotes': 'b' * 64,
                'eight_full_calendar': 'c' * 64,
                **{'eight_' + name: ref['sha256'] for name, ref in addition.items()},
                **{name: ref['sha256'] for name, ref in market_refs.items()}}
    family = {**extended, 'native_config': canonical_hash(runtime['configuration'])}
    common = {'cash': core, 'family_mix': family, 'passive': core, 'passive8': extended,
              't43': core, 'trend58': core, **dict.fromkeys(market_roles, extended)}
    roles = {name: {'mechanism': mechanism} for name, mechanism in
             {'candidate': candidate_mechanism, 'cash': 'cash_reference',
              'family_mix': 'family_mix', 'passive': 'passive_seven',
              'passive8': 'passive_eight', 't43': 't43_reference',
              'trend58': 'trend58_reference', 'old_control': old_mechanism,
              extended_role: extended_mechanism}.items()}
    roles.update({role: {'mechanism': mechanism, 'parameters': {}} for role, mechanism in market_roles.items()})
    definition = {'initial_cash': 100000., 'runtime_ref': {key: runtime_ref[key] for key in ('sha256', 'bytes')},
                  'source_identity': canonical_hash(runtime), **definition_market, 'roles': roles,
                  'candidates': {item_id: 'candidate'},
                  'controls': {item_id: ['old_control', extended_role]}}
    definition_ref = _ref(tmp_path/'definition.json', definition)
    peers = {**common, 'old_control': core, extended_role: extended}
    jobs = [('candidate:normal', 'candidate', 1., 1, False),
            *((f'control:{name}:normal', name, 1., 1, False) for name in sorted(peers))]
    plan = {'source_identities': extended, 'role_source_identities': peers,
            'strategy_keys': {item_id: candidate_mechanism},
            'signed_suite': {'candidate_role': 'candidate',
                             'definition_sha256': definition_ref['sha256']},
            'delivery_contract': {'mandate_sha256': 'd' * 64,
                'base_provider': {'config': {'role': 'family_mix', 'runtime_ref': runtime_ref,
                                             'definition_ref': definition_ref}}},
            'experiments': [{'item_id': item_id}], 'initial_cash': 100000.,
            'account_jobs': jobs, 'roles': [row[0] for row in jobs]}
    plan_ref = _ref(tmp_path/'plan.json', plan)
    spec = {'kind': 'campaign', 'item_id': item_id, 'plan_ref': plan_ref,
            'campaign_id': canonical_hash(plan), 'mandate_sha256': 'd' * 64}
    conditions = {name: {'sources': extended if target == 'candidate' else peers[target],
                         'execution_sources': core if target in ('cash', 'passive', 't43',
                                                                 'trend58', 'old_control') else extended}
                  for name, target, *_ in jobs}
    conditions['base:candidate:normal'] = {'sources': family, 'execution_sources': extended}
    return spec, conditions


@pytest.mark.parametrize('old_mechanism', ['trend_joint_holding_shortfall',
                                           'trend_winning_economic_class'])
def test_signed_single_etf_roles_bind_both_complete_source_domains(tmp_path, old_mechanism):
    spec, conditions = _contract(tmp_path, old_mechanism=old_mechanism)
    matched = execution_sources(spec, conditions, tmp_path)
    assert len(matched) == len(conditions) == 10
    assert len(matched['candidate:normal']) == len(matched['base:candidate:normal']) == 11
    assert len(matched['control:cash:normal']) == len(matched['control:old_control:normal']) == 4
    assert len(matched['control:passive8:normal']) == 11


@pytest.mark.parametrize('listed_arm', ['open', 'amount'])
@pytest.mark.parametrize('old_domain', [None, 'candidate:normal', 'control:listed_control:normal'])
def test_listed_rule_and_control_require_the_complete_market_sources(tmp_path, old_domain, listed_arm):
    spec, conditions = _contract(tmp_path, listed_arm=listed_arm)
    if old_domain:
        original = conditions['control:old_control:normal']
        conditions[old_domain] = deepcopy(original)
        if old_domain == 'control:listed_control:normal':
            # A coherently altered control plan and account must also fail.
            plan = json.loads(Path(spec['plan_ref']['path']).read_bytes())
            plan['role_source_identities']['listed_control'] = original['sources']
            spec.update(plan_ref=_ref(tmp_path/'wrong-listed-plan.json', plan), campaign_id=canonical_hash(plan))
            expected_error = 'single-ETF role sources differ'
        else:
            expected_error = 'single-ETF account differs'
        with pytest.raises(EvidenceError, match=expected_error):
            execution_sources(spec, conditions, tmp_path)
        return

    matched = execution_sources(spec, conditions, tmp_path)
    assert matched['candidate:normal'] == matched['control:listed_control:normal']
    assert {'eight_quotes', 'growth_quotes', 'growth_sp500_quotes', 'sector_quotes'} <= matched['candidate:normal'].keys()
    assert set(matched['control:old_control:normal']) == {'quotes', 'events', 'calendar', 'event_proofs'}


@pytest.mark.parametrize('changed', [None, 'definition_ref', 'runtime_ref', 'plan_sha256'])
def test_rust_suite_reads_the_frozen_financial_source_contract(tmp_path, changed):
    from quant_research_backtest_service.protocol import canonical_bytes

    spec, conditions = _contract(tmp_path)
    plan = json.loads(Path(spec['plan_ref']['path']).read_bytes())
    plan['lane'] = 'trend_following'
    config = plan['delivery_contract']['base_provider']['config']
    definition_path = Path(config['definition_ref']['path'])
    definition = json.loads(definition_path.read_bytes())
    definition['task_id'] = 'fixture-task'
    config['definition_ref'] = _ref(definition_path, definition)
    financial = {key: {name: config[key][name] for name in ('sha256', 'bytes')}
                 for key in ('definition_ref', 'runtime_ref')}
    if changed in financial:
        financial[changed]['sha256'] = 'f' * 64
    service = {'runner': 'historical', 'trial_id': 'fixture-trial', 'task_id': definition['task_id'],
               'lane': plan['lane'], 'definition_sha256': 'a' * 64, 'build_sha256': 'b' * 64,
               'execution': {'schema': 'qr-cash-orders-v1', 'formation_contract': 'trend_round',
                             'admission_ref': {'sha256': 'c' * 64}, 'source_execution': {
                                 'schema': 'trend_round_v1', **financial}}}
    service_path = tmp_path/'rust-plan.json'
    raw = canonical_bytes(service)
    service_path.write_bytes(raw)
    digest = canonical_hash(service)
    assert sha256(raw).hexdigest() == digest
    _ref(tmp_path/'service-transport-v1.json', {'plan_refs': {'continuous': {
        'path': str(service_path), 'sha256': digest, 'bytes': len(raw)}}})
    plan['signed_suite'].update({key: service[key] for key in ('trial_id', 'definition_sha256', 'build_sha256')},
                                plan_sha256='d' * 64 if changed == 'plan_sha256' else digest)
    spec.update(plan_ref=_ref(tmp_path/'rust-campaign.json', plan), campaign_id=canonical_hash(plan))

    if changed:
        with pytest.raises(EvidenceError, match='single-ETF frozen plan, runtime or definition differs'):
            execution_sources(spec, conditions, tmp_path)
    else:
        assert set(execution_sources(spec, conditions, tmp_path)) == set(conditions)


@pytest.mark.parametrize('role,field,change', [
    ('candidate:normal', 'execution_sources', {'quotes': 'wrong'}),
    ('control:cash:normal', 'execution_sources', {'quotes': 'wrong'}),
    ('candidate:normal', 'execution_sources', {'unapproved': 'x' * 64}),
    ('control:old_control:normal', 'sources', {'unapproved': 'x' * 64}),
    ('base:candidate:normal', 'execution_sources', {'unapproved': 'x' * 64}),
])
def test_single_etf_rejects_wrong_or_extra_sources(tmp_path, role, field, change):
    spec, conditions = _contract(tmp_path)
    changed = deepcopy(conditions)
    changed[role][field].update(change)
    with pytest.raises(EvidenceError, match='single-ETF account differs'):
        execution_sources(spec, changed, tmp_path)


def test_unbound_or_ordinary_campaign_cannot_use_mixed_sources(tmp_path):
    spec, conditions = _contract(tmp_path)
    assert execution_sources({**spec, 'kind': 'trial'}, conditions, tmp_path) is None
    plan = json.loads((tmp_path/'plan.json').read_text(encoding='utf-8'))
    plan.pop('signed_suite')
    spec['plan_ref'] = _ref(tmp_path/'ordinary-plan.json', plan)
    spec['campaign_id'] = canonical_hash(plan)
    assert execution_sources(spec, conditions, tmp_path) is None


def test_frozen_plan_cannot_approve_an_extra_source_key(tmp_path):
    spec, conditions = _contract(tmp_path)
    plan = json.loads((tmp_path/'plan.json').read_text(encoding='utf-8'))
    plan['role_source_identities']['old_control']['unapproved'] = 'x' * 64
    spec['plan_ref'] = _ref(tmp_path/'altered-plan.json', plan)
    spec['campaign_id'] = canonical_hash(plan)
    with pytest.raises(EvidenceError, match='single-ETF role sources differ'):
        execution_sources(spec, conditions, tmp_path)


def test_old_seven_control_cannot_claim_the_eight_asset_domain(tmp_path):
    spec, conditions = _contract(tmp_path, old_mechanism='trend_winning_economic_class')
    plan = json.loads((tmp_path/'plan.json').read_text(encoding='utf-8'))
    extended = plan['source_identities']
    plan['role_source_identities']['old_control'] = extended
    spec['plan_ref'] = _ref(tmp_path/'wrong-domain-plan.json', plan)
    spec['campaign_id'] = canonical_hash(plan)
    conditions['control:old_control:normal'] = {'sources': extended, 'execution_sources': extended}
    with pytest.raises(EvidenceError, match='single-ETF role sources differ'):
        execution_sources(spec, conditions, tmp_path)


@pytest.mark.parametrize('tampered', [False, True])
def test_trend_freeze_proves_mixed_sources_before_funding(tmp_path, monkeypatch, tampered):
    from ops.backtest_service import publish_trend_round as publisher

    spec, conditions = _contract(tmp_path, old_mechanism='trend_winning_economic_class')
    if tampered:
        plan = json.loads((tmp_path/'plan.json').read_text(encoding='utf-8'))
        plan['role_source_identities']['old_control']['unapproved'] = 'x' * 64
        spec['plan_ref'] = _ref(tmp_path/'tampered-plan.json', plan)
        spec['campaign_id'] = canonical_hash(plan)
    spec.update(accounts={role: {'identity': identity} for role, identity in conditions.items()},
                pairs={'control:old_control:normal': ['candidate:normal', 'control:old_control:normal']},
                candidate_id='candidate-id', result_path=str(tmp_path/'unfunded-result.json'))
    plan_path = Path(spec['plan_ref']['path'])
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    workload_path = tmp_path/'workload.json'
    workload_path.write_text('{}')
    row = {'cohort': 'continuous', 'item_id': 'NEXT-01', 'plan': plan,
           'workload': {'result_path': spec['result_path']}, 'plan_path': plan_path,
           'workload_path': workload_path, 'account_root': tmp_path/'_accounts'}
    ledger = SimpleNamespace(workspace=tmp_path, store=None, status=lambda: {'state': {}})
    comparisons = []
    def registered_comparison(*_args, **_kwargs):
        comparisons.append({'comparison_id': 'campaign:' + canonical_hash(plan) + ':NEXT-01'})
        return spec

    monkeypatch.setattr(publisher.RunStore, 'freeze', lambda *_args: None)
    monkeypatch.setattr(publisher, 'register_campaign', lambda *_args, **_kwargs: None)
    monkeypatch.setattr(publisher, 'register_campaign_comparison', registered_comparison)
    monkeypatch.setattr(publisher, 'load_session',
                        lambda *_args, **_kwargs: ({'comparisons': comparisons}, None, None))

    if tampered:
        with pytest.raises(EvidenceError, match='single-ETF role sources differ'):
            publisher.freeze(ledger, [row], apply=True)
        assert len(comparisons) == 1
    else:
        assert publisher.freeze(ledger, [row], apply=True)['comparisons'] == 1
        assert len(comparisons) == 1
