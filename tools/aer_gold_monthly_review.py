"""Administrative NAS readback and independent complete-prefix source audit."""
from bisect import bisect_right
from copy import deepcopy
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
import argparse
import ast
import json
import shutil
import subprocess

import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-gold-monthly-review-v1'
KEY='adaptive_etf_rotation/gold-monthly-input-v27'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-data-ready-continuation.md',
    'docs/adaptive-etf-gold-monthly-source.md','docs/adaptive-etf-gold-monthly-completion.md',
    'tools/aer_gold_monthly_source.py','tools/aer_gold_monthly_inspect.py','tools/aer_gold_monthly_completion.py','tools/aer_gold_monthly_review.py',
    'reports/aer-gold-monthly-source.json','reports/aer-gold-monthly-completion.json','reports/aer-gold-monthly-review.md']


def project_check(destination,names):
    checks=[]
    for name in names:
        path=ROOT/name;text=path.read_text(encoding='utf-8');assert '\ufffd' not in text and '\x00' not in text
        if path.suffix=='.py':ast.parse(text,filename=name)
        if path.suffix=='.json':json.loads(text)
        target=destination/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
        checks.append({'path':name,'sha256':file_hash(path),'utf8_healthy':True})
    return checks


def independent_replay():
    root=ROOT/'artifacts/aer-gold-monthly-completion-v1'
    rows=read_json(root/'monthly-records.json');frame=pd.read_parquet(root/'release_based_gold_quantities.parquet')
    daily=pd.read_parquet(root/'daily-known-input.parquet');times=[];previous=Decimal('6264');changes=[]
    assert len(rows)==62 and len(daily)==1222
    for i,row in enumerate(rows):
        assert file_hash(root/row['source_file'])==row['source_sha256']
        quantity=Decimal(row['quantity_10000_oz']);change=quantity-previous;changes.append(change);previous=quantity
        at=datetime.fromisoformat(row['available_at']).replace(tzinfo=None);times.append(at)
        period=pd.Period(row['month'],freq='M');assert at>period.end_time.to_pydatetime(warn=False)
        actual=frame.iloc[i];assert Decimal(str(actual.quantity_10000_oz))==quantity
        assert Decimal(str(actual.quantity_change_10000_oz))==change and actual.available_at.to_pydatetime()==at
    for row in daily.itertuples():
        cutoff=row.trade_date.to_pydatetime()+timedelta(hours=23,minutes=59);index=bisect_right(times,cutoff)-1
        assert index>=0 and rows[index]['month']==row.month and rows[index]['source_sha256']==row.source_sha256
        assert times[index]<=cutoff and Decimal(str(row.quantity_change_10000_oz))==changes[index]
        if index+1<len(rows):assert times[index+1]>cutoff
    original=read_json(ROOT/'artifacts/aer-gold-monthly-source-v1/monthly-records.json')
    selected={r['month']:r for r in rows}
    for row in original:
        expected=deepcopy(selected[row['month']]);expected['source_file']=expected.pop('original_source_file');expected.pop('origin_bundle_sha256')
        assert expected==row
    unit=read_json(ROOT/'artifacts/aer-gold-monthly-source-v1/article-inspection.json')[62]
    assert unit['status']=='blocked_qualification' and unit['expected_month_matches'][0]['unit']=='万吨'
    initial=read_json(root/'initial-prior-reference.json');assert initial['known_at']==rows[0]['available_at'] and not initial['independent_april_release_date_certified']
    assert changes[0]==0
    choices=read_json(root/'source-choices.json');assert len(choices)==2
    assert choices[0]['selected_url'].endswith('/4183065_1.html') and choices[1]['selected_url'].endswith('/4298135_1.html')
    return {'monthly_decimal_checks':62,'independent_bisect_daily_checks':1222,'old_primary_records_exactly_preserved':60,
        'initial_equality_clock_preserved':True,'raw_unit_anomaly_preserved':True,'original_primary_preferred':True,
        'first_vintage_or_deployment_certified':False}


