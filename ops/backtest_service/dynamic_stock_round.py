"""Run one frozen option-B stock round for an already active central task."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref
from quant_research.core import lookahead_diagnostics as diag
from quant_research.core.experiment import canonical_hash
from quant_research.core.evaluation import metrics
from quant_research.core.live_selection import nomination_decision_v2
from quant_research_signal_runtime.dynamic_etf_round import supplemental_purposes
from quant_research_signal_runtime.dynamic_stock_execution import file_reference
from quant_research_signal_runtime.dynamic_stock_round import board_scope

from .admit_research_orders import immutable
from .dynamic_etf_round import RoundInputs, target_states, measured, read, review_and_deliver, search_scores
from .dynamic_round_delivery import collect, round_review_batch
from .dynamic_round_report import _books, daily, table
from .dynamic_stock_orders import SUPPLEMENTS, prepare_batch, fund_batch, stock_batch_cache
from .service_client import ServiceClient


CONT = "continuous_2020"
EARLY = "early_2015_2019"
SCENARIOS = ("normal", "cost", "delay")


def supplement_variant(root, spec, label, updates, *, excluded=None):
    """The native service independently reforms every supplemental role from source."""
    roles = {**spec["roles"], **updates}
    variant = dict(spec, roles=roles, periods={CONT: spec["periods"][CONT]}, passive_references={})
    if excluded is not None:
        variant.pop("require_passive_reuse", None)
    parent = read(root / "service" / CONT / "verified.json")
    variant.update(
        parent_protocol_ref=file_reference(root / "protocol-freeze.json"),
        parent_run={k: parent[k] for k in ("run_id", "artifact")},
        supplement=label,
    )
    if excluded is not None:
        variant["excluded_symbol"] = excluded
    else:
        affected = [r for r in spec["candidate_roles"] if r in updates]
        controls = {r: spec["controls"][r] for r in affected}
        peers = list(dict.fromkeys(p for group in controls.values() for p in group))
        variant.update(
            candidate_roles=affected,
            candidate_ids=affected,
            control_roles=peers,
            direct_controls=peers,
            controls=controls,
            roles={r: roles[r] for r in (*affected, *peers, *spec["base_roles"])},
        )
        # Unchanged passives are reusable only after verified_passives checks the actual plan and targets.
        plan = read(root / "service" / CONT / "service-plan.json")
        original = plan["execution"]["source_execution"].get("passive_reference")
        if original is None:
            original = {k: parent[k] for k in ("run_id", "trial_id", "artifact")}
            original["definition_sha256"] = read(root / "service" / CONT / "prepared.json")[
                "definition_sha256"
            ]
        prior_maturity, = {r.get("listing_sessions", 100) for r in spec["roles"].values()}
        maturity, = {r.get("listing_sessions", 100) for r in updates.values()}
        if maturity != prior_maturity:
            variant.pop("require_passive_reuse", None)
            variant["roles"] = {r: dict(rule, listing_sessions=maturity) for r, rule in variant["roles"].items()}
        else:
            variant["passive_references"] = {CONT: original}
    return variant


def supplement_jobs(variants):
    """Partition by the entire frozen common contract, including passive rules and origin."""
    groups = {}
    for variant in variants:
        label = variant["supplement"]
        common = {k: v for k, v in variant.items() if k not in {
            "supplement", "roles", "controls", "candidate_roles", "candidate_ids", "control_roles", "direct_controls"
        }}
        common["roles"] = {r: variant["roles"][r] for r in variant["base_roles"]}
        maturity, = {rule.get("listing_sessions", 100) for rule in variant["roles"].values()}
        key = canonical_hash([common, maturity, label if variant.get("excluded_symbol") else None])
        groups.setdefault(key, []).append(variant)
    jobs = []
    for group in groups.values():
        first = group[0]
        if len(group) == 1:
            mapping = {r: r for r in first["roles"]}
            jobs.append((first, {first["supplement"]: mapping}))
            continue
        roles = {r: first["roles"][r] for r in first["base_roles"]}
        controls, bindings = {}, {}
        for variant in group:
            label = variant["supplement"]
            role, = variant["candidate_roles"]
            peer, = variant["controls"][role]
            mapping = {role: label + "-candidate", peer: label + "-control"}
            if label in bindings or set(mapping.values()) & roles.keys():
                raise ValueError("Duplicate supplement role or label")
            for old, new in mapping.items():
                rule = variant["roles"][old]
                if "override_role" in rule:
                    if old != role or rule["override_role"] != peer or not rule.get("override_day"):
                        raise ValueError("LOO override requires its frozen control and formation day")
                    rule = dict(rule, override_role=mapping[peer])
                roles[new] = rule
            controls[mapping[role]] = [mapping[peer]]
            bindings[label] = mapping
        peers = [p for values in controls.values() for p in values]
        pooled = dict(first, supplement="pool-" + canonical_hash(group)[:16], roles=roles, controls=controls,
                      candidate_ids=list(controls), candidate_roles=list(controls), control_roles=peers,
                      direct_controls=peers, supplement_bindings=bindings)
        jobs.append((pooled, bindings))
    return jobs


def execute_supplement(client, root, variant, make_inputs):
    label = variant["supplement"]
    folder = root / "supplements" / label
    folder.mkdir(parents=True, exist_ok=True)
    inputs = make_inputs(folder / "studies")
    if "supplement_bindings" in variant:
        variant = dict(variant, supplement_manifest_ref=inputs.pin(root / "supplement-manifest.json"))
    immutable(folder / "protocol-freeze.json", variant)
    with stock_batch_cache():
        studies, counts = prepare_batch(client, inputs, variant, inputs.pin(folder / "protocol-freeze.json"))
        accounts = fund_batch(client, folder, variant["round_id"] + "-" + label, studies, counts)[CONT]
    source = folder / "service" / CONT
    receipt = read(source / "verified.json")
    identity = dict(run_id=receipt["run_id"], artifact=receipt["artifact"], study_ref=studies[CONT],
                    plan_ref=file_reference(source / "service-plan.json"),
                    factor=read(inputs.root / (CONT + "-factor.json")))
    return accounts, identity


def supplement(client, root, spec, label, updates, *, excluded=None):
    variant = supplement_variant(root, spec, label, updates, excluded=excluded)
    return execute_supplement(client, root, variant, lambda folder: RoundInputs(
        folder, MySQLResearchLedger("trend_following", workspace=Path.cwd()), client))


def run_supplements(client, root, requests, make_inputs):
    for entry in requests:
        variant = entry["variant"]
        rule = variant["roles"][entry["role"]]
        if rule.get("override_day") != entry.get("loo_day") or (
            entry.get("loo_day") and rule.get("override_role") != entry["peer"]
        ):
            raise ValueError("LOO differs from primary trigger peer or day")
    if len({r["variant"]["supplement"] for r in requests}) != len(requests):
        raise ValueError("Duplicate supplement label")
    jobs = supplement_jobs([entry["variant"] for entry in requests])
    manifest = root / "supplement-manifest.json"
    immutable(manifest, dict(requests=requests, jobs=[dict(protocol=p, bindings=b) for p, b in jobs]))
    observations = {}
    for variant, bindings in jobs:
        accounts, identity = measured(root, "supplement/" + variant["supplement"], execute_supplement,
                                      client, root, variant, make_inputs)
        source = root / "supplements" / variant["supplement"] / "service" / CONT
        funded = read(source / "verified.json")["accounts"]
        ids = {(a["role"], a["scenario"]): a["computation_id"] for a in funded}
        if len(ids) != len(funded):
            raise ValueError("Duplicate funded supplement account")
        for entry in requests:
            name = entry["variant"]["supplement"]
            if name not in bindings:
                continue
            role, peer = (bindings[name][entry[k]] for k in ("role", "peer"))
            candidate, a = accounts[role, "normal"]
            control, b = accounts[peer, "normal"]
            account_ids = {original: {sc: ids[bound, sc] for sc in SCENARIOS}
                           for original, bound in ((entry["role"], role), (entry["peer"], peer))}
            observations[name] = dict(**identity, comparison=name, role=role, peer=peer, account_ids=account_ids,
                                      calendar_cagr=candidate["calendar_cagr"],
                                      net_excess=candidate["total_return"] - control["total_return"],
                                      bootstrap_se=diag.c3_margin_and_stress(a, b)["bootstrap_se"])
    return observations


def divergence_event(grid, peer, step, a, b):
    """Allocate terminal wealth difference to each individual scheduled formation interval."""
    left, right = target_states(grid, a.index).align(target_states(peer, a.index), axis=1, fill_value=0)
    census = (
        diag.c1_trigger_census(a, b, candidate_weights=left, baseline_weights=right)
        if len(left.columns)
        else diag.c1_trigger_census(a, b, triggers=pd.Series(False, index=a.index))
    )
    x, y = a.to_numpy(), b.to_numpy()
    contributions = (
        np.r_[1.0, np.cumprod(1 + x[:-1])] * (x - y) * np.r_[np.cumprod((1 + y[1:])[::-1])[::-1], 1.0]
    )
    events = []
    for start in range(0, len(a) - 1, step):
        if not left.iloc[start + 1].equals(right.iloc[start + 1]):
            events.append(
                dict(
                    day=str(a.index[start].date()),
                    contribution=float(contributions[start + 1 : start + 1 + step].sum()),
                )
            )
    positive = [e for e in events if e["contribution"] > 0]
    census["formation_events"] = events
    return census, max(positive, key=lambda e: e["contribution"])["day"] if positive else None


def diagnostics(root, spec, results, inputs, client):
    accounts = results[CONT]
    grids = read(inputs.root / (CONT + "-grid.json"))
    historical = (
        pd.read_parquet(inputs.resolve(spec["historical_returns_ref"]))
        if spec.get("historical_returns_ref")
        else None
    )
    scope = read(inputs.resolve(spec["historical_search_ref"])) if historical is not None else None
    scores = search_scores(spec, accounts, grids, historical, scope)
    source = root / "service" / CONT
    plan = read(source / "service-plan.json")["execution"]
    proof = read(source / "formation" / "formation.json")["details"]
    market = read(inputs.root / (CONT + "-market.json"))
    market_ref = file_reference(inputs.root / (CONT + "-market.json"))
    shared = proof["shared_market_ref"]
    if (
        plan["source_execution"]["runtime_ref"] != market_ref
        or proof["runtime_ref"] != market_ref
        or market["packet"] != spec["packet"]
        or board_scope(proof) != board_scope(spec)
        or board_scope(market) != board_scope(spec)
        or set(proof["roles"]) != set(spec["roles"])
        or any(
            binding["account_identity"]["identity"]["shared_market_ref"] != shared
            for binding in plan["accounts"]
        )
    ):
        raise ValueError("stock adjudication market differs across roles or scenarios")
    symmetry = dict(
        status="observed",
        runtime_ref=market_ref,
        shared_market_ref=shared,
        roles=sorted(proof["roles"]),
        passive_reference=plan["source_execution"].get("passive_reference"),
    )
    pending, requests = {}, []
    for role in spec["candidate_roles"]:
        (peer,) = spec["controls"][role]
        cfg, declaration = spec["roles"][role], spec["signals"][role]
        main, a = accounts[role, "normal"]
        control, b = accounts[peer, "normal"]
        stresses = {
            k: dict(candidate=accounts[role, s][0], control=accounts[peer, s][0])
            for k, s in (("cost_2x", "cost"), ("delay_1d", "delay"))
        }
        census, loo_day = divergence_event(grids[role], grids[peer], cfg["step"], a, b)
        flags = dict(
            C1=census,
            C2=dict(main["C2"]),
            C3=diag.c3_margin_and_stress(a, b, **stresses),
            C4=diag.c4_placebo_comparison(
                main,
                {
                    p: accounts[p, "normal"][0]
                    for p in (peer, *spec["base_roles"])
                    if spec["roles"][p]["step"] == cfg["step"]
                },
            ),
            C5=scores[role],
            C6=diag.c6_patch_depth(declaration["lineage"]),
            C7=diag.c7_prospective_shrinkage(spec["prospective_records"]),
            C9=main["C9"],
            C10=symmetry,
        )
        if control["exposure"]:
            flags["C8"] = diag.c8_equal_exposure_derisk(b, a, main["exposure"], control["exposure"])
        purposes = supplemental_purposes(main["calendar_cagr"], flags)

        def rerun(label, updates, excluded=None):
            requests.append(dict(role=role, peer=peer, loo_day=loo_day if label == role + "-LOO" else None, variant=supplement_variant(
                root, spec, label, updates, excluded=excluded)))
            return label

        if "parameter_neighborhood" in purposes:
            neighbors = declaration["neighbors"]
            if len(neighbors) < 2:
                raise ValueError("missing frozen parameter neighborhood")
            values = {}
            for name, overrides in neighbors.items():
                updates = {}
                for r in (role, peer):
                    rule = spec["roles"][r]
                    if r == peer and rule.get("function") != cfg.get("function"):
                        continue
                    params = {k: v for k, v in overrides.items() if k not in ("step", "lookback", "slots", "listing_sessions")}
                    updates[r] = dict(
                        rule,
                        **({"parameters": {**rule.get("parameters", {}), **params}} if params else {}),
                        **{k: v for k, v in overrides.items() if k not in params},
                    )
                values[name] = rerun(role + "-" + name, updates)
            census["neighbors"] = values
            if loo_day:
                census["loo"] = dict(day=loo_day, label=rerun(
                    role + "-LOO", {role: dict(cfg, override_day=loo_day, override_role=peer)}))
        if (
            "single_asset_exclusion" in purposes
            or spec.get("independent_concentration_probe")
            and (main["C2"]["top_asset_share"] or 0) > 0.5
        ):
            symbol = max(main["asset_pnl"], key=main["asset_pnl"].get)
            flags["C2"]["exclusion"] = dict(symbol=symbol, label=rerun(role + "-omit", {}, symbol))
        pending[role] = (flags, a.index)
    observed = run_supplements(client, root, requests, lambda folder: inputs.in_folder(folder))
    grades = {}
    for role, (flags, dates) in pending.items():
        census = flags["C1"]
        if "neighbors" in census:
            values = {k: observed[label] for k, label in census["neighbors"].items()}
            census["neighbors"] = values
            census["neighbor_mean"] = float(np.mean([v["calendar_cagr"] for v in values.values()]))
            if "loo" in census:
                loo = census["loo"]
                loo.update(observed[loo.pop("label")])
            if census["neighbor_mean"] < spec["neighbor_cagr_floor"] or census.get("loo", {}).get("net_excess", 1) <= 0:
                census["status"] = "flagged"
        if "exclusion" in flags["C2"]:
            exclusion = flags["C2"]["exclusion"]
            exclusion.update(observed[exclusion.pop("label")])
        grades[role] = diag.summarize_c1_to_c10(
            flags, start=str(dates[0].date()), end=str(dates[-1].date()), sessions=len(dates)
        )
    return grades


def write_report(root, spec, results, grades, report):
    report.mkdir(parents=True, exist_ok=True)
    scores, friction, comparisons, live = [], [], [], []
    for cohort, accounts in results.items():
        receipt = read(root / "service" / cohort / "verified.json")
        theory = read(root / "studies" / (cohort + "-theory.json"))
        entry = spec["incumbents"].get(cohort)
        deployed = {}
        if entry:
            path = Path(entry["receipt"]["path"])
            if file_reference(path)["sha256"] != entry["receipt"]["sha256"]:
                raise ValueError("incumbent receipt digest differs")
            origin = read(path)
            if origin["run_id"] != entry["run_id"] or origin["artifact"] != entry["archive"]:
                raise ValueError("incumbent run or archive differs")
            token = _books.set({})
            try:
                deployed = {
                    role: {s: daily(origin, role, s) for s in SCENARIOS} for role in ("family_mix", "t43")
                }
            finally:
                _books.reset(token)
        if cohort == CONT and not deployed:
            raise ValueError("continuous stock comparison requires frozen incumbents")
        for role in spec["candidate_roles"]:
            (peer,) = spec["controls"][role]
            step = spec["roles"][role]["step"]
            bases = [r for r in spec["base_roles"] if spec["roles"][r]["step"] == step]
            (full,) = [r for r in bases if spec["roles"][r].get("signal") == "equal"]
            (liquid,) = [
                r
                for r in bases
                if spec["roles"][r].get("signal") == "liquidity" and spec["roles"][r]["slots"] == 20
            ]
            main = accounts[role, "normal"][0]
            theoretical = theory[full]
            limit = theoretical["limitation"]
            comparisons.append(
                dict(
                    role=role,
                    cohort=cohort,
                    candidate_return=main["total_return"],
                    theory=theoretical,
                    funded_full=accounts[full, "normal"][0],
                    funded_top20=accounts[liquid, "normal"][0],
                    early_gate=(
                        main["calendar_cagr"] >= 0
                        and main["calendar_cagr"] > theoretical["calendar_cagr"]
                        and main["total_return"] > theoretical["total_return"]
                    )
                    if cohort == EARLY and not limit
                    else None,
                )
            )
            for s in SCENARIOS:
                m, series = accounts[role, s]
                scores.append(
                    dict(
                        cohort=cohort,
                        role=role,
                        scenario=s,
                        archive=receipt["artifact"],
                        run_id=receipt["run_id"],
                        metrics=m,
                        control_return=accounts[peer, s][0]["total_return"],
                    )
                )
                friction.append([cohort, role, s, m["fees"], m.get("slippage"), m["exposure"]])
            for name, history in deployed.items():
                if not all(history[s].index.equals(accounts[role, s][1].index) for s in SCENARIOS):
                    raise ValueError("incumbent calendar differs")
                stresses = {
                    k: dict(candidate=accounts[role, s][0], control=metrics(history[s]))
                    for k, s in (("cost_2x", "cost"), ("delay_1d", "delay"))
                }
                c3 = diag.c3_margin_and_stress(accounts[role, "normal"][1], history["normal"], **stresses)
                row = dict(
                    cohort=cohort,
                    role=role,
                    incumbent=name,
                    C3=c3,
                    stresses=stresses,
                    incumbent_run_id=entry["run_id"],
                    incumbent_archive=entry["archive"],
                    candidate_normal=main["total_return"],
                    incumbent_normal=metrics(history["normal"])["total_return"],
                )
                if cohort == CONT:
                    health = dict(grades[role], flags=dict(grades[role]["flags"], C3=c3))
                    row["decision"] = nomination_decision_v2(
                        main, metrics(history["normal"]), diagnostics_2020=health, receipt=receipt
                    )
                live.append(row)
    years = [c for c in results if c.startswith("cash_start_")]
    aggregate = {}
    for role in spec["candidate_roles"]:
        annual = [results[c][role, "normal"][0] for c in years]
        if annual:
            aggregate[role] = dict(
                years=years,
                session_weighted_annual=float(
                    np.average(
                        [m["total_return"] for m in annual], weights=[m["sessions"] for m in annual]
                    )
                ),
            )
    immutable(
        report / "scorecard.json",
        dict(
            execution=read(root / "execution-environment.json"),
            accounts=scores,
            passives=comparisons,
            incumbents=live,
            annual=aggregate,
            prior_basis="previous_target",
        ),
    )
    immutable(report / "diagnostics.json", grades)
    (report / "cohort-friction.md").write_text(
        table(["Cohort", "Role", "Scenario", "Fees CNY", "Slippage CNY", "Exposure"], friction) + "\n",
        encoding="utf8",
    )
    rows = [
        [
            v["cohort"],
            v["role"],
            v["candidate_return"],
            v["theory"]["total_return"],
            v["funded_full"]["total_return"],
            v["funded_top20"]["total_return"],
            v["early_gate"],
        ]
        for v in comparisons
    ]
    (report / "README.md").write_text(
        f"# {spec['round_id']} 个股趋势\n\n"
        + table(
            [
                "周期",
                "角色",
                "候选累计收益",
                "无摩擦全池累计收益",
                "10 万全池累计收益",
                "10 万流动性前 20 累计收益",
                "早段门",
            ],
            rows,
        )
        + "\n\n## 连续账户实盘比较\n\n"
        + table(
            ["候选", "部署", "候选累计收益", "部署累计收益", "C3 标准误", "点名资格", "原因"],
            [
                [
                    v["role"],
                    v["incumbent"],
                    v["candidate_normal"],
                    v["incumbent_normal"],
                    v["C3"]["bootstrap_se"],
                    v["decision"]["qualified"],
                    ", ".join(v["decision"]["reasons"]),
                ]
                for v in live
                if "decision" in v
            ],
        )
        + "\n\n## 连续账户邻域、事件与集中度\n\n"
        + table(
            ["候选", "邻域平均 CAGR", "LOO 形成日", "LOO 对照净差", "最大单股正利润占比", "剔除后对照净差"],
            [
                [
                    r,
                    g["flags"]["C1"].get("neighbor_mean"),
                    g["flags"]["C1"].get("loo", {}).get("day"),
                    g["flags"]["C1"].get("loo", {}).get("net_excess"),
                    g["flags"]["C2"].get("top_asset_share"),
                    g["flags"]["C2"].get("exclusion", {}).get("net_excess"),
                ]
                for r, g in grades.items()
            ],
        )
        + "\n\n[分情景账户与实盘比较](scorecard.json) · [诊断](diagnostics.json) · [交易摩擦](cohort-friction.md)\n",
        encoding="utf8",
    )


def opening_valuation_revision(root, spec, ledger):
    """Bind the pre-funding counterexample and retain the interrupted run's files."""
    from .dynamic_stock_orders import program_identity

    original = root / "protocol-freeze.json"
    counterexample = root / "opening-valuation-counterexample.json"
    evidence = read(counterexample)
    if (read(original) != spec or evidence["protocol"] != session.reference(original)
            or evidence["task_id"] != spec["task_id"] or evidence["funded_accounts"] != 0):
        raise ValueError("Opening valuation revision does not match the interrupted freeze")
    verify_ref(evidence["completed_stages"], ledger.workspace)
    contracts = []
    changed = {Path(__file__).resolve(), Path("src/quant_research_signal_runtime/dynamic_stock_round.py").resolve()}
    for ref in spec["contracts"]:
        path = Path(ref["path"])
        if path.resolve() not in changed:
            verify_ref(ref, ledger.workspace)
        contracts.append(dict(path=str(path), **file_reference(path)))
    delivery = Path(__file__).with_name("dynamic_round_delivery.py").resolve()
    contracts.append(dict(path=str(delivery), **file_reference(delivery)))
    history = [session.reference(original), session.reference(counterexample), evidence["completed_stages"]]
    revised = dict(spec, contracts=contracts, program=program_identity(), revision=dict(
        reason="Use 09:30 rights-adjusted prior marks for locked passive holdings",
        original_protocol=history[0], counterexample=history[1], interrupted_stages=history[2],
    ))
    folder = root / "revisions" / "opening-valuation"
    folder.mkdir(parents=True, exist_ok=True)
    immutable(folder / "protocol-freeze.json", revised)
    refs = [*history, *contracts, session.reference(folder / "protocol-freeze.json")]
    ledger.store.archive_evidence(refs, ledger.workspace)
    ledger.store.resolve_many(ref["sha256"] for ref in refs)
    return folder, revised


