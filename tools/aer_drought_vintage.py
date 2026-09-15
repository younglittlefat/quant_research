"""Source87: retain each USDM report vintage before any economic design."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import argparse
import json
import re
import shutil
import time

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-drought-vintage-v1'
PREP=ROOT/'artifacts/aer-drought-vintage-preparation-v1'
DISCOVERY=ROOT/'artifacts/aer-drought-vintage-discovery-v1'
TRIAL='AER-DROUGHT-VINTAGE-87'
DIRECTION='usdm-separate-original-vintages'
FIELDS=['None','D0','D1','D2','D3','D4']
KNOWN={('20220913_total_cat.pdf','D0'):('17.70','17.73'),
       ('20220913_total_cat.pdf','D1'):('13.49','13.46'),
       ('20220913_total_trd.pdf','D1'):('37.94','37.91')}

def literal_rows(text):
    """Line-based reader, separate from source86's flattened regex reader."""
    lines=text.splitlines(); values={}; preceding=None
    for i,line in enumerate(lines):
        label=None
        if re.match(r'^\s*Current\s+',line): label='current'
        elif re.match(r'^\s*Last Week\s+',line): label='last_week'
        if label:
            tokens=line.strip().split()[1 if label=='current' else 2:]
            assert label not in values and len(tokens)==6 and all(re.fullmatch(r'\d+\.\d{2}',t) for t in tokens)
            values[label]=dict(zip(FIELDS,tokens))
            if label=='last_week':
                next_line=next(s.strip() for s in lines[i+1:] if s.strip())
                assert re.fullmatch(r'\d{2}-\d{2}-\d{4}',next_line)
                preceding=datetime.strptime(next_line,'%m-%d-%Y').date().isoformat()
    assert set(values)=={'current','last_week'} and preceding
    return values,preceding

