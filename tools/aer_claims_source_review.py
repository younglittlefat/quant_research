"""Audit source89 without repeating finish or rewriting its frozen outcome."""
from copy import deepcopy
from pathlib import Path
import json
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-claims-source-review-v1'
SOURCE=ROOT/'artifacts/aer-claims-source-v1'
TRIAL='AER-CLAIMS-SOURCE-89'


def main():
    assert not (OUT/'artifact_bundle.json').exists() and not (OUT/'lane-after-finish.json').exists()
    OUT.mkdir(exist_ok=True)
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    current=ledger.status(); before=read_json(ROOT/'artifacts/aer-history-v34/lane-before.json')
    assert current['sha256']=='bb93aac580b741aa6929b176a2cde9f19bb339220009f2a773756e40b62dab59'
    s=current['state']; old=before['state']; trial=s['trials'][TRIAL]
    assert trial['status']=='completed' and s['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    for key in old['trials']: assert s['trials'][key]==old['trials'][key]
    for key in ['confirmations','rounds']: assert s[key]==old[key]
    assert s['exposures'][:-1]==old['exposures']
    assert s['exposures'][-1]=={'start':'2021-07-01','end':'2026-07-16','reason':'planned diagnostic','trial_id':TRIAL}
    assert s['versions'][:-1]==old['versions']
    prior_m=deepcopy(ledger.mandate(old)); actual_m=deepcopy(ledger.mandate(s))
    restored=deepcopy(actual_m)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key]=prior_m[key]
    assert restored==prior_m
    assert actual_m['budget']['trials']-prior_m['budget']['trials']==1
    assert actual_m['budget']['attempts']-prior_m['budget']['attempts']==1
    assert actual_m['budget']['data_calls']-prior_m['budget']['data_calls']==16
    for key in ['seconds','storage_bytes']: assert actual_m['budget'][key]==prior_m['budget'][key]
    assert s['used']['trials']-old['used']['trials']==1 and s['used']['attempts']-old['used']['attempts']==1
    assert s['used']['data_calls']-old['used']['data_calls']==10
    reviewed=[]
    for folder in ['aer-history-v34','aer-claims-source-preparation-v1','aer-claims-source-v1']:
        root=ROOT/'artifacts'/folder; bundle=root/'artifact_bundle.json'; digest=file_hash(bundle)
        actual=store.resolve(digest); assert actual.read_bytes()==bundle.read_bytes()
        manifest=read_json(actual)
        for name,item in manifest['files'].items():
            local=root/name; archived=store.resolve(item['sha256'])
            assert file_hash(local)==item['sha256'] and archived.read_bytes()==local.read_bytes()
            reviewed.append({'bundle':digest,'file':name,'sha256':item['sha256'],'actual_nas_bytes_equal':True})
    assert trial['outcome']['finding']==read_json(SOURCE/'review.json')
    write_json(OUT/'lane-after-finish.json',current)
    write_json(OUT/'nas-readback.json',{'members':reviewed,'count':len(reviewed)})
    write_json(OUT/'convergence-rejection.json',{'completed_operation':'ledger.finish',
        'rejected_operation':'ledger.converge(inconclusive)','error':'inconclusive convergence needs an explicit evidence insufficiency',
        'cause':'Original finding status source_inspection_complete_input_not_qualified is not a supported insufficiency enum.',
        'original_outcome_and_all_charged_usage_preserved':True,'finish_repeated':False,
        'qualification':'blocked_qualification interpretation; no new outcome/negative alpha claim',
        'resolution':'Record waiting_data with exact available source next step; later explicit reopening may append a source result with valid qualification enum.'})
    audit={'old_trials_exactly_preserved':len(old['trials']),'all_old_exposures_confirmations_rounds_and_science_unchanged':True,
        'new_engineering_plans':1,'new_attempts':1,'charged_logical_requests':10,'nas_verified_members':len(reviewed),
        'new_planned_diagnostic_exposure_record':s['exposures'][-1],
        'new_candidate_accounts':0,'full_candidate_return':None,'next_round':208,'deployment_allowed':False}
    write_json(OUT/'audit.json',audit)
    write_json(OUT/'source-controller-identity.json',{'planned':trial['diagnostic_code_ref'],
        'current':ref(ROOT/'tools/aer_claims_source.py'),'matches':file_hash(ROOT/'tools/aer_claims_source.py')==trial['diagnostic_code_ref']['sha256']})
    assert read_json(OUT/'source-controller-identity.json')['matches']
    bundle=store.freeze_tree(OUT)
    finalize()


