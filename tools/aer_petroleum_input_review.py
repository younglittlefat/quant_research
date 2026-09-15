"""Independent persistence, state and input admission audit for source96."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fed_balance_review import project_check

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-petroleum-input-review-v1'
SOURCE=ROOT/'artifacts/aer-petroleum-input-v1'
TRIAL='AER-PETROLEUM-INPUT-96'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md',
    'docs/adaptive-etf-petroleum-input.md','tools/aer_petroleum_input.py',
    'tools/aer_petroleum_fields.py','tools/aer_petroleum_daily.py','tools/aer_petroleum_input_review.py',
    'reports/aer-petroleum-source-review.md','reports/aer-petroleum-input.json',
    'reports/aer-petroleum-input-review.json','reports/aer-petroleum-input-review.md']


def main():
    assert not OUT.exists(); OUT.mkdir()
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); handoff=ledger.handoff(compact=True)
    published=read_json(ROOT/'reports/aer-petroleum-input.json'); finding=read_json(SOURCE/'review.json')
    assert before['sha256']==published['handoff']['ledger_sha256'] and published['result']==finding
    assert not handoff['pending_trials'] and handoff['lease'] is None and not handoff['work_counts']['reflection_missing']
    old=read_json(ROOT/'artifacts/aer-petroleum-input-preparation-v1/lane-before.json')['state']; now=before['state']
    assert len(old['trials'])==95 and len(now['trials'])==96 and handoff['next_round']==209
    for key,value in old['trials'].items(): assert now['trials'][key]==value
    for key,value in old['directions'].items(): assert now['directions'][key]==value
    for key in ['rounds','confirmations']: assert now[key]==old[key]
    assert now['versions'][:-1]==old['versions'] and now['exposures'][:-1]==old['exposures']
    assert now['exposures'][-1]['trial_id']==TRIAL
    original=ledger.mandate(old); actual=ledger.mandate(now)
    deltas={'trials':1,'attempts':1,'data_calls':563,'storage_bytes':335544320,'seconds':0}
    for key,delta in deltas.items(): assert actual['budget'][key]-original['budget'][key]==delta
    recovered=deepcopy(actual)
    for key in ['budget','plan_allocation','requirements_ref']: recovered[key]=original[key]
    assert recovered==original and actual['plan_allocation']=={'engineering':78,'research':18}
    trial=now['trials'][TRIAL]
    assert trial['status']=='completed' and len(trial['attempts'])==1 and trial['outcome']['finding']==finding
    for key in ['trials','attempts']: assert now['used'][key]-old['used'][key]==1
    receipt=read_json(SOURCE/'capture-receipt.json'); fields=read_json(SOURCE/'field-review.json')
    assert receipt['complete'] and receipt['processed_release_pages']==289
    assert receipt['calls']<=566 and now['used']['data_calls']-old['used']['data_calls']==receipt['calls']
    assert sum(bool(r['request_performed']) for r in receipt['sources'])==receipt['calls']
    roots=['aer-petroleum-parser-check-v1','aer-petroleum-input-preparation-v1',
        'aer-petroleum-input-recovery-v1','aer-petroleum-input-startup-v2','aer-petroleum-input-v1']
    size=sum(p.stat().st_size for name in roots for p in (ROOT/'artifacts'/name).rglob('*') if p.is_file())
    assert now['used']['storage_bytes']-old['used']['storage_bytes']==size
    bundles=[]; members=[]
    for name in roots:
        folder=ROOT/'artifacts'/name; sha=file_hash(folder/'artifact_bundle.json')
        manifest=read_json(store.resolve(sha)); assert manifest==read_json(folder/'artifact_bundle.json')
        for rel,obj in manifest['files'].items():
            assert store.resolve(obj['sha256']).read_bytes()==(folder/rel).read_bytes()
            members.append({'bundle':name,'file':rel,'sha256':obj['sha256'],'actual_nas_bytes_equal':True})
        bundles.append({'name':name,'sha256':sha,'members':len(manifest['files'])})
        print(json.dumps({'nas_verified_bundle':name,'members':len(manifest['files'])}),flush=True)
    assert file_hash(ROOT/'tools/aer_petroleum_input.py')==trial['diagnostic_code_ref']['sha256']
    assert file_hash(ROOT/'tools/aer_petroleum_fields.py')==trial['source_contract']['fields_parser_ref']['sha256']
    assert file_hash(ROOT/'tools/aer_petroleum_daily.py')==trial['source_contract']['daily_validator_ref']['sha256']
    for name in ['aer-petroleum-input-recovery-v1','aer-petroleum-input-startup-v2']:
        startup=read_json(ROOT/'artifacts'/name/'lane-before-resume.json')['state']
        assert TRIAL not in startup['trials'] and startup['lease'] is None and startup['used']==old['used']
    daily=read_json(SOURCE/'daily-validation.json') if (SOURCE/'daily-validation.json').exists() else None
    if finding['source_ready_for_development']:
        assert fields['all_original_fields_valid'] and daily['full_daily_and_market_validation_passed']
        assert daily['daily_rows']==1222 and daily['fields']==133 and daily['daily_field_cells_checked']==162526
        assert daily['boundary_clock_checks']==861 and daily['duplicate_release_groups']==2
        assert read_json(SOURCE/'market-reuse.json')['count']==617
    else:
        assert not fields['all_original_fields_valid'] or daily is None
    correction=read_json(SOURCE/'source95-display-correction.json')
    assert not correction['source_bytes_numeric_fields_or_carrier_conclusion_changed']
    assert all(r['replacement_character_count']==0 for r in correction['checks'])
    audit={'old95_trials_and_directions_exactly_preserved':True,'all_old_science_use_and_exposure_prefix_preserved':True,
        'budget_delta':deltas,'charged_requests':receipt['calls'],'charged_storage_bytes':size,
        'nas_verified_members':len(members),'original_fields_gate':fields,'daily_validation':daily,
        'source_ready_for_development':finding['source_ready_for_development'],
        'first_vintage_certified':False,'candidate_designed':False,'candidate_returns':None,
        'both_startup_failures_retained_without_duplicate_attempts':True,
        'source95_console_display_misdescription_corrected':True,'deployment_allowed':False}
    write_json(OUT/'lane-before-review.json',before)
    write_json(OUT/'nas-readback.json',{'bundles':bundles,'members':members})
    write_json(OUT/'validation.json',audit)
    bundle=store.freeze_tree(OUT)
    for rel,obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes()==(OUT/rel).read_bytes()
    reflection=deepcopy(trial['reflection']); reflection['source96_nas_review']={'evidence_ref':bundle,
        'nas_verified_members':len(members),'old95_trials_and_science_preserved':True,
        'source_ready_for_development':finding['source_ready_for_development']}
    ledger.reflect({'trial_id':TRIAL,**reflection,'learning_refs':[bundle]})
    after=ledger.status(); a=deepcopy(before['state']); b=deepcopy(after['state'])
    for key in ['reflection','reflections']: a['trials'][TRIAL][key]=b['trials'][TRIAL][key]
    assert a==b
    handoff=ledger.handoff(compact=True)
    report={'audit':audit,'review_ref':bundle,'source_bundles':bundles,'handoff':handoff}
    write_json(ROOT/'reports/aer-petroleum-input-review.json',report)
    ready='已准入保留版本的条件历史输入' if finding['source_ready_for_development'] else '完整输入尚未准入'
    content=f'''# EIA 完整原周报与条件输入复盘（96）

{ready}，未设计 A209、没有候选账户或候选收益。{finding['observed']}

{finding['explanation']}

边界：{finding['failure_boundary']}

下一步：{finding['next_action']}

原 95 号六次 CSV 406、目录及显示问题记录保留。本轮启动先被重复方向标识拒绝，随后在构造计划时发生 source93 变量作用域错误；两次均在 plan／claim／HTTP 之前，保留原控制器和中心快照，分别恢复已登记资源／方向，没有重复追加预算、尝试或请求。实际执行控制器与冻结字段／日度校验器哈希均已核对。

本轮另更正 95 号“pypdf 合同乱码”的原因描述：两份 UTF-8 原提取文件含正确中文、替换字符为零，异常来自当时终端显示。原错误描述、原文件和更正分别归档，未改任何数据、基金身份或经济结论。

新增一项工程计划、一次尝试、563 请求上限与 320 MiB 存储上限，复用原剩余 3 请求；实际请求 {receipt['calls']} 次、计入新证据 {size} 字节。原 95 项、全部旧用量、方向、曝光、科学门槛及两次未来确认保留。{len(members)} 个来源／准备成员已逐项实际 NAS 回读。中心 96 计划／95 尝试、工程 78／研究 18，无 lease 或待执行，下一经济轮 209；完整评价 0、未来确认 0／2、部署 0。
'''
    (ROOT/'reports/aer-petroleum-input-review.md').write_text(content,encoding='utf-8')
    paragraph=(f'2026-09-12 后续：96号EIA原周报检查{ready}；已解析{fields["parsed_releases"]}期／{fields["stock_cells_checked"]}格，无A209。启动错误及95号失败保留，中心96计划／95尝试、工程78／研究18，无lease／待执行，下一轮209。见[完整石油来源复盘](reports/aer-petroleum-input-review.md)。\n\n')
    for relative in ['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md']:
        path=ROOT/relative; data=path.read_bytes(); assert '96号EIA原周报检查'.encode('utf-8') not in data
        addition=paragraph.replace('(reports/','(../reports/') if relative.startswith('docs/') else paragraph
        pos=data.find(b'\n')+1; path.write_bytes(data[:pos]+b'\n'+addition.encode('utf-8')+data[pos:])
    for relative in ['reports/aer-petroleum-input-review.json','reports/aer-petroleum-input-review.md','reports/aer-petroleum-source-review.md']:
        obj=store.stage_object(ROOT/relative); store.register_objects([obj]); assert store.resolve(obj['sha256']).read_bytes()==(ROOT/relative).read_bytes()
    print(json.dumps({'source_ready_for_development':finding['source_ready_for_development'],'review_ref':bundle,
        'nas_verified_members':len(members),'ledger_sha256':handoff['ledger_sha256']}),flush=True)


def final_checks():
    dest=ROOT/'artifacts/aer-petroleum-input-final-checks-v1'; assert not dest.exists()
    status=subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True)
    assert sorted(line[3:] for line in status.splitlines())==sorted(PROJECT)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True)
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); handoff=ledger.handoff(compact=True)
    assert handoff['ledger_sha256']==read_json(ROOT/'reports/aer-petroleum-input-review.json')['handoff']['ledger_sha256']
    assert not handoff['pending_trials'] and handoff['lease'] is None
    dest.mkdir(); checks=project_check(dest/'project',PROJECT)
    write_json(dest/'validation.json',{'files':checks,'git_diff_check':'passed','handoff':handoff,'new_temporary_fixture_directories':False})
    store=CentralStore(); bundle=store.freeze_tree(dest)
    for rel,obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes()==(dest/rel).read_bytes()
    print(json.dumps({'final_checks_ref':bundle,'project_files':len(checks)}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--final-checks',action='store_true'); args=parser.parse_args()
    (final_checks if args.final_checks else main)()
