"""Operator-side plan admission for registered historical comparisons and native engineering fixtures."""
import argparse
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory

if __package__:
    from .verify import client_source
else:
    from verify import client_source


def original_authority(settings, job):
    if settings.get('rust_engineering_root_identity'):
        from quant_research_backtest_service.protocol import receipt_authority
        return receipt_authority(settings, job=job)
    return {settings['key_id']: settings['public_key_hex']}


@lru_cache(maxsize=None)
def admission_helper(name):
    try:
        from quant_research_backtest_service import admission
    except ImportError as exc:
        if exc.name not in ("quant_research_backtest_service", "quant_research_backtest_service.admission"):
            raise
        # Existing retained releases predate the extracted helper.
        source = Path(__file__).resolve().parents[2] / "src/quant_research_backtest_service/admission.py"
        return run_path(str(source))[name]
    return getattr(admission, name)


def publish(directory, name, data):
    """Expose only complete bytes. Never replace an already approved plan."""
    try:
        admission_helper("publish_once")(directory / name, data)
    except FileExistsError as exc:
        raise ValueError("Conflicting plan under an existing immutable identity") from exc


def _trend_source_refs(runtime, definition):
    """List every direct CAS input before registering an optional eight-ETF plan."""
    from quant_research_signals.trend_spiral import SYMBOLS
    from quant_research_signals.trend_eight_universe import EIGHT_SYMBOLS

    sources = runtime.get('sources')
    if not isinstance(sources, dict) or set(sources) != {'quotes', 'events', 'calendar', 'event_proofs'}:
        raise ValueError('Trend source graph or comparison roles differ')
    symbols = definition.get('symbols')
    from quant_research_signal_runtime.trend_growth_sources import source_refs
    growth_refs = source_refs(runtime, definition)
    extension = runtime.get('eight_asset_extension')
    if symbols == list(SYMBOLS):
        if extension is not None:
            raise ValueError('Seven-ETF plan declares an unrelated eight-ETF source')
        return sources
    from quant_research_signal_runtime.trend_spiral import is_industry_pool
    expanded_pool = bool(growth_refs) or is_industry_pool(definition, runtime) or symbols == list(EIGHT_SYMBOLS)
    if not expanded_pool or not isinstance(extension, dict) or set(extension) != {
            'symbol', 'manifest_ref', 'old_prefix_quotes_ref', 'full_calendar_ref', 'sources'}:
        raise ValueError('Eight-ETF plan lacks its complete frozen source declaration')
    extra = extension['sources']
    if extension['symbol'] != '513500.SH' or not isinstance(extra, dict) or set(extra) != {
            'quotes', 'events', 'calendar', 'event_proofs'}:
        raise ValueError('Eight-ETF source asset or graph differs')
    return {**sources, 'eight_manifest': extension['manifest_ref'],
            'eight_old_prefix_quotes': extension['old_prefix_quotes_ref'],
            'eight_full_calendar': extension['full_calendar_ref'],
            **{'eight_' + key: ref for key, ref in extra.items()}, **growth_refs}


def _checked_trend_source_refs(runtime, definition, store, file_hash):
    sources = _trend_source_refs(runtime, definition)
    for label, ref in sources.items():
        if not isinstance(ref, dict) or set(ref) != {'sha256', 'bytes'}:
            raise ValueError(f'Trend {label} source reference differs')
        resolved = store.resolve(ref['sha256'])
        if resolved.stat().st_size != ref['bytes'] or file_hash(resolved) != ref['sha256']:
            raise ValueError(f'Trend {label} source bytes differ')
    return sources


def _prior_trend_plan(release, run_id, cohort, settings, store):
    from quant_research.core.experiment import canonical_hash
    from quant_research_backtest_service.jobs import MySQLJobs
    from quant_research_backtest_service.protocol import PlanRegistry, parse_json, verify_attestation_manifest

    release = release.resolve(strict=True)
    previous = parse_json((release / 'installation.json').read_bytes())
    trust = ('environment', 'store_prefix')
    if (any(previous[key] != settings[key] for key in trust)
            or Path(previous['archive_root']).resolve() != Path(settings['archive_root']).resolve()):
        raise ValueError('Trend reference release must share the protected queue, archive namespace')
    jobs = MySQLJobs(store, settings['environment'])
    source = jobs.get(run_id)
    if source is None or source['state'] != 'succeeded' or source['principal'] != 'research':
        raise ValueError('Trend reference run must have a committed signed result')
    config = parse_json((release / 'config.json').read_bytes())
    registry = PlanRegistry(config['plans'], plan_dir=release / 'plans')
    plan = registry.get(source['trial_id'], source['definition_sha256'], source['principal'])
    if (plan['runner'] != 'trend_round' or plan['lane'] != 'trend_following'
            or plan['execution']['cohort'] != cohort or canonical_hash(plan) != source['plan_sha256']
            or plan['build_sha256'] != previous['build_sha256'] or plan['disclosure'] != 'owner'):
        raise ValueError('Trend reference plan differs from the approved source cohort and release')
    verify_attestation_manifest(source['attestation'], original_authority(previous, source),
        environment=previous['environment'], trial_id=plan['trial_id'], task_id=plan['task_id'],
        lane=plan['lane'], definition_sha256=plan['definition_sha256'], plan_revision=plan['plan_revision'],
        expected_accounts=plan['accounts'], build_sha256=plan['build_sha256'], run_id=run_id,
        plan_sha256=source['plan_sha256'], audit_version='trend_round_observed_open_v1')
    return plan


def descriptor_rows(paths):
    for path in paths:
        files = sorted(path.rglob("*.json")) if path.is_dir() else [path]
        for file in files:
            document = json.loads(file.read_bytes())
            if not isinstance(document, dict):
                raise ValueError(f"Unexpected descriptor document in {file}")
            for row in document.get("rows", [document]):
                if "comparison_id" not in row or "state" not in row:
                    raise ValueError(f"Missing comparison identity or descriptor state in {file}")
                yield row


def indexed_rows(index_path, expected_digest):
    """Admit only the selected revision of each row in the frozen operator index."""
    raw = index_path.read_bytes()
    if sha256(raw).hexdigest() != expected_digest:
        raise ValueError("Operator-ready index digest differs")
    index = json.loads(raw)
    root = index_path.resolve().parent
    records = {}
    for cell in index["rows"]:
        if cell["state"] != "descriptor_ready":
            continue
        descriptor = cell["descriptor"]
        name = descriptor["file"]
        if name not in records:
            file = (root / name).resolve(strict=True)
            if not file.is_relative_to(root):
                raise ValueError("Indexed descriptor escapes the evidence directory")
            content = file.read_bytes()
            ref = index["descriptor_files"][name]
            if sha256(content).hexdigest() != ref["sha256"] or len(content) != ref["bytes"]:
                raise ValueError(f"Indexed descriptor changed: {name}")
            records[name] = json.loads(content)
        document = records[name]
        row = document if descriptor["row_index"] is None else document["rows"][descriptor["row_index"]]
        if any(row[key] != cell[key] for key in ("comparison_id", "candidate_id", "item_id", "run_id", "cohort", "state")):
            raise ValueError(f"Selected descriptor row differs from the index: {name}")
        yield row


