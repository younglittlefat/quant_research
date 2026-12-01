from dataclasses import replace

import pandas as pd
import pytest

from quant_research_signal_runtime.dividend_capital_quality_features import CapitalStatements
from quant_research_signals.dividend_capital_quality import CapitalFeatures, capital_quality_weights
from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS


def _row(code, capital, *, sector="银行", f=.05, record=0., price=10.):
    return dict(code=code, price=price, stable_yield=f, yield_ttm=f, adv20=5_000_000,
                sector=sector, record_income_score=record, capital=capital)


def test_positive_eps_and_book_reweight_the_same_bank_budget_and_apply_h04_only_where_frozen():
    a, b, c, d = NAMED_BANKS[:4]
    rows = [
        _row(a, CapitalFeatures(bank=True, profit=1., eps=4., book_per_share=.9, prior_book_per_share=1.)),
        _row(b, CapitalFeatures(bank=True, profit=1., eps=3., book_per_share=1.2, prior_book_per_share=1.)),
        _row(c, CapitalFeatures(bank=True, profit=1., eps=1.5, book_per_share=1., prior_book_per_share=1.)),
        _row(d, CapitalFeatures(bank=True, profit=1., eps=None, book_per_share=1.5, prior_book_per_share=1.)),
    ]
    t, _ = capital_quality_weights("20201231", rows, .04)
    assert t["DSK01"] == {a: 2/9, b: 2/9, c: 2/9, BASE: 1/3}
    assert t["DSK02"] == {b: 1/9, c: 1/9, d: 1/9, BASE: 2/3}
    assert t["control_DSK02"] == {a: 1/12, b: 1/12, c: 1/12, d: 1/12, BASE: 2/3}
    assert list(t["control_DSK01"].items()) == [(a, 1/6), (b, 1/6), (c, 1/6), (d, 1/6), (BASE, 1/3)]
    sparse, _ = capital_quality_weights("20201231", rows[:2], .04)
    assert sparse["DSK01"] == sparse["control_DSK01"]
    assert sparse["DSK02"] == sparse["control_DSK02"]
    assert capital_quality_weights("20201231", reversed(rows), .04)[0] == t


def test_bank_buffer_requires_only_its_fields_and_then_income_wins_the_upper_half():
    a, b, c = NAMED_BANKS[:3]
    d, e, f, g = (f"00000{i}.SZ" for i in range(1, 5))
    eligible = ((a, .10, .02), (b, .09, .04), (c, .08, .07), (d, .07, .08),
                (e, .06, .06), (f, .11, .03), (g, .12, .025))
    rows = [_row(code, CapitalFeatures(bank=True, profit=10., equity_ratio=ratio+.01,
                                       prior_equity_ratio=ratio), f=paid)
            for code, ratio, paid in eligible]
    t, _ = capital_quality_weights("20200131", rows, None)
    assert t["DSK03"] == dict.fromkeys((b, f, g), 1/3)
    assert t["control_DSK03"] == dict.fromkeys((c, d, e), 1/3)
    assert t["DSK01"] == t["DSK05"] == t["control_DSK01"]


def test_cash_eligibility_is_shared_by_both_industry_slot_arms():
    a, b = NAMED_BANKS[:2]
    c, d, e, f, g = (f"00000{i}.SZ" for i in range(1, 6))
    good = CapitalFeatures(ordinary=True, profit=100., operating_cash=100., eps=1.)
    rows = [_row(a, CapitalFeatures(bank=True), f=.04), _row(b, CapitalFeatures(bank=True), f=.06),
            _row(c, good, sector="煤炭", f=.055),
            _row(d, replace(good, eps=2.), sector="煤炭", f=.051),
            _row(e, good, sector="公用事业", f=.05),
            _row(f, replace(good, operating_cash=99.99, eps=8.), sector="交通运输", f=.07),
            _row(g, replace(good, eps=8.), sector="通信", f=.049)]
    t, _ = capital_quality_weights("20200131", rows, 0.)
    assert t["DSK04"] == {a: 1/9, b: 1/9, d: 1/6, e: 1/6, BASE: 4/9}
    assert t["control_DSK04"] == {a: 1/9, b: 1/9, c: 1/6, e: 1/6, BASE: 4/9}
    empty, _ = capital_quality_weights("20200131", rows[2:], .06)
    assert empty["DSK04"] == empty["control_DSK04"] == {BASE: 1.}


