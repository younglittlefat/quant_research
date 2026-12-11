"""Verify and optionally restore FIRE/EMN/FSTA onboarding evidence.

This command is read-only with respect to central storage.  It emits drafts and
receipts for parent review; it never calls ResearchLedger.create/import_history.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, validate_mandate, verify_ref
from quant_research.continuity.execution import prepare as prepare_execution, provider_call
from quant_research.continuity.session import validate_representative
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.core.knowledge import search_memory
from quant_research.runner import account_identity, frame_identity

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contracts import ARCHIVES, CENTRAL_DOCUMENTS, LANES, lane_drafts, validate_drafts


def check_base_readiness(mandate, workspace, *, window=None, representative_ref=None):
    """Read-only readiness for a frozen Base; no account replay or ledger writes.

    A normal representative validates its actual model/capital/cohort, not an
    entire future native campaign. Candidate controls and withdrawal paths must
    still complete the lane's required account inventory during research.
    """
    import pandas as pd
    workspace = Path(workspace).resolve()
    stages = {name: {'status': 'not_run'} for name in
              ('contract', 'targets', 'execution_preflight', 'representative_delivery')}
    receipt = {'observed_at_utc': datetime.now(timezone.utc).isoformat(),
               'mandate_sha256': canonical_hash(mandate), 'central_mutations': 0,
               'account_replays': 0, 'ready': False, 'checks': stages}
    stage = 'contract'
    try:
        validate_mandate(mandate, workspace)
        chosen_window = window or mandate['constraints']['window']
        bounds = mandate['constraints']['window']
        require(bounds['start'] <= chosen_window['start'] <= chosen_window['end'] <= bounds['end'],
                'readiness cohort leaves mandate window')
        provider = mandate['benchmarks'][mandate['target']]
        request = {'lane': mandate['lane'], 'mandate': mandate, 'execution': mandate['execution'],
                   'constraints': mandate['constraints'], 'window': chosen_window}
        receipt.update(lane=mandate['lane'], target_role=mandate['target'],
                       provider_sha256=canonical_hash(provider), window=chosen_window,
                       execution=mandate['execution'])
        stages[stage] = {'status': 'passed'}
        stage = 'targets'
        raw = provider_call(provider, request, workspace)
        require(isinstance(raw, dict) and {'adapter','targets','details','sessions'} <= raw.keys(),
                'Base provider has no complete target output')
        stages[stage] = {'status': 'passed', 'rows': len(raw['targets']),
                         'targets_sha256': frame_identity(raw['targets']),
                         'sessions': len(raw['sessions'])}
        stage = 'execution_preflight'
        prepared = prepare_execution(provider, request, workspace)
        require(frame_identity(prepared['targets']) == stages['targets']['targets_sha256'],
                'Base targets changed between read and execution preflight')
        stages[stage] = {'status': 'passed', 'adapter_engine': type(prepared['adapter']).__name__,
                         'initial_cash': prepared['adapter'].initial_cash,
                         'sources': prepared['adapter'].sources,
                         'scope': 'existing execution.prepare and native adapter.preflight; no replay'}
        stage = 'representative_delivery'
        if representative_ref is None:
            stages[stage] = {'status': 'not_provided', 'reason': 'real representative delivery receipt required'}
            return receipt
        representative = validate_representative(representative_ref, workspace, adapter=prepared['adapter'])
        execution = mandate['execution']
        expected = account_identity(prepared['adapter'], prepared['targets'], prepared['details'],
                    cost=execution['cost_multiple'], delay=execution['delay_sessions'], withdrawal=False)
        accounts = [r for r in representative['account_refs'] if r['identity'] == expected]
        require(accounts, 'representative does not verify this frozen Base account')
        for account in accounts:
            tables, _ = RunStore(account['root']).load_account(account['account_id'], expected, required=True)
            dates = pd.DatetimeIndex(pd.to_datetime(tables['daily_equity']['trade_date']))
            require(dates.equals(pd.DatetimeIndex(prepared['sessions'])),
                    'representative account calendar differs from readiness cohort')
        stages[stage] = {'status': 'passed', 'receipt_ref': representative_ref,
                         'account_ids': [a['account_id'] for a in accounts],
                         'scope': 'normal Base account and seven delivery steps; not candidate/native-role completion'}
        receipt['ready'] = True
    except Exception as exc:
        stages[stage] = {'status': 'failed', 'error_type': type(exc).__name__,
                         'reason': getattr(exc, 'reason', str(exc)),
                         **({'layer': exc.layer, 'context': exc.context} if isinstance(exc, EvidenceError) else {})}
    return receipt


def _safe_member(name):
    path = Path(name.replace("\\", "/"))
    return bool(name and not path.is_absolute() and ":" not in name and
                all(part not in ("", ".", "..") for part in path.parts))


def _hash_stream(stream):
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def _verify_member(archive, member, expected):
    if not _safe_member(member):
        raise EvidenceError("archive", "unsafe archive member", member=member)
    with archive.open(member) as source:
        actual = _hash_stream(source)
    if actual != expected:
        raise EvidenceError("archive", "archive member hash differs", member=member)
    return archive.getinfo(member).file_size


def _verify_manifest(archive, manifest_member):
    manifest = json.loads(archive.read(manifest_member))
    checked = []
    prefix = manifest_member.rsplit("/", 1)[0] + "/"
    entries = manifest.get("tables", manifest.get("entries"))
    if not isinstance(entries, dict) or not entries:
        raise EvidenceError("archive", "manifest has no table entries", member=manifest_member)
    for table, item in sorted(entries.items()):
        member = prefix + item["file"]
        size = _verify_member(archive, member, item["sha256"])
        checked.append({"table": table, "member": member, "sha256": item["sha256"],
                        "rows": item.get("rows"), "bytes": size})
    return {"manifest": manifest_member, "identity": manifest.get("identity"),
            "audit_status": manifest.get("audit", {}).get("status"), "tables": checked}


def _verify_archive(path, expected_sha256, *, snapshot_prefixes=(), account_prefixes=(),
                    result_member=None, accounts_prefix=None):
    path = Path(path)
    if not path.is_file():
        raise EvidenceError("archive", "required evidence archive is missing", path=str(path))
    if file_hash(path) != expected_sha256:
        raise EvidenceError("archive", "evidence archive hash differs", path=str(path))
    receipt = {"path": str(path.resolve()), "sha256": expected_sha256,
               "bytes": path.stat().st_size, "snapshots": [], "accounts": []}
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or any(not _safe_member(name) for name in names):
            raise EvidenceError("archive", "archive contains duplicate or unsafe member names")
        for prefix in snapshot_prefixes:
            receipt["snapshots"].append(_verify_manifest(archive, prefix + "manifest.json"))
        for prefix in account_prefixes:
            verified = _verify_manifest(archive, prefix + "manifest.json")
            if verified["audit_status"] != "passed":
                raise EvidenceError("archive", "archived FIRE Base account audit did not pass",
                                    manifest=verified["manifest"])
            receipt["accounts"].append(verified)
        if result_member:
            result = json.loads(archive.read(result_member))
            for role, account in sorted(result["accounts"].items()):
                manifest_member = f"{accounts_prefix}{account['account_id']}/manifest.json"
                raw = archive.read(manifest_member)
                actual = hashlib.sha256(raw).hexdigest()
                if actual != account["manifest_sha256"]:
                    raise EvidenceError("archive", "FSTA account manifest differs from result", role=role)
                verified = _verify_manifest(archive, manifest_member)
                if account["audit"].get("status") != "passed" or verified["audit_status"] != "passed":
                    raise EvidenceError("archive", "FSTA archived account audit did not pass", role=role)
                receipt["accounts"].append({"role": role, "account_id": account["account_id"],
                                            "manifest_sha256": actual, **verified})
    return receipt


def _restore_prefix(archive, prefix, destination):
    selected = [name for name in archive.namelist() if name.startswith(prefix) and not name.endswith("/")]
    if not selected:
        raise EvidenceError("archive", "restore prefix is empty", prefix=prefix)
    for member in selected:
        relative = member[len(prefix):]
        if not _safe_member(relative):
            raise EvidenceError("archive", "unsafe restored member", member=member)
        target = (destination / relative).resolve()
        if not target.is_relative_to(destination.resolve()):
            raise EvidenceError("archive", "restored member escapes destination", member=member)
        target.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(member) as source, target.open("wb") as sink:
            shutil.copyfileobj(source, sink)


def restore_snapshots(root):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    mapping = (
        (ARCHIVES["initial-v1"], "artifacts/snapshots-v2/stocks/", root / "stocks"),
        (ARCHIVES["initial-v1"], "artifacts/snapshots-v2/fire/", root / "fire"),
        (ARCHIVES["fsta-round02"], "artifacts/snapshots-fsta-v4/fsta/", root / "fsta"),
    )
    restored = []
    for spec, prefix, destination in mapping:
        if destination.exists():
            raise EvidenceError("archive", "restore destination already exists", path=str(destination))
        with zipfile.ZipFile(spec["path"]) as archive:
            _restore_prefix(archive, prefix, destination)
        restored.append({"prefix": prefix, "destination": str(destination),
                         "manifest_sha256": file_hash(destination / "manifest.json")})
    return restored


def _capture_document(store, run, logical, expected, destination):
    record = store.legacy_document(run, logical)
    if record["sha256"] != expected:
        raise EvidenceError("central_storage", "legacy document identity changed", run=run, logical=logical)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if record.get("path"):
        shutil.copyfile(record["path"], destination)
        if file_hash(destination) != expected:
            raise EvidenceError("central_storage", "copied legacy document bytes changed", run=run, logical=logical)
        storage = "exact_bytes"
    else:
        write_json(destination, {"source_sha256": expected, "body": record["body"]})
        storage = "parsed_inline_readback"
    return {"run_id": run, "logical_name": logical, "sha256": expected,
            "readback": str(destination), "storage": storage}


def _empty_ledger_receipt(lane, workspace):
    try:
        state = MySQLResearchLedger(lane, workspace=workspace).status()
    except EvidenceError as exc:
        if exc.layer == "continuity" and exc.reason == "empty lane ledger":
            return {"lane": lane, "status": "empty_verified"}
        raise
    current = state['state']
    return {"lane": lane, "status": "already_initialized", "event_count": state['sequence'],
            "ledger_sha256": state['sha256'], "mode": current['mode'], "lease": current['lease'],
            "pending_trials": [key for key, trial in current['trials'].items()
                               if trial['status'] in ('planned','retryable','running')]}


def prepare(workspace, output, restore_root=None, readiness_input=None):
    workspace = Path(workspace).resolve()
    output = Path(output).resolve()
    if not (workspace / "src/quant_research").is_dir():
        raise EvidenceError("workspace", "explicit workspace is not a quant-research checkout", path=str(workspace))
    output.mkdir(parents=True, exist_ok=True)
    drafts = validate_drafts(lane_drafts())
    store = CentralStore()
    ledgers = [_empty_ledger_receipt(lane, workspace) for lane in LANES]
    published, memory_revision = store.get("memory", "published")
    history = {}
    for lane in LANES:
        rows = search_memory(published, query="", lane=lane, limit=100)
        if len(rows) != drafts[lane]["published_history_count"]:
            raise EvidenceError("history", "published decision count differs from onboarding evidence",
                                lane=lane, expected=drafts[lane]["published_history_count"], actual=len(rows))
        history[lane] = rows
    documents = []
    for lane, specs in CENTRAL_DOCUMENTS.items():
        for index, (run, logical, digest) in enumerate(specs, 1):
            suffix = Path(logical).suffix or ".json"
            destination = output / "central-readback" / lane / f"{index:02}-{Path(logical).name}{suffix if not Path(logical).suffix else ''}"
            documents.append(_capture_document(store, run, logical, digest, destination))
    archives = {
        "initial-v1": _verify_archive(
            ARCHIVES["initial-v1"]["path"], ARCHIVES["initial-v1"]["sha256"],
            snapshot_prefixes=ARCHIVES["initial-v1"]["snapshot_prefixes"],
            account_prefixes=ARCHIVES["initial-v1"]["account_prefixes"],
        ),
        "fsta-round02": _verify_archive(
            ARCHIVES["fsta-round02"]["path"], ARCHIVES["fsta-round02"]["sha256"],
            snapshot_prefixes=ARCHIVES["fsta-round02"]["snapshot_prefixes"],
            result_member=ARCHIVES["fsta-round02"]["result_member"],
            accounts_prefix=ARCHIVES["fsta-round02"]["accounts_prefix"],
        ),
    }
    restored = restore_snapshots(restore_root) if restore_root else []
    for lane, draft in drafts.items():
        write_json(output / "drafts" / f"{lane}.json", draft)
    write_json(output / "history-readback.json", {"memory_revision": memory_revision, "lanes": history})
    provider_path = Path(__file__).resolve().with_name("provider.py")
    provider_configs = {}
    if restore_root:
        for lane in ("bank_fire_cashflow", "financial_sector_tactical_allocation"):
            provider_configs[lane] = {
                "entrypoint": {"path": str(provider_path), "sha256": file_hash(provider_path)},
                "function": "prepare", "dependencies": [],
                "config": {"lane": lane, "snapshot_root": str(Path(restore_root).resolve())},
                "strategy_id": drafts[lane]["base"]["strategy_id"],
                "status": "Base_target_provider_only; qualification and native role integration remain blocked",
            }
    readiness = {}
    for lane in LANES:
        spec = (readiness_input or {}).get(lane)
        if spec:
            mandate = read_json(verify_ref(spec['mandate_ref'], workspace))
            require(mandate['lane'] == lane, 'readiness input lane differs from mandate')
            readiness[lane] = check_base_readiness(mandate, workspace,
                window=spec.get('window'), representative_ref=spec.get('representative_ref'))
        else:
            readiness[lane] = {'ready': False, 'reason': 'frozen executable mandate and real representative receipt not supplied',
                              'checks': {name: {'status': 'not_run'} for name in
                                         ('contract','targets','execution_preflight','representative_delivery')}}
    receipt = {
        "schema": "round5.onboarding.readonly.v1",
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "workspace": str(workspace),
        "central_mutations": 0,
        "ledgers": ledgers,
        "memory_revision": memory_revision,
        "published_history_counts": {lane: len(rows) for lane, rows in history.items()},
        "central_documents": documents,
        "archives": archives,
        "restored_snapshots": restored,
        "provider_configs": provider_configs,
        "draft_contract_supported": {lane: draft["central_init_ready"] for lane, draft in drafts.items()},
        "base_readiness": readiness,
        "central_init_ready": {lane: item['ready'] for lane, item in readiness.items()},
    }
    write_json(output / "readiness.json", receipt)
    return receipt


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, help="Explicit quant-research checkout")
    parser.add_argument("--output", required=True, help="Explicit local readback directory")
    parser.add_argument("--restore-root", help="Optional explicit empty root for stocks/fire/fsta snapshots")
    parser.add_argument("--readiness-input", help="JSON lane map of frozen mandate_ref and optional representative_ref")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    receipt = prepare(args.workspace, args.output, args.restore_root,
                      read_json(args.readiness_input) if args.readiness_input else None)
    print(json.dumps({"output": str(Path(args.output).resolve()),
                      "ledgers": receipt["ledgers"],
                      "published_history_counts": receipt["published_history_counts"],
                      "central_mutations": receipt["central_mutations"],
                      "central_init_ready": receipt["central_init_ready"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
