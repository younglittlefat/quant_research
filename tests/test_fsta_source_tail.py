import pandas as pd
import pytest

from quant_research.adapters.fsta_source_tail import (
    extend_prices, extend_monthly_base, require_unchanged_memberships, membership_versions,
)


def inputs():
    days = pd.to_datetime(['2026-09-30', '2026-10-08', '2026-10-30', '2026-11-05'])
    old_raw = pd.DataFrame({'trade_date': days[:1], 'ts_code': ['A'], 'open_price': [10.],
        'high_price': [11.], 'low_price': [9.], 'close_price': [10.], 'volume': [3.],
        'amount': [1.23], 'adj_factor': [2.]})
    old_prices = pd.DataFrame({'trade_date': days[:1], 'ts_code': ['A'], 'open': [20.],
        'close': [20.], 'is_suspended': [False], 'is_delisted': [False],
        'up_limit': [22.], 'down_limit': [18.], 'adv20': [0.]})
    life = pd.DataFrame({'ts_code': ['A'], 'name': ['A'], 'status': ['L'],
                         'list_date': ['20100101'], 'delist_date': [None]})
    basic = pd.DataFrame({'trade_date': days, 'ts_code': 'A', 'turnover_rate': 1., 'dv_ttm': 2., 'total_mv': 3.})
    limits = pd.DataFrame({'trade_date': days, 'ts_code': 'A', 'up_limit': 11., 'down_limit': 9.})
    suspended = pd.DataFrame(columns=['trade_date', 'ts_code', 'suspend_type'])
    member = pd.DataFrame({'ts_code': ['A'], 'subindustry': ['broker'],
                           'in_date': pd.to_datetime(['2010-01-01']), 'out_date': [pd.NaT]})
    base = member.assign(formation_date=days[0], target_weight=1.)
    tables = {'raw_daily': old_raw, 'prices': old_prices, 'lifecycle': life, 'daily_basic': basic.iloc[:1],
              'limits': limits.iloc[:1], 'suspensions': suspended, 'quote_repairs': pd.DataFrame(),
              'memberships': member, 'base_targets': base, 'financial_targets': base}
    daily = pd.DataFrame({'trade_date': days, 'ts_code': 'A', 'open': 10., 'high': 11.,
                          'low': 9., 'close': 10., 'vol': 2.5, 'amount': 1.235})
    api = {'daily': daily, 'adj_factor': pd.DataFrame({'trade_date': days, 'ts_code': 'A', 'adj_factor': 2.}),
           'daily_basic': basic, 'stk_limit': limits, 'suspend_d': suspended}
    return tables, api, days, life


def test_preserves_frozen_prefix_and_rounding_reports_actual_vendor_revision():
    tables, api, days, life = inputs()
    new, receipt = extend_prices(tables, api, days, life)
    pd.testing.assert_frame_equal(new['raw_daily'].iloc[:1], tables['raw_daily'])
    assert new['raw_daily'].iloc[1].amount == 1.24
    assert new['raw_daily'].iloc[1].volume == 3.
    assert receipt['overlap_checks'][0]['different_rows']['amount'] == 1
    assert receipt['status'] == 'candidate_inputs_not_admitted'
    assert receipt['unresolved_gaps'] == []
    api['daily'].loc[3, 'close'] = 1000.
    later, _ = extend_prices(tables, api, days, life)
    pd.testing.assert_frame_equal(new['prices'].iloc[:3], later['prices'].iloc[:3])


def test_missing_quote_needs_actual_suspension_and_never_creates_base_eligibility():
    tables, api, days, life = inputs()
    api['daily'] = api['daily'].drop(index=2)
    incomplete, receipt = extend_prices(tables, api, days, life)
    assert receipt['unresolved_gaps'] == [{'date': '2026-10-30', 'ts_code': 'A', 'field': 'quote_or_suspension'}]
    api['suspend_d'] = pd.DataFrame({'trade_date': [days[2]], 'ts_code': ['A'], 'suspend_type': ['S']})
    marked, receipt = extend_prices(tables, api, days, life)
    assert receipt['unresolved_gaps'] == []
    assert marked['prices'].iloc[2]['close'] == 20.
    with pytest.raises(Exception, match='monthly Base has no observed eligible quotes'):
        extend_monthly_base(tables, marked['raw_daily'], days, current_memberships=tables['memberships'])


