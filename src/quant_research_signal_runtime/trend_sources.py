"""Append a reviewed, event-free ETF tail without rewriting frozen history.

This narrow path requires observed bars, unchanged factors and reviewed event
evidence. A dividend, split, missing bar or unresolved notice needs a separate
source adjudication; none is silently filled by this builder.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.markets import trend_account


def reference(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def rpc_frame(ref, workspace):
    value = json.loads(verify_ref(ref, workspace).read_bytes())
    require(value.get('code') == 0 and isinstance(value.get('data'), dict), 'source RPC did not succeed')
    return pd.DataFrame(value['data']['items'], columns=value['data']['fields'])


def extend_event_free_market(declaration, destination, *, workspace=None):
    workspace = Path(workspace or Path.cwd())
    root = Path(destination)
    require(not root.exists(), 'trend source destination already exists')
    parent_ref = declaration['parent_runtime_ref']
    parent = json.loads(verify_ref(parent_ref, workspace).read_bytes())
    symbols = list(declaration['symbols'])
    require(symbols and len(set(symbols)) == len(symbols), 'invalid trend source pool')
    review = json.loads(verify_ref(declaration['review_ref'], workspace).read_bytes())
    require(review.get('status') == 'reviewed' and review.get('symbols') == symbols
            and review.get('events') == [] and review.get('unresolved') == []
            and review.get('limitations'), 'trend tail event review is incomplete')
    for ref in review['evidence_refs']:
        verify_ref(ref, workspace)
    calendar = rpc_frame(declaration['calendar_ref'], workspace)
    calendar['date'] = pd.to_datetime(calendar.cal_date, format='%Y%m%d')
    tail_days = pd.DatetimeIndex(sorted(calendar.loc[calendar.is_open.eq(1), 'date'].unique()))
    tail_days = tail_days[tail_days > pd.Timestamp(parent['dates'][-1])]
    require(len(tail_days) and str(tail_days[0].date()) == review['start']
            and str(tail_days[-1].date()) == review['end'], 'trend tail calendar differs from review')
    days = [*parent['dates'], *tail_days.strftime('%Y-%m-%d')]
    quotes = pd.read_parquet(verify_ref(parent['sources']['quotes'], workspace))
    quotes = quotes[quotes.ts_code.isin(symbols)].copy()
    require(set(quotes.ts_code) == set(symbols), 'trend parent lacks requested symbols')
    fields = {}
    raw_refs = [parent_ref, declaration['calendar_ref'], declaration['review_ref']]
    keys = ['trade_date', 'ts_code']
    for name in ('daily', 'adjustment', 'limit'):
        refs = declaration[name+'_refs']
        raw_refs.extend(refs)
        frame = pd.concat([rpc_frame(ref, workspace) for ref in refs], ignore_index=True)
        frame = frame[frame.ts_code.isin(symbols)].copy()
        frame['trade_date'] = pd.to_datetime(frame.trade_date, format='%Y%m%d')
        require(not frame.duplicated(keys).any(), 'duplicate trend source rows', kind=name)
        expected = pd.MultiIndex.from_product([tail_days, symbols], names=keys)
        require(set(frame.set_index(keys).index) == set(expected), 'incomplete trend source grid', kind=name)
        fields[name] = frame.set_index(keys).reindex(expected).reset_index()
    tail = fields['daily'].merge(fields['adjustment'], on=keys, validate='one_to_one').merge(
        fields['limit'], on=keys, validate='one_to_one')
    positive = ['open', 'high', 'low', 'close', 'pre_close', 'adj_factor', 'up_limit', 'down_limit']
    require(np.isfinite(tail[positive]).all().all() and tail[positive].gt(0).all().all()
            and np.isfinite(tail[['vol', 'amount']]).all().all() and tail[['vol', 'amount']].ge(0).all().all(),
            'invalid observed trend tail price/volume')
    previous = quotes.sort_values('trade_date').groupby('ts_code').last()
    require(tail.adj_factor.eq(tail.ts_code.map(previous.adj_factor)).all(),
            'factor change needs explicit corporate-action adjudication')
    for ref in declaration['dividend_refs']:
        frame = rpc_frame(ref, workspace)
        require(not frame.ts_code.isin(symbols).any(), 'dividend needs explicit corporate-action adjudication')
        raw_refs.append(ref)
    for key in ('listed_date', 'instrument_type'):
        tail[key] = tail.ts_code.map(previous[key])
    for key in ('open', 'high', 'low', 'close', 'pre_close', 'vol', 'amount', 'adj_factor'):
        tail['observed_'+key] = tail[key]
    tail['volume_shares'], tail['amount_cny'] = tail.vol*100, tail.amount*1000
    tail['adjusted_close'] = tail.close*tail.adj_factor
    tail['valuation_only'] = False
    for key in ('opening_halt', 'full_session_halt', 'afternoon_halt'):
        tail[key] = False
    for halt in review.get('known_halts', []):
        hit = tail.ts_code.eq(halt['symbol']) & tail.trade_date.eq(pd.Timestamp(halt['date']))
        require(hit.sum() == 1 and halt['flag'] in ('opening_halt', 'afternoon_halt'), 'invalid reviewed intraday halt')
        tail.loc[hit, halt['flag']] = True
    tail['source_admitted'] = tail['source_checks_passed'] = True
    require(set(quotes.columns) <= set(tail.columns), 'tail cannot reproduce the parent quote schema')
    combined = pd.concat([quotes, tail[quotes.columns]], ignore_index=True)
    pd.testing.assert_frame_equal(combined.iloc[:len(quotes)].reset_index(drop=True),
                                  quotes.reset_index(drop=True), check_exact=True)
    root.mkdir(parents=True)
    combined.to_parquet(root/'quotes.parquet', index=False)
    events = json.loads(verify_ref(parent['sources']['events'], workspace).read_bytes())
    write_json(root/'events.json', [event for event in events if event['symbol'] in symbols])
    write_json(root/'calendar.json', {'sessions': days, 'parent_ref': parent['sources']['calendar'],
                                     'extension_ref': declaration['calendar_ref']})
    write_json(root/'event-proofs.json', {'parent_ref': parent['sources']['event_proofs'],
                                         'extension_review_ref': declaration['review_ref']})
    refs = {key: reference(root/name) for key, name in (
        ('quotes', 'quotes.parquet'), ('events', 'events.json'), ('calendar', 'calendar.json'),
        ('event_proofs', 'event-proofs.json'))}
    cohorts = {}
    for name, sessions in [('continuous', days), *[(f'cash_start_{year}', [d for d in days if d.startswith(str(year))])
                                                   for year in range(2020, int(days[-1][:4])+1)]]:
        folder = root/name
        folder.mkdir()
        runtime = {'dates': sessions, 'sources': refs, 'initial_cash': 100000.,
                   'parent_runtime_ref': parent_ref, 'source_review_ref': declaration['review_ref'],
                   'configuration': parent['configuration'], 'configuration_sha256': parent['configuration_sha256'],
                   'pool': parent['pool'], 'pool_sha256': parent['pool_sha256']}
        write_json(folder/'runtime.json', runtime)
        runtime_ref = reference(folder/'runtime.json')
        gate = {'status': 'passed', 'source_gate_before_candidate_design': True, 'initial_cash': 100000.,
                'ready_symbols': symbols, 'runtime_ref': runtime_ref, 'account_code_refs': [reference(trend_account.__file__)],
                'scope': 'source schema and reviewed event-free extension; execution admission is separate',
                'limitations': review['limitations'], 'source_refs': raw_refs}
        write_json(folder/'admission.json', gate)
        cohorts[name] = {'window': {'start': sessions[0], 'end': sessions[-1]}, 'assets': symbols,
                         'references': {**refs, 'runtime': runtime_ref, 'admission': reference(folder/'admission.json')}}
    result = {'schema': 'trend_event_free_extension_v1', 'cohorts': cohorts, 'source_refs': raw_refs,
              'symbols': symbols, 'parent_rows_unchanged': len(quotes), 'added_rows': len(tail),
              'limitations': review['limitations'], 'source_code_ref': reference(__file__)}
    write_json(root/'preparation.json', result)
    return result
