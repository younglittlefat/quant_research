"""Read back the central closeout and publish the final R95 report projection."""
import json
from pathlib import Path
from shutil import copyfile

from ops.backtest_service.publish_trend_round import _archive_files

from .stage12c import REPORT, ROOT, TASK, read, stock


def finish():
    ledger = stock.MySQLResearchLedger("trend_following", workspace=Path.cwd())
    task = stock.session.load_session(ledger, materialize_accounts=False)[0]
    assert task["run_id"] == TASK and task["status"] == "completed"
    original = stock.verify_ref(task["closeout_ref"], ledger.workspace)
    receipt = read(original)
    published, revision = ledger.store.get("operational_review", f"trend_following/{TASK}")
    assert published["content_id"] == receipt["content_id"] and revision == receipt["publication_revision"]
    result = read(stock.verify_ref(receipt["result_ref"], ledger.workspace))
    progress = result["delivery_progress"]
    assert (progress["N"],progress["M"],progress["R"],progress["ready"]) == (5,5,5,True)
    reviews = [r for r in result["deliveries"] if r.get("economic_review_ref")]
    assert len({r["comparison_id"] for r in reviews}) == len(reviews) == 45
    for row in reviews:
        stock.verify_ref(row["economic_review_ref"],ledger.workspace)
    copyfile(original, REPORT/"closeout.json")
    summary = read(ROOT/"stage12d-summary.json")
    prior = read(ROOT/"u7-fee-check/stage12c-summary.json")
    diagnostic = prior["diagnostic"]
    summary["statutory_fee_boundary"] = dict(cohort=diagnostic["cohort"],role=diagnostic["role"],
        sessions=diagnostic["sessions"],formation_equal=diagnostic["formation_equal"],
        orders=diagnostic["normal_orders"],original_dates=diagnostic["dates"],shifted_dates=diagnostic["shifted_dates"],
        cash_nav_difference_cny=prior["cash_nav_difference"],diagnostic_ref=summary["boundary"]["historical_boundary"])
    summary.update(central={k:progress[k] for k in ("N","M","R","ready")},round_scope=result["round_scope"],
                   economic_reviews=len(reviews),final_timing=receipt["final_timing"],task_status=receipt["task_status"],
                   closeout_ref=task["closeout_ref"],period_publication_link=task["formed_service_delivery"]["period_link_ref"],
                   pre_funding_diagnostic=stock.session.reference(ROOT/"u7-fee-check/stage12c-summary.json"))
    (REPORT/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf8")
    paths=[REPORT/name for name in ("README.md","summary.json","scorecard.json","diagnostics.json","closeout.json","gate2-handoff.md")]
    paths.extend(Path(v["path"]) for v in summary["formation_evidence"].values())
    paths.extend([ROOT/"stage12d-summary.json",ROOT/"u7-fee-check/stage12d-scope.json"])
    _archive_files(ledger.store,paths)
    for path in paths:
        original_ref=stock.file_reference(path)
        assert stock.file_reference(ledger.store.resolve(original_ref["sha256"]))==original_ref
    print(json.dumps(dict(central=summary["central"],reviews=len(reviews),continuous=summary["cohorts"]["continuous_2020"]["run_id"])))


if __name__ == "__main__":
    finish()

