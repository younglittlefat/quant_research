"""Verify issuer action records while preserving the failed annual-source gate."""
from copy import deepcopy
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
import argparse
import json
import re
import shutil
import subprocess
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_energy_action_input import ROOT, OUT, PREP, DISCOVERY, TRIAL, DIRECTION, CODE
from aer_fed_balance_review import project_check
from aer_treasury_calendar_source import ref

AUDIT=ROOT/'artifacts/aer-energy-action-review-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-energy-action-input.md',
    'tools/aer_energy_action_input.py','tools/aer_energy_action_review.py','tools/aer_energy_input_market.py',
    'reports/aer-energy-action-input.json','reports/aer-energy-action-review.md']


class RecordTables(HTMLParser):
    def __init__(self):
        super().__init__(); self.divs=[]; self.current=None; self.tables=[]; self.script=False; self.scripts=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='div': self.divs.append(attrs.get('id'))
        if tag=='script': self.script=True; self.scripts.append('')
        if tag=='table': self.current={'ancestors':self.divs.copy(),'text':[],'controls':[],'rows':0}
        if self.current is not None:
            if tag in ['input','select','button','a','script']: self.current['controls'].append(tag)
            if tag=='tr': self.current['rows']+=1
    def handle_endtag(self,tag):
        if tag=='div' and self.divs: self.divs.pop()
        if tag=='script': self.script=False
        if tag=='table' and self.current is not None:
            self.current['text']=' '.join(self.current['text']); self.tables.append(self.current); self.current=None
    def handle_data(self,data):
        if self.script: self.scripts[-1]+=data
        elif self.current is not None and data.strip(): self.current['text'].append(data.strip())


def verify(root):
    page=root/'documents/issuer-action-records.html'; raw=page.read_bytes(); text=raw.decode('gb18030')
    assert '汇添富中证能源' in text and '159930' in text and '2026-09-11' in text
    parser=RecordTables(); parser.feed(text)
    actions=[r for r in parser.tables if '暂无分红记录！' in r['text'] or '暂无拆分记录！' in r['text']]
    assert len(actions)==2 and not any(r['controls'] for r in actions)
    assert 'mfnd2' in actions[0]['ancestors'] and 'splitfnd2' in actions[1]['ancestors']
    assert all('rigInfo' not in r['ancestors'] for r in actions)
    active='\n'.join(parser.scripts)
    assert 'mfnd2' not in active and 'splitfnd2' not in active
    assert "divId:'rigInfo'" in active and 'AjaxFundTotalNav&fundid=159930' in active
    assert actions[0]['rows']==3 and actions[1]['rows']==2
    assert not any(re.search(r'20\d{2}[-年/]',r['text']) for r in actions)
    assert '分红年度 权益登记日 除息日 红利发放日' in actions[0]['text']
    assert '拆分日期 拆分前净值 拆分后净值 拆分比例' in actions[1]['text']
    daily=pd.read_parquet(root/'source107/provider/00-fund_daily.parquet').sort_values('trade_date').reset_index(drop=True)
    adj=pd.read_parquet(root/'source107/provider/01-fund_adj.parquet').sort_values('trade_date').reset_index(drop=True)
    assert len(daily)==len(adj)==1222 and daily.trade_date.equals(adj.trade_date) and adj.adj_factor.eq(1).all()
    assert np.isfinite(daily[['open','high','low','close','pre_close','vol','amount']].to_numpy()).all() and daily.vol.gt(0).all()
    for i in range(1,len(daily)): assert Decimal(str(daily.close.iloc[i-1]))==Decimal(str(daily.pre_close.iloc[i]))
    assert pd.read_parquet(root/'source107/provider/02-fund_div.parquet').empty
    capture=read_json(root/'capture.json'); assert capture['calls']==2 and len(capture['requests'])==2
    first,second=capture['requests']
    assert first['status']=='received' and first['sha256']==file_hash(page) and first['bytes']==120446
    assert second['id']=='annual2023' and second['status']=='unavailable' and second['error_type']=='EvidenceError'
    assert second['http_status']==200 and second['bytes']==987 and not (root/'documents/annual2023.pdf').exists()
    return {'issuer_records_ref':ref(page),'actual_tables':actions,'visible_nav_date':'2026-09-11',
        'explicit_zero_cash_and_split_records_verified':True,'source_encoding':'gb18030',
        'action_tables_outside_NAV_ajax_container':True,'active_inline_scripts_do_not_load_action_tables':True,
        'external_scripts_not_fetched':True,'new_pdf_received':False,'daily_rows_reused':1222,'seams_verified':1221,
        'retained_window_rights_and_index_identity_ready':False,'issuer_approval_date_still_unknown':True,
        'annual2023_transport_failure':second,'rejected_body_bytes_retained':False}


