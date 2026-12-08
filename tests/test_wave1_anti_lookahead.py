from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from ops.live_shortlist import comparison
from quant_research.core.admission import DecisionClock
from quant_research.core.asof import asof, declared_universe_metadata
from quant_research.core.experiment import EvidenceError
from quant_research.core.live_selection import nomination_decision, nomination_decision_v2
from quant_research.core.visibility import prior_results_visible
from quant_research.lanes import etf, fsta, stocks
from quant_research_signal_runtime.dividend_features import sector_asof, sector_at
from quant_research_signals.dividend_profit_leaders import monthly_profit_leaders


def test_asof_enforces_both_clocks_and_carries_assumption_evidence():
    t = pd.DataFrame(dict(ts_code=list('ABCD'), valid_from=['2019', '2021', '2018', '2018'],
                          valid_to=['2020-12-31', None, '2019', None], known_at=['2019', '2019', '2018', '2021'],
                          source_ref='history', vintage_id='v'))
    assert asof(t, '2020-12-31')[0].ts_code.tolist() == ['A']
    for missing in (t.drop(columns='known_at'), t.assign(known_at=pd.NaT)):
        with pytest.raises(EvidenceError, match='missing_known_at'):
            asof(missing, '2020-12-31')
        rows, limits = asof(missing, '2020-12-31', allow_assumed_known_at='legacy extract')
        assert rows.ts_code.tolist() == ['A', 'D']
        assert limits == [dict(status='assumed_known_at', reason='legacy extract', source_ref='history', vintage_id='v')]
    active = t.iloc[[0]].assign(sector='one')
    with pytest.raises(EvidenceError, match='ambiguous_asof_record'):
        asof(pd.concat([active, active.assign(sector='two')]), '2020-12-31')
    assert declared_universe_metadata('Base20', '2026-11-01') == dict(
        declared_universe='Base20', selection_date='2026-11-01', tags=['universe_coverage_unknown'])


def test_u3_backfilled_sw2021_cannot_create_two_extra_profit_leader_seats():
    original = pd.DataFrame(dict(ts_code=list('ABCD'), in_date='20070101', out_date=None,
                                 l1_name='采掘', published_at='20070101', vintage_id='SW-old'))
    backfill = original.assign(l1_name=['煤炭', '煤炭', '石油石化', '石油石化'],
                               published_at='20210730', vintage_id='SW2021')
    def seats(sectors):
        stocks = [dict(code=c, sector=sectors[c], profit=p, price=10., yield_ttm=.03, stable_yield=.02)
                  for c, p in zip('ABCD', (40, 30, 20, 10))]
        return [row.code for row in monthly_profit_leaders(stocks)]
    assert seats(sector_at(pd.concat([original, backfill], ignore_index=True), '20191231')) == ['A', 'B']
    with pytest.raises(EvidenceError, match='historical_taxonomy_unavailable'):
        sector_asof(backfill, '20191231')
    undated = backfill.drop(columns=['published_at', 'vintage_id'])
    with pytest.raises(EvidenceError, match='historical_taxonomy_unavailable'):
        sector_asof(undated, '20191231')
    assert seats(sector_at(undated, '20191231')) == list('ABCD')


def test_u3_fsta_waits_for_actual_announcement_and_next_session():
    cal = pd.bdate_range('2024-03-07', periods=5)
    f = pd.DataFrame([dict(ts_code='A', end_date='20231231', ann_date='20240307',
                           f_ann_date='20240311', roe=2., assets_to_eqt=4.)])
    early = fsta.annual_features(f.drop(columns='f_ann_date'), cal, ['A'], cal)
    assert early.formation_date.min() == cal[1]
    restated = fsta.annual_features(f, cal, ['A'], cal)
    assert restated.formation_date.min() == cal[3]
    assert restated.available_at.eq(cal[3]).all()
    clock = DecisionClock()
    assert clock.next_available_session([cal[1], cal[-1], pd.NaT], cal).equals(
        pd.DatetimeIndex([cal[2], pd.NaT, pd.NaT]))


def test_industry_ambiguity_only_once_both_assignments_are_visible():
    t = pd.DataFrame(dict(ts_code=['A', 'A'], in_date='2010', out_date=None,
                          subindustry=['broker', 'bank'], known_at=['2010', '2021']))
    assert fsta.membership_map(t, pd.DatetimeIndex(['2019-12-31']), ['A']).iat[0, 0] == 'broker'
    with pytest.raises(EvidenceError, match='ambiguous historical financial subindustry'):
        fsta.membership_map(t, pd.DatetimeIndex(['2021-12-31']), ['A'])


