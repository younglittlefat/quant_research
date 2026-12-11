"""Publish frozen scope, recovered inputs and complete reviewed reference cells."""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import importlib.util
import json
import shutil
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_reference import FIREReference
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.core.experiment import canonical_hash
from quant_research.runner import account_identity, computation_identity, frame_identity
from provider import HistoricalReference
from top10_matrix import SCENARIOS

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/round7-fire'
REPORT=ROOT/'reports/round7-fire'
R6=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
SNAPSHOT=R6/'reference-snapshot-v2'
READBACK=Path('D:/bt_shared_data/quant_research/round7-fire-archive-readback')
BASE='bank_fire_i9a3_exdiv_reentry_margin_veto'
TREASURY='511010_initial_buy_hold'


def restore(store,bundle,name):
    destination=READBACK/(name+'-'+bundle['sha256'][:16])
    if not destination.exists():return store.restore_tree(bundle['sha256'],destination)
    manifest=read_json(store.resolve(bundle['sha256']))
    for key,item in manifest['files'].items():assert file_hash(destination/key)==item['sha256']
    return {'path':str(destination),'files':len(manifest['files']),'manifest_sha256':bundle['sha256']}


def plan():
    context=Context(SNAPSHOT);matrix=read_json(OUT/'top10-matrix/plan.json')
    market=FIREReference(context,start='2019-01-02',end='2026-09-18').market
    cohorts=[{'cohort_id':c['cohort_id'],'sessions':[str(d.date()) for d in market.calendar[(market.calendar>=c['actual_start'])&(market.calendar<=c['actual_end'])]]} for c in matrix['cohorts']]
    base_rows=read_json(R6/'base-matrix/results.json');treasury_rows=read_json(R6/'treasury-matrix/results.json')
    lookup={('base',r['cohort']['cohort_id'],r['scenario']):r for r in base_rows}
    lookup.update({('treasury',r['cohort']['cohort_id'],r['scenario']):r for r in treasury_rows})
    treasury_code=ROOT/'tools/research/round6-fire/treasury_matrix.py'
    spec=importlib.util.spec_from_file_location('r7_original_treasury',treasury_code)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    b=base_rows[0];target_ref=session.reference(R6/'base-matrix/accounts'/b['account']['account_id']/'frozen_targets.parquet')
    base_def=OUT/'definitions'/BASE/'definition.json'
    write_json(base_def,{'strategy_id':BASE,'targets_ref':target_ref,
        'policy':'deployed_daily_carry_v1','code_ref':session.reference(ROOT/'src/quant_research/lanes/fire_reference.py')})
    treasury_def=OUT/'definitions'/TREASURY/'definition.json'
    by_cohort={};cells=[];reused_verified=0
    historical_files=None
    for c in matrix['cohorts']:
        cid=c['cohort_id'];a=module.TreasuryReference(context,start=c['actual_start'],end=c['actual_end'])
        t,d=a.base_targets();p=treasury_def.parent/'targets'/(cid+'.parquet')
        p.parent.mkdir(parents=True,exist_ok=True);t.to_parquet(p,index=False)
        by_cohort[cid]={'targets_ref':session.reference(p),'targets_identity':frame_identity(t)}
        for sid,kind,adapter in ((BASE,'base',FIREReference(context,start=c['actual_start'],end=c['actual_end'])),(TREASURY,'treasury',a)):
            targets,details=adapter.base_targets()
            files=computation_identity(adapter)
            if kind=='treasury':files={**files,'treasury_policy':file_hash(treasury_code)}
            for name,settings in SCENARIOS.items():
                ident=account_identity(adapter,targets,details,**settings,computation_files=files)
                aid=canonical_hash(ident);old=lookup[(kind,cid,name)]
                if old['status']=='completed':
                    assert aid==old['account']['account_id'],(kind,cid,name,'old identity differs')
                    reused_verified+=1
                cells.append({'cell_id':sid+'/'+cid+'/'+name,'strategy_id':sid,'cohort_id':cid,'scenario':name,'account_id':aid})
        for s in matrix['strategies']:
            sid=s['strategy_id'];adapter=HistoricalReference(context,start=c['actual_start'],end=c['actual_end'],definition_path=s['definition_ref']['path'])
            targets,details=adapter.base_targets()
            if historical_files is None:historical_files={**computation_identity(adapter),'historical_provider':file_hash(ROOT/'tools/research/round7-fire/provider.py')}
            for name,settings in SCENARIOS.items():
                ident=account_identity(adapter,targets,details,**settings,computation_files=historical_files)
                cells.append({'cell_id':sid+'/'+cid+'/'+name,'strategy_id':sid,'cohort_id':cid,'scenario':name,'account_id':canonical_hash(ident)})
    write_json(treasury_def,{'strategy_id':TREASURY,'targets_by_cohort':by_cohort,'policy':'first_session_buy_hold_dividends_cash_v1',
        'code_ref':session.reference(treasury_code),'capacity':'Original1%ADV20 remains;60 known failures are not filled by this scope registration.'})
    strategies=[{'strategy_id':BASE,'role':'deployed_base','definition_ref':session.reference(base_def)},
        {'strategy_id':TREASURY,'role':'treasury_reference','definition_ref':session.reference(treasury_def)}]
    strategies += [{'strategy_id':s['strategy_id'],'role':'historical_reference','definition_ref':s['definition_ref']} for s in matrix['strategies']]
    frozen={'schema':'reference_matrix_v1','lane':'bank_fire_cashflow','initial_cash':1_000_000,'strategies':strategies,
        'cohorts':cohorts,'scenarios':SCENARIOS,'cells':cells,'required_tables':list(FIREReference.account_tables),
        'calendar_ref':session.reference(SNAPSHOT/'fire/market.json'),'calendar_source_ref':session.reference(SNAPSHOT/'fire/manifest.json'),
        'input_refs':[session.reference(OUT/'top10-matrix/plan.json'),session.reference(OUT/'top10-matrix/ranking.json'),session.reference(OUT/'screen/plan.json')],
        'scope':'Same12roles×26cohorts×6scenarios as originalRound6 scope.68pool and49complete ranking frozenbefore fullmatrix;originalTreasurycapacityunchanged.',
        'registered_at_utc':datetime.now(timezone.utc).isoformat()}
    p=RunStore(OUT/'reference-matrix').freeze('plan.json',frozen)
    # Register original bytes before revising the existing task mandate.
    store=CentralStore();obj=store.stage_object(OUT/'reference-matrix/plan.json');store.register_objects([obj])
    ledger=MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT,store=store)
    state=ledger.status()['state'];mandate=dict(ledger.mandate(state));mandate['reference_matrix_ref']=session.reference(OUT/'reference-matrix/plan.json')
    if ledger.mandate(state).get('reference_matrix_ref')!=mandate['reference_matrix_ref']:
        receipt=ledger.revise({'mandate':mandate,'reason':'Round7只补原已授权12×26×6参考集的冻结身份与完整性消费者；不改策略、资金、国债容量、旧失败或新候选计数。',
            'authorization_ref':session.reference(ROOT/'docs/research-efficiency-round7-requirements.md')})
        write_json(OUT/'reference-matrix/mandate-revision.json',{'sequence':receipt['sequence'],'sha256':receipt['sha256'],'active_version':receipt['state']['active_version']})
    session.prepare_session(ledger,resume=True,run_id='research-45483c7bfbbf429a84db1d2fe63ee8b1')
    print(json.dumps({'planned':len(cells),'verified_same_old_accounts':reused_verified,'reference_matrix_ref':mandate['reference_matrix_ref']}),flush=True)


