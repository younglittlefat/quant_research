from fractions import Fraction
from types import SimpleNamespace

import pandas as pd
import pytest

from quant_research_signal_runtime.dividend_profit_leader_features import DividendProfitLeaderFormations, ProfitLeaderStatements
from quant_research_signals.dividend_profit_leaders import (
    LEADER_SECTORS, monthly_profit_leaders, profit_leader_weights,
)
from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS


BANK = NAMED_BANKS[0]
R = {BANK: Fraction(1, 6), BASE: Fraction(5, 6)}
M = {BANK: Fraction(1, 12), BASE: Fraction(11, 12)}
K = {BANK: Fraction(1, 4), BASE: Fraction(3, 4)}


def _row(code, sector, f=.05, profit=100., prior=90.):
    return dict(code=code, sector=sector, price=10., yield_ttm=f, stable_yield=f, profit=profit, prior_profit=prior)


def test_monthly_profit_leader_source_is_pit_and_never_falls_back_to_older_profit(tmp_path):
    a, b, c, d = (f"00000{i}.SZ" for i in range(1, 5))

    def report(code, profit, period="20201231", ann="20210320", final="20210330", type_="1"):
        return dict(ts_code=code, end_date=period, ann_date=ann, f_ann_date=final, n_income_attr_p=profit, comp_type=type_)

    old = dict(period="20191231", ann="20200320", final="20200330")
    latest = [report(a, 300., **old), report(b, 100., **old), report(c, 100., **old, type_="2"),
              report(a, 1_000.), report(a, 2_000.), report(b, 200.), report(c, 200.), report(d, 50.)]
    pd.DataFrame(latest).to_parquet(tmp_path / "income.parquet")
    sp = pd.DataFrame([_row(a, "煤炭"), _row(b, "煤炭"), _row(c, "煤炭"), _row(d, "煤炭")]).set_index("code")
    reader = ProfitLeaderStatements(tmp_path)
    first = reader.monthly_leaders("20210330", sp)
    assert [l.code for l in first] == [a, b]
    after = reader.monthly_leaders("20210331", sp)
    assert [(l.code, l.profit, l.prior_profit) for l in after] == [(b, 200., 100.), (c, 200., None)]
    with pytest.raises(ValueError, match="increasing"):
        reader.monthly_leaders("20210331", sp)


def test_tradability_is_a_post_rank_gate_and_price_conflicts_block_output():
    a, b, c = (f"00000{i}.SZ" for i in range(1, 4))
    rows = [_row(a, "煤炭", profit=1000.), _row(b, "煤炭", profit=900.), _row(c, "煤炭", profit=800.)]
    ranking = monthly_profit_leaders(rows)
    assert [item.code for item in ranking] == [a, b]
    runtime = object.__new__(DividendProfitLeaderFormations)
    runtime._quote_conflicts = []
    histories = {
        a: SimpleNamespace(close=pd.Series([10.]), adv=pd.Series([4_999_999.]), advance=lambda day: None),
        b: SimpleNamespace(close=pd.Series([10.]), adv=pd.Series([5_000_000.]), advance=lambda day: None),
    }
    runtime.stock = histories.__getitem__
    panel = pd.DataFrame(rows).set_index("code")
    rejected = runtime._leader_row("20210331", 0, ranking[0], panel)
    admitted = runtime._leader_row("20210331", 0, ranking[1], panel)
    assert rejected == (None, "adv20_below_minimum")
    assert admitted[0]["code"] == b and admitted[1] == "eligible"
    histories[a].close.iat[0] = float("nan")
    assert runtime._leader_row("20210331", 0, ranking[0], panel) == (None, "no_valid_daily_trade")
    histories[a].close.iat[0] = 10.01
    assert runtime._leader_row("20210331", 0, ranking[0], panel) == (None, "conflicting_daily_monthly_close")
    with pytest.raises(ValueError, match="20210331.*000001.SZ.*10.0.*10.01"):
        runtime.targets()


