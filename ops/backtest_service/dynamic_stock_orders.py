"""Re-form stock targets from the frozen full source before native account sizing."""

from contextlib import ExitStack, contextmanager
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from threading import Condition
from multiprocessing import get_context
from quant_research_signal_runtime import resource_governor as governor
import inspect
import json
import time
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from quant_research.adapters.order_timing import stage
from quant_research_backtest_service.protocol import parse_json, require
from quant_research_signal_runtime import (
    dynamic_stock_execution as execution,
    dynamic_stock_round as signals,
)

from .admit_research_orders import immutable, store_for
from quant_research.core.experiment import canonical_hash
from .formed_research_orders import AXES, study_matrix


SUPPLEMENTS = ("action_adjudications_ref", "halt_adjudications_ref")


def supplement_packs(market, resolve, source_hashes):
    from hashlib import sha256

    packs = {}
    for key in SUPPLEMENTS:
        if key in market:
            ref = market[key]
            path = resolve(ref)
            data = path.read_bytes()
            require(ref == {"bytes": len(data), "sha256": sha256(data).hexdigest()}, "stock_supplement_differs")
            packs[key.removesuffix("_ref")] = parse_json(data)
            source_hashes[path] = ref["sha256"]
    return packs


def program_identity():
    return {
        module.__name__: execution.file_reference(Path(module.__file__)) for module in (signals, execution)
    }


