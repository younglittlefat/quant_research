"""Independent acceptance of Source164 and preservation of Source163 failures."""
from copy import deepcopy
from decimal import Decimal
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
import ast, json, re, subprocess, sys
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_household_input_recovery import ROOT, OUT as SOURCE, PREP, TRIAL, DIRECTION, OLD_DIRECTION, PARENT, CODE, FIELDS, PERIODS, CAP, SECONDS, EXTRA_STORAGE, ref, SOURCE163, PREP163

OUT=ROOT/'artifacts/aer-household-input-review-v2';POST=ROOT/'artifacts/aer-household-input-post-v1'
FAILED_REVIEW={'path':str(ROOT/'artifacts/aer-household-input-review-v1/artifact_bundle.json'),'sha256':'c7e4a0774b51432b4470a8dc669e5a1a221738d9f28199ee307cdafa039a889b'}
REPORT='reports/aer-household-input-review.json';KEY='adaptive_etf_rotation/household-actual-input-source-164'
PROJECT=['tools/aer_household_input_source.py','tools/aer_household_input_prepare.py','tools/aer_household_input_settle.py','tools/aer_household_input_recovery.py','tools/aer_household_input_review.py',
    'docs/adaptive-etf-household-input-source.md','docs/adaptive-etf-household-input-recovery.md','reports/aer-household-input-source.json','reports/aer-household-input-recovery-source.json',
    'reports/aer-household-input-review.md','docs/agent-handoff.md','docs/development-plan.md']
NEXT=('Source164 completed actual44carrier/1222date Base through2026July16 and22householdreports/104rawfields underconditional retained-page assumptions. '
    'Source163 restoredall754inputs andreceived2026H1oneGET,thenfailedon2025Q2 visiblelabel parser andemptyfailuremessage settlement rejection. Itsfrozenbytes,oneattempt/GET,full900secondreservation and233221159bytes remaincharged. Source164 fixesonlythelabelledclock anduses0GET. '
    'Firstindependentaudit incorrectlytreatedrestoredhistoricalmarket150/run/accounts asnewaccounts;failedcode/receiptpreserved,correctedcheckrequiresallaccountfiles tobecopiedNASinputs andforbidsnewrun/accounts. No actualsource/prepare rerun. '
    'PreviousSource160-162 June30market-tail claim waswrong: NAS originaltargets andSource158plan proveJuly16, requiring2026H1publishedJuly15; preserveoldreports andexplicitcorrection. '
    'All565marketmembers/193932447bytes,53768targets/masks and9permissions<=8000 verified;22reports2288rawvalues,132rounding equations,127088daily pageviewvalues; captured-version0historicaldays. '
    'Latestreportonly,publicationage<=120days,Shanghai23:59cutoff. Q1/Q2/Q3YTD excludes self-consumption;annual includes it. No singlequarter,lag,difference,retail/ETFprofit substitution orhistoricfirstvintage claim. '
    'Next freshcentralstorage searchandexactoldmechanism review beforeA215economicdesign;fullactualinputs first foranynewdependency. Sparsequarterlyinnovations are not1222independent observations. '
    'PreserveA200/A213/A214,H60/H65andall oldfailures,164plan/163attempt charges,140engineering/24researchallocation,allhistoryexposure,max2future confirmations each>=252unoccurred tradingdays. No candidate,account,return,power,production change orqualifiedreplacement.')


def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()
def clean(markup):return re.sub(r'\s+','',unescape(re.sub(r'<[^>]*>','',markup)))


def tables_from_raw(text):
    tables=[]
    for body in re.findall(r'<table\b[^>]*>(.*?)</table\s*>',text,re.I|re.S):
        rows=[]
        for row in re.findall(r'<tr\b[^>]*>(.*?)</tr\s*>',body,re.I|re.S):
            cells=[clean(c) for c in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]\s*>',row,re.I|re.S)]
            if cells:rows.append(cells)
        if rows:tables.append(rows)
    return tables