def historical_process_environment(row, execution):
    """Bind a witnessed seed for a new run while preserving the historical evidence gap."""
    if "process_environment" in execution:
        return
    original = row.get("environment", {}).get("process", {})
    environment = {"PYTHONHASHSEED": original.get("python_hash_seed"), **original.get("numeric_threads", {})}
    execution["process_environment"] = environment
    ref = row.get("catalog_preflight_ref")
    if original or not isinstance(ref, dict):
        return
    try:
        raw = Path(ref["path"]).read_bytes()
        if sha256(raw).hexdigest() != ref["sha256"] or len(raw) != ref["bytes"]:
            return
        proof = json.loads(raw)
        observed = proof["observed_environment"]["process"]
        matrix = {(cell["role"], cell["scenario"], cell["original_computation_id"]) for cell in row["matrix"]}
        matched = {(cell["role"], cell["scenario"], cell["original_computation_id"]) for cell in proof["matched_roles"]}
        qualified = (proof["original_environment_recorded"] is False
                     and proof["credential_free"] is True and proof["home_free"] is True
                     and proof["funded_replays"] == 0 and not proof.get("provisional_catalog_ref")
                     and proof["catalog_ref"] == execution["archive_catalog_ref"]
                     and Path(proof["workspace"]).resolve() == Path(execution["workspace"]).resolve()
                     and proof["logical_roles"] == len(matrix) == len(matched) == len(proof["matched_roles"])
                     and matched == matrix and observed["python_hash_seed"] == "0"
                     and all(value is None for value in observed["numeric_threads"].values()))
    except (KeyError, OSError, TypeError, ValueError):
        return
    if qualified:
        execution["process_environment"] = {"PYTHONHASHSEED": "0"}
        execution["process_environment_preflight_ref"] = ref


def native_variant(template, trial_id, raw_definition, expected_sha, *, store, archive_bytes):
    """Prepare a single signal variant without substituting any account or market input."""
    from quant_research_backtest_service.listed_cash_runner import _accounts, _read_object, generate_native_signal
    from quant_research_backtest_service.markets.listed_cash_signal import _definition
    from quant_research_backtest_service.protocol import ACCOUNT_KEY, account_matrix, canonical_bytes, exact_fields, parse_json

    if (template["runner"] != "listed_cash_native" or template["lane"] != "listed_cash"
            or trial_id == template["trial_id"]):
        raise ValueError("A new trial and a registered native listed-cash template are required")
    if sha256(raw_definition).hexdigest() != expected_sha:
        raise ValueError("Submitted definition file digest differs")
    definition = parse_json(raw_definition)
    parameters = _definition(definition)
    definition_bytes = canonical_bytes(definition)
    definition_sha = sha256(definition_bytes).hexdigest()
    template_sha = template["definition_sha256"]
    originals = _accounts(template["execution"])
    matrix = [{key: row[key] for key in ACCOUNT_KEY} for row in originals]
    if (account_matrix(matrix, bare=True) != account_matrix(template["accounts"], bare=True)
            or any(row["role"] != "candidate" or row["signal_definition_sha256"] != template_sha
                   for row in originals)):
        raise ValueError("The template must be a single candidate signal with no Base, controls or mixed definitions")

    verified = []
    for row in originals:
        market = _read_object(row["input_ref"], store)
        exact_fields(market, ("schema", "signal_ref", "profile", "initial_cash", "sessions", "settlement_sessions",
                              "instruments", "quotes", "slippage", "dividends", "splits", "max_stale_sessions",
                              "account_id"), "invalid_listed_cash_input")
        signal = _read_object(market["signal_ref"], store)
        exact_fields(signal, ("schema", "definition_ref", "history_ref"), "invalid_native_signal_source")
        if market["schema"] != "qr-listed-cash-input-v1" or signal["schema"] != "qr-listed-cash-native-source-v1":
            raise ValueError("The template must have archived native signal inputs")
        old = _read_object(signal["definition_ref"], store)
        if sha256(canonical_bytes(old)).hexdigest() != template_sha:
            raise ValueError("The archived signal definition differs from the template")
        if _definition(old) == parameters:
            raise ValueError("The proposed definition has the same signal parameters as the template")
        history = _read_object(signal["history_ref"], store)
        generate_native_signal({"definition": definition, "history": history, "market": market})
        verified.append((row, market, signal))

    def archive_document(value):
        return archive_bytes(canonical_bytes(value))

    submitted_ref = archive_bytes(raw_definition)
    definition_ref = archive_bytes(definition_bytes)
    rows, inputs = [], []
    for (row, market, signal), role in zip(verified, matrix, strict=True):
        signal_ref = archive_document({**signal, "definition_ref": definition_ref})
        market_ref = archive_document({**market, "signal_ref": signal_ref})
        rows.append({**row, "input_ref": market_ref, "signal_definition_sha256": definition_sha})
        inputs.append({**role, "original_market_ref": row["input_ref"], "original_signal_ref": market["signal_ref"],
                       "original_definition_ref": signal["definition_ref"], "signal_history_ref": signal["history_ref"],
                       "variant_market_ref": market_ref, "variant_signal_ref": signal_ref})
    proof = archive_document({
        "schema": "qr-native-signal-variant-admission-v1", "trial_id": trial_id,
        "template_trial_id": template["trial_id"], "template_plan_ref": archive_document(template),
        "template_plan_revision": template["plan_revision"], "template_definition_sha256": template_sha,
        "submitted_definition_ref": submitted_ref, "definition_ref": definition_ref, "inputs": inputs,
    })
    ident = dict(trial_id=trial_id, task_id=template["task_id"], lane=template["lane"],
                 definition_sha256=definition_sha, plan_revision=proof["sha256"])
    return ident, {**template["execution"], "accounts": rows}, matrix, proof


def _capture_historical_cost_catalog(execution, destination):
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import file_hash, read_json
    from quant_research_backtest_service.historical_replay import _Accounts, _document
    from quant_research_backtest_service.historical_replay_catalog import (
        freeze_historical_catalog, observe_operator_lookups,
    )
    from quant_research_backtest_service.historical_readback import OriginalTables

    production = CentralStore()
    manifests = {}
    with observe_operator_lookups(production, execution.get('restored_source_refs')) as observed:
        originals = OriginalTables()
        workload = _Accounts(execution, destination.parent / 'attempt', original_tables=originals,
                             trend_original_engine_ref=execution.get('trend_original_engine_ref'))
        _document(execution['economic_review_ref'], workload.workspace)
        prepared = set()
        for name, original in workload.gold.items():
            key = workload.role_inputs[name]
            if key not in prepared:
                workload.by_name(name)
                prepared.add(key)
            account_id = original['account_id']
            if account_id in manifests:
                continue
            folder, _, _ = workload.original_manifest(name)
            manifests[account_id] = {'manifest_ref': {'path': str(folder / 'manifest.json'),
                                                      'sha256': original['manifest_sha256']}}
    if prior := execution.get('archive_catalog_ref'):
        path = Path(prior['path'])
        if file_hash(path) != prior['sha256'] or path.stat().st_size != prior['bytes']:
            raise ValueError('The original historical read-only catalog changed')
        observed.update(read_json(path)['objects'])
    freeze_historical_catalog(execution, list(manifests.values()), destination, store=production,
                              observed_digests=observed, source_graph=False, register_only=True)


