"""Re-form stock targets from the frozen full source before native account sizing."""

import subprocess
from pathlib import Path

from quant_research.adapters.order_timing import stage
from quant_research_backtest_service.protocol import parse_json, require
from quant_research_signal_runtime import dynamic_stock_execution as execution, dynamic_stock_round as signals

from .admit_research_orders import immutable
from quant_research.core.experiment import canonical_hash
from .formed_research_orders import AXES, study_matrix


def program_identity():
    return {
        module.__name__: execution.file_reference(Path(module.__file__)) for module in (signals, execution)
    }


def target_rows(grid):
    rows = []
    last = {}
    for day, weights in sorted(grid.items()):
        # The stock ledger represents an exit-to-cash by explicit zero rows.
        entries = weights or dict.fromkeys(last, 0.0)
        rows.extend(dict(formation_date=day, ts_code=s, target_weight=entries[s]) for s in sorted(entries))
        if weights:
            last = weights
    return rows


def form_stock_study(study, strategy, matrix, source_file, resolve, files, target, output, binary, timer):
    roles = strategy["roles"]
    groups = [set(strategy[k]) for k in ("candidate_roles", "base_roles", "control_roles")]
    study_matrix(study, matrix, dynamic_inventory=groups)
    source = study["source_execution"]
    require(
        strategy["schema"] == "dynamic_stock_formed_trend_v1"
        and strategy["program"] == program_identity()
        and set(roles) == set.union(*groups)
        and source["schema"] == study["formation_contract"]
        and source["definition_ref"] == study["strategy_ref"]
        and source["runtime_ref"] == study["market_ref"]
        and source["initial_cash"] == 100000
        and source["opening_clock"] == "pre_open_v2"
        and all(r["cohort"] == source["cohort"] for r in matrix),
        "stock_formation_contract_differs",
    )
    market = parse_json(resolve(study["market_ref"]).read_bytes())
    declared = parse_json(resolve(study["formation_ref"]).read_bytes())
    output.mkdir(parents=True, exist_ok=False)
    packed = output / "stock-market.zip"
    with stage(timer, "order_signals"):
        shared, grids, dates = signals.prepare_cohort(
            resolve(market["packet"]),
            market["packet"],
            packed,
            start=market["start"],
            end=market["end"],
            roles=roles,
            face_values=market["face_values"],
            workers=2,
        )
    require(
        parse_json(resolve(declared["targets"]).read_bytes()) == grids and dates == market["sessions"],
        "stock_formed_targets_differ",
    )
    passive = source.get("passive_reference")
    if passive:
        require(
            set(passive["roles"]) == groups[1]
            and all(roles[r]["signal"] in ("equal", "liquidity") for r in groups[1]),
            "stock_reference_role_differs",
        )
    grids = {r: target_rows(grid) for r, grid in grids.items()}
    inputs = []
    for r in matrix:
        role = r["role"]
        inputs.append(
            execution.account_binding(
                shared, r["scenario"], grids[role], dates[0], dates[-1], roles[role]["slots"]
            )
        )
    batch = output / "batch.json"
    immutable(batch, inputs)
    with stage(timer, "order_native_formation"):
        orders = parse_json(
            subprocess.check_output(
                [binary, "form-stock-trend-batch", packed, batch, execution.file_reference(batch)["sha256"]]
            )
        )
    files.add(packed)
    for module in (signals, execution):
        files.add(Path(module.__file__))

    def save(name, value):
        path = output / name
        immutable(path, value)
        files.add(path)
        return execution.file_reference(path)

    bindings, rows = [], []
    for i, (row, account, orders) in enumerate(zip(study["accounts"], inputs, orders, strict=True)):
        require(set(row) <= set(AXES) | {"input_ref", "orders_ref"}, "invalid_stock_formed_axes")
        iref = save(f"input-{i:03}.json", account)
        oref = save(f"orders-{i:03}.json", orders)
        require(
            row.get("input_ref", iref) == iref and row.get("orders_ref", oref) == oref,
            "stock_formed_orders_differ",
        )
        axes = {k: row[k] for k in AXES}
        scenario = row["scenario"]
        identity = dict(
            **axes,
            initial_cash=100000,
            runtime=study["market_ref"]["sha256"],
            definition=study["strategy_ref"]["sha256"],
            targets=declared["targets"]["sha256"],
            input=iref["sha256"],
            cost_policy="trend_stock_round_v1",
            cost=2 if scenario == "cost" else 1,
            delay=2 if scenario == "delay" else 1,
            slippage_bps=50 if scenario == "cost" else 25,
            withdrawal=False,
            shared_market_ref=shared,
        )
        bindings.append(
            dict(
                **axes,
                account_rule="trend_stock_round_v1",
                input_ref=iref,
                orders_ref=oref,
                account_identity=dict(identity=identity, account_id=canonical_hash(identity)),
            )
        )
        rows.append(dict(**axes, input_sha256=iref["sha256"], orders_ref=oref))
    proof = save(
        "formation.json",
        dict(
            schema="qr-order-stock-formation-v1",
            accounts=bindings,
            formed_study_ref=execution.file_reference(source_file),
            details=dict(
                targets=grids,
                targets_sha256=declared["targets"]["sha256"],
                roles=roles,
                program=strategy["program"],
                passive_roles=source.get("passive_reference", {}).get("roles", []),
                definition_ref=study["strategy_ref"],
                runtime_ref=study["market_ref"],
                shared_market_ref=shared,
            ),
            order_formation_build=execution.file_reference(binary)["sha256"],
        ),
    )
    with stage(timer, "order_input_archive"):
        objects = [target.stage_object(path, execution.file_reference(path)["sha256"]) for path in files]
        target.register_objects(objects)
        sizes = {r["sha256"]: r["byte_size"] for r in objects}
        target.resolve_many(sizes, expected_sizes=sizes)
    return dict(study, accounts=bindings), proof, dates[-1], rows


