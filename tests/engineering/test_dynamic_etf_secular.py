import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime.dynamic_etf_round import _formation, market_input
from quant_research_signals import dynamic_etf_secular as secular


def market():
    rng = np.random.default_rng(92)
    returns = rng.normal(.002, .012, (260, 8))
    price = pd.DataFrame(np.exp(returns.cumsum(axis=0)), index=pd.bdate_range('2010-01-01', periods=260))
    eligible = price.gt(0)
    eligible.iloc[170:, 7] = False
    return dict(price=price, open=price, close=price, amount=price, eligible=eligible)


@pytest.mark.parametrize('fn,params,lookback', [
    ('skip_month_leader', dict(skip=20), 220),
    ('anonymous_alpha_leader', dict(w=120), 132),
    ('long_high_nearness', dict(w=200), 220),
    ('switch_advantage', dict(delta=.05), 120),
    ('own_trend_line', dict(w=60), 120)])
def test_formation_worlds(fn, params, lookback):
    panels = market()
    rule = dict(parameters=params, lookback=lookback)
    if fn == 'anonymous_alpha_leader':
        rule['market_factor'] = 'anonymous_equal_weight'
    function = getattr(secular, fn)
    names = {i:f'z{8-i}' for i in range(8)}
    blind = {k:v.iloc[:,::-1].rename(columns=names) for k,v in panels.items()}
    shifted = {k:v.set_axis(v.index+pd.Timedelta(days=863)) for k,v in panels.items()}
    future = {k:v.copy() for k,v in panels.items()}
    future['price'].iloc[231:] *= 99
    factors = [market_input(p,[rule]) for p in (panels,blind,shifted,future)]
    if factors[0] is not None:
        for n in (1,2,3):
            np.testing.assert_array_equal(factors[0].iloc[:231], factors[n].iloc[:231])
        score = lambda p,x: secular.alpha_scores(p['price'].iloc[:231],x,120)
        pd.testing.assert_series_equal(score(panels,factors[0]).rename(names),score(blind,factors[1]).iloc[::-1],check_exact=True)
    for direct in (False,True):
        def choose(p, x, prior=(), truncated=False):
            return _formation(p,230,rule,function,frozenset(prior),direct,factor=x,truncated=truncated)
        main = choose(panels,factors[0])
        assert main == choose(panels,None,truncated=True) == choose(shifted,factors[2]) == choose(future,factors[3])
        assert {names[s] for s in main} == choose(blind,factors[1])
        if fn == 'anonymous_alpha_leader':
            assert main == choose(panels,factors[0],prior=[7])


def test_departed_symbol_changes_only_eligible_day_and_removed_market():
    panels = market()
    price, eligible = panels['price'], panels['eligible']
    x = secular.anonymous_market(price,eligible)
    changed = price.copy()
    changed.iloc[169,7] *= 3
    changed_x = secular.anonymous_market(changed,eligible)
    assert np.flatnonzero(~np.isclose(x,changed_x,equal_nan=True)).tolist() == [169]
    omitted = secular.anonymous_market(price.iloc[:,:-1],eligible.iloc[:,:-1])
    assert not np.isclose(omitted.iloc[169], x.iloc[169])
    np.testing.assert_array_equal(omitted.iloc[170:], x.iloc[170:])


def test_alpha_with_intercept_and_degenerate_windows():
    x = pd.Series(np.linspace(-.01,.01,121))
    a,b = .003,1.7
    y = a + b*x.iloc[1:]
    price = pd.DataFrame({'test':np.exp(np.r_[0., y.cumsum()])})
    score = secular.alpha_scores(price,x,120)['test']
    assert score == pytest.approx(120*a)
    assert (y-score/120-b*x.iloc[1:]).sum() == pytest.approx(0.)
    for factor in (x*0, x*1e-10, x.mask(x.index==31)):
        for control in (True, False):
            assert not secular.anonymous_alpha_leader(price=price,eligible=price.iloc[-1].gt(0),
                    market_factor=factor,w=120,control=control)


def test_new_high_tie_uses_momentum_and_sma_veto_has_no_substitute():
    price = pd.DataFrame({s:np.exp(k*np.linspace(0,1,221)) for s,k in [('a',.2),('b',.4),('c',.8)]})
    eligible = price.iloc[-1].gt(0)
    assert 'c' in secular.long_high_nearness(price=price,eligible=eligible,w=200,control=False)
    price.iloc[-1,2] *= .86
    assert secular.own_trend_line(price=price,eligible=eligible,w=60,control=True) == {'c'}
    assert not secular.own_trend_line(price=price,eligible=eligible,w=60,control=False)


def test_switch_buffer_and_anonymous_tie():
    u = np.linspace(0,1,121)
    price = pd.DataFrame({'old':np.exp(.25*u),'new':np.exp(.28*u)})
    def choose(direct=False):
        return secular.switch_advantage(price=price,opens=price,closes=price,amount=price,
                eligible=price.iloc[-1].gt(0),prior=frozenset(['old']),delta=.05,control=direct)
    assert choose(True) == {'new'} and choose() == {'old'}
    price['new'] = np.exp(.32*u)
    assert choose() == {'new'}
    price['new'] = price.old
    assert not choose(True) and choose() == {'old'}


def test_past_perturbation_changes_seats_and_c2_rebuilds_factor():
    from ops.backtest_service.dynamic_etf_round import variant_grid
    panels = market()
    rule = dict(parameters=dict(w=120),lookback=132,step=40,market_factor='anonymous_equal_weight')
    fn = secular.anonymous_alpha_leader
    day = 230
    baseline = _formation(panels,day,rule,fn,frozenset(),False)
    past = {k:v.copy() for k,v in panels.items()}
    # Lower the prior day's and today's prices for the actual winners together.
    past['price'].loc[past['price'].index[day-1:day+1],list(baseline)] *= .01
    assert baseline and _formation(past,day,rule,fn,frozenset(),False) != baseline
    dates = panels['price'].index[140:]
    rebuilt = {k:v.drop(columns=3) for k,v in panels.items()}
    observed = []
    def observe(**kwargs):
        observed.append(kwargs['market_factor'].copy())
        return fn(**kwargs)
    variant_grid(panels, dates, rule, observe, {}, excluded_symbol=3)
    expected = secular.anonymous_market(rebuilt['price'],rebuilt['eligible'])
    original = secular.anonymous_market(panels['price'],panels['eligible'])
    for supplied in observed:
        pd.testing.assert_series_equal(supplied, expected.loc[supplied.index],check_exact=True)
        assert not original.loc[supplied.index].equals(supplied)


def test_gate_annotation_binds_to_executed_parameters():
    from ops.backtest_service.dynamic_round_delivery import proposal_formula
    line = '**公式** winner above own SMA(W)'
    rule = dict(formula=line+' W=60 (Gate 1), lookback=120, C1 54/66.',parameters={'w':60},
                neighbors={'lower':{'w':54},'upper':{'w':66}},lookback=120)
    assert proposal_formula(rule,{line}) == line
    with pytest.raises(ValueError):
        proposal_formula(dict(rule,parameters={'w':200}),{line})
