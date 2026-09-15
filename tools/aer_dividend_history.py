"""Fresh exact dividend-mechanism history review after source142 qualification."""
from datetime import datetime,timezone
from pathlib import Path
import argparse,json,re,shutil,subprocess,sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import EvidenceError

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/aer-history-v52';PREP=ROOT/'artifacts/aer-history-v52-preparation'
BEFORE='1c5686b07e44defe91393f7aa244812279d98ce05a61b0a35d0d2068b321be69';PARENT='2abed3feddee395826acbf2ebad955513028985f'
QUERIES=['I84-B05','I112-B05','I84-C05','dividend_capture','dividend reinvestment','分红公告','dividend announcement']

def collect():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();h=l.handoff(compact=True)
    assert before['sha256']==BEFORE and before['state']['lease'] is None and not h['pending_trials'] and h['next_round']==211 and not OUT.exists() and not PREP.exists()
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()==PARENT
    PREP.mkdir();OUT.mkdir();write_json(PREP/'plan.json',{'queries':QUERIES,'limit':50,'max_exact_documents':100,'max_exact_raw_bytes':64*1024**2,'lane':'adaptive_etf_rotation','before_sha256':BEFORE,
     'purpose':'Reopen exact old dividend-clean-return, blackout, capture and announcement/reinvestment mechanisms and their observed code/input references. Newly qualified source142 does not create a new mechanism or validate old numerical claims. No new formula, targets, accounts or provider requests.',
     'limits':'Lexical scope may miss synonyms or be truncated; retain exact metadata when original bytes are unregistered, explicitly distinguishing identities. Current legacy code is read-only and not run. No inference of historical implementation error from formula prose alone.',
     'previous_goal_turn':'Progress:142conditionalinputqualification,centralarchive,Gitandpost-commitacceptancecompleted; no repeated impasse.',
     'source142_ref':read_json(ROOT/'reports/aer-fund-div-schedule-review.json')['source_ref'],'prior_history51_ref':{'sha256':'2611b6159abd23c53915f9c5599d5526cd5b17f5af1f70b0fbc597fb3ea8b53c'},'code_ref':{'path':str(Path(__file__)),'sha256':file_hash(__file__)}})
    shutil.copyfile(__file__,PREP/Path(__file__).name);ref=s.freeze_tree(PREP);write_json(OUT/'preparation-ref.json',ref);write_json(OUT/'lane-before.json',before);write_json(OUT/'handoff-before.json',h);summary=[]
    for i,q in enumerate(QUERIES):
        assert l.status()==before;cmd=[sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query',q,'--limit','50'];start=datetime.now(timezone.utc).isoformat();p=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
        (OUT/f'{i:02}-stdout.txt').write_bytes(p.stdout);(OUT/f'{i:02}-stderr.txt').write_bytes(p.stderr);write_json(OUT/f'{i:02}-process.json',{'query':q,'command':cmd,'started_at':start,'finished_at':datetime.now(timezone.utc).isoformat(),'returncode':p.returncode});assert p.returncode==0
        body=json.loads(p.stdout.decode('utf-8-sig'));assert body['continuous']['ledger_sha256']==BEFORE;write_json(OUT/f'{i:02}-search.json',{'query':q,'result':body})
        item={'query':q,'legacy_matches':len(body['legacy']['matches']),'truncated':body['legacy']['results_truncated'],'external_scan':body['legacy']['external_scan']};summary.append(item);print(json.dumps({k:v for k,v in item.items() if k!='external_scan'},ensure_ascii=False),flush=True)
    assert l.status()==before;write_json(OUT/'search-summary.json',{'queries':summary,'central_unchanged':True,'candidate_designed':False})

def occurrences(body,q,path=''):
    out=[]
    if isinstance(body,dict):
        for k,v in body.items():
            if q.casefold() in str(k).casefold():out.append({'path':path+'.'+str(k),'kind':'key','context':str(v)[:450]})
            out+=occurrences(v,q,path+'.'+str(k))
    elif isinstance(body,list):
        for i,v in enumerate(body):out+=occurrences(v,q,path+'.'+str(i))
    elif isinstance(body,str):
        for m in re.finditer(re.escape(q),body,re.I):out.append({'path':path,'kind':'value','context':body[max(0,m.start()-180):min(len(body),m.end()+260)]})
    return out

def exact():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=read_json(OUT/'lane-before.json');assert l.status()==before and not (OUT/'exact-review.json').exists();specs={};searches=[];continuous={}
    for p in sorted(OUT.glob('*-search.json')):
        data=read_json(p);q=data['query'];r=data['result'];assert r['continuous']['ledger_sha256']==BEFORE
        searches.append({'query':q,'truncated':r['legacy']['results_truncated'],'external_scan':r['legacy']['external_scan'],'legacy_matches':len(r['legacy']['matches']),'continuous_matches':len(r['continuous']['matches'])})
        for m in r['legacy']['matches']:
            for e in m['evidence']:
                x=specs.setdefault(e['sha256'],{'run_id':m['run_id'],'logical_name':e['logical_name'],'queries':set()});x['queries'].add(q)
        for m in r['continuous']['matches']:
            t=before['state']['trials'][m['trial_id']];d=before['state']['directions'][t['direction_id']];assert t['plan_hash']==m['plan_hash']
            x=continuous.setdefault(m['trial_id'],{'trial_id':m['trial_id'],'direction_id':t['direction_id'],'mechanism':d['mechanism'],'experiment':t.get('experiment'),'queries':{}});x['queries'][q]=occurrences({'mechanism':d['mechanism'],'experiment':t.get('experiment'),'memory_application':t.get('memory_application'),'finding':t.get('outcome',{}).get('finding')},q)
    assert len(specs)<=100;docs=[];size=0
    for i,(sha,spec) in enumerate(specs.items()):
        obj=s.legacy_document(spec['run_id'],spec['logical_name']);assert obj['sha256']==sha;metadata=OUT/f'exact-{i:03}-metadata.json';write_json(metadata,obj);raw=None;gap=None
        try:
            path=s.resolve(sha);assert size+path.stat().st_size<=64*1024**2;raw=path.read_bytes();size+=len(raw);p=OUT/f'exact-{i:03}-original.bin';p.write_bytes(raw);assert file_hash(p)==sha
        except EvidenceError as exc:
            assert 'object is not registered' in str(exc);gap=str(exc)
        body=obj.get('body')
        if body is None:
            assert raw is not None;text=raw.decode('utf-8-sig')
            try:body=json.loads(text)
            except json.JSONDecodeError:body=text
        docs.append({'sha256':sha,'run_id':spec['run_id'],'logical_name':spec['logical_name'],'metadata':metadata.name,'raw_verified':raw is not None,'raw_gap':gap,'occurrences':{q:occurrences(body,q) for q in sorted(spec['queries'])}})
        print(json.dumps({'i':i,'run_id':spec['run_id'],'logical_name':spec['logical_name'],'raw_verified':raw is not None}),flush=True)
    write_json(OUT/'exact-review.json',{'searches':searches,'documents':docs,'continuous':list(continuous.values()),'unique_hashes':len(docs),'raw_verified':sum(x['raw_verified'] for x in docs),'raw_gaps':sum(not x['raw_verified'] for x in docs),'raw_bytes':size,'global_novelty_proven':False,'new_formula_or_returns':False});assert l.status()==before
    print(json.dumps({'exact_documents':len(docs),'continuous_trials':len(continuous),'central_unchanged':True}),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['collect','exact']);a=p.parse_args();{'collect':collect,'exact':exact}[a.action]()