def test_stocks_build_filters_before_fire_complement_ranks_and_lags_reports(monkeypatch):
    cal = pd.bdate_range('2022-03-04', periods=3)
    frame = pd.DataFrame(dict(ts_code=list('ABC'), formation_date=cal[1], industry='bank',
                              listed_date=[cal[0], cal[2], cal[0]], industry_known_at=[cal[0], cal[0], cal[2]],
                              industry_vintage='v1', industry_name='bank', pit_name='name',
                              circ_mv=50., adv20=3e7, beta120=1., vol120=.1, turnover_rate=.01,
                              payout=.02, close_price=10.))
    def annual(snapshot, name, fields):
        return pd.DataFrame(dict(ts_code=list('ABC'), end_date=pd.Timestamp('2021-12-31'),
                                 **{name + '_visible': cal[0]}, **dict.fromkeys(fields, 10.)))
    monkeypatch.setattr(stocks, 'annual_source', annual)
    formed = stocks.build(SimpleNamespace(table=lambda name: frame), cal)
    assert formed.ts_code.tolist() == ['A']
    assert (formed.at[0, 'available_at'], formed.at[0, 'industry_vintage']) == (cal[1], 'v1')


@pytest.mark.parametrize('late_field', ['listed_date', 'available_at', 'factor_known_at', 'industry_known_at'])
def test_u10_unobservable_rows_never_enter_cross_section(monkeypatch, late_field):
    day = pd.Timestamp('2022-01-04')
    rng = np.random.default_rng(112)
    n = 50
    frame = pd.DataFrame(dict(formation_date=day, ts_code=[f's{i}' for i in range(n)],
        industry=[str(i % 10) for i in range(n)], circ_mv=rng.uniform(10, 100, n),
        adv20=rng.uniform(2e7, 3e7, n), beta120=rng.normal(size=n), vol120=rng.uniform(size=n),
        score=rng.normal(size=n), available_at=day, listed_date='20190101',
        industry_known_at=day, factor_known_at=day, industry_vintage='2021', source_ann_date=day))
    scores = []
    original = stocks.residual_score
    def capture(pool, values):
        residual = original(pool, values)
        scores.append(pd.Series(residual.to_numpy(), index=pool.ts_code))
        return residual
    monkeypatch.setattr(stocks, 'residual_score', capture)
    poisoned = frame.iloc[[0]].assign(ts_code='extra', score=1e12, **{late_field: '2022-01-05'})
    baseline, _ = stocks.targets(frame, 'equity_market_neutral', 'score')
    result, receipt = stocks.targets(pd.concat([frame, poisoned], ignore_index=True), 'equity_market_neutral', 'score')
    pd.testing.assert_frame_equal(result, baseline, check_exact=True)
    pd.testing.assert_series_equal(scores[0], scores[1], check_exact=True)
    assert receipt.source_qualified.item() == n
    _, old = stocks.targets(frame.drop(columns='industry_known_at'), 'equity_market_neutral', 'score')
    assert old.attrs['limitations'][0]['status'] == 'industry_taxonomy_unprovenanced'


@pytest.mark.parametrize(('date', 'hour'), [('2024-01-09', 5), ('2024-07-09', 4)])
def test_u11_foreign_closes_obey_dst_and_never_reach_same_day_formation(date, hour):
    clock = DecisionClock('15:00')
    days = pd.date_range(date, periods=2)
    local = clock.external_known_at([date], source_timezone='America/New_York')[0]
    assert (local.day, local.hour) == (days[1].day, hour)
    with pytest.raises(EvidenceError, match='publication_after_decision'):
        clock.assert_no_future_leak(clock.at(days)[0], local)
    for stamp in (date, date + ' 16:00', local.tz_convert('UTC')):
        source = pd.DataFrame({'available_at': [stamp], 'value': [8.]})
        aligned = etf.align_available(source, days, 'value', clock=clock, source_timezone='America/New_York')
        assert pd.isna(aligned.iloc[0]) and aligned.iloc[1] == 8.


def test_etf_family_switch_changes_exposure_and_selection_on_effective_day(tmp_path):
    days = pd.bdate_range('2021-01-01', periods=180)
    codes = list('ABCDE')
    q = pd.MultiIndex.from_product([days, codes], names=['trade_date','ts_code']).to_frame(index=False)
    q['family'] = q.ts_code.map(dict(zip(codes, ['bank', 'bank', 'coal', 'medical', 'steel'])))
    switch = days[149]
    q.loc[q.ts_code.eq('B') & q.trade_date.ge(switch), 'family'] = 'govt_10y'
    q['total_return_index'] = np.repeat(np.arange(len(days)) + 100., len(codes))
    for field in ('raw_close', 'raw_pre_close','raw_open', 'open', 'pre_close', 'close', 'volume'):
        q[field] = 10.
    q['eligible'], q['adv20_cny'] = True, 1e8
    daily = pd.DataFrame({'available_at': days, 'trade_date': days})
    frames = dict(etf_quotes=q, shibor=daily.assign(rate_1w=1., rate_on=1., rate_3m=4.),
        pmi_initial=daily.assign(pmi=50.), margin=daily.assign(rzmre=1., rzche=1., rzye=1.),
        valuation=daily.assign(ts_code='000300.SH', pe_ttm=4.), treasury=daily.assign(y10_real=1., breakeven_10y=2.),
        fx=daily.assign(ts_code='EURUSD.FXCM', mid_close=1.), shares=q.assign(available_at=q.trade_date, flow_fraction=0., nav=10.))
    (tmp_path/'actions_share_actions.json').write_text('[]')
    inputs = etf.build(SimpleNamespace(table=frames.__getitem__, root=tmp_path))
    assert inputs['features']['funding_duration'].loc[[days[148], switch], 'B'].tolist() == [0., 3.]
    inputs['score'].loc[:, :] = [5.,4.,3.,2.,1.]
    target, decisions, receipt = etf.targets(inputs, 'adaptive_etf_rotation', 'funding_duration', direction=0)
    assert target.loc[decisions[0], 'B'] == 0 and target.loc[decisions[-1], 'B'] == .25
    assert receipt.attrs['family_source'] == 'dated_quote_family'