def finding():
    assert not (OUT/'review.json').exists(); rights=verify(OUT)
    assert not any((OUT/name).exists() for name in ['market','snapshot44','run','accounts.json'])
    for path in CODE: assert file_hash(path)==read_json(OUT/'plan.json')['source_contract']['code_refs'][path.name]['sha256']
    write_json(OUT/'rights-review.json',rights)
    result={'status':'inconclusive','execution_status':'explicit_issuer_records_verified_annual_source_failed',
        'source_ready_for_development':False,'candidate_designed':False,'candidate_returns':None,'carriers':43,
        'native_tables_equal':0,'native_Base_accounts':0,'new_requests':2,'new_provider_calls':0,
        'explicit_zero_cash_and_split_records_verified':True,'new_pdf_received':False,'raw_daily_rows_reused':1222,
        'issuer_approval_date_certified':False,'deployment_qualified':False,
        'observed':'发行人159930净值页原始HTML含两张独立行动表，明确暂无分红／拆分记录；NAV日期为20260911。记录表在NAV异步区域之外，无表内日期筛选／分页，活动内联脚本不加载这两表。原1222日数值与1221衔接仍一致。2023年报镜像请求HTTP200、987字节，未通过完整PDF检查。',
        'explanation':'明确发行人行动记录已取得，但109预注册还要求2023年报实收基金表，实际传输未形成完整PDF，因此停止44载体账户。错误响应正文未被既有采集器保存，不能猜测其为验证码或真实文件缺失。保留现有HTTP／长度／错误回执及零记录原件，不重复请求或缩减前置条件。',
        'failure_boundary':'来源传输失败不计策略负结果。现有明确零记录支持保留来源判断，不能认证历史首发或未知批准日；未运行六Base账户／42表，不修订当前43载体，不设计A209。',
        'next_action':'复用109发行人零记录HTML及107／108原件；定位2023年报发行人可见下载入口或有证据支持的传输修复，先同账本有界登记并保存拒收正文以便诊断。取得原2023年报后，仍完成原窗口权益与44载体六账户／42表对账。',
        'reopen_condition':'2023年报实际可校验原文或具体可验证传输修复；不能重复无变化请求或只凭搜索摘要放行。',
        'memory_application':read_json(DISCOVERY/'discovery.json')['memory_application'],
        'all_old_trials_and_failures_preserved':True,'incidental_nav_and_fund_yield_seen_not_used':True,
        'new_unseen_sample_claimed':False,'review_code_ref':ref(__file__)}
    shutil.copyfile(__file__,OUT/Path(__file__).name); write_json(OUT/'review.json',result)
    print(json.dumps(result,ensure_ascii=False),flush=True)


