"""Inspect executable target differences after formal freezing, before returns."""
from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd
from quant_research.continuity.execution import prepare
from quant_research.continuity.session import session_scope, load_session
from quant_research.continuity.contracts import require, verify_ref
from quant_research.adapters.storage import write_json, read_json
from workflow import context, RUN, trial_name


def main(workspace, model):
    root, out, report, ledger = context(workspace)
    state = ledger.status()['state']
    mandate = ledger.mandate(state)
    trial = state['trials'][trial_name(model)]
    task, _, _ = load_session(ledger)
    require(trial['experiment']['round_number'] == task['round_number'] == 56, 'task round mismatch')
    require(trial['round_key'] == task['round_key'], 'task key mismatch')
    req = {'mandate': mandate, 'lane': 'trend_following', 'execution': mandate['execution'], 'constraints': mandate['constraints'], 'window': trial['window']}
    with session_scope(ledger) as timer, timer.stage('frozen_target_precheck'):
        prepared = {k:prepare(v, req, root) for k,v in {'candidate':trial['candidate'], **trial['controls']}.items()}
        checks = {}
        for k,p in prepared.items():
            w = p['targets']
            checks[k] = {'preflight':p['adapter'].preflight(w,p['details']), 'max_gross':float(w.sum(axis=1).max()), 'max_asset':float(w.max().max()), 'mean_target_gross':float(w.sum(axis=1).mean())}
            require(checks[k]['max_asset'] <= .1875+1e-10, 'asset cap differs from plan')
        cw = prepared['candidate']['targets']
        changes = {k:int(((cw-p['targets']).abs()>1e-12).sum().sum()) for k,p in prepared.items() if k!='candidate'}
        require(changes['no_trend'] > 0 and changes['parent7'] > 0, 'candidate is degenerate against necessary references')
        q=pd.read_parquet(verify_ref(read_json(out/'source-before-design.json')['quotes_ref'],root))
        q=q[q.ts_code.isin(trial['candidate']['config']['symbols'])].sort_values(['ts_code','trade_date'])
        prev=q.groupby('ts_code').adjusted_close.shift(1)
        adjusted_open=q.open*q.adjusted_close/q.close
        residual=np.log(q.adjusted_close/prev)-np.log(adjusted_open/prev)-np.log(q.close/q.open)
        require(float(residual.abs().max())<1e-12,'overnight/intraday adjusted identity fails')
        record={'trial_id':trial['trial_id'],'round_number':56,'round_key':task['round_key'],'before_new_accounts':True,'checks':checks,'changed_coordinates':changes,'adjusted_log_identity_max_error':float(residual.abs().max()),'trace':prepared['candidate']['details']['formation_trace'].to_dict(orient='records')}
        write_json(out/'candidates'/model/'target-precheck.json',record)
        print(json.dumps({k:v for k,v in record.items() if k!='trace'},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--workspace',required=True);p.add_argument('--model',required=True);a=p.parse_args();main(a.workspace,a.model)
