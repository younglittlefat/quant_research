"""Report preparation uses registered identities and immutable researcher notes."""

from pathlib import Path

import pytest

from ops.backtest_service.report_trend_drawdown import COHORTS, _retain, build_analyses, render_report


@pytest.mark.parametrize('absolute_offensive', [False, True])
def test_analysis_map_uses_all_registered_comparison_ids_and_real_cost_fields(tmp_path, absolute_offensive):
    items = {f'TS99-{i:02d}': f'candidate_{i}' for i in range(1, 6)}
    metrics = {'annual_return': .31, 'max_drawdown': -.30, 'sharpe': 1.2, 'sessions': 200, 'total_return': .21}
    period = {'native_order_totals': {'cost': 52., 'slippage_cost': 71.},
              'asset_pnl_cny': {'ETF': 1200.}, 'mean_invested_weight': .8,
              'filled_orders': 7, 'native_account_end_balances': {'reported_nav': 121000.}}
    peers = ['incumbent', 'family_mix', 't43']
    roles = {role + '/' + scenario: {'metrics_252': metrics,
             'calendar_annualization_sensitivity': {'annual_return': .32},
             'account_summary': {'periods': {'full_cohort': period}},
             'signed_trend_attribution': {'pnl_by_regime_cny': {'up': 1000., 'down': 200.},
                                          'trend_income_cny': 1000.}}
             for role in [*items.values(), *peers] for scenario in ('normal', 'cost', 'delay')}
    comparisons = {item: {peer + '/' + scenario: {'annual_return_gap': .03,
                                                 'drawdown_increment': -.05}
                          for peer in peers for scenario in ('normal', 'cost', 'delay')} for item in items}
    cohort_review = {'roles': roles, 'comparisons': comparisons,
                     'service_result': {'environment': 'engineering', 'run_id': '123',
                                        'artifact': {'sha256': 'a' * 64}},
                     'signed_qualification': {'production_adoption_certified': False,
                                              'live_opening_tradability_certified': False}}
    review = {'candidates': {item: {'candidate_role': role,
                                   'continuous_drawdown_episode': {'max_drawdown_magnitude': .3},
                                   'independent_annual': dict.fromkeys(COHORTS[1:], {'candidate': metrics})}
                             for item, role in items.items()},
              'cohorts': dict.fromkeys(COHORTS, cohort_review)}
    definition = {'candidates': items, 'controls': dict.fromkeys(items, ['incumbent']),
                  'classifications': dict.fromkeys(items, 'variant'),
                  'experiments': {role: {'hypothesis': 'Economic hypothesis', 'mechanism': 'trend_a'}
                                  for role in items.values()}}
    task = {'comparisons': [{'kind': 'campaign', 'item_id': item,
                             'comparison_id': f'registered:{item}:{cohort}',
                             'account_root': str(tmp_path / cohort / '_accounts')}
                            for cohort in COHORTS for item in items]}
    goals = {'candidates': {item: {'checks': {'return': True}, 'passed': True,
                                  'diagnostics': {'continuous_annual_return': .31,
                                                  'session_weighted_independent_annual_return': .31,
                                                  'continuous_max_drawdown_magnitude': .30,
                                                  'continuous_sharpe': 1.2}}
                            for item in items}}
    if absolute_offensive:
        goals.update(schema='trend_absolute_offensive_goal_check_v1',
                     opponent={'role': 'incumbent', 'item_id': 'TS85-09'})
    notes = {item: {'interpretation': 'Observed rotation and real P&L',
                    'decision': 'Continue historical research'} for item in items}
    result = build_analyses(task, definition, review, goals, notes)
    assert set(result) == {f'registered:{item}:{cohort}' for item in items for cohort in COHORTS}
    assert len(result) == 40
    assert '52.00 元' in result['registered:TS99-01:continuous']['cost_and_exposure']
    assert 'Observed rotation' in result['registered:TS99-01:continuous']['pnl_drivers']
    assert result['registered:TS99-01:continuous']['decision'] == notes['TS99-01']['decision']
    review_text = result['registered:TS99-01:continuous']
    report = render_report('research-fixture', definition, review, goals, notes)
    if absolute_offensive:
        assert '自然日复利折算年化 32.00%' in review_text['risk_and_regimes']
        assert 'family_mix/cost' in review_text['controls_and_qualification']
        assert '从现金扣除的佣金 52.00 元，成交价内含滑点 71.00 元' in review_text['cost_and_exposure']
        assert '签名' not in report and all('签名' not in text for text in review_text.values())
        assert '工程服务回执和原始账表' in report
        assert '佣金从现金扣除，滑点已计入成交价及成交额' in report
        assert '`trend_current_default_family_mix`' in report and '`t43_crossasset_opening`' in report
        assert '累计净收益严格更高且最大回撤幅度相等或更小' in report
        assert 'TS85-09' in report and '121,000.00 元' in report and '运行 ID' in report
        assert '| 2026 | 200 | 21.00% | 31.00% | 32.00%' in report
        assert '| 双滑点 |' in report and '| 延迟一日 |' in report
    else:
        assert '签名实账' in review_text['pnl_drivers'] and '签名账户' in report
    with pytest.raises(ValueError, match='notes_inventory_differs'):
        build_analyses(task, definition, review, goals, {k: v for k, v in notes.items() if k != 'TS99-05'})
    task['comparisons'][-1] = {**task['comparisons'][-2], 'comparison_id': 'wrong-cell'}
    with pytest.raises(ValueError, match='comparison_identity_differs'):
        build_analyses(task, definition, review, goals, notes)


def test_report_artifact_cannot_change_on_retry(tmp_path):
    path = tmp_path / 'economic-analyses-v1.json'
    _retain(path, {'comparison': 'first'})
    _retain(path, {'comparison': 'first'})
    with pytest.raises(ValueError, match='trend_existing_evidence_differs'):
        _retain(path, {'comparison': 'changed'})