def role_rules(protocol):
    controls = set(protocol["control_roles"])
    return {
        role: (
            dict(
                rule,
                control=rule.get("control", role in controls),
                prior_basis=rule.get("prior_basis", "previous_target"),
            )
            if "function" in rule
            else rule
        )
        for role, rule in protocol["roles"].items()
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


def blind_ledger_check(binary, source, market, rules, dates, parent, *, rebuild_membership=False):
    """Compare five normal accounts from cash, using the served executable and full source."""
    results = {}
    with signals.verified_packet(source, market["packet"]) as packet, TemporaryDirectory(dir=parent) as scratch:
        for world in ("normal", "u6", "u7"):
            folder = Path(scratch) / world
            folder.mkdir()
            packed = folder / "market.zip"
            shared, grids, projected = signals.prepare_cohort(
                packet, market["packet"], packed, start=dates[0], end=dates[-1],
                roles=rules, face_values=market["face_values"], world=world, **signals.board_scope(market),
                rebuild_membership=rebuild_membership and world != "normal",
            )
            bindings = [
                execution.account_binding(shared, "normal", target_rows(grids[r]), projected[0], projected[-1], rules[r]["slots"])
                for r in rules
            ]
            batch = folder / "bindings.json"
            immutable(batch, bindings)
            raw = parse_json(subprocess.check_output([
                binary, "inspect-stock-trend-batch", packed, batch, execution.file_reference(batch)["sha256"]
            ]))
            with ZipFile(packed) as archive:
                metadata = parse_json(archive.read("metadata.json"))
            ids = {s: i["ledger_id"] for s, i in zip(metadata["codes"], metadata["instruments"], strict=True)}
            days = dict(zip(projected, dates, strict=True))
            normalized = {}
            for role, orders, book in zip(rules, raw["orders"], raw["books"], strict=True):
                wire = [dict(o, trade_date=days[o["trade_date"]], ts_code=ids[o["ts_code"]]) for o in orders]
                fills = [(days[o["trade_date"]], ids[o["ts_code"]], o["requested_quantity"],
                          o["fill_quantity"], o["execution_price"], o["cash_after"], o["status"]) for o in book["orders"]]
                cash = [(days[e["trade_date"]], e["cash_cny"]) for e in book["daily_equity"]]
                positions = sorted((days[p["trade_date"]], ids[p["ts_code"]], p["position_after"])
                                   for p in book["positions"])
                normalized[role] = dict(orders=len(wire), position_rows=len(positions), cash_rows=len(cash),
                                        sha256=canonical_hash([wire, fills, cash, positions]))
            if world != "normal":
                require(normalized == results["normal"], "stock_blind_account_differs_" + world)
            results[world] = normalized
    require(any(r["orders"] and r["position_rows"] for r in results["normal"].values()),
            "stock_blind_account_inactive")
    return dict(start=dates[0], end=dates[-1], scenario="normal", worlds=results)


def verify_supplement_bindings(protocol, manifest):
    """Reconcile the consumed multi-role contract to each original trigger before funding."""
    name = protocol["supplement"]
    matched = [job for job in manifest["jobs"] if job["protocol"]["supplement"] == name]
    require(len(matched) == 1, "unknown_stock_supplement_job")
    job = matched[0]
    require(job["protocol"] == {k: v for k, v in protocol.items() if k != "supplement_manifest_ref"}
            and job["bindings"] == protocol["supplement_bindings"], "stock_supplement_manifest_differs")
    originals = {r["variant"]["supplement"]: r for r in manifest["requests"]}
    roles = []
    for label, mapping in job["bindings"].items():
        request = originals[label]
        variant = request["variant"]
        role, peer = request["role"], request["peer"]
        candidate, control = mapping[role], mapping[peer]
        require(variant["controls"][role] == [peer] and protocol["controls"][candidate] == [control],
                "stock_supplement_control_differs")
        rule = protocol["roles"][candidate].copy()
        if request.get("loo_day"):
            require(rule.get("override_day") == request["loo_day"] and rule.pop("override_role", None) == control,
                    "stock_supplement_override_differs")
            rule["override_role"] = peer
        require(rule == variant["roles"][role] and protocol["roles"][control] == variant["roles"][peer],
                "stock_supplement_rule_differs")
        roles.extend((candidate, control))
    require(len(roles) == len(set(roles)) and set(roles) == set(protocol["roles"]) - set(protocol["base_roles"]),
            "stock_supplement_roles_differ")


def form_stock_study(study, strategy, matrix, source_file, resolve, files, target, output, binary, timer, *,
                     report_passives=False):
    roles = strategy["roles"]
    functions = signals.stock_functions(roles)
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
    protocol = parse_json(resolve(strategy["protocol_ref"]).read_bytes())
    require(all(protocol.get(k) == market.get(k) for k in SUPPLEMENTS), "stock_supplement_protocol_differs")
    require(signals.board_scope(protocol) == signals.board_scope(market), "stock_boards_protocol_differs")
    source_hashes = {}
    if "supplement_bindings" in protocol:
        ref = protocol["supplement_manifest_ref"]
        path = resolve(ref)
        raw = path.read_bytes()
        from hashlib import sha256
        require(ref == dict(bytes=len(raw), sha256=sha256(raw).hexdigest()), "stock_supplement_manifest_bytes")
        verify_supplement_bindings(protocol, parse_json(raw))
        source_hashes[path] = ref["sha256"]
    packs = supplement_packs(market, resolve, source_hashes)
    files.update(source_hashes)
    if functions or any("function" in rule for rule in protocol.get("roles", {}).values()):
        cohort = source["cohort"]
        require(
            protocol["task_id"] == study["task_id"]
            and role_rules(protocol) == roles
            and protocol["controls"] == strategy["controls"]
            and all(protocol[k] == strategy[k] for k in ("candidate_roles", "base_roles", "control_roles"))
            and protocol["packet"] == market["packet"]
            and list(protocol["periods"][cohort]) == [market["start"], market["end"]]
            and protocol["face_values"] == market["face_values"]
            and protocol.get("excluded_symbol") == market.get("excluded_symbol"),
            "stock_signal_protocol_differs",
        )
    declared = parse_json(resolve(study["formation_ref"]).read_bytes())
    output.mkdir(parents=True, exist_ok=False)
    packed = output / "stock-market.zip"
    with ExitStack() as sources:
        with stage(timer, "order_signals"):
            packet = sources.enter_context(signals.verified_packet(resolve(market["packet"]), market["packet"], **packs))
            shared, grids, dates = signals.prepare_cohort(
                packet,
                market["packet"],
                packed,
                start=market["start"],
                end=market["end"],
                roles=roles,
                face_values=market["face_values"],
                workers=1,
                **signals.board_scope(market),
                excluded_symbol=market.get("excluded_symbol"),
            )
        require(
            parse_json(resolve(declared["targets"]).read_bytes()) == grids and dates == market["sessions"],
            "stock_formed_targets_differ",
        )
        blind_check = {}
        if protocol.get("blind_ledger_cohort") == source["cohort"] and not protocol.get("supplement"):
            with stage(timer, "stock_blind_ledgers"):
                blind_check["blind_ledger_check"] = blind_ledger_check(
                    binary, packet, market, {r: roles[r] for r in strategy["candidate_roles"]},
                    dates[:42], output, rebuild_membership=protocol.get("full_physical_prefixes", False),
                )

    passive = source.get("passive_reference")
    if passive:
        require(
            set(passive["roles"]) == groups[1]
            and all(roles[r].get("signal") in ("equal", "liquidity") for r in groups[1]),
            "stock_reference_role_differs",
        )
    selection = {}
    account_rows = study["accounts"]
    if report_passives:
        require(not passive and groups[1] and all(roles[r].get("signal") in ("equal", "liquidity") for r in groups[1]),
                "invalid_stock_engineering_account_selection")
        # The full frozen study and all independently re-formed target streams
        # have been checked above. Only these selected rows incur new accounts.
        matrix = [r for r in matrix if r["role"] not in groups[1]]
        account_rows = [r for r in account_rows if r["role"] not in groups[1]]
        selection["engineering_report_only_passives"] = sorted(groups[1])
    source_hashes[packet.source_path] = market["packet"]["sha256"]
    source_hashes.update({Path(inspect.getfile(fn)): roles[r]["source_sha256"] for r, fn in functions.items()})
    files.update(source_hashes)
    return form_stock_books(study, strategy, market, declared, grids, shared, dates, matrix, account_rows,
                            source_file, files, source_hashes, target, output, binary, timer, blind_check | selection)


def form_stock_books(study, strategy, market, declared, grids, shared, dates, matrix, account_rows,
                     source_file, files, source_hashes, target, output, binary, timer, checks):
    """Size the bound close targets in Rust and archive the native inputs, orders and formation."""
    roles = strategy["roles"]
    source = study["source_execution"]
    packed = output / "stock-market.zip"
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
    source_hashes[packed] = shared["sha256"]
    files.add(packed)
    for module in (signals, execution):
        files.add(Path(module.__file__))

    def save(name, value):
        path = output / name
        immutable(path, value)
        files.add(path)
        ref = execution.file_reference(path)
        source_hashes[path] = ref["sha256"]
        return ref

    bindings, rows = [], []
    for i, (row, account, orders) in enumerate(zip(account_rows, inputs, orders, strict=True)):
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
                **signals.board_scope(market),
                **checks,
            ),
            order_formation_build=execution.file_reference(binary)["sha256"],
        ),
    )
    with stage(timer, "order_input_archive"):
        objects = [
            target.stage_object(path, source_hashes.get(path) or execution.file_reference(path)["sha256"])
            for path in files
        ]
        target.register_objects(objects)
        sizes = {r["sha256"]: r["byte_size"] for r in objects}
        target.resolve_many(sizes, expected_sizes=sizes)
    return dict(study, accounts=bindings), proof, dates[-1], rows


