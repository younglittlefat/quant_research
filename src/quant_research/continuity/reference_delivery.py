"""Read-only completion checks for an explicitly required reference matrix."""
from itertools import product
from collections import Counter
from pathlib import Path
from sys import float_info
import math

import pandas as pd
import pyarrow.parquet as parquet

from .contracts import require, verify_ref
from ..adapters.storage import read_json, json_value
from ..core.evaluation import metrics
from ..core.experiment import canonical_hash, EvidenceError
from ..runner import frame_identity


RESULT_SCHEMA = 'reference_matrix_result_v1'
DELIVERY_PREFIX = 'reference-matrix:'


def _same_review_metrics(actual, recorded):
    """Allow only floating-point roundoff after account bytes and identity match."""
    if not isinstance(recorded, dict) or actual.keys() != recorded.keys():
        return False
    for key, value in actual.items():
        other = recorded[key]
        if key == 'sessions':
            if type(other) is not int or value != other:
                return False
        elif value is None:
            if other is not None:
                return False
        elif (type(other) not in (int, float) or not math.isfinite(other)
              or not math.isclose(value, other, rel_tol=8*float_info.epsilon, abs_tol=8*float_info.epsilon)):
            return False
    return True


def inherit_completed(previous, state, workspace, *, store=None):
    """Link a frozen completed reference, never old candidate credit.

    This is a provenance check at task preparation. The ordinary progress and
    closeout checks still inspect every referenced account and review afresh.
    """
    current = state['versions'][state['active_version']]['mandate']
    plan_ref = current.get('reference_matrix_ref')
    if not plan_ref:
        return None, {'status': 'not_required'}
    if not previous:
        return None, {'status': 'unavailable', 'reason': 'no completed research task'}

    def document(ref):
        local = Path(workspace)/ref['path']
        path = (store.resolve(ref['sha256']) if store is not None and not local.is_file()
                else verify_ref(ref, workspace))
        return read_json(path)

    try:
        require(previous.get('status') == 'completed' and previous.get('scope') == 'research'
                and previous.get('lane') == state['lane'], 'prior task is not completed research in this lane')
        old = next((v['mandate'] for v in state['versions']
                    if v['sha256'] == previous.get('mandate_sha256')), None)
        require(old is not None, 'prior reference mandate is unavailable')
        require(old.get('reference_matrix_ref', {}).get('sha256') == plan_ref['sha256'],
                'reference plan changed')
        # Plan SHA binds reference inputs, windows and strategy definitions.
        # Current economic contract changes must not silently reuse that basis.
        for key in ('execution', 'benchmarks', 'constraints', 'treasury_reference_policy'):
            require(old.get(key) == current.get(key), 'reference economic basis changed: '+key)
        require((old.get('round6_reference_matrix_ref') or {}).get('sha256') ==
                (current.get('round6_reference_matrix_ref') or {}).get('sha256'),
                'original reference scope changed')
        plan = document(plan_ref)
        require(plan.get('schema') == 'reference_matrix_v1' and plan.get('lane') == state['lane'],
                'reference plan schema or lane differs')
        receipt = document(previous['closeout_ref'])
        require(receipt.get('task_status') == 'completed' and receipt.get('run_id') == previous['run_id']
                and receipt.get('lane') == state['lane'], 'prior closeout identity or status differs')
        frozen = document(receipt['result_ref'])
        require(frozen.get('run_id') == previous['run_id'] and frozen.get('lane') == state['lane']
                and frozen.get('scope') == 'research'
                and frozen.get('mandate_sha256') == previous['mandate_sha256'],
                'prior frozen result identity differs')
        delivered = frozen.get('delivery_progress') or {}
        matrix = delivered.get('reference_matrix') or {}
        require(delivered.get('ready') and matrix.get('ready') and matrix.get('required')
                and matrix.get('planned', 0) > 0
                and matrix.get('planned') == matrix.get('completed') == matrix.get('reviewed')
                and not matrix.get('missing_cells') and not matrix.get('errors'),
                'prior reference matrix was not fully completed and reviewed')
        matches = []
        for row in frozen.get('deliveries', []):
            if row.get('status') == 'completed' and row.get('item_id', '').startswith(DELIVERY_PREFIX):
                result = document(row['result_ref'])
                if result.get('schema') == RESULT_SCHEMA and result.get('plan_sha256') == plan_ref['sha256']:
                    matches.append(row['result_ref'])
        require(matches, 'prior completed result lacks the required reference delivery')
        provenance = {'run_id': previous['run_id'], 'closeout_ref': previous['closeout_ref'],
                      'frozen_result_ref': receipt['result_ref'], 'plan_sha256': plan_ref['sha256']}
        row = {'item_id': DELIVERY_PREFIX+'inherited-'+plan_ref['sha256'], 'classification': 'inherited',
               'status': 'completed', 'result_ref': matches[-1], 'inherited_from': provenance}
        return row, {'status': 'inherited', **provenance}
    except (EvidenceError, KeyError, ValueError, OSError, TypeError) as exc:
        return None, {'status': 'unavailable', 'reason': str(exc), 'run_id': previous.get('run_id')}


