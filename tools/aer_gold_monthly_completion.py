"""Source73: four bounded transport-completion requests and full input replay."""
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import argparse
import json
import re
import shutil
import subprocess
import urllib.request
from urllib.parse import urlsplit

import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref, decode_html
from aer_gold_monthly_inspect import article

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-gold-monthly-completion-v1'
PREP = ROOT / 'artifacts/aer-gold-monthly-completion-preparation-v1'
OLD = ROOT / 'artifacts/aer-gold-monthly-source-v1'
READY = ROOT / 'artifacts/aer-ready-base-v3'
DISC = ROOT / 'artifacts/aer-gold-monthly-completion-discovery-v1'
TRIAL = 'AER-GOLD-MONTHLY-COMPLETION-73'
DIRECTION = 'gold-reserve-monthly-transport-completion'
BUNDLED = Path('C:/Users/zijunliu/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe')


def capture():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    live=ledger.status()
    recovering=PREP.exists()
    before=read_json(PREP/'lane-before.json') if recovering else live
    state=before['state']; old=deepcopy(ledger.mandate(state))
    assert before['sha256']==read_json(ROOT/'reports/aer-gold-monthly-source.json')['handoff']['ledger_sha256']
    assert state['lease'] is None and state['used']['trials']==72 and not OUT.exists()
    assert old['budget']['trials']==old['budget']['attempts']==72 and old['plan_allocation']=={'engineering':58,'research':14}
    queue=read_json(DISC/'discovery.json')['queue']; assert len(queue)==4
    contract=ref(ROOT/'docs/adaptive-etf-gold-monthly-completion.md'); prior=ref(OLD/'artifact_bundle.json')
    manifest=read_json(store.resolve(prior['sha256']))
    assert file_hash(ROOT/'tools/aer_gold_monthly_inspect.py')==manifest['files']['aer_gold_monthly_inspect.py']['sha256']
    discovery=ref(DISC/'artifact_bundle.json') if recovering else store.freeze_tree(DISC)
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['budget']['data_calls']+=4
    mandate['plan_allocation']={'engineering':59,'research':14};mandate['requirements_ref']=contract
    check=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: check[key]=old[key]
    assert check==old
    if not recovering:
        PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'queue.json',queue)
        shutil.copyfile(__file__,PREP/Path(__file__).name);shutil.copyfile(contract['path'],PREP/'contract.md')
        revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
            'reason':'Source72 provided60 verified months with two transport gaps. Add one engineering plan, one attempt and four calls for exact failed pages plus observed alternatives; all other ceilings, prior use and scientific gates remain.'})
        after=ledger.status();write_json(PREP/'lane-after-revision.json',after)
        for key in ['used','trials','exposures','confirmations','rounds']: assert after['state'][key]==state[key]
        assert after['state']['versions'][:-1]==state['versions']
        write_json(PREP/'preservation.json',{'revision':revision,'old_use_history_scientific_criteria_preserved':True,
            'budget_delta':{'trials':1,'attempts':1,'data_calls':4},'all_other_ceilings_unchanged':True})
        prep=store.freeze_tree(PREP)
    else:
        assert live==read_json(PREP/'lane-after-revision.json')
        assert ledger.mandate(live['state'])==mandate
        assert TRIAL not in live['state']['trials'] and live['state']['lease'] is None
        for key in ['used','trials','exposures','confirmations','rounds']: assert live['state'][key]==state[key]
        recovery=ROOT/'artifacts/aer-gold-monthly-registration-recovery-v1';assert not recovery.exists();recovery.mkdir()
        shutil.copyfile(__file__,recovery/Path(__file__).name)
        write_json(recovery/'registration-boundary.json',{'previous_preparation':ref(PREP/'artifact_bundle.json'),
            'observed_error':'direction exists; converge or introduce an explicit new direction',
            'failure_point':'Budget revision and preparation freeze succeeded; direction registration rejected before plan, lease or HTTP request.',
            'new_direction_id':DIRECTION,'original_direction_id':'gold-reserve-retained-monthly-publication',
            'budget_revision_repeated':False,'used_trials_exposures_confirmations_rounds_unchanged':True,'live_ledger_sha256':live['sha256']})
        prep=store.freeze_tree(recovery)
    memory='Source72 has60 verified monthly records; two main pages failed transport, one unit anomaly and one revised reprint remain rejected. Complete exactly these gaps, retain all errors and reuse source72 raw bytes; no gold stock change is called net purchases or a qualified strategy.'
    ledger.direction({'direction_id':DIRECTION,'mechanism':'黄金储备逐月保留报道的数值、单位及刊载时间核对',
        'difference':'Bounded completion of two failed transport routes and whole-Base conditional input verification; no new economic mechanism.',
        'scope':{'assets':['518880.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Either month still absent or inconsistent; full-prefix selection reads a future or missing publication.',
        'priority_reason':'60 actual primary records and concrete two-month transport errors justify four bounded requests.',
        'memory_query':'黄金储备','memory_application':memory,'history_refs':[prior,discovery,prep],
        'reopening':{'reason':'Complete the two exact transport failures with original routes and independently observed alternate articles.', 'evidence_refs':[prior,discovery,prep]}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Finish two concrete monthly source gaps, then test the complete real-Base input.',
        'next_action':'Capture four pages once; reuse60 records and check raw unit/time, initial reported equality and all1222 daily prefixes.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},'expected':'Two transport gaps may be filled by the original or explicitly observed alternate reports; complete conditional input still does not prove immutable first publication.',
        'falsifier':'Missing or conflicting input, future timestamp selection, or unavailable real daily source.',
        'resources':{'seconds':1800.,'data_calls':4,'storage_bytes':67108864},
        'diagnostic_question':'Are the full62 reported stocks and adjacent-month differences usable on each real Base formation date under retained-publication clocks?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),
        'data_refs':[contract,prior,discovery,prep,ref(READY/'artifact_bundle.json'),ref(ROOT/'artifacts/aer-day-night-data-v1/artifact_bundle.json'),
            ref(ROOT/'tools/aer_gold_monthly_inspect.py'),ref(ROOT/'tools/aer_gold_monthly_source.py'),ref(ROOT/'tools/aer_treasury_calendar_source.py')],
        'source_contract':{'queue':queue,'max_requests':4,'per_request_bytes':2097152,'total_bytes':8388608,'timeout_seconds':20,'retries':0,
            'preferred_source':'Original primary if qualified, else first qualified frozen alternate. All sources and inconsistencies retained.',
            'candidate_designed':False,'qualified_fields_if_passed':['gold_stock_10000_oz','adjacent_month_stock_change_10000_oz','conditional_available_at'],
            'initial_change':'May2021 primary explicitly says6264unchangedfrompreviousmonth; same-publication retrospective reference only.'}}
    ledger.plan(plan);token=ledger.claim(TRIAL,owner='primary-agent-gold-monthly-completion',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});write_json(OUT/'plan.json',plan)
    write_json(OUT/'base-identity.json',{'benchmark':mandate['benchmarks']['deployed'],'mandate_sha256':ledger.handoff(compact=True)['mandate_sha256']})
    for name in [Path(__file__).name,'aer_gold_monthly_inspect.py','aer_gold_monthly_source.py','aer_treasury_calendar_source.py']:
        shutil.copyfile(ROOT/'tools'/name,OUT/name)
    class Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            assert urlsplit(newurl).scheme in ['http','https'] and urlsplit(newurl).hostname=='www.cnfin.com'
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    opener=urllib.request.build_opener(Redirect());records=[];received=0
    for item in queue:
        row={**item,'request_performed':True,'captured_at':datetime.now(timezone.utc).isoformat()}
        try:
            with opener.open(urllib.request.Request(item['url'],headers={'User-Agent':'Mozilla/5.0'}),timeout=20) as response:
                raw=response.read(2097153);row.update(final_url=response.url,http_status=response.status,content_type=response.headers.get('Content-Type',''),
                    http_date=response.headers.get('Date'),http_last_modified=response.headers.get('Last-Modified'))
            received+=len(raw);path=OUT/'raw'/f'{len(records):03}.html';path.parent.mkdir(exist_ok=True);path.write_bytes(raw)
            row.update(file=path.relative_to(OUT).as_posix(),sha256=file_hash(path),bytes=len(raw));assert len(raw)<=2097152 and received<=8388608
            _,row['encoding']=decode_html(raw,row['content_type']);row['status']='received'
        except Exception as exc: row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        records.append(row);write_json(OUT/'capture-receipt.json',{'sources':records,'calls':len(records),'received_bytes':received})
        print(json.dumps({k:row.get(k) for k in ['expected_month','role','status','file','error_type']}),flush=True)


def copy_member(store,root,name,destination,mapping):
    manifest_sha=file_hash(root/'artifact_bundle.json');manifest=read_json(store.resolve(manifest_sha));obj=manifest['files'][name]
    path=store.resolve(obj['sha256']);assert path.read_bytes()==(root/name).read_bytes()
    target=destination/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
    mapping.append({'source_bundle_sha256':manifest_sha,'source_member':name,'sha256':obj['sha256'],'destination':target.relative_to(OUT).as_posix()})
    return target


def inspect():
    assert not (OUT/'article-inspection.json').exists() and not (OUT/'review.json').exists()
    store=CentralStore();mapping=[]
    for name in ['monthly-records.json','article-inspection.json','review.json','official-monthly-stocks.json','independent_dom_read.py','capture-receipt.json']:
        copy_member(store,OLD,name,OUT/'reused-source72',mapping)
    for name in ['result.json','legacy-return-library.parquet','permission-receipts.json','provider/04-trade_cal.parquet']:
        copy_member(store,READY,name,OUT/'reused-ready-base',mapping)
    for name in ['result.json','observed_components.parquet']:
        copy_member(store,ROOT/'artifacts/aer-day-night-data-v1',name,OUT/'reused-observed',mapping)
    old_rows=read_json(OUT/'reused-source72/article-inspection.json')
    for row in old_rows:
        if row['source']['role']=='monthly_primary' and row['status']=='conditional_record_verified':
            copy_member(store,OLD,row['source']['file'],OUT/'reused-source72',mapping)
    permission=read_json(OUT/'reused-ready-base/permission-receipts.json')
    assert all(p['status']=='verified' and p['points']<=8000 for p in permission)
    for p in permission:
        store.resolve(p['evidence_ref']['sha256'])
    official={r['month']:r for r in read_json(OUT/'reused-source72/official-monthly-stocks.json')}
    rows=[]
    for source in read_json(OUT/'capture-receipt.json')['sources']:
        row={'source':source,'status':'unavailable'}
        if source['status']=='received':
            path=OUT/source['file'];assert file_hash(path)==source['sha256']
            try:
                parsed=article(source,path.read_text(encoding=source['encoding']));values=[m for m in parsed['quantity_matches'] if m['month']==source['expected_month']]
                value=official[source['expected_month']]['quantity_10000_oz'];consistent=bool(values) and all(m['unit']=='万盎司' and Decimal(m['quantity'])==Decimal(value) for m in values)
                row.update(article=parsed,expected_month_matches=values,official_quantity_10000_oz=value,value_and_unit_consistent=consistent,
                    status='conditional_record_verified' if consistent and not parsed['clock_conflicts'] else 'blocked_qualification')
            except Exception as exc:row.update(status='inspection_error',error_type=type(exc).__name__,error=str(exc)[:500])
        rows.append(row)
    write_json(OUT/'article-inspection.json',rows)
    shutil.copyfile(OUT/'reused-source72/independent_dom_read.py',OUT/'independent_dom_read.py')
    write_json(OUT/'nas-reuse-mapping.json',mapping)
    complete_inspection()


def complete_inspection():
    """Resume local verification without repeating any capture or source parsing."""
    assert not (OUT/'monthly-records.json').exists() and not (OUT/'review.json').exists()
    rows=read_json(OUT/'article-inspection.json');store=CentralStore()
    if not (OUT/'nas-reuse-mapping.json').exists():
        mapping=[]
        for original,alias in [(OLD,'reused-source72'),(READY,'reused-ready-base'),(ROOT/'artifacts/aer-day-night-data-v1','reused-observed')]:
            manifest_sha=file_hash(original/'artifact_bundle.json');manifest=read_json(store.resolve(manifest_sha))
            for p in (OUT/alias).rglob('*'):
                if not p.is_file():continue
                name=p.relative_to(OUT/alias).as_posix();obj=manifest['files'][name]
                assert file_hash(p)==obj['sha256'] and store.resolve(obj['sha256']).read_bytes()==p.read_bytes()
                mapping.append({'source_bundle_sha256':manifest_sha,'source_member':name,'sha256':obj['sha256'],'destination':p.relative_to(OUT).as_posix()})
        write_json(OUT/'nas-reuse-mapping.json',mapping)
    verifier=(OUT/'reused-source72/independent_dom_read.py').read_text(encoding='utf-8')
    verifier=verifier.replace("    article = row['article']", "    if 'article' not in row:\n        checks.append({'file':source['file'],'sha256':source['sha256'],'source_field_spans':0,'publication_fields':0,'value_unit_consistency':None,'status':row['status'],'boundary':'Raw hash/HTML decode only; original empty-body parser rejection preserved.'})\n        continue\n    article = row['article']")
    (OUT/'independent_dom_read.py').write_text(verifier,encoding='utf-8')
    subprocess.run([str(BUNDLED),'-B',str(OUT/'independent_dom_read.py')],check=True)
    records=read_json(OUT/'reused-source72/monthly-records.json');choices=[]
    for record in records:
        record['original_source_file']=record['source_file']
        record['source_file']='reused-source72/'+record['source_file']
        record['origin_bundle_sha256']=file_hash(OLD/'artifact_bundle.json')
    for month in ['2025-01','2025-08']:
        available=[r for r in rows if r['source']['expected_month']==month and r['status']=='conditional_record_verified']
        if not available: continue
        selected=available[0]; assert len({r['expected_month_matches'][0]['quantity'] for r in available})==1
        records.append({'month':month,'quantity_10000_oz':selected['expected_month_matches'][0]['quantity'],
            'available_at':selected['article']['conditional_available_at'],'source_url':selected['source']['url'],'source_sha256':selected['source']['sha256'],
            'source_file':selected['source']['file'],'publisher_as_printed':selected['article']['publisher_as_printed'],
            'record_status':'conditional_retained_publication','first_vintage_certified':False})
        choices.append({'month':month,'selected_url':selected['source']['url'],'rule':'Original qualified primary before alternate; no earlier-clock optimization.',
            'all_verified_urls':[r['source']['url'] for r in available]})
    records.sort(key=lambda r:r['month']);write_json(OUT/'monthly-records.json',records);write_json(OUT/'source-choices.json',choices)
    mapping=read_json(OUT/'nas-reuse-mapping.json')
    shutil.copyfile(__file__,OUT/'aer_gold_monthly_completion-final-inspection.py')
    write_json(OUT/'inspection-code-boundary.json',{'frozen_capture_code':ref(OUT/'aer_gold_monthly_completion.py'),
        'final_inspection_and_replay_code':ref(__file__),'changes':'Retain the optional empty-body parser rejection; resume original primary selection without redoing requests, parsing, or budget revision. Independent verification now reports unparsed pages explicitly instead of crashing.',
        'source72_parser_unchanged':file_hash(ROOT/'tools/aer_gold_monthly_inspect.py')==file_hash(OUT/'aer_gold_monthly_inspect.py')})
    print(json.dumps({'new_pages':[{'month':r['source']['expected_month'],'role':r['source']['role'],'status':r['status']} for r in rows],
        'complete_months':len(records),'nas_members_copied':len(mapping)},ensure_ascii=False))


def replay():
    assert not (OUT/'review.json').exists()
    records=read_json(OUT/'monthly-records.json');periods=[str(p) for p in pd.period_range('2021-05','2026-06',freq='M')]
    if [r['month'] for r in records]!=periods: raise ValueError('Monthly coverage remains incomplete; do not grant daily readiness.')
    old_rows=read_json(OUT/'reused-source72/article-inspection.json');first=old_rows[0]
    assert first['source']['expected_month']=='2021-05' and first['status']=='conditional_record_verified'
    initial=first['article']['title'];assert '6264万盎司' in initial and '与上个月持平' in initial
    frame=pd.DataFrame(records);frame['quantity_10000_oz']=frame.quantity_10000_oz.astype(float)
    frame['available_at']=pd.to_datetime(frame.available_at,utc=True).dt.tz_convert('Asia/Shanghai').dt.tz_localize(None)
    assert frame.available_at.is_monotonic_increasing and not frame.available_at.duplicated().any()
    frame['previous_quantity_10000_oz']=frame.quantity_10000_oz.shift(1);frame.loc[0,'previous_quantity_10000_oz']=6264.
    frame['quantity_change_10000_oz']=frame.quantity_10000_oz-frame.previous_quantity_10000_oz
    frame['previous_available_at']=frame.available_at.shift(1);frame.loc[0,'previous_available_at']=frame.loc[0,'available_at']
    assert (frame.previous_available_at<=frame.available_at).all() and not frame.quantity_change_10000_oz.isna().any()
    frame['initial_prior_reference']=False;frame.loc[0,'initial_prior_reference']=True
    frame.to_parquet(OUT/'release_based_gold_quantities.parquet',index=False)
    returns=pd.read_parquet(OUT/'reused-ready-base/legacy-return-library.parquet')
    dates=pd.DatetimeIndex(pd.to_datetime(returns.trade_date));assert len(dates)==1222 and dates.is_unique and dates.is_monotonic_increasing
    assert str(dates[0].date())=='2021-07-01' and str(dates[-1].date())=='2026-07-16' and '518880.SH' in returns
    cal=pd.read_parquet(OUT/'reused-ready-base/provider/04-trade_cal.parquet')
    caldates=pd.DatetimeIndex(pd.to_datetime(cal.loc[cal.is_open.astype(int)==1,'cal_date'])).sort_values()
    assert dates.equals(caldates)
    observed=pd.read_parquet(OUT/'reused-observed/observed_components.parquet')
    assert pd.DatetimeIndex(pd.to_datetime(observed.trade_date)).equals(dates) and set(observed.columns)==set(returns.columns)
    assert len(returns.columns)-1==43
    assert read_json(OUT/'reused-ready-base/result.json')['candidate_design_allowed']
    assert read_json(OUT/'reused-observed/result.json')['candidate_design_allowed']
    daily=[]
    for date in dates:
        cutoff=date+pd.Timedelta(hours=23,minutes=59);known=frame.loc[frame.available_at<=cutoff]
        assert len(known)>0
        r=known.iloc[-1];assert r.previous_available_at<=cutoff
        daily.append({'trade_date':date,'cutoff':cutoff,'month':r.month,'available_at':r.available_at,
            'quantity_10000_oz':r.quantity_10000_oz,'quantity_change_10000_oz':r.quantity_change_10000_oz,
            'source_age_days':(cutoff-r.available_at).total_seconds()/86400,'source_sha256':r.source_sha256})
    chosen=pd.DataFrame(daily)
    other=pd.merge_asof(chosen[['trade_date','cutoff']],frame[['month','available_at','quantity_10000_oz','quantity_change_10000_oz','source_sha256']],
        left_on='cutoff',right_on='available_at',direction='backward',allow_exact_matches=True)
    for col in ['month','available_at','quantity_10000_oz','quantity_change_10000_oz','source_sha256']:
        assert chosen[col].equals(other[col]),col
    chosen.to_parquet(OUT/'daily-known-input.parquet',index=False)
    bounds=[]
    for _,r in frame.iterrows():
        at=r.available_at;before=frame.loc[frame.available_at<at];eligible=dates[dates+pd.Timedelta(hours=23,minutes=59)>=at]
        assert frame.loc[frame.available_at<=at-pd.Timedelta(nanoseconds=1)].equals(before)
        first_date=eligible[0] if len(eligible) else None
        bounds.append({'month':r.month,'available_at':at.isoformat(),'prior_month_before_timestamp':None if before.empty else before.iloc[-1].month,
            'first_base_formation_at_or_after':None if first_date is None else first_date.isoformat(),'selected_at_exact_timestamp':frame.loc[frame.available_at<=at].iloc[-1].month})
    write_json(OUT/'publication-boundaries.json',bounds)
    write_json(OUT/'initial-prior-reference.json',{'month':'2021-04','quantity_10000_oz':6264,
        'known_at':records[0]['available_at'],'reported_in_month':'2021-05','source_sha256':first['source']['sha256'],
        'rule':'May2021 gold stock6264 explicitly unchanged from prior month; retrospective equality only, not an independently captured April announcement.',
        'raw_title':initial,'independent_april_release_date_certified':False})
    review={'status':'inconclusive','source_execution_status':'source_verified','source_ready_for_development':True,'candidate_designed':False,'candidate_returns':None,
        'source_qualified_fields':['gold_stock_10000_oz','adjacent_month_stock_change_10000_oz','conditional_available_at'],
        'required_months':62,'verified_months':62,'base_daily_prefixes':1222,'daily_selection_crosscheck':'loop equals backward asof on all1222dates',
        'publication_boundaries':len(bounds),'source_age_range_days':[float(chosen.source_age_days.min()),float(chosen.source_age_days.max())],
        'observed_gold_cells':int(observed['518880.SH'].sum()),'gold_risk_warmup_and_initial_component_boundary_retained':True,
        'tushare_permission_ceiling':8000,'data_calls':4,'first_vintage_certified':False,'deployment_allowed':False,
        'new_page_inspection':'Three pages have full independent field checks; the fourth optional headline-only page has zero body text and remains rejected by the frozen parser. Both required original pages passed and were selected.',
        'observed':'Both formerly missing months have verified retained reports. All62 monthly quantities agree with official stocks; daily known-input selection matches an independent asof merge on all1222realBase sessions.',
        'explanation':'The specific current-stock and adjacent-month-change fields are complete for conditional historical development using own publication clocks. This does not establish official immutable first publication or net purchase flows.',
        'memory_application':'Preserve72transport failures, preliminary parser output, unit anomaly, changed Sina clocks and sources68-71. Retrospective April equality becomes known only with the May2021 report. All old economic evidence, exposure and scientific gates persist.',
        'failure_boundary':'Retained current news versions; not immutable first releases. Source72 unit and revised-reprint records remain rejected. Monthly quantity changes are not net purchases; all history already exposed. Opening depth, future confirmation and deployment remain unqualified.',
        'next_action':'Read exact central gold-quantity economic history before selecting a single new mechanism; any study needs a separately frozen formula, controls and same-ledger budget. No A205 design yet.',
        'reopen_condition':'Only materially new source-version evidence can change first-vintage status; new formula fields require their own complete data readiness first.'}
    write_json(OUT/'review.json',review);print(json.dumps(review,ensure_ascii=False))


def finish():
    store=CentralStore();ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);review=read_json(OUT/'review.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    execution=read_json(OUT/'execution.json');receipt=read_json(OUT/'capture-receipt.json');bundle=store.freeze_tree(OUT)
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage={
        'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
        'data_calls':receipt['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    result={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    write_json(ROOT/'reports/aer-gold-monthly-completion.json',result);print(json.dumps({'evidence_ref':bundle,'handoff':result['handoff']},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['capture','inspect','complete-inspection','replay','finish']);args=parser.parse_args()
    {'capture':capture,'inspect':inspect,'complete-inspection':complete_inspection,'replay':replay,'finish':finish}[args.action]()
