"""Preregistered, bounded development gates for two distinct old watch parents."""
from pathlib import Path
from copy import deepcopy
import argparse,json,time
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import prepare,variants
from quant_research.core.experiment import canonical_hash
from quant_research.runner import account_identity,execute_account
from aer_a12_decomposition import effectiveness
ROOT=Path(__file__).resolve().parents[1]
def ref(p):return {'path':str(p.resolve()),'sha256':file_hash(p)}
def main():
    a=argparse.ArgumentParser();a.add_argument('--key',choices=['funding_duration','funding_liquidity'],required=True);args=a.parse_args()
    key=args.key;parent,trial=('A196-01','AER-DURATION-RISK-16') if key=='funding_duration' else ('A196-02','AER-LIQUIDITY-RISK-17')
    out=ROOT/('artifacts/aer-'+key+'-development-v1');l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    s=l.status()['state'];assert s['lease'] is None and trial not in s['trials'] and not out.exists()
    assert read_json(ROOT/'artifacts/aer-repaired-accounts-v1/result.json')['early_account_table_parity']
    m=l.mandate(s);direction=key+'-information-risk'
    l.direction({'direction_id':direction,'mechanism':parent+': '+('Funding curve term premium changes demand for duration' if key=='funding_duration' else 'Funding-rate shocks change relative preference for liquid ETF carriers'),
        'difference':'Continue the existing watch parent with actual deployment Base and common ex-ante risk; preserve original feature,63daymomentum and20day formation. No parameter scan or new independent hypothesis quota.',
        'scope':{'assets':m['constraints']['assets'],'holding_sessions':20,'max_gross':1.,'tushare_points':8000},
        'data_status':'available','first_falsifier':'Either information-versus-Base or versus matched no-information fails12effective events/42days/80%development power at1pp annualMDE.',
        'priority_reason':'Original watch condition explicitly requires separating information from cash/risk exposure; sources available after actual Base reconstruction.',
        'memory_query':key,'memory_application':parent+' original observed improvement is not deployment evidence. Preserve known missed-upside and concentration/cost boundaries; source and future qualification remain separate.'})
    l.decide({'mode':'focused','direction_id':direction,'reason':'Test only the old watch condition with equal risk and unchanged formula.',
        'next_action':'Development activity/power at both5/20bps before any full-history return claim.'})
    out.mkdir();base=deepcopy(read_json(ROOT/'artifacts/aer-base-accounts-v2/provider.json'));base['config']['execution_codes']=m['constraints']['assets']
    providers={'deployed':base}
    for role in ['information','no_information']:
        p=deepcopy(base);p.update(entrypoint=ref(ROOT/'tools/aer_funding_provider.py'),strategy_id=parent+'/'+role,
            dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py'),ref(ROOT/'src/quant_research/lanes/aer_correlation.py'),ref(ROOT/'src/quant_research/lanes/etf.py')])
        p['config'].update(mechanism_key=key,role=role);providers[role]=p
    design={'parent':parent,'providers':providers,'window':{'start':'2021-07-01','end':'2023-12-29'},
        'source_repair_control':'Repaired-input and original Base are exactly identical before2025; early native account parity is archived. Do not duplicate or relabel a second independent sample.',
        'risk':'Common63-session ex-ante cap <= Base and each raw information/no-info/reverse role; no leverage, fallbackBaseonmissingriskdata.',
        'power':'Original12/42/80%/1ppgates and20sessionblocks; existing helper usesconservativefourcontrastcorrection, no relaxation across funding mechanisms.',
        'interpretation':'Development gate only; no full candidate metrics unless separately frozen and admissible. All history exposed.'}
    write_json(out/'design.json',design)
    l.plan({'trial_id':trial,'direction_id':direction,'kind':'diagnostic','window':design['window'],
        'expected':'Much of the old watch advantage may reflect exposure. Common-risk information may have inadequate power for the small frozen improvement.',
        'falsifier':'Any source/ledger failure, ineffective path, or inadequate power prevents full return replay; this alone does not establish negative alpha.',
        'resources':{'seconds':180.,'data_calls':0,'storage_bytes':33554432},
        'diagnostic_question':'Does '+parent+' have enough economically meaningful matched-risk information to justify full research versus actual Base?',
        'memory_application':design['interpretation'],'diagnostic_code_ref':ref(Path(__file__)),
        'data_refs':[ref(out/'design.json'),ref(ROOT/'docs/adaptive-etf-funding-development.md'),ref(ROOT/'tools/aer_funding_provider.py'),ref(ROOT/'tools/aer_a12_decomposition.py'),ref(ROOT/'artifacts/aer-repaired-accounts-v1/artifact_bundle.json'),ref(ROOT/'reports/second-pass-v1/items'/f'{parent}.md')]})
    token=l.claim(trial,owner='primary-agent',lease_seconds=600)['token'];started=time.perf_counter()
    try:
        store=RunStore(out/'run');prepared={};refs={};tables={}
        for role,p in providers.items():
            request={'lane':m['lane'],'window':design['window'],'execution':m['execution'],'constraints':m['constraints'],'data_refs':[],'experiment':{}}
            prep=prepare(p,request,ROOT);prepared[role]=prep
            for variant in ['normal','cost']:
                cost,delay=variants(m['execution'])[variant];identity=account_identity(prep['adapter'],prep['targets'],prep['details'],cost=cost,delay=delay,withdrawal=False,computation_files={'provider':p['entrypoint']['sha256']})
                account=canonical_hash(identity);name=role+':'+variant
                _,refs[name]=execute_account(prep['adapter'],store,store,account,identity,prep['targets'],prep['details'],cost=cost,delay=delay,withdrawal=False)
                tables[name],_=store.load_account(account,identity,required=True)
        gates={role+':'+variant:effectiveness(tables['information:'+variant],tables[role+':'+variant],prepared['information']['targets'],prepared[role]['targets'],m['criteria']) for role in ['deployed','no_information'] for variant in ['normal','cost']}
        admitted=all(g['passed'] for g in gates.values())
        result={'status':'development_admissible' if admitted else 'insufficient_effective_sample','parent':parent,'gates':gates,'candidate_full_metrics':None,
            'accounts':len(refs),'deployment_eligible':False,'economic_round_advanced':False,
            'next_action':'Freeze qualified full-history validation only if all gates pass; otherwise retain inconclusive and seek a materially different mechanism or source.'}
        write_json(out/'accounts.json',refs);write_json(out/'result.json',result);bundle=CentralStore().freeze_tree(out)
        l.finish(token,outcome={'finding':read_json(out/'result.json'),'evidence_refs':[bundle]},usage={'seconds':time.perf_counter()-started,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in out.rglob('*') if p.is_file())},
            reflection={'observed':parent+f' developmentadmission={admitted}; sixaccountbooks; fullcandidate metricsN/A.',
                'explanation':'Fixed original mechanism, risk-matched information/control and actual native fills. Development evidence does not become retrospective OOS.',
                'memory_application':'Preserve original watch and all prior failed definitions, no new economic quota for controls.',
                'next_action':result['next_action']})
        print(json.dumps({'parent':parent,'admitted':admitted,'gates':gates,'seconds':time.perf_counter()-started}))
    except Exception as exc:
        l.fail(token,kind='accounting',reason=type(exc).__name__+': '+str(exc));raise
if __name__=='__main__':main()
