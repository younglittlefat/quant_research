"""Source119: bounded catalog and boundary-page inventory, no economic rule."""
from copy import deepcopy
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin
import argparse
import json
import re
import shutil
import subprocess
import time

import pandas as pd
from aer_influenza_source import OUT as SOURCE116, HISTORY, CURL, allowed, PREFIX
from aer_influenza_originals import parse_headers
from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-influenza-catalog-v1';PREP=ROOT/'artifacts/aer-influenza-catalog-preparation-v1';TEST=ROOT/'artifacts/aer-influenza-catalog-tests-v1'
TRIAL='AER-INFLUENZA-CATALOG-119';DIRECTION='original-influenza-surveillance-catalog-reopening'
BEFORE='7c13b3e399e8d610eb62863ca0051bd436482386807f2e6247a19947415fbb65'
CAP=24*1024**2;RESPONSE_CAP=256*1024;RAW_CAP=4*1024**2
CODE=[Path(__file__),ROOT/'docs/adaptive-etf-influenza-catalog.md',ROOT/'tests/test_influenza_catalog.py',
      ROOT/'tools/aer_influenza_originals.py',ROOT/'tools/aer_influenza_transport.py',ROOT/'tools/aer_influenza_source.py',ROOT/'tools/aer_semiconductor_source.py']
TARGET='market110/run/accounts/02b6ba4d924334459d08936400a6f948363a184a4256916ea5755eeb778c61ae/frozen_targets.parquet'


class Catalog(HTMLParser):
    def __init__(self):super().__init__();self.items=[];self.item=None;self.anchor=None
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='li':self.item={'text':'','links':[]}
        if tag=='a' and self.item is not None and attrs.get('href'):self.anchor={'href':attrs['href'],'text':''}
    def handle_data(self,data):
        if self.item is not None:self.item['text']+=data
        if self.anchor is not None:self.anchor['text']+=data
    def handle_endtag(self,tag):
        if tag=='a' and self.anchor is not None:
            if self.item is not None:self.item['links'].append(self.anchor)
            self.anchor=None
        if tag=='li' and self.item is not None:self.items.append(self.item);self.item=None


def catalog(url,raw):
    text=raw.decode('utf-8-sig');p=Catalog();p.feed(text);rows=[];unparsed=[]
    for item in p.items:
        for anchor in item['links']:
            if not re.search(r'20\d{2}',anchor['text']) or '周' not in anchor['text']:continue
            row={**anchor,'url':urljoin(url,anchor['href']),'raw_item_text':item['text']}
            try:
                assert allowed(row['url']) and row['url'].lower().endswith(('.htm','.html'))
                m=re.fullmatch(r'\s*(20\d{2})\s*年?\s*第\s*(\d{1,2})\s*周\s*',anchor['text']);assert m
                year,week=map(int,m.groups());week_end=date.fromisocalendar(year,week,7)
                dates=re.findall(r'\((\d{4}-\d{2}-\d{2})\)',item['text']);assert len(dates)==1
                published=date.fromisoformat(dates[0]);row.update(period=f'{year}-W{week:02}',year=year,week=week,week_end=week_end.isoformat(),catalog_date=published.isoformat())
                rows.append(row)
            except Exception as exc:row.update(error_type=type(exc).__name__,error=str(exc));unparsed.append(row)
    count=re.search(r'var\s+countPage\s*=\s*(\d+)',text);current=re.search(r'var\s+currentPage\s*=\s*(\d+)',text)
    return {'entries':rows,'unparsed':unparsed,'countPage':int(count.group(1)) if count else None,'currentPage':int(current.group(1)) if current else None}


def boundary(entries,cutoff):
    eligible=[r for r in entries if r['catalog_date']<=cutoff]
    if not eligible:return {'cutoff':cutoff,'status':'absent','candidates':[]}
    latest=max((r['catalog_date'],r['year'],r['week']) for r in eligible)
    selected=[r for r in eligible if (r['catalog_date'],r['year'],r['week'])==latest]
    by_url={r['url']:r for r in selected}
    return {'cutoff':cutoff,'status':'unique' if len(by_url)==1 else 'ambiguous','candidates':list(by_url.values()),'public_clock_qualified':False}


