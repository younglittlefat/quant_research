"""Report preparation uses registered identities and immutable researcher notes."""

from pathlib import Path

import pytest

from ops.backtest_service.report_trend_drawdown import COHORTS, _retain, build_analyses


def test_analysis_map_uses_all_registered_comparison_ids_and_real_cost_fields(tmp_path):
    items = {f'TS99-{i:02d}': f'candidate_{i}' for i in range(1, 6)}
    metrics = {'annual_return': .31, 'max_drawdown': -.30, 'sharpe': 1.2, 'sessions': 200}
    period = {'native_order_totals': {'cost': 52., 'slippage_cost': 71.},
              'asset_pnl_cny': {'ETF': 1200.}, 'mean_invested_weight': .8,
              'filled_orders': 7}
    roles = {role + '/' + scenario: {'metrics_252': metrics,
             'account_summary': {'periods': {'full_cohort': period}},
             'signed_trend_attribution': {'pnl_by_regime_cny': {'up': 1000., 'down': 200.},
                                          'trend_income_cny': 1000.}}
             for role in items.values() for scenario in ('normal', 'cost', 'delay')}
    comparisons = {item: {'incumbent/' + scenario: {'annual_return_gap': .03,
                                                    'drawdown_increment': -.05}
                          for scenario in ('normal', 'cost', 'delay')} for item in items}
    cohort_review = {'roles': roles, 'comparisons': comparisons,
                     'signed_qualification': {'production_adoption_certified': False,
                                              'live_opening_tradability_certified': False}}
    review = {'candidates': {item: {'candidate_role': role} for item, role in items.items()},
              'cohorts': dict.fromkeys(COHORTS, cohort_review)}
    definition = {'candidates': items, 'controls': dict.fromkeys(items, ['incumbent']),
                  'classifications': dict.fromkeys(items, 'variant'),
                  'experiments': {role: {'hypothesis': 'Economic hypothesis'} for role in items.values()}}
    task = {'comparisons': [{'kind': 'campaign', 'item_id': item,
                             'comparison_id': f'registered:{item}:{cohort}',
                             'account_root': str(tmp_path / cohort / '_accounts')}
                            for cohort in COHORTS for item in items]}
    goals = {'candidates': {item: {'checks': {'return': True}} for item in items}}
    notes = {item: {'interpretation': 'Observed rotation and real P&L',
                    'decision': 'Continue historical research'} for item in items}
    result = build_analyses(task, definition, review, goals, notes)
    assert set(result) == {f'registered:{item}:{cohort}' for item in items for cohort in COHORTS}
    assert len(result) == 40
    assert '52.00 元' in result['registered:TS99-01:continuous']['cost_and_exposure']
    assert 'Observed rotation' in result['registered:TS99-01:continuous']['pnl_drivers']
    assert result['registered:TS99-01:continuous']['decision'] == notes['TS99-01']['decision']
    with pytest.raises(ValueError, match='notes_inventory_differs'):
        build_analyses(task, definition, review, goals, {k: v for k, v in notes.items() if k != 'TS99-05'})


def test_report_artifact_cannot_change_on_retry(tmp_path):
    path = tmp_path / 'economic-analyses-v1.json'
    _retain(path, {'comparison': 'first'})
    _retain(path, {'comparison': 'first'})
    with pytest.raises(ValueError, match='trend_existing_evidence_differs'):
        _retain(path, {'comparison': 'changed'})
