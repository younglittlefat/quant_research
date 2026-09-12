"""Read actual NAS evidence and preserve source95 accounting and qualification."""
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
OUT=ROOT/'artifacts/aer-petroleum-source-review-v1'
TRIAL='AER-PETROLEUM-SOURCE-95'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md',
    'docs/adaptive-etf-petroleum-source.md','tools/aer_petroleum_source.py',
    'tools/aer_petroleum_inspect.py','tools/aer_petroleum_source_review.py',
    'reports/aer-petroleum-source.json','reports/aer-petroleum-source-review.md',
    'reports/aer-petroleum-source-review.json']


def main():
    assert not OUT.exists(); OUT.mkdir()
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); handoff=ledger.handoff(compact=True)
    assert before['sha256']==read_json(ROOT/'reports/aer-petroleum-source.json')['handoff']['ledger_sha256']
    old=read_json(ROOT/'artifacts/aer-history-v36/lane-before.json')['state']; current=before['state']
    assert len(old['trials'])==94 and len(current['trials'])==95
    assert handoff['next_round']==209 and handoff['lease'] is None and not handoff['pending_trials']
    assert not handoff['work_counts']['reflection_missing']
    for key,value in old['trials'].items(): assert current['trials'][key]==value
    for key in ['rounds','confirmations']: assert current[key]==old[key]
    assert current['versions'][:-1]==old['versions'] and current['exposures'][:-1]==old['exposures']
    assert current['exposures'][-1]['trial_id']==TRIAL
    prior=ledger.mandate(old); mandate=ledger.mandate(current)
    deltas={'trials':1,'attempts':1,'data_calls':24,'storage_bytes':33554432,'seconds':0}
    for key,value in deltas.items(): assert mandate['budget'][key]-prior['budget'][key]==value
    restored=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key]=prior[key]
    assert restored==prior
    assert mandate['plan_allocation']=={'engineering':77,'research':18}
    assert current['used']['trials']-old['used']['trials']==1
    assert current['used']['attempts']-old['used']['attempts']==1
    assert current['used']['data_calls']-old['used']['data_calls']==21
    source=ROOT/'artifacts/aer-petroleum-source-v1'; finding=read_json(source/'review.json')
    assert current['trials'][TRIAL]['outcome']['finding']==finding
    assert finding['status']=='blocked_qualification' and not finding['candidate_designed']
    assert not finding['source_ready_for_development'] and finding['candidate_returns'] is None
    assert len(current['trials'][TRIAL]['attempts'])==1 and current['trials'][TRIAL]['status']=='completed'
    assert current['used']['storage_bytes']-old['used']['storage_bytes']==sum(p.stat().st_size for p in source.rglob('*') if p.is_file())
    assert file_hash(ROOT/'tools/aer_petroleum_source.py')==current['trials'][TRIAL]['diagnostic_code_ref']['sha256']
    assert file_hash(ROOT/'tools/aer_petroleum_inspect.py')==finding['actual_inspection_ref']['sha256']
    bundles=[]; members=[]
    for name in ['aer-history-v36','aer-petroleum-source-preparation-v1','aer-petroleum-source-v1']:
        folder=ROOT/'artifacts'/name; sha=file_hash(folder/'artifact_bundle.json')
        manifest=read_json(store.resolve(sha)); assert manifest==read_json(folder/'artifact_bundle.json')
        for rel,obj in manifest['files'].items():
            actual=store.resolve(obj['sha256']); assert actual.read_bytes()==(folder/rel).read_bytes()
            members.append({'bundle':name,'file':rel,'sha256':obj['sha256'],'actual_nas_bytes_equal':True})
        bundles.append({'name':name,'sha256':sha,'members':len(manifest['files'])})
        print(json.dumps({'verified_bundle':name,'members':len(manifest['files'])}),flush=True)
    v=read_json(source/'inspection/sample-validation.json'); c=read_json(source/'inspection/catalogue-coverage.json')
    assert v['original_pdf_stock_cells_checked']==798 and len(v['samples'])==6
    assert v['csv_pdf_crosscheck_performed'] is False and len(v['csv_failures'])==6
    assert c['continuous_friday_identity_coverage'] and len(c['bounded_weeks'])==289
    assert not c['all289_original_files_or_actual_delivery_validated']
    write_json(OUT/'lane-before-review.json',before)
    write_json(OUT/'nas-readback.json',{'bundles':bundles,'members':members,'verified_members':len(members)})
    audit={'old94_trials_exactly_preserved':True,'prior_science_and_exposure_prefix_preserved':True,
        'budget_delta':deltas,'charged_requests':21,'charged_storage_bytes':current['used']['storage_bytes']-old['used']['storage_bytes'],
        'nas_verified_members':len(members),'source_ready_for_development':False,'candidate_designed':False,
        'candidate_returns':None,'csv406_and_original_parser_failures_preserved':True,
        'stock_pdf_cells_checked':798,'archive_week_identities':289,'full_input_qualified':False,
        'first_vintage_certified':False,'deployment_allowed':False}
    write_json(OUT/'validation.json',audit)
    bundle=store.freeze_tree(OUT)
    for rel,obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes()==(OUT/rel).read_bytes()
    reflection=deepcopy(current['trials'][TRIAL]['reflection'])
    reflection['source95_nas_review']={'evidence_ref':bundle,**audit}
    ledger.reflect({'trial_id':TRIAL,**reflection,'learning_refs':[bundle]})
    after=ledger.status()
    a=deepcopy(before['state']); b=deepcopy(after['state'])
    for key in ['reflection','reflections']: a['trials'][TRIAL][key]=b['trials'][TRIAL][key]
    assert a==b
    publish(ledger,audit,bundle,bundles)


