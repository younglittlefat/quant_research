from fractions import Fraction

import pytest

from quant_research_signal_runtime.dividend_leader_confirmation_features import DividendLeaderConfirmationFormations
from quant_research_signal_runtime.dividend_profit_leader_features import DividendProfitLeaderFormations
from quant_research_signals.dividend_leader_confirmation import leader_confirmation_weights
from quant_research_signals.dividend_profit_leaders import ProfitLeader
from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS


BANK = NAMED_BANKS[0]
R = {BANK: Fraction(1, 6), BASE: Fraction(5, 6)}
SEASONAL = {BANK: Fraction(1, 12), BASE: Fraction(11, 12)}
CORE = {BANK: Fraction(1)}


def _row(code, sector, paid=.05, profit=100., prior=90.):
    return dict(code=code, sector=sector, price=10., yield_ttm=paid, stable_yield=paid, profit=profit, prior_profit=prior)


def _go(rows, daily, seasonal=R):
    return leader_confirmation_weights(R, seasonal, CORE, [], rows, daily)


def test_two_duration_weighting_uses_real_sessions_and_positive_sample_volatility():
    a, b, c, d, e = [f"00000{i}.SZ" for i in range(1, 6)]
    rows = [_row(a, "煤炭"), _row(b, "交通运输"), _row(c, "通信"),
            _row(d, "食品饮料"), _row(e, "公用事业")]
    daily = {a: [0., .01] * 63, b: [.01] * 126, c: [-.04] * 63 + [.01] * 63,
             d: [.02] * 63 + [None] * 14 + [0., .005] * 24 + [.008], e: [0., .01] * 63}
    targets = _go(rows, daily)
    assert targets["DSN01"] == {a: .25, e: .25, BANK: .5}
    assert targets["control_DSN01"] == {BANK: 1/6, BASE: 5/6}
    assert targets["DSN01"] == targets["control_DSN05"]
    assert _go(reversed(rows), daily) == targets


def test_earnings_growth_and_price_confirmation_share_budget_and_seasonal_switch():
    a, b, c = [f"00000{i}.SZ" for i in range(1, 4)]
    rows = [_row(a, "煤炭", profit=150., prior=100.), _row(b, "煤炭", profit=140., prior=100.),
            _row(c, "通信", profit=120., prior=100.)]
    daily = {a: [None] * 126, b: [.002] * 126, c: [.003] * 126}
    targets = _go(rows, daily, SEASONAL)
    assert targets["DSN02"] == {b: 1/6, c: 1/6, BANK: 1/36, BASE: 23/36}
    assert targets["control_DSN02"] == {a: 1/6, c: 1/6, BANK: 1/36, BASE: 23/36}


def test_downside_is_measured_on_common_days_and_requires_strict_improvement():
    a, b, x = [f"00000{i}.SZ" for i in range(1, 4)]
    rows = [_row(a, "煤炭"), _row(b, "通信"), _row(x, "银行")]
    daily = {a: [.005] * 126, b: [-.04, .08] * 63, BANK: [-.01, .02] * 63, x: [.2] * 126}
    targets = _go(rows, daily)
    assert targets["DSN03"] == {a: .25, BANK: .75}
    assert targets["control_DSN03"] == {b: .25, BANK: .75}

    daily[BANK][:26] = [None] * 26
    assert _go(rows, daily)["DSN03"] == targets["DSN03"]
    daily[BANK][26] = None
    unresolved = _go(rows, daily)
    assert unresolved["DSN03"] == unresolved["control_DSN03"] == {BANK: 1.}

    daily[BANK] = [.005] * 126
    no_improvement = _go(rows, daily)
    assert no_improvement["DSN03"] == {BANK: 1.}
    assert no_improvement["control_DSN03"] == targets["control_DSN03"]


def test_sector_profit_uses_two_seats_and_fixed_sector_ties_while_individual_growth_may_be_negative():
    a, b, c, d, e, f = [f"00000{i}.SZ" for i in range(1, 7)]
    rows = [_row(a, "煤炭", .04, profit=140., prior=100.), _row(b, "煤炭", .08, profit=100., prior=100.),
            _row(c, "石油石化", .06, profit=80., prior=100.), _row(d, "石油石化", .08, profit=160., prior=100.),
            _row(e, "公用事业", .06, profit=130., prior=100.), _row(f, "公用事业", .09, profit=110., prior=100.)]
    daily = {row["code"]: [.003] * 126 for row in rows}
    daily[d] = [-.003] * 126
    targets = _go(rows, daily)
    assert targets["DSN04"] == {a: 1/3, c: 1/3, BANK: 1/3}
    assert targets["control_DSN04"] == {b: 1/3, c: 1/3, BANK: 1/3}
    rows[3]["prior_profit"] = None
    targets = _go(rows, daily)
    assert targets["DSN04"] == {a: 1/3, e: 1/3, BANK: 1/3}
    assert targets["control_DSN04"] == {b: 1/3, f: 1/3, BANK: 1/3}


def test_hedge_uses_independent_63_day_coverage_and_21_day_portfolio_coverage():
    daily = {BANK: [None] * 63 + [None] * 13 + [-.01] * 50,
             BASE: [None] * 63 + [-.01] * 50 + [None] * 13}
    assert _go([], daily)["DSN05"] == {BANK: .5}
    daily[BANK] = [None] * 63 + [None] * 8 + [-.01] * 50 + [None] * 5
    assert _go([], daily)["DSN05"] == {BANK: .5}
    daily[BANK] = [None] * 63 + [None] * 7 + [-.01] * 50 + [None] * 6
    no_hedge = _go([], daily)
    assert no_hedge["DSN05"] == no_hedge["control_DSN05"] == {BANK: 1.}
    daily[BANK] = [None] * 63 + [-.01] * 42 + [.001] * 21
    assert _go([], daily)["DSN05"] == {BANK: 1.}
    daily[BANK] = [-.01] * 126
    daily[BASE] = [0.] * 126
    assert _go([], daily)["DSN05"] == {BANK: 1.}


def test_n_keeps_m_eligibility_and_customizes_the_affected_roles_only():
    assert DividendLeaderConfirmationFormations.observe is DividendProfitLeaderFormations.observe
    runtime = object.__new__(DividendLeaderConfirmationFormations)
    bank = ProfitLeader("000001.SZ", "银行", 100., 90.)
    assert "control_DSN01" not in runtime._conflict_roles(bank)
    assert "DSN03" not in runtime._conflict_roles(bank)
    assert "DSN02" in runtime._conflict_roles(bank)
    with pytest.raises(ValueError, match="unexpected industry membership"):
        _go([_row(f"00000{i}.SZ", "煤炭") for i in range(1, 4)], {})
