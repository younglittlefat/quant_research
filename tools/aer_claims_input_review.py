"""Audit source93 complete conditional inputs and retained scientific boundaries."""
from copy import deepcopy
from pathlib import Path
import argparse,ast,json,subprocess
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'artifacts/aer-claims-input-review-v1'
TRIAL='AER-CLAIMS-INPUT-93'


def main():
    assert not OUT.exists()
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); store=CentralStore()
    current=ledger.status(); before=read_json(ROOT/'artifacts/aer-claims-input-preparation-v1/lane-before.json')
    a=before['state']; b=current['state']; report=read_json(ROOT/'reports/aer-claims-input.json')
    assert current['sha256']==report['handoff']['ledger_sha256'] and b['trials'][TRIAL]['status']=='completed'
    assert b['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert len(a['trials'])==92 and set(b['trials'])==set(a['trials'])|{TRIAL}
    for trial in a['trials']: assert b['trials'][trial]==a['trials'][trial]
    for field in ['confirmations','rounds']: assert b[field]==a[field]
    assert b['exposures'][:-1]==a['exposures'] and b['exposures'][-1]['trial_id']==TRIAL
    assert b['versions'][:-1]==a['versions']
    old=deepcopy(ledger.mandate(a)); actual=deepcopy(ledger.mandate(b)); restored=deepcopy(actual)
    for field in ['budget','plan_allocation','requirements_ref']: restored[field]=old[field]
    assert restored==old
    assert {f:actual['budget'][f]-old['budget'][f] for f in ['trials','attempts','data_calls','storage_bytes']}=={'trials':1,'attempts':1,'data_calls':0,'storage_bytes':134217728}
    assert actual['budget']['seconds']==old['budget']['seconds'] and actual['plan_allocation']=={'engineering':76,'research':17}
    assert {f:b['used'][f]-a['used'][f] for f in ['trials','attempts','data_calls']}=={'trials':1,'attempts':1,'data_calls':0}
    assert b['trials'][TRIAL]['outcome']['finding']==report['result'] and report['result']['source_ready_for_development']
    assert b['trials'][TRIAL]['diagnostic_code_ref']['sha256']==file_hash(ROOT/'tools/aer_claims_input.py')
    OUT.mkdir(); verified=[]
    for folder in ['aer-claims-input-preparation-v1','aer-claims-input-v1']:
        root=ROOT/'artifacts'/folder; bundle=ref(root/'artifact_bundle.json')
        assert store.resolve(bundle['sha256']).read_bytes()==(root/'artifact_bundle.json').read_bytes()
        for name,item in read_json(root/'artifact_bundle.json')['files'].items():
            local=root/name; archived=store.resolve(item['sha256'])
            assert file_hash(local)==item['sha256'] and archived.read_bytes()==local.read_bytes()
            verified.append({'bundle':bundle['sha256'],'name':name,'sha256':item['sha256'],'actual_nas_bytes_equal':True})
            if len(verified)%200==0: print(json.dumps({'actual_nas_members_verified':len(verified)}),flush=True)
    source=ROOT/'artifacts/aer-claims-input-v1'; plan=read_json(source/'plan.json')
    item=plan['source_contract']['daily_validator_ref']; assert file_hash(item['path'])==item['sha256']
    assert (source/Path(item['path']).name).read_bytes()==Path(item['path']).read_bytes()
    daily=pd.read_parquet(source/'daily-original-fields.parquet'); selection=pd.read_parquet(source/'independent-daily-selection.parquet')
    assert len(daily)==1222 and daily.trade_date.equals(selection.trade_date)
    assert daily.source_sha256.equals(selection.source_sha256) and daily.source_available.equals(selection.source_available)
    fields=[c for c in daily if c.endswith(('_current','_prior','_change'))]; assert len(fields)==24
    assert np.isfinite(daily.loc[daily.source_available,fields].to_numpy(float)).all()
    assert daily.loc[~daily.source_available,fields].isna().to_numpy().all()
    assert int(daily.source_available.sum())==1197 and int((~daily.source_available).sum())==25
    write_json(OUT/'central-before-review.json',current); write_json(OUT/'nas-readback.json',{'members':verified,'count':len(verified)})
    audit={'old_trials_exactly_preserved':92,'old_science_rounds_confirmation_and_exposure_prefix_preserved':True,
        'new_engineering_plans':1,'new_attempts':1,'new_http_requests':0,'storage_ceiling_increment':134217728,
        'actual_nas_members_verified':len(verified),'source91_and92_original_failures_unchanged':True,
        'complete_conditional_daily_inputs_qualified':True,'daily_rows':1222,'field_states':29328,'explicit_source_missing_days':25,
        'candidate_accounts':0,'candidate_full_return':None,'next_round':208,'deployment_allowed':False}
    write_json(OUT/'audit.json',audit); bundle=store.freeze_tree(OUT)
    reflection=deepcopy(b['trials'][TRIAL]['reflection']); reflection['input93_admin_review']={**audit,'evidence_ref':bundle}
    ledger.reflect({'trial_id':TRIAL,**reflection,'learning_refs':[bundle]})
    handoff=ledger.handoff(compact=True); report.update(admin_review_ref=bundle,audit=audit,handoff=handoff)
    write_json(ROOT/'reports/aer-claims-input.json',report)
    text='''# 失业保险完整条件输入复盘（93）

**完整条件开发输入已通过，尚未设计 A208，也未授予部署资格。** 282 份原周报的 24 个字段经原表独立读取，共核对 6,768 格；全部 1,222 个 Base 日期的 29,328 格数值或缺失状态与独立选择一致，846 个公布边界前／当时／之后检查通过。1,197 日有可用原值；2025-10-17—11-20 的 25 个交易日因已证实七周停刊而超龄，600 格保持缺失，未来候选须回到原 Base。

沿用各份原页日期次日 00:00 America/New_York 的条件可用边界和中国 23:59 截止，最大年龄 21 日。原文件中的当前、前期、变化量各自保留，不用后一期或现行修订数据库改写。时间缓冲与当前保留版本可回放不证明真实历史首发传输；原页及元数据证据和这一限制始终分开。

本项修复 92 号过严的组件观察要求。43 载体的 52,546 格标记全部由实际成交量和经济收益重算并与旧 31 号一致：八个首日收益例外、三个有来源的零成交量例外均保留，零成交量仍禁止成交。全部 Base 目标逐格相同，539 个快照成员完整，六项实际权限回执均在 8000 积分以内。未填写不可用收益、未修改估值或制造开盘价。

本项从 NAS 复制实际消费的 902 个成员、200,110,188 字节，随后回读全部新准备及来源包成员。原 PDF 的全量解析与旧 263 份一致性由 92 号证据提供，本项重新读取全部 282 份必要页文本和完整市场，不重复声称又解析了原 PDF。旧 91 号解析失败、92 号日度断言失败、所有旧试验、消耗、曝光、确认及科学门槛逐项保留。

按事前资源合同增加一项工程计划、一次尝试和 128 MiB 空间上限，零新增网络请求；中心累计 93 项／92 次，工程 76／研究 17，无 lease 或待执行。下一步先核对最新劳动力机制历史，再冻结一个独立经济研究及其控制。来源齐全不保证有收益；原 5 万元、整手、最低佣金、风险限制、1pp／80% 功效、未来确认和晋级要求均不变。完整候选评价 0、未来确认 0／2、部署 0。
'''
    (ROOT/'reports/aer-claims-input-review.md').write_text(text,encoding='utf-8')
    paragraph='2026-09-12 后续：93 号完成失业保险1222日／29328格条件输入、6768格原表独立核对及846个时钟边界；25个停刊超龄交易日明确缺失。Base目标、首日及零量禁交易语义不变，旧91／92失败保留。数据已准入条件开发，无A208／部署认证；中心93计划／92尝试、工程76／研究17，无lease／待执行，见[完整输入复盘](reports/aer-claims-input-review.md)。\n\n'
    for relative in ['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md']:
        path=ROOT/relative; data=path.read_bytes(); assert '93 号完成失业保险'.encode('utf-8') not in data
        addition=paragraph.replace('(reports/','(../reports/') if relative.startswith('docs/') else paragraph
        pos=data.find(b'\n')+1; path.write_bytes(data[:pos]+b'\n'+addition.encode('utf-8')+data[pos:])
    for relative in ['reports/aer-claims-input.json','reports/aer-claims-input-review.md']:
        obj=store.stage_object(ROOT/relative); store.register_objects([obj]); assert store.resolve(obj['sha256']).read_bytes()==(ROOT/relative).read_bytes()
    record={'source_trial':TRIAL,'evidence_ref':report['evidence_ref'],'admin_review_ref':bundle,
        'ledger_sha256':handoff['ledger_sha256'],'qualification':'conditional_development_ready','next_action':report['result']['next_action']}
    revision=store.seed('history_review','adaptive_etf_rotation/claims-input-v1',record)
    assert store.get('history_review','adaptive_etf_rotation/claims-input-v1')==(record,revision)
    assert ledger.status()['state']['trials'][TRIAL]['outcome']==b['trials'][TRIAL]['outcome']
    print(json.dumps({'audit':audit,'review_ref':bundle,'handoff':handoff},ensure_ascii=False))


def final_checks():
    out=ROOT/'artifacts/aer-claims-input-final-checks-v1'; assert not out.exists(); out.mkdir()
    names=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-claims-input.md',
        'tools/aer_claims_input.py','tools/aer_claims_input_daily.py','tools/aer_claims_input_review.py',
        'reports/aer-claims-input.json','reports/aer-claims-input-review.md']
    checks=[]
    for name in names:
        path=ROOT/name; text=path.read_text(encoding='utf-8'); assert '\ufffd' not in text and '\x00' not in text
        if path.suffix=='.py': ast.parse(text)
        if path.suffix=='.json': json.loads(text)
        checks.append({'name':name,'sha256':file_hash(path),'text_and_syntax_valid':True})
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); current=ledger.status(); report=read_json(ROOT/'reports/aer-claims-input.json')
    assert current['sha256']==report['handoff']['ledger_sha256'] and current['state']['lease'] is None
    assert not ledger.handoff(compact=True)['pending_trials'] and report['result']['source_ready_for_development']
    write_json(out/'checks.json',{'files':checks,'git_diff_check':'passed','ledger_sha256':current['sha256'],
        'new_temp_test_directories':0,'source_conditional_development_ready':True,'candidate_designed':False})
    store=CentralStore(); bundle=store.freeze_tree(out); assert ledger.status()==current
    print(json.dumps({'files_checked':len(checks),'final_checks_ref':bundle,'ledger_unchanged':True}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--final-checks',action='store_true'); args=parser.parse_args()
    (final_checks if args.final_checks else main)()
