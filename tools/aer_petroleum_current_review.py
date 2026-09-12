"""Source99 findings and NAS acceptance for the exact current-only input scope."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import subprocess

import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fed_balance_review import project_check

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-petroleum-current-review-v1'
SOURCE = ROOT/'artifacts/aer-petroleum-current-input-v1'
TRIAL = 'AER-PETROLEUM-CURRENT-INPUT-99'
PROJECT = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
    'docs/adaptive-etf-petroleum-current-input.md', 'tools/aer_petroleum_current_input.py',
    'tools/aer_petroleum_current_fields.py', 'tools/aer_petroleum_current_daily.py',
    'tools/aer_petroleum_current_review.py', 'reports/aer-petroleum-current-input.json',
    'reports/aer-petroleum-current-review.json', 'reports/aer-petroleum-current-review.md']


def finding():
    assert not (SOURCE/'review.json').exists()
    fields = read_json(SOURCE/'field-review.json')
    daily = read_json(SOURCE/'daily-validation.json') if (SOURCE/'daily-validation.json').exists() else None
    ready = fields['all_current_fields_valid'] and daily is not None and daily['full_daily_and_market_validation_passed']
    if ready:
        assert fields['raw_audit_cells'] == 38437 and fields['current_stock_cells'] == 5491
        assert fields['current_identity_checks'] == 1445 and fields['old13_failures_exactly_preserved']
        assert fields['known_later_errata_weeks'] == 6 and len(fields['date_exceptions']) == 1
        assert daily['daily_rows'] == 1222 and daily['fields'] == 19 and daily['daily_field_cells_checked'] == 23218
        assert daily['boundary_clock_checks'] == 861 and daily['reference_and_change_features_excluded']
        assert read_json(SOURCE/'market-reuse.json')['count'] == 617
        market = read_json(SOURCE/'market-input-check.json')
        assert market['base_target_cells_equal'] == 52546 and market['component_mask_cells_equal'] == 52546
        doc = read_json(SOURCE/'original-vintages.json'); frame = pd.read_parquet(SOURCE/'daily-current-stocks.parquet')
        all_fields = {f'{f}_{c}' for f in doc['fields'] for c in doc['columns']}
        expected = [f'{f}_current' for f in doc['fields']]
        assert [c for c in frame if c in all_fields] == expected
    observed = f"读取{fields['parsed_releases']}期、核对{fields['raw_audit_cells']}个原表格与{fields['current_stock_cells']}个当期库存格；原13处比较差异、六周后续丙烷勘误标记及一处有完整PDF依据的日期例外保留。"
    if ready:
        observed += '1222日／19字段的23218格与独立逐日读取一致，861个时钟边界检查通过；617个真实市场成员复用，43载体及52546个Base目标／组件标记一致。'
    else:
        observed += '逐字段或完整日度／市场门尚未通过，具体失败保留于字段和日度验收文件。'
    review = {'status': 'inconclusive' if ready else 'blocked_qualification',
        'execution_status': 'complete_current_field_daily_market_validation' if ready else 'current_input_gate_failed',
        'source_ready_for_development': ready, 'reported_current_input_admitted': ready,
        'all_original_133_fields_qualified': False, 'candidate_designed': False, 'candidate_returns': None,
        'economic_mechanism_and_carrier_mapping_certified': False, 'first_vintage_certified': False, 'deployment_qualified': False,
        'observed': observed,
        'explanation': '新合同只验证每期实际刊载的当期库存估计量，独立保留原全部133格；参考值、刊载变化和百分比均未进入日度经济字段。原比较算术容差仍为0.1，原13处失败没有改写；六周旧丙烷原值也未按后来的更正回填。单一日期例外按完整PDF第2页及目录共同确定，原HTML字面和旧身份失败保留。' if ready else '原失败没有改写；本次当前字段或日度／市场验证未完成，通过稀疏字段或修订说明不足以授予输入资格。',
        'failure_boundary': '输入语义为保留报告估计量，不是真实物理库存或不可变首发；精确剩余11处修订仍未知。条件时点不是实际首次公开／送达证明。159981的完整历史指数持约、具体油价暴露和独立经济机制尚未认证；本轮无公式、账户或候选收益，不能因为19字段通过就宣称原133字段门、经济资格或部署通过。',
        'memory_application': read_json(ROOT/'reports/aer-petroleum-full-report.json')['result']['memory_application']+
            ' Source99 explicitly retains original failures; current-field qualification does not prove novelty relative to H10/H11/R13 or true carrier exposure.',
        'next_action': '先用中心storage search精确核对战略／商业石油库存相关旧机制与具体基金载体合同，完成经济独立性和历史敞口映射；只有这些要求与所需数据共同成立，才另行冻结A209公式、比较和判断规则。不得把工业金属库存短缺简单换成石油或用真实信息缺失的代理冒充新机制。' if ready else '依据本项具体字段／时钟／市场失败定位原因，保留原件和失败；只有新证据支持时才同账本冻结后续修复，不重复已通过来源采集、不凭不完整输入设计A209。',
        'reopen_condition': '精确历史排重和真实载体经济映射需有可核验原文；本19字段条件范围外的新信息，须先独立完成数据准备和预注册。' if ready else '仅具体原件或语义错误证据支持后续同账本修复。',
        'logical_requests': 0, 'original_releases': fields['parsed_releases'], 'raw_cells_checked': fields['raw_audit_cells'],
        'admitted_current_fields': 19 if ready else 0, 'daily_current_cells': 23218 if ready else 0,
        'original_13_comparison_failures_preserved': fields['old13_failures_exactly_preserved'],
        'all_old_scientific_gates_and_future_confirmations_preserved': True}
    write_json(SOURCE/'review.json', review)
    print(json.dumps({'source_ready_for_development': ready, 'raw_cells': fields['raw_audit_cells'],
        'daily_current_cells': review['daily_current_cells'], 'economic_mapping_certified': False}))


def main():
    assert not OUT.exists()
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); handoff = ledger.handoff(compact=True)
    published = read_json(ROOT/'reports/aer-petroleum-current-input.json'); review = read_json(SOURCE/'review.json')
    assert before['sha256'] == published['handoff']['ledger_sha256'] and published['result'] == review
    assert handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing']
    assert handoff['next_round'] == 209 and handoff['new_trials'] == 99 and not handoff['deployment_allowed']
    old = read_json(ROOT/'artifacts/aer-petroleum-current-preparation-v1/lane-before.json')['state']
    now = before['state']; assert len(old['trials']) == 98 and len(now['trials']) == 99
    for key, value in old['trials'].items(): assert now['trials'][key] == value
    for key, value in old['directions'].items(): assert now['directions'][key] == value
    for key in ['rounds', 'confirmations']: assert now[key] == old[key]
    assert now['versions'][:-1] == old['versions'] and now['exposures'][:-1] == old['exposures']
    assert now['exposures'][-1]['trial_id'] == TRIAL
    original = ledger.mandate(old); actual = ledger.mandate(now)
    deltas = {'trials': 1, 'attempts': 1, 'data_calls': 0, 'seconds': 0, 'storage_bytes': 134217728}
    for key, delta in deltas.items(): assert actual['budget'][key]-original['budget'][key] == delta
    restored = deepcopy(actual)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = original[key]
    assert restored == original and actual['plan_allocation'] == {'engineering': 81, 'research': 18}
    trial = now['trials'][TRIAL]
    assert trial['status'] == 'completed' and len(trial['attempts']) == 1 and trial['outcome']['finding'] == review
    for key in ['trials', 'attempts']: assert now['used'][key]-old['used'][key] == 1
    assert now['used']['data_calls'] == old['used']['data_calls']
    reused = read_json(SOURCE/'source-reuse.json'); assert reused['count'] == 593 and reused['complete']
    roots = ['aer-petroleum-current-preparation-v1', 'aer-petroleum-current-input-v1']
    size = sum(p.stat().st_size for name in roots for p in (ROOT/'artifacts'/name).rglob('*') if p.is_file())
    assert now['used']['storage_bytes']-old['used']['storage_bytes'] == size
    assert file_hash(ROOT/'tools/aer_petroleum_current_input.py') == trial['diagnostic_code_ref']['sha256']
    assert file_hash(ROOT/'tools/aer_petroleum_current_fields.py') == trial['source_contract']['fields_parser_ref']['sha256']
    assert file_hash(ROOT/'tools/aer_petroleum_current_daily.py') == trial['source_contract']['daily_validator_ref']['sha256']
    fields = read_json(SOURCE/'field-review.json')
    assert fields['parser_sha256'] == trial['source_contract']['fields_parser_ref']['sha256']
    daily = read_json(SOURCE/'daily-validation.json') if (SOURCE/'daily-validation.json').exists() else None
    if review['source_ready_for_development']:
        assert fields['all_current_fields_valid'] and daily['full_daily_and_market_validation_passed']
        assert fields['old13_failures_exactly_preserved'] and daily['fields'] == 19
        assert read_json(SOURCE/'market-reuse.json')['count'] == 617
    bundles = []; members = []
    for name in roots:
        folder = ROOT/'artifacts'/name; sha = file_hash(folder/'artifact_bundle.json')
        manifest = read_json(store.resolve(sha)); assert manifest == read_json(folder/'artifact_bundle.json')
        for rel, obj in manifest['files'].items():
            assert store.resolve(obj['sha256']).read_bytes() == (folder/rel).read_bytes()
            members.append({'bundle': name, 'file': rel, 'sha256': obj['sha256'], 'actual_nas_bytes_equal': True})
            if len(members) % 400 == 0: print(json.dumps({'nas_members_verified': len(members)}), flush=True)
        bundles.append({'name': name, 'sha256': sha, 'members': len(manifest['files'])})
    audit = {'old98_trials_and_directions_exactly_preserved': True,
        'old_science_rounds_exposure_prefix_confirmations_preserved': True, 'budget_delta': deltas,
        'charged_requests': 0, 'charged_storage_bytes': size, 'nas_verified_members': len(members),
        'actual_controller_and_parser_validator_hashes_verified': True, 'field_validation': fields, 'daily_validation': daily,
        'source_ready_for_development': review['source_ready_for_development'], 'all_original_133_fields_qualified': False,
        'candidate_designed': False, 'candidate_returns': None, 'economic_mapping_qualified': False, 'deployment_allowed': False}
    OUT.mkdir(); write_json(OUT/'lane-before-review.json', before)
    write_json(OUT/'nas-readback.json', {'bundles': bundles, 'members': members}); write_json(OUT/'validation.json', audit)
    bundle = store.freeze_tree(OUT)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (OUT/rel).read_bytes()
    reflection = deepcopy(trial['reflection'])
    reflection['source99_nas_review'] = {'evidence_ref': bundle, 'nas_verified_members': len(members),
        'old98_trials_and_science_preserved': True, 'source_ready_for_development': review['source_ready_for_development']}
    ledger.reflect({'trial_id': TRIAL, **reflection, 'learning_refs': [bundle]})
    after = ledger.status(); a = deepcopy(before['state']); b = deepcopy(after['state'])
    for key in ['reflection', 'reflections']: a['trials'][TRIAL][key] = b['trials'][TRIAL][key]
    assert a == b
    handoff = ledger.handoff(compact=True)
    report = {'audit': audit, 'review_ref': bundle, 'source_bundles': bundles, 'handoff': handoff}
    write_json(ROOT/'reports/aer-petroleum-current-review.json', report)
    verdict = '当期19字段的保留版本条件输入通过' if review['source_ready_for_development'] else '当期字段完整输入未准入'
    content = f'''# EIA 当期刊载库存输入复盘（99）

{verdict}，无 A209、账户或候选收益。{review['observed']}

{review['explanation']}

边界：{review['failure_boundary']}

下一步：{review['next_action']}

本项复用 593 个来源成员，实际新增网络请求为零；通过字段门后才复制完整市场的 617 个成员，并使用实际 provider 配置、六份权限回执和原首日／零量规则复验。来源准备与运行证据共计入 {size} 字节，NAS 实际回读 {len(members)} 个归档成员；采集／解析／日度校验代码均绑定冻结哈希。

同账本仅追加一项工程计划、一次尝试及 128 MiB 存储上限，其他资源及所有旧 98 项、方向、使用量、曝光、科学要求不变。中心 99 计划／98 尝试、工程 81／研究 18，无 lease／待执行，下一经济轮 209；完整评价 0、未来确认 0／2、部署 0。
'''
    (ROOT/'reports/aer-petroleum-current-review.md').write_text(content, encoding='utf-8')
    paragraph = (f'2026-09-12 后续：99号{verdict}；原133字段门及13处比较失败保留，无A209，经济映射／首发未认证。中心99计划／98尝试、工程81／研究18，无lease／待执行，下一轮209。见[当期库存输入复盘](reports/aer-petroleum-current-review.md)。\n\n')
    for relative in ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md']:
        path = ROOT/relative; data = path.read_bytes(); assert '2026-09-12 后续：99号'.encode('utf-8') not in data
        addition = paragraph.replace('(reports/', '(../reports/') if relative.startswith('docs/') else paragraph
        pos = data.find(b'\n')+1; path.write_bytes(data[:pos]+b'\n'+addition.encode('utf-8')+data[pos:])
    for relative in ['reports/aer-petroleum-current-review.json', 'reports/aer-petroleum-current-review.md']:
        obj = store.stage_object(ROOT/relative); store.register_objects([obj])
        assert store.resolve(obj['sha256']).read_bytes() == (ROOT/relative).read_bytes()
    print(json.dumps({'review_ref': bundle, 'nas_verified_members': len(members),
        'ledger_sha256': handoff['ledger_sha256'], 'source_ready_for_development': review['source_ready_for_development']}), flush=True)


def final_checks():
    dest = ROOT/'artifacts/aer-petroleum-current-final-checks-v1'; assert not dest.exists()
    status = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True)
    assert sorted(line[3:] for line in status.splitlines()) == sorted(PROJECT)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True)
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); handoff = ledger.handoff(compact=True)
    assert handoff['ledger_sha256'] == read_json(ROOT/'reports/aer-petroleum-current-review.json')['handoff']['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials']
    dest.mkdir(); checks = project_check(dest/'project', PROJECT)
    write_json(dest/'validation.json', {'files': checks, 'git_diff_check': 'passed', 'handoff': handoff, 'new_temporary_fixture_directories': False})
    store = CentralStore(); bundle = store.freeze_tree(dest)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (dest/rel).read_bytes()
    print(json.dumps({'final_checks_ref': bundle, 'project_files': len(checks)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['finding', 'review', 'final-checks'])
    args = parser.parse_args(); {'finding': finding, 'review': main, 'final-checks': final_checks}[args.action]()
