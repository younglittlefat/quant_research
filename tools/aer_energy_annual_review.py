"""Finalize the completed44carrier gate and independently recover its real accounts."""
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import argparse
import json
import re
import shutil
import subprocess
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash,RunStore,Snapshot
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_energy_annual_input import ROOT,OUT,PREP,DISCOVERY,TRIAL,DIRECTION,CODE
from aer_energy_action_review import RecordTables
from aer_fed_balance_review import project_check
from aer_treasury_calendar_source import ref

AUDIT=ROOT/'artifacts/aer-energy-annual-review-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-energy-annual-input.md',
    'tools/aer_energy_annual_input.py','tools/aer_energy_annual_review.py','tests/test_energy_annual_source.py',
    'reports/aer-energy-annual-input.json','reports/aer-energy-annual-review.md']


def verify_inputs(root):
    rights=read_json(root/'rights-review.json'); assert rights['retained_window_rights_and_index_identity_ready']
    pdf=root/'documents/annual2023.pdf'; assert file_hash(pdf)==rights['annual2023_ref']['sha256']==file_hash(root/'transport/response.body')
    pages=read_json(root/'annual2023-pages.json'); assert len(pages)==75
    text=lambda p: re.sub(r'\s+','',pages[p-1]['text'])
    assert '基金主代码159930' in text(5) and '本基金过去三年均未进行利润分配' in text(9)
    assert '基金拆分/份额折算调整--' in text(43) and '本期已分配利润---' in text(43)
    balances=rights['annual2023_paid_in_fund']
    assert Decimal(balances['opening'])+Decimal(balances['subscriptions'])+Decimal(balances['redemptions'])==Decimal(balances['closing'])
    for row in rights['original_pages_visually_reviewed']: assert file_hash(root/row['path'])==row['sha256']
    parser=RecordTables(); parser.feed((root/'source109/documents/issuer-action-records.html').read_bytes().decode('gb18030'))
    action=[r for r in parser.tables if '暂无分红记录！' in r['text'] or '暂无拆分记录！' in r['text']]
    assert action==read_json(root/'source109/rights-review.json')['actual_tables'] and len(action)==2
    old=Snapshot(root/'market/snapshot'); new=Snapshot(root/'snapshot44')
    qold=old.table('etf_quotes'); qnew=new.table('etf_quotes'); asset=qnew[qnew.ts_code.eq('159930.SZ')].sort_values('trade_date').reset_index(drop=True)
    assert len(qold)==66022 and len(qnew)==67244 and len(asset)==1222
    pd.testing.assert_frame_equal(qold.sort_values(['ts_code','trade_date']).reset_index(drop=True),
        qnew[qnew.ts_code.ne('159930.SZ')].sort_values(['ts_code','trade_date']).reset_index(drop=True),check_exact=True)
    for name,entry in old.manifest['entries'].items():
        if name!='etf_quotes': assert entry==new.manifest['entries'][name]
    daily=pd.read_parquet(root/'source107/provider/00-fund_daily.parquet').sort_values('trade_date').reset_index(drop=True)
    adj=pd.read_parquet(root/'source107/provider/01-fund_adj.parquet').sort_values('trade_date').reset_index(drop=True)
    cal=pd.read_parquet(root/'source107/calendar.parquet'); dates=pd.DatetimeIndex(pd.to_datetime(cal.loc[cal.is_open.astype(int).eq(1),'cal_date'])).sort_values()
    assert len(daily)==len(adj)==len(dates)==1222 and pd.DatetimeIndex(pd.to_datetime(daily.trade_date)).equals(dates)
    assert daily.trade_date.equals(adj.trade_date) and adj.adj_factor.eq(1).all()
    for field,source in [('open','open'),('high','high'),('low','low'),('close','close'),('pre_close','pre_close'),('volume','vol'),('amount','amount')]:
        for key in [field,'raw_'+field]: np.testing.assert_array_equal(asset[key].to_numpy(),daily[source].to_numpy(float))
    for i in range(1,len(daily)): assert Decimal(str(daily.close.iloc[i-1]))==Decimal(str(daily.pre_close.iloc[i]))
    assert asset.split_ratio.eq(1).all() and asset.cash_per_old_share.eq(0).all()
    np.testing.assert_array_equal(asset.total_return_index.to_numpy(),daily.close.to_numpy(float)/float(daily.close.iloc[0]))
    pd.testing.assert_series_equal(asset.adv20_cny,(daily.amount.astype(float)*1000).rolling(20,min_periods=20).mean(),check_names=False,check_exact=True)
    assert asset.adv20_cny.isna().sum()==19
    library=pd.read_parquet(root/'return-library44.parquet'); original=pd.read_parquet(root/'market/ready/legacy-return-library.parquet')
    observed=pd.read_parquet(root/'observed-components44.parquet'); oldobserved=pd.read_parquet(root/'market/observed/observed_components.parquet')
    pd.testing.assert_frame_equal(library[original.columns],original,check_exact=True)
    pd.testing.assert_frame_equal(observed[oldobserved.columns],oldobserved,check_exact=True)
    expected=asset.total_return_index.pct_change(fill_method=None)
    np.testing.assert_array_equal(library['159930.SZ'].to_numpy(),expected.to_numpy())
    np.testing.assert_array_equal(observed['159930.SZ'].to_numpy(),expected.notna().to_numpy())
    assert library.shape==(1222,45) and observed.shape==(1222,45) and np.isfinite(library.drop(columns='trade_date').iloc[1:].to_numpy()).all()
    return {'old_quote_rows':66022,'new_quote_rows':1222,'raw_quote_cells':1222*14,'first_return_missing':True,
        'adv_warmup_missing':19,'old43returns_and_masks_equal':True,'new_snapshot_identity':new.identity,'annual_pages':75,'visual_pages':4}


