"""Check final measured payload metadata directly against saved identities."""
import argparse
import json
from pathlib import Path

import pandas as pd

from quant_research_signal_runtime import adapter
from composition_inventory import OUT, freeze_json
from composition_release import verify_core


def preflight_matches(check, identity, implementation_signature):
    """An old preflight is useful only when it binds this exact account payload."""
    return {
        'status': check.get('status') == 'passed',
        'targets': check.get('targets_sha256') == identity['targets'],
        'receipt': check.get('receipt_sha256') == identity['formation_receipt'],
        # prepare_check stores YYYY-MM-DD; account_identity stores Timestamp
        # strings. Compare full instants without normalizing away time or zone.
        'decisions': pd.DatetimeIndex(check.get('decision_dates', [])).equals(
            pd.DatetimeIndex(identity['decision_dates'])),
        'implementation': ('declaration' in check and
                           adapter.fingerprint(check['declaration']) == implementation_signature),
    }


def recover_original_preflights(output):
    """Supplement the prior 50-case audit from original, centrally saved evidence.

    This reads existing signatures and original preflights, never recalculates a
    signal, changes an account identity or retroactively asserts participation N.
    """
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import file_hash
    store = CentralStore()
    samples = {s['item_id']: s for s in json.loads((OUT/'inventory.json').read_bytes())['samples']}
    original = json.loads((OUT/'golden-metadata-identity.json').read_bytes())
    names = {'emn56': 'implementation-target-v3.json', 'fire48': 'target-preflight.json',
             'fire49': 'target-preflight.json'}
    evidence, rows = {}, []
    with store.batch_connections():
        for family, name in names.items():
            discovery = json.loads((OUT/'discovery'/(family+'.json')).read_bytes())
            refs = [r for r in discovery['evidence_refs'] if Path(r['path']).name == name]
            assert len(refs) == 1, (family, 'ambiguous original preflight')
            ref = refs[0]
            body = json.loads(store.resolve(ref['sha256']).read_bytes())
            checks = ({(r['item_id'], r['role']): r['check'] for r in body['checks']} if family == 'emn56' else
                      {(item, role): check for item, v in body.items() for role, check in v['implementation'].items()})
            evidence[family] = (ref, checks, body.get('provider_ref'))
        for prior in original['records']:
            if prior['checks']['implementation'] is not None:
                continue
            sample = samples[prior['item_id']]
            row = {'item_id': prior['item_id'], 'role': prior['role'], 'account_id': prior['account_id'],
                   'saved_account_binding': 'absent; original identity unchanged'}
            if sample['family'] not in evidence:
                row.update(status='unresolved', reason='no matched original per-role preflight in this audit')
            else:
                ref, checks, provider = evidence[sample['family']]
                account = sample['accounts'][prior['role']]
                manifest = json.loads(store.resolve(account['manifest_sha256']).read_bytes())
                assert manifest['identity'] == account['identity'] and 'implementation_check' not in manifest['identity']
                contract = json.loads((OUT/'inputs'/sample['item_id']/'contract.json').read_bytes())
                if provider is not None:
                    assert provider['sha256'] == contract['source_ref']['sha256'], 'preflight provider changed'
                check = checks[(prior['item_id'], prior['role'])]
                compared = preflight_matches(check, account['identity'], prior['actual']['implementation'])
                row.update(status='original_preflight_exact' if all(compared.values()) else 'mismatch',
                           checks=compared, original_preflight_ref=ref, original_check=check,
                           manifest_sha256=account['manifest_sha256'], provider_ref=contract['source_ref'])
            rows.append(row)
    freeze_json(Path(output), {'scope': 'original preflight contract evidence; no saved account binding or participation N is invented',
        'prior_metadata_sha256': file_hash(OUT/'golden-metadata-identity.json'), 'records': rows,
        'counts': {status: sum(r['status'] == status for r in rows) for status in
                   ('original_preflight_exact', 'mismatch', 'unresolved')},
        'account_identities_changed': 0, 'account_replays': 0})
    print({status: sum(r['status'] == status for r in rows) for status in ('original_preflight_exact', 'mismatch', 'unresolved')})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run')
    parser.add_argument('--recover-original-preflights', metavar='NEW_OUTPUT_JSON')
    args = parser.parse_args()
    if args.recover_original_preflights:
        recover_original_preflights(args.recover_original_preflights)
        return
    if not args.run:
        parser.error('--run required unless recovering original preflights')
    verify_core()
    samples = json.loads((OUT/'inventory.json').read_bytes())['samples']
    records = []
    for sample in samples:
        measured = json.loads((OUT/'benchmark/batched'/(sample['lane']+'-1B.json')).read_bytes())
        for key, signatures in measured['signatures'].items():
            item, role = key.split('/', 1)
            if item != sample['item_id']:
                continue
            account_role = ('candidate' if role == 'information' else 'control') if sample['family'] == 'aer' else (
                role+':normal' if sample['family'].startswith('trend') else role)
            account = sample['accounts'][account_role]
            identity = account['identity']
            # Saved date lists omit the Index.name. FIRE's original API wraps
            # receipt.formation_date, retaining that name; it was not None.
            name = 'formation_date' if sample['family'].startswith('fire') else None
            expected = {'decisions': adapter.fingerprint(pd.DatetimeIndex(identity['decision_dates'], name=name))}
            declaration = identity.get('implementation_check', {}).get('declaration')
            checks = {'decisions': signatures['decisions'] == expected['decisions']}
            if declaration is not None:
                expected['implementation'] = adapter.fingerprint(declaration)
                checks['implementation'] = signatures['implementation'] == expected['implementation']
                implementation_status = 'bound_saved_declaration'
            elif signatures['implementation'] == adapter.fingerprint({}):
                checks['implementation'] = True
                implementation_status = 'no_declaration_in_output_or_saved_identity'
            else:
                checks['implementation'] = None
                implementation_status = 'nonempty_output_declaration_not_bound_by_saved_identity'
            records.append({'item_id': item, 'role': role, 'account_id': account['account_id'],
                            'manifest_sha256': account['manifest_sha256'], 'checks': checks,
                            'implementation_status': implementation_status, 'decision_index_name_from_original_api': name,
                            'expected': expected, 'actual': {k: signatures[k] for k in ('decisions', 'implementation')}})
    passed = all(all(v is True for v in r['checks'].values()) for r in records)
    counts = {'decisions_exact': sum(r['checks']['decisions'] for r in records),
              'implementation_exact_or_empty': sum(r['checks']['implementation'] is True for r in records),
              'implementation_unbound': sum(r['checks']['implementation'] is None for r in records),
              'known_value_mismatches': sum(v is False for r in records for v in r['checks'].values())}
    freeze_json(OUT/('golden-metadata-'+args.run+'.json'), {'status': 'passed' if passed else 'blocked', 'records': records,
        **counts, 'scope': 'Saved identity decisions and implementation versus final measured public output; missing declaration is unknown, not an empty declaration.'})
    print('saved metadata', len(records), 'role outputs', counts)
    raise SystemExit(0 if passed else 1)


if __name__ == '__main__':
    main()
