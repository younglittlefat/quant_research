"""Attach the original target clock to R95's period and publish its completed accounts."""
from datetime import datetime
from pathlib import Path

from ops.backtest_service.dynamic_etf_round import store_for
from quant_research.continuity.formed_service_delivery import bind_delivery
from quant_research_backtest_service.jobs import MySQLJobs

from .stage12c import REPORT, ROOT, TASK, read, ref, save, stock


def main():
    ledger=stock.MySQLResearchLedger("trend_following", workspace=Path.cwd())
    task=stock.session.load_session(ledger,materialize_accounts=False)[0]
    assert task["run_id"]==TASK and task["status"]=="active"
    spec=read(ROOT/"protocol-freeze.json")
    studies=ROOT/"studies/studies.json"
    event=ROOT/"central/target-event.json"
    registered={}
    with stock.ServiceClient() as client:
        jobs=MySQLJobs(store_for(client.settings),client.settings["environment"])
        for cohort in spec["periods"]:
            submitted=read(ROOT/"service"/cohort/"submitted.json")
            job=jobs.get(submitted["run_id"])
            assert job["state"]=="succeeded" and datetime.fromisoformat(job["created_at"])>datetime.fromisoformat(read(event)["at"])
            assert job["attestation"]["manifest"]["artifact_ref"]==read(ROOT/"service"/cohort/"verified.json")["artifact"]
            registered[cohort]=dict(run_id=submitted["run_id"],created_at=job["created_at"])
    link=ROOT/"central/period-evidence-link.json"
    save(link,dict(schema="formed_period_evidence_link_v1",task_id=TASK,period_plan_ref=task["period_plan_ref"],
        protocol_ref=ref(ROOT/"protocol-freeze.json"),study_index_ref=ref(studies),target_event_ref=ref(event),
        authorization="User authorized central publication repair after the original collector rejected the binding. All nine funded runs already existed.",
        original_error="formed delivery scope lacks the original central target evidence",service_jobs=registered))
    bind_delivery(ledger,ref(studies),ref(ROOT/"protocol-freeze.json"),ref(event),period_link_ref=ref(link))
    with stock.session.session_scope(ledger):
        stock.measured(ROOT,"central_collect",stock.collect,ROOT,read(studies))
        scores=read(REPORT/"scorecard.json")
        results={c:{} for c in spec["periods"]}
        for row in scores["accounts"]:
            role=row["role"]
            peer,=spec["controls"][role]
            result=results[row["cohort"]]
            result[role,row["scenario"]]=(row["metrics"],)
            result[peer,row["scenario"]]=({"total_return":row["control_return"]},)
        stock.measured(ROOT,"review_and_deliver",stock.review_and_deliver,ROOT,ledger,spec,results,read(ROOT/"diagnostics.json"))


if __name__=="__main__":
    main()

