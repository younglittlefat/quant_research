"""Retain the earlier 48 native-definition behaviours without rewriting evidence.

Historical preparation runs on the oracle side only. This is a regression of
existing calculation APIs, not evidence of the new raw-input isolation claim.
The earlier 16 saved-receipt conflicts must remain visible, not be waived.
"""
import json

from quant_research.adapters.central import CentralStore
from composition_inventory import OUT, freeze_json
import signal_native


def main():
    destination = OUT/'previous-native-regression'
    destination.mkdir(exist_ok=False)
    samples = json.loads((signal_native.OUT/'inventory.json').read_bytes())['samples']
    old = {}
    for name in ('p2-etfs.json', 'p2-stocks.json', 'p2-sectors.json', 'p2-holdouts-etfs.json', 'p2-holdouts-sectors.json'):
        for row in json.loads((signal_native.OUT/name).read_bytes()):
            old[row['item_id']] = row
    # Replace only result persistence. All oracle/calculation functions stay intact.
    signal_native.persist = lambda *args: None
    rows = []
    for family, prefixes in [('etfs', ('A196-', 'T42-')), ('stocks', ('F40-', 'E53-')), ('sectors', ('FSTA02-',))]:
        selected = [s for s in samples if s['item_id'].startswith(prefixes)]
        result = getattr(signal_native, family)(CentralStore(), selected, 'regression')
        freeze_json(destination/(family+'.json'), result)
        for row in result:
            prior = old[row['item_id']]
            for key in ('calculator_exact', 'saved_targets_exact', 'saved_receipts_exact'):
                assert row[key] == prior[key], (row['item_id'], key, 'previous behaviour changed')
        rows.extend(result)
    freeze_json(destination/'summary.json', {'definitions': len(rows),
        **{key: sum(bool(r[key]) for r in rows) for key in ('calculator_exact', 'saved_targets_exact', 'saved_receipts_exact')},
        'same_as_previous_evidence': True, 'account_replays': 0,
        'scope': '48 previously shared-src definitions; two prior private AER definitions are outside this regression harness'})
    print('previous native definitions unchanged', len(rows), flush=True)


if __name__ == '__main__':
    main()
