"""Repeat the two main FIRE selection diagnostics using only candidate behaviors."""
import json
from pathlib import Path

import pandas as pd

from quant_research.core.lookahead_diagnostics import _c5_family
from quant_research_observatory.data import ObservatoryData


HERE = Path(__file__).resolve().parent


def returns(reader, book):
    path = reader.resolve_ref(book['nav_ref'])
    return pd.read_parquet(path, columns=['trade_date', 'daily_return']).set_index('trade_date').daily_return


def evaluate(reader, group):
    candidates = {c['comparison_id'] + '/' + c['role'] for c in group['candidates']}
    # The frozen complete-link clustering processes all candidates before any controls.
    reps = [key for key in group['representative_order'] if key in candidates]
    assert len(reps) == group['behavior_clusters_with_candidate']
    frame = pd.DataFrame({key: returns(reader, group['representative_account_refs'][key]) for key in reps})
    base = returns(reader, group['base'])
    assert frame.index.equals(base.index) and not frame.isna().any().any()
    result = _c5_family(frame, [reps[0]], len(reps), base, None, 8, 20, 1000, 1964053)[reps[0]]
    return dict(group_id=group['group_id'], scenario=group['scenario'], candidate_count=len(candidates),
                candidate_behavior_count=len(reps), sessions=len(base), pbo=result['pbo'],
                spa_pvalue=result['spa_pvalue'], cscv_folds=result['cscv_folds'],
                all_role_pbo=group['c5']['pbo'], all_role_spa_pvalue=group['c5']['spa_pvalue'])


if __name__ == '__main__':
    selection = json.loads((HERE / 'selection.json').read_bytes())
    reader = ObservatoryData()
    results = []
    for scenario in ('normal', 'withdrawal'):
        groups = (g for g in selection['groups'] if g['scenario'] == scenario and g['cohort'] == 'continuous')
        group = max(groups, key=lambda g: (g['observed_candidate_count'], g['sessions']))
        results.append(evaluate(reader, group))
    (HERE / 'candidate-sensitivity.json').write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(results)
