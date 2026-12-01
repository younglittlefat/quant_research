from fractions import Fraction

import pandas as pd
import pytest

from quant_research_signal_runtime.dividend_index_income_features import BenchmarkTimeline, issuer_cash_actions, recently_paid
from quant_research_signal_runtime.dividend_paid_history import _economic_history
from quant_research_signals.dividend_index_income import INDEX_FAMILIES, IndexFund, index_income_weights, index_representatives
from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS


BANK = NAMED_BANKS[0]
CORE = {BANK: Fraction(1)}
R = {BANK: Fraction(1, 6), BASE: Fraction(5, 6)}


def _fund(code, industry=0, adv=5_000_000, listed="20180102"):
    return IndexFund(code, INDEX_FAMILIES[industry], adv, listed)


def _go(funds, daily):
    return index_income_weights(R, CORE, funds, daily)


def test_historical_benchmark_only_switches_after_disclosure_and_when_effective():
    def proof(index, publication, effective):
        return dict(ts_code="AAA", index_code=index, publication=publication, effective_date=effective,
                    source_ref="manager_notice", source_sha256="a" * 64)

    records = [proof(INDEX_FAMILIES[0], "20191231", "20190101"),
               proof(INDEX_FAMILIES[1], "20210329", "20210430"),
               proof(INDEX_FAMILIES[2], "20210610", "20210620"), proof(INDEX_FAMILIES[3], "20210610", "20210620")]
    timeline = BenchmarkTimeline(dict(schema="dividend_index_benchmark_evidence_v1", mappings=records))
    assert timeline.index_on("AAA", "20191231") is None
    assert timeline.index_on("AAA", "20210429") == INDEX_FAMILIES[0]
    assert timeline.index_on("AAA", "20210430") == INDEX_FAMILIES[1]
    assert timeline.index_on("AAA", "20210620") is None
    assert timeline.index_on("unknown", "20210620") is None


def test_confirmed_cash_requires_issuer_and_recent_paid_dates_with_correct_boundary():
    def cash(code, publication, record, ex, pay, *, ref="issuer", conflict=False, amount=.2):
        return dict(ts_code=code, publication=publication, record_date=record, ex_date=ex, pay_date=pay,
                    source_ref=ref, cash_per_share=amount, conflict=conflict)

    valid = ("20201125", "20201201", "20201202", "20201231")
    rows = [cash("eligible", *valid), cash("unconfirmed", *valid, ref=None), cash("unclear", *valid, conflict=True),
            cash("no_cash", *valid, amount=0.), cash("today", "20201231", *valid[1:]),
            cash("too_old", "20191125", "20191226", "20191227", "20191231"),
            cash("not_paid", *valid[:3], "20210104"), cash("unknown_pay", *valid[:3], None)]
    known = issuer_cash_actions(pd.DataFrame(rows))
    assert recently_paid(known, "20201231") == {"eligible"}


def test_cash_with_share_split_is_counted_once_in_old_record_share_units():
    past, day = "20201201", "20201202"
    close = pd.Series([10., 4.7], index=[past, day])
    reference = pd.Series([float("nan"), 4.5], index=[past, day])
    action = dict(publication="20201125", record_date=past, ex_date=day, cash_per_share=1., share_ratio=1., conflict=False)
    returns, terms, unknown = _economic_history(close, reference, pd.DataFrame([action]), day, False)
    assert returns.at[day] == pytest.approx((4.7 * 2 + 1.) / 10 - 1.)
    assert terms[day] == (1., 1.) and day not in unknown
    bad, _, unknown = _economic_history(close, reference, pd.DataFrame([dict(action, conflict=True)]), day, False)
    assert day in unknown and pd.isna(bad.at[day])


def test_family_prefers_liquidity_then_oldest_listing_and_does_not_backfill_missing_history():
    top, tied, younger, lower = (_fund("aaa", adv=20_000_000), _fund("bbb", adv=20_000_000),
                                  _fund("ccc", adv=20_000_000, listed="20200101"), _fund("ddd"))
    assert index_representatives((tied, lower, younger, top)) == (top,)
    weights = _go((top,), {BANK: [0.] * 126, top.code: [None] * 126, lower.code: [.01] * 126})
    assert weights["DSO01"] == weights["DSO05"] == {BANK: 1.}
    with pytest.raises(ValueError, match="family representatives"):
        _go((top, tied), {})


def test_marginal_downside_and_leaders_use_the_same_100_pair_cutoff():
    a, b = _fund("aaa"), _fund("bbb", industry=1)
    daily = {BANK: [-.01, .015] * 63, a.code: [.005] * 126, b.code: [-.04, .12] * 63}
    targets = _go((a, b), daily)
    assert targets["DSO01"] == {a.code: 1/6, b.code: 1/6, BANK: 2/3}
    assert targets["DSO02"] == {a.code: .25, BANK: .75}
    assert targets["control_DSO02"] == {b.code: .25, BANK: .75}
    daily[BANK][:26] = [None] * 26
    assert _go((a, b), daily)["DSO01"] == targets["DSO01"]
    daily[BANK][26] = None
    incomplete = _go((a, b), daily)
    assert incomplete["DSO01"] == incomplete["DSO02"] == incomplete["control_DSO02"] == {BANK: 1.}


def test_size_group_compares_median_then_matches_w63_and_breadth_needs_strict_majority():
    a, b, c = _fund("aaa"), _fund("bbb", industry=1, adv=10_000_000), _fund("ccc", industry=3)
    daily = {BANK: [0.] * 126, a.code: [.008] * 126, b.code: [.004] * 126, c.code: [.001] * 126}
    targets = _go((a, b, c), daily)
    assert targets["DSO03"] == {a.code: .5, BANK: .5}
    assert targets["control_DSO03"] == {b.code: .5, BANK: .5}
    daily[c.code] = [None] * 126
    assert _go((a, b, c), daily)["DSO03"] == {BANK: 1.}
    daily[BANK] = daily[b.code] = daily[c.code] = [-.002] * 126
    breadth = _go((a, b, c), daily)
    assert breadth["DSO04"] == {a.code: 1/12, BANK: 5/12}
    assert breadth["control_DSO04"] == breadth["DSO01"] == {a.code: 1/6, BANK: 5/6}
    assert _go((a, b), daily)["DSO04"] == breadth["control_DSO04"]


def test_breakouts_keep_both_wealth_checks_and_remove_only_the_peak_filter_from_control():
    a, b, c = _fund("aaa"), _fund("bbb", industry=1), _fund("ccc", industry=2)
    daily = {a.code: [.025] * 125 + [-.06], b.code: [.005, -.001] * 63, c.code: [.025] * 126}
    t = _go((a, b, c), daily)
    assert t["DSO05"] == {b.code: 1/3, BANK: 2/3}
    assert t["control_DSO05"] == {a.code: 1/3, BANK: 2/3}
