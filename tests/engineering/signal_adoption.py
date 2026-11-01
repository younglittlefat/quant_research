"""Frozen signal-adoption evidence. No research task or account replay is run."""
from __future__ import annotations

import argparse
import builtins
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import traceback
from types import SimpleNamespace

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash
from quant_research.continuity.contracts import environment_identity, runtime_identity
from quant_research.continuity.execution import provider_dependencies
from quant_research.core.experiment import canonical_hash
from quant_research_signals import adapter, preparation, sector
from quant_research_signals.model import SignalSpec

from composition_isolated import SourceGuard
from signal_p1 import exact_saved


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(r"\\FNOS\backtesting_archive\quant_research\tests\signal-adoption-20261101\terra")
FSTA_SNAPSHOT = Path(r"\\FNOS\backtesting_archive\quant_research\tests\signal-layer-20261101\inputs\fsta\manifest.json")
FSTA_IDENTITY = "1847067567812d81242b8d5871308f0ebffa5bdec258baa2d8c61ae95ec08433"
FSTA_REFS = {
    "result": "d81fd6679a1fcdffb1e9b99a226195e55f920367a155ebd69cd412342ff58979",
    "plan": "a2e27b6031d380b9f0549a53a2e0fa282372abf9ecb4b84b6334533efd682c7a",
    "designs": "4bf76b72d202fc2fd9a57d35c275766aed500fd7167ac7d5a8f86191d5cb0961",
    "source_audit": "26b05e427b4d7ac6699d453a2cd0497cc69f7d611681ad0cd51db2941c1d9bc5",
    "driver": "ecfd8292d62ba33c7697c345e1121561695b4914cdee52747491384a8b0e522e",
}
FSTA_INPUTS = ("raw_daily", "memberships", "state", "shibor", "daily_basic", "financial_indicator",
               "balance_sheet", "base_targets", "financial_targets", "prices")
FSTA_CODE = ("lanes/fsta.py", "lanes/fsta_definitions.py", "markets/weight_integrity.py",
             "markets/weight_account.py", "core/admission.py", "core/experiment.py")


def _ref(paths, digest):
    path = paths[digest]
    return {"path": str(path), "sha256": digest, "bytes": path.stat().st_size}


