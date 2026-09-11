"""Source62: check a conditional initial-announcement input before economic design."""
from copy import deepcopy
from datetime import datetime
from pathlib import Path
import importlib.metadata
import json
import re
import shutil
import subprocess
import sys
import time
import zipfile

import pandas as pd
import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref
from aer_treasury_calendar_input import docx_tables, sheet_tables, ordinary_coupon_rows, AnnouncedCalendar

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-treasury-announced-input-v1'
TRIAL='AER-TREASURY-ANNOUNCED-INPUT-62'
DIRECTION='treasury-initial-announcement-input'
BUNDLED='C:/Users/zijunliu/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
XLS_PYTHON='D:/miniconda3/envs/backtesting/python.exe'

XLS_WORKER='''
import json,sys,xlrd
out=[]
for job in json.load(open(sys.argv[1],encoding='utf-8')):
 if not job['path'].endswith('.xls'):continue
 b=xlrd.open_workbook(job['path'],formatting_info=True);sheets=[]
 for s in b.sheets():
  rows=[]
  for r in range(s.nrows):
   row=[]
   for c in range(s.ncols):
    cell=s.cell(r,c);v=cell.value
    if cell.ctype==3:v=xlrd.xldate_as_datetime(v,b.datemode).isoformat()
    fmt=b.format_map[b.xf_list[cell.xf_index].format_key].format_str
    row.append({'value':v,'type':cell.ctype,'number_format':fmt})
   rows.append(row)
  sheets.append({'name':s.name,'rows':rows,'merged_cells':s.merged_cells})
 out.append({'sha256':job['sha256'],'sheets':sheets})
print(json.dumps({'python':sys.executable,'parser':'xlrd','version':xlrd.__version__,'files':out},ensure_ascii=True))
'''
XLSX_WORKER='''
import json,sys,openpyxl
out=[]
for job in json.load(open(sys.argv[1],encoding='utf-8')):
 if not job['path'].endswith('.xlsx'):continue
 b=openpyxl.load_workbook(job['path'],data_only=False);sheets=[]
 for s in b:
  sheets.append({'name':s.title,'rows':[[{'value':c.value,'type':c.data_type,'number_format':c.number_format} for c in row] for row in s],
    'merged_cells':[str(m) for m in s.merged_cells.ranges]})
 out.append({'sha256':job['sha256'],'sheets':sheets})
print(json.dumps({'python':sys.executable,'parser':'openpyxl','version':openpyxl.__version__,'files':out},ensure_ascii=True,default=str))
'''


