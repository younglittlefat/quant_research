"""Fixed supplementary input-repair accounts; the observed Base stays intact."""
from pathlib import Path
import shutil
from copy import deepcopy
import json,time
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import prepare,variants
from quant_research.core.evaluation import paired_metrics
from quant_research.core.experiment import canonical_hash
from quant_research.runner import execute_account,account_identity
from aer_cohort_accounts import summarize
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/aer-repaired-accounts-v1'
INPUT=ROOT/'artifacts/aer-repaired-input-v1';BASE=ROOT/'artifacts/aer-base-accounts-v2'
def ref(p):return {'path':str(p.resolve()),'sha256':file_hash(p)}
def main():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);s=l.status()['state'];trial='AER-REPAIRED-ACCOUNTS-14'
    assert s['lease'] is None and trial not in s['trials'] and not OUT.exists() and read_json(INPUT/'result.json')['complete']
    m=l.mandate(s);p=deepcopy(read_json(BASE/'provider.json'))
    p['config']['decisions_ref']=ref(INPUT/'decisions.jsonl');p['config']['batch_result_ref']=ref(INPUT/'result.json')
    p['reference_refs']=[ref(INPUT/'artifact_bundle.json')];p['strategy_id']='adaptive_etf_rotation_top1/repaired_input_109_supplementary'
    OUT.mkdir();write_json(OUT/'provider.json',p)
    prep=ROOT/'artifacts/aer-postrepair-prep-v1'
    if prep.exists():shutil.copytree(prep,OUT/'preparation')
    original=read_json(BASE/'accounts.json');keys=sorted({k.split(':')[0] for k in original})
    design={'windows':keys,'variants':variants(m['execution']),'base_provider':read_json(BASE/'provider.json'),'repaired_provider':p,
        'interpretation':'Source repair diagnostic, not candidate alpha or current production input. No retrospective result is treated as independent OOS.',
        'decision':'Original deployment Base is immutable. Repaired-input account becomes an additional required robustness comparison regardless of relative returns.',
        'gates':'No vintage, execution, power, prospective, shadow or switching exception.'}
    write_json(OUT/'design.json',design)
    l.plan({'trial_id':trial,'direction_id':s['current_direction'],'kind':'diagnostic','window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'Early accounts remain unchanged; some2025/2026paths can change after109input bars, with accounting and source audit preserved.',
        'falsifier':'Early unchanged-prefix accounts differ, any native/account/asset PnL mismatch, or a better-looking source variant is substituted as the only Base.',
        'resources':{'seconds':300.,'data_calls':0,'storage_bytes':67108864},
        'diagnostic_question':'How much of current-code Base income and risk depends on the proven input gap across every supported Cohort?',
        'memory_application':'Exact source ablation, not candidate re-optimization. Existing accounts remain official original evidence. Preparation after SOURCE-12, documents and full test verification charged conservatively120sec.',
        'diagnostic_code_ref':ref(Path(__file__)),'data_refs':[ref(OUT/'design.json'),ref(INPUT/'artifact_bundle.json'),ref(BASE/'artifact_bundle.json'),ref(ROOT/'tools/aer_cohort_accounts.py')]})
    token=l.claim(trial,owner='primary-agent',lease_seconds=600)['token'];started=time.perf_counter()
    try:
        store=RunStore(OUT/'run');oldstore=RunStore(BASE/'run');detail=OUT/'detail';detail.mkdir();refs={};stats={};comparisons={}
        for key in keys:
            start,end=key.split('_');req={'lane':m['lane'],'window':{'start':start,'end':end},'execution':m['execution'],'constraints':m['constraints'],'experiment':{},'data_refs':[]}
            prepared=prepare(p,req,ROOT)
            for variant,(cost,delay) in variants(m['execution']).items():
                name=key+':'+variant;identity=account_identity(prepared['adapter'],prepared['targets'],prepared['details'],cost=cost,delay=delay,withdrawal=False)
                account=canonical_hash(identity)
                _,refs[name]=execute_account(prepared['adapter'],store,store,account,identity,prepared['targets'],prepared['details'],cost=cost,delay=delay,withdrawal=False)
                tables,_=store.load_account(account,identity,required=True);old,_=oldstore.load_account(original[name]['account_id'],required=True)
                stats[name],_=summarize(tables,account,detail)
                comparisons[name]=paired_metrics(tables['daily_equity'],old['daily_equity'])
                if end<'2025-01-06':
                    for table in tables:
                        a=tables[table].drop(columns=['account_id','item_id'],errors='ignore');b=old[table].drop(columns=['account_id','item_id'],errors='ignore')
                        pd.testing.assert_frame_equal(a,b)
            print(json.dumps({'cohort':key,'seconds':time.perf_counter()-started}),flush=True)
        write_json(OUT/'accounts.json',refs);write_json(OUT/'statistics.json',stats);write_json(OUT/'source-repair-comparisons.json',comparisons)
        pd.DataFrame([{'window':key.split(':')[0],'variant':key.split(':')[1],**{k:v for k,v in st.items() if isinstance(v,(int,float))},'fee_cny':st['exposure']['cost_cny']} for key,st in stats.items()]).to_csv(OUT/'cohort-metrics.csv',index=False,encoding='utf-8')
        result={'status':'repaired_source_native_accounts_audited','accounts':len(refs),'early_account_table_parity':True,
            'comparisons':comparisons,'original_deployment_base_preserved':True,'deployment_qualification':False,
            'candidate_performance':None,'no_economic_round':True,
            'next_action':'Bind both original and repaired-input comparisons before any future candidate returns; complete bounded execution/source permission audit and select only an admissible new mechanism.'}
        write_json(OUT/'result.json',result);bundle=CentralStore().freeze_tree(OUT)
        l.finish(token,outcome={'finding':read_json(OUT/'result.json'),'evidence_refs':[bundle]},usage={'seconds':time.perf_counter()-started+120.,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed':f'{len(refs)}same-condition repaired-input accounts; earlier unchanged-source native tables match.',
                'explanation':'Differences follow the proven data addition only; no code, costs, initial cash or optimization changed. Original current-deployment evidence is still retained.',
                'memory_application':'Source correction does not validate an alpha or fill economic quota; all statistical and deployment requirements survive.',
                'next_action':result['next_action']})
        print(json.dumps({'status':result['status'],'accounts':len(refs),'seconds':time.perf_counter()-started}))
    except Exception as exc:
        l.fail(token,kind='accounting',reason=type(exc).__name__+': '+str(exc));raise
if __name__=='__main__':main()
