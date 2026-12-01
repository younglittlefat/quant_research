import json

import pandas as pd
import pytest

from quant_research_signal_runtime.dividend_features import adjudicate_leader_distributions
from quant_research_signal_runtime.dividend_leader_source import SOURCE_FIELDS, append_ledger, quote_comparison
from quant_research_signal_runtime.dividend_leader_source_revision import RULE


def test_new_entitlements_append_without_reordering_parent_rows():
    first = {"ts_code": "601328.SH", "event_id": "event_2"}
    second = {"ts_code": "601939.SH", "event_id": "event_1"}
    added = {"ts_code": "600900.SH", "event_id": "event_3"}
    assert append_ledger([first, second], [added], {added["ts_code"]}) == [first, second, added]
    with pytest.raises(ValueError, match="overlap"):
        append_ledger([first, second], [second], {added["ts_code"]})


def test_compare_two_quote_sources_preserves_disputed_values_and_frozen_selections(tmp_path):
    code, dates = "600900.SH", ["20260102", "20260105", "20260106"]
    raw = {field: [10., 11.] for field in SOURCE_FIELDS}
    mysql = pd.DataFrame(dict(ts_code=code, trade_date=dates[:2], **raw))
    supplier = mysql.copy()
    supplier.loc[0, "close"] = 9.
    supplier.loc[0, "up_limit"] = float("nan")
    supplier["trade_date"] = [dates[0], dates[2]]
    for directory, frame in (("quotes", mysql), ("quotes_verified", supplier)):
        path = tmp_path / directory / (code + ".parquet")
        path.parent.mkdir()
        frame.to_parquet(path)
    selected = [dict(formation_date=dates[0], close=10.), dict(formation_date=dates[1], close=11.)]
    result = quote_comparison(tmp_path, code, pd.Index(dates), selected)
    assert result["mysql_only"] == [dates[1]] and result["supplier_only"] == [dates[2]]
    assert result["supplier_no_limit_dates"] == [dates[0]]
    assert result["value_differences"]["close"] == [dict(trade_date=dates[0], mysql=10., supplier=9.)]
    assert result["formation_close_differences"] == [dict(formation_date=dates[0], frozen_close=10., supplier_close=9.),
                                                  dict(formation_date=dates[1], frozen_close=11., supplier_close=None)]


def _issuer_aliases():
    rule = json.loads(RULE.read_bytes())
    rows = [dict(**alias, ts_code=event["ts_code"], ex_date=event["ex_date"], record_date=event["record_date"],
                 pay_date=event["pay_date"], imp_ann_date=event["publication"], base_share=5_000_000.,
                 stk_div=0., stk_bo_rate=0., stk_co_rate=0.)
            for event in rule["events"] for alias in event["vendor_rows"]]
    return rule, pd.DataFrame(rows)


def test_issuer_aliases_settle_once_at_actual_cash_and_keep_other_rows():
    rule, aliases = _issuer_aliases()
    unrelated = aliases.iloc[:1].assign(ts_code="600000.SH")
    adjudicated = adjudicate_leader_distributions(pd.concat([aliases, unrelated]), rule)
    pd.testing.assert_frame_equal(adjudicated.iloc[:1], unrelated)
    records = adjudicated.iloc[1:].set_index("ts_code")
    assert records.cash_div_tax.to_dict() == {"002352.SZ": 1.4, "600938.SH": 1.00699, "601985.SH": .02}
    assert records.loc["002352.SZ", "imp_ann_date"] == "20241031"
    assert records.loc["600938.SH", "base_share"] == 299_000


def test_issuer_overlay_rejects_a_new_unreviewed_vendor_value():
    rule, aliases = _issuer_aliases()
    aliases.loc[0, "cash_div_tax"] = 1.8
    with pytest.raises(ValueError, match="differs from the retained rows"):
        adjudicate_leader_distributions(aliases, rule)
