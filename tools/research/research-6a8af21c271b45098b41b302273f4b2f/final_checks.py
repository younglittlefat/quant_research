"""Final reuse-only105-role participation and frozen source/declaration audit."""
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.runner import frame_identity
from quant_research.continuity.implementation import inspect_participation
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.session import reference
from paths import result_path,account_cache
from study import ROOT,OUT,REPORT,RUN

rows=[];qual=[];frozen=[]
for name in ('designs-v1.json','designs-v2.json'):
    d=read_json(OUT/name)
    for refname in ('study_ref','policy_ref','plan_ref'):
        verify_ref(d[refname],ROOT);frozen.append({'design':name,'kind':refname,'ref':d[refname]})
for i in range(1,6):
    item=f'FIRE69-{i:02}';r=read_json(result_path(item));pfile=OUT/('target-preflight-v1.json' if i==1 else 'target-preflight-v2.json');p=read_json(pfile)[item]
    for role,ref in r['accounts'].items():
        key=next(x for x in ('candidate','control','parent','extra','reverse') if role==x or role.startswith(x+'_'))
        check=p['implementation'][key];t,_=account_cache(item).load_account(ref['account_id'],ref['identity'],required=True)
        assert ref['identity']['initial_cash']==1e6 and ref['audit']['status']=='passed'
        assert frame_identity(t['frozen_targets'])==check['targets_sha256']==ref['identity']['targets']
        assert frame_identity(t['formation_receipt'])==check['receipt_sha256']==ref['identity']['formation_receipt']
        a=inspect_participation(t,check,ref['identity']['delay']);assert a['status']=='passed'
        rows.append({'item':item,'role':role,'account_id':ref['account_id'],'prepare_check_ref':reference(pfile),'receipt':a})
    q=read_json(OUT/'analysis'/item/'qualification.json');assert not q['result']['eligible'] and not q['result']['deployment_allowed'];qual.append({'item':item,'qualification_ref':reference(OUT/'analysis'/item/'qualification.json'),'result':q['result']})
assert len(rows)==105
write_json(REPORT/'receipts/non-base-participation-final.json',{'run_id':RUN,'non_base_roles':105,'all_passed':True,'frozen_refs_verified':frozen,'rows':rows,'method':'All original prepare_check declarations against native existing account identity,target and formation hashes;Base role exception unchanged;zero new accounts.'})
write_json(REPORT/'receipts/qualification-final.json',{'run_id':RUN,'formal_replacements':0,'new_certified_base':0,'evaluators':'Original mandate qualification entrypoint,unmodified;existing evidence/audits','independent_power':'not executed','rows':qual})
print('105 nonBase roles passed original frozen participation;both version frozen refs valid;0 formal qualification',flush=True)