def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];old=deepcopy(l.mandate(state));h=l.handoff(compact=True)
    assert before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211
    assert state['used']['trials']==old['budget']['trials']==118 and state['used']['attempts']==old['budget']['attempts']==117
    assert old['plan_allocation']=={'engineering':98,'research':20} and not OUT.exists() and not PREP.exists()
    for k,v in {'seconds':1200,'data_calls':14,'storage_bytes':CAP}.items():assert h['budget_remaining'][k]>=v
    source=state['trials']['AER-INFLUENZA-SOURCE-116']['outcome']['evidence_refs'][0];manifest=read_json(s.resolve(source['sha256']))['files'];receipt=read_json(s.resolve(manifest['capture.json']['sha256']))
    selected={};cached=[]
    for r in receipt['sources']:
        if r['status']!='received' or r.get('format')!='html':continue
        obj=manifest[r['file']];assert (SOURCE116/r['file']).read_bytes()==s.resolve(obj['sha256']).read_bytes();selected[r['file']]=obj;cached.append(r)
    catalogs=[r for r in cached if r['kind']=='catalog'];assert len(catalogs)==3
    parsed=[catalog(r['url'],(SOURCE116/r['file']).read_bytes()) for r in catalogs]
    assert [r['currentPage'] for r in parsed]==[0,12,14] and all(r['countPage']==30 and not r['unparsed'] and len(r['entries'])==20 for r in parsed)
    source114=state['trials']['AER-SEMICONDUCTOR-DAILY-INPUT-114']['outcome']['evidence_refs'][0];sm=read_json(s.resolve(source114['sha256']))['files']
    market=read_json(s.resolve(sm['market-input-check.json']['sha256']));targets=pd.read_parquet(s.resolve(sm[TARGET]['sha256']))
    dates=targets['formation_date'].astype(str).tolist();assert len(dates)==1222 and dates[0]=='2021-07-01' and dates[-1]=='2026-07-16'
    assert market['carriers']==44 and market['tushare_points_ceiling']==8000 and market['base_target_cells_equal']==53768
    history=ref(HISTORY/'artifact_bundle.json');hm=read_json(s.resolve(history['sha256']))['files'];application=read_json(s.resolve(hm['history-application.json']['sha256']))
    test=read_json(TEST/'receipt.json');assert test['returncode']==0 and test['passed']==3
    for name,sha in test['code_hashes'].items():assert file_hash(ROOT/name)==sha
    assert file_hash(CURL)=='73d24149ff289afc49ec41f08918ef9faa727d39ad993e929757dc2ddafab805'
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    code_refs={p.name:ref(p) for p in CODE};mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[1])
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'mandate.json',mandate)
    write_json(PREP/'preflight.json',{'code_refs':code_refs,'test':test,'source116':source,'selected_members':selected,'cached_HTML':cached,
        'source114':source114,'market_ref':sm['market-input-check.json'],'market':market,'target_ref':sm[TARGET],
        'formation_dates':dates,'history_ref':history,'history_application':application,
        'previous_goal_turn':'progress: source118 recovered3originals, source timing/denominator evidence archived, commitef31bf8',
        'dependencies_checked_before_revision':True,'resource_ceilings_unchanged':True})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    shutil.copytree(TEST,PREP/'test-evidence');preparation=s.freeze_tree(PREP)
    memory=state['trials']['AER-INFLUENZA-ORIGINALS-118']['memory_application']+' Source118 samples and all old failures stand. Catalog/date inventory is not daily data or economic novelty.'
    seeds=[{'url':PREFIX+f'index_{n}.htm','kind':'catalog','page':n} for n in range(1,14) if n!=12];assert len(seeds)==12
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':dates[0],'end':dates[-1]},'resources':{'seconds':1200.,'data_calls':14,'storage_bytes':CAP},
        'expected':'Observed catalog pages bracket the actual1222Base formation dates and identify exact report identities, gaps and boundary notices.',
        'falsifier':'Failed/mutable catalog coverage, invalid/duplicate weeks or conflicting clocks prevents complete-source qualification.',
        'diagnostic_question':'Which dated original reports cover the actual research period and which boundary evidence is missing?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[source,source114,history,preparation,mandate['requirements_ref']],
        'source_contract':{'seeds':seeds,'cached_HTML':cached,'code_refs':code_refs,'boundaries':[dates[0],dates[-1]],'max_calls':14,
            'timeout':30,'response_cap':RESPONSE_CAP,'raw_cap':RAW_CAP,'retries':0,'candidate_designed':False,'source_ready_for_development':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Three observed catalog pages bracket study period; append one bounded12catalog+up to2boundary sourceplan/attempt, no resourceceiling increase or old debit/science change.'})
    after=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions']
    original=state['directions']['original-influenza-surveillance-source'];direction={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Explicit same-source full-period catalog reopening, no independent economic direction.',first_falsifier=plan['falsifier'],
        priority_reason=plan['expected'],memory_application=memory,history_refs=plan['data_refs'],
        reopening={'reason':'Successful116catalog0/12/14 provide concrete bracket and JS routes; completed117/118 originals expose exact data/clock requirements.','evidence_refs':[source,preparation]})
    l.direction(direction);l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Capture fixed missingcatalogs then unique boundarynotices only.'})
    l.plan(plan);token=l.claim(TRIAL,owner='primary-agent-influenza-catalog',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});shutil.copytree(PREP,OUT/'provenance/preparation')
    print(json.dumps({'trial':TRIAL,'catalog_calls':12,'boundary_calls_cap':2}),flush=True)


