"""Observed source107findings and one independent NAS recovery audit."""
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import argparse
import json
import subprocess
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_energy_carrier_source import ROOT,OUT,PREP,HISTORY,TRIAL,DIRECTION,CODE
from aer_fed_balance_review import project_check

AUDIT = ROOT/'artifacts/aer-energy-carrier-review-v1'
PROJECT = ['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-energy-carrier-source.md',
    'tools/aer_energy_carrier_source.py','tools/aer_energy_carrier_validate.py','tools/aer_energy_carrier_review.py',
    'reports/aer-energy-carrier-history.json','reports/aer-energy-carrier-source.json','reports/aer-energy-carrier-review.md']


def finding():
    assert not (OUT/'review.json').exists()
    raw=read_json(OUT/'raw-validation.json'); old=read_json(OUT/'old-new-comparison.json')
    precision=read_json(OUT/'mysql-projection-check.json'); issuer=read_json(OUT/'issuer-review.json')
    assert raw['full_raw_market_numeric_coverage'] and raw['daily_rows']==raw['adj_rows']==1222
    assert raw['old_non_null_cells_checked']==9575 and raw['strict_old_new_differences']==1224
    assert precision['all1224_matched'] and len(precision['checks'])==1224 and not precision['unexplained']
    assert not old['old_dates_absent_from_new'] and len(raw['added_dates'])==25 and raw['added_dates_all_positive_volume']
    assert raw['old_null_cells']==[{'date':'20260616','field':'adj_factor','new':1.0}]
    assert issuer['dated_fund_identity_confirmed'] and not issuer['complete_issuer_action_history_certified']
    assert len(issuer['original_pages_visually_reviewed'])==len(read_json(OUT/'visual-render.json')['pages'])==8
    assert read_json(OUT/'runtime-repair.json')['no_native_library_cross_runtime_mix']
    plan=read_json(OUT/'plan.json')
    for p in CODE: assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']==file_hash(OUT/p.name)
    result={'status':'inconclusive','execution_status':'bounded_raw_sources_and_dated_issuer_review_complete',
        'raw_market_numeric_coverage':True,'source_ready_for_development':False,'candidate_designed':False,'candidate_returns':None,
        'original_pdf_count':3,'original_pdf_pages':144,'visual_original_pages':8,'raw_daily_rows':1222,'raw_adj_rows':1222,
        'new_provider_calls':3,'new_issuer_requests':3,'old_non_null_cells_compared':9575,'raw_precision_differences_retained':1224,
        'strictly_equal_old_cells':8351,'database_precision_projected_cells_equal':1224,'newly_observed_dates':25,
        'newly_observed_factor_dates':['20260616'],'zero_volume_dates':[],'current43universe_unchanged':True,
        'complete_issuer_action_history_certified':False,'historical_index_code_alias_certified':False,
        'economic_mapping_certified':False,'native44carrier_Base_reconciliation_done':False,'deployment_qualified':False,
        'observed':'159930行情及复权各1,222日完整，原25缺失日均有正成交量，20260616因子为1；分红返回空。原9,575个非空格中8,351格严格相同，1,224个量额差异在真实NAS列转换后全部一致。三份发行人原件共144页，8原页目视核对。',
        'explanation':'原量额差异对应BIGINT手数和DECIMAL(15,2)千元金额的存储精度；4处半数边界由现有PyMySQL浮点绑定及NAS近似值整数转换验证，初始HALF_UP解释失败保留。上市和股票指数基金身份已确认，但2013的399928与当前000928.SH别名／版本，以及完整权益期间尚未认证。新数据仅存研究副本，未覆盖旧库。',
        'failure_boundary':'完整原始数值覆盖不等于44载体准入。年报直接支持2023—2025无利润分配及2025无拆分，不能补证2021—2022或财报批准后至20260716。分红空响应与因子全1单独不证明全部历史行动。尚无新载体可消费报价／权益事件及真实Base六账户对账；EIA流量到混合能源股票的独立经济机制、首发、功效、未来确认及部署均未认证。',
        'next_action':'保留并复用107全部原始行情及发行人原件，不重取。先核对发行人覆盖剩余权益期间的具体已发布原件及399928/000928的指数身份；有具体来源后同账本有界登记。完成权益和44载体真实Base输入／六账户核对及证据绑定范围修订后，方可设计A209。',
        'reopen_condition':'107原始采集和比较已完成；后续针对具体身份／权益或完整原生输入缺口独立登记，不用空接口或年末持仓推断全期资格。',
        'memory_application':read_json(HISTORY/'history-application.json')['memory_application'],
        'all_old_trials_and_failures_preserved':True,'runtime_and_precision_probe_failures_preserved':True,
        'incidental_issuer_performance_seen_not_used':True,'new_unseen_sample_claimed':False}
    write_json(OUT/'review.json',result); print(json.dumps(result,ensure_ascii=False),flush=True)


