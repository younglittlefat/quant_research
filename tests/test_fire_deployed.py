import numpy as np
import pandas as pd
import pytest

from quant_research_signals import fire_deployed as fire
from quant_research_signal_runtime.fire_deployed import prepare


def test_frozen_native_base_checks_source_identity_and_uses_existing_account_policy(tmp_path, monkeypatch):
    import json
    from quant_research_signal_runtime import fire_deployed as runtime
    from quant_research_signal_runtime.fire_provider import SignalFire
    from quant_research.adapters.storage import file_hash
    source = tmp_path/'source.json'
    source.write_text('{}')
    source_ref = runtime._ref(source)
    validation = tmp_path/'validation.json'
    proof = {'status': 'passed', 'source_ref': source_ref,
             'code_files': {runtime.__name__: file_hash(runtime.__file__), fire.__name__: file_hash(fire.__file__)}}
    validation.write_text(json.dumps(proof))
    targets = pd.DataFrame({'formation_date': pd.to_datetime(['2026-11-12','2026-11-13']),
                           'ts_code': ['511010.SH']*2, 'target_weight': [.175]*2})
    calls = []
    def generate(ref, **kwargs):
        calls.append(ref)
        return targets, {'actual_target_end': '2026-11-13', 'visibility': 'synthetic fixture'}
    monkeypatch.setattr(runtime, 'generate', generate)
    declaration = {'source_ref': source_ref, 'validation_ref': runtime._ref(validation)}
    frozen = runtime.freeze_base(declaration, tmp_path/'frozen', end='2026-11-13')
    account = SignalFire.__new__(SignalFire)
    account.deployed_base, account.deployed_base_workspace = frozen, tmp_path
    from types import SimpleNamespace
    account.market = SimpleNamespace(calendar=pd.bdate_range('2026-11-12', '2026-11-16'))
    account.start, account.end = '2026-11-13', '2026-11-16'
    actual, details = account.base_targets()
    pd.testing.assert_frame_equal(actual, targets, check_exact=True)
    assert details['receipt'].source_qualified.tolist() == [1, 1]
    assert details['receipt'].economic_policy.tolist() == ['deployed_daily_carry'] * 2
    assert len(calls) == 1
    proof['source_ref'] = {**source_ref, 'sha256': '0'*64}
    validation.write_text(json.dumps(proof))
    declaration['validation_ref'] = runtime._ref(validation)
    with pytest.raises(ValueError, match='lacks exact validation'):
        runtime.freeze_base(declaration, tmp_path/'changed', end='2026-11-13')
    assert len(calls) == 1


def test_exdiv_uses_announcement_and_exact_five_calendar_day_window():
    date = pd.Timestamp('2026-11-02')
    codes = fire.BANK_CODES
    events = pd.DataFrame({'ts_code': codes,
        'ann_date_dt': [date-pd.Timedelta(days=20)]*5+[date+pd.Timedelta(days=1)],
        'ex_date_dt': [date-pd.Timedelta(days=n) for n in (5, 4, 0, 6, -1, 2)]})
    anchor = pd.Series(1./6, index=codes)
    out = fire.exdiv_reentry(anchor, events, date)
    assert out.loc[list(codes[:2])].eq(0).all()
    assert out.loc[list(codes[2:])].eq(.25).all()
    assert anchor.eq(1./6).all()


def test_all_blocked_retains_deployed_equal_weight_fallback():
    date = pd.Timestamp('2026-11-02')
    events = pd.DataFrame({'ts_code': fire.BANK_CODES, 'ann_date_dt': date-pd.Timedelta(days=20),
                          'ex_date_dt': date-pd.Timedelta(days=1)})
    out = fire.exdiv_reentry(pd.Series(1./6, index=fire.BANK_CODES), events, date)
    expected = pd.Series(1./6, index=fire.BANK_CODES)
    pd.testing.assert_series_equal(out, expected/expected.sum(), check_exact=True)


