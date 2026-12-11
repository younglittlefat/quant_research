"""After registration and before accounts, verify all frozen roles and material changes."""
import argparse,json
from quant_research.continuity.execution import prepare
from quant_research.continuity.implementation import prepare_check
from quant_research.continuity.session import session_scope,load_session
from quant_research.continuity.contracts import require
from quant_research.adapters.storage import write_json
from workflow_v2 import context,trial_name

def main(workspace,model):
 root,out,report,ledger=context(workspace);state=ledger.status()['state'];m=ledger.mandate(state);trial=state['trials'][trial_name(model)];task,_,_=load_session(ledger)
 require(trial['round_key']==task['round_key'] and task['round_number']==61,'wrong round')
 req={'mandate':m,'lane':'trend_following','execution':m['execution'],'constraints':m['constraints'],'window':trial['window'],'implementation_checks':True}
 with session_scope(ledger) as timer,timer.stage('frozen_target_precheck'):
  prepared={k:prepare(v,req,root,role=k) for k,v in {'candidate':trial['candidate'],**trial['controls']}.items()}
  checks={}
  for role,p in prepared.items():
   w=p['targets'];declaration=p['details'].get('implementation')
   # Old frozen references preserve their prior declarations; do not retrofit their bytes.
   implementation=prepare_check(p['adapter'],w,p['details'],p['adapter'].sessions,m['constraints']) if declaration else None
   checks[role]={'preflight':p['adapter'].preflight(w,p['details']),'max_asset':float(w.max().max()),'max_gross':float(w.sum(axis=1).max()),'mean_target_gross':float(w.sum(axis=1).mean()),'implementation':implementation,'legacy_no_declaration':declaration is None}
   require(checks[role]['max_asset']<=.1875+1e-10,'asset cap violated')
  cw=prepared['candidate']['targets'];changes={k:int(((cw-p['targets']).abs()>1e-12).sum().sum()) for k,p in prepared.items() if k!='candidate'}
  require(changes['no_trend']>0 and changes['parent7']>0,'degenerate comparison')
  if 'direct_parent' in changes:require(changes['direct_parent']>0,'new allocation erased by caps')
  if model=='liquidity_recovery':require(changes['simple']>0,'turnover component erased')
  record={'trial_id':trial['trial_id'],'round_number':61,'round_key':task['round_key'],'before_new_accounts':True,'checks':checks,'changed_coordinates':changes,'trace':prepared['candidate']['details']['formation_trace'].to_dict(orient='records')}
  write_json(out/'candidates'/model/'target-precheck.json',record)
  print(json.dumps({'trial':trial['trial_id'],'changes':changes,'roles':{k:{f:v[f] for f in ['max_asset','mean_target_gross','legacy_no_declaration']} for k,v in checks.items()}}))

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--workspace',required=True);p.add_argument('--model',required=True);a=p.parse_args();main(a.workspace,a.model)
