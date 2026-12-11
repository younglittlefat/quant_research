"""Freeze the authorized R95 inputs and require the signed O2 inventory before funding."""
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from ops.backtest_service import dynamic_stock_round as stock
from ops.backtest_service.dynamic_stock_orders import program_identity
from ops.backtest_service.publish_trend_round import _archive_files
from quant_research.adapters.central import installed_publications
from quant_research.continuity.period_coverage import load_plan, validate_fixed_research_horizon
from quant_research_signals import dynamic_stock_microstructure as signals

TASK = Path(__file__).resolve().parent.name
ROOT = (Path("artifacts/research-sessions") / TASK).resolve()
PREVIOUS = ROOT.parent / "research-6af444c8c7c44e13b751219a8f50a2ee"
R94 = PREVIOUS / "revisions/stage11d"
DRAFT = Path("reports/trend-r95-proposal-draft-20261209").resolve()
REPORT = Path("reports") / TASK
BUILD = "3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039"
ref = stock.session.reference
read = stock.read
save = stock.immutable


def freeze(ledger, client, inputs):
    task = stock.session.load_session(ledger, materialize_accounts=False)[0]
    assert (task["run_id"], task["round_number"], task["status"]) == (TASK, 95, "active")
    assert client.settings["build_sha256"] == stock.file_reference(client.release / "qr-backtest.exe")["sha256"] == BUILD
    prior = read(R94 / "protocol-freeze.json")
    assert prior["program"] == program_identity()
    proposal = DRAFT / "proposal.md"
    lines = proposal.read_text(encoding="utf8").splitlines()
    source = Path(signals.__file__)
    old_block = Path("artifacts/trend-r95-stage12b-preclaim-20261209/blocker.json").resolve()
    assert inputs.pin(old_block)["sha256"] == "2860707a6b902057b53f8b06bdffb1ae25481c737baf88778637a32b06cc054f"
    contracts = [dict(ref(p), **stock.file_reference(p)) for p in [proposal, source, DRAFT/"feature-audit.json", old_block]]
    contracts.extend(prior["contracts"][2:])
    spec = {k:prior[k] for k in ("periods","program","formation_contract","face_values","face_values_ref","packet",
            "source_sha256","action_adjudications_ref","halt_adjudications_ref","incumbents","base_roles",
            "independent_concentration_probe","neighbor_cagr_floor","blind_ledger_cohort","full_physical_prefixes",
            "c5_count_rule","prior_basis","promoted_controls","prospective_records")}
    for k in ("packet","action_adjudications_ref","halt_adjudications_ref","face_values_ref"):
        assert any(spec[k]["sha256"] in line and f'{spec[k]["bytes"]:,}' in line for line in lines)
    assert spec["face_values"] == read(inputs.resolve(spec["face_values_ref"]))["face_values"]
    roles = {r:prior["roles"][r] for r in spec["base_roles"]}
    declarations, controls = {}, {}
    definitions = [
        (signals.quiet_supply,20,8,40,"quantile",.50,.45,.55,"new","R94 liquidity"),
        (signals.pullback,20,6,65,"contraction",1.,.9,1.1,"variant","TS90-04"),
        (signals.cooling,20,8,40,"quantile",.40,.36,.44,"variant","TS91-05"),
        (signals.candle_recovery,10,6,40,"window",20,18,22,"reopening","TS90-01"),
        (signals.support_hold,20,5,40,"delta",.10,.09,.11,"variant","TS93-01")]
    for i,(fn,step,slots,lookback,param,value,lower,upper,kind,parent) in enumerate(definitions,1):
        name=f"TS95-{i:02d}"
        peer=name+"-control"
        controls[name]=[peer]
        rule=dict(step=step,slots=slots,lookback=lookback,parameters={param:value},changes_only=True,
                  prior_basis="previous_target",function=fn.__module__+"."+fn.__name__,source_sha256=contracts[1]["sha256"])
        roles.update({name:dict(rule,control=False),peer:dict(rule,control=True)})
        line=next(x for x in lines if x.startswith("| **"+name+" /"))
        declarations[name]=dict(rule,mechanism=fn.__name__,formula=line,hypothesis=line.split("|")[-2].strip(),
                classification=kind,reopen_condition="Reopen only with new evidence on the paired intervention.",
                lineage=[dict(parent=parent,parent_role="historical",formation_fraction=1.0)],
                neighbors={"lower":{param:lower},"upper":{param:upper}})
    parents = read(Path("reports")/PREVIOUS.name/"summary.json")["cohorts"]
    refs = {c:{k:r[k] for k in ("run_id","trial_id","definition_sha256","artifact")} for c,r in parents.items()}
    for cohort,r in refs.items():
        assert "|"+cohort+"|"+"|".join([r["run_id"],r["trial_id"],r["definition_sha256"],r["artifact"]["sha256"],str(r["artifact"]["bytes"])])+"|" in lines
    period_source=ROOT.parent/"research-9fcbd2913b74453da82745be4713e5fb"/"period-plan.json"
    original=ref(period_source)
    assert original["sha256"]=="15e8883474741791de0caf7653ddef7de1ea9e01bdb94e2a2426626493f5f0aa"
    owner=ROOT/"owner-scope.json"
    save(owner,dict(task_id=TASK,lane=task["lane"],cutoff="2026-12-07",fixed_period_plan_ref=original,
                    authorized_by="User instruction to execute R95 under signed proposal",proposal_ref=contracts[0]))
    period=dict(read(period_source),strategy_ids=list(controls),inherited_period_plan_ref=original,
                inheritance_authorization_ref=ref(owner),inheritance_reason="R95 uses the signed immutable stock packet horizon.",
                data_admission_refs=[ref(proposal),ref(DRAFT/"feature-audit.json")])
    path=ROOT/"period-plan.json"
    save(path,period)
    _archive_files(ledger.store,[owner,period_source,proposal,DRAFT/"feature-audit.json"])
    current=ledger.mandate(ledger.status()["state"])
    mandate=dict(current,fixed_research_horizon=dict(task_id=TASK,lane=task["lane"],cutoff=period["cutoff"],
                prior_period_plan_ref=original,authorization_ref=ref(owner)))
    load_plan(ref(path),ledger.workspace,lane=task["lane"],started_at=task["started_at"])
    validate_fixed_research_horizon(period,task,mandate,ledger.workspace)
    if mandate!=current:
        ledger.revise(dict(mandate=mandate,authorization_ref=ref(owner),reason="Bind signed fixed R95 calendar."))
    stock.session.prepare_session(ledger,resume=True,run_id=TASK)
    stock.session.record_period_plan(ledger,plan_ref=ref(path))
    cutoff=datetime.now(timezone.utc).isoformat()
    spec.update(contracts=contracts,proposal_ref=contracts[0],roles=roles,signals=declarations,controls=controls,
            round_id="R95",round_number=95,task_id=TASK,candidate_ids=list(controls),candidate_roles=list(controls),
            control_roles=[v[0] for v in controls.values()],direct_controls=[v[0] for v in controls.values()],
            freeze_ts=cutoff,prior_results_visible=installed_publications(task["lane"],cutoff),period_plan=period,
            passive_references=refs,build_sha256=BUILD,protocol_decision="Signed R95 Option B paired test.")
    history=pd.read_parquet(inputs.resolve(prior["historical_returns_ref"]))
    scope=read(inputs.resolve(prior["historical_search_ref"]))
    flags=read(R94/"diagnostics.json")["TS94-01"]["flags"]["C5"]
    assert flags["effective_n"]==311
    receipt=client.verify(**{k:refs[stock.CONT][k] for k in ("run_id","trial_id","definition_sha256")},tables=True,include_plan=True)
    assert receipt["artifact"]==refs[stock.CONT]["artifact"]
    for role in flags["current_clusters"]:
        if role in spec["base_roles"]:
            continue  # The exact same passive behaviors are included by this round's C5 evaluator.
        returns=stock.daily(receipt,role,"normal")
        history["R94/"+role]=returns.reindex(history.index)
    assert not history.isna().any().any()
    hp=ROOT/"through-r94.parquet"
    history.to_parquet(hp)
    spec["historical_returns_ref"]=inputs.pin(hp)
    prior_grid=read(R94/"studies/continuous_2020-grid.json")
    symbols=set(scope["historical_instruments"])
    for grid in prior_grid.values():
        for weights in grid.values():
            symbols.update(weights)
    spec["historical_search_ref"]=inputs.save("through-r94-search",dict(effective_n=311-len(set(flags["current_clusters"])&set(spec["base_roles"])),
            prior_effective_n=311,historical_instruments=sorted(symbols),prior_protocol_ref=ref(R94/"protocol-freeze.json")))
    return spec


