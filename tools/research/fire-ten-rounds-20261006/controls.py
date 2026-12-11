"""Read frozen control declarations against native books; never replay accounts."""
import argparse
from datetime import datetime, timezone
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.implementation import inspect_participation
from quant_research.continuity.session import reference
from quant_research.core.experiment import canonical_hash

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / 'reports/fire-ten-rounds-20261006'


def check(sequence):
    folder = REPORT / 'receipts' / f'round-{sequence:02}'
    destination = folder / 'control-participation-check.json'
    assert not destination.exists()
    retirement = read_json(folder / 'retirement.json')
    assert retirement['status'] == 'preserved_and_pruned'
    workspace = Path(retirement['preserved_destination'])
    run_id = retirement['run_id']
    session = workspace / 'artifacts/research-sessions' / run_id
    targets = [(path, read_json(path)) for path in session.glob('target-preflight*.json')]
    assert targets
    current = read_json(folder / 'current-check.json')
    store = CentralStore()
    body, revision = store.get('research_session', 'bank_fire_cashflow/' + run_id)
    assert body['status'] == 'completed' and revision == current['session_revision']
    accepted_ids = {row['comparison_id'] for row in current['checks']}
    comparisons = [row for row in body['comparisons'] if row['comparison_id'] in accepted_ids]
    assert len(comparisons) == len(accepted_ids)
    rows, refs = [], []
    for comparison in comparisons:
        item = comparison['item_id']
        original_cache = Path(comparison['account_root'])
        relative_cache = original_cache.relative_to(Path(retirement['source']))
        cache = RunStore(workspace / relative_cache)
        candidate_check = comparison['accounts'][comparison['candidate_role']]['identity']['implementation_check']
        for role, account in comparison['accounts'].items():
            if role.startswith('base:'):
                continue
            direction = role.split('_')[0]
            identity = account['identity']
            matches = []
            for path, payload in targets:
                proof = payload.get(item, {}).get('implementation', {}).get(direction)
                if proof and proof['targets_sha256'] == identity['targets'] and proof['receipt_sha256'] == identity['formation_receipt']:
                    matches.append((path, proof))
            assert matches, (sequence, item, role, 'no frozen role-specific target check')
            unique = {canonical_hash(proof) for _, proof in matches}
            assert len(unique) == 1, (sequence, item, role, 'ambiguous frozen declarations')
            path, proof = matches[0]
            assert proof['status'] == 'passed'
            assert proof['constraints_sha256'] == candidate_check['constraints_sha256']
            assert proof['calendar_sha256'] == candidate_check['calendar_sha256']
            if identity.get('implementation_check'):
                assert canonical_hash(identity['implementation_check']) == canonical_hash(proof)
            tables, _ = cache.load_account(account['account_id'], identity, required=True)
            manifest = cache.root / 'accounts' / account['account_id'] / 'manifest.json'
            participation = inspect_participation(tables, proof, identity['delay'])
            assert participation['status'] == 'passed', (sequence, item, role, participation)
            refs.extend([reference(path), reference(manifest)])
            rows.append({'comparison_id': comparison['comparison_id'], 'candidate': item, 'role': role,
                         'account_id': account['account_id'], 'manifest_ref': reference(manifest),
                         'frozen_target_check_ref': reference(path),
                         'frozen_declaration_sha256': canonical_hash(proof), 'participation': participation})
    refs = list({(ref['path'], ref['sha256']): ref for ref in refs}.values())
    for ref in refs:
        assert file_hash(Path(ref['path'])) == ref['sha256']
    archive = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    result = {'sequence': sequence, 'run_id': run_id, 'checked_at': datetime.now(timezone.utc).isoformat(),
              'session_revision_unchanged': revision, 'non_base_roles_checked': len(rows),
              'method_ref': reference(Path(__file__)), 'checks': rows, 'archive': archive,
              'NAS_readback': True, 'parent_backtests': 0,
              'scope': 'Supplement existing candidate checks with the same public inspect_participation function for every frozen non-Base role, including control/parent/extra/risk/reverse scenarios when declared. Frozen role-specific targets, formation receipt, mandate constraints and calendar are matched to immutable account identities. Base is excluded under its contract role. This does not change the closed task, account identity, execution or scientific qualification.'}
    write_json(destination, result)
    store.archive_evidence([reference(destination), reference(Path(__file__))], ROOT)
    store.resolve(reference(destination)['sha256'])
    print(sequence, run_id, len(rows), 'native non-Base roles passed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('sequences', nargs='+', type=int)
    for sequence in parser.parse_args().sequences:
        check(sequence)
