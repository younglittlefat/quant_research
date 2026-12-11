"""Bind R94's explicitly authorized horizon and resume the nine frozen studies."""
from pathlib import Path
import traceback

from resume_stage11d import DEST, ROOT, REPORT, TASK, frozen_studies, stock
from ops.backtest_service.publish_trend_round import _archive_files
from quant_research.continuity.period_coverage import load_plan, validate_fixed_research_horizon


OUTPUT = ROOT / "revisions/stage11e"
R93 = "research-9fcbd2913b74453da82745be4713e5fb"
BUILD = "3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039"


def bind(ledger, task):
    prior_path = ROOT.parent / R93 / "period-plan.json"
    ref = stock.session.reference
    prior_ref = ref(prior_path)
    prior = stock.read(prior_path)
    assert prior_ref["sha256"] == "15e8883474741791de0caf7653ddef7de1ea9e01bdb94e2a2426626493f5f0aa"
    assert prior["cutoff"] == "2026-12-07" and prior["lane"] == task["lane"]
    owner = OUTPUT / "owner-scope.json"
    stock.immutable(owner, dict(
        task_id=TASK, lane=task["lane"], cutoff=prior["cutoff"], fixed_period_plan_ref=prior_ref,
        authorized_by="Root (continuous trend_following >=30% CAGR Option B spiral mandate on immutable stock-source.zip 2cc6eb64...de1fb3)",
        exposure_note_r94="R94 reuses the exposed 2020-01-01..2026-12-07 calendar and five prior trend families including R93; first Option B full-market SH+SZ A-share round.",
    ))
    _archive_files(ledger.store, [owner, prior_path])
    plan = stock.read(DEST / "period-plan.json")
    plan.update({k: prior[k] for k in ("as_of", "cutoff", "calendar_ref", "regimes", "exposure_note")})
    plan.update(inherited_period_plan_ref=prior_ref, inheritance_authorization_ref=ref(owner),
                inheritance_reason="R94 Option B full-market SH+SZ A-share spiral round pinned to the frozen 2026-12-07 cutoff of immutable stock-source.zip (2cc6eb64...de1fb3) and R93's horizon; R94 also accounts for R93 exposure.")
    fixed = OUTPUT / "period-plan-fixed.json"
    stock.immutable(fixed, plan)
    current = ledger.mandate(ledger.status()["state"])
    proposed = dict(current, fixed_research_horizon=dict(task_id=TASK, lane=task["lane"],
                    cutoff=prior["cutoff"], prior_period_plan_ref=prior_ref, authorization_ref=ref(owner)))
    load_plan(ref(fixed), ledger.workspace, lane=task["lane"], started_at=task["started_at"])
    validate_fixed_research_horizon(plan, task, proposed, ledger.workspace)
    if current != proposed:
        ledger.revise(dict(mandate=proposed, authorization_ref=ref(owner),
                           reason="Bind R94 to the owner-authorized R93 fixed research horizon."))
    synced = stock.session.prepare_session(ledger, resume=True, run_id=TASK)
    state = ledger.status()["state"]
    assert ledger.mandate(state) == proposed and synced["mandate_sha256"] == state["versions"][state["active_version"]]["sha256"]
    receipt = stock.session.record_period_plan(ledger, plan_ref=ref(fixed))
    path = OUTPUT / "binding-receipt.json"
    stock.immutable(path, dict(mandate_sha256=synced["mandate_sha256"], active_version=state["active_version"], period=receipt))
    _archive_files(ledger.store, [fixed, path])
    print(receipt, flush=True)


def run(ledger):
    task = stock.session.load_session(ledger, materialize_accounts=False)[0]
    assert task["run_id"] == TASK and task["round_number"] == 94 and task["status"] == "active"
    spec, studies, counts = frozen_studies(ledger)
    view = dict(spec, candidate_ids=spec["candidate_roles"], direct_controls=[spec["controls"][r][0] for r in spec["candidate_roles"]])
    with stock.ServiceClient() as client:
        assert stock.file_reference(client.release / "qr-backtest.exe")["sha256"] == client.settings["build_sha256"] == BUILD
        assert stock.session.reference(DEST / "studies/studies.json")["sha256"] == "4d30670d7b449021882b01e48d423ee5185e5b17b55e4970517d70185625e974"
        bind(ledger, task)
        with stock.session.session_scope(ledger):
            inputs = stock.RoundInputs(DEST / "studies", ledger, client)
            index = stock.session.reference(inputs.root / "studies.json")
            events = [stock.json.loads(line) for line in Path(task["timing_path"]).read_bytes().splitlines()]
            if not any(e.get("evidence_kind") == "targets" and index in e["evidence_refs"] for e in events):
                stock.session.record_evidence(ledger, evidence_kind="targets", evidence_refs=[index])
            results = stock.measured(DEST, "fund_stock_studies", stock.fund_batch, client, DEST, spec["round_id"], studies, counts)
            grades = stock.measured(DEST, "diagnostics", stock.diagnostics, DEST, view, results, inputs, client)
            stock.immutable(DEST / "diagnostics.json", grades)
            stock.measured(DEST, "write_report", stock.write_report, DEST, view, results, grades, REPORT)
            stock.measured(DEST, "central_collect", stock.collect, DEST, studies, task_root=ROOT)
            stock.measured(DEST, "review_and_deliver", stock.review_and_deliver, DEST, ledger, view, results, grades)


if __name__ == "__main__":
    OUTPUT.mkdir(exist_ok=True)
    ledger = stock.MySQLResearchLedger("trend_following", workspace=Path.cwd())
    try:
        run(ledger)
    except Exception:
        failure = OUTPUT / "failure.txt"
        with failure.open("x", encoding="utf-8") as stream:
            traceback.print_exc(file=stream)
        _archive_files(ledger.store, [failure])
        print("Archived failure", stock.session.reference(failure), flush=True)
        raise