def _historical_cost_catalog(execution, store, archive_bytes):
    import quant_research
    from quant_research_backtest_service.child import PROCESS_KEYS, _environment

    workspace = Path(__file__).resolve().parents[2]
    process = execution.get('process_environment', {'PYTHONHASHSEED': '0'})
    config = _environment(process, False, Path(quant_research.__file__).resolve().parents[1])
    env = {k: v for k, v in os.environ.items() if k not in PROCESS_KEYS}
    env.update(config)
    with TemporaryDirectory(prefix='qr-history-cost-catalog-') as scratch:
        destination = Path(scratch) / 'archive-catalog.json'
        program = ('import json,sys; from pathlib import Path; '
                   'from ops.backtest_service.admit import _capture_historical_cost_catalog; '
                   '_capture_historical_cost_catalog(json.load(sys.stdin), Path(sys.argv[1]))')
        subprocess.run([sys.executable, '-s', '-B', '-c', program, str(destination)],
                       cwd=workspace, env=env, input=json.dumps(execution), text=True, check=True)
        reference = archive_bytes(destination.read_bytes())
        return {**reference, 'path': str(store.resolve(reference['sha256']))}


def _missing_historical_contract_refs(execution):
    from quant_research.adapters.storage import file_hash, read_json

    catalog = execution['archive_catalog_ref']
    path = Path(catalog['path'])
    if file_hash(path) != catalog['sha256'] or path.stat().st_size != catalog['bytes']:
        raise ValueError('The original historical read-only catalog changed')
    objects = read_json(path)['objects']
    workspace = Path(execution['workspace'])
    return any(ref['sha256'] not in objects and not (workspace / ref['path']).is_file()
               for key in ('plan_ref', 'workload_ref', 'result_ref', 'economic_review_ref', 'request_ref', 'mandate_ref')
               if (ref := execution.get(key)))


