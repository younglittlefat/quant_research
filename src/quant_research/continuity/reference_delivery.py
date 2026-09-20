"""Read-only completion checks for an explicitly required reference matrix."""
from itertools import product
from pathlib import Path
import math

import pandas as pd
import pyarrow.parquet as parquet

from .contracts import require, verify_ref
from ..adapters.storage import read_json, json_value
from ..core.evaluation import metrics
from ..core.experiment import canonical_hash, EvidenceError


RESULT_SCHEMA = 'reference_matrix_result_v1'
DELIVERY_PREFIX = 'reference-matrix:'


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
    references = {}; paths = {}; documents = {}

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

    try:
        if not plan_ref:
            legacy = document(legacy_ref)
            output['planned'] = 12*len(legacy.get('cohorts', []))*len(legacy.get('scenarios', []))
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
        for strategy in strategies.values():
            require(strategy.get('role'), 'reference strategy role is missing')
            resolve(strategy['definition_ref'])
        require(len({s['definition_ref']['sha256'] for s in strategies.values()}) == len(strategies),
                'duplicate reference strategy definitions')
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
                require(all(identity[k] == scenarios[cell['scenario']][k] for k in ('cost', 'delay', 'withdrawal')),
                        'reference scenario differs')
                require(manifest['audit'].get('status') == 'passed', 'reference account audit failed')
                require(plan['required_tables'] and 'daily_equity' in plan['required_tables'] and
                        set(plan['required_tables']) <= set(manifest['tables']), 'reference account tables missing')
                account_dir = Path(ref['path']).parent.resolve()
                daily = None
                for name, table in manifest['tables'].items():
                    path = (account_dir/table['file']).resolve()
                    require(path.is_relative_to(account_dir), 'reference table escapes account')
                    resolved = resolve({'path': str(path), 'sha256': table['sha256']})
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
                require(json_value(metrics(daily.daily_return)) == review['metrics'], 'reference review metrics differ')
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
