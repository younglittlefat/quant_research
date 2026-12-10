import pytest
from ops.live_shortlist import apply_errata

from ops.live_shortlist import (incumbent_for, limitations, merge_versions, opening_issue,
                                signed_opening_issue, standard_window, trial_incumbent)
from quant_research_backtest_service.qualification import _T43_ACCOUNT_FULL_SESSION_BAR
from quant_research.core.live_selection import nomination_decision


def account(net, drawdown, sessions=1636):
    return {'total_return': net, 'max_drawdown': drawdown, 'sessions': sessions}


def test_shared_result_erratum_only_applies_to_its_comparison():
    record = dict(lane='a_share_dividend_income', candidate_id='cid', item='item', result_sha256='a'*64)
    rows = [dict(record, comparison_id=cid) for cid in ('continuous', '2025')]
    erratum = dict(lane=record['lane'], comparison_id='continuous', result_ref={'sha256':'a'*64},
                   binding='exact_comparison', hard_lookahead_contaminated=True)
    affected, other = apply_errata(rows, [erratum])
    assert affected['hard_lookahead_contaminated'] and not other.get('hard_lookahead_contaminated')


@pytest.mark.parametrize('net,drawdown,expected', [
    (.100001, -.12, True), (.10, -.10, False), (.11, -.120001, False), (.09, -.01, False)])
def test_two_conditions_without_other_gates(net, drawdown, expected):
    assert nomination_decision(account(net, drawdown), account(.10, -.12)) is expected


def test_incomparable_or_invalid_evidence():
    for bad in (account(float('nan'), -.1), account(.2, .12), account(.2, -.1, 240)):
        with pytest.raises(ValueError):
            nomination_decision(bad, account(.1, -.12))
    assert not standard_window('2024-01-02', '2026-11-17')


def test_role_and_current_incumbent_must_match():
    plan = {'lane': 'adaptive_etf_rotation', 'delivery_contract': {'base_role': 'deployed',
            'base_provider': {'strategy_id': 'adaptive_etf_rotation_top1/current_rule_daily_prefix'}}}
    active = {'adaptive_etf_rotation_top1': 'adaptive_etf_rotation'}
    assert incumbent_for(plan, active) == 'adaptive_etf_rotation_top1'
    assert incumbent_for(plan, {'another': 'adaptive_etf_rotation'}) is None
    plan['delivery_contract']['base_role'] = 'research_base'
    assert incumbent_for(plan, active) is None


def test_trial_uses_frozen_mandate_for_the_current_slot():
    row = {'lane': 'trend_following', 'mandate_sha256': 'original', 'base_role': 'deployed'}
    versions = {'original': {'lane': row['lane'], 'target': 'deployed',
                             'benchmarks': {'deployed': {'strategy_id': 'former'}}}}
    assert trial_incumbent(row, versions, {'current': row['lane']}) is None
    assert trial_incumbent(row, versions, {'former': row['lane']}) == 'former'
    with pytest.raises(KeyError):
        trial_incumbent(row, {}, {'former': row['lane']})


def test_later_loss_supersedes_old_win_with_same_definition():
    row = dict(lane='trend', incumbent='live', item='policy', candidate_id='a', initial_cash=100000,
               comparison_id='abc', end='2026-09-30', performance_match=True, sessions=1636, candidate_return=.2,
               incumbent_return=.1, candidate_drawdown=-.1, incumbent_drawdown=-.1)
    later = dict(row, end='2026-11-17', candidate_return=0, performance_match=False)
    revision = dict(row, candidate_id='b')
    assert merge_versions([row, later, revision]) == [later, revision]
    repeat = dict(row, task='signed', comparison_id='repeat', result_sha256='proof', run_id='run')
    merged = merge_versions([row, repeat])
    assert len(merged) == 1 and merged[0]['also_verified'][0]['comparison_id'] == 'repeat'
    with pytest.raises(ValueError, match="Conflicting"):
        merge_versions([row, dict(row, candidate_return=0, performance_match=False)])


def test_opening_issue_depends_on_frozen_source_and_signed_finding():
    row = {'lane': 'trend_following'}
    context = {'engine': 'PeriodTrend', 'sources': {'original_account': _T43_ACCOUNT_FULL_SESSION_BAR}}
    assert opening_issue(None, row, {'comparison_context': context}) == _T43_ACCOUNT_FULL_SESSION_BAR
    context['sources']['original_account'] = 'revised'
    assert opening_issue(None, row, {'comparison_context': context}) is None
    assert signed_opening_issue({'limitations': ['opening_depth_unknown']}) is None
    assert signed_opening_issue({'limitations': {'opening_full_session_bar_lookahead':
        {'status': 'confirmed', 'proof_sha256': ['source']}}}) == 'source'
    assert limitations('historical_reconstruction') == 'historical_reconstruction'