def inspect():
    source=OUT/'source86'; records=read_json(source/'pdf-original-field-records.json')
    assert len(records)==1156 and len({r['pdf'] for r in records})==1156
    api={}
    for entry in read_json(source/'reuse/api-original-rows.json'):
        r=entry['original']; key=(r['MapDate'],r['AreaOfInterest'],r['StatisticFormatID'])
        if key in api: assert api[key]==r
        api[key]=r
    parsed=[]; failures=[]; current_diffs=[]; last_api_diffs=[]; adjacent_diffs=[]; rounding_failures=[]
    for record in records:
        name=record['pdf']; r={'pdf':name,'source_sha256':record['source_sha256'],
            'text_file':record['text_file'],'text_sha256':record['text_sha256'],'area':record['area'],
            'statistic_format':record['statistic_format'],'source':record['source'],'metadata':record['metadata']}
        try:
            assert file_hash(source/record['source']['file'])==record['source_sha256']
            assert file_hash(source/record['text_file'])==record['text_sha256']
            text=(source/record['text_file']).read_text(encoding='utf-8'); lines=text.splitlines()
            first=next(line for line in lines if line.strip())
            date_match=re.search(r'([A-Za-z]+ \d{1,2}, \d{4})\s*$',first)
            assert date_match,'Literal map date missing from first nonempty line'
            mapdate=datetime.strptime(date_match[1],'%B %d, %Y').date()
            assert mapdate.strftime('%Y%m%d')==name[:8] and mapdate.isoformat()==record['map_date']
            release=re.findall(r'\(Released (\w+), ([A-Za-z]+)\.? (\d+), (\d+)\)',text)
            assert len(release)==1
            weekday,month,day,year=release[0]
            released=datetime.strptime(f'{month[:3]} {day} {year}','%b %d %Y').date()
            assert released.isoformat()==record['release_date_literal'] and released.strftime('%A')==weekday
            assert 0 <= (released-mapdate).days <= 9
            compact=re.sub(r'\s+','',text).replace('–','-').replace('−','-')
            assert ('ContiguousU.S.(CONUS)' if r['area']=='CONUS' else 'U.S.StatesandPuertoRico') in compact
            assert ('NoneD0-D4D1-D4D2-D4D3-D4D4' if r['statistic_format']=='1' else 'NoneD0D1D2D3D4') in compact
            vals,previous=literal_rows(text)
            assert previous==(mapdate-timedelta(days=7)).isoformat()
            assert vals['current']==record['current_original_values']
            for rowvals in vals.values(): assert all(0<=Decimal(v)<=100 for v in rowvals.values())
            r.update(map_date=mapdate.isoformat(),release_date=released.isoformat(),release_weekday=weekday,
                last_week_date=previous,**vals,parse_status='parsed')
            for label,date,diffs in [('current',mapdate,current_diffs),('last_week',mapdate-timedelta(days=7),last_api_diffs)]:
                a=api[(date.strftime('%Y%m%d'),r['area'],r['statistic_format'])]
                for field in FIELDS:
                    if vals[label][field]!=a[field]: diffs.append({'pdf':name,'row':label,'observation_date':date.isoformat(),
                        'field':field,'pdf_value':vals[label][field],'api_value':a[field],'source_sha256':r['source_sha256']})
        except Exception as exc:
            r.update(parse_status='failed',error_type=type(exc).__name__,error=str(exc)[:500]); failures.append(r.copy())
        parsed.append(r)
    bykey={(r['map_date'],r['area'],r['statistic_format']):r for r in parsed if r['parse_status']=='parsed'}
    comparisons=0; rounding_checks=0
    for r in parsed:
        if r['parse_status']!='parsed': continue
        previous=bykey.get((r['last_week_date'],r['area'],r['statistic_format']))
        if previous:
            for f in FIELDS:
                comparisons+=1
                if previous['current'][f]!=r['last_week'][f]:
                    adjacent_diffs.append({'earlier_pdf':previous['pdf'],'later_pdf':r['pdf'],'field':f,
                        'earlier_current':previous['current'][f],'later_last_week':r['last_week'][f]})
        if r['statistic_format']!='1': continue
        cat=bykey.get((r['map_date'],r['area'],'2'))
        if cat is None: continue
        for label in ['current','last_week']:
            cum={k:Decimal(v) for k,v in r[label].items()}; vals={k:Decimal(v) for k,v in cat[label].items()}
            checks=[('category_sum',abs(sum(vals.values())-100),Decimal('.03')),
                ('none_plus_cumulative_D0',abs(cum['None']+cum['D0']-100),Decimal('.01')),
                ('none_same',abs(cum['None']-vals['None']),Decimal(0))]
            for i,f in enumerate(FIELDS[1:]):
                included=FIELDS[i+1:]
                checks.append((f,abs(cum[f]-sum(vals[k] for k in included)),Decimal(len(included)+1)*Decimal('.005')))
            for field,gap,bound in checks:
                rounding_checks+=1
                if gap>bound: rounding_failures.append({'pdf':r['pdf'],'row':label,'field':field,'gap':str(gap),'bound':str(bound)})
    expected={(datetime(2021,1,5)+timedelta(days=i*7)).date().isoformat() for i in range(289)}
    weeks=[]
    for date in sorted(expected):
        rows=[r for r in parsed if r.get('map_date')==date and r['parse_status']=='parsed']
        releases={r['release_date'] for r in rows}
        weeks.append({'map_date':date,'release_dates':sorted(releases),'pdfs':[r['pdf'] for r in rows],
            'source_sha256s':[r['source_sha256'] for r in rows],
            'all_four_dates_and_geographies_agree':len(rows)==4 and len(releases)==1 and
                {(r['area'],r['statistic_format']) for r in rows}=={(a,f) for a in ['CONUS','Total'] for f in ['1','2']}})
    actual_known={(r['pdf'],r['field']):(r['pdf_value'],r['api_value']) for r in current_diffs}
    adjacent_known={(r['earlier_pdf'],r['field']):(r['earlier_current'],r['later_last_week']) for r in adjacent_diffs}
    explained=(actual_known==KNOWN and adjacent_known==KNOWN and len(current_diffs)==len(adjacent_diffs)==3
        and all(r['later_pdf'].startswith('20220920_') for r in adjacent_diffs))
    passed=(not failures and not last_api_diffs and not rounding_failures and explained and comparisons==6912
        and all(w['all_four_dates_and_geographies_agree'] for w in weeks) and len(bykey)==1156)
    summary={'separate_vintage_source_gate_passed':passed,'read_tables':1156,'parsed_tables':1156-len(failures),
        'literal_current_cells':6*(1156-len(failures)),'literal_last_week_cells':6*(1156-len(failures)),
        'adjacent_same_date_cell_checks':comparisons,'current_api_conflicts':len(current_diffs),
        'last_week_api_conflicts':len(last_api_diffs),'adjacent_vintage_conflicts':len(adjacent_diffs),
        'only_three_preregistered_vintage_differences':explained,'rounding_checks':rounding_checks,
        'rounding_failures':len(rounding_failures),'parse_failures':len(failures),
        'prior86_equivalence_gate_still_failed':True,'source_ready_for_development':False,
        'first_vintage_certified':False,'deployment_qualified':False}
    for name,value in [('vintage-records.json',parsed),('vintage-parse-failures.json',failures),
        ('current-api-differences.json',current_diffs),('last-week-api-differences.json',last_api_diffs),
        ('adjacent-vintage-differences.json',adjacent_diffs),('vintage-rounding-failures.json',rounding_failures),
        ('vintage-weeks.json',weeks),('vintage-inspection.json',summary)]: write_json(OUT/name,value)
    print(json.dumps(summary),flush=True)
    return summary

