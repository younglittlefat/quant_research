"""Read-only verification of five sealed candidate reports and original books."""
import json
import py_compile
import subprocess
import sys
from study_v2 import *
from quant_research.continuity.account_summary import summarize_account
from quant_research.core.experiment import canonical_hash
from review import load_bridge


def main():
    out={};unique=set();role_count=0;v2_count=0
    source=read_json(ART/'source-audit.json')
    cache=RunStore(CAMPAIGN/'_accounts')
    body,_,_=session.load_session(ledger())
    comparisons={r['comparison_id']:r for r in body['comparisons']}
    for row in CANDIDATES:
        item=row['item_id'];folder=REPORT/'candidates'/item
        result=read_json(CAMPAIGN/LANE/'items'/item/'result.json')
        review=read_json(folder/'economic-review.json');detail=read_json(folder/'economic-details.json')
        assert review['complete'] and review['summary_version']==2
        assert load_bridge().assess_native(detail['original_qualification_evidence'])==detail['qualification']
        spec=comparisons[result['delivery_comparison_id']]
        starts={}
        for candidate,reference in spec['pairs'].values():
            start=spec['accounts'][candidate]['identity'].get('implementation_check',{}).get('declaration',{}).get('signal_start')
            if start is not None:
                starts[candidate]=start;starts[reference]=start
        summaries={};participation=read_json(folder/'participation-readback.json')
        assert len(participation['roles'])==15
        for role,v in {**result['accounts'],**result['base_accounts']}.items():
            books,_=cache.load_account(v['account_id'],v['identity'],required=True)
            declaration=v['identity'].get('implementation_check',{}).get('declaration',{})
            actual=summarize_account(books,v['identity'],signal_start=starts.get(role),version=2)
            assert canonical_hash(actual)==canonical_hash(review['account_summary']['roles'][role])
            assert actual['periods']['full_cohort']['sessions']==2288
            if role in result['accounts']:
                assert declaration['version']==2 and actual['periods']['new_rule']['sessions'] in (2269,2270)
                v2_count+=1
            unique.add(v['account_id']);role_count+=1
            summaries[role]={name:{k:p[k] for k in ['sessions','start','end','mean_cash_weight','missing']} for name,p in actual['periods'].items()}
        assert abs(detail['candidate_account']['pnl_reconciliation_error_cny'])<1e-5
        out[item]={'qualification_recomputed':True,'summary_roles':len(summaries),'periods':summaries,'source_interventions':source[item]['target_interventions'],'source_qualified_formations':source[item]['qualified_formations'],'independent_power':'not computed'}
    private=list((ROOT/'tools/research'/RUN).glob('*.py'))
    for p in private:
        content=p.read_text(encoding='utf-8-sig')
        assert all(ord(c)>=32 or c in '\n\r\t' for c in content),p
        py_compile.compile(str(p),cfile=str(ART/'compile'/(p.stem+'.pyc')),doraise=True)
    run=subprocess.run([sys.executable,'-m','pytest','tests/test_round5_fsta_onboarding.py','tests/test_weight_cash_roundoff.py','-q'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
    assert run.returncode==0,(run.stdout,run.stderr)
    write_json(REPORT/'receipts/verification.json',{'candidates':out,'roles':role_count,'v2_nonbase_roles':v2_count,'base_original_exceptions':role_count-v2_count,'unique_accounts':len(unique),'private_control_scan':'passed','compiled_files':len(private),'tests':{'count':6,'stdout':run.stdout,'stderr':run.stderr,'returncode':run.returncode,'repeat_runs_not_added':True},'shared_88_tests':'parent verified; not rerun/counted here'})
    print(json.dumps({'verified_candidates':len(out),'roles':role_count,'unique_accounts':len(unique),'v2':v2_count,'tests':6}))

if __name__=='__main__':main()