def finalize():
    """Resume only after the original audit froze and malformed reflect was rejected."""
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    current=ledger.status()
    assert current['sha256']=='bb93aac580b741aa6929b176a2cde9f19bb339220009f2a773756e40b62dab59'
    assert not (ROOT/'reports/aer-claims-source.json').exists()
    trial=current['state']['trials'][TRIAL]
    bundle=ref(OUT/'artifact_bundle.json'); store.resolve(bundle['sha256'])
    audit=read_json(OUT/'audit.json')
    reflection=deepcopy(trial['reflection']); reflection['source89_admin_review']={'evidence_ref':bundle,**audit,
        'qualification_interpretation':'blocked_qualification','convergence_rejection_retained':True}
    ledger.reflect({'trial_id':TRIAL,**reflection,'learning_refs':[bundle]})
    review=read_json(SOURCE/'review.json')
    ledger.decide({'mode':'waiting_data','reason':'Source89 execution and NAS archive complete; full source remains unqualified and original nonstandard-status convergence rejection is retained.',
        'next_action':review['next_action'],'resume_condition':review['reopen_condition']})
    handoff=ledger.handoff(compact=True)
    summary={'result':review,'evidence_ref':ref(SOURCE/'artifact_bundle.json'),'admin_review_ref':bundle,
        'audit':audit,'handoff':handoff}
    write_json(ROOT/'reports/aer-claims-source.json',summary)
    report='''# 美国失业保险周报来源复盘（89）

本次完成来源检查及 NAS 原字节回读，**尚未准入完整回测输入，未设计 A208**。15 次中心历史检索保留两个宽泛词的截断和十份旧外置原件缺口。I194-R02 同基准 ETF 价差反转、A197 换仓成本与相关 A196-05 PMI 水平失败均未重跑。

10 次逻辑请求取得 2 个 HTML 和 6 份各 9 页的官方周报。六个 8:30 Eastern 页眉与 18 项当期初请、四周均值、续请在正文及本文件汇总表间一致，六个首页已目视核对。该检查验证转录，不能证明完整历史首发。两条 2021 新闻的跳转被原来源规则拒绝，原错误未记录目标；不能将其说成文件不存在。

版本差异已由原页确认：2026-03-12 的初请四周均值 212,000、续请 1,850,000，在 2026-03-19 同统计期列中变为 211,500、1,847,000；旧值保留。2025-11-20 原页明确取消 10 月 2 日至 11 月 13 日的七次周报，后来历史表存在这些周的数据也不证明当时刊发。初请、续请、季调、非季调和不同统计周分别解释，不能当作全体失业人数。

来源执行已完成、扣账和归档成功；其后收敛因使用非标准资格状态而被拒绝。保留原 outcome，未重复 finish，追加审计并将中心置于 waiting_data，恢复动作是读取已观察的 selectyear.js 和只读历史表单、枚举 2021—2026 目录并记录两个原跳转。下一来源检查须显式重开和登记有界资源，旧消耗不退款。

本轮追加一项工程计划、一次尝试、16 次请求上限，实际消耗 10 次；余 6 次保留。未增加经济轮次或未来确认，5 万元、整手、最低佣金、同风险、成本和原 1pp／80% 功效条件不变。完整期间的原件、公布时点、条件日输入及部署深度仍待验证。临时 PDF 处理直接形成正式审计证据，未新增临时测试目录。
'''
    (ROOT/'reports/aer-claims-source-review.md').write_text(report,encoding='utf-8')
    paragraph=('2026-09-12 最新补充：89 号美国失业保险周报来源检查已完成10请求、6份原周报和NAS回读；稀疏来源未准入，A208未设计。原收敛状态枚举错误保留，中心waiting_data、无lease或待执行试验；具体可继续的原目录/跳转核对见 [来源复盘](reports/aer-claims-source-review.md)。\n\n')
    for relative in ['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md']:
        path=ROOT/relative; data=path.read_bytes(); assert '89 号美国失业保险'.encode('utf-8') not in data
        addition=paragraph.replace('(reports/','(../reports/') if relative.startswith('docs/') else paragraph
        pos=data.find(b'\n')+1; assert pos>0
        path.write_bytes(data[:pos]+b'\n'+addition.encode('utf-8')+data[pos:])
    for relative in ['reports/aer-claims-source.json','reports/aer-claims-source-review.md']:
        obj=store.stage_object(ROOT/relative); store.register_objects([obj]); assert store.resolve(obj['sha256']).read_bytes()==(ROOT/relative).read_bytes()
    assert ledger.status()['state']['trials'][TRIAL]['outcome']==trial['outcome']
    print(json.dumps({'audit':audit,'review_ref':bundle,'handoff':handoff},ensure_ascii=False))


if __name__=='__main__': main()