def audit():
    assert not AUDIT.exists(); AUDIT.mkdir()
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; report=read_json(ROOT/'reports/aer-energy-carrier-source.json')
    assert before['sha256']==report['handoff']['ledger_sha256'] and state['lease'] is None
    handoff=ledger.handoff(compact=True)
    assert not handoff['pending_trials'] and handoff['new_trials']==107 and handoff['next_round']==209
    assert handoff['plan_allocation']=={'engineering':89,'research':18} and not handoff['deployment_allowed']
    original=read_json(PREP/'lane-before.json')['state']; old=ledger.mandate(original)
    assert {k:v for k,v in state['trials'].items() if k!=TRIAL}==original['trials']
    assert {k:v for k,v in state['directions'].items() if k!=DIRECTION}==original['directions']
    for key in ['rounds','confirmations']: assert state[key]==original[key]
    assert state['exposures'][:-1]==original['exposures'] and state['exposures'][-1]['trial_id']==TRIAL
    assert state['versions'][:-1]==original['versions']
    mandate=deepcopy(ledger.mandate(state))
    for key,delta in [('trials',1),('attempts',1),('data_calls',6),('seconds',0),('storage_bytes',0)]: assert mandate['budget'][key]-old['budget'][key]==delta
    for key in ['budget','plan_allocation','requirements_ref']: mandate[key]=old[key]
    assert mandate==old
    assert state['used']['trials']-original['used']['trials']==state['used']['attempts']-original['used']['attempts']==1
    assert state['used']['data_calls']-original['used']['data_calls']==6
    for key in ['storage_bytes','seconds']: assert state['used'][key]-original['used'][key]==report['usage'][key] or abs(state['used'][key]-original['used'][key]-report['usage'][key])<1e-7
    trial=state['trials'][TRIAL]; assert trial['status']=='completed' and len(trial['attempts'])==1 and trial['outcome']['finding']==report['result']
    create=['powershell','-NoProfile','-File',str(ROOT/'tools/Manage-ResearchTemporary.ps1'),'-Action','Create','-Workspace',str(ROOT),'-Owner','source107-nas-restore']
    created=json.loads(subprocess.check_output(create,cwd=ROOT,encoding='utf-8-sig')); temp=Path(created['root'])
    assert temp.resolve().is_relative_to(ROOT/'artifacts');write_json(AUDIT/'temporary-created.json',created)
    bundles=[]
    for directory in [HISTORY,PREP,OUT]:
        sha=file_hash(directory/'artifact_bundle.json'); manifest=read_json(store.resolve(sha))['files'];dest=temp/directory.name
        receipt=store.restore_tree(sha,dest)
        for name,obj in manifest.items(): assert file_hash(dest/name)==obj['sha256']==file_hash(directory/name)
        bundles.append({'directory':directory.name,'sha256':sha,'restored_members':receipt['files']})
    recovered=temp/OUT.name
    daily=pd.read_parquet(recovered/'provider/00-fund_daily.parquet').sort_values('trade_date')
    adj=pd.read_parquet(recovered/'provider/01-fund_adj.parquet').sort_values('trade_date')
    cal=pd.read_parquet(recovered/'calendar.parquet'); dates=set(pd.to_datetime(cal.loc[cal.is_open.astype(int).eq(1),'cal_date']).dt.strftime('%Y%m%d'))
    assert set(daily.trade_date)==set(adj.trade_date)==dates and len(daily)==len(adj)==len(dates)==1222
    assert daily.ts_code.eq('159930.SZ').all() and adj.ts_code.eq('159930.SZ').all() and adj.adj_factor.eq(1).all()
    assert daily[['open','high','low','close','pre_close','vol','amount']].notna().all().all() and daily.vol.gt(0).all()
    assert not daily.duplicated(['ts_code','trade_date']).any()
    old_rows=read_json(recovered/'prior-database.json')['daily']; assert len(old_rows)==1197
    new=daily.merge(adj,on=['ts_code','trade_date'],validate='one_to_one').set_index('trade_date')
    checked=equal=0; different={}
    mapping={'open_price':'open','high_price':'high','low_price':'low','close_price':'close','pre_close':'pre_close','volume':'vol','amount':'amount','adj_factor':'adj_factor'}
    for row in old_rows:
        for a,b in mapping.items():
            if row[a] is None: continue
            checked+=1; value=Decimal(str(new.loc[row['trade_date'],b]))
            if Decimal(str(row[a]))==value: equal+=1
            else: different[(row['trade_date'],a)]=(Decimal(str(row[a])),value)
    projected=read_json(recovered/'mysql-projection-check.json')['checks']
    assert checked==9575 and equal==8351 and len(different)==len(projected)==1224
    for row in projected:
        old_value,new_value=different[(row['date'],row['field'])]
        assert old_value==Decimal(row['projected'])==Decimal(str(row['old'])) and new_value==Decimal(str(row['new']))
    assert read_json(recovered/'issuer-review.json')==read_json(OUT/'issuer-review.json')
    for path in CODE: assert file_hash(path)==trial['source_contract']['code_refs'][path.name]['sha256']
    write_json(AUDIT/'recovery-validation.json',{'bundles':bundles,'restored_members':sum(r['restored_members'] for r in bundles),
        'raw_rows':1222,'old_cells_independently_compared':checked,'strict_equal':equal,'projected_differences_preserved':len(projected),
        'previous106plans105attempts_and_science_preserved':True,'all_recorded_failures_preserved':True,'central_sha256':before['sha256']})
    clean=create.copy();clean[clean.index('Create')]='Clean';clean.extend(['-Root',str(temp),'-Verified'])
    cleanup=json.loads(subprocess.check_output(clean,cwd=ROOT,encoding='utf-8-sig')); assert cleanup['status']=='cleaned' and not temp.exists()
    write_json(AUDIT/'temporary-cleanup.json',cleanup)
    checks=project_check(AUDIT/'project',PROJECT)
    diff=subprocess.run(['git','diff','--check'],cwd=ROOT,capture_output=True,text=True);assert diff.returncode==0
    write_json(AUDIT/'project-validation.json',{'files':checks,'git_diff_check':True,'new_candidate_accounts':0,'evaluator_changed':False})
    assert ledger.status()==before
    bundle=store.freeze_tree(AUDIT)
    result={'source_ref':report['evidence_ref'],'audit_ref':bundle,'verified_members':sum(r['restored_members'] for r in bundles),
        'ledger_sha256':before['sha256'],'temporary_restore_cleaned':True,'current43assets_and_science_preserved':True,
        'source_ready_for_development':False,'candidate_designed':False,'deployment_qualified':False}
    path=ROOT/'reports/aer-energy-carrier-review.json';write_json(path,result)
    obj=store.stage_object(path);store.register_objects([obj]);assert read_json(store.resolve(obj['sha256']))==result
    print(json.dumps(result,ensure_ascii=False),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['finding','audit'])
    {'finding':finding,'audit':audit}[ap.parse_args().action]()