def test_base_appends_completed_month_only_and_keeps_old_boundary_formation():
    tables, api, days, life = inputs()
    new, _ = extend_prices(tables, api, days, life)
    base = extend_monthly_base(tables, new['raw_daily'], days, current_memberships=tables['memberships'])['base_targets']
    assert base.formation_date.tolist() == [days[0], days[2]]
    pd.testing.assert_frame_equal(base.iloc[:1], tables['base_targets'])
    bad = dict(api); bad['adj_factor'] = api['adj_factor'].drop(index=1)
    with pytest.raises(Exception, match='no positive adjustment factor'):
        extend_prices(tables, bad, days, life)


def test_vendor_retroactive_membership_is_not_silently_applied_or_ignored():
    tables, _, _, _ = inputs()
    current = tables['memberships'].copy()
    current['out_date'] = pd.Timestamp('2026-06-30')
    with pytest.raises(Exception, match='review PIT/Base'):
        require_unchanged_memberships(tables['memberships'], current)


def test_observed_membership_revision_is_prospective_and_future_append_is_causal():
    tables, api, days, life = inputs()
    new, _ = extend_prices(tables, api, days, life)
    old = tables['memberships']
    tables['memberships'] = pd.concat([old, old.assign(ts_code='B')], ignore_index=True)
    current = tables['memberships'].copy()
    current.loc[current.ts_code.eq('A'), 'out_date'] = pd.Timestamp('2026-06-30')
    calendar = pd.to_datetime(['2026-09-30', '2026-10-30', '2026-11-30', '2026-12-01'])
    raw = pd.concat([new['raw_daily'], new['raw_daily'].assign(ts_code='B'),
                     new['raw_daily'].iloc[[0]].assign(trade_date=calendar[2]),
                     new['raw_daily'].iloc[[0]].assign(trade_date=calendar[2], ts_code='B')])
    vintage = {'retrieved_at': '2026-10-30T15:59:01+00:00', 'memberships': current}
    result = extend_monthly_base(tables, raw, calendar, current_memberships=current,
                                 membership_vintages=[vintage])['base_targets']
    pd.testing.assert_frame_equal(result.iloc[:1], tables['base_targets'])
    assert set(result.loc[result.formation_date.eq(calendar[1]), 'ts_code']) == {'A', 'B'}
    assert result.loc[result.formation_date.eq(calendar[2]), 'ts_code'].tolist() == ['B']
    future = tables['memberships'].copy()
    later = extend_monthly_base(tables, raw, calendar, current_memberships=future,
        membership_vintages=[vintage, {'retrieved_at': '2026-12-01T08:00:00+00:00',
                                      'memberships': future}])['base_targets']
    pd.testing.assert_frame_equal(result, later)


@pytest.mark.parametrize('times', [
    ['2026-11-05'], ['2026-11-05T08:00:00Z', '2026-11-05T08:00:00Z'],
    ['2026-11-05T08:00:00Z', '2026-11-04T08:00:00Z'],
])
def test_observed_membership_rejects_ambiguous_or_unordered_times(times):
    tables, _, _, _ = inputs()
    members = tables['memberships']
    with pytest.raises(Exception, match='timezone|strictly increasing'):
        membership_versions(members, members,
            [{'retrieved_at': value, 'memberships': members} for value in times])


def test_observed_membership_requires_the_actual_current_capture():
    tables, _, _, _ = inputs()
    members = tables['memberships']
    current = members.assign(out_date=pd.Timestamp('2026-06-30'))
    with pytest.raises(Exception, match='review PIT/Base'):
        membership_versions(members, current,
            [{'retrieved_at': '2026-11-05T08:00:00Z', 'memberships': members}])