def freeze_study(inputs, client, spec, cohort, market, strategy, grids, *, report_passives=False):
    """Use the same study/receipt layout consumed by funded_pipeline and batch delivery."""
    from .dynamic_etf_round import verified_passives

    groups = [spec[k] for k in ("candidate_roles", "base_roles", "control_roles")]
    frozen = inputs.root / (cohort + "-study.json")
    parent = (
        parse_json(frozen.read_bytes())["source_execution"].get("passive_reference")
        if frozen.exists()
        else spec.get("passive_references", {}).get(cohort)
    )
    reused = None if report_passives else verified_passives(
        client, inputs, parent, cohort, market, grids, groups[1], stock_roles=spec["roles"]
    )
    if spec.get("require_passive_reuse") and not reused:
        raise ValueError(f"Required stock passive origin failed admission for {cohort}")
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


def observe_world(prepare, observer, world_name, *args, **kwargs):
    """Bind a selector observer in private globals. Other client and service calls retain their own globals."""
    if observer is None:
        return prepare(*args, **kwargs)
    from copy import deepcopy
    from types import FunctionType
    from functools import wraps

    view = observer.world(world_name)

    def registered(configs):
        def wrap(role, fn):
            @wraps(fn)
            def select(**panels):
                snapshot = deepcopy(panels)
                view.observe_inputs(role, snapshot)
                selected = list(fn(**panels))
                view.observe_selection(role, snapshot, tuple(selected))
                return selected
            return select
        return {role: wrap(role, fn) for role, fn in signals.stock_functions(configs).items()}

    kernel = prepare.__wrapped__
    private = FunctionType(kernel.__code__, dict(kernel.__globals__, stock_functions=registered),
                           kernel.__name__, kernel.__defaults__, kernel.__closure__)
    private.__kwdefaults__ = kernel.__kwdefaults__
    result = signals._own_packet(private)(*args, **kwargs)
    view.verify_grid(deepcopy(result[1]), list(result[2]), dict(kwargs["factor_trace"]))
    return result