def verify_accounts(root):
    current=RunStore(root/'run'); old=RunStore(root/'market/ready/run')
    accounts=read_json(root/'accounts.json'); oldaccounts=read_json(root/'market/ready/accounts.json')
    assert set(accounts)==set(oldaccounts) and len(accounts)==6
    checks=[]
    for key,item in accounts.items():
        actual,_=current.load_account(item['account_id'],item['identity'],required=True)
        previous=oldaccounts[key]; prior,_=old.load_account(previous['account_id'],previous['identity'],required=True)
        assert set(actual)==set(prior) and len(actual)==7
        for name in prior:
            a=actual[name].drop(columns=['item_id','account_id'],errors='ignore'); b=prior[name].drop(columns=['item_id','account_id'],errors='ignore')
            if name=='frozen_targets':
                assert a['159930.SZ'].eq(0).all(); a=a.drop(columns='159930.SZ').set_index('formation_date').sort_index(axis=1)
                b=b.set_index('formation_date').sort_index(axis=1)
            pd.testing.assert_frame_equal(a,b,check_exact=True)
        checks.append({'cohort':key,'tables_equal':len(prior),'new_asset_zero_target':True})
    return checks


def finding():
    assert not (OUT/'review.json').exists()
    market=read_json(OUT/'market-validation.json'); rights=read_json(OUT/'rights-review.json')
    assert market['source_ready_for_development'] and market['base_accounts']==6 and market['native_tables_equal']==42 and market['carriers']==44
    assert rights['retained_window_rights_and_index_identity_ready'] and len(rights['original_pages_visually_reviewed'])==4
    for path in CODE: assert file_hash(path)==read_json(OUT/'plan.json')['source_contract']['code_refs'][path.name]['sha256']
    assert read_json(DISCOVERY/'final-driver-tests.json')['returncode']==0
    cleanup=read_json(DISCOVERY/'test-temporary-cleanup.json')['cleanup']; assert cleanup['status']=='cleaned' and not Path(cleanup['root']).exists()
    result={'status':'inconclusive','execution_status':'retained_source_rights_and_native44_input_complete',
        'source_ready_for_development':True,'candidate_designed':False,'candidate_returns':None,'carriers':44,
        'sessions':1222,'base_accounts':6,'native_tables_equal':42,'new_requests':1,'new_provider_calls':0,
        'annual2023_original_pages':75,'visual_original_pages':4,'old_quote_rows_unchanged':66022,
        'raw_quote_cells_verified':1222*4,'old43returns_and_masks_preserved':True,'new_asset_first_return_missing':True,
        'new_asset_ADV_warmup_missing_sessions':19,'first_vintage_certified':False,'issuer_approval_date_certified':False,
        'deployment_qualified':False,'economic_mapping_certified':False,
        'observed':'原生curl单次取得1595645字节／75页年报，四原页目视核对；2023无分配／拆分且份额衔接相邻年报。结合109发行人行动记录及1222日原始输入，完整权益门通过。恢复616市场成员，原66022条ETF报价与43载体收益／掩码保持；六Base账户42表严格相同。',
        'explanation':'本次新增159930零Base目标列及有来源支持的窗口零权益事件，完整44载体日线输入准入保留来源条件开发。109传输失败及108未知批准日保持；未从送出日期推导批准日期。公共采集器改动在预检被拒后已恢复，最终只用外围原生回调留存实际响应，冻结评价运行身份未变。',
        'failure_boundary':'数据工程通过不能替代经济机制、功效或部署认证。新资产仅首日收益缺失，ADV前19日缺失；日线金额不是9:30深度。发行人现存记录和年报镜像未认证不可变首发，未知中报批准日、历史指数成份权重及混合煤炭／油气股票到EIA流量的经济映射仍保留。无A209／候选收益或未来确认。',
        'next_action':'从中心恢复新44载体provider和已完成EIA流量条件输入，先执行精确历史检索，检查独立能源股票经济机制。只有原完整输入范围与先验公式／比较／功效规则冻结后才登记A209；保留既有全部失败、曝光和两次未来确认限制。',
        'reopen_condition':'110工程输入关口已完成，不重跑。后续独立机制或实际来源变化须有具体证据并同账本登记，不能重置预算或把旧数据称为新样本外。',
        'memory_application':read_json(DISCOVERY/'discovery.json')['memory_application'],
        'all_old_trials_and_failures_preserved':True,'startup_runtime_rejection_and_pytest_cleanup_guard_preserved':True,
        'new_unseen_sample_claimed':False,'review_code_ref':ref(__file__)}
    shutil.copyfile(__file__,OUT/Path(__file__).name); write_json(OUT/'review.json',result)
    print(json.dumps({'source_ready_for_development':True,'carriers':44,'native_tables_equal':42,'candidate_returns':None}),flush=True)