def _legacy_scope(plan, legacy, calendar):
    # Round6 is an existing contract, not an optional replacement plan. Names in
    # its source use cost2/delay2; execution plans may use cost/delay aliases.
    old = {c['cohort_id']:c for c in legacy['cohorts']}
    new = {c['cohort_id']:c for c in plan['cohorts']}
    require(set(old) == set(new) and len(old) == len(legacy['cohorts']),
            'reference plan shrinks or changes the original cohorts')
    require(Counter(s['role'] for s in plan['strategies']) ==
            {'deployed_base':1, 'treasury_reference':1, 'historical_reference':10},
            'reference plan changes the original twelve strategy roles')
    expected = {
        'normal':(1,1,False), 'cost2':(2,1,False), 'delay2':(1,2,False),
        'withdrawal':(1,1,True), 'withdrawal_cost2':(2,1,True), 'withdrawal_delay2':(1,2,True)}
    require(set(legacy['scenarios']) == set(expected), 'unrecognized original reference scenarios')
    actual = [tuple(s[k] for k in ('cost','delay','withdrawal')) for s in plan['scenarios'].values()]
    require(Counter(actual) == Counter(expected.values()), 'reference scenarios change the original contract')
    calendar = pd.DatetimeIndex(calendar)
    require(calendar.is_unique and calendar.is_monotonic_increasing, 'reference source calendar is invalid')
    for key, cohort in old.items():
        require(plan['initial_cash'] == cohort['initial_cash'], 'reference capital changes the original contract')
        sessions = calendar[(calendar >= cohort['start']) & (calendar <= cohort['end'])]
        require(len(sessions) >= 2 and sessions.equals(pd.DatetimeIndex(new[key]['sessions'])),
                'reference cohort differs from original window on the frozen market calendar')