def _form_cohort(archive, folder, spec, cohort, audit_round, identity_observer=None):
    from .dynamic_etf_round import measured
    packet_ref = spec["packet"]
    first, last = spec["periods"][cohort]
    observer = identity_observer(archive, spec, cohort) if identity_observer else None
    prefixes, theory, factor_trace = {}, {}, {}
    physical = bool(spec.get("full_physical_prefixes") and not spec.get("supplement"))
    cutoff_factors = {} if physical else None
    _, grids, dates = measured(
        folder.parent,
        "formation/" + cohort + "/normal",
        observe_world, signals.prepare_cohort, observer, "normal",
        archive,
        packet_ref,
        None,
        start=first,
        end=last,
        roles=spec["roles"],
        face_values=spec["face_values"],
        workers=1,
        **signals.board_scope(spec), excluded_symbol=spec.get("excluded_symbol"),
        prefix_days=spec.get("prefix_days", {}).get(cohort, "all") if audit_round else (),
        audit=prefixes,
        theory=theory if audit_round else None,
        factor_trace=factor_trace, cutoff_factors=cutoff_factors,
    )
    if audit_round:
        for world in ("prefix", "u6", "u7"):
            transformed_factor = {}
            _, other, calendar = measured(
                folder.parent,
                "formation/" + cohort + "/" + world,
                observe_world, signals.prepare_cohort, observer, world,
                archive,
                packet_ref,
                None,
                start=first,
                end=last,
                roles=spec["roles"],
                face_values=spec["face_values"],
                workers=1,
                world=world,
                rebuild_membership=bool(spec.get("full_physical_prefixes")) and world in ("u6", "u7"),
                **signals.board_scope(spec), excluded_symbol=spec.get("excluded_symbol"),
                prefix_days="all" if physical else spec.get("prefix_days", {}).get(cohort, "all"),
                audit=prefixes if world == "prefix" else None,
                factor_trace=transformed_factor,
                physical_targets=grids if physical and world == "prefix" else None,
                expected_factors=cutoff_factors if physical and world == "prefix" else None,
            )
            if other != grids or calendar != dates or transformed_factor != factor_trace:
                raise ValueError(f"{cohort} stock targets differ in {world}")
            del other
        immutable(folder / (cohort + "-prefixes.json"), prefixes)
        immutable(folder / (cohort + "-theory.json"), theory)
        immutable(folder / (cohort + "-factor.json"), factor_trace)
        if physical and cutoff_factors:
            cutoffs = sorted(cutoff_factors)
            # Restart through the first complete cadence of the slowest
            # role, exercising prior-seat progression for every role.
            slow_step = max(rule["step"] for rule in spec["roles"].values())
            cutoff = dates[slow_step] if slow_step < len(dates) - 1 else cutoffs[-1]
            factor = {}
            _, truncated, _ = signals.prepare_cohort(
                archive, packet_ref, None, start=first, end=cutoff, roles=spec["roles"],
                face_values=spec["face_values"], workers=1, world="prefix", terminal_formation=True,
                **signals.board_scope(spec), excluded_symbol=spec.get("excluded_symbol"), factor_trace=factor,
            )
            for role, grid in grids.items():
                require(truncated[role] == {d: w for d, w in grid.items() if d <= cutoff},
                        "stock_truncated_targets_differ_" + cutoff)
            require(not factor_trace or factor["sha256"] == cutoff_factors[cutoff],
                    "stock_truncated_factor_differs_" + cutoff)
    immutable(folder / (cohort + "-grid.json"), grids)
    if observer is not None:
        from copy import deepcopy
        evidence = observer.finish(deepcopy(grids), list(dates))
        immutable(folder / (cohort + "-identity.json"), dict(
            protocol=canonical_hash(spec), program=program_identity(), build=spec["build_sha256"],
            cohort=cohort, grid=execution.file_reference(folder / (cohort + "-grid.json")),
            factor=execution.file_reference(folder / (cohort + "-factor.json")),
            dependencies=identity_observer.dependencies(), evidence=evidence))
    return dates


