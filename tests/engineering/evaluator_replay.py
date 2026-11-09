"""Real-data check of the named evaluators against the inline code they replaced (skeleton step 3a).

Read-only. Each saved result is recomputed from its saved accounts twice: by the verbatim
782981d73 code (evaluator_oracle) and by quant_research.core.evaluation. The two must be equal
field by field (``new_equals_old``). Agreement with the saved file is recorded as well
(``equals_saved``); a saved file written by an older evaluator may differ for that reason only,
which the old-code recomputation shows.

``campaigns`` scans roots for <lane>/items/<item>/result.json. Inputs the result does not store
are read from its own record: the protocol and the stateful, absence and inactive marks from its
qualification, FIRE from its household block, true-Base pairing from its delivery id, and the
intervention count as saved. Accounts are read by SHA-checked manifest from the campaign's
_accounts and any --cache root.

``trials`` recomputes ordinary trial judgments (TREND61 oracle): daily returns from the saved
accounts as evaluate reads them, and the saved qualification provider output.

    python -B tests/engineering/evaluator_replay.py campaigns --root DIR [--root DIR] [--cache DIR] [--per-lane N] --output FILE
    python -B tests/engineering/evaluator_replay.py trials --trial-root DIR [--trial-root DIR] --output FILE
"""
import argparse
import collections
import json
import os
from pathlib import Path
import sys
import time
from datetime import datetime, timezone

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import evaluator_oracle as oracle  # noqa: E402
from quant_research.adapters.storage import RunStore, json_value, read_json, write_json  # noqa: E402
from quant_research.continuity.contracts import environment_identity, runtime_identity  # noqa: E402
from quant_research.continuity.execution import definitions, variants  # noqa: E402
from quant_research.core import evaluation  # noqa: E402
from quant_research.core.experiment import canonical_hash  # noqa: E402


def _json(value):
    return json.dumps(json_value(value), sort_keys=True, allow_nan=False)


def find_results(roots, per_lane):
    found = collections.defaultdict(list)
    for root in roots:
        for folder, subs, files in os.walk(root):
            subs[:] = sorted(s for s in subs if s not in ('accounts', '_accounts', 'objects'))
            if 'result.json' in files and Path(folder).parent.name == 'items':
                lane = Path(folder).parents[1].name
                if per_lane is None or len(found[lane]) < per_lane:
                    found[lane].append(Path(folder)/'result.json')
    return found


def _load(ref, caches):
    for cache in caches:
        if (Path(cache)/'accounts'/ref['account_id']/'manifest.json').exists():
            tables, _ = RunStore(cache).load_account(ref['account_id'], ref['identity'], required=True)
            return tables
    raise FileNotFoundError(ref['account_id'])


def campaign_row(path, extra_caches):
    saved = read_json(path)
    caches = [path.parents[3]/'_accounts', *extra_caches]
    accounts = {role: _load(ref, caches) for role, ref in saved['accounts'].items()}
    q = saved['qualification']
    check = {}
    if 'historical_absent_required_instruments' in q:
        check['historical_absence'] = {'required_instruments': q['historical_absent_required_instruments']}
    if q.get('implementation_status') == 'descriptive_not_activated':
        check['historical_inactive_rule'] = True
    stateful = 'target_interventions_status' in q
    base_daily, base_missing = None, None
    if 'delivery_comparison_id' in saved:
        base_daily = {}
        try:
            for role, ref in saved['base_accounts'].items():
                alias = saved.get('base_equivalences', {}).get(role, {}).get('native_role')
                base_daily[role] = accounts[alias] if alias else _load(ref, caches)
        except FileNotFoundError as missing:
            # A shared Base cache outside the given roots: every other field is still compared.
            base_daily, base_missing = None, str(missing)
    fire = 'household' in saved
    inputs = dict(interventions=saved['interventions'], comparison_protocol=q.get('comparison_protocol'), stateful=stateful)
    old = oracle.campaign_result(accounts, details={'_implementation_check': check}, base_daily=base_daily,
                                 delivery_spec={'comparison_id': saved['delivery_comparison_id']} if base_daily is not None else None,
                                 base_refs={}, base_equivalences={}, is_fire=fire, **inputs)
    new = evaluation.campaign_v1(accounts, implementation_check=check, base_daily=base_daily, fire=fire, **inputs)
    fields = [key for key in oracle.CAMPAIGN_FIELDS if key in old]
    return {'path': str(path), 'fields': fields, 'fire': fire, 'base_roles': len(base_daily or {}),
            'base_missing': base_missing,
            'protocol': inputs['comparison_protocol'], 'marks': sorted(check) + (['stateful'] if stateful else []),
            'new_fields_as_old': sorted(new) == sorted(fields),
            'new_equals_old': sorted(new) == sorted(fields) and all(_json(new[k]) == _json(old[k]) for k in fields),
            'equals_saved': {k: k in saved and _json(new[k]) == _json(saved[k]) for k in fields}}