def main():
    store=CentralStore();ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status();handoff=ledger.handoff(compact=True)
    assert not OUT.exists() and before['sha256']==read_json(ROOT/'reports/aer-gold-monthly-completion.json')['handoff']['ledger_sha256']
    assert handoff['new_trials']==73 and handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing']
    assert handoff['plan_allocation']=={'engineering':59,'research':14}
    assert handoff['budget_remaining']['trials']==handoff['budget_remaining']['data_calls']==0
    with store.connection() as connection,connection.cursor() as cursor:
        cursor.execute(f'SELECT revision FROM {store.prefix}head WHERE kind=%s AND record_key=%s',('history_review',KEY));assert cursor.fetchone() is None
    OUT.mkdir();write_json(OUT/'lane-before.json',before);bundles=[]
    for name in ['aer-gold-monthly-discovery-v1','aer-gold-monthly-preparation-v1','aer-gold-monthly-source-v1',
        'aer-gold-monthly-completion-discovery-v1','aer-gold-monthly-completion-preparation-v1','aer-gold-monthly-registration-recovery-v1','aer-gold-monthly-completion-v1']:
        parent=ROOT/'artifacts'/name;sha=file_hash(parent/'artifact_bundle.json');manifest=read_json(store.resolve(sha))
        assert manifest==read_json(parent/'artifact_bundle.json')
        for rel,obj in manifest['files'].items():
            assert file_hash(parent/rel)==obj['sha256'] and store.resolve(obj['sha256']).read_bytes()==(parent/rel).read_bytes()
        bundles.append({'bundle':name,'sha256':sha,'members_verified':len(manifest['files'])})
    independent=independent_replay()
    old=read_json(ROOT/'artifacts/aer-gold-monthly-discovery-v1/lane-before.json')['state']
    for key,value in old['trials'].items():assert before['state']['trials'][key]==value
    for key in ['confirmations','rounds']:assert before['state'][key]==old[key]
    for key,delta in [('trials',2),('attempts',2),('data_calls',71)]:assert before['state']['used'][key]-old['used'][key]==delta
    checks=project_check(OUT/'project',PROJECT)
    write_json(OUT/'validation.json',{'bundles':bundles,'independent_replay':independent,'files':checks,
        'old71_trials_exactly_preserved':True,'rounds_confirmations_preserved':True,'new_temporary_fixture_directories':False})
    assert ledger.status()==before
    bundle=store.freeze_tree(OUT)
    for rel,obj in read_json(store.resolve(bundle['sha256']))['files'].items():assert store.resolve(obj['sha256']).read_bytes()==(OUT/rel).read_bytes()
    result={'schema':1,'lane':'adaptive_etf_rotation','category':'administrative_source_review','review_bundle':bundle,
        'finding':'Source72/73 provide62 retained monthly gold stocks and adjacent differences with complete1222-day conditional publication selection. Original source/parse/registration failures remain. A205 is not yet designed; immutable first vintage and deployment are unqualified.',
        'source_ready_for_development':True,'qualified_scope':'Current retained-news gold stock and adjacent-month stock change under own publication time only.',
        'new_economic_trials':0,'candidate_returns':None,'next_economic_round':205,'source_bundles':bundles,'independent_replay':independent,
        'prior_ledger_sha256':before['sha256'],'deployment_allowed':False}
    revision=store.seed('history_review',KEY,result)
    ledger.decide({'mode':'broad_search','reason':'72／73 号已完成62月黄金存量及相邻月差的条件刊载时间输入，1222日选择通过；首发及部署未认证，A205未设计。',
        'next_action':'先精确核对黄金数量相关旧机制，再按既有授权同账本登记有界经济研究；不能把存量差当净购买或重复旧价格／利率方向。',
        'history_review':{'kind':'history_review','key':KEY,'revision':revision},'evidence_refs':[bundle]})
    after=ledger.status();a=deepcopy(before['state']);b=deepcopy(after['state'])
    for key in ['mode','next_reason','next_action','resume_condition','notifications']:a.pop(key,None);b.pop(key,None)
    assert a==b and store.get('history_review',KEY)==(result,revision)
    result.update(history_review_revision=revision,ledger_sha256=after['sha256'],handoff=ledger.handoff(compact=True),
        review_preserved_trials_budget_versions_exposures_confirmations=True)
    path=ROOT/'reports/aer-gold-monthly-review.json';write_json(path,result);obj=store.stage_object(path);store.register_objects([obj])
    assert read_json(store.resolve(obj['sha256']))==result
    print(json.dumps({'review_bundle':bundle,'source_members_verified':sum(x['members_verified'] for x in bundles),
        'independent_replay':independent,'handoff':result['handoff']},ensure_ascii=False))


def final_checks():
    out=ROOT/'artifacts/aer-gold-monthly-final-checks-v1';assert not out.exists()
    names=PROJECT+['reports/aer-gold-monthly-review.json']
    status=subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True)
    assert sorted(line[3:] for line in status.splitlines())==sorted(names)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True)
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);handoff=ledger.handoff(compact=True)
    assert handoff['ledger_sha256']==read_json(ROOT/'reports/aer-gold-monthly-review.json')['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing']
    out.mkdir();checks=project_check(out/'project',names)
    write_json(out/'validation.json',{'files':checks,'git_diff_check':'passed','handoff':handoff,'temporary_directories_created':False})
    store=CentralStore();bundle=store.freeze_tree(out)
    for rel,obj in read_json(store.resolve(bundle['sha256']))['files'].items():assert store.resolve(obj['sha256']).read_bytes()==(out/rel).read_bytes()
    print(json.dumps({'final_checks_bundle':bundle,'project_files':len(checks)},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--final-checks',action='store_true');args=parser.parse_args()
    (final_checks if args.final_checks else main)()