def publish(ledger,audit,bundle,bundles):
    store=CentralStore()
    handoff=ledger.handoff(compact=True)
    result={'audit':audit,'review_ref':bundle,'source_bundles':bundles,'handoff':handoff}
    write_json(ROOT/'reports/aer-petroleum-source-review.json',result)
    report='''# EIA 石油周报来源复盘（95）

原 PDF 读取路线已证实，但完整历史输入尚未准入，未设计 A209、未运行候选账户。21 次逻辑请求取得 8 个 HTML、6 份原 Table 1 PDF 和基金合同；六个明确链接的 CSV 均返回 HTTP 406，因此没有完成 CSV／PDF 交叉核对。失败请求及扣账保留，不重跑 95 号。

六期库存表共 798 格经两种 PDF 提取器核对一致，六张表及合同第 11 页已目视检查。库存为百万桶，百分比另列，下方供需流量为千桶／日。31 处显示存量相减与官方周变化差 0.1，符合原表未舍入值计算说明；例如 2023-11-15 不含 SPR 总库存本周和前周均显示 1263.7，原变化为 −0.1，均保留。双提取器一致证明转录一致，不能替代来源真实性或双格式核验。

原目录解析出 2012 年起 765 个现代 PHP 报告链接，其中研究范围内 289 个统计周从 2021-01-01 至 2026-07-10 连续。2022-06-29 同时发布 06-17／06-24 两周，2023-11-15 同时发布 11-03／11-10 两周，六个样本的目录／原页公布日及 PDF 统计周一致。该数量不代表 EIA 全部历史，也不证明 289 份原件均可读。当前政策是 CSV 10:30 ET、其他 PDF 13:00 ET 后发布；完整历史实际送达与首发版本仍未认证。

2023-11-15 下方供需表新增转入原油项并修改调整项定义，同时有明确 N/A；不能将变更前后流量直接拼接。159981 合同确认能源化工期货指数及甲醇、PTA、动力煤、玻璃的 2019 年示例权重，不能据此认定全期权重或直接原油敞口。下一步先完成已观察 289 期原文件、保留版本和 1222 日输入核验，再判断是否存在独立且可检验的经济机制。

14 次中心历史检索及精确原文区分 H02 PMI、H10 国内金属库存、H11 USDA 预期差、R13 金属曲线和 I40-C05 热卷动量；所有旧失败及十份未登记原件缺口保留。两次本轮探索性解析错误也保留：读取预览误假定失败 CSV 有文件，以及月份表含空字符串导致目录月份被重置。后者依据原 HTML 修复；原控制器、失败脚本与错误均归档，没有重抓来源或计算收益。合同 pypdf 乱码原输出保留，识别依靠 pdfplumber 和渲染页。

同账本新增一项工程计划、一次尝试、24 次请求及 32 MiB 存储上限，实际使用 21 次请求；旧 94 项、预算用量、曝光、科学规则和两次未来确认未重置。NAS 成员全部实际回读通过。复盘登记后原保留断言漏计追加的 reflections 历史而失败；实际逐项差异只限 95 号复盘及其历史，修正断言后仅恢复报告发布，未重复 finish／reflect。中心 95 计划／94 尝试，工程 77／研究 18，无 lease 或待执行试验，下一经济轮 209；完整评价 0、未来确认 0／2、部署 0。后续来源工作须同账本有界登记，继续先数据后设计。
'''
    (ROOT/'reports/aer-petroleum-source-review.md').write_text(report,encoding='utf-8')
    paragraph=('2026-09-12 后续：95号EIA来源检查取得六份原PDF并核对798格；六CSV请求均406，289期目录身份连续但完整原件／1222日输入未准入，无A209。旧失败与94项保持，中心95计划／94尝试、工程77／研究18，无lease／待执行，下一轮209。见[石油来源复盘](reports/aer-petroleum-source-review.md)。\n\n')
    for relative in ['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md']:
        path=ROOT/relative; data=path.read_bytes(); assert '95号EIA来源检查'.encode('utf-8') not in data
        addition=paragraph.replace('(reports/','(../reports/') if relative.startswith('docs/') else paragraph
        pos=data.find(b'\n')+1; path.write_bytes(data[:pos]+b'\n'+addition.encode('utf-8')+data[pos:])
    for relative in ['reports/aer-petroleum-source-review.json','reports/aer-petroleum-source-review.md']:
        obj=store.stage_object(ROOT/relative); store.register_objects([obj]); assert store.resolve(obj['sha256']).read_bytes()==(ROOT/relative).read_bytes()
    print(json.dumps({'audit':audit,'review_ref':bundle,'ledger_sha256':handoff['ledger_sha256']}))


