"""Read the signed R63–R88 books and blind-test the signal functions on their frozen views."""
from functools import lru_cache
import json
from unittest.mock import patch

from scipy.stats import norm, skew, kurtosis
from quant_research.lanes.conformance import u6_ticker_rename_blind_test, u7_calendar_shift_blind_test
from quant_research_signal_runtime import trend_spiral
from quant_research_signals.model import SignalError
import ts88_09_debiased_audit as old
import ts88_09_scorecard as score
from spiral_full_reaudit import (CentralStore, ROOT, archive_root, checked, compare, daily, diag, metrics,
                                 moved, np, parquet, pd, read, sha256, signed_json)


def table(receipt,role,name,scenario='normal'):
    a, = [r for r in receipt['accounts'] if (r['role'],r['scenario'])==(role,scenario)]
    ref, = [r for r in a['tables'] if r['name']==name+'.parquet']
    return parquet(moved(ref['path']),ref['sha256'],ref['bytes'])


def transform(value, ids=None, days=0):
    step = pd.Timedelta(days=days)
    if isinstance(value,pd.DataFrame):
        frame = value.rename(columns=ids or {})
        if days:
            frame.index += step
            for c in frame.select_dtypes(include=['datetime64']).columns:
                frame[c] += step
        return frame
    if isinstance(value,pd.DatetimeIndex):
        return value+step
    if isinstance(value,dict):
        return {k:transform(v,ids,days) for k,v in value.items()}
    if isinstance(value,list):
        return [transform(v,ids,days) for v in value]
    return (ids or {}).get(value,value) if isinstance(value,str) else value


def blind_round(runtime,definition,receipt):
    # Collect the exact input groups selected by the normal production adapter.
    # Stop after the last requested signal, before constructing any financial account.
    roles = set(definition['candidates'].values())
    results = {}
    class SignalsCollected(Exception):
        pass
    def inspect_group(specs,view):
        for spec in specs:
            role, = spec.roles
            if role not in roles:
                continue
            fn = spec.mechanism
            actual = fn(view.values).targets['candidate']
            name = role+'-targets'
            account, = (r for r in receipt['accounts'] if (r['role'],r['scenario'])==(role,'normal'))
            if any(t['name']==name+'.parquet' for t in account['tables']):
                expected = table(receipt,role,name).set_index('index')
            else:
                t = table(receipt,role,'targets')
                expected = t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0.)
                expected = expected.reindex(index=actual.index,columns=actual.columns,fill_value=0.)
                # Rust stores scheduled target events, while the signal stream also carries holds.
                actual = actual.loc[view.values['decision_dates']]
                expected = expected.loc[actual.index]
            pd.testing.assert_frame_equal(actual,expected,check_names=False,check_freq=False,check_exact=True,
                                          check_index_type=False)
            try:
                ticker = u6_ticker_rename_blind_test(fn,view.values,lambda v,m:transform(v,m))
            except (SignalError,ValueError) as exc:
                ticker = dict(status='named_universe_rejected',hardcoded_identifier=True,reason=str(exc))
            calendar = u7_calendar_shift_blind_test(fn,view.values,lambda v,d:transform(v,days=d),shift_days=137)
            results[role] = {'U6':ticker,'U7':calendar}
        if results.keys()==roles:
            raise SignalsCollected()
        return [None]*len(specs)
    store = CentralStore(archive_root=archive_root())
    def resolve(ref):
        return store.resolve(ref['sha256'])
    with patch.object(trend_spiral.adapter,'build_signals_once',inspect_group):
        try:
            trend_spiral.prepare(runtime,definition,'continuous',resolve,opening_policy=old.opening_policy)
        except SignalsCollected:
            pass
    return results


def dsr(ret, cutoff):
    x = ret.to_numpy()
    if x.std(ddof=1)<1e-15:
        return None
    sr = x.mean()/x.std(ddof=1)
    variance = 1-skew(x)*sr+(kurtosis(x,fisher=False)-1)*sr**2/4
    return float(norm.cdf((sr-cutoff)*np.sqrt((len(x)-1)/variance)))


