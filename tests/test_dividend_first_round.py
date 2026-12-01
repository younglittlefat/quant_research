from quant_research.core.experiment import EvidenceError
from quant_research_backtest_service.dividend_first_round import bounds, liquidation_gap, matrix
from quant_research_backtest_service.protocol import account_matrix


def test_first_dividend_round_preserves_ranked_roles_and_annual_resets():
    rows = matrix()
    assert len(account_matrix(rows, bare=True)) == 384
    assert {row["role"] for row in rows} >= {"DIV01", "DIV02", "DIV03", "DIV04", "DIV05", "stable_ex_bank"}
    assert bounds("2020") == ("2020-01-01", "2020-12-31")
    assert bounds("2026") == ("2026-01-01", "2026-11-30")


def test_only_the_observed_liquidation_can_be_signed_as_an_unavailable_comparison():
    event = EvidenceError("valuation", "unexplained held quote gap", day="2026-02-13 00:00:00", instrument="560890.SH")
    assert sum(liquidation_gap(row, event) for row in matrix()) == 8
    wrong_date = EvidenceError(event.layer, event.reason, day="2026-02-16 00:00:00", instrument="560890.SH")
    assert not any(liquidation_gap(row, wrong_date) for row in matrix())