def freeze_study(inputs, client, spec, cohort, market, strategy, grids):
    """Use the same study/receipt layout consumed by funded_pipeline and batch delivery."""
    from .dynamic_etf_round import verified_passives

    groups = [spec[k] for k in ("candidate_roles", "base_roles", "control_roles")]
    frozen = inputs.root / (cohort + "-study.json")
    parent = (
        parse_json(frozen.read_bytes())["source_execution"].get("passive_reference")
        if frozen.exists()
        else spec.get("passive_references", {}).get(cohort)
    )
    reused = verified_passives(
        client, inputs, parent, cohort, market, grids, groups[1], stock_roles=spec["roles"]
    )
    if frozen.exists() and parent and (not reused or reused[0] != parent):
        raise ValueError("Frozen stock passive reference no longer verifies")
    lanes = [*groups[0], *([] if reused else groups[1]), *groups[2]]
    matrix = [dict(role=r, cohort=cohort, scenario=s) for r in lanes for s in ("normal", "cost", "delay")]
    policy = "trend_stock_round_v1"
    source = dict(
        schema=policy,
        cohort=cohort,
        runtime_ref=market,
        definition_ref=strategy,
        initial_cash=100000,
        cost_policy=policy,
        opening_policy=policy,
        opening_clock="pre_open_v2",
    )
    if reused:
        source["passive_reference"] = reused[0]
        folder = inputs.root.parent / "service" / cohort
        folder.mkdir(parents=True, exist_ok=True)
        immutable(folder / "passive-verified.json", reused[1])
    grid_ref = inputs.save(cohort + "-grid", grids)
    formation = inputs.save(cohort + "-targets", dict(targets=grid_ref))
    return inputs.save(
        cohort + "-study",
        dict(
            schema="qr-formed-research-study-v1",
            task_id=spec["task_id"],
            lane="trend_following",
            formation_contract=policy,
            matrix_ref=inputs.save(cohort + "-matrix", matrix),
            strategy_ref=strategy,
            market_ref=market,
            formation_ref=formation,
            accounts=matrix,
            candidate_roles=groups[0],
            base_roles=groups[1],
            control_roles=groups[2],
            source_execution=source,
        ),
    )


def prepare_batch(client, inputs, spec, protocol_ref):
    """Freeze one independently reproducible study per cohort before dispatch."""
    packet_ref = spec["packet"]
    require(
        spec["formation_contract"] == "trend_stock_round_v1"
        and packet_ref["sha256"] == spec["source_sha256"],
        "stock_protocol_market_differs",
    )
    packet = inputs.resolve(packet_ref)
    groups = {k: spec[k] for k in ("candidate_roles", "control_roles", "base_roles")}
    controls = spec["controls"]
    require(
        set(controls) == set(groups["candidate_roles"])
        and set.union(set(), *(set(v) for v in controls.values())) == set(groups["control_roles"]),
        "stock_control_inventory_differs",
    )
    strategy = inputs.save(
        "strategy",
        dict(
            schema="dynamic_stock_formed_trend_v1",
            roles=spec["roles"],
            controls=controls,
            program=program_identity(),
            protocol_ref=protocol_ref,
            **groups,
        ),
    )
    studies, counts = {}, {}
    for cohort, (first, last) in spec["periods"].items():
        _, grids, dates = signals.prepare_cohort(
            packet,
            packet_ref,
            None,
            start=first,
            end=last,
            roles=spec["roles"],
            face_values=spec["face_values"],
            workers=2,
        )
        market = inputs.save(
            cohort + "-market",
            dict(start=first, end=last, sessions=dates, packet=packet_ref, face_values=spec["face_values"]),
        )
        counts[cohort] = len(dates)
        studies[cohort] = freeze_study(inputs, client, spec, cohort, market, strategy, grids)
    inputs.save("studies", studies)
    return studies, counts


def fund_batch(client, root, round_id, studies, session_counts):
    """Run the shared LPT submission path and read original and referenced stock books."""
    from quant_research_signal_runtime.dynamic_etf_round import funded_pipeline, account_results
    from .dynamic_etf_round import form_study, submit_study, verify_study, comparison_books
    from .dynamic_round_report import book, _books
    from .service_client import ServiceClient

    def folder(cohort):
        return root / "service" / cohort

    def prepare(cohort):
        return form_study(client, folder(cohort), studies[cohort], round_id + "-" + cohort)

    def submit(cohort, formed):
        return submit_study(client, folder(cohort), formed)

    def verify(cohort, submitted):
        with ServiceClient(client.release) as reader:
            return verify_study(reader, folder(cohort), studies[cohort], round_id + "-" + cohort, submitted)

    results = {}
    for cohort, receipt in funded_pipeline(
        studies, prepare, submit, verify, session_counts=session_counts, prepare_workers=2
    ):
        token = _books.set({})
        try:
            combined = comparison_books(folder(cohort), receipt)
            results[cohort] = account_results(combined, table_reader=book)
        finally:
            _books.reset(token)
    return results
