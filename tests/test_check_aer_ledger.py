from hashlib import sha256
import json
from types import SimpleNamespace
from contextlib import nullcontext

import pandas as pd
import pytest

from engineering.check_aer_ledger import Findings, canonical, local_day, reconcile, service_books


def sample():
    sessions = pd.to_datetime(["2020-01-02", "2020-01-03", "2020-01-06", "2020-01-07"])
    start, record, ex, pay = sessions
    code = "510300.SH"
    identity = dict(initial_cash=5000, engine="ActualDailyETF", fire=False, withdrawal=False, delay=1,
                    cost=1, execution_session={"clock": "first_tradable_print"}, decision_dates=[str(start.date())])
    quote_rows = dict(zip(sessions, [(10, 10), (10, 11), (5.25, 5.5), (5.5, 5.5)]))
    quotes = {(day.date(), code): SimpleNamespace(open=prices[0], close=prices[1], volume=1000)
              for day, prices in quote_rows.items()}
    marks = {(day.date(), code): SimpleNamespace(valuation_open=prices[0], valuation_close=prices[1], eligible=True)
             for day, prices in quote_rows.items()}
    dividend = dict(event_id="D", ts_code=code, record_date=str(record.date()), ex_date=str(ex.date()),
                    pay_date=str(pay.date()), cash_per_share=.25, status="confirmed", action_type="cash_dividend")
    split = dict(event_id="S", ts_code=code, record_date=str(record.date()), effective_date=str(ex.date()),
                 ratio=2, status="confirmed")
    navs = [5000, 5194.60, 5294.60, 5294.60]
    equity = []
    for index, values in enumerate(zip(sessions, [5000, 5000, 5194.60, 5294.60],
                                       [5000, 5000, 2994.60, 2994.60], [5000, 2994.60, 2994.60, 3094.60])):
        day, opening, cash_at_open, close_cash = values
        nav = navs[index]
        equity.append(dict(trade_date=day, cost_bps=5, nav_cny=nav, nav=nav/5000,
            daily_return=0 if not index else nav/navs[index-1]-1, turnover=.4 if index == 1 else 0,
            commission_cny=5.40 if index == 1 else 0, cash_cny=close_cash, cash_weight=close_cash/nav,
            position_count=int(index > 0), receivable_cny=100 if index == 2 else 0,
            open_nav_cny=opening, cash_available_at_open_cny=cash_at_open))
    orders = [dict(trade_date=record, signal_date=start, ts_code=code, side="buy", requested_shares=200,
                   filled_shares=200, execution_price=10.0, commission_cny=5.40, cash_after=2994.60)]
    holdings = [dict(trade_date=day, ts_code=code, shares=shares, market_value_cny=2200, weight=2200/nav)
                for day, shares, nav in zip(sessions[1:], [200, 400, 400], navs[1:])]
    action_rows = [(record, "D", "record_close", 400, .25, 100, 2994.60, 0),
                   (ex, "S", "split_pre_open", 200, 0, 0, 2994.60, 0),
                   (ex, "D", "ex_receivable", 400, .25, 100, 2994.60, 100),
                   (pay, "D", "pay_close", 400, .25, 100, 3094.60, 0)]
    actions = [dict(trade_date=day, posting_session=day, event_id=eid, ts_code=code, phase=phase,
                    entitled_shares=count, cash_per_share=rate, entitlement_cny=amount,
                    cash_after=cash, receivable_after=receivable)
               for day, eid, phase, count, rate, amount, cash, receivable in action_rows]
    actions[1].update(shares_before=200, shares_after=400, shares_delta=200, split_ratio="2")
    books = {"daily_equity": pd.DataFrame(equity), "order_ledger": pd.DataFrame(orders),
             "holding_ledger": pd.DataFrame(holdings), "corporate_action_ledger": pd.DataFrame(actions),
             "dividend_entitlements": pd.DataFrame([{**dividend, "entitled_shares": 400,
                                                     "entitlement_cny": 100, "recognized": True, "paid": True}]),
             "frozen_targets": pd.DataFrame({"formation_date": sessions, code: .4}),
             "formation_receipt": pd.DataFrame({"formation_date": sessions, "raw_estimation_date": str(start.date())})}
    return identity, books, (quotes, marks, [dividend], [split], {"D": split})


def audit(identity, books, market):
    findings = Findings()
    reconcile(identity, books, market, findings, "test")
    return findings.summary()


def test_hand_calculated_raw_shares_ex_nav_and_payment():
    result = audit(*sample())
    assert result["difference_total"] == 0
    assert result["activity"]["positive_dividend_payments"] == 1
    assert result["checks"]["split_shares_after"]["checked"] == 1
    assert result["checks"]["intraday_self_financing_bridge_cny"]["checked"] == 4