def test_diversified_rep_ties_follow_sector_order_with_core_aggregation():
    codes = [BANK, *(f"00000{i}.SZ" for i in range(1, 7))]
    rows = [_row(code, sector) for code, sector in zip(codes, LEADER_SECTORS)]
    targets = profit_leader_weights(R, M, K, rows[:1], rows, {})
    assert targets["DSM01"] == {BANK: 5/24, **dict.fromkeys(codes[1:4], 1/8), BASE: 5/12}
    assert targets["control_DSM01"] == {BANK: 1/6, BASE: 5/6}
    assert targets["control_DSM04"] == {BANK: .25, BASE: .75}
    assert profit_leader_weights(R, M, K, rows[:1], [], {})["DSM01"] == targets["control_DSM01"]


def test_network_and_profit_persistence_use_the_same_seasonal_transform_in_matched_arms():
    a, b, c, d = (f"00000{i}.SZ" for i in range(1, 5))
    rows = [_row(a, "公用事业", .06, profit=200., prior=210.), _row(b, "公用事业", .07, profit=100., prior=150.),
            _row(c, "交通运输", .05, profit=100., prior=100.), _row(d, "通信", .04, profit=100., prior=None)]
    targets = profit_leader_weights(R, M, K, [_row(BANK, "银行")], rows, {})
    assert targets["DSM02"] == {BANK: 1/24, a: 1/12, c: 1/12, d: 1/12, BASE: 17/24}
    assert targets["control_DSM02"] == {BANK: 1/24, b: 1/12, c: 1/12, d: 1/12, BASE: 17/24}
    assert targets["DSM03"] == {c: .125, BASE: .875}
    assert targets["control_DSM03"] == {b: .125, c: .125, BASE: .75}


def test_sector_relative_returns_require_two_known_members_and_exclude_last_21_sessions():
    a, b, c, d, single = (f"00000{i}.SZ" for i in range(1, 6))
    rows = [_row(a, "煤炭"), _row(b, "煤炭"), _row(c, "公用事业"), _row(d, "公用事业"), _row(single, "交通运输")]
    daily = {BANK: [0.] * 126, BASE: [0.] * 126, a: [.005] * 105 + [-.1] * 21,
             b: [None] * 25 + [.005] * 80 + [-.1] * 21, c: [-.005] * 105 + [.1] * 21,
             d: [-.005] * 105 + [.1] * 21, single: [.05] * 126}
    control = {BANK: .25, BASE: .75}
    t = profit_leader_weights(R, R, K, [_row(BANK, "银行")], rows, daily)
    assert t["DSM04"] == {a: .125, b: .125, BANK: 3/16, BASE: 9/16}
    assert t["control_DSM04"] == control
    daily[b][25] = None
    assert profit_leader_weights(R, R, K, [_row(BANK, "银行")], rows, daily)["DSM04"] == control


def test_down_day_selection_requires_positive_full_window_wealth_and_a_matched_income_control():
    a, b, c, not_rising = (f"00000{i}.SZ" for i in range(1, 5))
    rows = [_row(a, "煤炭", .06), _row(b, "煤炭", .08), _row(c, "通信", .07), _row(not_rising, "交通运输", .10)]
    daily = {BANK: [-.02] * 30 + [.01] * 96, BASE: [0.] * 126,
             a: [.03] * 30 + [.01] * 96, b: [.01] * 126, c: [.02] * 126, not_rising: [.04] * 30 + [-.02] * 96}
    t = profit_leader_weights(R, R, K, [_row(BANK, "银行")], rows, daily)
    assert t["DSM05"] == {a: .25, c: .25, BANK: .125, BASE: .375}
    assert t["control_DSM05"] == {b: .25, c: .25, BANK: .125, BASE: .375}
    daily[BANK][0] = None
    t = profit_leader_weights(R, R, K, [_row(BANK, "银行")], rows, daily)
    assert t["DSM05"] == t["control_DSM05"] == {BANK: .25, BASE: .75}
