"""Extend a frozen common-calendar search family before funding the next round."""
import json
from pathlib import Path

import pandas as pd

from quant_research.core.lookahead_diagnostics import deduplicate_behaviors
from quant_research_signal_runtime.dynamic_etf_round import registered_signals, _formation, market_input
from quant_research_signals.dynamic_etf import passive_weights
from .admit_research_orders import immutable, reference


def extend_search(spec, previous, panels, root, store, older_grids):
    def read(path):
        return json.loads(path.read_bytes())

    def resolve(ref):
        return store.resolve_many([ref['sha256']], expected_sizes={ref['sha256']:ref['bytes']})[ref['sha256']]

    def pin(path):
        ref = reference(path)
        store.register_objects([store.stage_object(path, ref['sha256'])])
        resolve(ref)
        return ref

    parent = read(previous/'protocol-freeze.json')
    history = pd.read_parquet(resolve(parent['historical_returns_ref']))
    scope = read(resolve(parent['historical_search_ref']))
    clock = history.index
    sample = clock[:-1:20]

    def weights(grid):
        last = {}
        rows = []
        for day in clock:
            last = grid.get(str(day.date()), last)
            if day in sample:
                rows.append(last)
        return pd.DataFrame(rows, index=sample).fillna(0.)

    old = {name:weights(grid) for name,grid in older_grids.items() if name in history}
    grids = read(previous/'studies/continuous_2020-grid.json')
    flags = read(previous/'diagnostics.json')[parent['candidate_ids'][0]]['flags']['C5']
    receipt = read(previous/'service/continuous_2020/verified.json')
    for role in flags['current_clusters']:
        name = parent['round_id']+'/'+role
        old[name] = weights(grids[role])
        account, = [a for a in receipt['accounts'] if a['role']==role and a['scenario']=='normal']
        ref, = [t for t in account['tables'] if t['name']=='daily_equity.parquet']
        table = Path(ref['path'])
        if not table.is_file():
            table = resolve(ref)
        if reference(table) != {k:ref[k] for k in ('sha256','bytes')}:
            raise ValueError('previous representative return table changed')
        row = pd.read_parquet(table).set_index('trade_date').daily_return
        row.index = pd.to_datetime(row.index)
        history[name] = row.loc[clock]

    factor = market_input(panels, spec['signals'].values())
    current = {}
    for role, fn in registered_signals(spec).items():
        rule = spec['signals'][role]
        for control in (False, True):
            prior = frozenset()
            grid = {}
            for date in clock[:-1:rule['step']]:
                prior = _formation(panels, panels['price'].index.get_loc(date), rule, fn, prior, control, factor=factor)
                grid[str(date.date())] = dict.fromkeys(prior,1/len(prior)) if prior else {}
            current[role+('-control' if control else '')] = weights(grid)
    for base in spec['passives']:
        for step in spec['grids']:
            current[f'{base}-{step}'] = weights({str(d.date()):passive_weights(
                panels['liquidity'].loc[d], top=20 if base=='Passive-Top20-Liq' else None)
                for d in clock[:-1:step]})
    groups = deduplicate_behaviors({**current, **old}, promoted_controls=spec.get('promoted_controls', ()))['clusters']
    for group in groups.values():
        historical = [r for r in group if r in old]
        # Replace at most one already-counted identity per new representative.
        # Previously exposed controls retain their historical search penalty.
        drop = historical[:1] if any(r in current for r in group) else []
        history.drop(columns=drop, inplace=True)
    retained_n = parent['effective_search_count'] - sum(r not in history for r in old)
    hp = root/'historical-returns.parquet'
    history.to_parquet(hp)
    sp = root/'historical-search.json'
    immutable(sp, dict(effective_n=retained_n, historical_instruments=sorted(set(scope['historical_instruments']).union(*(v.columns for v in old.values()))),
                       prior_effective_n=parent['effective_search_count'], combined_clusters=groups,
                       prior_protocol_ref=reference(previous/'protocol-freeze.json')))
    count = deduplicate_behaviors(current, promoted_controls=spec.get('promoted_controls', ()))['effective_n']
    return dict(historical_returns_ref=pin(hp), historical_search_ref=pin(sp), effective_search_count=retained_n+count)
