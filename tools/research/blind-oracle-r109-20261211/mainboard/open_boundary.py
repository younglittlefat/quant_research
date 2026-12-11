"""Read quote eligibility after freezing targets, without generating an order or account."""
import json
from pathlib import Path

import numpy as np

from audit_source import OUTPUT, REPORT, archive, now, save
from form_targets import checked
from ops.blind_oracle.stock_orders import market_panel
from quant_research_blind_oracle.adapters.trend_mainboard import STOCK


def main():
    lock = json.loads((REPORT / "target-ref.json").read_bytes())
    def restored(key):
        return json.loads(checked(OUTPUT / (key + ".json"), lock["refs"][key]["sha256"]).read_bytes())
    target, events = restored("v1-targets"), restored("v1-events")
    dates = target["calendar"][:248]
    rows = [e for e in events if e["day"] in set(dates[:-5])]
    codes = sorted({e["event"] for e in rows})
    source = json.loads((OUTPUT/"r106a-market.json").read_bytes())
    _, matrix, _, _, _, _ = market_panel(dates, codes, source, None, OUTPUT / STOCK)
    examples = {}
    for e in rows:
        i, j = dates.index(e["day"]), codes.index(e["event"])
        steps = []
        for k in range(i+1, i+6):
            f, q = matrix[k-1, j], matrix[k, j]
            if e["event"] not in target["grids"][e["definition"]][dates[k-1]]:
                break
            reason = "可报买且开盘行情允许"
            if f["limit_status"] == 0 or (f["limit_status"] == 1 and not f["close"] < f["up_limit"]):
                reason = "前收盘禁增仓"
            elif q["halt_status"]:
                reason = "开盘停牌或暂停状态未证实"
            elif not q["open"] > 0 or not q["adv20"] > 0 or q["limit_status"] == 0:
                reason = "缺报价、合法限价或事前流动性"
            elif q["limit_status"] == 1 and q["open"] >= q["up_limit"]:
                reason = "开盘封板"
            steps.append(dict(session=dates[k], reason=reason, **{a:float(q[a]) if np.isfinite(q[a]) else None
                for a in ["open", "up_limit", "adv20"]}, halt_status=int(q["halt_status"]), limit_status=int(q["limit_status"])))
            if reason == "可报买且开盘行情允许":
                key = "next_open" if len(steps) == 1 else "deferred_after_" + steps[0]["reason"]
                examples.setdefault(key, dict(event=e, opens=steps))
                break
    assert "next_open" in examples and "deferred_after_开盘封板" in examples
    record = dict(at=now(), frozen_targets=lock["refs"]["v1-targets"], days=dates[::len(dates)-1],
                  examples=examples, actual_fill_verified=False, script=archive(Path(__file__)))
    path = OUTPUT / "opening-examples.json"
    save(path, record)
    save(REPORT/"opening-ref.json", archive(path))
    print(examples.keys())


if __name__ == "__main__":
    main()