def capture():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'capture.json').exists()
    assert file_hash(__file__)==plan['diagnostic_code_ref']['sha256'];rows=[];total=0;catalogs=[];boundaries=[]
    for cached in plan['source_contract']['cached_HTML']:
        if cached['kind']=='catalog':catalogs.append({'source':cached,'reused':True,'parsed':catalog(cached['url'],(SOURCE116/cached['file']).read_bytes())})
    def fetch(item):
        nonlocal total
        assert len(rows)<14 and total<RAW_CAP;directory=OUT/'raw'/f'{len(rows):03}';directory.mkdir(parents=True);body=directory/'response.body';started=time.perf_counter()
        row={**item,'captured_at':datetime.now(timezone.utc).isoformat(),'request_performed':True}
        args=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0','--connect-timeout','10','--max-time','30','--max-redirs','0',
            '--max-filesize',str(min(RESPONSE_CAP,RAW_CAP-total)),'--user-agent','Mozilla/5.0','--header','Accept-Encoding: identity',
            '--dump-header',str(directory/'headers.txt'),'--output',str(body),'--write-out','%{json}',item['url']]
        try:
            p=subprocess.run(args,capture_output=True,timeout=35);(directory/'curl-stdout.json').write_bytes(p.stdout);(directory/'curl-stderr.txt').write_bytes(p.stderr)
            m=json.loads(p.stdout.decode('utf-8'));row.update(returncode=p.returncode,http_status=m['http_code'],redirects=m['num_redirects'],curl_error=m.get('errormsg'))
            if (directory/'headers.txt').exists() and (directory/'headers.txt').stat().st_size:row['headers']=parse_headers((directory/'headers.txt').read_bytes())
            assert p.returncode==0 and row['http_status']==200 and row['redirects']==0
            raw=body.read_bytes();assert raw and (b'<html' in raw[:4096].lower() or b'<!doctype html' in raw[:4096].lower());row.update(status='received',format='html')
        except Exception as exc:
            if isinstance(exc,subprocess.TimeoutExpired):(directory/'curl-stdout-partial.txt').write_bytes(exc.stdout or b'');(directory/'curl-stderr.txt').write_bytes(exc.stderr or b'')
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        raw=body.read_bytes() if body.exists() else b'';total+=len(raw)
        if body.exists():row.update(file=body.relative_to(OUT).as_posix(),sha256=file_hash(body),bytes=len(raw))
        row['seconds']=time.perf_counter()-started;rows.append(row);write_json(OUT/'capture.json',{'sources':rows,'calls':len(rows),'received_bytes':total,'complete':False})
        print(json.dumps({k:row.get(k) for k in ['kind','page','status','http_status','bytes','curl_error']}),flush=True)
        return row,raw
    for item in plan['source_contract']['seeds']:
        row,raw=fetch(item)
        if row['status']=='received':catalogs.append({'source':row,'reused':False,'parsed':catalog(row['url'],raw)})
    entries=[{**e,'catalog_page':r['parsed']['currentPage'],'catalog_sha256':r['source']['sha256']} for r in catalogs for e in r['parsed']['entries']]
    write_json(OUT/'catalogs.json',{'catalogs':catalogs,'entries':entries})
    cached={r['url']:r for r in plan['source_contract']['cached_HTML']}
    for cutoff in plan['source_contract']['boundaries']:
        b=boundary(entries,cutoff)
        if b['status']=='unique':
            selected=b['candidates'][0]
            if selected['url'] in cached:b.update(source=cached[selected['url']],reused=True)
            elif any(r['url']==selected['url'] for r in rows):b.update(source=next(r for r in rows if r['url']==selected['url']),reused=True)
            else:r,_=fetch({'url':selected['url'],'kind':'boundary_report','cutoff':cutoff});b.update(source=r,reused=False)
        boundaries.append(b)
    write_json(OUT/'boundaries.json',{'boundaries':boundaries,'catalog_completeness_still_requires_review':True})
    write_json(OUT/'capture.json',{'sources':rows,'calls':len(rows),'received_bytes':total,'complete':True})


def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');review=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running'
    assert review['status']=='blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed']
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
        'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file()),'data_calls':read_json(OUT/'capture.json')['calls']}
    assert usage['seconds']<=1200 and usage['storage_bytes']<=CAP and usage['data_calls']<=14
    l.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)}
    path=ROOT/'reports/aer-influenza-catalog.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','capture','finish']);{'start':start,'capture':capture,'finish':finish}[p.parse_args().action]()