def start():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);store=CentralStore();state=ledger.status()
    assert state['sha256']==read_json(ROOT/'reports/aer-treasury-calendar-clock.json')['handoff']['ledger_sha256']
    assert state['state']['lease'] is None and state['state']['used']['trials']==61 and not OUT.exists()
    m=ledger.mandate(state['state']);assert m['budget']['trials']==64 and m['plan_allocation']=={'engineering':49,'research':15}
    source=ref(ROOT/'artifacts/aer-treasury-calendar-source-v7/artifact_bundle.json')
    prior=ref(ROOT/'artifacts/aer-treasury-calendar-source-v6/artifact_bundle.json')
    history=ref(ROOT/'artifacts/aer-history-v22/artifact_bundle.json')
    recall=ref(ROOT/'artifacts/aer-treasury-missing-preparation-v1/artifact_bundle.json')
    ready=ref(ROOT/'artifacts/aer-ready-base-v3/artifact_bundle.json')
    contract=ref(ROOT/'docs/adaptive-etf-treasury-input-contract.md')
    for r in [source,prior,history,recall,ready]:store.resolve(r['sha256'])
    ledger.direction({'direction_id':DIRECTION,
        'mechanism':'Source-only as-of replay of published original ordinary-coupon Treasury schedules, retaining unknown and tentative inputs',
        'difference':'Explicitly inspect an initial-announcement input. This does not resolve or replace the old full-quarter pre-event claim and does not claim actual issuance or later corrections.',
        'scope':{'assets':['511260.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Any ordinary-coupon row or publication bound cannot be parsed or an unpublished row enters an earlier query.',
        'priority_reason':'All21requiredquarter files and explicit recorded publication bounds now exist, including three earlier source60/61clock bindings.',
        'memory_query':'国债发行','memory_application':'Exact source historyv22 and source57recall retained. Source55-61 late/tentative/actual-issuance limits remain; no new economic formula.',
        'history_refs':[source,prior,history,recall,ready,contract],
        'reopening':{'reason':'A predeclared conditional source representation, prior to candidate design; preserve the stricter original fullquarter timing failure.','evidence_refs':[source,prior,contract]}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Validate all source rows and causal input reads before any candidate design.',
        'next_action':'Re-decode rawExcel files, normalize explicit ordinary-coupon cells, and check all actualBase session queries.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'The conditional original-announcement input may be fully replayable while some early event dates remain unknown at decision time.',
        'falsifier':'Any ordinary-coupon parse error, missingquarter, unpublished data consumption, ambiguous date or unverified sourcebyte prevents readiness.',
        'resources':{'seconds':3600.,'data_calls':0,'storage_bytes':134217728},
        'diagnostic_question':'Can every original ordinary-coupon row and every1222-day input read be reconciled under explicit recorded-publication bounds without treating unknown as zero?',
        'memory_application':'No candidate signal, target, account, economic ranking or return. Actual issuance, later changes, specials, bills and savings remain separate data scopes.',
        'diagnostic_code_ref':ref(__file__),'data_refs':[source,prior,history,recall,ready,contract,ref(ROOT/'tools/aer_treasury_calendar_input.py')],
        'source_contract':{'definition_ref':contract,'required_quarters':21,'start':'2021-07-01','end':'2026-07-16',
            'consume':'All ordinary-coupon, key-tenor and ultra-long generalTreasury initialcalendar rows; never specials, discount bills or savings.',
            'unknown':'Unavailablequarter or tentativeordinarydate gives unknown, not an emptycalendar. Source bounds use strict formationclose > publicationprecisionend.',
            'causal_check':'Every current/next-session query against an independently pruned publicationprefix, plus synthetic future-mutation, tentative and unknown tests.',
            'decode_check':'Exact original bytes verified onNAS. Re-decodeXLS with existingxlrd fallback since bundled runtime lacks it, XLSX with bundledopenpyxl; compare all cells and merges to the original frozen readback.',
            'date_check':'Excelhiddenyear conflicts are retained and not shifted. Chinese month/day uses documentyear. Do not shift nontrading dates.',
            'qualification':'Only conditional original-announcement input readiness; never first-vintage, all-event timeliness or deployment.',
            'network_requests':0}}
    ledger.plan(plan);token=ledger.claim(TRIAL,owner='primary-agent-treasury-input',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now().astimezone().isoformat()})
    write_json(OUT/'plan.json',plan);write_json(OUT/'lane-before.json',state)
    for name in [Path(__file__).name,'aer_treasury_calendar_input.py']:
        shutil.copyfile(ROOT/'tools'/name,OUT/name)
    shutil.copyfile(ROOT/'docs/adaptive-etf-treasury-input-contract.md',OUT/'input-contract.md')
    build(store)


def build(store):
    catalog_path=ROOT/'artifacts/aer-treasury-calendar-source-v7/quarter-source-catalog.json'
    assert file_hash(store.resolve(file_hash(catalog_path)))==file_hash(catalog_path)
    catalog=read_json(catalog_path);selected=[q for q in catalog['quarter_catalog'] if q['quarter'] in catalog['actual_base_overlapping_quarters']]
    assert len(selected)==21
    sources={};projections={};decoder_refs={}
    for version in [2,3,4,5]:
        path=ROOT/f'artifacts/aer-treasury-calendar-source-v{version}/attachment-inspection.json'
        assert file_hash(store.resolve(file_hash(path)))==file_hash(path)
        for f in read_json(path)['files']:
            if 'sheets' in f:projections.setdefault(f['sha256'],f);decoder_refs.setdefault(f['sha256'],ref(path))
    jobs=[];quarters={}
    for q in selected:
        a=q['attachments'][0];p=Path(a['path']);assert file_hash(p)==a['sha256'];store.resolve(a['sha256'])
        clock=q['earliest_recorded_page_clock'];assert clock
        assert file_hash(Path(clock['page_path']))==clock['page_sha256'];store.resolve(clock['page_sha256'])
        sources[q['quarter']]=p
        quarters[q['quarter']]={'document_sha256':a['sha256'],'source_path':str(p),'source_url':a['url'],
            'available_after':clock['conservative_end_of_precision_bound'],'timezone':'Asia/Shanghai','publication_record':clock}
        if p.suffix in ['.xls','.xlsx']:jobs.append({'path':str(p),'sha256':a['sha256'],'quarter':q['quarter']})
    write_json(OUT/'excel-jobs.json',jobs)
    redecoded=[];runtime=[];raw_date_conflicts=[]
    for interpreter,script in [(XLS_PYTHON,XLS_WORKER),(BUNDLED,XLSX_WORKER)]:
        proc=subprocess.run([interpreter,'-B','-c',script,str(OUT/'excel-jobs.json')],capture_output=True,check=True)
        result=json.loads(proc.stdout);runtime.append({k:result[k] for k in ['python','parser','version']})
        for current in result['files']:
            old=projections[current['sha256']];assert len(current['sheets'])==len(old['sheets'])
            job=next(j for j in jobs if j['sha256']==current['sha256'])
            for cs,os in zip(current['sheets'],old['sheets']):
                assert cs['name']==os['name']
                assert sorted(cs['merged_cells'],key=str)==sorted(os['merged_cells'],key=str)
                assert [[{k:c[k] for k in ['value','type']} for c in r] for r in cs['rows']]==[[{k:c[k] for k in ['value','type']} for c in r] for r in os['rows']]
                for ri,row in enumerate(cs['rows']):
                    for ci,cell in enumerate(row):
                        if re.match(r'^20\d{2}-\d{2}-\d{2}',str(cell['value'])) and str(cell['value'])[:4]!=job['quarter'][:4]:
                            raw_date_conflicts.append({'quarter':job['quarter'],'sheet':cs['name'],'row_zero_based':ri,'column_zero_based':ci,
                                'raw_cell':cell,'document_sha256':job['sha256'],'corrected':False})
            current.update(previous_projection_ref=decoder_refs[current['sha256']],all_cells_and_merges_equal=True)
            redecoded.append(current)
    write_json(OUT/'excel-redecode.json',{'runtime':runtime,'files':redecoded,'raw_date_year_conflicts':raw_date_conflicts})
    events=[];audits=[];errors=[];decoded=[]
    for quarter,p in sources.items():
        sha=quarters[quarter]['document_sha256']
        try:
            if p.suffix in ['.xls','.xlsx']:tables=sheet_tables(projections[sha])
            else:tables=docx_tables(p)
            rows,audit,issues=ordinary_coupon_rows(quarter,tables,sha)
            events.extend(rows);audits.append({'quarter':quarter,'tables':audit,'ordinary_coupon_rows':len(rows)})
            errors.extend({'quarter':quarter,**i} for i in issues)
            decoded.append({'quarter':quarter,'source_ref':ref(p),'tables':tables})
        except Exception as exc:errors.append({'quarter':quarter,'error_type':type(exc).__name__,'error':str(exc)})
    write_json(OUT/'decoded-tables.json',decoded);write_json(OUT/'ordinary-coupon-events.json',events)
    write_json(OUT/'quarter-publications.json',quarters)
    calendar_path=ROOT/'artifacts/aer-ready-base-v3/legacy-return-library.parquet'
    assert file_hash(store.resolve(file_hash(calendar_path)))==file_hash(calendar_path)
    days=pd.read_parquet(calendar_path,columns=['trade_date'])['trade_date'].dt.strftime('%Y-%m-%d').tolist()
    assert len(days)==len(set(days))==1222 and days[0]=='2021-07-01' and days[-1]=='2026-07-16'
    calendar=AnnouncedCalendar(quarters,events);queries=[];non_sessions=[];late=[]
    for e in events:
        d=e['planned_auction_date']
        if not d or d<days[0] or d>days[-1]:continue
        if d not in days:non_sessions.append(e['event_id']);continue
        previous=[s for s in days if s<d]
        if not previous or not calendar.for_date(previous[-1]+'T15:00:00',d)['known']:late.append(e['event_id'])
    for i,day in enumerate(days):
        close=day+'T15:00:00';available={k:v for k,v in quarters.items() if datetime.fromisoformat(v['available_after'])<datetime.fromisoformat(close)}
        prefix=AnnouncedCalendar(available,[e for e in events if e['quarter'] in available])
        for when in [day]+([days[i+1]] if i+1<len(days) else []):
            row=calendar.for_date(close,when);pruned=prefix.for_date(close,when)
            assert row['known']==pruned['known'] and row['rows']==pruned['rows'],'Future publication entered earlier input'
            queries.append({'formation_date':day,'event_date':when,'known':row['known'],'reason':row['reason'],
                'event_ids':None if row['rows'] is None else [e['event_id'] for e in row['rows']]})
    write_json(OUT/'daily-input-queries.json',queries)
    validation={'quarters':len(quarters),'ordinary_coupon_rows':len(events),'table_audits':audits,'parse_errors':errors,
        'actual_base_sessions':len(days),'input_queries':len(queries),'all_publication_prefix_checks_equal':True,
        'unknown_queries':sum(not q['known'] for q in queries),'late_event_ids':late,'in_window_non_session_event_ids':non_sessions,
        'tentative_event_ids':[e['event_id'] for e in events if e['date_status']=='tentative'],
        'raw_excel_year_conflicts':raw_date_conflicts,'raw_excel_year_conflicts_corrected':False,
        'calendar_ref':ref(calendar_path),'candidate_designed':False,'candidate_returns':None,
        'runtime':{'python':sys.executable,'pandas':pd.__version__,'excel_decoders':runtime},
        'original_fullquarter_timing_qualified':False,'first_vintage_qualified':False,'actual_issuance_qualified':False,
        'conditional_input_ready':not errors and not non_sessions and len(set(e['quarter'] for e in events))==21}
    write_json(OUT/'validation.json',validation)
    print(json.dumps({k:validation[k] for k in ['quarters','ordinary_coupon_rows','parse_errors','input_queries','unknown_queries','in_window_non_session_event_ids','conditional_input_ready']},ensure_ascii=False),flush=True)


def finish():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);store=CentralStore()
    execution=read_json(OUT/'execution.json');review=read_json(OUT/'review.json')
    assert review['candidate_returns'] is None and review['candidate_designed'] is False
    assert review['status'] in ['inconclusive','blocked_qualification']
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    bundle=store.freeze_tree(OUT)
    elapsed=(datetime.now().astimezone()-datetime.fromisoformat(execution['started_at'])).total_seconds()
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':elapsed,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    result={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    write_json(ROOT/'reports/aer-treasury-announced-input.json',result)
    print(json.dumps({'evidence_ref':bundle,'handoff':result['handoff']},ensure_ascii=False))


if __name__=='__main__':
    assert len(sys.argv)==2 and sys.argv[1] in ['start','finish']
    (start if sys.argv[1]=='start' else finish)()