def campaigns(roots, caches, per_lane, output):
    started = time.perf_counter()
    found = find_results(roots, per_lane)
    rows = {}
    for lane, paths in sorted(found.items()):
        rows[lane] = []
        for path in paths:
            try:
                rows[lane].append(campaign_row(path, caches))
            except Exception as error:  # recorded, never hidden
                rows[lane].append({'path': str(path), 'error': f'{type(error).__name__}: {error}'[:400]})
    summary = {lane: {'results': len(r), 'errors': sum('error' in x for x in r),
                      'new_equals_old': sum(x.get('new_equals_old') is True for x in r),
                      'all_fields_equal_saved': sum(bool(x.get('equals_saved')) and all(x['equals_saved'].values()) for x in r),
                      'fire': sum(x.get('fire') is True for x in r), 'with_base': sum(x.get('base_roles', 0) > 0 for x in r),
                      'base_missing': sum(bool(x.get('base_missing')) for x in r),
                      'descriptive': sum(x.get('protocol') == evaluation.DESCRIPTIVE_PROTOCOL for x in r),
                      'marks': dict(collections.Counter(m for x in r for m in x.get('marks', [])))}
               for lane, r in rows.items()}
    report = {'schema': 'evaluator_replay_campaigns_v1', 'roots': [str(r) for r in roots], 'caches': [str(c) for c in caches],
              'per_lane': per_lane, 'summary': summary, 'rows': rows, 'seconds': time.perf_counter()-started,
              'runtime_sha256': canonical_hash(runtime_identity()), 'environment': environment_identity(),
              'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(Path(output), report)
    return {'summary': summary, 'seconds': report['seconds']}


def trial_row(root):
    root = Path(root)
    request, bundle, saved = read_json(root/'request.json'), read_json(root/'accounts.json'), read_json(root/'evaluation.json')
    store, daily = RunStore(root), {}
    for key, ref in bundle['accounts'].items():
        tables, _ = store.load_account(ref['account_id'], ref['identity'], required=True)
        frame = tables['daily_equity'].copy(); frame['trade_date'] = pd.to_datetime(frame['trade_date'])
        daily[key] = frame.set_index('trade_date').daily_return
    roles = list(definitions(request))
    old_handoffs, new_handoffs = [], []
    old = oracle.benchmark_judgment(daily, request, roles, qualification_result=saved['qualification'], handoffs=old_handoffs)
    new = evaluation.benchmark_trial_v1(daily, mandate=request['mandate'], variants=list(variants(request['execution'])),
                                        roles=roles, trial_kind=request['trial']['kind'],
                                        qualify=lambda comparisons: saved['qualification'], verify_handoff=new_handoffs.append)
    keys = ('status', 'checks', 'comparisons', 'inference', 'qualification')
    return {'trial_root': str(root), 'status': new['status'],
            'new_equals_old': all(_json(new[k]) == _json(old[k]) for k in keys) and list(new['checks']) == list(old['checks'])
                              and new_handoffs == old_handoffs,
            'equals_saved': {k: _json(new[k]) == _json(saved[k]) for k in keys}}


def trials(trial_roots, output):
    started = time.perf_counter()
    rows = []
    for root in trial_roots:
        try:
            rows.append(trial_row(root))
        except Exception as error:
            rows.append({'trial_root': str(root), 'error': f'{type(error).__name__}: {error}'[:400]})
    report = {'schema': 'evaluator_replay_trials_v1', 'rows': rows, 'seconds': time.perf_counter()-started,
              'runtime_sha256': canonical_hash(runtime_identity()), 'environment': environment_identity(),
              'finished_at': datetime.now(timezone.utc).isoformat()}
    write_json(Path(output), report)
    return {'trials': len(rows), 'new_equals_old': sum(r.get('new_equals_old') is True for r in rows),
            'all_fields_equal_saved': sum(bool(r.get('equals_saved')) and all(r['equals_saved'].values()) for r in rows),
            'errors': [r for r in rows if 'error' in r], 'seconds': report['seconds']}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    c = commands.add_parser('campaigns')
    c.add_argument('--root', type=Path, action='append', required=True)
    c.add_argument('--cache', type=Path, action='append', default=[])
    c.add_argument('--per-lane', type=int)
    c.add_argument('--output', type=Path, required=True)
    t = commands.add_parser('trials')
    t.add_argument('--trial-root', type=Path, action='append', required=True)
    t.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == 'campaigns':
        result = campaigns(args.root, args.cache, args.per_lane, args.output)
    else:
        result = trials(args.trial_root, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main())
