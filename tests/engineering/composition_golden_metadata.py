"""Check final measured payload metadata directly against saved identities."""
import argparse
import json

import pandas as pd

from quant_research_signals import adapter
from composition_inventory import OUT, freeze_json
from composition_release import verify_core


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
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
