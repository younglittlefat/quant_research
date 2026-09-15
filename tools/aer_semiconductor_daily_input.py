"""Freeze and execute complete retained-version semiconductor input qualification."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil
import subprocess
import sys

from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-semiconductor-daily-input-v1'
PREP=ROOT/'artifacts/aer-semiconductor-daily-preparation-v1'
SOURCE=ROOT/'artifacts/aer-semiconductor-history-v1'
MARKET=ROOT/'artifacts/aer-energy-annual-input-v1'
TRIAL='AER-SEMICONDUCTOR-DAILY-INPUT-114'
DIRECTION='semiconductor-retained-daily-input'
CAP=268435456
CODE=[Path(__file__),ROOT/'tools/aer_semiconductor_daily_fields.py',
      ROOT/'docs/adaptive-etf-semiconductor-daily-input.md',ROOT/'tests/test_semiconductor_daily_input.py']


def start():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; old=deepcopy(ledger.mandate(state))
    assert before['sha256']=='582a4c50271adb729e4fce8ba7c92ea4fc069fc858d3fb417f92729314af51d8'
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials']==old['budget']['trials']==113
    assert state['used']['attempts']==old['budget']['attempts']==112
    assert old['plan_allocation']=={'engineering':94,'research':19}
    assert old['budget']['seconds']-state['used']['seconds']>=3600
    assert old['budget']['data_calls']-state['used']['data_calls']==47
    assert not PREP.exists() and not OUT.exists() and DIRECTION not in state['directions']
    source_ref=read_json(ROOT/'reports/aer-semiconductor-originals-review.json')['source_ref']
    market_ref=read_json(ROOT/'reports/aer-energy-annual-input.json')['evidence_ref']
    sources=read_json(store.resolve(source_ref['sha256']))['files']
    market_all=read_json(store.resolve(market_ref['sha256']))['files']
    assert len(sources)==647
    provider=read_json(store.resolve(market_all['base-provider.json']['sha256']))
    assert provider==old['benchmarks']['deployed'] and provider['config']==old['qualification']['config']
    market={k:v for k,v in market_all.items() if k.startswith(('snapshot44/','market/provider_sources/','market/ready/provider/'))
            or k in ['base-provider.json','market-validation.json','return-library44.parquet','observed-components44.parquet','accounts.json']}
    config=provider['config']
    references=[config[k] for k in ['batch_result_ref','calendar_ref','decisions_ref','execution_access_ref'] if config.get(k)]
    references += [r['evidence_ref'] for r in config['permission_receipts']]
    for item in references:
        name=Path(item['path']).relative_to(MARKET).as_posix()
        assert market_all[name]['sha256']==item['sha256']; market[name]=market_all[name]
    accounts=read_json(store.resolve(market_all['accounts.json']['sha256']))
    target_name='run/accounts/'+accounts['2021-07-01_2026-07-16:normal']['account_id']+'/frozen_targets.parquet'
    market[target_name]=market_all[target_name]
    source_bytes=sum(v['byte_size'] for v in sources.values()); market_bytes=sum(v['byte_size'] for v in market.values())
    assert source_bytes+market_bytes+25000000<CAP
    PREP.mkdir(); write_json(PREP/'lane-before.json',before); write_json(PREP/'preflight.json',ledger.preflight())
    test=subprocess.run([sys.executable,'-B','-m','pytest','-q','tests/test_semiconductor_daily_input.py'],
                        cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
    write_json(PREP/'clock-tests.json',{'returncode':test.returncode,'stdout':test.stdout,'stderr':test.stderr})
    assert test.returncode==0
    search=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane',
                          'adaptive_etf_rotation','--query','semiconductor','--limit','50'],cwd=ROOT,
                         capture_output=True,text=True,encoding='utf-8')
    assert search.returncode==0
    history=json.loads(search.stdout); assert history['continuous']['ledger_sha256']==before['sha256']
    write_json(PREP/'central-history-search.json',history)
    write_json(PREP/'selection.json',{'source_ref':source_ref,'source':sources,'market_ref':market_ref,'market':market,'target_file':target_name})
    write_json(PREP/'resource-evidence.json',{'source_members':len(sources),'source_bytes':source_bytes,
        'market_members':len(market),'market_bytes':market_bytes,'other_allowance':25000000,'cap':CAP,'new_source_requests':0})
    write_json(PREP/'previous-goal-turn.json',{'classification':'progress','commit':'189e06c92d7135a423237080988f93f474aca39c',
        'evidence':'113 source requests,62required monthly originals,773NAS member readbacks and authoritative reflection completed; no live handle/lease.'})
    for path in CODE: shutil.copyfile(path,PREP/path.name)
    contract=ref(CODE[2]); mandate=deepcopy(old)
    mandate['budget']['trials']+=1; mandate['budget']['attempts']+=1; mandate['budget']['storage_bytes']+=CAP
    mandate['plan_allocation']={'engineering':95,'research':19}; mandate['requirements_ref']=contract
    restored=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key]=old[key]
    assert restored==old
    revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'113 complete monthly originals permit full1222day retained-version qualification with44actual market carriers; add1engineering plan/attempt and256MiB measured source+market capacity,0requests and no time increment. Preserve old failures, field restrictions, exposures and science.'})
    after=ledger.status()
    for key in ['used','trials','directions','exposures','confirmations','rounds']: assert after['state'][key]==state[key]
    assert after['state']['versions'][:-1]==state['versions']
    write_json(PREP/'revision-preservation.json',{'revision_sha256':revision['sha256'],
        'budget_delta':{'trials':1,'attempts':1,'storage_bytes':CAP},'old_work_and_science_preserved':True})
    prep=store.freeze_tree(PREP); refs=[source_ref,market_ref,prep,contract]
    memory=state['trials']['AER-SEMICONDUCTOR-HISTORY-113']['reflection']['memory_application']
    ledger.direction({'direction_id':DIRECTION,'mechanism':'公开半导体出货销售额原稿、修订与时点来源检查',
        'difference':'Source113 same-mechanism reopening for complete conditional daily input; no new economics, all54rawcells retained and sixcurrent3MMAlevels explicitly eligible before design.',
        'scope':{'assets':['512480.SH','511260.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Invalid source clock/current field, raw identity mismatch, daily source gap, month regression, future selection or changed actual Base/market inputs.',
        'priority_reason':'62required original periods and unit/clock/version boundaries are now available; no further download needed to test the complete input.',
        'memory_query':'semiconductor','memory_application':memory,'history_refs':refs,
        'reopening':{'reason':'113 originals complete; freeze conditional metadata clock, exact eligible fields and real1222day/44carrier input without revising old failures.','evidence_refs':refs}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Validate complete real daily inputs before A210 economic design.',
        'next_action':'Reuse NAS originals and44carrier inputs; validate all original references, conditional clocks and1222daily selections.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},'resources':{'seconds':3600.,'data_calls':0,'storage_bytes':CAP},
        'expected':'Sixreported current3MMAlevels may be complete conditional inputs with unchanged44carrier market semantics; first vintage and other original comparisons stay unqualified.',
        'falsifier':'Invalid original/current value, metadata clock, source gap or changed full-market inputs; no retuning or reinterpretation to pass.',
        'diagnostic_question':'Do retained original current3MMAlevels and actual8000point markets support all1222formation dates under the frozen metadata clock?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':refs,
        'source_contract':{'source_ref':source_ref,'market_ref':market_ref,'source_members':len(sources),'market_members':len(market),
            'code_refs':{p.name:ref(p) for p in CODE},'formation_cutoff':'23:59 Asia/Shanghai; existingT+1 first_tradable_print',
            'clock':'max(datePublished,dateModified if present,PDFCreationDate,PDFModDate); conditional retained version only',
            'selection':'Highest period with conditional clock<=cutoff; later old-period arrival cannot regress month',
            'eligible_fields':'6current reported3MMA nominal sales levels in USD billions',
            'raw_fields_preserved_per_report':54,'third_panel_uniform_period_qualified':False,'first_vintage_certified':False,
            'new_source_requests':0,'candidate_designed':False}}
    ledger.plan(plan); token=ledger.claim(TRIAL,owner='primary-agent-semiconductor-daily',lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()}); write_json(OUT/'plan.json',plan)
    for path in CODE: shutil.copyfile(path,OUT/path.name)
    copied=[]
    for group,items in [('source113',sources),('market110',market)]:
        for name,obj in items.items():
            target=OUT/group/name; assert target.resolve().is_relative_to(OUT.resolve())
            target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(store.resolve(obj['sha256']),target)
            assert file_hash(target)==obj['sha256']
            copied.append({'group':group,'name':name,'sha256':obj['sha256'],'bytes':obj['byte_size']})
            if len(copied)%200==0: print(json.dumps({'NAS_members_reused':len(copied)}),flush=True)
    write_json(OUT/'source-reuse.json',{'source_ref':source_ref,'market_ref':market_ref,'members':copied,
        'count':len(copied),'bytes':sum(r['bytes'] for r in copied),'complete':len(copied)==len(sources)+len(market),'new_source_requests':0})
    print(json.dumps({'trial':TRIAL,'reused_members':len(copied),'source_bytes':source_bytes,'market_bytes':market_bytes}),flush=True)


def finish():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    review=read_json(OUT/'review.json'); execution=read_json(OUT/'execution.json'); plan=read_json(OUT/'plan.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    for path in CODE: assert file_hash(path)==plan['source_contract']['code_refs'][path.name]['sha256']
    assert not review['candidate_designed'] and review['candidate_returns'] is None
    if review['source_ready_for_development']:
        assert read_json(OUT/'daily-validation.json')['full_daily_and_market_validation_passed']
    bundle=store.freeze_tree(OUT)
    seconds=(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds()
    size=sum(p.stat().st_size for d in [OUT,PREP] for p in d.rglob('*') if p.is_file())
    assert seconds<=3600 and size<=CAP
    usage={'seconds':seconds,'storage_bytes':size,'data_calls':0}
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    result={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),
            'usage':usage,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-semiconductor-daily-input.json'; write_json(path,result)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==result
    print(json.dumps({'evidence_ref':bundle,'usage':usage,'ledger_sha256':result['handoff']['ledger_sha256']},ensure_ascii=False),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('action',choices=['start','validate','finish']); action=ap.parse_args().action
    if action=='validate':
        from aer_semiconductor_daily_fields import validate
        validate()
    else: {'start':start,'finish':finish}[action]()