def _restore_controlled_trend_code(execution):
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import file_hash
    from quant_research.markets import trend_account
    from quant_research_backtest_service.historical_replay import _document, SCHEMA
    from quant_research_backtest_service.historical_replay_catalog import observe_operator_lookups
    from quant_research_backtest_service.historical_replay_trend import CONTROLLED_ENGINE
    from quant_research_backtest_service.historical_trend_packet_code import declared_trend_code, freeze_trend_code

    if execution['schema'] != SCHEMA:
        return
    production = CentralStore()
    workspace = Path(execution['workspace'])
    with observe_operator_lookups(production, execution.get('restored_source_refs')):
        bundle = _document(execution['request_ref'], workspace)
        packet_ref = bundle['providers']['candidate']['config'].get('packet_ref')
        if not packet_ref:
            return
        packet = _document(packet_ref, workspace)
    engine = packet.get('engine')
    if engine != {'module': trend_account.__name__, 'sha256': CONTROLLED_ENGINE}:
        return
    source = production.resolve(CONTROLLED_ENGINE)
    if file_hash(source) != CONTROLLED_ENGINE:
        raise ValueError('The original trend engine bytes changed')
    execution['trend_original_engine_ref'] = {'path': str(source), 'sha256': CONTROLLED_ENGINE,
                                              'bytes': source.stat().st_size}
    graph = declared_trend_code(packet['cohorts'][execution['cohort']])
    execution['trend_signal_code_refs'] = {**execution.get('trend_signal_code_refs', {}),
                                           **freeze_trend_code(graph, production)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("release", type=Path)
    subs = parser.add_subparsers(dest="action", required=True)
    history = subs.add_parser("history")
    source = history.add_mutually_exclusive_group(required=True)
    source.add_argument("--descriptors", type=Path, nargs="+",
                         help="Operator-verified descriptor files or directories of such files")
    source.add_argument("--index", type=Path, help="Frozen operator-ready index with selected descriptor revisions")
    history.add_argument("--index-sha256")
    history.add_argument("--scope", type=Path, required=True)
    history.add_argument("--scope-sha256", required=True)
    history.add_argument("--supplement", type=Path)
    history.add_argument("--supplement-sha256")
    history.add_argument("--item")
    history.add_argument("--cohort")
    history.add_argument("--verified-cache", action="store_true",
                         help="Reuse accounts already sealed and signed by this installed build and environment")
    history.add_argument("--retiring-results", type=Path, help="Operator-verified historical original-result source mapping")
    history.add_argument("--retiring-results-sha256", help="Expected digest of that operator source mapping")
    aer = subs.add_parser("aer-reconstruction", help="Bind source formations to the original registered ETF markets")
    aer.add_argument("--market-release", required=True, type=Path)
    aer.add_argument("--formation-run", required=True, type=Path)
    aer.add_argument("--formation-sha256", required=True)
    aer.add_argument("--task-id", required=True)
    fire53 = subs.add_parser("fire53-reconstruction", help="Admit the three exact and five first FIRE53 cash starts")
    fire53.add_argument("--source-proof", type=Path, required=True)
    fire53.add_argument("--source-proof-sha256", required=True)
    fire53.add_argument("--original-descriptors", type=Path, nargs=3, required=True)
    fire53.add_argument("--original-descriptor-sha256", nargs=3, required=True)
    fire53.add_argument("--new-descriptors", type=Path, required=True)
    fire53.add_argument("--new-descriptors-sha256", required=True)
    fire_cost = subs.add_parser("fire-cash-start-cost", aliases=["fire-reserve-cost"],
                               help="Reprice an issued FIRE cash-start plan")
    fire_cost.add_argument("--prior-release", required=True, type=Path)
    fire_cost.add_argument("--prior-run", required=True)
    fire_cost.add_argument("--trial-id", required=True)
    fire_cost.add_argument("--historical-exact-baseline", action="store_true",
                           help="Use a signed original-contract historical FIRE result as the baseline")
    fire_cost.add_argument("--refresh-original-catalog", action="store_true",
                           help="Freeze a supplemented read-only catalog for a historical FIRE re-admission")
    legacy_trend_cost = subs.add_parser("trend-historical-cost", help="Reprice a signed T43 or TREND58 original cohort")
    legacy_trend_cost.add_argument("--prior-release", required=True, type=Path)
    legacy_trend_cost.add_argument("--prior-run", required=True)
    legacy_trend_cost.add_argument("--trial-id", required=True)
    same_cost = subs.add_parser("historical-same-cost", help="Recompute an original cost contract from signed historical accounts")
    same_cost.add_argument("--prior-release", required=True, type=Path)
    same_cost.add_argument("--prior-run", required=True)
    same_cost.add_argument("--trial-id", required=True)
    original_cost = subs.add_parser('historical-original-cost', help='Generate the first signed exact baseline of an approved historical plan')
    original_cost.add_argument('--prior-release', type=Path, required=True)
    original_cost.add_argument('--prior-trial', required=True)
    original_cost.add_argument('--definition-sha256', required=True)
    original_cost.add_argument('--trial-id', required=True)
    original_cost.add_argument('--central-inventory', type=Path, required=True)
    original_cost.add_argument('--central-inventory-sha256', required=True)
    for label in ("t43", "trend58"):
        trend = subs.add_parser(label + "-reconstruction",
                                help=f"Bind the original eight {label.upper()} comparisons to fresh Base scans")
        trend.add_argument("--market-release", required=True, type=Path)
        trend.add_argument("--scan-proof", required=True, type=Path)
        trend.add_argument("--scan-proof-sha256", required=True)
    fixtures = subs.add_parser("native")
    fixtures.add_argument("--drafts", type=Path, required=True)
    fixtures.add_argument("--trial-id", required=True)
    fixtures.add_argument("--task-id", required=True)
    variant = subs.add_parser("native-variant", help="Admit a signal definition on an approved native market template")
    variant.add_argument("--template-trial-id", required=True)
    variant.add_argument("--template-definition-sha256", required=True)
    variant.add_argument("--trial-id", required=True)
    variant.add_argument("--definition", type=Path, required=True)
    variant.add_argument("--definition-sha256", required=True, help="SHA-256 of the submitted definition file bytes")
    dividend = subs.add_parser("dividend-core-satellite", help="Admit the frozen two-ETF dividend study")
    dividend.add_argument("--definition", type=Path, required=True)
    dividend.add_argument("--definition-sha256", required=True)
    dividend.add_argument("--source-root", type=Path, required=True)
    dividend.add_argument("--warmup-file", type=Path, required=True)
    search = subs.add_parser("dividend-search", help="Admit a reviewed mixed-dividend search batch")
    search.add_argument("--definition", type=Path, required=True)
    search.add_argument("--definition-sha256", required=True)
    search.add_argument("--freeze", type=Path, required=True)
    trend_round = subs.add_parser("trend-round", help="Admit a source-formed trend comparison on one cohort")
    trend_round.add_argument("--runtime", type=Path, required=True)
    trend_round.add_argument("--runtime-sha256", required=True)
    trend_round.add_argument("--definition", type=Path, required=True)
    trend_round.add_argument("--definition-sha256", required=True)
    trend_round.add_argument("--candidate", required=True)
    trend_round.add_argument("--cohort", required=True)
    trend_round.add_argument("--trial-id", required=True)
    trend_round.add_argument("--task-id", required=True)
    trend_round.add_argument("--live-daily-cost", action="store_true",
                             help="Use the frozen 25/50 bps daily proxy instead of the historical contract")
    trend_round.add_argument("--minimum-rebalance-notional", type=int, choices=(1000, 2000))
    trend_round.add_argument("--reference-run", help="Optional same-cohort succeeded trend-round run ID")
    trend_round.add_argument("--reference-release", type=Path, help="Retained service installation for a prior build")
    first = subs.add_parser("dividend-first-round", help="Replay the frozen original mixed dividend study")
    first.add_argument("--request", required=True, type=Path)
    args = parser.parse_args()
    root = args.release.resolve(strict=True)
    settings = json.loads((root / "installation.json").read_bytes())
    source = (Path(__file__).resolve().parents[2] / "src" if settings.get("rust_engineering_root_identity")
              else client_source(root, settings.get("client_release")))
    sys.path.insert(0, str(source))
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import file_hash
    from quant_research.core.experiment import canonical_hash
    from quant_research_backtest_service.protocol import PlanRegistry, canonical_bytes, parse_json, plan_filename, token
    store = CentralStore(prefix=settings["store_prefix"], archive_root=settings["archive_root"])
    directory = root / "plans"
    def register(ident, execution, matrix, runner, *, principals=("research",), disclosure="owner"):
        plan = dict(schema="qr-backtest-plan-v1", **ident, build_sha256=settings["build_sha256"],
                    principals=list(principals), runner=runner, execution=execution, accounts=matrix,
                    disclosure=disclosure)
        PlanRegistry([plan])
        publish(directory, plan_filename(ident["trial_id"], ident["definition_sha256"]), canonical_bytes(plan))
        return ident

    def archive_bytes(raw):
        return admission_helper("archive_approved_bytes")(store, raw)

    results = []
    if args.action == 'historical-original-cost':
        from quant_research_backtest_service.historical_replay import LEGACY_SCHEMA, SCHEMA

        previous = args.prior_release.resolve(strict=True)
        old_settings = parse_json((previous / 'installation.json').read_bytes())
        if (settings['environment'] != 'engineering' or old_settings['environment'] != 'engineering'
                or previous.parent != root.parent or args.prior_trial == args.trial_id
                or not token(args.trial_id) or file_hash(args.central_inventory) != args.central_inventory_sha256):
            raise ValueError('Historical baseline request leaves the frozen engineering scope')
        plan = PlanRegistry([], plan_dir=previous / 'plans').get(args.prior_trial, args.definition_sha256, 'research')
        execution = dict(plan['execution'])
        if (plan['runner'] != 'historical' or plan['build_sha256'] != old_settings['build_sha256']
                or execution['schema'] not in (SCHEMA, LEGACY_SCHEMA)):
            raise ValueError('A previously approved original-contract historical plan is required')
        inventory = parse_json(args.central_inventory.read_bytes())
        matches = [row for task in inventory['tasks'] if task['task_id'] == plan['task_id']
                   and task['lane'] == plan['lane'] and task['state'] == 'completed'
                   for row in task['registered_results'] if row['comparison_id'] == args.prior_trial]
        if len(matches) != 1 or not any(ref['result_ref']
                and ref['result_ref']['sha256'] == execution['result_ref']['sha256']
                for ref in matches[0]['public_references']):
            raise ValueError('The original result is not the frozen current central delivery')
        execution.pop('verified_reuse', None)
        if plan['lane'] == 'trend_following':
            _restore_controlled_trend_code(execution)
        if 'archive_catalog_ref' not in execution or _missing_historical_contract_refs(execution):
            execution['live_cost_catalog_ref'] = _historical_cost_catalog(execution, store, archive_bytes)
        identifier = {**{key: plan[key] for key in ('task_id', 'lane', 'definition_sha256')},
                      'trial_id': args.trial_id, 'plan_revision': canonical_hash(execution)}
        results.append(register(identifier, execution, plan['accounts'], 'historical'))
    elif args.action in ("fire-cash-start-cost", "fire-reserve-cost", "trend-historical-cost", "historical-same-cost"):
        from quant_research_backtest_service.historical_fire53 import FIRE_LIVE_DAILY_COST, SCHEMA as FIRE53_SCHEMA
        from quant_research_backtest_service.historical_fire_reserve import FRESH_SCHEMA
        from quant_research_backtest_service.historical_replay import LEGACY_SCHEMA, SCHEMA
        from quant_research_backtest_service.jobs import MySQLJobs
        from quant_research_backtest_service.protocol import run_id_valid, verify_attestation_manifest
        from quant_research_backtest_service.trend_round import LIVE_DAILY_COST

        trend_historical = args.action == 'trend-historical-cost'
        same_terms = args.action == 'historical-same-cost'
        exact_fire = not (trend_historical or same_terms) and args.historical_exact_baseline
        if not (trend_historical or same_terms) and args.refresh_original_catalog and not exact_fire:
            parser.error('A refreshed source catalog requires the historical exact baseline')

        prior_release = args.prior_release.resolve(strict=True)
        if (not run_id_valid(args.prior_run) or not token(args.trial_id)
                or settings['environment'] != 'engineering'):
            raise ValueError('Invalid historical execution-cost study scope')
        prior = parse_json((prior_release / 'installation.json').read_bytes())
        old_store = CentralStore(prefix=prior['store_prefix'], archive_root=prior['archive_root'])
        job = MySQLJobs(old_store, prior['environment']).get(args.prior_run)
        if (prior['environment'] != 'engineering' or not job or job['state'] != 'succeeded'
                or not job['attestation'] or job['trial_id'] == args.trial_id):
            raise ValueError('Cost baseline is not a distinct issued engineering trial')
        old_plan = PlanRegistry([], plan_dir=prior_release / 'plans').get(
            job['trial_id'], job['definition_sha256'], 'research')
        schemas = ({'historical': (SCHEMA, LEGACY_SCHEMA)} if exact_fire else
                   {'fire_reserve_reconstruction': (FRESH_SCHEMA,), 'fire53_reconstruction': (FIRE53_SCHEMA,)})
        schema = old_plan['execution'].get('schema')
        if trend_historical:
            from quant_research_backtest_service.t43_reconstruction import CLASSIC, DEFINITIONS, ITEM

            item = old_plan['execution'].get('item', ITEM)
            native_trend = (old_plan['runner'] == 'historical' and schema in (SCHEMA, LEGACY_SCHEMA)
                            and 'archive_catalog_ref' in old_plan['execution'])
            source_reconstruction = (old_plan['runner'] == 't43_reconstruction' and schema == LEGACY_SCHEMA
                                     and old_plan['execution'].get('t43_opening_policy') == CLASSIC
                                     and item in DEFINITIONS and DEFINITIONS[item] == old_plan['definition_sha256'])
            eligible = old_plan['lane'] == 'trend_following' and (native_trend or source_reconstruction)
        elif same_terms:
            eligible = (old_plan['lane'] in ('adaptive_etf_rotation', 'financial_sector_tactical_allocation',
                                            'equity_market_neutral') and old_plan['runner'] == 'historical'
                        and schema in (SCHEMA, LEGACY_SCHEMA) and 'archive_catalog_ref' in old_plan['execution'])
        else:
            eligible = old_plan['lane'] == 'bank_fire_cashflow' and schema in schemas.get(old_plan['runner'], ())
        if not eligible or 'cost_policy' in old_plan['execution'] or canonical_hash(old_plan) != job['plan_sha256']:
            raise ValueError('Cost baseline is outside the selected historical contract')
        baseline = verify_attestation_manifest(
            job['attestation'], original_authority(prior, job),
            environment=prior['environment'], trial_id=job['trial_id'], task_id=old_plan['task_id'],
            lane=old_plan['lane'], definition_sha256=old_plan['definition_sha256'],
            plan_revision=old_plan['plan_revision'], expected_accounts=old_plan['accounts'],
            build_sha256=prior['build_sha256'], run_id=args.prior_run, plan_sha256=job['plan_sha256'],
            audit_version='historical_exact_native_v1' if exact_fire or trend_historical or same_terms else schema,
        )
        execution = dict(old_plan['execution'])
        new_runner = old_plan['runner']
        if exact_fire or trend_historical:
            execution.pop('verified_reuse', None)
            if exact_fire and (args.refresh_original_catalog
                               or not {'archive_catalog_ref', 'live_cost_catalog_ref'}.intersection(execution)):
                execution['live_cost_catalog_ref'] = _historical_cost_catalog(execution, store, archive_bytes)
            if trend_historical and native_trend and _missing_historical_contract_refs(execution):
                _restore_controlled_trend_code(execution)
                execution['live_cost_catalog_ref'] = _historical_cost_catalog(execution, store, archive_bytes)
            execution.update(baseline_run_id=args.prior_run, baseline_plan_sha256=job['plan_sha256'],
                             baseline_artifact_sha256=baseline['artifact_ref']['sha256'])
            if trend_historical:
                new_runner = 'trend_historical_native_cost' if native_trend else 'trend_historical_cost'
            else:
                new_runner = 'fire_historical_cost'
        if same_terms:
            execution.pop('verified_reuse', None)
            if _missing_historical_contract_refs(execution):
                execution['live_cost_catalog_ref'] = _historical_cost_catalog(execution, store, archive_bytes)
        else:
            execution['cost_policy'] = LIVE_DAILY_COST if trend_historical else FIRE_LIVE_DAILY_COST
        ident = {'trial_id': args.trial_id, 'task_id': old_plan['task_id'], 'lane': old_plan['lane'],
                 'definition_sha256': old_plan['definition_sha256'], 'plan_revision': canonical_hash(execution)}
        results.append(register(ident, execution, old_plan['accounts'], new_runner))
    elif args.action == "trend-round":
        from quant_research_backtest_service.protocol import run_id_valid
        from quant_research_backtest_service.trend_round import COHORTS, LIVE_DAILY_COST, matrix, suite_roles
        from quant_research_backtest_service.trend_opening_policy import POLICY
        if settings["environment"] != "engineering" or args.cohort not in COHORTS:
            raise ValueError("Trend round requires an admitted engineering cohort")
        if not token(args.trial_id) or not token(args.task_id) or not token(args.candidate):
            raise ValueError("Invalid trend trial, task or candidate identity")
        if args.reference_run is not None and not run_id_valid(args.reference_run):
            raise ValueError("Invalid trend reference run ID")
        if args.reference_release is not None and args.reference_run is None:
            raise ValueError("A trend reference release requires its run ID")
        if args.live_daily_cost and args.reference_run is not None:
            raise ValueError("The live daily cost comparison must recompute accounts")
        if args.minimum_rebalance_notional is not None and not args.live_daily_cost:
            raise ValueError("An order-floor trial requires the live daily execution-cost policy")
        runtime_raw, definition_raw = args.runtime.read_bytes(), args.definition.read_bytes()
        if (sha256(runtime_raw).hexdigest() != args.runtime_sha256
                or sha256(definition_raw).hexdigest() != args.definition_sha256):
            raise ValueError("Trend runtime or definition digest differs")
        runtime, definition = parse_json(runtime_raw), parse_json(definition_raw)
        sources = _checked_trend_source_refs(runtime, definition, store, file_hash)
        suite_roles(definition, args.candidate)
        execution = {"schema": "trend_round_v1", "runtime_ref": archive_bytes(runtime_raw),
                     "definition_ref": archive_bytes(definition_raw), "cohort": args.cohort,
                     "candidate": args.candidate, "initial_cash": 100000, "opening_policy": POLICY}
        if args.live_daily_cost:
            execution["cost_policy"] = LIVE_DAILY_COST
        if args.minimum_rebalance_notional is not None:
            execution["minimum_rebalance_notional"] = args.minimum_rebalance_notional
        if args.reference_run is not None:
            execution["reference_run"] = args.reference_run
        if args.reference_release is not None:
            prior = _prior_trend_plan(args.reference_release, args.reference_run, args.cohort, settings, store)
            execution['reference_plan_ref'] = archive_bytes(canonical_bytes(prior))
        ident = {"trial_id": args.trial_id, "task_id": args.task_id, "lane": "trend_following",
                 "definition_sha256": args.definition_sha256, "plan_revision": canonical_hash(execution)}
        for path in directory.glob("*.json"):
            prior = parse_json(path.read_bytes())
            if prior["trial_id"] == args.trial_id and (prior["definition_sha256"] != args.definition_sha256
                                                      or prior["plan_revision"] != ident["plan_revision"]):
                raise ValueError("Trend trial already identifies another frozen contract")
        results.append(register(ident, execution, matrix(execution, definition), "trend_round"))
    elif args.action == "history":
        result_bindings = None
        if args.retiring_results is not None:
            if not args.retiring_results_sha256:
                parser.error("--retiring-results requires --retiring-results-sha256")
            if __package__:
                from .retire_results import Bindings, SOURCES, pinned_file
            else:
                from retire_results import Bindings, SOURCES, pinned_file
            result_bindings = Bindings(pinned_file(args.retiring_results, args.retiring_results_sha256, SOURCES),
                                       CentralStore())
        elif args.retiring_results_sha256:
            parser.error("--retiring-results-sha256 requires --retiring-results")
        if file_hash(args.scope) != args.scope_sha256:
            raise ValueError("Historical scope digest differs")
        scope = json.loads(args.scope.read_bytes())
        definitions = scope["definitions"] + scope["partial"]
        if args.supplement:
            if file_hash(args.supplement) != args.supplement_sha256:
                raise ValueError("Partial history scope differs")
            definitions += json.loads(args.supplement.read_bytes())["partial"]
        cells = {c["comparison_id"]: c for d in definitions for c in d["periods"]}
        rows = indexed_rows(args.index, args.index_sha256) if args.index else descriptor_rows(args.descriptors)
        for row in rows:
            cid = row["comparison_id"]
            if (row["state"] != "descriptor_ready" or cid not in cells or
                    (args.item and row["item_id"] != args.item) or (args.cohort and row["cohort"] != args.cohort)):
                continue
            cell = cells[cid]
            for key in ("candidate_id","item_id","lane","run_id","cohort","start","end","initial_cash"):
                if cell[key] != row[key]:
                    raise ValueError(f"Historical descriptor differs from frozen scope for {key}")
            execution = dict(row["execution"])
            if any(execution[key] != row[key] for key in ("comparison_id", "cohort", "run_id")):
                raise ValueError("Historical execution capsule identifies a different comparison")
            # Some original catalogue entries preserve only the content digest and path.
            if any(execution[key]["sha256"] != cell[key]["sha256"] or
                   ("bytes" in cell[key] and execution[key]["bytes"] != cell[key]["bytes"])
                   for key in ("plan_ref","workload_ref","result_ref","economic_review_ref")):
                raise ValueError("Recovered historical input digest differs from the registered scope")
            if row.get("preflight_missing"):
                raise ValueError("Incomplete execution descriptor")
            # The old research index namespaces some digests as "legacy:<SHA256>".
            # Its original spelling remains in the pinned census and execution plan.
            definition_digest = row["candidate_id"].removeprefix("legacy:")
            ident = dict(trial_id=cid, task_id=row["run_id"], lane=row["lane"], definition_sha256=definition_digest,
                         plan_revision=row["plan_ref"]["sha256"])
            matrix = [{k:r[k] for k in ("role","cohort","scenario")} for r in row["matrix"]]
            historical_process_environment(row, execution)
            if result_bindings is not None:
                execution = result_bindings.augment({**ident, "execution": execution})
            if "verified_reuse" in execution:
                raise ValueError("Historical cache trust must come from the installed service")
            if args.verified_cache:
                from quant_research_backtest_service.historical_replay_cache import cache_configuration

                cached = cache_configuration(settings["archive_root"], settings["work_root"], settings["environment"],
                                             settings["build_sha256"], settings["key_id"], settings["public_key_hex"],
                                             store_prefix=settings["store_prefix"])
                Path(cached["root"]).mkdir(parents=True, exist_ok=True)
                execution["verified_reuse"] = cached
            results.append(register(ident, execution, matrix, "historical"))
    elif args.action == "aer-reconstruction":
        from quant_research_backtest_service.aer_reconstruction import DEFINITIONS, SCENARIOS, load_inputs, pinned
        raw = args.formation_run.read_bytes()
        if sha256(raw).hexdigest() != args.formation_sha256:
            raise ValueError("ETF formation batch digest differs")
        templates = {}
        for path in (args.market_release / "plans").glob("*.json"):
            template = parse_json(path.read_bytes())
            if (template["runner"] == "historical" and template["lane"] == "adaptive_etf_rotation"
                    and template["definition_sha256"] in DEFINITIONS.values()
                    and template["task_id"] == "research-period-aer-20261006"):
                key = template["definition_sha256"], template["execution"]["cohort"]
                if key in templates:
                    raise ValueError("Ambiguous historical ETF market template")
                templates[key] = path
        run = parse_json(raw)
        if run["schema"] != "aer_historical_reconstruction_run_v1":
            raise ValueError("Unexpected ETF formation contract")
        for ref in run["cells"]:
            formation = parse_json(pinned(ref).read_bytes())
            item, cohort = formation["item"], formation["cohort"]
            ident = DEFINITIONS[item]
            original = (ident, cohort) in templates
            template = templates[ident if original else DEFINITIONS["AER235-02-R2"], cohort]
            market = archive_bytes(template.read_bytes())
            execution = dict(schema="aer_reconstruction_v1", item=item, cohort=cohort, original_comparison=original,
                             formation_ref=ref, market_plan_ref={**market, "path": str(store.resolve(market["sha256"]))})
            load_inputs(execution)
            matrix = [dict(role=role, cohort=cohort, scenario=scenario) for role in formation["roles"] for scenario in SCENARIOS]
            results.append(register(dict(trial_id=f"{args.task_id}:{item}:{cohort}", task_id=args.task_id,
                                         lane="adaptive_etf_rotation", definition_sha256=ident,
                                         plan_revision=canonical_hash(execution)), execution, matrix, "aer_reconstruction"))
    elif args.action == "fire53-reconstruction":
        from quant_research_backtest_service.historical_fire53 import (
            DEFINITION, ITEM, LANE, NEW_COHORTS, ORIGINAL_TASK, ORIGINAL_TRIALS, TASK, load_new,
        )
        from quant_research_backtest_service.historical_replay import _Accounts, logical_account
        from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope

        if settings["store_prefix"] != "qr_bt_eng_fire53_salvage_":
            raise ValueError("FIRE53 historical cash starts require the approved engineering queue")
        source_raw = args.source_proof.read_bytes()
        new_raw = args.new_descriptors.read_bytes()
        if (sha256(source_raw).hexdigest() != args.source_proof_sha256
                or sha256(new_raw).hexdigest() != args.new_descriptors_sha256):
            raise ValueError("FIRE53 frozen source or first-cohort evidence changed")
        source_archive = archive_bytes(source_raw)
        source = {**source_archive, "path": str(store.resolve(source_archive["sha256"]))}
        original_bytes = [path.read_bytes() for path in args.original_descriptors]
        if [sha256(raw).hexdigest() for raw in original_bytes] != args.original_descriptor_sha256:
            raise ValueError("FIRE53 original execution descriptors changed")
        rows = [parse_json(raw) for raw in original_bytes]
        new = parse_json(new_raw)
        plans = {row["cohort"]: row for row in rows}
        if set(plans) != set(ORIGINAL_TRIALS) or set(new) != NEW_COHORTS:
            raise ValueError("FIRE53 requires exactly seven annual cohorts and the continuous account")
        originals = {}
        for cohort, row in plans.items():
            execution = {**row["execution"], "independent_signal_source_ref": source}
            trial = ORIGINAL_TRIALS[cohort]
            if (row["state"] != "descriptor_ready" or row.get("preflight_missing") or not all(
                    row[key] == value for key, value in {"run_id": ORIGINAL_TASK, "comparison_id": trial,
                        "lane": LANE, "candidate_id": DEFINITION, "item_id": ITEM, "initial_cash": 1e6}.items())):
                raise ValueError("FIRE53 original comparison differs from its descriptor")
            with historical_catalog_scope(execution):
                contract = _Accounts(execution)
                matrix = [{"role": role, "scenario": scenario, "cohort": cohort}
                          for role, scenario in (logical_account(name, contract.plan) for name in contract.gold)]
                if len(matrix) != 21 or contract.formation_scope() != ("reconstructed_formation", "independent_fire53_and_i9a3_sources"):
                    raise ValueError("FIRE53 original account or regenerated formation scope differs")
            historical_process_environment(row, execution)
            originals[cohort] = (dict(trial_id=trial, task_id=ORIGINAL_TASK, lane=LANE, definition_sha256=DEFINITION,
                                      plan_revision=execution["plan_ref"]["sha256"]), execution, matrix)
        proposed = []
        for cohort, execution in new.items():
            if (execution["source_proof_ref"]["sha256"] != source["sha256"] or execution["cohort"] != cohort
                    or execution["original_execution"] != plans["continuous"]["execution"]):
                raise ValueError("FIRE53 first account does not bind the original carrier and regenerated source")
            execution = {**execution, "source_proof_ref": source}
            with historical_catalog_scope(execution["original_execution"]):
                load_new(execution)
            mandate = parse_json(Path(execution["mandate_ref"]["path"]).read_bytes())
            process = mandate["alternatives"][0]["version"]["environment"]["process"]
            execution["process_environment"] = {"PYTHONHASHSEED": process["python_hash_seed"], **process["numeric_threads"]}
            matrix = [{**entry, "cohort": cohort} for entry in originals["continuous"][2]]
            proposed.append((dict(trial_id=f"{TASK}:{ITEM}:{cohort}", task_id=TASK, lane=LANE,
                                  definition_sha256=DEFINITION, plan_revision=canonical_hash(execution)), execution, matrix))
        results.extend(register(ident, execution, matrix, "historical") for ident, execution, matrix in originals.values())
        results.extend(register(ident, execution, matrix, "fire53_reconstruction") for ident, execution, matrix in proposed)
    elif args.action in ("t43-reconstruction", "trend58-reconstruction"):
        from quant_research_backtest_service.aer_reconstruction import pinned
        from quant_research_backtest_service.t43_reconstruction import (
            CLASSIC, COHORTS, DEFINITIONS, ITEM, POLICY, ROLE_MAPPINGS, SCENARIOS, TREND58_ITEM,
        )

        label = args.action.removesuffix("-reconstruction")
        item = ITEM if label == "t43" else TREND58_ITEM
        definition = DEFINITIONS[item]
        corrected_task = "t43-salvage-20261129" if label == "t43" else "research-trend58-salvage-20261129"
        proof = args.scan_proof.resolve(strict=True)
        raw = proof.read_bytes()
        if sha256(raw).hexdigest() != args.scan_proof_sha256:
            raise ValueError("Fresh trend Base scan proof differs")
        memo = parse_json(raw)
        if memo["schema"] != "trend_fresh_native_scans_v1":
            raise ValueError("Unexpected fresh trend scan proof schema")
        for field in ("scan_ref", "scan_identity_ref", "comparison_ref"):
            pinned(memo[field])
        admitted = archive_bytes(raw)
        scan_proof = {**admitted, "path": str(store.resolve(admitted["sha256"]))}
        market = args.market_release.resolve(strict=True)
        original_build = parse_json((market / "installation.json").read_bytes())["build_sha256"]
        registry = PlanRegistry([], plan_dir=market / "plans")
        templates = {}
        for path in (market / "plans").glob("*.json"):
            template = parse_json(path.read_bytes())
            if not (template["runner"] == "historical" and template["lane"] == "trend_following"
                    and template["definition_sha256"] == definition and template["trial_id"].endswith(":" + item)
                    and template["task_id"] == "research-period-trend-20261006"):
                continue
            cohort = template["execution"]["cohort"]
            expected = {(role, cohort, scenario) for role in (*ROLE_MAPPINGS[item], "base:candidate")
                        for scenario in SCENARIOS}
            actual = {(row["role"], row["cohort"], row["scenario"]) for row in template["accounts"]}
            if (template != registry.get(template["trial_id"], definition, "research")
                    or template["build_sha256"] != original_build or cohort in templates
                    or actual != expected or len(template["accounts"]) != len(expected)
                    or template["trial_id"] != template["execution"]["comparison_id"]
                    or template["plan_revision"] != template["execution"]["plan_ref"]["sha256"]):
                raise ValueError(f"Unexpected registered {item} plan for {cohort}")
            templates[cohort] = template, path
        if set(templates) != set(COHORTS):
            raise ValueError(f"{item} admission requires the eight original cohorts")
        variant = canonical_hash({"candidate_definition_sha256": definition, "opening_policy": POLICY})
        for cohort in COHORTS:
            template, source_path = templates[cohort]
            original = archive_bytes(source_path.read_bytes())
            base = {key: value for key, value in template["execution"].items() if key != "verified_reuse"}
            for mode in (CLASSIC, POLICY):
                classic = mode == CLASSIC
                execution = {**base, "item": item, "t43_opening_policy": mode, "t43_fresh_scans_ref": scan_proof,
                             "t43_original_market_plan_ref": original}
                ident = {"trial_id": template["trial_id"] if classic else f"{label}:opening:{cohort}",
                         "task_id": template["task_id"] if classic else corrected_task, "lane": template["lane"],
                         "definition_sha256": definition if classic else variant,
                         "plan_revision": template["plan_revision"] if classic else canonical_hash(execution)}
                row = register(ident, execution, template["accounts"], "t43_reconstruction")
                results.append({**row, "cohort": cohort, "opening_policy": mode,
                                "plan_file": str(directory / plan_filename(row["trial_id"], row["definition_sha256"]))})
    elif args.action == "dividend-search":
        from quant_research_backtest_service.dividend_first_round import LANE, matrix
        from quant_research_backtest_service.dividend_search import RUNNER, approved_roles, approved_sources, validate_definition
        if settings["environment"] != "engineering":
            raise ValueError("Dividend search requires a shared engineering installation")
        raw = args.definition.read_bytes()
        card = args.freeze.read_bytes()
        if sha256(raw).hexdigest() != args.definition_sha256:
            raise ValueError("Dividend search definition bytes differ")
        definition = validate_definition(parse_json(raw))
        if sha256(card).hexdigest() != definition["freeze_sha256"]:
            raise ValueError("Dividend search mechanism freeze differs")
        for path in directory.glob("*.json"):
            existing = parse_json(path.read_bytes())
            if (existing["task_id"] == definition["study_id"] and
                    (existing["runner"] != RUNNER or existing["definition_sha256"] != args.definition_sha256)):
                raise ValueError("Dividend search study already has another contract")
        sources = approved_sources(definition["freeze_sha256"])
        store.resolve(sources["input_zip_sha256"])
        execution = dict(**sources, definition_ref=archive_bytes(raw), freeze_ref=archive_bytes(card))
        ident = dict(trial_id=definition["study_id"] + ":batch", task_id=definition["study_id"], lane=LANE,
                     definition_sha256=args.definition_sha256, plan_revision=canonical_hash(execution))
        rows = matrix([*definition["candidates"], "base", *definition["controls"]])
        approved_roles(store, dict(**ident, execution=execution, accounts=rows))
        results.append(register(ident, execution, rows, RUNNER))
    elif args.action == "dividend-first-round":
        from quant_research_backtest_service.dividend_first_round import INPUT, PACKET, TRIAL, LANE, matrix
        if settings["environment"] != "engineering" or file_hash(args.request) != (
                "ea06a4a1896a96aede157ddac62b7f40c90deb28234e66cd0711e27afcceb3f5"):
            raise ValueError("Expected the original dividend study operator request")
        request = parse_json(args.request.read_bytes())
        source = Path(request["frozen_inputs"]["path"])
        if file_hash(source) != INPUT or request["packet"]["sha256"] != PACKET:
            raise ValueError("Frozen first-round dividend input mismatch")
        store.register_objects([store.stage_object(source, INPUT)])
        store.resolve(INPUT)
        execution = {"input_zip_sha256": INPUT, "packet_sha256": PACKET}
        identifier = dict(trial_id=TRIAL, task_id=request["task"], lane=LANE,
                          definition_sha256=canonical_hash(request["definitions"]), plan_revision=canonical_hash(execution))
        results.append(register(identifier, execution, matrix(), "dividend_first_round"))
    elif args.action == "dividend-core-satellite":
        from quant_research_backtest_service.dividend_core_satellite import (
            LANE, RUNNER, SOURCE_FILES, V2, WARMUP_FILE, load_market, matrix, validate_definition)

        if settings["environment"] != "engineering" and not settings["environment"].startswith("engineering-"):
            raise ValueError("Dividend study admission requires an independent engineering installation")
        raw_definition = args.definition.read_bytes()
        if sha256(raw_definition).hexdigest() != args.definition_sha256:
            raise ValueError("Dividend definition bytes differ")
        definition = validate_definition(parse_json(raw_definition))
        for path in directory.glob("*.json"):
            existing = parse_json(path.read_bytes())
            if (existing["runner"] == RUNNER and existing["task_id"] == definition["study_id"]
                    and existing["execution"]["definition_ref"]["sha256"] != args.definition_sha256):
                raise ValueError("The dividend study ID already identifies another frozen definition")
        raw_sources = {name: (args.warmup_file if name == WARMUP_FILE else args.source_root / name).read_bytes()
                       for name in sorted(SOURCE_FILES)}
        load_market(raw_sources, definition)
        source_refs = {name: archive_bytes(raw) for name, raw in raw_sources.items()}
        if definition["schema"] == V2:
            from quant_research_backtest_service.dividend_preparation import register_study
            result = register_study(directory, store, raw_definition, definition, sources=source_refs,
                                    build=settings["build_sha256"], accounts=matrix(definition),
                                    principals=["research"], disclosure="owner")
            results = result["plans"]
        else:
            definition_ref = archive_bytes(raw_definition)
            for candidate in sorted(definition["candidates"]):
                execution = {"definition_ref": definition_ref, "candidate": candidate, "sources": source_refs}
                identifier = dict(trial_id=f"{definition['study_id']}:{candidate}", task_id=definition["study_id"],
                                  lane=LANE, definition_sha256=canonical_hash(
                                      {"definition_sha256": definition_ref["sha256"], "candidate": candidate}),
                                  plan_revision=canonical_hash(execution))
                results.append(register(identifier, execution, matrix(definition), RUNNER))
    elif args.action == "native-variant":
        if settings["environment"] != "engineering":
            raise ValueError("Signal variants use the engineering installation")
        if not token(args.trial_id):
            raise ValueError("Invalid trial identity")
        template = PlanRegistry([], plan_dir=directory).get(
            args.template_trial_id, args.template_definition_sha256, "research")
        if template["build_sha256"] != settings["build_sha256"]:
            raise ValueError("The template belongs to a different installed release")
        raw = args.definition.read_bytes()
        if sha256(raw).hexdigest() != args.definition_sha256:
            raise ValueError("Submitted definition file digest differs")
        proposed_sha = sha256(canonical_bytes(parse_json(raw))).hexdigest()
        for candidate in directory.glob("*.json"):
            existing = parse_json(candidate.read_bytes())
            if existing["trial_id"] == args.trial_id and existing["definition_sha256"] != proposed_sha:
                raise ValueError("The variant trial already identifies another definition")
        ident, execution, matrix, proof = native_variant(
            template, args.trial_id, raw, args.definition_sha256, store=store, archive_bytes=archive_bytes)
        registered = register(ident, execution, matrix, "listed_cash_native",
                              principals=template["principals"], disclosure=template["disclosure"])
        results.append({**registered, "admission_ref": proof})
    else:
        def archive_value(value):
            return archive_bytes(canonical_bytes(value))
        rows = []
        definitions = set()
        for draft in sorted(p for p in args.drafts.iterdir() if p.is_dir()):
            def read(name):
                return json.loads((draft / (name + ".json")).read_bytes())
            definition, market = read("definition"), read("market-input")
            definition_id = canonical_hash(definition)
            definitions.add(definition_id)
            market["signal_ref"] = archive_value({"schema":"qr-listed-cash-native-source-v1",
                "definition_ref":archive_value(definition), "history_ref":archive_value(read("history"))})
            rows.append(dict(role="candidate", cohort=draft.name, scenario="normal",
                             input_ref=archive_value(market), signal_definition_sha256=definition_id))
        if len(definitions) != 1 or not rows:
            raise ValueError("The engineering group must use one frozen signal definition")
        group = {"schema":"qr-listed-cash-group-v1","accounts":rows}
        ident = dict(trial_id=args.trial_id,task_id=args.task_id,lane="listed_cash",
                     definition_sha256=definitions.pop(),plan_revision=canonical_hash(group))
        results.append(register(ident,group,[{k:r[k] for k in ("role","cohort","scenario")} for r in rows],
                                "listed_cash_native"))
    print(json.dumps(results, ensure_ascii=True))


if __name__ == "__main__":
    main()