def run():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; old=deepcopy(ledger.mandate(state)); handoff=ledger.handoff(compact=True)
    assert before==read_json(DISCOVERY/'lane-before.json') and before['sha256']=='58eae17e61ea7f26e2aa719c9e538a54bd76140292d05d3865c06962465946c3'
    assert state['mode']=='broad_search' and state['lease'] is None and not handoff['pending_trials']
    assert state['used']['trials']==old['budget']['trials']==86 and state['used']['attempts']==old['budget']['attempts']==85
    assert old['plan_allocation']=={'engineering':70,'research':16}
    assert DIRECTION not in state['directions'] and TRIAL not in state['trials'] and not OUT.exists() and not PREP.exists()
    history=read_json(DISCOVERY/'central-history-search.json'); assert history['continuous']['ledger_sha256']==before['sha256']
    oldref=state['trials']['AER-DROUGHT-INPUT-86']['outcome']['evidence_refs'][0]
    manifest=read_json(store.resolve(oldref['sha256']))
    assert len(manifest['files'])==2671 and not state['trials']['AER-DROUGHT-INPUT-86']['outcome']['finding']['source_ready_for_development']
    contract=ref(ROOT/'docs/adaptive-etf-drought-vintage.md')
    PREP.mkdir(); write_json(PREP/'lane-before.json',before); write_json(PREP/'real-provider-preflight.json',ledger.preflight())
    for src in [Path(__file__),Path(contract['path']),DISCOVERY/'central-history-search.json']:
        shutil.copyfile(src,PREP/src.name)
    mandate=deepcopy(old); mandate['budget']['trials']+=1; mandate['budget']['attempts']+=1
    mandate['plan_allocation']={'engineering':71,'research':16}; mandate['requirements_ref']=contract
    restored=deepcopy(mandate)
    for k in ['budget','plan_allocation','requirements_ref']: restored[k]=old[k]
    assert restored==old
    for k in ['seconds','storage_bytes','data_calls']: assert mandate['budget'][k]==old['budget'][k]
    revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'One engineering plan and attempt to test separate USDM report vintages under three already observed original differences. Zero HTTP; preserve all previous failures, usage, scientific gates and other resource ceilings.'})
    after=ledger.status(); write_json(PREP/'lane-after-revision.json',after)
    for k in ['used','trials','exposures','confirmations','rounds']: assert after['state'][k]==state[k]
    assert after['state']['versions'][:-1]==state['versions']
    write_json(PREP/'preservation.json',{'revision_sha256':revision['sha256'],'plan_delta':1,'attempt_delta':1,
        'all_other_ceilings_and_scientific_rules_preserved':True,'old_trials_and_use_exactly_preserved':True})
    prep=store.freeze_tree(PREP)
    application=state['trials']['AER-DROUGHT-INPUT-86']['memory_application']+' Fresh USDM central recall preserves85/86. Three actual same-date original differences justify separate-vintage inspection only; no new economic mechanism or first-version claim.'
    original=state['directions']['usdm-full-original-input']
    direction={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Keep original Current, later Last Week and current API separate; verify full original span and unchanged24Current fields.',
        first_falsifier='Any extra unexplained difference, missing literal date/field, lookahead, stale input, Base or8000point market mismatch blocks readiness.',
        priority_reason='Full retained bytes and three visually verified differences provide a bounded zero HTTP source test.',
        memory_application=application,history_refs=[oldref,prep],
        reopening={'reason':'Specific September2022cross-report original differences prove vintage separation is required; preserve86failure and all fields.', 'evidence_refs':[oldref,prep]})
    ledger.direction(direction)
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Test complete separate original-vintage input eligibility.',
        'next_action':'Verify NAS originals and full source gates before daily/market qualification or any economic design.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},'expected':'Full original Current vintages may support conditional development inputs while currentAPI equality remains failed.',
        'falsifier':direction['first_falsifier'],'resources':{'seconds':3600.,'data_calls':0,'storage_bytes':1342177280},
        'diagnostic_question':'Can every original24Current field be kept with its own report date and fully validated across1222Base sessions?',
        'memory_application':application,'diagnostic_code_ref':ref(__file__),'data_refs':[oldref,prep,contract,
            ref(ROOT/'tools/aer_drought_daily_inputs.py')],
        'source_contract':{'weekly_reports':289,'pdfs':1156,'current_fields':24,'known_current_api_conflicts':
            [{'pdf':k[0],'field':k[1],'current':v[0],'later':v[1]} for k,v in KNOWN.items()],
            'new_http_calls':0,'retain_all_old_failures':True,'conditional_date_bound_only':True,
            'candidate_designed':False,'first_vintage_certified':False}}
    ledger.plan(plan); token=ledger.claim(TRIAL,owner='primary-agent-drought-vintages',lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json',plan); shutil.copyfile(__file__,OUT/Path(__file__).name)
    mapping=[]; last=time.monotonic()
    for rel,obj in manifest['files'].items():
        actual=store.resolve(obj['sha256']); assert actual.stat().st_size==obj['byte_size']
        target=OUT/'source86'/rel; target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(actual,target)
        assert file_hash(target)==obj['sha256']
        mapping.append({'bundle_sha256':oldref['sha256'],'member':rel,'destination':target.relative_to(OUT).as_posix(),**obj})
        if len(mapping)%400==0: print(json.dumps({'nas_files_reused':len(mapping),'total':2671}),flush=True)
        if time.monotonic()-last>600: ledger.heartbeat(token,lease_seconds=3600); last=time.monotonic()
    write_json(OUT/'nas-source-reuse.json',mapping)
    inspect()

def finish():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    review=read_json(OUT/'review.json'); execution=read_json(OUT/'execution.json')
    assert review['status'] in ['inconclusive','blocked_qualification','infrastructure_failure']
    assert not review['candidate_designed'] and review['candidate_returns'] is None and not review['deployment_qualified']
    if review['source_ready_for_development']:
        assert read_json(OUT/'vintage-inspection.json')['separate_vintage_source_gate_passed']
        assert read_json(OUT/'daily-validation.json')['full_daily_and_market_validation_passed']
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    bundle=store.freeze_tree(OUT)
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    summary={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-drought-vintage.json'; write_json(path,summary)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps({'source_ready_for_development':review['source_ready_for_development'],'bundle':bundle,'handoff':summary['handoff']},ensure_ascii=False),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--finish',action='store_true'); args=parser.parse_args()
    (finish if args.finish else run)()
