import json
from pathlib import Path

import pandas as pd
import pytest

from quant_research_signal_runtime.dividend_features import adjudicate_total_distribution, issuer_revision, paid_panel
from quant_research_signal_runtime.dividend_paid_history import _economic_history, _effective_terms
from quant_research_signal_runtime.dividend_research import action_tables
from quant_research_signal_runtime.dividend_source_revision import parent_order


RULE = json.loads((Path(__file__).resolve().parents[1] /
    "src/quant_research/data/dividend_income_20220714_revision.json").read_bytes())
CODE = "600188.SH"


def provider_rows():
    common = RULE["common_provider_fields"]
    rows = [common | RULE[key] for key in ("retain_total_row", "exclude_included_component")]
    untouched = dict(common, ann_date="20230701", imp_ann_date="20230710", record_date="20230714",
                     ex_date="20230717", pay_date="20230717", base_share=496136.048)
    rows += [dict(untouched, end_date="20221231", cash_div_tax=3.07, stk_div=.5,
                  stk_bo_rate=.5, div_listdate="20230717"),
             dict(untouched, end_date="20230325", ann_date="20230325", cash_div_tax=1.23)]
    return pd.DataFrame(rows)


def test_issuer_total_preserves_original_provider_bytes_and_other_year():
    raw = provider_rows()
    before = raw.copy()
    corrected = adjudicate_total_distribution(raw, RULE)
    pd.testing.assert_frame_equal(raw, before, check_exact=True)
    pd.testing.assert_frame_equal(corrected, before.drop(index=1), check_exact=True)


def test_unrelated_same_day_actions_and_issues_keep_original_sequence():
    original = [dict(event_id=key, issuer="other", cash=value) for key, value in (("z", 1.), ("a", 2.))]
    retained = dict(event_id="total", issuer=CODE, cash=2., source="vendor")
    removed = dict(event_id="special", issuer=CODE, cash=.4)
    before = [original[0], retained, removed, original[1]]
    revised = retained | {"source": "official"}
    assert parent_order([original[1], revised, original[0]], before) == [original[0], revised, original[1]]
    issues = [dict(event_id="two", error="unknown"), dict(event_id="one", error="conflict")]
    assert parent_order(list(reversed(issues)), issues) == issues
    with pytest.raises(ValueError, match="ambiguous account event"):
        parent_order(issues + [issues[0]], issues)


@pytest.mark.parametrize("change", ["clock", "third", "missing", "cash", "shares", "record"])
def test_ruling_refuses_unknown_provider_identity(change):
    raw = provider_rows()
    if change == "third":
        raw = pd.concat([raw, raw.iloc[[1]]], ignore_index=True)
    elif change == "missing":
        raw = raw.drop(index=1)
    else:
        column, value = dict(clock=("imp_ann_date", "20220707"), cash=("cash_div_tax", .41),
                             shares=("stk_div", .1), record=("record_date", "20220712"))[change]
        raw.loc[1, column] = value
    with pytest.raises(ValueError, match="issuer ruling"):
        adjudicate_total_distribution(raw, RULE)


def test_original_packet_unaffected_and_truncated_marker_is_not_ignored(tmp_path):
    assert issuer_revision(tmp_path) is None
    folder = tmp_path / "issuer_revision"
    folder.mkdir()
    (folder / "revision.json").write_text("{}")
    with pytest.raises(ValueError, match="unknown dividend issuer revision"):
        issuer_revision(tmp_path)
    resource = Path(__file__).resolve().parents[1] / "src/quant_research/data/dividend_income_20220714_revision.json"
    (folder / "revision.json").write_bytes(resource.read_bytes())
    (folder / RULE["issuer_notice"]["file"]).write_bytes(b"altered")
    with pytest.raises(ValueError, match="PDF differs"):
        issuer_revision(tmp_path)


def test_formation_cash_economic_return_and_account_consume_the_same_terms(tmp_path, monkeypatch):
    corrected = adjudicate_total_distribution(provider_rows(), RULE).assign(ledger_version=True, conflict=False)
    events = corrected.assign(publication=corrected.imp_ann_date, cash_per_share=corrected.cash_div_tax,
                              share_ratio=corrected.stk_div, payout_bound=corrected.cash_div_tax * corrected.base_share * 1e4)
    prices = pd.Series([10.], index=pd.Index([CODE], name="ts_code"))
    for day in ("20220708", "20220713"):
        assert _effective_terms(events, day, True) == ({}, set())
        assert paid_panel(events, day, prices)[0].at[CODE, "yield_ttm"] == 0
    assert _effective_terms(events, "20220714", True) == ({"20220714": (2., 0.)}, set())
    panel, bound = paid_panel(events, "20220714", prices)
    assert panel.at[CODE, "yield_ttm"] == .2
    assert bound.at[(CODE, "20211231")] == 9897407280.
    close = pd.Series([35.94, 34.00], index=["20220713", "20220714"])
    ref = pd.Series([35.94, 33.94], index=close.index)
    returns, _, unknown = _economic_history(close, ref, events, "20220714", True)
    assert returns.iat[-1] == pytest.approx((34.+2.)/35.94-1)
    assert not unknown
    # Preserve the original risk-input ambiguity for the two independent 2023 lines.
    assert "20230717" in _effective_terms(events, "20230717", True)[1]
    # Each 1.5 post-bonus shares receives the cash paid on one record-date share.
    assert paid_panel(events, "20230717", prices)[0].at[CODE, "yield_ttm"] == pytest.approx(4.30 / 1.5 / 10.)
    monkeypatch.setattr("quant_research_signal_runtime.dividend_research.issuer_revision", lambda _: RULE)
    actions, issues = action_tables(tmp_path, corrected, pd.DataFrame(columns=["ts_code"]), {CODE},
                                   pd.bdate_range("2022-07-01", "2023-08-01"))
    assert not issues
    a22, = [row for row in actions if row["ex_date"].year == 2022]
    assert a22["cash_per_share"] == 2.
    assert a22["source_ref"].endswith(RULE["issuer_notice"]["sha256"])
    a23 = [row for row in actions if row["ex_date"].year == 2023]
    assert sorted((r["cash_per_share"], r["share_ratio"], r["taxable_bonus_per_share"]) for r in a23) == [
        (1.23, 0., 0.), (3.07, .5, .5)]
