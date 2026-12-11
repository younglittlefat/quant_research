"""Return-blind AER245 target, lot, provider-parent and implementation audit."""
from copy import deepcopy
from pathlib import Path
import importlib.util
import json
import sys

import numpy as np
import pandas as pd

ROOT = Path.cwd().resolve()
RUN = 'research-82363f2af56c47d2acab6975598d0ac5'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
CODE = ROOT / 'tools/research' / RUN
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(CODE))

from quant_research.adapters.storage import Snapshot, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.lanes import aer_actual
from quant_research.continuity.implementation import prepare_check
from quant_research.adapters.admission import assess_feasibility
from aer_development_evaluation import target_activity, required_sleeve_feasibility
from provider import generate, REQUIRED, quote_panels

ref = session.reference
ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
mandate = read_json(ART / 'contract.json')
source = read_json(ART / 'source-audit.json')
defs = read_json(ART / 'frozen-designs.json')
assert defs['target_or_return_inspected_before_freeze'] is False
history = read_json(ART / 'history-readback-v2.json')
prior = {'gold_unconditional_overlay':('gold_core_overlay','frozen_AER240_provider'),'sector_diagonal_shrinkage':('sector_minvariance','frozen_AER240_provider')}
old_modules = {}
for key in {entry[1] for entry in prior.values()}:
    path = Path(history[key]['path'])
    spec = importlib.util.spec_from_file_location(key, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    old_modules[key] = (module, path)


def main():
    with session.session_scope(ledger) as timer, timer.stage('return_blind_target_probe'), Snapshot.reuse_scope():
        ledger.preflight()
        returns = pd.read_parquet(source['returns_ref']['path']).set_index('trade_date')
        returns.index = pd.to_datetime(returns.index)
        observed = pd.read_parquet(source['observed_ref']['path']).set_index('trade_date')
        observed.index = pd.to_datetime(observed.index)
        quote = pd.read_parquet(source['quote_ref']['path'])
        panels = quote_panels(quote)
        base_p = aer_actual.prepare({
            'workspace': ROOT, 'config': mandate['benchmarks']['deployed']['config'],
            'window': defs['window'], 'constraints': mandate['constraints'],
            'execution': mandate['execution']})
        base = base_p['targets']
        assert base.shape == (609, 44)
        rows = []
        parents = []
        for d in defs['definitions']:
            item, kind = d['item_id'], d['kind']
            folder = ART / 'candidates' / item
            targets = {}
            receipts = {}
            targets['information'], receipts['information'] = generate(base, returns, observed, d['candidate_kind'], 'information', panels)
            if kind in prior:
                old_kind, key = prior[kind]
                old, old_path = old_modules[key]
                old_required = old.REQUIRED[old_kind]['information']
                old_targets, old_receipt = old.generate(base, returns, observed, old_kind, 'information')
                targets['matched'], receipts['matched'] = generate(base, returns, observed, kind, 'matched', panels)
                assert float((old_targets - targets['matched']).abs().to_numpy().max()) == 0.0
                parent_provider = read_json(folder / 'providers.json')['matched']
                parent_provider['entrypoint']=ref(old_path)
                parent_provider['config']['kind'] = old_kind
                parent_provider['config']['role'] = 'information'
                replay = old.prepare({'workspace': ROOT, 'config': parent_provider['config'],
                                      'window': defs['window'], 'constraints': mandate['constraints'],
                                      'execution': mandate['execution']})['targets']
                diff_old = float((replay - targets['matched']).abs().to_numpy().max())
                assert diff_old == 0.0
                parents.append({'item_id': item, 'old_kind': old_kind,
                                'frozen_provider_ref': ref(old_path),
                                'same_source_target_cells': int(replay.size),
                                'maximum_absolute_gap': diff_old,
                                'scope': 'Old frozen provider reexecuted on current retained source; not old target-artifact byte identity.'})
                required = REQUIRED[kind]
            else:
                targets['matched'], receipts['matched'] = generate(base, returns, observed, kind, 'matched', panels)
                required = REQUIRED[kind]
            if kind=='realized_distribution_risk' and receipts['information'].loc[receipts['information'].risk_ready,'selected'].nunique()==1:
                receipts['information'].to_parquet(folder/'static-signal-receipt.parquet',index=False)
                write_json(folder/'zero-account-stop.json',{'item_id':item,'reason':'Frozen realized-cash score yields static selection; no candidate account, not N','candidate_accounts':0})
                print(json.dumps({'zero_account_static_stop':item}),flush=True)
                continue
            ready = receipts['information'].loc[receipts['information'].risk_ready, 'formation_date']
            assert len(ready) > 0
            start = pd.Timestamp(ready.iloc[0])
            cut = 417
            shorter, _ = generate(base.iloc[:cut], returns, observed, d['candidate_kind'], 'information', panels)
            assert targets['information'].iloc[:cut].equals(shorter), item
            roles = {}
            for role in ('information', 'matched'):
                t = targets[role]
                detail = {'decisions': base_p['sessions'], 'receipt': receipts[role],
                          'implementation': {'version': 2, 'signal_start': start.date().isoformat(),
                                             'required_instruments': list(required[role]),
                                             'participation': required[role]}}
                check = prepare_check(base_p['adapter'], t, detail,
                                      base_p['sessions'], mandate['constraints'])
                write_json(folder / ('prepare-check-' + role + '.json'), check)
                lots = required_sleeve_feasibility(t.loc[start:], base_p['adapter'].quotes['close'],
                                                    mandate['execution']['initial_cash'], list(required[role]))
                write_json(folder / ('lot-check-' + role + '.json'), lots)
                assert lots['passed'], (item, role, lots)
                required_targets = {}
                for code in required[role]:
                    positive = t.loc[start:, code].gt(0)
                    assert positive.any(), (item, role, code)
                    required_targets[code] = {'positive_target_days': int(positive.sum()),
                                               'first_positive_date': str(positive.idxmax().date()),
                                               'maximum_target_weight': float(t.loc[start:, code].max())}
                roles[role] = {'prepare_check_ref': ref(folder / ('prepare-check-' + role + '.json')),
                               'capital_feasibility': lots,
                               'required_targets': required_targets,
                               'mean_target_gross': float(t.loc[start:].sum(axis=1).mean())}
                receipts[role].to_parquet(folder / ('target-receipt-' + role + '.parquet'), index=False)
            activity = {other: target_activity(targets['information'],
                                               base if other == 'deployed' else targets['matched'],
                                               mandate['criteria'])
                        for other in ('deployed', 'matched')}
            diff = float((targets['information'] - targets['matched']).abs().to_numpy().max())
            assert diff > 1e-6, item
            sector_group = None
            row = {'item_id': item, 'signal_start': start.date().isoformat(),
                   'roles': roles, 'target_activity': activity,
                   'maximum_candidate_control_gap': diff,
                   'fallback_days': int(receipts['information'].base_fallback.sum()),
                   'prefix_invariant': True, 'candidate_accounts': 0,
                   'sector_group': sector_group,
                   'source_ref': ref(ART / 'source-audit.json')}
            write_json(folder / 'target-probe.json', row)
            rows.append({'item_id': item, 'signal_start': row['signal_start'],
                         'target_probe_ref': ref(folder / 'target-probe.json'),
                         'receipts': {role: ref(folder / ('target-receipt-' + role + '.parquet'))
                                      for role in ('information', 'matched')},
                         'target_events': {k: v['interventions'] for k, v in activity.items()},
                         'required': {role: list(required[role]) for role in ('information', 'matched')},
                         'sector_group': sector_group})
            plan = read_json(folder / 'probe-plan.json')
            direction = read_json(folder / 'direction-input.json')
            card = deepcopy(plan['feasibility'])
            card.update(decision='proceed_historical',
                        effective_events=int(activity['matched']['interventions']),
                        effective_events_unit='event_blocks_v2 substantive target events versus frozen necessary control; fills and power remain unknown',
                        reason='Source-ready causal target difference and first-positive lots inspected without candidate returns; formal gates remain unchanged.')
            assert card['effective_events'] > 0
            card = assess_feasibility(card, workspace=ROOT)
            plan['feasibility'] = card
            direction['feasibility'] = card
            plan['data_refs'] += [ref(folder / 'target-probe.json'),
                                  ref(folder / 'target-receipt-information.parquet'),
                                  ref(folder / 'target-receipt-matched.parquet'),
                                  ref(Path(__file__))]
            write_json(folder / 'plan-input.json', plan)
            write_json(folder / 'providers-final.json', read_json(folder / 'providers.json'))
            write_json(folder / 'direction-final.json', direction)
            print(json.dumps({'item': item, 'signal_start': row['signal_start'],
                              'target_events': {k: v['interventions'] for k, v in activity.items()},
                              'lots_pass': {role: roles[role]['capital_feasibility']['passed'] for role in roles}},
                             ensure_ascii=False), flush=True)
        write_json(ART / 'target-audit-full.json', {'rows': rows,
                   'base_preflight': base_p['source_preflight'],
                   'returns_computed': False, 'parent_target_checks': parents})
        write_json(REPORT / 'receipts/target-audit-summary.json', {
            'full_ref': ref(ART / 'target-audit-full.json'),
            'rows': [{'item_id': row['item_id'], 'signal_start': row['signal_start'],
                      'target_events': row['target_events'], 'required': row['required']}
                     for row in rows], 'parent_target_checks': parents,
            'scope': 'Full prepare checks and target receipts are in artifacts/NAS.'})
        defs['definitions']=[d for d in defs['definitions'] if any(r['item_id']==d['item_id'] for r in rows)]
        write_json(ART / 'active-designs.json', defs)


if __name__ == '__main__':
    main()
