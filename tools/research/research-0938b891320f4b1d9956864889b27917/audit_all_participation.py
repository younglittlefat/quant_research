"""Read frozen native books and verify required holding/trade participation for every campaign role."""
from datetime import datetime,timezone
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.implementation import inspect_participation
from quant_research.continuity.session import reference
from study import OUT,RUN

ITEMS=[f'FIRE67-{i:02}' for i in range(1,6)]
ROLES=('candidate','control','parent','extra','reverse')

def base_role(name):
    found=[role for role in ROLES if name==role or name.startswith(role+'_')]
    assert len(found)==1,(name,found)
    return found[0]

def main():
    frozen=read_json(OUT/'target-preflight-v1.json')
    cache=RunStore(OUT/'campaign/_accounts')
    rows=[]
    for item in ITEMS:
        result=OUT/'campaign/bank_fire_cashflow/items'/item/'result.json'
        r=read_json(result)
        for name,ref in r['accounts'].items():
            role=base_role(name);check=frozen[item]['implementation'][role]
            identity=ref['identity']
            assert check['status']=='passed'
            assert check['targets_sha256']==identity['targets'],(item,name,'target hash')
            assert check['receipt_sha256']==identity['formation_receipt'],(item,name,'receipt hash')
            tables,manifest=cache.load_account(ref['account_id'],identity,required=True)
            observation=inspect_participation(tables,check,int(identity['delay']))
            assert observation['status']=='passed',(item,name,observation)
            rows.append({'item_id':item,'account_role':name,'frozen_target_role':role,
              'account_id':ref['account_id'],'manifest_ref':reference(cache.root/'accounts'/ref['account_id']/'manifest.json'),
              'targets_sha256':identity['targets'],'receipt_sha256':identity['formation_receipt'],
              'delay':int(identity['delay']),'check':observation})
        print(item,len(r['accounts']),'roles native participation passed',flush=True)
    expected=sum(len(read_json(OUT/'campaign/bank_fire_cashflow/items'/item/'result.json')['accounts']) for item in ITEMS)
    assert len(rows)==expected
    out={'schema':'fire67_all_campaign_role_participation_v1','run_id':RUN,
      'observed_at_utc':datetime.now(timezone.utc).isoformat(),
      'scope':'read-only participation of required instruments in native campaign books; no Base check, no account replay, no return qualification inference',
      'frozen_preflight_ref':reference(OUT/'target-preflight-v1.json'),
      'accounts_checked':len(rows),'by_role':{role:sum(r['frozen_target_role']==role for r in rows) for role in ROLES},
      'all_passed':all(r['check']['status']=='passed' for r in rows),'rows':rows}
    write_json(OUT/'all-role-native-participation-v1.json',out)
    print('all',len(rows),'campaign-role participation checks passed',flush=True)

if __name__=='__main__':main()