def audit():
    assert not AUDIT.exists(); AUDIT.mkdir()
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; handoff=ledger.handoff(compact=True)
    report=read_json(ROOT/'reports/aer-energy-action-input.json'); original=read_json(PREP/'lane-before.json')['state']
    assert before['sha256']==report['handoff']['ledger_sha256'] and state['lease'] is None and not handoff['pending_trials']
    assert handoff['new_trials']==109 and handoff['next_round']==209 and not handoff['deployment_allowed']
    assert handoff['plan_allocation']=={'engineering':91,'research':18}
    assert {k:v for k,v in state['trials'].items() if k!=TRIAL}==original['trials']
    assert {k:v for k,v in state['directions'].items() if k!=DIRECTION}==original['directions']
    for key in ['rounds','confirmations']: assert state[key]==original[key]
    assert state['exposures'][:-1]==original['exposures'] and state['exposures'][-1]['trial_id']==TRIAL
    assert state['versions'][:-1]==original['versions']
    old=ledger.mandate(original); mandate=deepcopy(ledger.mandate(state)); delta=read_json(PREP/'revision-preservation.json')['storage_increment']
    for key,amount in [('trials',1),('attempts',1),('data_calls',2),('seconds',0),('storage_bytes',delta)]:
        assert mandate['budget'][key]-old['budget'][key]==amount
    for key in ['budget','plan_allocation','requirements_ref']: mandate[key]=old[key]
    assert mandate==old and len(mandate['constraints']['assets'])==43
    for key,amount in [('trials',1),('attempts',1),('data_calls',2)]: assert state['used'][key]-original['used'][key]==amount
    for key in ['seconds','storage_bytes']: assert abs(state['used'][key]-original['used'][key]-report['usage'][key])<1e-7
    trial=state['trials'][TRIAL]; assert trial['status']=='completed' and len(trial['attempts'])==1 and trial['outcome']['finding']==report['result']
    create=['powershell','-NoProfile','-File',str(ROOT/'tools/Manage-ResearchTemporary.ps1'),'-Action','Create','-Workspace',str(ROOT),'-Owner','source109-nas-restore']
    created=json.loads(subprocess.check_output(create,cwd=ROOT,encoding='utf-8-sig')); temp=Path(created['root'])
    assert temp.resolve().is_relative_to(ROOT/'artifacts'); write_json(AUDIT/'temporary-created.json',created)
    bundles=[]
    for directory in [DISCOVERY,PREP,OUT]:
        sha=file_hash(directory/'artifact_bundle.json'); manifest=read_json(store.resolve(sha))['files']; dest=temp/directory.name
        receipt=store.restore_tree(sha,dest)
        for name,obj in manifest.items(): assert file_hash(dest/name)==obj['sha256']==file_hash(directory/name)
        bundles.append({'directory':directory.name,'sha256':sha,'restored_members':receipt['files']})
    recovered=temp/OUT.name; independent=verify(recovered)
    original_rights=read_json(recovered/'rights-review.json'); independent['issuer_records_ref']=original_rights['issuer_records_ref']
    assert independent==original_rights
    for path in CODE: assert file_hash(path)==trial['source_contract']['code_refs'][path.name]['sha256']==file_hash(recovered/path.name)
    assert file_hash(__file__)==report['result']['review_code_ref']['sha256']==file_hash(recovered/Path(__file__).name)
    write_json(AUDIT/'recovery-validation.json',{'bundles':bundles,'restored_members':sum(r['restored_members'] for r in bundles),
        'two_action_tables_independently_reparsed':True,'daily_rows':1222,'seams':1221,
        'old108plans107attempts_and_science_preserved':True,'all_failures_preserved':True,'central_sha256':before['sha256']})
    clean=create.copy(); clean[clean.index('Create')]='Clean'; clean.extend(['-Root',str(temp),'-Verified'])
    cleanup=json.loads(subprocess.check_output(clean,cwd=ROOT,encoding='utf-8-sig')); assert cleanup['status']=='cleaned' and not temp.exists()
    write_json(AUDIT/'temporary-cleanup.json',cleanup)
    checks=project_check(AUDIT/'project',PROJECT)
    diff=subprocess.run(['git','diff','--check'],cwd=ROOT,capture_output=True,text=True); assert diff.returncode==0
    write_json(AUDIT/'project-validation.json',{'files':checks,'git_diff_check':True,'evaluator_changed':False,'new_accounts':0})
    assert ledger.status()==before; bundle=store.freeze_tree(AUDIT)
    result={'source_ref':report['evidence_ref'],'audit_ref':bundle,'verified_members':sum(r['restored_members'] for r in bundles),
        'ledger_sha256':before['sha256'],'temporary_restore_cleaned':True,'current43assets_and_science_preserved':True,
        'source_ready_for_development':False,'candidate_designed':False,'deployment_qualified':False}
    path=ROOT/'reports/aer-energy-action-review.json'; write_json(path,result)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==result
    print(json.dumps(result,ensure_ascii=False),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('action',choices=['finding','audit'])
    {'finding':finding,'audit':audit}[ap.parse_args().action]()
