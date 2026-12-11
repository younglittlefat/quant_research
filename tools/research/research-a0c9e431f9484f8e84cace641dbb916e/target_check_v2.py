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
    require(trial['experiment']['round_number'] == task['round_number'] == 60, 'task round mismatch')
    require(trial['round_key'] == task['round_key'], 'task key mismatch')
    req = {'mandate': mandate, 'lane': 'trend_following', 'execution': mandate['execution'], 'constraints': mandate['constraints'], 'window': trial['window'], 'implementation_checks': True}
    with session_scope(ledger) as timer, timer.stage('frozen_target_precheck'):
        prepared = {k:prepare(v, req, root, role=k) for k,v in {'candidate':trial['candidate'], **trial['controls']}.items()}
        checks = {}
        for k,p in prepared.items():
            w = p['targets']
            checks[k] = {'preflight':p['adapter'].preflight(w,p['details']), 'max_gross':float(w.sum(axis=1).max()), 'max_asset':float(w.max().max()), 'mean_target_gross':float(w.sum(axis=1).mean())}
            require(checks[k]['max_asset'] <= .1875+1e-10, 'asset cap differs from plan')
        cw = prepared['candidate']['targets']
        changes = {k:int(((cw-p['targets']).abs()>1e-12).sum().sum()) for k,p in prepared.items() if k!='candidate'}
        if model == 'breadth_gate':
            require(changes['no_trend'] == 0, 'breadth same-budget control should degenerate algebraically')
            require(changes['simple'] > 0 and changes['parent7'] > 0,
                    'breadth gate must differ from frozen no-gate simple and parent')
        else:
            require(changes['no_trend'] > 0 and changes['parent7'] > 0,
                    'selection candidate is degenerate against necessary references')
        record={'trial_id':trial['trial_id'],'round_number':60,'round_key':task['round_key'],'before_new_accounts':True,'checks':checks,'changed_coordinates':changes,'no_trend_degenerate_by_design':model=='breadth_gate','trace':prepared['candidate']['details']['formation_trace'].to_dict(orient='records'),'erc_solver':prepared['candidate']['details'].get('risk_parity_solver',pd.DataFrame()).to_dict(orient='records')}
        write_json(out/'candidates'/model/'target-precheck.json',record)
        print(json.dumps({k:v for k,v in record.items() if k not in ('trace','erc_solver')},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--workspace',required=True);p.add_argument('--model',required=True);a=p.parse_args();main(a.workspace,a.model)