def recover():
    """Recover only report publication after the recorded reflection already succeeded."""
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=read_json(OUT/'lane-before-review.json'); after=ledger.status()
    assert after['sha256']=='befc4f4fe66d9c3a2a17d61ba27cf76c0c0da44676f6c22891b8626772c89e71'
    a=deepcopy(before['state']); b=deepcopy(after['state'])
    for key in ['reflection','reflections']: a['trials'][TRIAL][key]=b['trials'][TRIAL][key]
    assert a==b
    assert len(b['trials'][TRIAL]['reflections'])==1
    evidence=b['trials'][TRIAL]['reflection']['source95_nas_review']['evidence_ref']
    assert read_json(store.resolve(evidence['sha256']))==read_json(OUT/'artifact_bundle.json')
    recovery=ROOT/'artifacts/aer-petroleum-review-recovery-v1'
    write_json(recovery/'review-error.json',{'error':'AssertionError after ledger.reflect succeeded',
        'cause':'Preservation assertion omitted the documented append-only reflections list; actual diff is limited to source95 reflection and its history.',
        'original_review_bundle':evidence,'original_center_before':before['sha256'],'center_after':after['sha256'],
        'all_other_state_exactly_unchanged':True,'finish_reflect_or_http_repeated':False})
    write_json(recovery/'lane-after.json',after)
    recovery_ref=store.freeze_tree(recovery)
    for rel,obj in read_json(store.resolve(recovery_ref['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes()==(recovery/rel).read_bytes()
    assert not (ROOT/'reports/aer-petroleum-source-review.json').exists()
    audit=read_json(OUT/'validation.json'); audit={**audit,'review_assertion_recovery_ref':recovery_ref}
    bundles=read_json(OUT/'nas-readback.json')['bundles']
    publish(ledger,audit,evidence,bundles)
    assert ledger.status()==after


def final_checks():
    dest=ROOT/'artifacts/aer-petroleum-source-final-checks-v1'; assert not dest.exists()
    status=subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True)
    assert sorted(line[3:] for line in status.splitlines())==sorted(PROJECT)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True)
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); handoff=ledger.handoff(compact=True)
    assert handoff['ledger_sha256']==read_json(ROOT/'reports/aer-petroleum-source-review.json')['handoff']['ledger_sha256']
    assert not handoff['pending_trials'] and handoff['lease'] is None
    dest.mkdir(); checks=project_check(dest/'project',PROJECT)
    write_json(dest/'validation.json',{'files':checks,'git_diff_check':'passed','handoff':handoff,
        'new_temporary_fixture_directories':False,'inspection_renders_retained_as_formal_evidence':True})
    store=CentralStore(); bundle=store.freeze_tree(dest)
    for rel,obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes()==(dest/rel).read_bytes()
    print(json.dumps({'final_checks_ref':bundle,'project_files':len(checks)}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--final-checks',action='store_true'); parser.add_argument('--recover-review',action='store_true'); args=parser.parse_args()
    (final_checks if args.final_checks else recover if args.recover_review else main)()