def inputs():
    store=CentralStore();bundles={}
    for name in ('history','early-target-recovery','late-target-recovery','definitions','screen','reviews/screen','reference-matrix'):
        bundle=store.freeze_tree(OUT/name);back=restore(store,bundle,name.replace('/','-'))
        bundles[name]={'bundle':bundle,'readback':back}
        print(name,back['files'],flush=True)
    code=store.freeze_tree(ROOT/'tools/research/round7-fire');bundles['code']={'bundle':code,'readback':restore(store,code,'input-code')}
    for p in (OUT/'top10-matrix/plan.json',OUT/'top10-matrix/ranking.json'):
        obj=store.stage_object(p);store.register_objects([obj])
    reports=store.freeze_tree(REPORT);back=restore(store,reports,'screen-reports')
    documents=[{'path':p.relative_to(ROOT).as_posix(),'sha256':file_hash(p),'lane':'bank_fire_cashflow','run_id':'round7-fire',
        'purpose':'Round7固定历史49真实筛选账户及100%经济复盘；Top10按原26×6执行中；原国债60缺格保留。','status':'screen_complete_matrix_running'} for p in REPORT.rglob('*.md')]
    body={'run_id':'round7-fire','lane':'bank_fire_cashflow','status':'screen_complete_matrix_running','task_id':'research-45483c7bfbbf429a84db1d2fe63ee8b1',
        'screen':{'frozen_pool':68,'completed':49,'reviewed':49,'source_blocked':19},'bundles':bundles,'report_bundle':reports,'report_readback':back,'documents':documents}
    rev=store.put('operational_review','round7-fire',body);saved,actual=store.get('operational_review','round7-fire');assert actual==rev and saved==body
    write_json(REPORT/'receipts/screen-archive.json',{'bundles':bundles,'reports':reports,'reports_readback':back,'mysql_revision':rev,'mysql_readback_passed':True})
    print('screen archive verified',rev,flush=True)


def result():
    plan=read_json(OUT/'reference-matrix/plan.json');summaries={}
    for phase in ('matrix','references'):
        for x in read_json(REPORT/'receipts'/(phase+'-review-summary.json'))['strategies']:summaries[x['strategy_id']]=x
    cells=[];reviews={sid:read_json(Path(item['review_ref']['path'])) for sid,item in summaries.items()}
    for cell in plan['cells']:
        sid=cell['strategy_id'];key=cell['cohort_id']+'/'+cell['scenario'];item=summaries[sid]
        reviewed=reviews[sid]
        if key in reviewed['cells']:
            r=reviewed['cells'][key];assert r['account_id']==cell['account_id']
            cells.append({'cell_id':cell['cell_id'],'status':'completed','manifest_ref':r['manifest_ref'],
                'review_ref':item['review_ref'],'review_key':key})
        else:
            failed=next(x for x in reviewed['blocked'] if x['cell']==key)
            cells.append({'cell_id':cell['cell_id'],'status':'blocked','reason':failed['reason']})
    p=OUT/'reference-matrix/result.json'
    write_json(p,{'schema':'reference_matrix_result_v1','plan_sha256':file_hash(OUT/'reference-matrix/plan.json'),'cells':cells})
    print(json.dumps({'planned':len(cells),'completed':sum(x['status']=='completed' for x in cells)}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['plan','inputs','result']);args=parser.parse_args();globals()[args.phase]()
