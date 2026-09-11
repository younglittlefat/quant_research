"""Source63: repair explicit ordinary-coupon headings and fail closed on parsing errors."""
from copy import deepcopy
from datetime import datetime
from pathlib import Path
import json
import shutil
import sys

import pandas as pd
import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref
from aer_treasury_calendar_input import docx_tables, sheet_tables, ordinary_coupon_rows, AnnouncedCalendar

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-treasury-announced-input-v2'
OLD=ROOT/'artifacts/aer-treasury-announced-input-v1'
TRIAL='AER-TREASURY-ANNOUNCED-INPUT-63'
DIRECTION='treasury-initial-announcement-input-v2'


def start():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);store=CentralStore();state=ledger.status()
    assert state['sha256']==read_json(ROOT/'reports/aer-treasury-announced-input.json')['handoff']['ledger_sha256']
    assert state['state']['lease'] is None and state['state']['used']['trials']==62 and not OUT.exists()
    m=ledger.mandate(state['state']);assert m['budget']['trials']==64 and m['plan_allocation']=={'engineering':49,'research':15}
    source=ref(ROOT/'artifacts/aer-treasury-calendar-source-v7/artifact_bundle.json')
    prior=ref(ROOT/'artifacts/aer-treasury-calendar-source-v6/artifact_bundle.json')
    history=ref(ROOT/'artifacts/aer-history-v22/artifact_bundle.json')
    recall=ref(ROOT/'artifacts/aer-treasury-missing-preparation-v1/artifact_bundle.json')
    ready=ref(ROOT/'artifacts/aer-ready-base-v3/artifact_bundle.json')
    contract=ref(ROOT/'docs/adaptive-etf-treasury-input-contract.md')
    for r in [source,prior,history,recall,ready]:store.resolve(r['sha256'])
    old_source=ref(OLD/'artifact_bundle.json');store.resolve(old_source['sha256'])
    revised=deepcopy(m);revised['plan_allocation']={'engineering':50,'research':14}
    revision=ledger.revise({'mandate':revised,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Transfer one unused research slot to the exact source62 heading-parser repair; total64 and all other limits/scientific conditions unchanged.'})
    after=ledger.status()
    for k in ['used','trials','exposures','confirmations','rounds']:assert state['state'][k]==after['state'][k],k
    assert after['state']['versions'][:-1]==state['state']['versions']
    check=deepcopy(revised);check['plan_allocation']=m['plan_allocation'];assert check==m
    ledger.direction({'direction_id':DIRECTION,
        'mechanism':'Source-only as-of replay of published original ordinary-coupon Treasury schedules, retaining unknown and tentative inputs',
        'difference':'Repair only three2024ordinary-coupon headings containing parentheticaltenor descriptions and make failedquarter inputs unknown. Preserve the original401rows and original input contract; no new economic mechanism.',
        'scope':{'assets':['511260.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Any ordinary-coupon row or publication bound cannot be parsed or an unpublished row enters an earlier query.',
        'priority_reason':'Source62 rawtables show40 explicit ordinarycoupon rows omitted solely by heading recognition; no missing source bytes.',
        'memory_query':'国债发行','memory_application':'Exact source historyv22 and source57recall retained. Source55-61 late/tentative/actual-issuance limits remain; no new economic formula.',
        'history_refs':[source,prior,history,recall,ready,contract,old_source],
        'reopening':{'reason':'Exact parser failure in62; same conditional source contract and strict original time limits retained.','evidence_refs':[source,prior,contract,old_source]}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Validate all source rows and causal input reads before any candidate design.',
        'next_action':'Reuse62verifiedExcel readback; parse explicit ordinary headings and verify all401oldrows unchanged,40newrows accounted and source errors unknown.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'The conditional original-announcement input may be fully replayable while some early event dates remain unknown at decision time.',
        'falsifier':'Any ordinary-coupon parse error, missingquarter, unpublished data consumption, ambiguous date or unverified sourcebyte prevents readiness.',
        'resources':{'seconds':3600.,'data_calls':0,'storage_bytes':134217728},
        'diagnostic_question':'Can every original ordinary-coupon row and every1222-day input read be reconciled under explicit recorded-publication bounds without treating unknown as zero?',
        'memory_application':'No candidate signal, target, account, economic ranking or return. Actual issuance, later changes, specials, bills and savings remain separate data scopes.',
        'diagnostic_code_ref':ref(__file__),'data_refs':[source,prior,history,recall,ready,contract,old_source,ref(ROOT/'tools/aer_treasury_calendar_input.py')],
        'source_contract':{'definition_ref':contract,'required_quarters':21,'start':'2021-07-01','end':'2026-07-16',
            'consume':'All ordinary-coupon, key-tenor and ultra-long generalTreasury initialcalendar rows; never specials, discount bills or savings.',
            'unknown':'Unavailablequarter or tentativeordinarydate gives unknown, not an emptycalendar. Source bounds use strict formationclose > publicationprecisionend.',
            'causal_check':'Every current/next-session query against an independently pruned publicationprefix, plus synthetic future-mutation, tentative and unknown tests.',
            'decode_check':'Reuse exact NAS/SHA256-verified62Excel re-decode and every original rawbyte; only heading/fail-closed logic changes. Require all401old normalizedrows exactly unchanged and newly includedrows confined to the three specified tables.',
            'date_check':'Excelhiddenyear conflicts are retained and not shifted. Chinese month/day uses documentyear. Do not shift nontrading dates.',
            'qualification':'Only conditional original-announcement input readiness; never first-vintage, all-event timeliness or deployment.',
            'network_requests':0}}
    ledger.plan(plan);token=ledger.claim(TRIAL,owner='primary-agent-treasury-input',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now().astimezone().isoformat()})
    write_json(OUT/'plan.json',plan);write_json(OUT/'lane-before.json',state)
    write_json(OUT/'allocation-preservation.json',{'revision':revision,'after':after,'old_consumption_and_science_unchanged':True})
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
    readback=OLD/'excel-redecode.json';assert file_hash(store.resolve(file_hash(readback)))==file_hash(readback)
    previous=read_json(readback);redecoded=previous['files'];runtime=previous['runtime'];raw_date_conflicts=previous['raw_date_year_conflicts']
    assert {f['sha256'] for f in redecoded}=={j['sha256'] for j in jobs}
    assert all(f['all_cells_and_merges_equal'] for f in redecoded)
    shutil.copyfile(readback,OUT/'excel-redecode.json')
    write_json(OUT/'excel-readback-reuse.json',{'source_ref':ref(readback),'raw_files':[ref(Path(j['path'])) for j in jobs],
        'new_decoder_processes':0,'network_requests':0,'all_prior_successful_checks_preserved':True})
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
    old_events=read_json(OLD/'ordinary-coupon-events.json');old_by_id={e['event_id']:e for e in old_events}
    new_by_id={e['event_id']:e for e in events}
    assert len(old_events)==401 and all(new_by_id[k]==v for k,v in old_by_id.items())
    added=[e for e in events if e['event_id'] not in old_by_id]
    assert len(added)==40 and {(e['quarter'],e['table_index']) for e in added}=={('2024Q1',0),('2024Q1',1),('2024Q2',0)}
    write_json(OUT/'parser-repair-comparison.json',{'old_ref':ref(OLD/'ordinary-coupon-events.json'),'old_rows_unchanged':401,
        'added_rows':added,'added_row_count':40,'old_status_and_consumption_preserved':True})
    for quarter,doc in quarters.items():doc['input_errors']=[e for e in errors if e['quarter']==quarter]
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
    write_json(ROOT/'reports/aer-treasury-announced-input-repair.json',result)
    print(json.dumps({'evidence_ref':bundle,'handoff':result['handoff']},ensure_ascii=False))


if __name__=='__main__':
    assert len(sys.argv)==2 and sys.argv[1] in ['start','finish']
    (start if sys.argv[1]=='start' else finish)()
