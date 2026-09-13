"""H66: fresh exact recall after complete household input acceptance."""
from datetime import datetime,timezone
from pathlib import Path
import json,shutil,subprocess,sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
import aer_energy_demand_history as helper

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/aer-history-v66';PREP=ROOT/'artifacts/aer-history-v66-preparation'
BEFORE='f12851b29de596e10bf925ff6ae4ff7a39886b36386f068a351a066f035fbf8f';PARENT='b6ef785a3921e81b5437bd49c96092bd91dea8da'
QUERIES=['居民消费','消费倾向','可选消费','必需消费','工资性收入','中位数','恩格尔','服务消费','discretionary','consumption']


def ref(p):return {'path':str(Path(p).resolve()),'sha256':file_hash(p)}


def collect():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();h=l.handoff(compact=True)
    assert before['sha256']==BEFORE and h['mode']=='broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round']==215
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()==PARENT and not OUT.exists() and not PREP.exists()
    accepted=read_json(ROOT/'reports/aer-household-input-review.json');assert accepted['ledger_sha256']==BEFORE
    assert s.get('history_review',accepted['history_review_key'])==(accepted['central_body'],accepted['history_review_revision'])
    post=read_json(s.resolve('844e38452331f98b9594431187be53c575bee1cdb694c5d639c962aa251d54d7'))['files'];post=read_json(s.resolve(post['validation.json']['sha256']))
    assert post['git_head']==PARENT and post['ledger_sha256']==BEFORE and post['git_clean']
    source=before['state']['trials']['AER-HOUSEHOLD-INPUT-RECOVERY-164'];assert source['outcome']['finding']['source_ready_for_development'] and source['outcome']['finding']['qualification_kind']=='conditional_retained_page_version_only'
    PREP.mkdir();OUT.mkdir()
    write_json(PREP/'plan.json',{'queries':QUERIES,'limit_per_query':50,'max_exact_documents':100,'max_exact_raw_bytes':64*1024**2,'before_sha256':BEFORE,'git_parent':PARENT,
        'source164_ref':source['outcome']['evidence_refs'][0],'source164_review_ref':accepted['review_ref'],'post':post,
        'purpose':'Fresh bounded recall of household spending allocation,income distribution andconsumption aliases afteractual104field/22report/44carrier inputacceptance,before selectingA215. Reopen exact olddefinitions andseparate economicexperiments fromsource checks/inheritedmemory.',
        'limits':'Latestreport104fields only;no newlag/difference/history. Annual/YTDself-consumption basis differs;aggregate means are notmicro MPC,income distribution,causal shocksorETFprofits.609exposeddevelopmentdayscontain11reports,not609independentmacroobservations. PreserveA200/A213/A214 andallolderfailures;no globalnovelty orPIT/deploymentclaim.',
        'previous_goal_turn':'Progress: Source163/164 fullactualinput,windowcorrection,threeengineeringfailures preserved,NAS3139refs andb6ef785commit/freshprocesspostaccepted. No liveprocess,lease,newcandidateorqualifiedreplacement.',
        'driver_ref':ref(__file__),'helper_ref':ref(helper.__file__),'new_provider_requests':0,'new_plans':0,'candidate_designed':False})
    for p in [Path(__file__),Path(helper.__file__),ROOT/'tools/aer_dividend_history.py']:shutil.copyfile(p,PREP/p.name)
    write_json(OUT/'preparation-ref.json',s.freeze_tree(PREP));write_json(OUT/'lane-before.json',before);write_json(OUT/'handoff-before.json',h)
    rows=[]
    for i,query in enumerate(QUERIES):
        assert l.status()==before
        cmd=[sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query',query,'--limit','50']
        started=datetime.now(timezone.utc).isoformat();p=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
        (OUT/f'{i:02}-stdout.txt').write_bytes(p.stdout);(OUT/f'{i:02}-stderr.txt').write_bytes(p.stderr)
        write_json(OUT/f'{i:02}-process.json',{'query':query,'command':cmd,'started_at':started,'finished_at':datetime.now(timezone.utc).isoformat(),'returncode':p.returncode});assert p.returncode==0
        body=json.loads(p.stdout.decode('utf-8-sig'));assert body['continuous']['ledger_sha256']==BEFORE
        write_json(OUT/f'{i:02}-search.json',{'query':query,'result':body})
        row={'query':query,'legacy_matches':len(body['legacy']['matches']),'continuous_matches':len(body['continuous']['matches']),'truncated':body['legacy']['results_truncated'],'external_scan':body['legacy']['external_scan']}
        rows.append(row);print(json.dumps({k:v for k,v in row.items() if k!='external_scan'},ensure_ascii=False),flush=True)
    write_json(OUT/'search-summary.json',{'queries':rows,'central_unchanged':True,'candidate_designed':False});assert l.status()==before


def exact():
    helper.OUT=OUT;helper.PREP=PREP;helper.BEFORE=BEFORE;helper.PARENT=PARENT;helper.QUERIES=QUERIES
    helper.exact();write_json(OUT/'exact-driver.json',{'driver_ref':ref(__file__),'helper_ref':ref(helper.__file__),'recorded_overrides':{'OUT':str(OUT),'PREP':str(PREP),'BEFORE':BEFORE,'PARENT':PARENT,'QUERIES':QUERIES}})


if __name__=='__main__':{'collect':collect,'exact':exact}[sys.argv[1]]()