def test_u17_snapshot_uses_publication_time_strictly_before_freeze():
    def row(run, date, lane='dividend', signed=True):
        return dict(lane=lane, run_id=run, published_at=date, signed=signed)
    records = [row('Y', '2026-12-03'), row('X', '2026-12-02'), row('Z', '2026-12-04'),
               row('draft', '2026-12-02', signed=False), row('other', '2026-12-01', 'trend')]
    seen = prior_results_visible(records, lane='dividend', freeze_ts='2026-12-04T08:00:00+08:00')
    assert [r['run_id'] for r in seen] == ['X', 'Y']
    assert prior_results_visible(reversed(records), lane='dividend', freeze_ts='2026-12-04') == seen


def account(net, dd=-.1):
    return dict(total_return=net, max_drawdown=dd, sessions=1600)


def evidence():
    pair = dict(candidate=account(.11), control=account(.1))
    flags = {f'C{i}': 'observed' for i in range(1, 11)}
    flags['C3'] = {'bootstrap_se': .0002}
    return dict(formation_authenticated=True, diagnostics_2020=dict(full_window=True, flags=flags),
                stress_checks=dict(cost_2x=pair.copy(), delay_1d=pair.copy()))


def test_nomination_v2_enforces_unrounded_noise_and_2020_window():
    a, b = account(.100183), account(.1)
    assert nomination_decision(a, b)
    result = nomination_decision_v2(a, b, **evidence())
    assert result['legacy_performance_match'] and not result['qualified']
    assert result['unrounded_return_margin'] == a['total_return'] - b['total_return']
    assert result['reasons'] == ['within_noise_margin']
    kwargs = evidence()
    assert nomination_decision_v2(account(.12), b, **kwargs)['qualified']
    del kwargs['diagnostics_2020']['flags']['C6']
    assert nomination_decision_v2(account(.12), b, **kwargs)['reasons'] == ['diagnostics_2020_unverified']


@pytest.mark.parametrize('scenario', ['cost_2x', 'delay_1d'])
def test_nomination_rejects_either_inversion_or_missing_cell(scenario):
    kwargs = evidence()
    for bad in [account(.09), account(.12, -.1002), None]:
        kwargs['stress_checks'][scenario]['candidate'] = bad
        result = nomination_decision_v2(account(.11), account(.1), **kwargs)
        assert result['stress_status'][scenario] == ('unverified' if bad is None else 'inverted')
        assert not result['qualified']


def test_shortlist_rejects_manual_orders_even_with_passing_metrics_and_discloses_badges():
    kwargs = evidence()
    kwargs['formation_authenticated'] = False
    result = comparison('trend', 'item', 'cid', 'deployed', {'start':'2020-01-02','end':'2026-11-17'},
        50000, {'candidate': account(.2), 'control':account(.1)}, 'service', {'sha256':'ref'}, evidence=kwargs)
    assert result['performance_match'] and not result['qualified']
    assert result['reasons'] == ['formation_unauthenticated']
    assert result['diagnostic_badges']['full_window'] and len(result['diagnostic_badges']['flags']) == 10


def test_shortlist_retains_legacy_wins_pending_evidence_and_requires_matching_diagnostic_end(monkeypatch):
    from ops import live_shortlist as cli
    kwargs = evidence()
    current = dict(start='2020-01-02', end='2026-11-17')
    def form(item, evidence):
        return comparison('trend', item, item, 'deployed', current, 50000,
                          dict(candidate=account(.2), control=account(.1)), 'service', {'sha256':'ref'},
                          evidence=evidence, comparison_id=item, run_id=item)
    rows = [form('old', {}), form('ready', kwargs)]
    kwargs['diagnostics_2020']['end'] = '2026-10-31'
    rows.append(form('short', kwargs))
    monkeypatch.setattr(cli, 'live_strategies', lambda: {'deployed':'trend'})
    monkeypatch.setattr(cli, 'ObservatoryData', lambda **kwargs: SimpleNamespace(store=None,
        build_snapshot=lambda: dict(source=dict(errors=[]), source_revision='revision')))
    monkeypatch.setattr(cli, 'registered_books', lambda *args: rows)
    monkeypatch.setattr(cli, 'SignedBooks', lambda reader: None)
    monkeypatch.setattr(cli, 'diagnostic_deliveries', lambda store: [])
    report = cli.build()
    assert report['performance_matches'] == 3
    assert [r['item'] for r in report['eligible']] == ['ready']
    assert [r['item'] for r in report['requires_nomination_review']] == ['old', 'short']
