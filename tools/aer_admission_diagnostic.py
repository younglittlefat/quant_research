"""Registered real-input Base admission, never an alpha experiment.

Executes only AST-selected numerical functions from the captured deployment
source, with no import of the old platform into the new framework.
"""
import ast
import argparse
from pathlib import Path
from types import SimpleNamespace
import time
from typing import Any

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import prepare, variants
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash
from quant_research.runner import account_identity, execute_account

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-continuous-v1'


def numerical_function(path, name, namespace):
    tree = ast.parse(Path(path).read_text(encoding='utf-8'))
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    module = ast.Module(body=[node], type_ignores=[])
    exec(compile(module, str(path), 'exec'), namespace)
    return namespace[name]


def label_audit(capture, out):
    frame = pd.read_parquet(capture/'feature_frame.parquet')
    spec = SimpleNamespace(**read_json(capture/'model_spec.json'))
    spec.feature_columns = tuple(spec.feature_columns)
    ns = {'np':np,'pd':pd,'Any':Any}
    base = capture/'code/scripts/research/adaptive_etf_rotation/attribution'
    fit = numerical_function(base/'adaptive_etf_rotation_state_model_walk_forward_audit.py', 'fit_ridge_predict', ns)
    live = numerical_function(capture/'code/web_api/services/research_top1_signal_adaptive_etf.py', '_walk_forward_predictions_for_live', ns)
    full, _ = live(feature_frame=frame, model_spec=spec, fit_ridge_predict=fit)
    # The label needs at least the date 20 rows later. The shadow trace itself
    # includes next_date returns, so this is a lower bound, not optimistic proof.
    endpoint = frame.trade_date.shift(-20)
    detail, boundaries = [], []
    for year in sorted(full.trade_date.dt.year.unique()):
        test = full[full.trade_date.dt.year.eq(year)]
        cutoff = test.trade_date.min()
        if cutoff < pd.Timestamp('2021-07-01'): continue
        included = frame.trade_date.lt(pd.Timestamp(year=int(year),month=1,day=1)) & frame[list(spec.feature_columns)+[spec.target_column]].notna().all(axis=1)
        future = included & endpoint.gt(cutoff)
        # Same feature values and same code; change only labels that were not
        # yet available, leaving all matured labels unchanged.
        prefix = frame[frame.trade_date.le(cutoff)].copy()
        prefix.loc[endpoint.reindex(prefix.index).gt(cutoff),spec.target_column] = np.nan
        observed, _ = live(feature_frame=prefix,model_spec=spec,fit_ridge_predict=fit)
        a = float(test.iloc[0].model_score)
        b = float(observed.loc[observed.trade_date.eq(cutoff),'model_score'].iloc[0])
        boundaries.append({'prediction_date':str(cutoff.date()),'future_ended_training_labels':int(future.sum()),
            'full_history_score':a,'available_label_score':b,'score_difference':a-b,
            'threshold_class_changed':bool((a>-.0025)!=(b>-.0025)),
            'interpretation':'information-set sensitivity, not an alternative strategy return'})
        detail.extend({'prediction_date':str(cutoff.date()),'training_row':str(frame.loc[i,'trade_date'].date()),
            'label_end_lower_bound':str(endpoint.loc[i].date())} for i in frame.index[future])
    pd.DataFrame(detail).to_csv(out/'future_training_labels.csv',index=False,encoding='utf-8')
    result = {'status':'failed' if any(r['future_ended_training_labels'] for r in boundaries) else 'no_failure_observed',
        'boundaries':boundaries,'feature_rows':len(frame),'candidate_returns_computed':False,
        'scope':'actual captured feature frame and exact current daily model function; source versions are current, not historical first vintages',
        'old_check_boundary':'old train-row date < test-row date does not test label endpoint maturity',
        'repair_boundary':'purging or daily refitting changes historical model identity; it cannot silently become the unchanged production Base'}
    write_json(out/'label_audit.json',result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--trial', default='AER-BASE-ADMISSION-01')
    args = parser.parse_args()
    ledger = MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    state = ledger.status()['state']
    trial = state['trials'][args.trial]
    assert trial['diagnostic_code_ref']['sha256'] == file_hash(Path(__file__))
    lease = ledger.claim(trial['trial_id'],owner='primary-agent',lease_seconds=1800)
    token = lease['token']
    started = time.perf_counter()
    output = OUT/args.trial
    output.mkdir(exist_ok=False)
    try:
        m = ledger.mandate(state)
        request = {'lane':state['lane'],'window':trial['window'],'execution':m['execution'],
            'constraints':m['constraints'],'data_refs':trial['data_refs'],'experiment':{}}
        p = prepare(m['benchmarks']['deployed'],request,ROOT)
        store = RunStore(output)
        legacy = ROOT/'artifacts/legacy/references'
        original = read_json(legacy/'manifest.json')
        references, checks, statistics = {}, [], {}
        for variant,(cost,delay) in variants(m['execution']).items():
            identity = account_identity(p['adapter'],p['targets'],p['details'],cost=cost,delay=delay,withdrawal=False)
            account = canonical_hash(identity)
            _, references[variant] = execute_account(p['adapter'],store,store,account,identity,p['targets'],p['details'],cost=cost,delay=delay,withdrawal=False)
            tables,_ = store.load_account(account,identity,required=True)
            statistics[variant] = metrics(tables['daily_equity'].daily_return)
            if delay != 1: continue
            name = 'aer_base_cost'+str(20 if cost > 1 else 5)
            for key,entry in original['accounts'][name].items():
                a = pd.read_parquet(legacy/entry['file'])
                b = tables[key]
                columns = [c for c in a if c not in {'item_id','reason','target_id'}]
                sort = [c for c in ['trade_date','formation','ts_code','event_id','phase','acquired'] if c in columns]
                left = a[columns].sort_values(sort,kind='stable').reset_index(drop=True) if sort else a[columns]
                right = b[columns].sort_values(sort,kind='stable').reset_index(drop=True) if sort else b[columns]
                pd.testing.assert_frame_equal(left,right,check_dtype=False,check_exact=False,atol=1e-8,rtol=1e-12)
                checks.append({'account':name,'table':key,'rows':len(a),'status':'passed','reference_sha256':file_hash(legacy/entry['file'])})
        write_json(output/'accounts.json',references)
        labels = label_audit(OUT/'deployment-capture',output)
        result = {'account_parity':'passed','tables':checks,'fixed_account_metrics':statistics,
            'label_maturity':labels['status'],'admission_passed':False,
            'status':'blocked_base_signal_qualification','candidate_result':None,
            'interpretation':'Exact historical target-account reproduction succeeded; current deployed historical signal/PIT bridge is not certified.',
            'plan_hash':trial['plan_hash'],'mandate_sha256':state['versions'][trial['version']]['sha256']}
        write_json(output/'result.json',result)
        bundle = CentralStore().freeze_tree(output)
        elapsed = time.perf_counter()-started
        usage = {'seconds':elapsed,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in output.rglob('*') if p.is_file())}
        reflection = {'observed':result['interpretation'],
            'explanation':'Account identity was reproducible but annual training consumed future-ended labels. Old leakage pass checked row dates only. Current provider revisions and 62 daily records cannot recreate all historical information sets.',
            'next_action':'Audit actual recorded signal evidence and prefix reconstruction; do not run candidate returns until the exact Base bridge is admissible.',
            'memory_application':'Preserve old numbers and pass flags as historical evidence with a newly documented boundary; preserve iter193/194/195 quotas.'}
        ledger.finish(token,outcome={'finding':result,'evidence_refs':[bundle]},usage=usage,reflection=reflection)
        write_json(OUT/'handoff-after-admission.json',ledger.handoff())
        print({'status':result['status'],'parity_tables':len(checks),'label_boundaries':len(labels['boundaries']),'seconds':elapsed})
    except Exception as exc:
        ledger.fail(token,kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    main()