def _write_new(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def freeze_fsta():
    """Resolve the original plan, snapshot, source and every saved role before B exists."""
    target = OUT / "fsta05-02" / "freeze"
    readback = OUT / "fsta05-02" / "freeze-readback"
    receipt_path = OUT / "fsta05-02" / "freeze-receipt.json"
    if target.exists() or readback.exists() or receipt_path.exists():
        raise FileExistsError("FSTA freeze or readback already exists; retain and inspect it")

    manifest_bytes = FSTA_SNAPSHOT.read_bytes()
    snapshot = json.loads(manifest_bytes)
    if canonical_hash(snapshot) != FSTA_IDENTITY:
        raise ValueError("historical snapshot identity differs")

    store = CentralStore()
    with store.batch_connections():
        refs = store.resolve_many(FSTA_REFS.values())
        result = json.loads(refs[FSTA_REFS["result"]].read_bytes())
        plan = json.loads(refs[FSTA_REFS["plan"]].read_bytes())
        audit = json.loads(refs[FSTA_REFS["source_audit"]].read_bytes())
        if result["item_id"] != "FSTA05-02" or plan["strategy_keys"]["FSTA05-02"] != "turnover_stability":
            raise ValueError("original result and plan do not identify FSTA05-02")
        if audit["source_identity"]["fsta"] != FSTA_IDENTITY or plan["source_identities"]["fsta"] != FSTA_IDENTITY:
            raise ValueError("plan/source audit and original snapshot disagree")
        paths_by_role = {**result["accounts"], **result["base_accounts"]}
        manifests = store.resolve_many(row["manifest_sha256"] for row in paths_by_role.values())
        accounts = {}
        for role, account in paths_by_role.items():
            digest = account["manifest_sha256"]
            saved = json.loads(manifests[digest].read_bytes())
            if saved["identity"] != account["identity"] or saved["identity"]["sources"]["fsta"] != FSTA_IDENTITY:
                raise ValueError("saved account identity differs: " + role)
            accounts[role] = {"account_id": account["account_id"], "manifest_sha256": digest,
                              "identity": saved["identity"], "tables": saved["tables"]}

        required_roles = set(plan["target_directions"])
        if required_roles != {"candidate", "control", "reverse", "random", "financial", "bank"}:
            raise ValueError("unexpected original signal roles")
        digests = [snapshot["entries"][name]["sha256"] for name in FSTA_INPUTS]
        digests += [plan["code_files"][name] for name in FSTA_CODE]
        digests += [account["tables"][name]["sha256"] for account in accounts.values()
                    for name in ("frozen_targets", "formation_receipt")]
        resolved = {**refs, **manifests, **store.resolve_many(digests)}
        inputs = {name: _ref(resolved, snapshot["entries"][name]["sha256"]) for name in FSTA_INPUTS}
        source = {name: _ref(resolved, plan["code_files"][name]) for name in FSTA_CODE}
        for account in accounts.values():
            account["manifest_ref"] = _ref(resolved, account["manifest_sha256"])
            for name in ("frozen_targets", "formation_receipt"):
                account["tables"][name]["reference"] = _ref(resolved, account["tables"][name]["sha256"])

    contract = {
        "schema": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "scope": "Engineering reproduction only; no research dispatch, NAV replay, or publication.",
        "item_id": "FSTA05-02",
        "baseline_commit": "15ed27e98ce2c9ecf1b6b91367bbe49a7dd519ad",
        "original_definition": result["design"],
        "source_identity": FSTA_IDENTITY,
        "snapshot_manifest_sha256": file_hash(FSTA_SNAPSHOT),
        "frozen_original_refs": {key: _ref(resolved, digest) for key, digest in FSTA_REFS.items()},
        "inputs": inputs,
        "formats": {name: {"format": "parquet"} for name in FSTA_INPUTS},
        "original_computation_dependencies": source,
        "original_plan_code_files": plan["code_files"],
        "original_roles": plan["target_directions"],
        "accounts": accounts,
        "cohort": {"start": plan["research_policy"]["start"], "end": plan["research_policy"]["end"],
                   "initial_cash": plan["initial_cash"]},
        "base": plan["research_policy"]["base_id"],
        "research_policy": plan["research_policy"],
        "environment": environment_identity(),
        "shared_runtime": runtime_identity(),
        "pre_change_signal_sources": adapter.source_identity(shared_preparation=True),
        "validation": {
            "original_and_saved": "Exact original and saved targets, receipts, decision dates, implementation where bound, for all six signal roles.",
            "original_account_implementation": "unknown: no implementation_check in saved identities; compare original function declaration separately",
            "new_process": "New preparation through SignalBundle in a frozen-src-only process; tools and CAS source execution forbidden.",
            "account": "Reuse verified saved account evidence; no NAV replay.",
            "timing": "Same admitted snapshot and six roles; include input read, original preparation or public B preparation, mechanism and legacy output. Three ordered AB/BA/AB pairs; no final run before Root coordination.",
            "rss": "Simultaneously sample parent and all own descendants; B/A <= 1.10.",
            "cost": "Actual calculation/preparation/helper closures and amortized shared code; report AST/effective lines, activity and required steps, including unknown original human baseline.",
            "gates": {"maintained_code_B_over_A_max": 0.50, "steps_B_over_A_max": 0.70,
                      "active_duplicate_responsibilities_B_over_A_max": 0.50,
                      "median_time_B_over_A_max": 0.95, "each_time_B_over_A_max": 1.10,
                      "process_tree_rss_B_over_A_max": 1.10},
            "stop": "Stop affected path for missing or mismatched source, input, account, role or exact output; never generate a replacement golden or replay a saved account.",
        },
    }
    target.mkdir(parents=True)
    (target / "original-snapshot-manifest.json").write_bytes(manifest_bytes)
    _write_new(target / "contract.json", contract)
    archive = store.freeze_tree(target)
    store.restore_tree(archive["sha256"], readback)
    for name in ("contract.json", "original-snapshot-manifest.json"):
        if (target / name).read_bytes() != (readback / name).read_bytes():
            raise ValueError("archive/readback differs: " + name)
    receipt = {"schema": 1, "status": "passed", "archive": archive,
               "restored_to": str(readback), "files": {name: file_hash(readback / name)
                   for name in ("contract.json", "original-snapshot-manifest.json")},
               "saved_account_implementation_bindings": "not present; unresolved"}
    _write_new(receipt_path, receipt)
    print(json.dumps({"status": "frozen", "contract": str(target / "contract.json"),
                      "archive": archive, "roles": len(accounts)}, ensure_ascii=False))


def validate_fsta(attempt_number):
    """Compare all roles with the original computation and saved account tables."""
    folder = OUT / "fsta05-02"
    contract_path = folder / "freeze" / "contract.json"
    receipt = json.loads((folder / "freeze-receipt.json").read_bytes())
    if file_hash(contract_path) != receipt['files']['contract.json']:
        raise ValueError('frozen contract differs from archive readback')
    contract = json.loads(contract_path.read_bytes())
    if contract['environment'] != environment_identity() or contract['shared_runtime'] != runtime_identity():
        raise ValueError('frozen validation environment or shared runtime changed')
    prior_failure = folder / 'validation-01' / 'failure.json'
    if attempt_number == '02' and not prior_failure.is_file():
        raise ValueError('second validation requires the preserved first failure')
    source_defect = folder / 'incidents' / 'membership-defect.json'
    if attempt_number == '03' and not source_defect.is_file():
        raise ValueError('source-check repair requires the preserved defect record')
    attempt = folder / ('validation-' + attempt_number)
    attempt.mkdir(parents=True, exist_ok=False)
    guard = SourceGuard(ROOT)
    original_import = builtins.__import__
    try:
        limits = ('Original FSTA source, historical exposure and adjusted-price continuous-unit limitations remain.',)
        view = adapter.read_inputs(contract['inputs'], contract['formats'], limits)
        values = view.values
        aliases = {}
        for name, path in [('quant_research.markets.weight_integrity', 'markets/weight_integrity.py'),
                           ('quant_research.markets.weight_account', 'markets/weight_account.py'),
                           ('quant_research.lanes.fsta_definitions', 'lanes/fsta_definitions.py'),
                           ('quant_research.lanes.fsta', 'lanes/fsta.py')]:
            aliases[name] = contract['original_computation_dependencies'][path]
        aliases['_signal_adoption_fsta05_original'] = contract['frozen_original_refs']['driver']
        provider = {'entrypoint': aliases['_signal_adoption_fsta05_original'],
                    'dependencies': list(aliases.values()), 'dependency_modules': aliases,
                    'dependency_mode': 'frozen'}
        with provider_dependencies(provider, ROOT, strict=True) as old_source_receipt:
            old_fsta = sys.modules['quant_research.lanes.fsta']
            old_study = sys.modules['_signal_adoption_fsta05_original']
            snapshot = SimpleNamespace(table=lambda name: values[name].copy(), identity=contract['source_identity'])
            old = old_fsta.FSTAResearch.__new__(old_fsta.FSTAResearch)
            old.base = values['base_targets'][['formation_date', 'ts_code', 'subindustry', 'target_weight']].copy()
            old.base.formation_date = pd.to_datetime(old.base.formation_date)
            old.calendar = pd.DatetimeIndex(sorted(pd.to_datetime(values['prices'].trade_date).unique()))
            old.base = old.base[old.base.formation_date < old.calendar[-2]].reset_index(drop=True)
            old.snapshot, old.frames = snapshot, {}
            old.features = old_fsta.build_features(snapshot, old.base)
            old_study.add_features(old)
            original = {role: old.targets('turnover_stability', direction)
                        for role, direction in contract['original_roles'].items()}

        def guarded_import(name, *args, **kwargs):
            if name == 'tools' or name.startswith('tools.'):
                guard.refused.append(name)
                raise AssertionError('new path imported tools')
            return original_import(name, *args, **kwargs)

        # Include a fresh read and public-boundary validation in the guarded B path.
        builtins.__import__ = guarded_import
        sys.setprofile(guard)
        view = adapter.read_inputs(contract['inputs'], contract['formats'], limits)
        spec = SignalSpec(contract['original_definition'], sector.turnover_stability, {},
            {**{name: ref['sha256'] for name, ref in view.references.items()},
             'prepared_values': adapter.fingerprint(view.values)},
            adapter.source_identity(),
            {'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1 09:30'},
            tuple(contract['original_roles']), limits, environment=environment_identity(),
            preparation=preparation.sector_turnover)
        bundle = adapter.build_signal(spec, view)
        checks = {}
        for role, (old_target, old_detail) in original.items():
            target, details = adapter.legacy_output(bundle, role)
            pd.testing.assert_frame_equal(target, old_target, check_exact=True, check_dtype=True)
            pd.testing.assert_frame_equal(details['receipt'], old_detail['receipt'], check_exact=True, check_dtype=True)
            pd.testing.assert_index_equal(details['decisions'], old_detail['decisions'], exact=True)
            if (('implementation' in details) != ('implementation' in old_detail) or
                    details.get('implementation') != old_detail.get('implementation')):
                raise AssertionError(role + ': original implementation differs')
            trace = details['trace']
            missing = set(trace.columns) - set(old_detail['trace'].columns)
            if missing:
                raise AssertionError(f'{role}: original trace lacks {sorted(missing)}')
            pd.testing.assert_frame_equal(trace, old_detail['trace'][list(trace.columns)], check_exact=True, check_dtype=True)
            checks[role] = {'original_targets_receipt_decisions_trace': 'exact',
                            'original_implementation': ('exact' if 'implementation' in old_detail else 'not returned')}

        store = CentralStore()
        plan = json.loads(store.resolve(contract['frozen_original_refs']['plan']['sha256']).read_bytes())
        role_for_path = {job[0]: job[1] for job in plan['account_jobs']}
        role_for_path.update({name: 'control' for name in contract['accounts'] if name.startswith('base:')})
        if set(role_for_path) != set(contract['accounts']):
            raise ValueError('saved role paths do not match original jobs and Base scenarios')
        saved = {}
        for path, role in role_for_path.items():
            target, details = adapter.legacy_output(bundle, role)
            account = contract['accounts'][path]
            for name, actual in [('frozen_targets', target), ('formation_receipt', details['receipt'])]:
                reference = account['tables'][name]['reference']
                exact_saved(actual, pd.read_parquet(store.resolve(reference['sha256'])))
            pd.testing.assert_index_equal(details['decisions'], pd.DatetimeIndex(account['identity']['decision_dates']), exact=True)
            saved[path] = {'targets_receipt_decisions': 'exact',
                           'implementation_binding': ('present' if account['identity'].get('implementation_check') else 'missing')}

        signatures = {role: {key: adapter.fingerprint(value) for key, value in
            [('targets', bundle.targets[role]), ('receipt', bundle.receipts[role]),
             ('decisions', bundle.decisions), ('implementation', bundle.implementation)]}
            for role in bundle.targets}
        body = asdict(spec)
        body['mechanism'] = spec.mechanism.__module__ + '.' + spec.mechanism.__name__
        body['preparation'] = spec.preparation.__module__ + '.' + spec.preparation.__name__
        specifications = {'schema': 1, 'expected_definitions': 1, 'code_files': spec.code_files,
            'samples': [{'item_id': contract['item_id'], 'view': adapter.fingerprint([contract['inputs'], contract['formats']]),
                         'references': contract['inputs'], 'formats': contract['formats'], 'limitations': limits,
                         'specs': [{'role': 'all', 'spec': body}]}]}
        sys.setprofile(None)
        builtins.__import__ = original_import
        _write_new(attempt / 'specifications.json', specifications)
        _write_new(attempt / 'result.json', {'schema': 1, 'status': 'partial',
            'reason': 'saved implementation declarations are not bound; isolated release and performance gates remain',
            'contract_sha256': file_hash(contract_path), 'environment': environment_identity(),
            'prior_failure_sha256': file_hash(prior_failure) if prior_failure.is_file() else None,
            'source_defect_sha256': file_hash(source_defect) if source_defect.is_file() else None,
            'code_files': spec.code_files, 'old_sources': old_source_receipt,
            'original_checks': checks, 'saved_account_checks': saved, 'signatures': signatures,
            'new_path_legacy_calls_refused': guard.refused,
            'new_path_executed_sources': {path: file_hash(path) for path in sorted(guard.executed)},
            'account_replay': False})
        print(json.dumps({'status': 'partial', 'original_roles_exact': len(checks),
                          'saved_role_paths_exact': len(saved),
                          'saved_implementation_bindings': 'missing', 'attempt': str(attempt)}, ensure_ascii=False))
    except Exception:
        sys.setprofile(None)
        builtins.__import__ = original_import
        _write_new(attempt / 'failure.json', {'schema': 1, 'status': 'failed', 'traceback': traceback.format_exc(),
            'contract_sha256': file_hash(contract_path), 'code_files': adapter.source_identity(),
            'new_path_legacy_calls_refused': guard.refused})
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("freeze-fsta", "validate-fsta"))
    parser.add_argument('--attempt', choices=('01', '02', '03'), default='01')
    args = parser.parse_args()
    if args.action == 'freeze-fsta':
        freeze_fsta()
    else:
        validate_fsta(args.attempt)


if __name__ == "__main__":
    main()
