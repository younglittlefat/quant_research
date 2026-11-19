import unittest
from datetime import datetime
from unittest.mock import patch
from pathlib import Path
import tempfile
import pandas as pd

from quant_research_signal_runtime import trend_shadow as shadow


class TestTrendShadow(unittest.TestCase):
    def test_seed_switch_sizing_exits_external_holding_and_keeps_cash(self):
        seed = {"cash":8038.2, "holdings":{"old":{"shares":2200}}}
        px = {"old":.674, "new":2.032, "tiny":4.0}
        row = shadow.switch_preview({"x":{"new":.085027, "tiny":.045}}, seed, px)["x"]
        self.assertEqual([(o["symbol"],o["action"],o["shares"]) for o in row["orders"]],
                         [("new","buy",300),("old","sell",2200)])
        self.assertAlmostEqual(row["close_nav"], 9521)
        self.assertEqual(row["estimate"]["commission"], 10)
        self.assertGreater(row["estimate"]["cash_after"], 0)

    def test_quote_rejects_stale_thin_expensive_or_unfunded_orders(self):
        stamp = datetime.fromisoformat("2026-11-20T09:30:04+08:00")
        tick = dict(DATE="20261120",TIME="09:30:02", OPEN=10.,PRE_CLOSE=10.,
                    A1_P=10.001,A1_V=2,B1_P=9.999,B1_V=2)
        order = [{"symbol":"ETF","action":"buy","shares":200}]
        def test(quote, cash=3000):
            return shadow.assess_book(order, {"ETF":quote},"2026-11-20",stamp,cash)[0]["passed"]
        self.assertTrue(test(tick))
        for changes in (dict(DATE="20261119"), dict(TIME="09:29:59"), dict(TIME="09:30:05"),
                        dict(A1_V=1),dict(A1_P=10.01),dict(B1_P=11.),dict(PRE_CLOSE=8.)):
            self.assertFalse(test({**tick, **changes}))
        self.assertFalse(test(tick, cash=2000))

    def test_empty_or_preview_only_receipt_does_not_satisfy_real_rebalance(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cfg = {"pairs":[dict(formation="2026-11-19",execution="2026-11-20",due=False)]}
            shadow.save(root/"2026-11-19-signal.json", {"sample":1})
            receipt = dict(base={"run_id":"example"},signal_sha256=shadow.file_hash(root/"2026-11-19-signal.json"),
                           passed={"LOW":True,"TREND58":True}, orders={"LOW":[],"TREND58":[],
                           "switch_preview_LOW":[{"shares":100}]})
            shadow.save(root/"2026-11-20-open.json", receipt)
            for result in shadow.progress(root, cfg)["policies"].values():
                self.assertEqual(result["paired"], 1)
                self.assertFalse(result["operational_pass"])

    def test_claiming_another_days_open_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch.object(shadow, "now",return_value=datetime.fromisoformat("2026-11-20T15:30:00+08:00")):
                with self.assertRaisesRegex(ValueError, "missed"):
                    shadow.opening(root, {}, "2026-11-20", {})

    def test_opening_binds_prior_signal_and_observes_cost_failure_once(self):
        signal = {"execution":"2026-12-10","captured_at":"2026-12-09T22:55:18+08:00",
                  "orders":{"LOW":[{"symbol":"ETF","action":"buy","shares":100}],"TREND58":[]},
                  "closing_prices":{"ETF":10.}}
        pair = {"formation":"2026-12-09","execution":"2026-12-10","due":True}
        tick = pd.DataFrame([dict(TS_CODE="ETF",DATE="20261210",TIME="09:30:02",OPEN=10.,PRE_CLOSE=10.,
                                  A1_P=10.012,A1_V=3,B1_P=9.999,B1_V=3)])
        stamp = datetime.fromisoformat("2026-12-10T09:30:04+08:00")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            shadow.save(root/"2026-12-09-signal.json", signal)
            with patch.object(shadow, "now", return_value=stamp), patch.object(
                    shadow,"pair_base",return_value={"orders":[]}), patch(
                        "tushare.realtime_quote",return_value=tick) as capture:
                for _ in range(2):
                    shadow.opening(root, {"seed":{"cash":1500.}}, pair["execution"], pair)
                capture.assert_called_once()
            receipt = shadow.read(root/"2026-12-10-open.json")
            self.assertFalse(receipt["passed"]["LOW"])
            self.assertTrue(receipt["passed"]["TREND58"])
            self.assertEqual(receipt["signal_sha256"], shadow.file_hash(root/"2026-12-09-signal.json"))
            self.assertFalse(receipt["observed_fills"])

