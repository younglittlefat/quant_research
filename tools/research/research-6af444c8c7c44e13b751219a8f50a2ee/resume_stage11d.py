"""Continue R94 from the archived Stage 11c formation evidence on the amended Rust build."""
import argparse
from pathlib import Path
from shutil import copyfile

from ops.backtest_service import dynamic_stock_round as stock
from ops.backtest_service.dynamic_stock_orders import program_identity


TASK = Path(__file__).resolve().parent.name
ROOT = (Path("artifacts/research-sessions") / TASK).resolve()
PRIOR = ROOT / "revisions/stage11c"
DEST = ROOT / "revisions/stage11d"
REPORT = Path("reports") / TASK


def frozen_studies(ledger):
    prior = stock.read(PRIOR / "protocol-freeze.json")
    summary = stock.read(DEST / "stage11c-summary.json")
    assert summary["protocol"] == stock.file_reference(PRIOR / "protocol-freeze.json")
    assert prior["program"] == program_identity() and prior["task_id"] == TASK
    for ref in prior["contracts"]:
        stock.verify_ref(ref, ledger.workspace)
    studies = stock.read(PRIOR / "studies/studies.json")
    assert set(studies) == set(prior["periods"]) == set(summary["formation"])
    refs = {Path(ref["path"]).resolve(): ref for ref in summary["archived_evidence"]}
    local = DEST / "studies"
    local.mkdir(exist_ok=True)
    for path in (PRIOR / "studies").glob("*.json"):
        stock.verify_ref(refs[path.resolve()], ledger.workspace)
        dest = local / path.name
        if not dest.exists():
            copyfile(path, dest)
        assert stock.file_reference(dest) == stock.file_reference(path)
    counts = {}
    for cohort, ref in studies.items():
        assert stock.file_reference(local / (cohort + "-study.json")) == summary["formation"][cohort]["study"] == ref
        counts[cohort] = len(stock.read(local / (cohort + "-market.json"))["sessions"])
    return prior, studies, counts


def main(mode):
    ledger = stock.MySQLResearchLedger("trend_following", workspace=Path.cwd())
    task, _, _ = stock.session.load_session(ledger, materialize_accounts=False)
    assert task["run_id"] == TASK and task["status"] == "active"
    prior, studies, counts = frozen_studies(ledger)
    if mode == "check":
        print(counts)
        return
    with stock.ServiceClient() as client:
        build = client.settings["build_sha256"]
        assert build == stock.read(DEST / "staged-release.json")["build_sha256"] != prior["build_sha256"]
        assert stock.file_reference(client.release / "qr-backtest.exe")["sha256"] == build
        spec = prior
        amendment = DEST / "execution-amendment.json"
        stock.immutable(amendment, dict(build_sha256=build, formation_protocol=stock.file_reference(PRIOR / "protocol-freeze.json"),
                        fractional_bonus_rule="trend_stock_round_v1 conservative_floor; discard market-lottery residual"))
        stock.immutable(DEST / "protocol-freeze.json", spec)
        stock.immutable(DEST / "execution-environment.json", {k: client.settings[k] for k in ("environment","build_sha256")})
        inputs = stock.RoundInputs(DEST / "studies", ledger, client)
        inputs.pin(DEST / "protocol-freeze.json")
        index = stock.session.reference(inputs.root / "studies.json")
        prefixes = {c: stock.read(inputs.root / (c + "-prefixes.json")) for c in studies}
        stock.immutable(DEST / "prefixes.json", prefixes)
        stock.immutable(DEST / "period-plan.json", dict(spec["period_plan"], strategy_ids=spec["candidate_roles"],
                        data_admission_refs=[stock.session.reference(DEST / "protocol-freeze.json"), index, stock.session.reference(amendment)]))
        stock.session.record_period_plan(ledger, plan_ref=stock.session.reference(DEST / "period-plan.json"))
        events = [stock.json.loads(line) for line in Path(task["timing_path"]).read_bytes().splitlines()]
        if not any(e.get("evidence_kind") == "targets" and index in e["evidence_refs"] for e in events):
            stock.session.record_evidence(ledger, evidence_kind="targets", evidence_refs=[index])
        results = stock.measured(DEST, "fund_stock_studies", stock.fund_batch, client, DEST, spec["round_id"], studies, counts)
        grades = stock.measured(DEST, "diagnostics", stock.diagnostics, DEST, spec, results, inputs, client)
        stock.immutable(DEST / "diagnostics.json", grades)
        stock.measured(DEST, "write_report", stock.write_report, DEST, spec, results, grades, REPORT)
        stock.measured(DEST, "central_collect", stock.collect, DEST, studies, task_root=ROOT)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["check", "fund"])
    main(parser.parse_args().mode)