def test_mutated_paired_cash_and_nav_and_fee_and_timing_fail():
    identity, books, market = sample()
    books["daily_equity"].loc[3, ["nav_cny", "cash_cny"]] += 23
    books["order_ledger"].loc[0, "commission_cny"] -= .4
    books["order_ledger"].loc[0, "signal_date"] = pd.Timestamp("2020-01-03")
    books["formation_receipt"].loc[1, "raw_estimation_date"] = "2020-01-07"
    result = audit(identity, books, market)["checks"]
    for field in ("intraday_self_financing_bridge_cny", "closing_cash_cny", "closing_nav_cny",
                  "order_friction_cny", "order_uses_declared_prior_formation", "formation_uses_nonfuture_basis"):
        assert result[field]["differences"] == 1


def test_mutated_raw_price_and_dividend_basis_fail_separate_checks():
    identity, books, market = sample()
    books["order_ledger"].loc[0, "execution_price"] = 10.1
    books["dividend_entitlements"].loc[0, ["cash_per_share", "entitlement_cny"]] = [.20, 80]
    day = local_day("2020-01-03")
    market[1][day, "510300.SH"].eligible = False
    result = audit(identity, books, market)["checks"]
    for field in ("fill_has_eligible_raw_price", "fill_price_raw_cny_per_share",
                  "dividend_rate_cny_per_raw_share", "dividend_entitlement_cny"):
        assert result[field]["differences"] == 1


def test_service_books_bind_installed_key_and_check_actual_member_bytes(tmp_path, monkeypatch):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from quant_research.adapters import central
    from quant_research_backtest_service.protocol import ATTESTATION_SCHEMA, ServiceError, plan_filename, sign_manifest

    signer = Ed25519PrivateKey.generate()
    release = tmp_path / "release"
    (release / "plans").mkdir(parents=True)
    settings = {"environment": "engineering", "key_id": "public-test", "build_sha256": "b" * 64,
                "public_key_hex": signer.public_key().public_bytes_raw().hex(),
                "store_prefix": "unused", "archive_root": str(tmp_path)}
    (release / "installation.json").write_text(json.dumps(settings), encoding="utf-8")
    account = {"role": "candidate", "scenario": "normal", "cohort": "cash_start_2020"}
    plan = {"trial_id": "trial", "task_id": "task", "definition_sha256": "c" * 64,
            "plan_revision": 1, "accounts": [account]}
    name = plan_filename(plan["trial_id"], plan["definition_sha256"])
    (release / "plans" / name).write_text(json.dumps(plan), encoding="utf-8")
    book = {"identity": {"sealed": True}}
    aid = canonical(book["identity"])
    member = f"accounts/{aid}/manifest.json"
    table = f"accounts/{aid}/daily_equity.parquet"
    archive = {}

    def object_ref(body):
        digest = sha256(body).hexdigest()
        archive[digest] = tmp_path / digest
        archive[digest].write_bytes(body)
        return {"sha256": digest, "bytes": len(body)}

    book_ref = object_ref(json.dumps(book).encode())
    table_ref = object_ref(b"immutable-table")
    bundle = object_ref(json.dumps({"schema": 1, "files": {
        path: {"sha256": ref["sha256"], "byte_size": ref["bytes"]}
        for path, ref in [(member, book_ref), (table, table_ref)]}}).encode())
    proof = {**{key: plan[key] for key in ("trial_id", "task_id", "definition_sha256", "plan_revision")},
             **{key: settings[key] for key in ("environment", "key_id", "build_sha256")},
             "schema": ATTESTATION_SCHEMA, "lane": "adaptive_etf_rotation", "run_id": "a" * 32,
             "plan_sha256": canonical(plan), "audit_version": "audit-1", "attested_at": "2026-11-28T01:00:00Z",
             "accounts": [{**account, "computation_id": aid, "evidence": [
                 {"path": member, **book_ref}, {"path": table, **table_ref}]}],
             "evaluation": {"finished": True}, "artifact_ref": bundle}
    record = tmp_path / "verified.json"

    def collect(envelope):
        record.write_text(json.dumps({"event": "verified", **{key: proof[key] for key in
            ("trial_id", "definition_sha256", "run_id", "plan_sha256")}, "envelope": envelope}), encoding="utf-8")

    store = SimpleNamespace(batch_connections=nullcontext, resolve_many=lambda digests: {key: archive[key] for key in digests})
    monkeypatch.setattr(central, "CentralStore", lambda **_: store)
    row = {"comparison_id": plan["trial_id"], "lane": proof["lane"]}
    collect(sign_manifest(proof, signer))
    with_books = service_books(row, record, release)
    assert next(with_books)["signed_archive"] == bundle
    role, identity, manifest, fetch = next(with_books)
    assert (role, identity, manifest) == ("candidate:normal", aid, book)
    assert fetch("daily_equity.parquet", table_ref) == b"immutable-table"
    archive[table_ref["sha256"]].write_bytes(b"changed material")
    with pytest.raises(ValueError, match="Archived bytes differ"):
        fetch("daily_equity.parquet", table_ref)
    collect(sign_manifest(proof, Ed25519PrivateKey.generate()))
    with pytest.raises(ServiceError, match="invalid_attestation_signature"):
        next(service_books(row, record, release))