def publication_from_raw(text):
    dates=[]
    for tag in re.findall(r'<meta\b[^>]*>',text,re.I):
        attrs={k.lower():unescape(v) for k,q,v in re.findall(r'([\w-]+)\s*=\s*(["\'])(.*?)\2',tag,re.S)}
        if attrs.get('name','').lower()=='pubdate':dates.append(attrs['content'])
    for _,body in re.findall(r'<(h[1-6])\b[^>]*>(.*?)</\1\s*>',text,re.I|re.S):
        dates.extend(re.findall(r'20\d{2}[/\-]\d{2}[/\-]\d{2}\s+\d{2}:\d{2}(?::\d{2})?',unescape(re.sub(r'<[^>]*>','',body))))
    dates.extend(re.findall(r'发布时间\s*[：:]\s*(20\d{2}[/\-]\d{2}[/\-]\d{2}\s+\d{2}:\d{2}(?::\d{2})?)',unescape(re.sub(r'<[^>]*>','',text))))
    clocks={pd.Timestamp(d).tz_localize('Asia/Shanghai').tz_convert('UTC') for d in dates};assert len(clocks)==1
    return clocks.pop()


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();h=l.handoff(compact=True)
    report=read_json(ROOT/'reports/aer-household-input-recovery-source.json');pf=read_json(PREP/'preflight.json');old=read_json(PREP/'lane-before.json')['state'];state=before['state']
    assert before['sha256']==report['handoff']['ledger_sha256'] and git('rev-parse','HEAD')==PARENT and not OUT.exists()
    assert h['mode']=='broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round']==215
    trial=state['trials'][TRIAL];assert trial['status']=='completed' and len(trial['attempts'])==1 and trial['attempts'][0]['status']=='completed'
    assert trial['outcome']['finding']==report['result'] and trial['outcome']['evidence_refs']==[report['evidence_ref'],report['usage_ref']]
    for k,v in old['trials'].items():assert state['trials'][k]==v
    directions=deepcopy(old['directions'])
    for d in directions.values():
        if d['status'] in ['active','proposed','converged_positive']:d['status']='prior_mandate'
    assert {k:v for k,v in state['directions'].items() if k!=DIRECTION}==directions
    assert state['directions'][DIRECTION]['status']=='converged_inconclusive' and state['directions'][DIRECTION]['mechanism']==old['directions'][OLD_DIRECTION]['mechanism']
    assert len(state['trials'])==len(old['trials'])+1 and state['rounds']==old['rounds'] and state['confirmations']==old['confirmations']
    assert state['exposures']==old['exposures']+[{**trial['window'],'reason':'planned diagnostic','trial_id':TRIAL}]
    expected=deepcopy(l.mandate(old));expected['budget']['trials']+=1;expected['budget']['attempts']+=1;expected['budget']['storage_bytes']+=EXTRA_STORAGE;expected['budget']['seconds']+=SECONDS
    expected['plan_allocation']['engineering']+=1;expected['requirements_ref']=read_json(PREP/'mandate.json')['requirements_ref']
    assert l.mandate(state)==expected and state['versions'][:-1]==old['versions'] and expected['plan_allocation']=={'engineering':140,'research':24}
    usage=report['usage'];assert usage==trial['attempts'][0]['settled_usage'] and usage['data_calls']==0 and 0<usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    delta={k:state['used'][k]-old['used'][k] for k in old['used']};assert delta['trials']==delta['attempts']==1
    for k in ['seconds','data_calls','storage_bytes']:assert abs(delta[k]-usage[k])<1e-6
    OUT.mkdir();references=[];objects={}
    def check(path,obj):
        assert file_hash(path)==obj['sha256']
        if 'byte_size' in obj:assert path.stat().st_size==obj['byte_size']
        if obj['sha256'] not in objects:
            nas=s.resolve(obj['sha256']);assert nas.read_bytes()==path.read_bytes();objects[obj['sha256']]=path.stat().st_size
        references.append(obj)
    failed_report=read_json(ROOT/'reports/aer-household-input-source.json')
    bundles=[(SOURCE,report['evidence_ref']),(PREP,report['preparation_ref']),(SOURCE163,report['source163_ref']),(PREP163,failed_report['preparation_ref']),
        (ROOT/'artifacts/aer-household-input-settlement-v1',report['settlement163_ref']),(ROOT/'artifacts/aer-household-input-recovery-usage-v1',report['usage_ref']),
        (ROOT/'artifacts/aer-household-input-review-v1',FAILED_REVIEW)]
    for folder,obj in bundles:
        members=read_json(s.resolve(obj['sha256']))['files']
        for name,item in members.items():check(folder/name,item)
    failed_trial=state['trials']['AER-HOUSEHOLD-INPUT-SOURCE-163'];assert failed_trial==old['trials']['AER-HOUSEHOLD-INPUT-SOURCE-163'] and failed_trial['status']=='completed'
    assert failed_trial['outcome']['finding']==failed_report['result'] and not failed_report['result']['source_ready_for_development'] and not failed_report['result']['execution_completed']
    assert failed_report['usage']=={'seconds':900.0,'data_calls':1,'storage_bytes':233221159} and failed_trial['attempts'][0]['settled_usage']==failed_report['usage']
    assert 'own_clock' in read_json(SOURCE163/'execution-failure.json')['traceback'] and not (SOURCE163/'market-validation.json').exists()
    settlement=ROOT/'artifacts/aer-household-input-settlement-v1';assert read_json(settlement/'settlement-rejection.json')['exit_code']==1
    source163_members=read_json(s.resolve(report['source163_ref']['sha256']))['files']
    for copy in read_json(SOURCE/'source163-copy-proofs.json')['members']:
        assert copy['ref']==source163_members[copy['member']];check(SOURCE/copy['member'],copy['ref'])
    manifests={k:read_json(s.resolve(v['sha256']))['files'] for k,v in pf['sources'].items()}
    proofs=read_json(SOURCE/'input-proofs.json')['references'];assert len(proofs)==754
    for p in proofs:
        key='market158' if p['source']=='market150' else p['source'];assert manifests[key][p['member']]==p['ref'];check(SOURCE/p['destination'],p['ref'])
    assert sum(p['source']=='market150' for p in proofs)==565 and sum(p['ref']['byte_size'] for p in proofs if p['source']=='market150')==193932447
    for name in CODE:assert file_hash(ROOT/name)==pf['code_refs'][name]['sha256']
    for name,digest in pf['tracked_source_hashes'].items():assert file_hash(ROOT/name)==digest
    assert usage['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())
    market=read_json(SOURCE/'market-validation.json');config=market['actual_relocated_config']
    def reverse(v):
        if isinstance(v,dict):return {k:reverse(x) for k,x in v.items()}
        if isinstance(v,list):return [reverse(x) for x in v]
        if isinstance(v,str):
            matches=[r['old'] for r in market['replacements'] if v==r['new']];return matches[0] if matches else v
        return v
    assert reverse(config)==pf['market']['actual_relocated_config'] and market['source_preflight']['execution_inputs_ready']
    assert market['snapshot_identity']==pf['market']['snapshot_identity'] and market['base_target_cells_equal']==market['component_mask_cells_equal']==53768
    invocation=read_json(SOURCE/'market-invocation.json');assert invocation['actual_prepare_not_cached'] and invocation['function']=='market' and invocation['helper_ref']==pf['code_refs']['tools/aer_safe_input_prepare.py']
    assert invocation['overrides']=={'ROOT':str(ROOT),'OUT':str(SOURCE),'PREP':str(PREP)}
    targets=pd.read_parquet(SOURCE/'prepared-base-targets.parquet').set_index('formation_date');dates=pd.to_datetime(targets.index)
    original=next(p for p in proofs if p['ref']['sha256']=='ac4e613633bf67a9c7c28e893916573c85811e700152d2ba34d5d5401cf65225')
    pd.testing.assert_frame_equal(targets.sort_index(axis=1),pd.read_parquet(SOURCE/original['destination']).set_index('formation_date').sort_index(axis=1),check_exact=True,check_names=False)
    assert len(dates)==1222 and len(targets.columns)==44 and dates.min()==pd.Timestamp('2021-07-01') and dates.max()==pd.Timestamp('2026-07-16')
    correction=pf['window_correction'];assert correction['actual_window']==correction['actual_source158_plan']==pf['actual_window']=={'start':'2021-07-01','end':'2026-07-16'}
    assert correction['extra_required_period']=='2026Q2' and pf['tail_url'] in (PREP163/'observed-tail-route.txt').read_text('utf-8')
    assert len(config['permission_receipts'])==9
    for receipt in config['permission_receipts']:
        assert receipt['status']=='verified' and receipt['points']<=8000;check(Path(receipt['evidence_ref']['path']),receipt['evidence_ref'])
    assert all(q['finite_cells']==53768 for q in market['raw_quote_checks'])
    assert not (SOURCE/'run/accounts').exists()
    copied={p['destination']:p['ref'] for p in proofs}
    account_files=[p for p in SOURCE.rglob('*') if p.is_file() and 'accounts' in p.relative_to(SOURCE).parts]
    assert account_files
    for p in account_files:
        relative=p.relative_to(SOURCE).as_posix();assert relative.startswith('inputs/market150/run/accounts/') and relative in copied and file_hash(p)==copied[relative]['sha256']
    capture=read_json(SOURCE/'tail-capture.json');assert capture['complete'] and capture['calls']==0 and capture['reused_source163_capture']==read_json(SOURCE163/'tail-capture.json')
    tail=capture['reused_source163_capture']['sources'][0];assert tail['url']==pf['tail_url'] and tail['http_status']==200 and tail['redirects']==0 and tail['status']=='received'
    records=pd.read_parquet(SOURCE/'original-report-input.parquet');assert records.period.tolist()==PERIODS and records[FIELDS].shape==(22,104)
    validations=read_json(SOURCE/'source-validation.json')['reports'];stats=read_json(SOURCE/'original-statistics.json')['rows'];eq=read_json(SOURCE/'component-equations.json')['rows']
    raw_field_checks=0;dom_cells=0;comparison=[];header_values=0
    for record,validation in zip(records.to_dict('records'),validations):
        period=record['period'];assert period==validation['period'];raw_versions=[];primary_rows=None;table_counts=[]
        for kind in ['primary','clock']:
            folder=SOURCE/validation[kind+'_path'];receipt=read_json(folder/'receipt.json');inspection=read_json(folder/'inspection.json')
            raw=(folder/'response.body').read_bytes();decoded=raw.decode(inspection['encoding']);assert decoded==(folder/'decoded.html').read_bytes().decode('utf-8')
            assert file_hash(folder/'response.body')==record[kind+'_sha256']==receipt['body_ref']['sha256']==validation[kind+'_ref']['sha256']
            assert file_hash(folder/'headers.txt')==receipt['headers_ref']['sha256'] and receipt['http_status']==200 and receipt['returncode']==0
            curl=read_json(folder/'curl-stdout.json');assert curl['ssl_verify_result']==0 and curl['http_code']==200 and curl['num_redirects']==0
            tables=tables_from_raw(decoded);assert tables==inspection['regex_tables']==[[[c['text'] for c in r] for r in t] for t in inspection['tables']]
            distinct=[]
            for t in tables:
                if t not in distinct:distinct.append(t)
            numeric=[r for t in distinct for r in t if len(r)==3 and re.fullmatch(r'[+-]?\d+(?:\.\d+)?',r[1])];assert len(numeric)==49
            if primary_rows is None:primary_rows=numeric;dom_cells+=sum(len(r) for t in tables for r in t)
            else:assert numeric==primary_rows
            assert '季度收支数据中未包括居民自产自用部分的收入和消费，年度收支数据包括。' in clean(decoded)
            if kind=='clock':assert publication_from_raw(decoded)==record['release_at']==record['available_at']
            captured=pd.Timestamp(receipt['finished_at']).tz_convert('UTC');assert pd.Timestamp(receipt['started_at'])<=captured
            modified=[];texts=[]
            for line in (folder/'headers.txt').read_bytes().decode('utf-8').splitlines():
                if ':' in line:
                    name,value=line.split(':',1)
                    if name.lower()=='last-modified':
                        texts.append(value.strip());timestamp=pd.Timestamp(parsedate_to_datetime(value.strip()));assert timestamp.tzinfo is not None;modified.append(timestamp.tz_convert('UTC'))
            preserved=validation[kind+'_byte_clocks'];assert preserved['captured_at']==captured.isoformat() and preserved['http_last_modified']==texts and preserved['parsed_http_last_modified']==[v.isoformat() for v in modified]
            raw_versions.extend([captured,*modified]);header_values+=len(modified);table_counts.append(len(tables))
        assert record['version_available_at']==max([record['release_at'],*raw_versions]) and record['version_available_at']==pd.Timestamp(validation['version_available_at'])
        period_stats=[r for r in stats if r['period']==period];assert len(period_stats)==49
        for i,(cells,stat,registry) in enumerate(zip(primary_rows,period_stats,pf['field_registry']),1):
            label,yuan,growth=cells;rates=re.findall(r'[+-]?\d+(?:\.\d+)?',growth)
            assert cells==[stat['label'],stat['yuan'],stat['growth_text']] and rates==stat['numeric_rates'] and stat['numeric_row']==i
            assert re.sub(r'^[（(][一二三四五六七八九十]+[）)]','',label)==registry['normalized_label']
            assert record[f'row_{i:02}_yuan']==float(Decimal(yuan)) and record[f'row_{i:02}_nominal_yoy']==float(Decimal(rates[0]));raw_field_checks+=2
            if registry['real_rate_present']:assert len(rates)==2 and record[f'row_{i:02}_real_yoy']==float(Decimal(rates[1]));raw_field_checks+=1
            else:assert len(rates)==1
        for label,total,components in [('全国:可支配收入',1,range(4,8)),('全国:消费支出',11,range(14,22)),('城镇:可支配收入',22,range(23,27)),('城镇:消费支出',27,range(28,36)),('农村:可支配收入',36,range(37,41)),('农村:消费支出',41,range(42,50))]:
            equation=next(e for e in eq if e['period']==period and e['population_measure']==label)
            component_sum=sum(Decimal(primary_rows[i-1][1]) for i in components);reported=Decimal(primary_rows[total-1][1]);bound=Decimal(len(components)+1)/2
            assert Decimal(equation['sum_components_yuan'])==component_sum and Decimal(equation['reported_yuan'])==reported
            assert Decimal(equation['residual_yuan'])==component_sum-reported and abs(component_sum-reported)<=bound==Decimal(equation['rounding_bound_yuan'])
        assert record['period_basis']==('annual_with_self_consumption' if period.endswith('Q4') else 'YTD_without_self_consumption')
        comparison.append({'period':period,'raw_fields_equal':104,'table_occurrences_primary_and_clock':table_counts,'page_clock':record['release_at'].isoformat(),'version_clock':record['version_available_at'].isoformat()})
    assert raw_field_checks==2288 and len(eq)==132
    daily_proofs={};daily_report=read_json(SOURCE/'daily-input-review.json')
    for name,clock in [('page-publication','available_at'),('captured-version','version_available_at')]:
        daily=pd.read_parquet(SOURCE/f'daily-{name}-input.parquet');assert pd.to_datetime(daily.formation_date).tolist()==dates.tolist()
        verified=0;used=[]
        for row in daily.to_dict('records'):
            cutoff=pd.Timestamp(row['formation_date']+'T23:59:00+08:00').tz_convert('UTC');assert cutoff==row['cutoff']
            visible=records.loc[records[clock].le(cutoff)]
            if visible.empty:
                assert not row['usable'] and row['period'] is None and row['unavailable_reason']=='no_visible_report' and all(pd.isna(row[f]) for f in FIELDS)
            else:
                r=visible.sort_values('period').iloc[-1];age=(cutoff.tz_convert('Asia/Shanghai').date()-r.release_at.tz_convert('Asia/Shanghai').date()).days
                assert row['period']==r.period and row['period_basis']==r.period_basis and row['selected_available_at']==r[clock] and row['publication_age_days']==age
                assert row['primary_sha256']==r.primary_sha256 and row['clock_sha256']==r.clock_sha256 and row['usable']==(0<=age<=120)
                if row['usable']:
                    assert all(row[f]==float(r[f]) for f in FIELDS);verified+=104;used.append(r.period)
                else:assert row['unavailable_reason']=='stale_publication' and all(pd.isna(row[f]) for f in FIELDS)
        boundaries=read_json(SOURCE/f'{name}-boundary-checks.json')['checks'];assert len(boundaries)==44
        for b in boundaries:
            cutoff=pd.Timestamp(b['cutoff']);v=records.index[records[clock].le(cutoff)];expected=None if v.empty else int(v.max())
            assert b['selected_index']==b['independent_index']==expected
        if name=='page-publication':
            assert verified==127088 and daily.usable.all() and daily.tail(2).period.tolist()==['2026Q2','2026Q2']
            assert daily.tail(2).formation_date.tolist()==['2026-07-15','2026-07-16']
        else:assert verified==0 and not daily.usable.any()
        result=daily_report['page_publication' if name=='page-publication' else 'captured_version'];assert result['daily_values_equal']==verified and result['independent_selector_rows_equal']==1222
        daily_proofs[name]={'independent_rows_equal':1222,'values_equal':verified,'boundary_checks':44,'usable_days':int(daily.usable.sum()),
            'distinct_selected_reports':len(set(used)),'exposed_development_days':result['exposed_development_days'],'exposed_development_distinct_reports':result['exposed_development_distinct_reports'],
            'maximum_publication_age_days':result['maximum_publication_age_days']}
    q=read_json(SOURCE/'input-qualification.json');assert q['source_ready_for_development'] and not q['strict_historical_PIT_qualified'] and not q['first_vintage_certified'] and not q['deployment_allowed'] and q['new_accounts']==0
    proof={'source_ref':report['evidence_ref'],'preparation_ref':report['preparation_ref'],'NAS_references_verified':len(references),'unique_NAS_objects':len(objects),'NAS_unique_bytes':sum(objects.values()),
        'restored_members':754,'market_members':565,'market_bytes':193932447,'base_target_cells_equal':53768,'component_mask_cells_equal_at_actual_prepare':53768,
        'actual_market_window':pf['actual_window'],'actual_dates':1222,'carriers':44,'verified_permission_receipts':9,'GETs':0,'reused_source163_tail_bytes':tail['bytes'],
        'report_periods':22,'original_fields_equal':2288,'numeric_rows':1078,'primary_DOM_cells':dom_cells,'component_equations':132,
        'nonzero_component_residuals':sum(Decimal(e['residual_yuan'])!=0 for e in eq),'maximum_absolute_residual_yuan':str(max(abs(Decimal(e['residual_yuan'])) for e in eq)),
        'Last_Modified_values_in_primary_and_clock_checks':header_values,'daily_views':daily_proofs,'actual_window_correction':correction,
        'qualification_kind':q['qualification_kind'],'first_vintage_certified':False,'strict_historical_PIT_qualified':False,'candidate_designed':False,'new_accounts':0,'candidate_full_return':None,
        'source163_ref':report['source163_ref'],'settlement163_ref':report['settlement163_ref'],'source163_preserved_usage':failed_report['usage'],
        'source163_parser_and_settlement_failures_preserved':True,'failed_review_ref':FAILED_REVIEW,'restored_historical_account_files':len(account_files),'new_account_files':0,
        'budget_delta':delta,'old_trials_and_failures_preserved':len(old['trials']),
        'old_exposures_preserved':len(old['exposures']),'economic_rounds_and_confirmations_unchanged':True,'next_action':NEXT}
    write_json(OUT/'original-and-clock-checks.json',{'reports':comparison});write_json(OUT/'NAS-objects.json',{'references':references,'objects':objects})
    write_json(OUT/'readback.json',proof);write_json(OUT/'lane-before-audit.json',before);assert l.status()==before
    print(json.dumps({k:v for k,v in proof.items() if k not in ['next_action','actual_window_correction']},ensure_ascii=False),flush=True)


def publish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=read_json(OUT/'lane-before-audit.json');assert l.status()==before;proof=read_json(OUT/'readback.json')
    for name in PROJECT:
        data=(ROOT/name).read_bytes();text=data.decode('utf-8-sig');assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'):ast.parse(text)
        p=OUT/'project'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);bundle=s.freeze_tree(OUT)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (OUT/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    body={'category':'administrative_source_review','source_ref':proof['source_ref'],'review_ref':bundle,'readback':proof,'next_action':NEXT}
    revision=s.seed('history_review',KEY,body);assert s.get('history_review',KEY)==(body,revision)
    explanation='Source1640GETrecovery completedactualfullBaseJuly16;2026H1requiredandretained.22reports/2288rawvalues and1222days/127088pageviewvalues verified;capturedversion0. Source163parser/settlementfailuresandfull900secondchargepreserved.Conditionalinputcomplete,firstvintageandreplacementunqualified;noA215design.'
    reflection=deepcopy(before['state']['trials'][TRIAL]['reflection']);reflection.update(trial_id=TRIAL,pending=False,observed=explanation,explanation=explanation,next_action=NEXT,
        learning_refs=[bundle,proof['source_ref']],independent_source_readback=ref(OUT/'readback.json'))
    l.reflect(reflection);reflected=l.status();a=deepcopy(before['state']);b=deepcopy(reflected['state'])
    assert b['trials'][TRIAL]['reflections'][:-1]==a['trials'][TRIAL].get('reflections',[]) and b['trials'][TRIAL]['reflections'][-1]==reflection
    for x in [a,b]:
        x['trials'][TRIAL].pop('reflection',None);x['trials'][TRIAL].pop('reflections',None);x.pop('next_action',None);x.pop('next_reason',None)
    assert a==b
    l.decide({'mode':'broad_search','reason':explanation,'next_action':NEXT,'history_review':{'kind':'history_review','key':KEY,'revision':revision},'evidence_refs':[bundle,proof['source_ref']]})
    after=l.status();a=deepcopy(reflected['state']);b=deepcopy(after['state'])
    for x in [a,b]:
        for k in ['mode','next_action','next_reason','resume_condition','notifications']:x.pop(k,None)
    assert a==b
    report={'source_ref':proof['source_ref'],'review_ref':bundle,'central_body':body,'history_review_key':KEY,'history_review_revision':revision,'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)}
    write_json(ROOT/REPORT,report);obj=s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'review_ref':bundle,'ledger_sha256':after['sha256']}),flush=True)


def post():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);report=read_json(ROOT/REPORT)
    assert l.status()['sha256']==report['ledger_sha256'] and s.get('history_review',KEY)==(report['central_body'],report['history_review_revision'])
    assert not git('status','--porcelain') and git('rev-parse','HEAD^')==PARENT and set(git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines())==set(PROJECT+[REPORT])
    members=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==members['project/'+name]['sha256']
    h=l.handoff(compact=True);assert h['mode']=='broad_search' and h['next_round']==215 and h['lease'] is None and not h['pending_trials']
    assert not POST.exists();POST.mkdir();obj=s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    proof={'git_head':git('rev-parse','HEAD'),'parent':PARENT,'ledger_sha256':report['ledger_sha256'],'git_clean':True,'project_hashes_match':True,'report_ref':obj,'handoff':h}
    write_json(POST/'validation.json',proof);bundle=s.freeze_tree(POST)
    print(json.dumps({'post_ref':bundle,'git_head':proof['git_head'],'ledger_sha256':report['ledger_sha256']}),flush=True)


if __name__=='__main__':{'audit':audit,'publish':publish,'post':post}[sys.argv[1]]()