def progress(body, state, workspace, *, store=None):
    """The frozen plan defines the denominator; a report or counter cannot fill it."""
    from .delivery import ANALYSIS_FIELDS
    version = next((v for v in state['versions'] if v['sha256'] == body.get('mandate_sha256')),
                   state['versions'][state['active_version']])
    mandate = version['mandate']
    plan_ref = mandate.get('reference_matrix_ref')
    legacy_ref = mandate.get('round6_reference_matrix_ref')
    output = {'required': bool(plan_ref or legacy_ref), 'ready': not (plan_ref or legacy_ref),
              'planned': 0, 'completed': 0, 'reviewed': 0, 'missing_cells': [], 'errors': []}
    if not output['required']:
        return output, []
    references = {}; paths = {}; documents = {}; target_hashes = {}

    def resolve(ref):
        key = (ref['path'], ref['sha256'])
        references[key] = ref
        if key not in paths:
            local = Path(workspace)/ref['path']
            if local.is_file() or store is None:
                paths[key] = verify_ref(ref, workspace)
            else:
                paths[key] = store.resolve(ref['sha256'])
        return paths[key]

    def document(ref):
        key = (ref['path'], ref['sha256'])
        if key not in documents:
            documents[key] = read_json(resolve(ref))
        return documents[key]

    def target_hash(ref, *, stored=False):
        path = resolve(ref)
        key = (ref['sha256'], stored)
        if key not in target_hashes:
            frame = pd.read_parquet(path)
            # ETF stores its indexed wide input with a named date column;
            # FIRE's long target table is already byte-for-byte the input frame.
            if stored and 'formation_date' in frame and 'target_weight' not in frame:
                frame = frame.set_index('formation_date').rename_axis(None)
            target_hashes[key] = frame_identity(frame)
        return target_hashes[key]

    try:
        legacy = document(legacy_ref) if legacy_ref else None
        if legacy:
            output['planned'] = 12*len(legacy.get('cohorts', []))*len(legacy.get('scenarios', []))
        if not plan_ref:
            output['errors'].append('legacy reference scope has no frozen strategy/account matrix')
            return output, list(references.values())
        plan = document(plan_ref)
        require(plan.get('schema') == 'reference_matrix_v1' and plan.get('lane') == body['lane'],
                'reference matrix schema or lane differs')
        require(plan['initial_cash'] > 0, 'reference matrix capital is missing')
        strategies = {s['strategy_id']: s for s in plan['strategies']}
        cohorts = {c['cohort_id']: c for c in plan['cohorts']}
        scenarios = plan['scenarios']
        require(strategies and cohorts and scenarios and
                len(strategies) == len(plan['strategies']) and len(cohorts) == len(plan['cohorts']),
                'reference matrix has missing or duplicate axes')
        if legacy:
            # Use the preserved market source rather than treating non-trading
            # requested boundary dates as if they were actual sessions.
            calendar = document(plan['calendar_ref'])['calendar']
            source = document(plan['calendar_source_ref'])
            require(source['entries']['market.json']['sha256'] == plan['calendar_ref']['sha256'],
                    'reference calendar differs from the frozen market source')
            calendar_source = canonical_hash(source)
            _legacy_scope(plan, legacy, calendar)
        strategy_targets = {}; definitions = {}
        for key, strategy in strategies.items():
            require(strategy.get('role'), 'reference strategy role is missing')
            definition = document(strategy['definition_ref'])
            definitions[key] = definition
            require(definition['strategy_id'] == key, 'reference definition names another strategy')
            by_cohort = definition.get('targets_by_cohort')
            require(not by_cohort or set(by_cohort) == set(cohorts), 'reference target cohorts differ')
            hashes = {}
            for cohort_id in cohorts:
                declared = by_cohort[cohort_id] if by_cohort else definition
                digest = target_hash(declared['targets_ref'])
                require(declared.get('targets_identity', digest) == digest, 'reference declared targets differ from original table')
                hashes[cohort_id] = digest
            strategy_targets[key] = hashes
        require(len({canonical_hash(v) for v in strategy_targets.values()}) == len(strategies),
                'duplicate reference strategy target definitions')
        for ref in plan.get('input_refs', []):
            resolve(ref)
        for cohort in cohorts.values():
            dates = pd.DatetimeIndex(cohort['sessions'])
            require(len(dates) >= 2 and dates.is_unique and dates.is_monotonic_increasing,
                    'reference cohort calendar is invalid')
        expected = set(product(strategies, cohorts, scenarios))
        cells = {c['cell_id']: c for c in plan['cells']}
        output['planned'] = len(expected)
        require(len(cells) == len(plan['cells']) == len(expected) and
                {(c['strategy_id'], c['cohort_id'], c['scenario']) for c in cells.values()} == expected,
                'reference plan omits or duplicates a required cell')
        require(len({c['account_id'] for c in cells.values()}) == len(cells),
                'one account cannot fill different reference cells')
        delivered = []
        for row in body.get('deliveries', []):
            if row['item_id'].startswith(DELIVERY_PREFIX):
                result = document(row['result_ref'])
                require(result.get('schema') == RESULT_SCHEMA, 'reference delivery schema differs')
                if result.get('plan_sha256') == plan_ref['sha256']:
                    delivered.append(result)
        if not delivered:
            output['missing_cells'] = list(cells)
            return output, list(references.values())
        result = delivered[-1]
        actual = {c['cell_id']: c for c in result['cells']}
        require(len(actual) == len(result['cells']) and set(actual) <= set(cells),
                'reference result has duplicate or unplanned cells')
        for cell_id, cell in cells.items():
            row = actual.get(cell_id)
            if not row or row.get('status') != 'completed':
                output['missing_cells'].append(cell_id)
                continue
            try:
                ref = row['manifest_ref']; manifest = document(ref)
                identity = manifest['identity']
                require(canonical_hash(identity) == cell['account_id'], 'reference account differs from frozen plan')
                require(identity['initial_cash'] == plan['initial_cash'], 'reference capital differs')
                require(not legacy or identity['sources'].get('fire') == calendar_source,
                        'reference account uses another market calendar source')
                require(identity['targets'] == strategy_targets[cell['strategy_id']][cell['cohort_id']],
                        'reference strategy targets differ from actual account')
                execution = identity.get('execution_session', {})
                strategy = strategies[cell['strategy_id']]
                definition = definitions[cell['strategy_id']]
                if definition.get('liquidity_mode'):
                    require(execution.get('strategy_id') == cell['strategy_id'] and
                            execution.get('definition_sha256') == strategy['definition_ref']['sha256'] and
                            execution.get('liquidity_mode') == definition['liquidity_mode'] and
                            manifest['audit'].get('sources', {}).get('liquidity_mode') == definition['liquidity_mode'],
                            'reference liquidity policy lacks explicit execution and audit binding')
                require(execution.get('strategy_id', cell['strategy_id']) == cell['strategy_id'] and
                        execution.get('definition_sha256', strategy['definition_ref']['sha256']) == strategy['definition_ref']['sha256'],
                        'reference strategy differs from actual execution definition')
                require(all(identity[k] == scenarios[cell['scenario']][k] for k in ('cost', 'delay', 'withdrawal')),
                        'reference scenario differs')
                require(manifest['audit'].get('status') == 'passed', 'reference account audit failed')
                require(plan['required_tables'] and 'daily_equity' in plan['required_tables'] and
                        set(plan['required_tables']) <= set(manifest['tables']), 'reference account tables missing')
                require('frozen_targets' in manifest['tables'], 'reference frozen targets table missing')
                account_dir = (Path(workspace)/ref['path']).parent.resolve()
                daily = None
                for name, table in manifest['tables'].items():
                    path = (account_dir/table['file']).resolve()
                    require(path.is_relative_to(account_dir), 'reference table escapes account')
                    table_ref = {'path': str(path), 'sha256': table['sha256']}
                    resolved = resolve(table_ref)
                    if name == 'frozen_targets':
                        require(target_hash(table_ref, stored=True) == identity['targets'],
                                'reference persisted targets differ from actual account identity')
                    info = parquet.read_metadata(resolved)
                    require(info.num_rows == table['rows'] and info.schema.to_arrow_schema().names == table['columns'],
                            'reference account table schema differs')
                    if name == 'daily_equity':
                        daily = pd.read_parquet(resolved)
                dates = pd.DatetimeIndex(daily.trade_date)
                require(dates.equals(pd.DatetimeIndex(cohorts[cell['cohort_id']]['sessions'])),
                        'reference account calendar differs')
                require(daily.daily_return.notna().all() and all(math.isfinite(v) and v > -1 for v in daily.daily_return),
                        'reference returns are invalid')
                output['completed'] += 1
                review = document(row['review_ref'])['cells'][row['review_key']]
                require(review['account_id'] == cell['account_id'] and review['manifest_sha256'] == ref['sha256'],
                        'reference review belongs to another account')
                require(_same_review_metrics(json_value(metrics(daily.daily_return)), review['metrics']),
                        'reference review metrics differ')
                require(set(review['analysis']) == set(ANALYSIS_FIELDS) and all(
                    isinstance(v, str) and v.strip() for v in review['analysis'].values()),
                    'reference economic analysis is incomplete')
                report = resolve(review['report_ref'])
                require(Path(review['report_ref']['path']).suffix == '.md' and report.read_text(encoding='utf-8').strip(),
                        'reference readable review missing')
                require(review['evidence_refs'], 'reference review evidence missing')
                for evidence_ref in review['evidence_refs']:
                    resolve(evidence_ref)
                output['reviewed'] += 1
            except (EvidenceError, KeyError, ValueError, OSError, TypeError) as exc:
                output['errors'].append({'cell_id': cell_id, 'reason': str(exc)})
        if store is not None:
            store.resolve_many(sorted({r['sha256'] for r in references.values()}))
        output['ready'] = (output['completed'] == output['reviewed'] == output['planned'] and
                           not output['errors'] and not output['missing_cells'])
    except (EvidenceError, KeyError, ValueError, OSError, TypeError) as exc:
        output['errors'].append({'reason': str(exc)})
    return output, list(references.values())
