"""Audit source91's original failed field qualification and actual NAS evidence."""
from copy import deepcopy
from pathlib import Path
import argparse
import ast
import json
import subprocess
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-claims-history-review-v1'
TRIAL='AER-CLAIMS-HISTORY-91'


def main():
    assert not OUT.exists()
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); store=CentralStore()
    current=ledger.status(); before=read_json(ROOT/'artifacts/aer-claims-history-preparation-v1/lane-before.json')
    a=before['state']; b=current['state']; report=read_json(ROOT/'reports/aer-claims-history.json')
    assert current['sha256']==report['handoff']['ledger_sha256']
    assert b['trials'][TRIAL]['status']=='completed' and b['lease'] is None
    assert not ledger.handoff(compact=True)['pending_trials']
    assert len(a['trials'])==90 and set(b['trials'])==set(a['trials'])|{TRIAL}
    for trial in a['trials']: assert b['trials'][trial]==a['trials'][trial]
    for field in ['confirmations','rounds']: assert b[field]==a[field]
    assert b['exposures'][:-1]==a['exposures']
    assert b['exposures'][-1]=={'start':'2021-07-01','end':'2026-07-16','reason':'planned diagnostic','trial_id':TRIAL}
    assert b['versions'][:-1]==a['versions']
    old=deepcopy(ledger.mandate(a)); actual=deepcopy(ledger.mandate(b)); restored=deepcopy(actual)
    for field in ['budget','plan_allocation','requirements_ref']: restored[field]=old[field]
    assert restored==old
    assert {f:actual['budget'][f]-old['budget'][f] for f in ['trials','attempts','data_calls']}=={'trials':1,'attempts':1,'data_calls':278}
    for field in ['seconds','storage_bytes']: assert actual['budget'][field]==old['budget'][field]
    assert actual['plan_allocation']=={'engineering':74,'research':17}
    assert {f:b['used'][f]-a['used'][f] for f in ['trials','attempts','data_calls']}=={'trials':1,'attempts':1,'data_calls':279}
    assert b['trials'][TRIAL]['outcome']['finding']==report['result']
    assert report['result']['status']=='blocked_qualification' and report['result']['inspection']['failed_originals']==19
    assert b['trials'][TRIAL]['diagnostic_code_ref']['sha256']==file_hash(ROOT/'tools/aer_claims_history.py')
    OUT.mkdir(); verified=[]
    for folder in ['aer-claims-history-preparation-v1','aer-claims-history-parser-check-v1','aer-claims-history-v1']:
        root=ROOT/'artifacts'/folder; bundle=ref(root/'artifact_bundle.json')
        assert store.resolve(bundle['sha256']).read_bytes()==(root/'artifact_bundle.json').read_bytes()
        for name,item in read_json(root/'artifact_bundle.json')['files'].items():
            local=root/name; archived=store.resolve(item['sha256'])
            assert file_hash(local)==item['sha256'] and archived.read_bytes()==local.read_bytes()
            verified.append({'bundle':bundle['sha256'],'name':name,'sha256':item['sha256'],'actual_nas_bytes_equal':True})
            if len(verified)%100==0: print(json.dumps({'actual_nas_members_verified':len(verified)}),flush=True)
    source=ROOT/'artifacts/aer-claims-history-v1'
    assert file_hash(ROOT/'tools/aer_claims_pdf_fields.py')==read_json(source/'original-vintages.json')['parser_sha256']
    assert (source/'aer_claims_pdf_fields.py').read_bytes()==(ROOT/'tools/aer_claims_pdf_fields.py').read_bytes()
    write_json(OUT/'central-before-review.json',current)
    write_json(OUT/'nas-readback.json',{'members':verified,'count':len(verified)})
    audit={'old_trials_exactly_preserved':len(a['trials']),'all_old_scientific_rules_rounds_confirmations_and_exposure_prefix_preserved':True,
        'new_engineering_plans':1,'new_attempts':1,'charged_http_calls':279,'all_new_bundle_members_read_from_actual_nas':len(verified),
        'source91_failure_and_parser_unchanged':True,'no_candidate_accounts':True,'candidate_full_return':None,
        'next_round':208,'deployment_allowed':False}
    write_json(OUT/'audit.json',audit)
    bundle=store.freeze_tree(OUT)
    reflection=deepcopy(b['trials'][TRIAL]['reflection']); reflection['history91_admin_review']={**audit,'evidence_ref':bundle}
    ledger.reflect({'trial_id':TRIAL,**reflection,'learning_refs':[bundle]})
    handoff=ledger.handoff(compact=True); report.update(admin_review_ref=bundle,audit=audit,handoff=handoff)
    write_json(ROOT/'reports/aer-claims-history.json',report)
    text='''# 美国失业保险完整原周报复盘（91）

282 份目录内原 PDF 已全部取得；**完整字段准入未通过，A208 未设计**。279 个新 HTTP 请求无重试或隐藏跳转，另三份同 URL 原件从 NAS 验字节复用。原件共 175,051,849 字节；七周官方停刊、11 次周三发布以及截止日后的八条目录项继续按原身份保留。

冻结解析器在 263 份原件中完成 6,312 个数值、2,104 个正文／表格当期值比较和 2,104 个 current−prior=change 校验；其余 19 份失败，未回填。逐份失败文本由第二提取器核对，另目视检查八张代表页：八份的 4-week 被断行／空格切开，三份的单词或小数被拆开，一份表标题空格导致不匹配，四份 NSA 比率标签跨行，一份续请正文词和数值被拆开，一份日期逗号前多出空格；2023-04-06 的季调模型修订说明占首页、正文和汇总表分别位于第 2、5 页。诊断确认解析限制，但尚未完成 19 份全部数值的重新验收，原失败与原解析代码均不改写。

八份旧采样原件与完整目录命名空间的全部 192 格相同，不能据此证明历来首发。已解析子集的 1,936 次相邻同统计周字段比较有 1,400 次后来前期修订，均与原当期值分开。解析子集中 20 处非相邻间隔包含 19 份解析失败和七周停刊，不能称为 20 次额外停刊。七份已解析文件的创建／修改元数据晚于页眉 embargo；08:30 Eastern 是原页标记，尚未认证实际历史传输时刻。

本项追加一项工程计划、一次尝试及 278 次请求上限，用掉原余一次与新增的 278 次；时间和空间总上限未增加。中心累计 91 项计划／90 次尝试，工程 74／研究 17，无 lease 或待执行试验。NAS 回读覆盖本次准备、解析器旧样本检查与来源包的全部成员；90 项旧试验、已用预算、曝光、轮次、确认和科学门槛逐项保留。来源不足不计作负策略证据。

下一步有明确来源依据：在同一中心账本登记有界工程重开，冻结修复后的版式读取，对 NAS 原件全部 282 份重读，并要求旧 263 份结果逐格不变。随后才核对真实 Base 全日输入、停刊语义及 8000 积分市场载体。该步骤不增加经济配额、不设交易公式；实际市场快照仍须完整验哈希，资源不足应按实测需要另行登记，不能裁剪清单绕过验证。完整候选评价 0、未来确认 0／2、部署 0，替代目标尚未实现。
'''
    (ROOT/'reports/aer-claims-history-review.md').write_text(text,encoding='utf-8')
    paragraph='2026-09-12 后续：91 号已取得全部282份失业保险原周报，263份／6312格通过、19份解析失败保留；版式原因已有原页依据，完整逐日输入未准入，A208未设计。中心91计划／90尝试、工程74／研究17，用尽请求，无lease／待执行。见[完整原周报复盘](reports/aer-claims-history-review.md)；下一步先冻结解析修复和全量验收，原修订、停刊、预算及科学条件不变。\n\n'
    for relative in ['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md']:
        path=ROOT/relative; data=path.read_bytes(); assert '91 号已取得全部'.encode('utf-8') not in data
        addition=paragraph.replace('(reports/','(../reports/') if relative.startswith('docs/') else paragraph
        pos=data.find(b'\n')+1; assert pos>0
        path.write_bytes(data[:pos]+b'\n'+addition.encode('utf-8')+data[pos:])
    for relative in ['reports/aer-claims-history.json','reports/aer-claims-history-review.md']:
        obj=store.stage_object(ROOT/relative); store.register_objects([obj])
        assert store.resolve(obj['sha256']).read_bytes()==(ROOT/relative).read_bytes()
    record={'source_trial':TRIAL,'evidence_ref':report['evidence_ref'],'admin_review_ref':bundle,
        'ledger_sha256':handoff['ledger_sha256'],'qualification':'blocked_qualification','next_action':report['result']['next_action']}
    revision=store.seed('history_review','adaptive_etf_rotation/claims-history-v1',record)
    assert store.get('history_review','adaptive_etf_rotation/claims-history-v1')==(record,revision)
    assert ledger.status()['state']['trials'][TRIAL]['outcome']==b['trials'][TRIAL]['outcome']
    print(json.dumps({'audit':audit,'review_ref':bundle,'handoff':handoff},ensure_ascii=False))