def test_durable_earnings_refreshes_in_january_and_preserves_eligible_members_between_dates():
    a, b, c, d = NAMED_BANKS[:4]
    base = CapitalFeatures(bank=True, profit=100., prior_profit=100.)

    def row(code, eps, prior_eps, **kwargs):
        return _row(code, replace(base, eps=eps, prior_eps=prior_eps, **kwargs))

    start = [row(a, 4., 4.), row(b, 3., 3.), row(c, 5., 1.), row(d, 2., 2.)]
    _, october = capital_quality_weights("20200930", start, None)
    assert october.selected == (a, b) and october.control == (c, a)

    kept = [row(a, None, None), row(b, 1., 1.), row(c, 8., 8.), row(d, 6., 6.)]
    _, october = capital_quality_weights("20201030", kept, None, october)
    assert october.selected == (a, b) and october.control == (c, a)
    kept[1] = row(b, 1., 1., prior_profit=None)
    _, november = capital_quality_weights("20201130", kept, None, october)
    assert november.selected == (c, d) and november.control == (c, a)
    _, december = capital_quality_weights("20201231", start, None, november)
    assert december.selected == (a, b) and december.control == (c, a)
    _, january = capital_quality_weights("20210129", [row(a, 4., 4.), row(b, 3., 3.),
                                                      row(c, 5., 5.), row(d, 6., 6.)], None, december)
    assert january.selected == january.control == (d, c)

    _, failed = capital_quality_weights("20200930", [start[0]], None)
    assert failed.selected == failed.control == ()
    targets, still_waiting = capital_quality_weights("20201030", start, None, failed)
    assert still_waiting.selected == still_waiting.control == ()
    assert targets["DSK05"] == targets["control_DSK01"]


def test_point_in_time_source_recognizes_each_field_and_restates_year_end_shares(tmp_path):
    bank = NAMED_BANKS[0]
    industry = "000001.SZ"

    def key(code, period="20201231", ann="20210301", final="20210305"):
        return dict(ts_code=code, end_date=period, ann_date=ann, f_ann_date=final)

    def finances(code, profit, comp, **dates):
        return dict(**key(code, **dates), n_income_attr_p=profit, comp_type=comp)

    def balance(code, equity, assets, shares, **dates):
        return dict(**key(code, **dates), total_hldr_eqy_exc_min_int=equity, total_assets=assets, total_share=shares)

    before = dict(period="20191231", ann="20200301", final="20200305")
    revision = dict(ann="20210401", final="20210401")
    pd.DataFrame([finances(bank, 40., "2", **before), finances(bank, 80., "2"), finances(industry, 60., "1"),
                  finances(bank, 40., "1", period="20181231", ann="20190301", final="20190305")]).to_parquet(tmp_path / "income.parquet")
    pd.DataFrame([balance(bank, 90., 1000., 20., **before), balance(bank, 200., 1500., 40.),
                  balance(industry, None, None, 10.), balance(bank, 250., 1500., 40., **revision),
                  balance(bank, 300., 1500., 40., **revision)]).to_parquet(tmp_path / "balance.parquet")
    pd.DataFrame([dict(**key(industry, final="20210308"), n_cashflow_act=60.)]).to_parquet(tmp_path / "cashflow.parquet")

    class Basis:
        def restate(self, period, day, amount):
            if day == "20210403":
                return None
            return amount / 2 if period == "20191231" else amount

    source = CapitalStatements(tmp_path)

    def read(day, code=bank, sector="银行", period="20201231"):
        source.advance(day)
        return source.features(code, sector, day, period, "20191001", Basis())

    assert read("20210305") == CapitalFeatures()
    ready = read("20210306")
    assert (ready.eps, ready.prior_eps, ready.book_per_share, ready.prior_book_per_share) == (2., 1., 5., 2.25)
    assert ready.prior_equity_ratio == .09
    assert read("20210308", industry, "煤炭").operating_cash is None
    nonbank = read("20210309", industry, "煤炭")
    assert nonbank.ordinary and nonbank.eps == 6. and nonbank.operating_cash == 60.
    assert read("20210309", industry, "非银金融") == CapitalFeatures()
    assert read("20210401").book_per_share == 5.
    conflict = read("20210402")
    assert conflict.book_per_share is None and conflict.equity_ratio is None
    assert conflict.eps == 2. and conflict.prior_profit == 40.
    no_unit = read("20210403")
    assert no_unit.eps is None and no_unit.prior_eps is None and no_unit.prior_equity_ratio == .09
    changed_type = read("20210403", period="20191231")
    assert changed_type.bank and changed_type.profit == 40. and changed_type.prior_profit is None
    assert read("20210403", period="20181231") == CapitalFeatures()