def main():
    ledger = stock.MySQLResearchLedger("trend_following", workspace=Path.cwd())
    with stock.ServiceClient() as client:
        inputs = stock.RoundInputs(ROOT/"studies", ledger, client)
        frozen = ROOT/"protocol-freeze.json"
        spec = read(frozen) if frozen.exists() else freeze(ledger, client, inputs)
        for contract in spec["contracts"]:
            stock.verify_ref(contract,ledger.workspace)
        save(frozen,spec)
        save(ROOT/"execution-environment.json",{k:client.settings[k] for k in ("environment","build_sha256")})
        assert client.settings["build_sha256"] == spec["build_sha256"]
        with stock.session.session_scope(ledger):
            protocol=inputs.pin(frozen)
            for key in ("packet",*stock.SUPPLEMENTS):
                if key in spec:
                    assert inputs.pin(inputs.resolve(spec[key])) == spec[key]
            studies,counts=stock.measured(ROOT,"prepare_stock_studies",stock.prepare_batch,client,inputs,spec,protocol)
            assert set(studies)==set(spec["periods"]) and len(studies)==9
            for cohort in studies:
                study=read(inputs.root/(cohort+"-study.json"))
                parent=spec["passive_references"][cohort]
                passive=study["source_execution"].get("passive_reference",{})
                assert all(passive.get(k)==v for k,v in parent.items()),cohort
                assert len(study["accounts"])==30 and len(read(ROOT/"service"/cohort/"passive-verified.json")["accounts"])==12,cohort
            index=ref(inputs.root/"studies.json")
            stock.session.record_evidence(ledger,evidence_kind="targets",evidence_refs=[index])
            results=stock.measured(ROOT,"fund_stock_studies",stock.fund_batch,client,ROOT,"R95",studies,counts)
            grades=stock.measured(ROOT,"diagnostics",stock.diagnostics,ROOT,spec,results,inputs,client)
            save(ROOT/"diagnostics.json",grades)
            stock.measured(ROOT,"write_report",stock.write_report,ROOT,spec,results,grades,REPORT)
            stock.measured(ROOT,"central_collect",stock.collect,ROOT,studies)
            stock.measured(ROOT,"review_and_deliver",stock.review_and_deliver,ROOT,ledger,spec,results,grades)


if __name__=="__main__":
    main()