def final_checks():
    out=ROOT/'artifacts/aer-claims-history-final-checks-v1'; assert not out.exists(); out.mkdir()
    names=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-claims-history.md',
        'tools/aer_claims_history.py','tools/aer_claims_pdf_fields.py','tools/aer_claims_history_review.py',
        'reports/aer-claims-history.json','reports/aer-claims-history-review.md']
    checks=[]
    for name in names:
        path=ROOT/name; text=path.read_text(encoding='utf-8'); assert '\ufffd' not in text and '\x00' not in text
        if path.suffix=='.py': ast.parse(text)
        if path.suffix=='.json': json.loads(text)
        checks.append({'name':name,'sha256':file_hash(path),'text_and_syntax_valid':True})
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); current=ledger.status()
    report=read_json(ROOT/'reports/aer-claims-history.json')
    assert current['sha256']==report['handoff']['ledger_sha256']
    assert current['state']['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    write_json(out/'checks.json',{'files':checks,'git_diff_check':'passed','ledger_sha256':current['sha256'],
        'new_temp_test_directories':0,'source_complete_for_development':False,'candidate_designed':False})
    store=CentralStore(); bundle=store.freeze_tree(out)
    assert ledger.status()==current
    print(json.dumps({'files_checked':len(checks),'final_checks_ref':bundle,'ledger_unchanged':True}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--final-checks',action='store_true'); args=parser.parse_args()
    (final_checks if args.final_checks else main)()