def test_margin_pressure_future_append_is_causal():
    dates = pd.bdate_range('2020-01-01', periods=420)
    values = pd.Series(np.exp(np.arange(420)/500)+np.sin(np.arange(420)/9)/20, index=dates)
    original = fire.margin_pressure(values.iloc[:350], dates[:350])
    values.iloc[350:] *= 1000
    extended = fire.margin_pressure(values, dates)
    pd.testing.assert_series_equal(original, extended.iloc[:350], check_exact=True)
    assert original.iloc[:123].eq(0).all()
    assert original.iloc[123:].ne(0).any()


@pytest.mark.parametrize('pressure,veto', [(-1., False), (np.nextafter(-1., -np.inf), True),
                                         (np.nextafter(-1., np.inf), False)])
def test_margin_veto_boundary_and_sleeve_funding(pressure, veto):
    out = fire.asset_allocation(pressure)
    assert out['bank'] == pytest.approx(.37 if veto else .4)
    assert out['bond_5y'] == pytest.approx(.195 if veto else .175)
    assert out['gold'] == pytest.approx(.21 if veto else .20)
    assert out['cash'] == pytest.approx(.15)
    assert sum(out.values()) == pytest.approx(1.)


def test_anchor_keeps_state_when_score_gain_is_insufficient():
    previous = pd.Series(1./6, index=fire.BANK_CODES)
    result = fire.cost_aware_anchor(pd.Series(0., index=fire.BANK_CODES), previous)
    pd.testing.assert_series_equal(result, previous, check_exact=True)
    assert result is not previous


def test_runtime_loader_filters_future_rows_before_calendar_and_features():
    dates = pd.bdate_range('2015-01-05', periods=65)
    def price_rows(codes):
        return pd.DataFrame([{'ts_code': code, 'trade_date': date.strftime('%Y%m%d'),
                              'close_price': 10.+i/100} for i, date in enumerate(dates) for code in codes])
    basics = price_rows(fire.BANK_CODES)
    for name in ('pb', 'dv_ttm', 'total_mv', 'turnover_rate', 'volume_ratio'):
        basics[name] = 1.
    finance = pd.DataFrame([{'ts_code': code, 'ann_date': '20141231', 'roe_yearly': 1.,
                            'roa': 1., 'netprofit_yoy': 1., 'debt_to_assets': 1.} for code in fire.BANK_CODES])
    raw = {'bank_prices': price_rows(fire.BANK_CODES), 'etf_prices': price_rows(fire.ETF_CODES.values()),
        'basics': basics, 'finance': finance,
        'dividends': pd.DataFrame(columns=['ts_code','ann_date','ex_date','pay_date','div_proc','cash_div_tax']),
        'listed': pd.DataFrame({'ts_code': fire.BANK_CODES, 'list_date': '20000101'}),
        'market_margin': pd.DataFrame({'trade_date': dates.strftime('%Y%m%d'), 'rzrqye': 100.}),
        'bank_margin': pd.DataFrame({'trade_date': dates.strftime('%Y%m%d'), 'rzrqye': 100., 'ts_code': fire.BANK_CODES[0]})}
    prefix = prepare(raw, end=dates[40])
    targets, receipt = fire.i9a3_targets(**prefix)
    raw['bank_prices'].loc[raw['bank_prices'].trade_date > dates[40].strftime('%Y%m%d'), 'close_price'] = 99999
    raw['finance'] = pd.concat([finance, finance.assign(ann_date=dates[-1].strftime('%Y%m%d'), roe_yearly=99999)])
    later, _ = fire.i9a3_targets(**prepare(raw, end=dates[-1]))
    pd.testing.assert_frame_equal(targets, later.loc[later.formation_date <= dates[40]].reset_index(drop=True), check_exact=True)
    assert targets.formation_date.max() == dates[40]
    assert receipt.margin_veto.eq(False).all()
    assert targets.groupby('formation_date').target_weight.sum().between(.849999, .850001).all()