def audit():
    assert not AUDIT.exists(); AUDIT.mkdir()
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; handoff=ledger.handoff(compact=True); report=read_json(ROOT/'reports/aer-energy-annual-input.json')
    assert before['sha256']==report['handoff']['ledger_sha256'] and state['lease'] is None and not handoff['pending_trials']
    assert handoff['new_trials']==110 and handoff['next_round']==209 and handoff['plan_allocation']=={'engineering':92,'research':18}
    assert not handoff['deployment_allowed'] and handoff['confirmations_used']==0
    original=read_json(PREP/'lane-before.json')['state']; old=ledger.mandate(original)
    assert {k:v for k,v in state['trials'].items() if k!=TRIAL}==original['trials']
    assert {k:v for k,v in state['directions'].items() if k!=DIRECTION}==original['directions']
    for key in ['rounds','confirmations']: assert state[key]==original[key]
    assert state['exposures'][:-1]==original['exposures'] and state['exposures'][-1]['trial_id']==TRIAL
    assert state['versions'][:-2]==original['versions']
    mandate=deepcopy(ledger.mandate(state)); provider=read_json(OUT/'base-provider.json')
    assert mandate['constraints']['assets']==sorted(old['constraints']['assets']+['159930.SZ'])
    assert mandate['benchmarks']['deployed']==provider and mandate['qualification']['config']==provider['config']
    for key,amount in [('trials',1),('attempts',1),('data_calls',1),('seconds',0),('storage_bytes',read_json(PREP/'revision-preservation.json')['storage_increment'])]:
        assert mandate['budget'][key]-old['budget'][key]==amount
    mandate['constraints']['assets']=old['constraints']['assets']
    mandate['benchmarks']['deployed']['config']=old['benchmarks']['deployed']['config']
    mandate['benchmarks']['deployed']['entrypoint']=old['benchmarks']['deployed']['entrypoint']
    mandate['qualification']['config']=old['qualification']['config']
    for key in ['budget','plan_allocation','requirements_ref']: mandate[key]=old[key]
    assert mandate==old
    for key,amount in [('trials',1),('attempts',1),('data_calls',1)]: assert state['used'][key]-original['used'][key]==amount
    for key in ['seconds','storage_bytes']: assert abs(state['used'][key]-original['used'][key]-report['usage'][key])<1e-7
    trial=state['trials'][TRIAL]; assert trial['status']=='completed' and len(trial['attempts'])==1 and trial['outcome']['finding']==report['result']
    create=['powershell','-NoProfile','-File',str(ROOT/'tools/Manage-ResearchTemporary.ps1'),'-Action','Create','-Workspace',str(ROOT),'-Owner','source110-nas-restore']
    created=json.loads(subprocess.check_output(create,cwd=ROOT,encoding='utf-8-sig')); temp=Path(created['root'])
    assert temp.resolve().is_relative_to(ROOT/'artifacts'); write_json(AUDIT/'temporary-created.json',created)
    bundles=[]
    for directory in [DISCOVERY,PREP,OUT]:
        sha=file_hash(directory/'artifact_bundle.json'); manifest=read_json(store.resolve(sha))['files']; dest=temp/directory.name
        receipt=store.restore_tree(sha,dest)
        for name,obj in manifest.items(): assert file_hash(dest/name)==obj['sha256']==file_hash(directory/name)
        bundles.append({'directory':directory.name,'sha256':sha,'restored_members':receipt['files']})
        print(json.dumps({'restored':directory.name,'members':receipt['files']}),flush=True)
    recovered=temp/OUT.name; inputs=verify_inputs(recovered); accounts=verify_accounts(recovered)
    assert len(accounts)==6 and sum(r['tables_equal'] for r in accounts)==42
    for path in CODE: assert file_hash(path)==trial['source_contract']['code_refs'][path.name]['sha256']==file_hash(recovered/path.name)
    assert file_hash(__file__)==report['result']['review_code_ref']['sha256']==file_hash(recovered/Path(__file__).name)
    assert file_hash(recovered/'verify-rights.py')==read_json(recovered/'rights-review.json')['verification_code_ref']['sha256']
    write_json(AUDIT/'recovery-validation.json',{'bundles':bundles,'restored_members':sum(r['restored_members'] for r in bundles),
        'inputs':inputs,'accounts':accounts,'native_tables_equal':42,'old109plans108attempts_and_science_preserved':True,
        'all_failures_preserved':True,'central_sha256':before['sha256']})
    clean=create.copy(); clean[clean.index('Create')]='Clean'; clean.extend(['-Root',str(temp),'-Verified'])
    cleanup=json.loads(subprocess.check_output(clean,cwd=ROOT,encoding='utf-8-sig')); assert cleanup['status']=='cleaned' and not temp.exists()
    write_json(AUDIT/'temporary-cleanup.json',cleanup)
    checks=project_check(AUDIT/'project',PROJECT)
    diff=subprocess.run(['git','diff','--check'],cwd=ROOT,capture_output=True,text=True); assert diff.returncode==0
    write_json(AUDIT/'project-validation.json',{'files':checks,'git_diff_check':True,'evaluator_changed':False,'candidate_accounts':0})
    assert ledger.status()==before; bundle=store.freeze_tree(AUDIT)
    result={'source_ref':report['evidence_ref'],'audit_ref':bundle,'verified_members':sum(r['restored_members'] for r in bundles),
        'ledger_sha256':before['sha256'],'temporary_restore_cleaned':True,'old43assets_and_science_preserved':True,
        'current_carriers':44,'native_tables_equal':42,'source_ready_for_development':True,'candidate_designed':False,'deployment_qualified':False}
    path=ROOT/'reports/aer-energy-annual-review.json'; write_json(path,result)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==result
    print(json.dumps(result,ensure_ascii=False),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('action',choices=['finding','audit'])
    {'finding':finding,'audit':audit}[ap.parse_args().action]()
