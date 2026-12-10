"""Seal a campaign and export its verified finalist accounts for the operator."""
import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from ops.backtest_service.service_client import ServiceClient
from ops.blind_oracle.cli import make_oracle
from quant_research_blind_oracle.evaluator import verified_table
from quant_research_blind_oracle.schema import require


def equity_metrics(account):
    equity = verified_table(account, "daily_equity", ["trade_date", "daily_return"])
    dates = equity.trade_date
    returns = equity.daily_return.to_numpy(dtype=float)
    require(len(returns) and dates.is_unique and dates.is_monotonic_increasing and
            np.isfinite(returns).all() and (returns >= -1).all(), "INVALID_RETURN")
    nav = np.r_[1., np.cumprod(1. + returns)]
    return dict(role=account["role"], scenario=account["scenario"], cohort=account["cohort"],
                start=str(dates.iloc[0])[:10], end=str(dates.iloc[-1])[:10], sessions=len(returns),
                net_return=nav[-1]-1., cagr_252=nav[-1]**(252/len(returns))-1.,
                max_drawdown=(nav / np.maximum.accumulate(nav) - 1.).min())


def closeout(oracle, cid, out, *, client_factory=ServiceClient):
    phase = oracle.ledger.state(cid)["phase"]
    if phase == "open":
        oracle.seal_finalists(cid)
        phase = "sealed"
    if phase == "sealed":
        oracle.unseal_v3(cid)
    audit = oracle.ledger.audit(cid)
    state = audit["campaign"]
    require(state["phase"] == "unsealed" and "holm" in state, "INCOMPLETE_V3_BATCH")
    trials = audit["trials"]
    finalists = state["finalists"]
    summary = dict(campaign_id=cid, phase=state["phase"], counts=state["counts"],
                   C5=state["config"]["c5_baseline"]+sum(state["counts"].values()),
                   finalist_rank_by=state["config"].get("finalist_rank_by", "excess_sharpe"), trials=[])
    lines = [f"# {cid} finalist accounts", "", "CAGR uses 252 trading sessions per year.", "",
             "| Finalist | Vault | Status | Role | Scenario | Net return | CAGR | Max drawdown |",
             "|---|---|---|---|---|---:|---:|---:|"]
    with client_factory() as client:
        for tid in finalists:
            family = [t for t in trials if t["id"] == tid or t.get("finalist") == tid]
            for trial in sorted(family, key=lambda t: (t["vault"], t.get("view", ""))):
                vault = trial["vault"]
                view = trial.get("view", "")
                frozen, = [v for v in state["config"]["vaults"] if (v["name"], v["view"]) == (vault, view)]
                row = dict(finalist=tid, trial_id=trial["id"], vault=vault, view=view, status=trial["status"],
                           exposure_status=frozen["exposure_status"], p_holm=state["holm"].get(trial["id"]))
                summary["trials"].append(row)
                prefix = f'| {tid} | {vault} | {row["status"]}'
                if trial["status"] == "failed":
                    row["error"] = trial["error"]
                    lines.append(prefix + " | — | — | — | — | — |")
                    continue
                require(trial["status"] == "done", "INCOMPLETE_V3_BATCH")
                run, archive = trial["receipt"].split("/")
                job = client.status(run)
                receipt = client.verify(run, job["trial_id"], job["definition_sha256"], tables=True)
                require(receipt["run_id"] == run and receipt["artifact"]["sha256"] == archive and
                        receipt["scope"] == "engineering" and receipt["formation_authenticated"] is True and
                        receipt["verified_accounts"] == len(receipt["accounts"]), "VERIFIED_RECEIPT_REQUIRED")
                row.update(run_id=run, artifact=receipt["artifact"], scope=receipt["scope"],
                           definition_sha256=job["definition_sha256"], build_sha256=receipt["build_sha256"],
                           accounts=[equity_metrics(a) for a in receipt["accounts"]])
                for a in row["accounts"]:
                    lines.append(prefix + " | {role} | {scenario} | {net_return:.2%} | {cagr_252:.2%} | "
                                 "{max_drawdown:.2%} |".format(**a))
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        for name, contents in (("audit-export.json", json.dumps(audit, indent=2, allow_nan=False)),
                               ("summary.json", json.dumps(summary, indent=2, allow_nan=False)),
                               ("README.md", "\n".join(lines))):
            path = Path(tmp) / name
            path.write_text(contents + "\n", encoding="utf-8")
            os.replace(path, out / name)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    closeout(make_oracle(), args.campaign, args.out)


if __name__ == "__main__":
    main()
