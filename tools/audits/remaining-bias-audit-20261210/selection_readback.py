"""Recompute the largest estimable candidate-only PBO group per lane from frozen NAVs."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from itertools import combinations
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research_observatory.data import ObservatoryData

ROOT = Path(__file__).resolve().parent


def check(folder):
    load = lambda name: json.loads((folder/name).read_bytes())
    selection = load('selection.json')
    scope = {c['comparison_id']: c for c in load('scope.json')['comparisons']}
    evidence = {e['comparison_id']: e for r in selection['rows'] for e in r['evidence']}
    reader = ObservatoryData()
    groups = [g for g in selection['groups'] if g.get('c5',g.get('statistics',{})).get('pbo') is not None]
    group = max(groups,key=lambda g:(len(g.get('representative_order',g.get('representatives',[]))), g['sessions']))
    order = group.get('representative_order',group.get('representatives'))

    @lru_cache(maxsize=12)
    def dividend_store(cid):
        original = reader._json(scope[cid]['result_ref'])
        path = Path(original['engineering_archive'])
        old = Path('//FNOS/backtesting_archive')
        if path.is_relative_to(old):
            path = reader.store.archive_root / path.relative_to(old)
        return CentralStore(prefix=original['engineering_prefix'],archive_root=path)

    def nav(ref,cid):
        if folder.name == 'a_share_dividend_income':
            path = dividend_store(cid).object_path(ref['sha256'])
        else:
            path = reader.resolve_ref(ref)
        raw = path.read_bytes()
        assert sha256(raw).hexdigest() == ref['sha256']
        df = pd.read_parquet(BytesIO(raw),columns=['trade_date','daily_return'])
        return df.set_index('trade_date').daily_return

    columns = {}
    for cid in order:
        e = evidence[cid]
        if 'pairs' in e:
            e = next(p for p in e['pairs'] if p['group_id'] == group['group_id'])
        candidate = e.get('candidate',e.get('account'))
        base = e.get('base',e.get('base_account'))
        candidate_returns = nav(candidate['nav_ref'],cid)
        base_returns = nav(base['nav_ref'],cid)
        assert candidate_returns.index.equals(base_returns.index)
        columns[cid] = candidate_returns - base_returns
    matrix = pd.DataFrame(columns)
    assert len(matrix) == group['sessions'] and not matrix.isna().any().any()
    n = len(matrix)//8
    folds = np.repeat(np.arange(8),n)
    data = matrix.iloc[:len(folds)]
    failures = []
    for split in combinations(range(8),4):
        use = np.isin(folds,split)
        inside,outside = data.loc[use],data.loc[~use]
        score = inside.mean()/inside.std()
        rank = (outside.mean()/outside.std()).rank(method='average')/(len(order)+1)
        failures.append(float((rank[score == score.max()] <= .5).mean()))
    result = float(np.mean(failures))
    expected = group.get('c5',group.get('statistics'))['pbo']
    assert abs(expected-result) < 1e-10, (folder.name,expected,result)
    return dict(group_id=group['group_id'], lane=folder.name, candidate_columns=len(order),
                sessions=len(matrix), folds=len(failures), pbo=result)


if __name__ == '__main__':
    checked = [check(p.parent) for p in sorted(ROOT.glob('*/selection.json'))]
    (ROOT/'selection-readback.json').write_text(json.dumps(checked,indent=2)+'\n',encoding='utf-8')
    print(checked)
