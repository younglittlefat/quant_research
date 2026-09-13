"""Recover a missing local completion pointer from committed NAS/MySQL truth."""
from pathlib import Path
import argparse
import shutil

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'


def main(trial, batch, receipt_dir):
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    current = state['trials'][trial]
    require(state['lease'] is None and current['status'] == 'completed' and current['archive_status'] == 'verified_refs', 'central completed archived trial required')
    require(not receipt_dir.exists(), 'completion projection recovery already recorded')
    outcome = current['outcome']
    finding = outcome['finding']
    require(finding['execution_status'] == 'completed_and_audited', 'completed account finding absent')
    root = verify_ref(finding['results_ref'], ROOT).parent
    require(root.parent.name == trial and root.is_relative_to(OUT), 'central result path does not identify the trial')
    require(read_json(root / 'summary.json') == finding, 'local frozen finding differs from central completion')
    dispatch = read_json(root / 'dispatch.json')
    require(dispatch['contract_ref'] == current['legacy_retest_ref'], 'frozen dispatch contract changed')
    bundle = outcome['evidence_refs'][0]
    require(verify_ref(bundle, ROOT) == root / 'artifact_bundle.json', 'primary archived bundle differs')
    manifest = read_json(ledger.store.resolve(bundle['sha256']))
    for name in ['summary.json', 'definition-results.json', 'package-index.json', 'dispatch.json']:
        actual = ref(root / name)
        require(actual['sha256'] == manifest['files'][name]['sha256'], 'NAS bundle member identity changed')
        require(ref(ledger.store.resolve(actual['sha256']))['sha256'] == actual['sha256'], 'NAS member bytes not recoverable')
    latest = OUT / ('batch-' + batch + '-latest.json')
    body = dict(root=str(root), bundle=bundle, finding=finding, contract_ref=dispatch['contract_ref'])
    if latest.exists():
        require(read_json(latest) == body, 'existing completion pointer differs')
    else:
        write_json(latest, body)
    receipt_dir.mkdir(parents=True)
    shutil.copyfile(__file__, receipt_dir / Path(__file__).name)
    write_json(receipt_dir / 'receipt.json', dict(status='local_completion_projection_recovered', trial_id=trial,
        central_ledger_sha256=ledger.status()['sha256'], projection_ref=ref(latest), original_bundle_ref=bundle,
        settled_attempts=current['attempts'], candidate_accounts_reexecuted=0, lane_events_appended=0,
        boundary='The worker process no longer existed after central completion; its final local pointer and stdout finding were absent. Cause remains unknown. Recover only the deterministic local projection from committed finding and NAS-verified bytes; do not reopen the completed trial, rerun accounts or alter its usage.'))
    evidence = ledger.store.freeze_tree(receipt_dir)
    print(dict(status='projection_recovered', projection_ref=ref(latest), recovery_bundle=evidence), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--trial', required=True)
    parser.add_argument('--batch', required=True)
    parser.add_argument('--receipt-dir', required=True)
    args = parser.parse_args()
    main(args.trial, args.batch, Path(args.receipt_dir))
