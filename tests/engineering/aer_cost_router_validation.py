"""Read-only I77 migration audit and independent same-input formula oracle.

Run with --source-manifest and a new --out on the isolated NAS tests root.
This engineering entry computes signals only and never creates an account.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research_signal_runtime.aer_cost_router import reference
from quant_research_signals import aer_cost_router as signal


AUDIT = Path('//FNOS/backtesting_archive/quant_research/audits/legacy-top10-migration-20261115/aer-i77-d01')


def indexed(frame):
    result = frame.copy()
    result['trade_date'] = pd.to_datetime(result.trade_date.astype(str).str.replace('-', ''), format='%Y%m%d')
    return result.set_index('trade_date').sort_index()


def checks(expected, actual):
    require(expected.index.equals(actual.index), 'oracle axes differ')
    return {key: {'rows': len(expected), 'equal': int(expected[key].eq(actual[key])
             .where(expected[key].notna() | actual[key].notna(), True).sum()),
             'max_abs_difference': float((expected[key].astype(float)-actual[key].astype(float)).abs().max())}
            for key in expected}


def old_saved_formula():
    audit = json.loads((AUDIT/'saved-artifact-formula-exact.json').read_bytes())
    refs = audit['sources']
    tables = {key: pd.read_csv(verify_ref(refs[key], Path.cwd()), low_memory=False,
                    **({'float_precision': 'round_trip'} if key == 'iter77_daily' else {}))
              for key in ('iter76_daily', 'iter76_ref', 'iter77_features', 'iter77_daily')}
    feature = indexed(tables['iter77_features'])
    records = []
    for cost in (3., 5., 10.):
        method = tables['iter76_daily']
        method = indexed(method.loc[method.method_id.eq('I76-A02') & method.cost_bps_per_side.eq(cost)])
        base = tables['iter76_ref']
        base = indexed(base.loc[base.cost_bps_per_side.eq(cost)])
        saved = tables['iter77_daily']
        saved = indexed(saved.loc[saved.item_id.eq('I77-D01') & saved.cost_bps_per_side.eq(cost)])
        dates = method.index.intersection(base.index).intersection(feature.index)
        base_return = base.loc[dates, 'reference_return'].fillna(0.)
        weight = method.loc[dates, 'overlay_weight'].fillna(0.).clip(0., 1.)
        increment = ((method.loc[dates, 'daily_return'].fillna(0.)-base_return)
                     / weight.mask(weight.abs().lt(.05), .05)).replace([np.inf, -np.inf], 0.).fillna(0.)
        edge = feature.loc[dates, 'cost_edge_5bps'].fillna(0.) + .25 * feature.loc[dates, 'score_gap'].fillna(0.)
        accepted = weight.where(edge.gt(2.*cost/10000.) | weight.lt(weight.shift().fillna(0.)), 0.)
        turnover = accepted.diff().abs().fillna(accepted.abs()) / 2.
        gross = base_return + accepted * increment
        fees = turnover * (cost/10000.)
        daily = gross-fees
        actual = pd.DataFrame({'overlay_weight': accepted, 'turnover': turnover, 'daily_return': daily,
                               'gross_return': gross, 'cost': fees, 'nav': (1.+daily).cumprod()})
        records.append({'cost_bps': cost, 'checks': checks(saved.loc[dates, actual.columns], actual)})
    return {'input_refs': refs, 'costs': records}


def lifecycle_oracle(close, shibor, margin, hsgt, yields):
    """Independent direct equations from the audited I75/I76 source definition."""
    def z(values, window=252):
        count = max(20, window//5)
        mean = values.rolling(window, min_periods=count).mean()
        std = values.rolling(window, min_periods=count).std(ddof=0)
        return ((values-mean)/std.replace(0., np.nan)).replace([np.inf, -np.inf], np.nan)
    raw_close = close.loc[signal.HISTORY_START:, list(signal.ROUTING_CODES)]
    close = raw_close.ffill()
    shibor, margin, hsgt, yields = [value.reindex(close.index).ffill()
                                  for value in (shibor, margin, hsgt, yields)]
    returns = close.pct_change(fill_method=None).fillna(0.)
    ret21 = close.pct_change(21, fill_method=None)
    margin_stress = z(-margin.rzye.diff(20)) + z(margin.rqye.diff(20))
    north_stress = z(-hsgt.north_money.rolling(20, min_periods=10).sum())
    basis = z(shibor.rate_1m-yields.yield_1y) + z(shibor.rate_1m.diff(5)) + z(shibor.rate_3m-shibor.rate_on)
    funding = z(shibor.rate_1m.diff(5), 126) + z(shibor.rate_on.diff(5), 126) + z(basis, 126)
    flow = z(margin_stress) + z(north_stress)
    price = z(-ret21['510300.SH']) + z(returns['510300.SH'].rolling(20, min_periods=10).std(ddof=0)*np.sqrt(252.))
    relief = z(-shibor.rate_1m.diff(10), 126) + z(margin.rzye.diff(10), 126) + z(hsgt.north_money.rolling(5, min_periods=3).sum(), 126)
    lifecycle = funding + flow + price - relief
    high = lifecycle.gt(lifecycle.rolling(252, min_periods=63).quantile(.78)).fillna(False)
    relief_high = relief.gt(relief.rolling(126, min_periods=40).quantile(.70)).fillna(False)
    scores = (.5*raw_close.pct_change(21, fill_method=None)
              + raw_close.pct_change(63, fill_method=None)
              + .5*raw_close.pct_change(126, fill_method=None))
    gaps = []
    for _, row in scores.iterrows():
        ranked = row.dropna().sort_values(ascending=False)
        gaps.append(float(ranked.iloc[0]-ranked.iloc[1]) if len(ranked) > 1 else 0.)
    gap = pd.Series(gaps, index=close.index)
    return pd.DataFrame({'lifecycle_score': lifecycle, 'lifecycle_z252': z(lifecycle.fillna(0.)),
                         'lifecycle_high': high, 'liquidity_relief_high': relief_high,
                         'd04_action': high | relief_high, 'equity_return': returns['510300.SH'],
                         'score_gap': gap, 'cost_edge_5bps': gap-.003})


def run(source_manifest, destination):
    root = Path(destination)
    require(not root.exists(), 'oracle evidence destination already exists')
    require(root.resolve().is_relative_to(Path('//FNOS/backtesting_archive/quant_research/tests/legacy-top10-migration-20261115/aer').resolve()),
            'oracle evidence must use its independent NAS engineering root')
    root.mkdir(parents=True)
    source_ref = reference(source_manifest)
    source = json.loads(Path(source_manifest).read_bytes())
    frames = {key: pd.read_parquet(verify_ref(source['tables'][key]['ref'], Path.cwd()))
                    .set_index('trade_date') for key in ('router_close', 'shibor', 'margin', 'hsgt', 'yields')}
    args = [frames[key] for key in ('router_close', 'shibor', 'margin', 'hsgt', 'yields')]
    expected, actual = lifecycle_oracle(*args), signal.lifecycle(*args)
    pd.testing.assert_frame_equal(actual, expected, check_exact=True)
    old = old_saved_formula()
    require(all(value['equal'] == value['rows'] for cost in old['costs'] for value in cost['checks'].values()),
            'saved I77 diagnostic formula differs')
    receipt = {'purpose': 'engineering signal-only migration audit', 'source_ref': source_ref,
               'same_source_lifecycle': checks(expected, actual), 'old_saved_diagnostic': old,
               'source_code': {str(Path(module.__file__).resolve()): file_hash(module.__file__)
                               for module in (signal,)}, 'oracle_code_ref': reference(__file__)}
    if source.get('parent_ref'):
        parent = json.loads(verify_ref(source['parent_ref'], Path.cwd()).read_bytes())
        parent_close = pd.read_parquet(verify_ref(parent['tables']['router_close']['ref'], Path.cwd())).set_index('trade_date')
        before = signal.lifecycle(parent_close, *args[1:])
        before_gate = (before.cost_edge_5bps.fillna(0.) + .25*before.score_gap.fillna(0.)).gt(.001)
        after_gate = (actual.cost_edge_5bps.fillna(0.) + .25*actual.score_gap.fillna(0.)).gt(.001)
        changed = before_gate.ne(after_gate)
        receipt['observed_source_impact'] = {
            'parent_ref': source['parent_ref'], 'state_comparison': checks(before, actual),
            'changed_cost_gate_sessions': int(changed.sum()),
            'changed_cost_gate_with_action': int((changed & actual.d04_action).sum()),
            'changed_dates': [str(day.date()) for day in actual.index[changed]],
            'target_condition': 'Only changed gate sessions with a positive nondeclining desired weight can change the target. Desired weight and all shadow statistics are unchanged for any fixed real cohort shadow. Exact cohort targets require the explicit completed shadow input.'}
    write_json(root/'receipt.json', receipt)
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-manifest', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    result = run(args.source_manifest, args.out)
    print(json.dumps({'lifecycle_rows': result['same_source_lifecycle']['lifecycle_score']['rows'],
                      'old_costs': 3, 'all_exact': True}))