def run(spec_file, *, revise_opening_valuation=False, identity_observer=None):
    spec = read(spec_file)
    ledger = MySQLResearchLedger("trend_following", workspace=Path.cwd())
    task, path, _ = session.load_session(ledger, materialize_accounts=False)
    if (task["run_id"], task["scope"], task["status"], task["round_number"]) != (
        spec["task_id"],
        "research",
        "active",
        spec["round_number"],
    ):
        raise ValueError("stock round requires its matching active task")
    root = task_root = Path(path).parent
    if revise_opening_valuation:
        root, spec = opening_valuation_revision(root, spec, ledger)
    elif spec_file.resolve().parent.parent == (task_root / "revisions").resolve():
        root = spec_file.resolve().parent
    for ref in spec["contracts"]:
        verify_ref(ref, ledger.workspace)
    if spec["proposal_ref"] not in spec["contracts"]:
        raise ValueError("stock proposal absent from frozen contracts")
    for r in spec["candidate_roles"]:
        (peer,) = spec["controls"][r]
        step = spec["roles"][r]["step"]
        if spec["roles"][peer]["step"] != step:
            raise ValueError("direct controls require the same formation cadence")
        same_step = [spec["roles"][p] for p in spec["base_roles"] if spec["roles"][p]["step"] == step]
        if (
            any(not p.get("screen_limit_up") for p in same_step)
            or sum(p.get("signal") == "equal" for p in same_step) != 1
            or sum(p.get("signal") == "liquidity" and p["slots"] == 20 for p in same_step) != 1
        ):
            raise ValueError("each candidate cadence requires full equal and liquid top-20 accounts")
    immutable(root / "protocol-freeze.json", spec)
    roles = spec["candidate_roles"]
    view = dict(spec, candidate_ids=roles, direct_controls=[spec["controls"][r][0] for r in roles])
    report = Path("reports") / spec["task_id"]
    with ServiceClient() as client:
        inputs = RoundInputs(root / "studies", ledger, client)
        immutable(
            root / "execution-environment.json",
            {k: client.settings[k] for k in ("environment", "build_sha256")},
        )
        protocol = inputs.pin(root / "protocol-freeze.json")
        packet = inputs.resolve(spec["packet"])
        obj = inputs.service.stage_object(packet, spec["packet"]["sha256"])
        inputs.service.register_objects([obj])
        for key in SUPPLEMENTS:
            if key in spec and inputs.pin(inputs.resolve(spec[key])) != spec[key]:
                raise ValueError("Frozen stock supplement differs: " + key)
        with stock_batch_cache():
            studies, counts = measured(
                root, "prepare_stock_studies", prepare_batch, client, inputs, spec, protocol, identity_observer=identity_observer
            )
            index = session.reference(inputs.root / "studies.json")
            target_refs = [index]
            if identity_observer:
                target_refs.append(session.reference(inputs.root / "identity-index.json"))
            prefixes = {c: read(inputs.root / (c + "-prefixes.json")) for c in studies}
            immutable(root / "prefixes.json", prefixes)
            period = dict(
                spec["period_plan"],
                strategy_ids=roles,
                data_admission_refs=[session.reference(root / "protocol-freeze.json"), *target_refs],
            )
            immutable(root / "period-plan.json", period)
            session.record_period_plan(ledger, plan_ref=session.reference(root / "period-plan.json"))
            events = [json.loads(line) for line in Path(task["timing_path"]).read_bytes().splitlines()]
            if not any(e.get("evidence_kind") == "targets" and all(ref in e["evidence_refs"] for ref in target_refs)
                       for e in events):
                session.record_evidence(ledger, evidence_kind="targets", evidence_refs=target_refs)
            results = measured(
                root, "fund_stock_studies", fund_batch, client, root, spec["round_id"], studies, counts
            )
        grades = measured(root, "diagnostics", diagnostics, root, view, results, inputs, client)
        immutable(root / "diagnostics.json", grades)
        measured(root, "write_report", write_report, root, view, results, grades, report)
        measured(root, "central_collect", collect, root, studies, task_root=task_root)
        # Freeze the pre-closeout timing with the report. The central receipt owns final_timing.
        timing = report / "stage-timing.json"
        if not timing.exists():
            logs = [
                root / "round-stages.jsonl",
                *sorted((root / "supplements").glob("*/round-stages.jsonl")),
            ]
            stages = [
                dict(json.loads(line), log=str(log.relative_to(root)))
                for log in logs
                for line in log.read_bytes().splitlines()
            ]
            immutable(
                timing,
                dict(
                    through="central_collect",
                    elapsed_seconds=(
                        max(s["started_ns"] + s["seconds"] * 1e9 for s in stages)
                        - min(s["started_ns"] for s in stages)
                    )
                    / 1e9,
                    stages=sorted(stages, key=lambda x: x["started_ns"]),
                ),
            )
        with round_review_batch(ledger):
            return measured(root, "review_and_deliver", review_and_deliver, root, ledger, view, results, grades)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frozen_spec", type=Path)
    parser.add_argument("--revise-opening-valuation", action="store_true")
    args = parser.parse_args()
    print(run(args.frozen_spec, revise_opening_valuation=args.revise_opening_valuation))