def verify_identity_proof(folder, spec, cohort, factory):
    proof = parse_json((folder / (cohort + "-identity.json")).read_bytes())
    expected = dict(protocol=canonical_hash(spec), program=program_identity(), build=spec["build_sha256"],
                    cohort=cohort, grid=execution.file_reference(folder / (cohort + "-grid.json")),
                    factor=execution.file_reference(folder / (cohort + "-factor.json")),
                    dependencies=factory.dependencies())
    if any(proof[k] != value for k, value in expected.items()):
        raise ValueError("Stale stock identity proof")
    factory.verify_evidence(proof["evidence"], spec, cohort)


def verify_identity_batch(inputs, client, spec, protocol_ref, studies, factory, index_ref):
    """Authenticate an already formed batch against its original immutable index."""
    folder = inputs.root
    require(client.settings["build_sha256"] == spec["build_sha256"] and program_identity() == spec["program"],
            "stock_identity_program_differs")
    refs = [protocol_ref, spec["packet"], *(spec[k] for k in SUPPLEMENTS if k in spec)]
    sizes = {ref["sha256"]: ref["bytes"] for ref in refs}
    sources = inputs.service.resolve_many(sizes, expected_sizes=sizes)
    protocol = parse_json(sources[protocol_ref["sha256"]].read_bytes())
    require(dict(protocol, roles=role_rules(protocol)) == dict(spec, roles=role_rules(spec)),
            "stock_identity_protocol_differs")
    if "face_values_ref" in spec:
        # The stock service consumes inline face values. The source pack that
        # attests those values belongs to the input resolver's archive.
        ref = spec["face_values_ref"]
        raw = inputs.resolve(ref).read_bytes()
        from hashlib import sha256
        require(ref == dict(bytes=len(raw), sha256=sha256(raw).hexdigest())
                and parse_json(raw)["face_values"] == spec["face_values"], "stock_identity_face_values_differ")
    signals.stock_functions(spec["roles"])
    path = folder / "identity-index.json"
    require(execution.file_reference(path) == index_ref, "stock_identity_index_differs")
    index = parse_json(path.read_bytes())
    require(index["protocol"] == protocol_ref and index["studies"] == studies
            and set(index["proofs"]) == set(studies) == set(spec["periods"]), "stock_identity_scope_differs")
    spec = dict(spec, roles=role_rules(spec))
    for cohort, proof in index["proofs"].items():
        require(execution.file_reference(folder / (cohort + "-identity.json")) == proof
                and execution.file_reference(folder / (cohort + "-study.json")) == studies[cohort],
                "stock_identity_evidence_differs")
        study = parse_json((folder / (cohort + "-study.json")).read_bytes())
        require(study["market_ref"] == execution.file_reference(folder / (cohort + "-market.json")),
                "stock_identity_market_differs")
        verify_identity_proof(folder, spec, cohort, factory)


