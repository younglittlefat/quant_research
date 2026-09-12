"""Source98 findings and independent NAS/state acceptance, without strategy logic."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fed_balance_review import project_check

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-petroleum-full-report-review-v1'
SOURCE = ROOT/'artifacts/aer-petroleum-full-report-v1'
TRIAL = 'AER-PETROLEUM-FULL-REPORT-98'
PROJECT = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
    'docs/adaptive-etf-petroleum-full-report.md', 'tools/aer_petroleum_full_report.py',
    'tools/aer_petroleum_full_report_read.py', 'tools/aer_petroleum_full_report_recover.py',
    'tools/aer_petroleum_full_report_review.py', 'reports/aer-petroleum-full-report.json',
    'reports/aer-petroleum-full-report-review.json', 'reports/aer-petroleum-full-report-review.md']


def finding():
    assert not (SOURCE/'review.json').exists()
    data = read_json(SOURCE/'recovered-inspection.json'); receipt = read_json(SOURCE/'capture-receipt.json')
    assert data['total_pages_read'] == 186 and data['total_table1_cells'] == 399
    for row, date in zip(data['records'], ['December 28, 2023', 'December 18, 2024', 'June 24, 2026']):
        assert row['status'] == 'read' and row['original_files_unchanged'] and row['nonempty_pages_read'] == 62
        assert row['table1']['two_extractors_equal'] and not row['table1']['differences_from_source96']
        assert row['release_date_lines'] == [{'page': 2, 'line': 'Release Date: '+date}]
    visual = []
    for doc, page in [(0,2),(1,2),(2,2),(0,5),(0,6),(1,6),(2,6),(0,9),(0,41),(0,43),(0,45)]:
        path = SOURCE/'visual'/f'{doc}-page-{page}.png'; assert path.is_file()
        visual.append({'source_sha256': receipt['sources'][doc]['sha256'], 'pdf_page_one_based': page,
            'png_sha256': file_hash(path), 'actual_render_visually_inspected': True})
    note = {'pages': visual, 'method': 'Poppler150dpi and actual image inspection of each complete selected page',
        'initial_error': 'Generic stock selector included Table4 with26rows; exact Table1 page6 identity used for recovery.',
        'original_failure_and_reader_unchanged': True,
        'date_evidence': {'original_html_literal': 'June 14, 2026', 'archive_release': '2026-06-24',
            'full_pdf_literal_page2': 'Release Date: June 24, 2026', 'statistical_week': '2026-06-19',
            'document_identity_supported_not_actual_delivery': True},
        'definitions': [
            {'document': 0, 'page': 41, 'printed_page': '36',
                'finding': 'Postpublication corrections, late submissions and resubmissions are used for later editing and imputation.'},
            {'document': 0, 'page': 43, 'printed_page': '38',
                'finding': 'Other oils stocks combine weekly surveys and estimates based on prior monthly data; estimates can be adjusted.'},
            {'document': 0, 'page': 45, 'printed_page': '40',
                'finding': 'Material weekly revisions are disseminated in a subsequent regularly scheduled release; weekly sample estimates are not final monthly data.'},
            {'document': 0, 'page': 5, 'printed_page': 'v',
                'finding': 'December15benchmarking to NovemberPSM is stated without exact field-level correction amounts.'}],
        'remaining_numeric_differences_directly_explained_by_source98': 0,
        'remaining_numeric_differences': 11, 'source97_two_propane_explanations_unchanged': True,
        'no_numeric_backfill_or_rounding_change': True}
    write_json(SOURCE/'visual-and-source-findings.json', note)
    review = {'status': 'blocked_qualification', 'execution_status': 'complete_full_report_inspection_after_selector_recovery',
        'source_ready_for_development': False, 'candidate_designed': False, 'candidate_returns': None,
        'first_vintage_certified': False, 'deployment_qualified': False,
        'observed': '三份官方完整PDF各62页，共186页文本全部读取；三份Table1的399个库存单元格经两个提取器核对，与96号单页原表完全一致。11个相关原页已由Poppler渲染并目视检查。2026年正文第2页明写Release Date: June 24, 2026，与目录及统计周身份对应。',
        'explanation': '2026日期冲突已有独立完整报告正文依据，HTML原字面June14仍保留。报告说明周度估计、更正用于后续处理、重大修订随下一次常规报告发布，以及其他油品库存含滞后月度估计；12月15日月度基准调整说明可读，但不列出剩余11处精确修订数。一般修订政策不能代替逐项数值证据，97号两处丙烷解释也不扩展到其他字段。',
        'failure_boundary': '剩余11处原存量与刊载变化差异仍不能解释为具体已核验的修订。三个全文的元数据、发布日期文字和归档目录支持保留载体身份，不认证历史实际送达或不可变首发。原96／97全字段门、失败、日期原文及旧消耗保留；没有1222日／市场联合准入、A209、账户或收益。',
        'memory_application': read_json(ROOT/'reports/aer-petroleum-errata.json')['result']['memory_application']+
            ' Source98 supplies report identity and revision-policy evidence; no inference of independent economic novelty.',
        'next_action': '依据已核对的修订政策与报告身份，先冻结逐字段的保留版本输入合同：完整保留全部原133格与13处差异标记，只考虑通过自身存量检查的当期19字段，未经解释的参考值／变化比较不进入经济特征；2026日期须显式使用完整PDF正文和目录并保留HTML冲突。新合同仍须同账本登记、验证全部289期及1222日／真实市场，不能据此直接设计A209；首发和载体经济映射仍单列未认证。',
        'reopen_condition': '已有完整PDF日期原文、周度估计及修订政策支持分离保留当期刊载存量与未经解释的跨版本变化；仅在新合同明确字段资格、来源身份和所有旧反例后进行完整输入验证，不重跑原失败门或宣称精确修订已解决。',
        'logical_requests': receipt['calls'], 'raw_received_bytes': receipt['received_bytes'],
        'full_reports': 3, 'pages_read': 186, 'table1_cells_verified': 399, 'visually_checked_pages': 11,
        'remaining_numeric_differences': 11, 'new_numeric_reconciliations': 0,
        'full_pdf_date_corroborates_archive': True, 'original_html_date_conflict_retained': True,
        'initial_selector_failure_retained': True, 'all_old_science_preserved': True}
    write_json(SOURCE/'review.json', review)
    print(json.dumps({'pages_read': 186, 'table1_cells_verified': 399, 'date_corroborated': True,
        'remaining_numeric_differences': 11, 'source_ready_for_development': False}))


def main():
    assert not OUT.exists()
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); handoff = ledger.handoff(compact=True)
    published = read_json(ROOT/'reports/aer-petroleum-full-report.json'); review = read_json(SOURCE/'review.json')
    assert before['sha256'] == published['handoff']['ledger_sha256'] and published['result'] == review
    assert handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing']
    assert handoff['next_round'] == 209 and handoff['new_trials'] == 98 and not handoff['deployment_allowed']
    old = read_json(ROOT/'artifacts/aer-petroleum-full-report-preparation-v1/lane-before.json')['state']
    now = before['state']; assert len(old['trials']) == 97 and len(now['trials']) == 98
    for key, value in old['trials'].items(): assert now['trials'][key] == value
    for key, value in old['directions'].items(): assert now['directions'][key] == value
    for key in ['rounds', 'confirmations']: assert now[key] == old[key]
    assert now['versions'][:-1] == old['versions'] and now['exposures'][:-1] == old['exposures']
    assert now['exposures'][-1]['trial_id'] == TRIAL
    original = ledger.mandate(old); actual = ledger.mandate(now)
    deltas = {'trials': 1, 'attempts': 1, 'data_calls': 3, 'seconds': 0, 'storage_bytes': 0}
    for key, delta in deltas.items(): assert actual['budget'][key]-original['budget'][key] == delta
    restored = deepcopy(actual)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = original[key]
    assert restored == original and actual['plan_allocation'] == {'engineering': 80, 'research': 18}
    trial = now['trials'][TRIAL]
    assert trial['status'] == 'completed' and len(trial['attempts']) == 1 and trial['outcome']['finding'] == review
    assert review['status'] == 'blocked_qualification' and not review['source_ready_for_development']
    assert not review['candidate_designed'] and review['candidate_returns'] is None
    for key in ['trials', 'attempts']: assert now['used'][key]-old['used'][key] == 1
    receipt = read_json(SOURCE/'capture-receipt.json'); data = read_json(SOURCE/'recovered-inspection.json')
    assert receipt['calls'] == 3 and now['used']['data_calls']-old['used']['data_calls'] == 3
    assert all(r['status'] == 'received' for r in receipt['sources'])
    roots = ['aer-petroleum-full-report-preparation-v1', 'aer-petroleum-full-report-v1']
    size = sum(p.stat().st_size for name in roots for p in (ROOT/'artifacts'/name).rglob('*') if p.is_file())
    assert now['used']['storage_bytes']-old['used']['storage_bytes'] == size
    assert file_hash(ROOT/'tools/aer_petroleum_full_report.py') == trial['diagnostic_code_ref']['sha256']
    initial = read_json(SOURCE/'inspection.json')
    assert file_hash(ROOT/'tools/aer_petroleum_full_report_read.py') == initial['reader_sha256'] == trial['source_contract']['reader_ref']['sha256']
    assert file_hash(ROOT/'tools/aer_petroleum_full_report_recover.py') == data['reader_sha256']
    assert all(r['status'] == 'inspection_failed' and r['error'] == '26' for r in initial['records'])
    assert data['total_pages_read'] == 186 and data['total_table1_cells'] == 399
    assert all(not r['table1']['differences_from_source96'] for r in data['records'])
    bundles = []; members = []
    for name in roots:
        folder = ROOT/'artifacts'/name; sha = file_hash(folder/'artifact_bundle.json')
        manifest = read_json(store.resolve(sha)); assert manifest == read_json(folder/'artifact_bundle.json')
        for rel, obj in manifest['files'].items():
            assert store.resolve(obj['sha256']).read_bytes() == (folder/rel).read_bytes()
            members.append({'bundle': name, 'file': rel, 'sha256': obj['sha256'], 'actual_nas_bytes_equal': True})
        bundles.append({'name': name, 'sha256': sha, 'members': len(manifest['files'])})
        print(json.dumps({'nas_verified_bundle': name, 'members': len(manifest['files'])}), flush=True)
    audit = {'old97_trials_and_directions_exactly_preserved': True,
        'old_science_rounds_exposure_prefix_confirmations_preserved': True, 'budget_delta': deltas,
        'charged_requests': 3, 'charged_storage_bytes': size, 'nas_verified_members': len(members),
        'initial_failure_and_both_reader_hashes_verified': True, 'pages_read': 186, 'table1_cells_checked': 399,
        'source_findings': read_json(SOURCE/'visual-and-source-findings.json'),
        'source_ready_for_development': False, 'candidate_designed': False, 'candidate_returns': None, 'deployment_allowed': False}
    OUT.mkdir(); write_json(OUT/'lane-before-review.json', before)
    write_json(OUT/'nas-readback.json', {'bundles': bundles, 'members': members}); write_json(OUT/'validation.json', audit)
    bundle = store.freeze_tree(OUT)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (OUT/rel).read_bytes()
    reflection = deepcopy(trial['reflection'])
    reflection['source98_nas_review'] = {'evidence_ref': bundle, 'nas_verified_members': len(members),
        'old97_trials_and_science_preserved': True, 'source_ready_for_development': False}
    ledger.reflect({'trial_id': TRIAL, **reflection, 'learning_refs': [bundle]})
    after = ledger.status(); a = deepcopy(before['state']); b = deepcopy(after['state'])
    for key in ['reflection', 'reflections']: a['trials'][TRIAL][key] = b['trials'][TRIAL][key]
    assert a == b
    handoff = ledger.handoff(compact=True)
    report = {'audit': audit, 'review_ref': bundle, 'source_bundles': bundles, 'handoff': handoff}
    write_json(ROOT/'reports/aer-petroleum-full-report-review.json', report)
    content = f'''# EIA 完整报告及来源边界复盘（98）

完整输入仍未准入，未设计 A209。{review['observed']}

{review['explanation']}

原文定位：三份 PDF 第 2 页分别为 2023-12-28、2024-12-18、2026-06-24 的发布日期；第 6 页均为 Table 1。2023 报告第 41、43、45 页（印刷页 36、38、40）分别说明后续更正处理、其他油品估计和修订政策；第 5 页的基准调整说明不包含本案精确差额。

初次文本选择仅依据库存文字，误把 26 行的 Table 4 也作为 19 行 Table 1，三份报告各在该处中断。原读取器、错误结果、已提取文本与 PDF 警告保留；恢复读取使用实际原页明确的 Table 1 标题，不改原数或科学容差、无新网络请求。两个读取器及实际采集控制器哈希均已核对。

边界：{review['failure_boundary']}

下一步：{review['next_action']}

实际新增 3 请求、{receipt['received_bytes']} 字节原 PDF；来源／准备共计入 {size} 字节。{len(members)} 个归档成员实际 NAS 回读。旧 97 项、方向、失败、使用量、曝光及科学规则保留；本次仅增加 1 工程计划、1 尝试、3 请求上限。中心 98 计划／97 尝试、工程 80／研究 18，无 lease／待执行，下一轮 209；完整评价 0、未来确认 0／2、部署 0。
'''
    (ROOT/'reports/aer-petroleum-full-report-review.md').write_text(content, encoding='utf-8')
    paragraph = ('2026-09-12 后续：98号三份完整EIA报告186页／399格核对，正文支持2026-06-24发布日期；HTML冲突与剩余11处数值差异保留，完整输入未准入、无A209。初始表号误选及旧97项保留，中心98计划／97尝试、工程80／研究18，无lease／待执行。见[完整报告复盘](reports/aer-petroleum-full-report-review.md)。\n\n')
    for relative in ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md']:
        path = ROOT/relative; data = path.read_bytes(); assert '98号三份完整EIA报告'.encode('utf-8') not in data
        addition = paragraph.replace('(reports/', '(../reports/') if relative.startswith('docs/') else paragraph
        pos = data.find(b'\n')+1; path.write_bytes(data[:pos]+b'\n'+addition.encode('utf-8')+data[pos:])
    for relative in ['reports/aer-petroleum-full-report-review.json', 'reports/aer-petroleum-full-report-review.md']:
        obj = store.stage_object(ROOT/relative); store.register_objects([obj])
        assert store.resolve(obj['sha256']).read_bytes() == (ROOT/relative).read_bytes()
    print(json.dumps({'review_ref': bundle, 'nas_verified_members': len(members), 'ledger_sha256': handoff['ledger_sha256']}), flush=True)


def final_checks():
    dest = ROOT/'artifacts/aer-petroleum-full-report-final-checks-v1'; assert not dest.exists()
    status = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True)
    assert sorted(line[3:] for line in status.splitlines()) == sorted(PROJECT)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True)
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); handoff = ledger.handoff(compact=True)
    assert handoff['ledger_sha256'] == read_json(ROOT/'reports/aer-petroleum-full-report-review.json')['handoff']['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials']
    dest.mkdir(); checks = project_check(dest/'project', PROJECT)
    write_json(dest/'validation.json', {'files': checks, 'git_diff_check': 'passed', 'handoff': handoff,
        'new_temporary_fixture_directories': False})
    store = CentralStore(); bundle = store.freeze_tree(dest)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (dest/rel).read_bytes()
    print(json.dumps({'final_checks_ref': bundle, 'project_files': len(checks)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['finding', 'review', 'final-checks'])
    args = parser.parse_args(); {'finding': finding, 'review': main, 'final-checks': final_checks}[args.action]()