def trend_round(n, blind=True):
    audit = read(ROOT/'reports/trend-ts88-09-debiased-20261207/summary.json')
    hist = audit['C5']
    folder = old.round_folder(n)
    receipt = read(old.OUTPUT/f'verified/R{n}-continuous.json')
    if score.receipt_id(receipt)!=hist['verified_rounds'][str(n)]:
        raise ValueError(f'Historical receipt differs at R{n}')
    execn = signed_json(read(folder/'service-transport-v1.json')['plan_refs']['continuous'])['execution']
    source = execn.get('source_execution',execn)
    def frozen(prefix,ref):
        for p in folder.glob(prefix+'*.json'):
            raw = p.read_bytes()
            if sha256(raw).hexdigest()==ref['sha256']:
                return read(p)
        return read(CentralStore(archive_root=archive_root()).resolve(ref['sha256']))
    definition = frozen('definition',source['definition_ref'])
    tests = blind_round(frozen('runtime',definition['runtime_ref']),definition,receipt) if blind else {}
    @lru_cache(None)
    def ret(role,scenario='normal'):
        return daily(table(receipt,role,'daily_equity',scenario))
    @lru_cache(None)
    def exposure(role):
        a = table(receipt,role,'daily_account')
        return float((a.market_value/a.reported_nav).mean())
    rows = {}
    for key,role in definition['candidates'].items():
        controls = definition['controls'][key]
        peers = {r['role'] for r in receipt['accounts'] if r['scenario']=='normal'}
        controls = [r for r in controls if r in peers]
        parent = 'r87_commodity_jump_cash' if key=='TS88-09' else next(iter(controls),None)
        r = ret(role)
        with patch.object(score,'table',table):
            c2,c9,exp = score.books(receipt,role)
        c5 = {k:hist[k] for k in ('status','effective_n','pbo','spa_pvalue','expected_max_sharpe')}
        c5['dsr'] = dsr(r,c5['expected_max_sharpe'])
        flags = dict(C2=c2,C4=diag.c4_placebo_comparison(metrics(r),{p:metrics(ret(p)) for p in controls}),
                     C5=c5,C7=diag.c7_prospective_shrinkage([]),C9=c9)
        known = {'TS82-05':1,'TS85-09':2,'TS86-02':2,'TS87-06':3,'TS88-09':4}
        flags['C6'] = (diag.c6_patch_depth(audit['lineage'][:known[key]]) if key in known else
                       dict(status='unverified',reason='clause-level lineage not reconstructed'))
        if parent and exposure(parent)>0:
            flags['C8'] = dict(**diag.c8_equal_exposure_derisk(ret(parent),r,exp,exposure(parent)),
                               comparator=parent,comparison_basis='direct control',exposure=exp)
        if key=='TS88-09':
            for name in ('C1','C6','C10'):
                flags[name] = audit['diagnostics']['candidate_09']['flags'][name]
        comp = {}
        for base in ('family_mix','t43'):
            stresses = {label:dict(candidate=metrics(ret(role,s)),control=metrics(ret(base,s)))
                        for label,s in [('cost_2x','cost'),('delay_1d','delay')]}
            comp[base] = compare(r,ret(base),flags,stresses,receipt)
        rows[key] = dict(round=n,role=role,mechanism=definition['roles'][role]['mechanism'],
                         definition_sha256=source['definition_ref']['sha256'],receipt=score.receipt_id(receipt),
                         universe=definition['experiments'][role]['universe'],U4='universe_coverage_unknown',
                         **tests.get(role,{}),metrics=metrics(r),flags=flags,comparisons=comp)
    return rows


def run_rounds(recheck=False):
    from spiral_full_reaudit import write
    output = archive_root()/'quant_research/tests/spiral-full-reaudit-20261208/trend'
    for n in range(63,89):
        path = output/f'R{n}.json'
        if path.is_file() and not recheck:
            continue
        rows = trend_round(n)
        if path.is_file():
            if read(path)!=json.loads(json.dumps(rows,allow_nan=False)):
                raise ValueError(f'R{n} differs from the earlier engineering readback')
        else:
            write(path,rows)
        print(n,len(rows),flush=True)


if __name__=='__main__':
    run_rounds()

