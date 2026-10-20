"""Freeze valid prior-target history for the synthetic daily-carry delay case.

The original rejected fixture is retained. Only synthetic prehistory changes;
the account window, actual FIREReference engine, audits and three scenarios do
not. This never prepares Source, runs replay, or creates research authority.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path

from native_positive_execution_fixture import _checked, _ref, _save, _read


def materialize(source_ref, out):
    out = Path(out)
    if not str(out).startswith('\\\\') or out.exists():
        raise ValueError('A fresh NAS directory is required')
    original = _read(source_ref)
    _checked(original['bridge_ref'])
    case = deepcopy(next(c for c in original['cases']
        if c['case_id'] == 'fixture-positive-exchange-reference-daily-carry'))
    market = _read(case['market_ref'])
    targets = _read(case['targets_ref'])
    if (market['calendar'][0] != '2025-09-01' or targets['rows'][0][0] != '2025-09-01' or
            case['window'] != {'start': '2025-09-02', 'end': '2025-09-22'}):
        raise ValueError('The rejected complete fixture differs from its original contract')
    n = len(market['calendar'])
    for values in market['arrays'].values():
        if len(values) != n:
            raise ValueError('Synthetic market array/calendar length differs')
        values.insert(0, deepcopy(values[0]))
    market['calendar'].insert(0, '2025-08-29')
    targets['rows'][0][0] = '2025-08-29'
    targets['receipt']['formation_date'][0] = '2025-08-29'
    old_market, old_targets = case['market_ref'], case['targets_ref']
    case['market_ref'] = _save(out/'market-with-prior-session.json', market)
    case['targets_ref'] = _save(out/'targets-known-before-delay2.json', targets)
    case['case_id'] += '-valid-prior-target'
    case['market_window']['start'] = '2025-08-29'
    case['fixture_origin'] += '; explicit synthetic Aug29 prehistory for original two-session lag'
    case['input_refs'] = [r for r in case['input_refs'] if r not in (old_market, old_targets)]
    case['input_refs'] += [case['market_ref'], case['targets_ref'], source_ref, _ref(__file__)]
    case['provider']['config']['case_id'] = case['case_id']
    manifest = {'schema': original['schema'], 'bridge_ref': original['bridge_ref'], 'cases': [case],
        'original_rejected_input_manifest_ref': source_ref,
        'change': 'one synthetic history session and known target; complete original account window unchanged',
        'replay_calls': 0, 'Central_calls': 0, 'native_strategy_coverage_credit': 0,
        'future_research_authority': False}
    return _save(out/'inputs.json', manifest)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-manifest', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    source = _ref(args.source_manifest)
    if source['sha256'] != args.sha256:
        raise ValueError('Rejected fixture manifest does not match its frozen SHA')
    print(json.dumps(materialize(source, args.out)), flush=True)
