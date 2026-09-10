"""Complete the same failed development gate with verified suspension handling."""
from pathlib import Path
from copy import deepcopy
import json,time
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import prepare,variants
from quant_research.core.experiment import canonical_hash
from quant_research.runner import account_identity,execute_account
from aer_a12_decomposition import effectiveness
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/aer-liquidity-repair-v1'
def ref(p):return {'path':str(p.resolve()),'sha256':file_hash(p)}
def main():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);s=l.status()['state'];m=l.mandate(s);trial='AER-LIQUIDITY-REPAIR-21'
    assert s['lease'] is None and trial not in s['trials'] and not OUT.exists()
    source=ROOT/'artifacts/aer-suspension-recovery-v1';assert read_json(source/'result.json')['status']=='suspension_source_complete_for_review'
    OUT.mkdir();policy={'code':'159948.SZ','reviewed':True,'scope':'Only verified2023issuer suspension dates; marks are valuation-only, never tradable prices. No general filling of missing quotes.',
      'source_refs':[ref(source/'initial-notice.pdf'),ref(source/'sources/june_result.html'),ref(source/'sources/september_notice.pdf'),ref(source/'sources/october_result.html')],
      'events':[{'date':d,'kind':k} for d,k in [('2023-03-31','opening_hour'),('2023-05-31','full_session'),('2023-06-01','opening_hour'),('2023-09-06','opening_hour'),('2023-10-12','full_session'),('2023-10-13','opening_hour')]]}
    write_json(OUT/'suspensions.json',policy)
    base=deepcopy(read_json(ROOT/'artifacts/aer-base-accounts-v2/provider.json'));base['config']['execution_codes']=m['constraints']['assets'];providers={}
    for role in ['deployed','information','no_information']:
      p=deepcopy(base);p.update(entrypoint=ref(ROOT/'tools/aer_suspension_provider.py'),strategy_id='A196-02/suspension_repair/'+role,
        dependencies=[ref(ROOT/'tools/aer_funding_provider.py'),ref(ROOT/'src/quant_research/lanes/aer_actual.py'),ref(ROOT/'src/quant_research/lanes/aer_correlation.py'),ref(ROOT/'src/quant_research/lanes/etf.py')])
      p['config'].update(mechanism_key='funding_liquidity',role=role,suspension_ref=ref(OUT/'suspensions.json'));providers[role]=p
    design={'providers':providers,'window':{'start':'2021-07-01','end':'2023-12-29'},'same_parent':'A196-02; failedtrial17 preserved. Original formulas/targets,5/20bps,commonrisk,12/42/80%/1pp unchanged.',
      'execution_repair':'All roles mark159948at last known close and prohibit09:30fills during two full and four opening-hour suspensions. Partial-day close is actual observed quote. Other source cells unchanged.',
      'interpretation':'Development-only. This local correction cannot certify every historical opening, first-publication vintages or future confirmation.'}
    write_json(OUT/'design.json',design)
    l.plan({'trial_id':trial,'direction_id':s['current_direction'],'kind':'diagnostic','window':design['window'],
      'expected':'Repaired native books remain balanced and no blocked-session shares fill; original Base books stay identical.',
      'falsifier':'Invented execution, modified targets or other source cells, failed book identity, or inadequate intervention/power prevents full replay.',
      'resources':{'seconds':240.,'data_calls':0,'storage_bytes':33554432},'diagnostic_question':'Does the interrupted original A196-02 pass its development gate after a narrowly proven execution-source correction?',
      'memory_application':design['same_parent'],'repair_of':'AER-LIQUIDITY-RISK-17','repair_reason':design['execution_repair'],
      'repair_refs':[ref(source/'artifact_bundle.json')],'diagnostic_code_ref':ref(Path(__file__)),'data_refs':[ref(OUT/'design.json'),ref(OUT/'suspensions.json'),ref(ROOT/'tools/aer_suspension_provider.py'),ref(ROOT/'tools/aer_funding_provider.py'),ref(ROOT/'docs/adaptive-etf-funding-development.md')]})
    token=l.claim(trial,owner='primary-agent',lease_seconds=600)['token'];started=time.perf_counter()
    try:
      store=RunStore(OUT/'run');prepared={};refs={};tables={};checks=[];days=pd.to_datetime([e['date'] for e in policy['events']])
      for role,p in providers.items():
        prep=prepare(p,{'lane':m['lane'],'window':design['window'],'execution':m['execution'],'constraints':m['constraints'],'data_refs':[],'experiment':{}},ROOT);prepared[role]=prep
        for variant in ['normal','cost']:
          cost,delay=variants(m['execution'])[variant];identity=account_identity(prep['adapter'],prep['targets'],prep['details'],cost=cost,delay=delay,withdrawal=False,computation_files={'provider':p['entrypoint']['sha256'],'funding_provider':p['dependencies'][0]['sha256']})
          account=canonical_hash(identity);name=role+':'+variant
          _,refs[name]=execute_account(prep['adapter'],store,store,account,identity,prep['targets'],prep['details'],cost=cost,delay=delay,withdrawal=False)
          tables[name],_=store.load_account(account,identity,required=True);orders=tables[name]['order_ledger'];halt=orders[orders.ts_code.eq('159948.SZ')&orders.trade_date.isin(days)]
          assert not halt.filled_shares.ne(0).any();checks.append({'role':name,'blocked_orders':len(halt),'blocked_date_fills':0})
      original=RunStore(ROOT/'artifacts/aer-funding_duration-development-v1/run');original_refs=read_json(ROOT/'artifacts/aer-funding_duration-development-v1/accounts.json')
      for variant in ['normal','cost']:
        name='deployed:'+variant;old,_=original.load_account(original_refs[name]['account_id'],required=True)
        for key in old:pd.testing.assert_frame_equal(old[key].drop(columns=['item_id','account_id'],errors='ignore'),tables[name][key].drop(columns=['item_id','account_id'],errors='ignore'),check_exact=True)
      gates={role+':'+variant:effectiveness(tables['information:'+variant],tables[role+':'+variant],prepared['information']['targets'],prepared[role]['targets'],m['criteria']) for role in ['deployed','no_information'] for variant in ['normal','cost']}
      admitted=all(g['passed'] for g in gates.values());result={'status':'development_admissible' if admitted else 'insufficient_effective_sample','gates':gates,'accounts':6,'suspension_checks':checks,'actual_base_all_tables_identical':True,'full_candidate_metrics':None,'deployment_eligible':False,
        'next_action':'Freeze further validation only if all development gates pass; otherwise retain exact parent as inconclusive, with source repair and all failures documented.'}
      write_json(OUT/'accounts.json',refs);write_json(OUT/'result.json',result);bundle=CentralStore().freeze_tree(OUT)
      l.finish(token,outcome={'finding':result,'evidence_refs':[bundle]},usage={'seconds':time.perf_counter()-started+60.,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={'observed':f'Six native accounts with no suspended09:30fills; actual Base unchanged; developmentadmitted={admitted}.',
          'explanation':'Official sources justify explicit valuation/no-trade handling. This corrects the data failure without changing economic formula or relaxing statistical gates.',
          'memory_application':'Trial17and source18/19failures and full reservations persist; no independent mechanism or economic round credited.','next_action':result['next_action']})
      print(json.dumps(result))
    except Exception as exc:l.fail(token,kind='accounting',reason=type(exc).__name__+': '+str(exc));raise
if __name__=='__main__':main()
