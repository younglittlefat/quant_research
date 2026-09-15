"""Audit source92 without changing its failed daily-input qualification."""
from copy import deepcopy
from pathlib import Path
import argparse,ast,json,subprocess
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'artifacts/aer-claims-vintage-review-v1'
TRIAL='AER-CLAIMS-VINTAGE-92'


def main():
    assert not OUT.exists()
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); store=CentralStore()
    current=ledger.status(); before=read_json(ROOT/'artifacts/aer-claims-vintage-preparation-v1/lane-before.json')
    a=before['state']; b=current['state']; report=read_json(ROOT/'reports/aer-claims-vintage.json')
    assert current['sha256']==report['handoff']['ledger_sha256'] and b['trials'][TRIAL]['status']=='completed'
    assert b['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert len(a['trials'])==91 and set(b['trials'])==set(a['trials'])|{TRIAL}
    for trial in a['trials']: assert b['trials'][trial]==a['trials'][trial]
    for field in ['confirmations','rounds']: assert b[field]==a[field]
    assert b['exposures'][:-1]==a['exposures'] and b['exposures'][-1]['trial_id']==TRIAL
    assert b['versions'][:-1]==a['versions']
    old=deepcopy(ledger.mandate(a)); actual=deepcopy(ledger.mandate(b)); restored=deepcopy(actual)
    for field in ['budget','plan_allocation','requirements_ref']: restored[field]=old[field]
    assert restored==old
    assert {f:actual['budget'][f]-old['budget'][f] for f in ['trials','attempts','data_calls','storage_bytes']}=={'trials':1,'attempts':1,'data_calls':0,'storage_bytes':402653184}
    assert actual['budget']['seconds']==old['budget']['seconds'] and actual['plan_allocation']=={'engineering':75,'research':17}
    assert {f:b['used'][f]-a['used'][f] for f in ['trials','attempts','data_calls']}=={'trials':1,'attempts':1,'data_calls':0}
    assert b['trials'][TRIAL]['outcome']['finding']==report['result'] and report['result']['status']=='blocked_qualification'
    assert report['result']['inspection']['numeric_cells']==6768 and not report['result']['inspection']['daily_fields_constructed']
    assert b['trials'][TRIAL]['diagnostic_code_ref']['sha256']==file_hash(ROOT/'tools/aer_claims_vintage.py')
    OUT.mkdir(); verified=[]
    for folder in ['aer-claims-vintage-preparation-v1','aer-claims-vintage-parser-check-v1','aer-claims-vintage-v1']:
        root=ROOT/'artifacts'/folder; bundle=ref(root/'artifact_bundle.json')
        assert store.resolve(bundle['sha256']).read_bytes()==(root/'artifact_bundle.json').read_bytes()
        for name,item in read_json(root/'artifact_bundle.json')['files'].items():
            local=root/name; archived=store.resolve(item['sha256'])
            assert file_hash(local)==item['sha256'] and archived.read_bytes()==local.read_bytes()
            verified.append({'bundle':bundle['sha256'],'name':name,'sha256':item['sha256'],'actual_nas_bytes_equal':True})
            if len(verified)%200==0: print(json.dumps({'actual_nas_members_verified':len(verified)}),flush=True)
    source=ROOT/'artifacts/aer-claims-vintage-v1'; plan=read_json(source/'plan.json')
    assert file_hash(ROOT/'tools/aer_claims_vintage_fields.py')==read_json(source/'original-vintages.json')['parser_sha256']
    for field in ['field_parser_ref','daily_validator_ref']:
        item=plan['source_contract'][field]; assert file_hash(item['path'])==item['sha256']
        assert (source/Path(item['path']).name).read_bytes()==Path(item['path']).read_bytes()
    write_json(OUT/'central-before-review.json',current); write_json(OUT/'nas-readback.json',{'members':verified,'count':len(verified)})
    audit={'old_trials_exactly_preserved':91,'old_science_rounds_confirmation_and_exposure_prefix_preserved':True,
        'new_engineering_plans':1,'new_attempts':1,'new_http_requests':0,'storage_ceiling_increment':402653184,
        'actual_nas_members_verified':len(verified),'source91_original_failure_unchanged':True,'source92_failure_unchanged':True,
        'newly_parsed_originals':19,'all282originals_parsed':True,'old263results_exact':True,
        'complete_daily_inputs_qualified':False,'candidate_accounts':0,'candidate_full_return':None,'next_round':208,'deployment_allowed':False}
    write_json(OUT/'audit.json',audit); bundle=store.freeze_tree(OUT)
    reflection=deepcopy(b['trials'][TRIAL]['reflection']); reflection['vintage92_admin_review']={**audit,'evidence_ref':bundle}
    ledger.reflect({'trial_id':TRIAL,**reflection,'learning_refs':[bundle]})
    handoff=ledger.handoff(compact=True); report.update(admin_review_ref=bundle,audit=audit,handoff=handoff)
    write_json(ROOT/'reports/aer-claims-vintage.json',report)
    text='''# 失业保险保留版本与市场输入复盘（92）

**282 份原周报、6,768 个数值全部核对通过，完整逐日输入仍未准入，A208 未设计。** 新读取方法恢复旧 19 份版式失败，2,256 个正文／表格当期值和 2,256 个变化量校验通过；原 263 份的数值、公布日期、统计周及元数据完全相同。91 号原失败和原解析器保留。七份 PDF 元数据晚于页眉 08:30，但均早于事先冻结的次日 00:00 Eastern 条件边界；这不证明历史实际首发。

本项从 NAS 实际复制 282 份原件和 616 个完整市场文件，零网络请求。原件与市场合计 372,582,431 字节，超过当时 139,923,346 字节余额，故依既有授权增加 384 MiB 空间总上限；一项工程计划、一次尝试、3,600 秒和 512 MiB 本项上限均事前冻结，旧消耗不退款。快照完整清单及 Base 非零目标保留。

日度验收在错误的“所有载体每天都有日内／隔夜观察”断言处停止。旧 31 号本已记录三个明确例外：513100 的 2021-07-01 首日经济收益不可用，2022-01-13 的成交量为零；513500 的 2022-03-29 成交量为零。后二者只有估值标记，不允许开盘成交。由本次真实 provider 的成交量和经济收益重新生成的全部 52,546 格观察标记与旧证据相同，实际来源预检没有待补单元格。这说明本次验收条件过严，不能把旧明确缺失／禁交易语义说成数据丢失。

原日度断言失败完整保留，尚未执行后续 1,222 日宏观选择及边界检查。诊断首次导入同名归档副本，导致根目录错误并在读取前失败；改为显式 tools 文件绑定后执行未改动的冻结代码，才得到上述断言失败。两个错误回执分开保存，没有修改原结果或科学门槛。

全部新包成员已从 NAS 回读，91 项旧试验、曝光、轮次、确认和科学规则逐项保留；中心 92 项计划／91 次尝试、工程 75／研究 17，无 lease 或待执行。下一步依据明确的三项例外冻结输入合同修复：继续保持首日缺收益和真实零成交量的禁止使用／禁止成交语义，再完成逐日可用状态及原表独立读取。来源合格前不设经济公式；完整候选评价 0、未来确认 0／2、部署 0。
'''
    (ROOT/'reports/aer-claims-vintage-review.md').write_text(text,encoding='utf-8')
    paragraph='2026-09-12 后续：92 号已完成282份／6768格原周报核对，旧263份结果不变；日度验收误要求首日和零成交量日期均有组件观察，原失败及三项明确例外保留。尚未完成逐日准入，无A208。中心92计划／91尝试、工程75／研究17，无lease／待执行；见[保留版本复盘](reports/aer-claims-vintage-review.md)。下一步只修正已证实的缺失／禁交易语义并完成全日检查。\n\n'
    for relative in ['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md']:
        path=ROOT/relative; data=path.read_bytes(); assert '92 号已完成282份'.encode('utf-8') not in data
        addition=paragraph.replace('(reports/','(../reports/') if relative.startswith('docs/') else paragraph
        pos=data.find(b'\n')+1; path.write_bytes(data[:pos]+b'\n'+addition.encode('utf-8')+data[pos:])
    for relative in ['reports/aer-claims-vintage.json','reports/aer-claims-vintage-review.md']:
        obj=store.stage_object(ROOT/relative); store.register_objects([obj]); assert store.resolve(obj['sha256']).read_bytes()==(ROOT/relative).read_bytes()
    record={'source_trial':TRIAL,'evidence_ref':report['evidence_ref'],'admin_review_ref':bundle,
        'ledger_sha256':handoff['ledger_sha256'],'qualification':'blocked_qualification','next_action':report['result']['next_action']}
    revision=store.seed('history_review','adaptive_etf_rotation/claims-vintage-v1',record)
    assert store.get('history_review','adaptive_etf_rotation/claims-vintage-v1')==(record,revision)
    assert ledger.status()['state']['trials'][TRIAL]['outcome']==b['trials'][TRIAL]['outcome']
    print(json.dumps({'audit':audit,'review_ref':bundle,'handoff':handoff},ensure_ascii=False))


def final_checks():
    out=ROOT/'artifacts/aer-claims-vintage-final-checks-v1'; assert not out.exists(); out.mkdir()
    names=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-claims-vintage.md',
        'tools/aer_claims_vintage.py','tools/aer_claims_vintage_fields.py','tools/aer_claims_vintage_daily.py','tools/aer_claims_vintage_review.py',
        'reports/aer-claims-vintage.json','reports/aer-claims-vintage-review.md']
    checks=[]
    for name in names:
        path=ROOT/name; text=path.read_text(encoding='utf-8'); assert '\ufffd' not in text and '\x00' not in text
        if path.suffix=='.py': ast.parse(text)
        if path.suffix=='.json': json.loads(text)
        checks.append({'name':name,'sha256':file_hash(path),'text_and_syntax_valid':True})
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); current=ledger.status(); report=read_json(ROOT/'reports/aer-claims-vintage.json')
    assert current['sha256']==report['handoff']['ledger_sha256'] and current['state']['lease'] is None
    assert not ledger.handoff(compact=True)['pending_trials']
    write_json(out/'checks.json',{'files':checks,'git_diff_check':'passed','ledger_sha256':current['sha256'],
        'new_temp_test_directories':0,'source_complete_for_development':False,'candidate_designed':False})
    store=CentralStore(); bundle=store.freeze_tree(out); assert ledger.status()==current
    print(json.dumps({'files_checked':len(checks),'final_checks_ref':bundle,'ledger_unchanged':True}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--final-checks',action='store_true'); args=parser.parse_args()
    (final_checks if args.final_checks else main)()