def _initialize_reader(entries, scratch, identity_observer=None):
    governor.background_worker()
    cache = signals.PacketCache(scratch)
    cache.entries = entries
    cache.identity_observer = identity_observer
    signals._batch_cache.set(cache)


def _form_in_worker(packet, packs, folder, spec, cohort, audit_round):
    identity_observer = signals._batch_cache.get().identity_observer
    with signals.verified_packet(packet, spec["packet"], **packs) as archive:
        return _form_cohort(archive, folder, spec, cohort, audit_round, identity_observer)


@contextmanager
def stock_batch_cache():
    cache = signals._batch_cache.get()
    if cache is None:
        with signals.packet_cache() as cache:
            yield cache
    else:
        yield cache


def dispatch_capacity(root, stage, count, memory, ceiling):
    host = governor.sample_host()
    decision = governor.decide_workers(host, min(count, ceiling, 4), memory)
    available = host.avail_ram_bytes if host else 0
    reserve = max(6 * governor.GIB, decision["reserve_ram_bytes"])
    capacity = min(4, ceiling, count, decision["workers"], max(0, available - reserve) // memory)
    with (root / "worker-dispatch.jsonl").open("a", encoding="utf8") as stream:
        print(json.dumps(dict(**decision, stage=stage, capacity=capacity, reserved_bytes=reserve,
                              bytes_per_worker=memory)), file=stream)
    if host is None:
        raise RuntimeError("Available RAM telemetry unavailable for stock dispatch")
    return capacity


def wait_for_capacity(root, stage, memory):
    while not dispatch_capacity(root, stage, 1, memory, 1):
        time.sleep(1)


def prepare_batch(client, inputs, spec, protocol_ref, *, report_passives=False, identity_observer=None):
    """Freeze one independently reproducible study per cohort before dispatch."""
    packet_ref = spec["packet"]
    require(
        spec["formation_contract"] == "trend_stock_round_v1"
        and packet_ref["sha256"] == spec["source_sha256"],
        "stock_protocol_market_differs",
    )
    # A round-scoped cache reads the same immutable service object in both
    # phases. Standalone formation still accepts a caller-provided source.
    if signals._batch_cache.get() is not None and hasattr(inputs, "service"):
        sizes = {packet_ref["sha256"]: packet_ref["bytes"]}
        packet = inputs.service.resolve_many(sizes, expected_sizes=sizes)[packet_ref["sha256"]]
    else:
        packet = inputs.resolve(packet_ref)
    groups = {k: spec[k] for k in ("candidate_roles", "control_roles", "base_roles")}
    controls = spec["controls"]
    require(
        set(controls) == set(groups["candidate_roles"])
        and set.union(set(), *(set(v) for v in controls.values())) == set(groups["control_roles"]),
        "stock_control_inventory_differs",
    )
    spec = dict(spec, roles=role_rules(spec))
    functions = signals.stock_functions(spec["roles"])
    audit_round = bool(functions) or "signals" in spec or bool(spec.get("full_physical_prefixes"))

    if identity_observer and not (audit_round and spec.get("full_physical_prefixes") and not spec.get("supplement")):
        raise ValueError("Identity observer requires four worlds with physical prefixes")
    if identity_observer and (spec["build_sha256"] != client.settings["build_sha256"] or spec["program"] != program_identity()):
        raise ValueError("Stock observer program or native build differs")
    for role, fn in functions.items():
        ref = inputs.pin(Path(inspect.getfile(fn)))
        require(ref["sha256"] == spec["roles"][role]["source_sha256"], "stock_signal_source_differs")
    strategy = inputs.save(
        "strategy",
        dict(
            schema="dynamic_stock_formed_trend_v1",
            roles=spec["roles"],
            controls=controls,
            program=program_identity(),
            protocol_ref=protocol_ref,
            **({"prior_basis": "previous_target"} if functions else {}),
            **groups,
        ),
    )
    studies, counts = {}, {}
    packs = supplement_packs(spec, inputs.resolve, {})
    with ExitStack() as stack:
        cache = stack.enter_context(stock_batch_cache())
        archive = stack.enter_context(signals.verified_packet(packet, packet_ref, **packs))
        labels = sorted(spec["periods"], key=lambda c: archive.calendar.index(spec["periods"][c][1])
                        - archive.calendar.index(spec["periods"][c][0]), reverse=True)
        # Two chronological rings (normal and physical prefix), sliced signal
        # inputs and temporary numeric panels can coexist during a formation.
        width = len({row["entity_id"] for row in archive.intervals})
        lookback = 1 + max(rule["lookback"] for rule in spec["roles"].values())
        memory = (identity_observer.memory_bytes if identity_observer else 0) + max(governor.GIB, (governor.GIB // 2) + 4 * width * lookback * 9 * 8)
        workers = stack.enter_context(governor.governed_batch(inputs.root.parent, "prepare_batch", len(labels), memory))
        workers = max(1, dispatch_capacity(inputs.root.parent, "prepare_batch", len(labels), memory, workers))
        def form_serial():
            for cohort in labels:
                wait_for_capacity(inputs.root.parent, "prepare_batch", memory)
                yield cohort, _form_cohort(archive, inputs.root, spec, cohort, audit_round, identity_observer)

        def form_parallel():
            signals.prewarm_packet(archive, spec)
            with ProcessPoolExecutor(max_workers=workers, mp_context=get_context("spawn"),
                                     initializer=_initialize_reader, initargs=(cache.entries, cache.root, identity_observer)) as pool:
                pending = {}
                remaining = iter(labels)
                submitted = 0
                while submitted < len(labels) or pending:
                    while submitted < len(labels) and len(pending) < dispatch_capacity(
                        inputs.root.parent, "prepare_batch", len(labels)-submitted+len(pending), memory, workers
                    ):
                        c = next(remaining)
                        job = pool.submit(_form_in_worker, packet, packs, inputs.root, spec, c, audit_round)
                        pending[job] = c
                        submitted += 1
                    if not pending:
                        time.sleep(1)
                        continue
                    completed, _ = wait(pending, return_when=FIRST_COMPLETED)
                    for job in completed:
                        yield pending.pop(job), job.result()

        for cohort, dates in (form_parallel() if workers > 1 else form_serial()):
            first, last = spec["periods"][cohort]
            grids = parse_json((inputs.root / (cohort + "-grid.json")).read_bytes())
            market = inputs.save(
                cohort + "-market",
                dict(
                    start=first,
                    end=last,
                    sessions=dates,
                    **signals.board_scope(spec),
                    packet=packet_ref,
                    **{k: spec[k] for k in SUPPLEMENTS if k in spec},
                    face_values=spec["face_values"],
                    **({"excluded_symbol": spec["excluded_symbol"]} if spec.get("excluded_symbol") else {}),
                ),
            )
            counts[cohort] = len(dates)
            studies[cohort] = freeze_study(inputs, client, spec, cohort, market, strategy, grids, report_passives=report_passives)
    studies = {c: studies[c] for c in spec["periods"]}
    inputs.save("studies", studies)
    if identity_observer:
        proofs = {c: inputs.pin(inputs.root / (c + "-identity.json")) for c in studies}
        index = inputs.save("identity-index", dict(protocol=protocol_ref, studies=studies, proofs=proofs))
        verify_identity_batch(inputs, client, spec, protocol_ref, studies, identity_observer, index)
    return studies, counts


def fund_batch(client, root, round_id, studies, session_counts, *, prepare_study=None, read_comparison=None):
    """Run the shared LPT submission path and read original and referenced stock books."""
    from quant_research_signal_runtime.dynamic_etf_round import funded_pipeline, account_results
    from .dynamic_etf_round import form_study, submit_study, verify_study, comparison_books, measured
    from .dynamic_round_report import book, _books
    from .service_client import ServiceClient

    def folder(cohort):
        return root / "service" / cohort

    admission = Condition()
    active = 0
    native_active = False

    def prepare(cohort):
        nonlocal active
        with admission:
            while native_active or active >= dispatch_capacity(root, "fund_batch", len(studies), 2*governor.GIB, workers):
                admission.wait(timeout=1)
            active += 1
        try:
            return measured(root, "prepare/" + cohort, prepare_study or form_study,
                            client, folder(cohort), studies[cohort], round_id + "-" + cohort, store=store)
        finally:
            with admission:
                active -= 1
                admission.notify_all()

    def submit(cohort, formed):
        nonlocal native_active
        # One installed service replay may consume all four worker slots.
        # Finish admitted preparations and hold new ones until native verification ends.
        with admission:
            native_active = True
            while active:
                admission.wait()
        try:
            wait_for_capacity(root, "submit", 2 * governor.GIB)
            return measured(root, "submit/" + cohort, submit_study, client, folder(cohort), formed)
        except BaseException:
            release_native()
            raise

    def release_native():
        nonlocal native_active
        with admission:
            native_active = False
            admission.notify_all()

    def verify(cohort, submitted):
        try:
            with ServiceClient(client.release) as reader:
                return measured(
                    root, "wait_verify/" + cohort, verify_study, reader, folder(cohort), studies[cohort],
                    round_id + "-" + cohort, submitted)
        finally:
            release_native()

    def measure_account(account):
        values = account_results({"accounts": [account]}, table_reader=book)
        summary, _ = values[account["role"], account["scenario"]]
        orders = book(account, "orders")
        targets = book(account, "targets")
        summary.update(
            slippage=float(orders.slippage_cny.sum()),
            fills=int(orders.fill_quantity.ne(0).sum()),
            zero_quantity_seats=int((targets.target_weight.gt(0) & targets.requested_quantity.eq(0)).sum()),
            partial_fills=int(
                (
                    orders.fill_quantity.ne(0)
                    & orders.fill_quantity.abs().lt(orders.requested_quantity.abs())
                ).sum()
            ),
            unfilled_by_reason={
                str(k): int(v)
                for k, v in orders.loc[
                    orders.requested_quantity.ne(0) & orders.fill_quantity.eq(0), "reason"
                ]
                .value_counts()
                .items()
            },
        )
        return values

    results = {}
    with ExitStack() as stack:
        stack.enter_context(stock_batch_cache())
        store = store_for(client.settings)
        stack.enter_context(store.verified_cas_scope())
        workers = stack.enter_context(governor.governed_batch(root, "fund_batch", len(studies), 2 * governor.GIB))
        for cohort, receipt in funded_pipeline(
            studies, prepare, submit, verify, session_counts=session_counts, prepare_workers=workers
        ):
            combined = (read_comparison or comparison_books)(folder(cohort), receipt)
            accounts = {}
            for account in combined["accounts"]:
                token = _books.set({})
                try:
                    accounts.update(
                        measured(
                            root,
                            "read_books/" + cohort + "/" + account["role"] + "/" + account["scenario"],
                            measure_account,
                            account,
                        )
                    )
                finally:
                    _books.reset(token)
            results[cohort] = accounts
    return results
