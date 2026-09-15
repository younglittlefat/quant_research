"""Source120: exact full-period announcement URLs, no economic rule or PDF fetch."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import argparse
import json
import re
import shutil
import subprocess
import time

import pandas as pd
from aer_influenza_catalog import OUT as SOURCE119, SOURCE116, HISTORY, CURL, TARGET
from aer_influenza_catalog_inspect import visible, path_date
from aer_influenza_originals import parse_headers
from aer_influenza_source import allowed
from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-influenza-announcements-v1';PREP=ROOT/'artifacts/aer-influenza-announcements-preparation-v1';TEST=ROOT/'artifacts/aer-influenza-announcements-tests-v1'
TRIAL='AER-INFLUENZA-ANNOUNCEMENTS-120';DIRECTION='original-influenza-surveillance-announcements-reopening'
BEFORE='96b193400ace3c42032e255ea3193a774762236eb5eea24de310de3bdb03ed2d'
CAP=96*1024**2;RESPONSE_CAP=256*1024;MAX_CALLS=260
CODE=[Path(__file__),ROOT/'docs/adaptive-etf-influenza-announcements.md',ROOT/'tests/test_influenza_announcements.py',
    ROOT/'tools/aer_influenza_catalog.py',ROOT/'tools/aer_influenza_catalog_inspect.py',ROOT/'tools/aer_influenza_originals.py',
    ROOT/'tools/aer_influenza_transport.py',ROOT/'tools/aer_influenza_source.py',ROOT/'tools/aer_semiconductor_source.py']


class Header(HTMLParser):
    def __init__(self):super().__init__();self.open=None;self.parts=[];self.headers={'h3':[],'h5':[]};self.links=[];self.anchor=None
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag in self.headers:self.open=tag;self.parts=[]
        if tag=='a' and attrs.get('href'):self.anchor={'href':attrs['href'],'text':''}
    def handle_data(self,data):
        if self.open:self.parts.append(data)
        if self.anchor is not None:self.anchor['text']+=data
    def handle_endtag(self,tag):
        if tag==self.open:self.headers[tag].append(''.join(self.parts).strip());self.open=None
        if tag=='a' and self.anchor is not None:self.links.append(self.anchor);self.anchor=None


def period(text):
    m=re.fullmatch(r'\s*(20\d{2})\s*年?\s*第\s*(\d{1,2})\s*周\s*',text)
    if not m:return None
    year,week=map(int,m.groups())
    from datetime import date
    try:date.fromisocalendar(year,week,7)
    except ValueError:return None
    return f'{year}-W{week:02}'


def announcement(url,raw,expected):
    text=raw.decode('utf-8-sig');p=Header();p.feed(text)
    titles=[{'text':x,'period':period(x)} for x in p.headers['h3']]
    dates=re.findall(r'发布时间\s*[：:]\s*(\d{4}-\d{2}-\d{2})','\n'.join(p.headers['h5']))
    pdfs=[];rejected=[]
    for a in p.links:
        target=urljoin(url,a['href'])
        if not urlsplit(target).path.lower().endswith('.pdf'):continue
        item={**a,'url':target,'anchor_periods':[f'{int(y)}-W{int(w):02}' for y,w in re.findall(r'(20\d{2})\s*年?\s*第\s*(\d{1,2})\s*周',a['text'])],
            'issue_numbers':[int(n) for n in re.findall(r'第\s*(\d+)\s*期',a['text'])]}
        (pdfs if allowed(target) else rejected).append(item)
    return {'expected_period':expected,'title_records':titles,'publication_dates':dates,'publication_header':p.headers['h5'],
        'PDF_links':pdfs,'rejected_PDF_links':rejected,'URL_date':path_date(url),'HTML_table_count':len(re.findall(r'<table\b',text,re.I)),
        'title_matches_catalog':len(titles)==1 and titles[0]['period']==expected,'unique_publication_date':len(dates)==1,
        'unique_PDF_URL':len({x['url'] for x in pdfs})==1,'source_ready_for_development':False}


def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];old=deepcopy(l.mandate(state));h=l.handoff(compact=True)
    assert before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211
    assert state['used']['trials']==old['budget']['trials']==119 and state['used']['attempts']==old['budget']['attempts']==118
    assert old['plan_allocation']=={'engineering':99,'research':20} and not OUT.exists() and not PREP.exists()
    assert h['budget_remaining']['seconds']>=3600 and h['budget_remaining']['data_calls']==14 and h['budget_remaining']['storage_bytes']+CAP>=CAP
    source=state['trials']['AER-INFLUENZA-CATALOG-119']['outcome']['evidence_refs'][0];manifest=read_json(s.resolve(source['sha256']))['files']
    inventory=read_json(s.resolve(manifest['report-inventory.json']['sha256']));check=read_json(s.resolve(manifest['inventory-check.json']['sha256']))
    assert (SOURCE119/'report-inventory.json').read_bytes()==s.resolve(manifest['report-inventory.json']['sha256']).read_bytes()
    entries=inventory['reports'];assert len(entries)==265 and sum(x['parent_missing'] for x in entries)==260
    differences={r['url'] for r in check['catalog_vs_path_differences']}
    seeds=[{'url':r['url'],'period':r['period'],'catalog_date':r['catalog_date'],'catalog_ref':{'sha256':r['catalog_sha256'],'page':r['catalog_page']},
        'known_date_difference':r['url'] in differences} for r in entries if r['parent_missing']]
    seeds.sort(key=lambda r:(not r['known_date_difference'],r['period'],r['url']));assert len({r['url'] for r in seeds})==MAX_CALLS
    assert all(allowed(r['url']) and urlsplit(r['url']).path.lower().endswith(('.htm','.html')) for r in seeds)
    cached=[]
    for r in entries:
        if r['parent_missing']:continue
        item=r['parent_HTML'];root=Path(item['source_root']);source_ref=ref(root/'artifact_bundle.json');m=read_json(s.resolve(source_ref['sha256']))['files'];row=item['source']
        raw=s.resolve(m[row['file']]['sha256']).read_bytes();assert raw==(root/row['file']).read_bytes()
        parsed=announcement(row['url'],raw,r['period']);assert parsed['title_matches_catalog'] and parsed['unique_publication_date'] and parsed['unique_PDF_URL']
        cached.append({'entry':r,'source':row,'source_root':str(root),'source_ref':source_ref,'member_ref':m[row['file']],'parsed_preflight':parsed})
    assert len(cached)==5
    sr114=state['trials']['AER-SEMICONDUCTOR-DAILY-INPUT-114']['outcome']['evidence_refs'][0];m114=read_json(s.resolve(sr114['sha256']))['files']
    market=read_json(s.resolve(m114['market-input-check.json']['sha256']));dates=pd.read_parquet(s.resolve(m114[TARGET]['sha256']))['formation_date'].astype(str).tolist()
    assert market['carriers']==44 and market['tushare_points_ceiling']==8000 and market['base_target_cells_equal']==53768
    assert len(dates)==1222 and dates[0]=='2021-07-01' and dates[-1]=='2026-07-16'
    history=ref(HISTORY/'artifact_bundle.json');mh=read_json(s.resolve(history['sha256']))['files'];application=read_json(s.resolve(mh['history-application.json']['sha256']))
    test=read_json(TEST/'receipt.json');assert test['returncode']==0 and test['passed']==4
    for name,sha in test['code_hashes'].items():assert file_hash(ROOT/name)==sha
    assert file_hash(CURL)=='73d24149ff289afc49ec41f08918ef9faa727d39ad993e929757dc2ddafab805'
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    code_refs={p.name:ref(p) for p in CODE};mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1
    mandate['budget']['data_calls']+=246;mandate['budget']['storage_bytes']+=CAP;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[1])
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'mandate.json',mandate)
    write_json(PREP/'preflight.json',{'code_refs':code_refs,'test':test,'source119':source,'inventory_ref':manifest['report-inventory.json'],
        'cached':cached,'seeds':seeds,'source114':sr114,'market_ref':m114['market-input-check.json'],'market':market,'target_ref':m114[TARGET],
        'formation_dates':dates,'history_ref':history,'history_application':application,
        'previous_goal_turn':'progress: source119 completed300catalogrows, exact265reportinventory and78studydate differences; commit82953ed',
        'dependencies_checked_before_revision':True})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    shutil.copytree(TEST,PREP/'test-evidence');preparation=s.freeze_tree(PREP)
    memory=state['trials']['AER-INFLUENZA-CATALOG-119']['memory_application']+' Source119 exact catalog rows and old conflicts remain. Announcement completion is not economic novelty or daily input qualification.'
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':dates[0],'end':dates[-1]},
        'resources':{'seconds':3600.,'data_calls':MAX_CALLS,'storage_bytes':CAP},
        'expected':'Read every previouslyobserved missingannouncement and exactPDFlink to check actual weeklyidentities and date differences before fulloriginal acquisition.',
        'falsifier':'Missing/failed pages, mismatched identities, multiple attachments or unresolved publication clocks prevent complete-source qualification.',
        'diagnostic_question':'Do265catalog identities match originalannouncement contents and which exact original attachments remain missing?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[source,sr114,history,preparation,mandate['requirements_ref']],
        'source_contract':{'seeds':seeds,'cached':cached,'code_refs':code_refs,'max_calls':MAX_CALLS,'workers':4,'timeout':30,'process_timeout':35,
            'response_cap':RESPONSE_CAP,'raw_cap':MAX_CALLS*RESPONSE_CAP,'retries':0,'candidate_designed':False,'source_ready_for_development':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Source119 exact265periodinventory establishes260missingannouncement URLs. Append1engineeringplan/attempt,246requests and96MiB for bounded completeannouncement acquisition; time/science and allolddebits unchanged.'})
    after=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions']
    original=state['directions']['original-influenza-surveillance-source'];direction={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Explicit same-source exactfullperiod announcement reopening, no neweconomicdirection.',first_falsifier=plan['falsifier'],
        priority_reason=plan['expected'],memory_application=memory,history_refs=plan['data_refs'],
        reopening={'reason':'Source119 independentlyverified continuouscatalog andexactmissingURLs with unresolveddate/identity cases.','evidence_refs':[source,preparation]})
    l.direction(direction);l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Readonlythe260registered missingannouncement URLs; saveallfailures anddirectPDFlinks withoutfetchingattachments.'})
    l.plan(plan);token=l.claim(TRIAL,owner='primary-agent-influenza-announcements',lease_seconds=7200)['token']
    OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});shutil.copytree(PREP,OUT/'provenance/preparation')
    print(json.dumps({'trial':TRIAL,'announcement_calls':MAX_CALLS,'workers':4}),flush=True)


def capture():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'capture.json').exists()
    assert file_hash(__file__)==plan['diagnostic_code_ref']['sha256'];rows={}
    def fetch(pair):
        i,item=pair;directory=OUT/'raw'/f'{i:03}';directory.mkdir(parents=True);body=directory/'response.body';started=time.perf_counter()
        row={**item,'ordinal':i,'captured_at':datetime.now(timezone.utc).isoformat(),'request_performed':True}
        args=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0','--connect-timeout','10','--max-time','30','--max-redirs','0',
            '--max-filesize',str(RESPONSE_CAP),'--user-agent','Mozilla/5.0','--header','Accept-Encoding: identity','--dump-header',str(directory/'headers.txt'),
            '--output',str(body),'--write-out','%{json}',item['url']]
        try:
            p=subprocess.run(args,capture_output=True,timeout=35);(directory/'curl-stdout.json').write_bytes(p.stdout);(directory/'curl-stderr.txt').write_bytes(p.stderr)
            m=json.loads(p.stdout.decode('utf-8'));row.update(returncode=p.returncode,http_status=m['http_code'],redirects=m['num_redirects'],curl_error=m.get('errormsg'))
            if (directory/'headers.txt').exists() and (directory/'headers.txt').stat().st_size:row['headers']=parse_headers((directory/'headers.txt').read_bytes())
            assert p.returncode==0 and row['http_status']==200 and row['redirects']==0
            raw=body.read_bytes();assert raw and len(raw)<=RESPONSE_CAP and (b'<html' in raw[:4096].lower() or b'<!doctype html' in raw[:4096].lower())
            row.update(status='received',format='html')
        except Exception as exc:
            if isinstance(exc,subprocess.TimeoutExpired):(directory/'curl-stdout-partial.txt').write_bytes(exc.stdout or b'');(directory/'curl-stderr.txt').write_bytes(exc.stderr or b'')
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        if body.exists():row.update(file=body.relative_to(OUT).as_posix(),sha256=file_hash(body),bytes=body.stat().st_size)
        row['seconds']=time.perf_counter()-started
        return row
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(fetch,pair) for pair in enumerate(plan['source_contract']['seeds'])]
        for future in as_completed(futures):
            row=future.result();rows[row['ordinal']]=row;ordered=[rows[i] for i in sorted(rows)]
            write_json(OUT/'capture.json',{'sources':ordered,'calls':len(rows),'received_bytes':sum(r.get('bytes',0) for r in ordered),'complete':False})
            if len(rows)%20==0 or row['status']!='received':print(json.dumps({'finished':len(rows),'period':row['period'],'status':row['status'],'failed':sum(r['status']!='received' for r in ordered)}),flush=True)
    ordered=[rows[i] for i in sorted(rows)];assert len(ordered)==MAX_CALLS
    write_json(OUT/'capture.json',{'sources':ordered,'calls':len(rows),'received_bytes':sum(r.get('bytes',0) for r in ordered),'complete':True})


def inspect():
    plan=read_json(OUT/'plan.json');capture=read_json(OUT/'capture.json');assert capture['complete'];records=[]
    sources=[{'source':r,'source_root':str(OUT),'reused':False} for r in capture['sources']]
    sources += [{'source':{**c['source'],'period':c['entry']['period'],'catalog_date':c['entry']['catalog_date']},'source_root':c['source_root'],'reused':True} for c in plan['source_contract']['cached']]
    for item in sources:
        r=item['source'];record={**item,'period':r['period'],'catalog_date':r['catalog_date']}
        if r['status']!='received':record['parse_status']='not_received';records.append(record);continue
        try:
            p=Path(item['source_root'])/r['file'];raw=p.read_bytes();assert file_hash(p)==r['sha256']
            record.update(parse_status='parsed',parsed=announcement(r['url'],raw,r['period']))
            dest=OUT/'text'/f"{r['period']}.txt";dest.parent.mkdir(exist_ok=True);dest.write_text(visible(raw.decode('utf-8-sig')),encoding='utf-8')
            record['visible_text_file']=dest.relative_to(OUT).as_posix()
        except Exception as exc:record.update(parse_status='failed',error_type=type(exc).__name__,error=str(exc))
        records.append(record)
    records.sort(key=lambda r:r['period']);write_json(OUT/'announcements.json',{'records':records,'new_calls':capture['calls'],'new_bytes':capture['received_bytes'],
        'read_HTML':sum(r['parse_status']=='parsed' for r in records),'source_ready_for_development':False,'candidate_designed':False})
    print(json.dumps({'records':len(records),'parsed':sum(r['parse_status']=='parsed' for r in records),'new_bytes':capture['received_bytes'],
        'title_mismatches':[r['period'] for r in records if r.get('parsed') and not r['parsed']['title_matches_catalog']],
        'nonunique_PDFs':[r['period'] for r in records if r.get('parsed') and not r['parsed']['unique_PDF_URL']]}),flush=True)


def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');review=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running'
    assert review['status']=='blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed']
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
        'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file()),'data_calls':read_json(OUT/'capture.json')['calls']}
    assert usage['seconds']<=3600 and usage['storage_bytes']<=CAP and usage['data_calls']<=MAX_CALLS
    l.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)}
    path=ROOT/'reports/aer-influenza-announcements.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','capture','inspect','finish'])
    {'start':start,'capture':capture,'inspect':inspect,'finish':finish}[p.parse_args().action]()
