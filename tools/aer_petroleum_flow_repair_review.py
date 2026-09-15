"""Source105 font-boundary findings and independent NAS/state acceptance."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fed_balance_review import project_check
from aer_petroleum_flow_repair import ROOT, OUT, PREP, DISCOVERY, TRIAL, DIRECTION, digest

AUDIT = ROOT/'artifacts/aer-petroleum-flow-repair-review-v1'
PROJECT = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md', 'docs/adaptive-etf-petroleum-flow-repair.md',
    'tools/aer_petroleum_flow_repair.py', 'tools/aer_petroleum_flow_repair_fields.py', 'tools/aer_petroleum_glyphs.py',
    'tools/aer_petroleum_flow_repair_daily.py', 'tools/aer_petroleum_flow_daily.py', 'tools/aer_petroleum_flow_repair_review.py',
    'reports/aer-petroleum-flow-repair.json', 'reports/aer-petroleum-flow-repair-review.json', 'reports/aer-petroleum-flow-repair-review.md']


def finding():
    assert not (OUT/'review.json').exists()
    fields = read_json(OUT/'field-review.json'); diagnosis = read_json(OUT/'font-failure-inspection/diagnosis.json')
    assert not fields['all_current_fields_valid'] and fields['parsed_releases'] == 264 and len(fields['parse_errors']) == 25
    assert fields['independent_original_cells_checked'] == 9228 and fields['identity_checks'] == 3162 and not fields['identity_failures']
    assert diagnosis['failed_reports'] == 25 and diagnosis['all_failures_same_utf16_type0_font_rejection']
    preserved = read_json(OUT/'previous104-preservation.json')['preserved_reports']; assert len(preserved) == 262
    records = {r['data_week']: r for r in read_json(OUT/'original-flow-vintages.json')['releases']}
    assert records['2023-11-03']['parse_status'] == 'parsed' and records['2023-11-03']['schema'] == 'pre_transfers'
    assert records['2026-02-27']['parse_status'] == 'parsed' and records['2026-02-27']['values']['crude_spr_stock_change'] == 0
    assert fields['text_approximation_differences'] == [{'data_week': '2026-02-27', 'field': 'crude_spr_stock_change', 'text_only': 89, 'positioned': 0}]
    assert not (OUT/'market').exists() and not (OUT/'daily-validation.json').exists()
    observed = '原104号两处问题在真实原页修复；完整289期重新检查，264期／9,228个当期值及3,162项表内关系通过。262期原104号成功值及等式记录逐项相同；其余25期在新增读取器的字体门停止，未发生已验证值差异。'
    explanation = ('25期均使用可解释的Type0／UTF-16-BE字体，新读取器只接受Type1／TrueType，故在字体登记处拒绝。'
        '逐份重新定位了同一异常，并保存字体字节、CMap映射及实际宽度；原件包含可读航煤行等内容，不是数据缺失或负收益。'
        '字距重建能读出2026-02-27的当期0，同日补发版式能保留2023-11-03旧33行；这两项修复没有完成全来源准入。'
        '市场617成员及1,222日检查尚未执行，原104失败和费用不退款。')
    boundary = '完整流量输入未准入；25期复合字体尚未在本读取器验证，不能用264期替代289期。原取整／口径／保留版本、库存13处失败、六周勘误及首发与部署边界不变。'
    next_action = ('用已定位的25份原字体对象冻结Type0水平UTF-16-BE字符及CMap／字宽支持，保留多码位映射的原字节语义；'
        '先检查这些实际字体，再在同账本有界修复中重验全部289期、原成功值和原1,222日／43载体范围。无需新下载，不设计A209或修改等式容差。')
    review = {'status': 'blocked_qualification', 'execution_status': 'complete_source_scan_with_font_gate_failures',
        'source_ready_for_development': False, 'candidate_designed': False, 'candidate_returns': None,
        'first_vintage_certified': False, 'deployment_qualified': False, 'new_network_requests': 0,
        'observed': observed, 'explanation': explanation, 'failure_boundary': boundary, 'next_action': next_action,
        'memory_application': read_json(DISCOVERY/'discovery.json')['memory_application'],
        'reopen_condition': 'An exact Type0/CMap reader correction verified against the already archived failing originals, retaining the full source and market gates.',
        'old104_two_failures_corrected_in_new_run_only': True, 'old104_successful_reports_checked_equal': 262,
        'parsed_originals': 264, 'current_cells_checked': 9228, 'own_identity_checks': 3162, 'font_failures': 25,
        'daily_and_market_validation_executed': False, 'all_original_failure_records_preserved': True}
    write_json(OUT/'review.json', review); print(json.dumps(review, ensure_ascii=False), flush=True)


def review():
    assert not AUDIT.exists()
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); now = before['state']; handoff = ledger.handoff(compact=True)
    published = read_json(ROOT/'reports/aer-petroleum-flow-repair.json'); result = read_json(OUT/'review.json')
    assert before['sha256'] == published['handoff']['ledger_sha256'] and published['result'] == result
    assert handoff['new_trials'] == 105 and handoff['next_round'] == 209 and handoff['lease'] is None and not handoff['pending_trials']
    assert handoff['plan_allocation'] == {'engineering': 87, 'research': 18} and not handoff['deployment_allowed']
    original = read_json(PREP/'lane-before-protection.json'); protected = original['protected_fields_sha256']
    assert digest({k: v for k, v in now['trials'].items() if k != TRIAL}) == protected['trials']
    assert digest({k: v for k, v in now['directions'].items() if k != DIRECTION}) == protected['directions']
    for key in ['rounds', 'confirmations']: assert digest(now[key]) == protected[key]
    assert digest(now['exposures'][:-1]) == protected['exposures'] and now['exposures'][-1]['trial_id'] == TRIAL
    assert digest(now['versions'][:-1]) == original['old_versions_sha256']
    actual = deepcopy(ledger.mandate(now)); old = original['mandate']; resources = read_json(PREP/'resource-evidence.json')
    delta = {'trials': 1, 'attempts': 1, 'data_calls': 0, 'seconds': 0, 'storage_bytes': resources['storage_ceiling_increment']}
    for key, value in delta.items(): assert actual['budget'][key]-old['budget'][key] == value
    for key in ['budget', 'plan_allocation', 'requirements_ref']: actual[key] = old[key]
    assert actual == old
    trial = now['trials'][TRIAL]; assert trial['status'] == 'completed' and len(trial['attempts']) == 1 and trial['outcome']['finding'] == result
    for key in ['trials', 'attempts']: assert now['used'][key]-original['used'][key] == 1
    assert now['used']['data_calls'] == original['used']['data_calls']
    size = sum(p.stat().st_size for directory in [OUT, PREP, DISCOVERY] for p in directory.rglob('*') if p.is_file())
    assert now['used']['storage_bytes']-original['used']['storage_bytes'] == size
    keys = [('aer_petroleum_flow_repair_fields.py', 'field_parser_ref'), ('aer_petroleum_glyphs.py', 'glyph_reader_ref'),
        ('aer_petroleum_flow_repair_daily.py', 'daily_validator_ref'), ('aer_petroleum_flow_daily.py', 'daily_helper_ref'), ('aer_petroleum_flow_fields.py', 'field_schema_ref')]
    for name, key in keys: assert file_hash(ROOT/'tools'/name) == trial['source_contract'][key]['sha256'] == file_hash(OUT/name)
    assert file_hash(ROOT/'tools/aer_petroleum_flow_repair.py') == trial['diagnostic_code_ref']['sha256']
    current = (OUT/'aer_petroleum_flow_daily.py').read_text(encoding='utf-8')
    reverted = current.replace("def main(*, output=OUT, trial_id='AER-PETROLEUM-FLOW-INPUT-104'):\n    OUT = Path(output)", 'def main():').replace("state['trials'][trial_id]", "state['trials']['AER-PETROLEUM-FLOW-INPUT-104']")
    assert reverted == (OUT/'source104/aer_petroleum_flow_daily.py').read_text(encoding='utf-8')
    AUDIT.mkdir()
    command = ['powershell', '-NoProfile', '-File', str(ROOT/'tools/Manage-ResearchTemporary.ps1'), '-Action', 'Create',
        '-Workspace', str(ROOT), '-Owner', 'source105-nas-restore']
    created = json.loads(subprocess.check_output(command, cwd=ROOT, encoding='utf-8-sig'))
    temporary = Path(created['root']); assert temporary.resolve().is_relative_to(ROOT/'artifacts')
    write_json(AUDIT/'temporary-created.json', created)
    members = []; bundles = []
    for directory in [DISCOVERY, PREP, OUT]:
        sha = file_hash(directory/'artifact_bundle.json'); manifest = read_json(store.resolve(sha)); assert manifest == read_json(directory/'artifact_bundle.json')
        restored = temporary/directory.name; receipt = store.restore_tree(sha, restored); assert receipt['files'] == len(manifest['files'])
        for name, obj in manifest['files'].items():
            assert file_hash(restored/name) == obj['sha256'] and (restored/name).read_bytes() == (directory/name).read_bytes()
            members.append({'bundle': directory.name, 'file': name, 'sha256': obj['sha256'], 'restored_bytes_equal': True})
        bundles.append({'name': directory.name, 'sha256': sha, 'restored_members': len(manifest['files'])})
        print(json.dumps({'restored_bundle': directory.name, 'members': len(manifest['files'])}), flush=True)
    restored = temporary/OUT.name
    assert read_json(restored/'field-review.json')['parsed_releases'] == 264
    assert read_json(restored/'font-failure-inspection/diagnosis.json')['all_failures_same_utf16_type0_font_rejection']
    assert not read_json(restored/'source104/field-review.json')['all_current_fields_valid']
    assert read_json(restored/'source99/field-review.json')['old13_failures_exactly_preserved']
    cleanup = command[:]; cleanup[cleanup.index('Create')] = 'Inspect'; cleanup += ['-Root', str(temporary), '-ProtectedPath', str(OUT)]
    inspection = json.loads(subprocess.check_output(cleanup, cwd=ROOT, encoding='utf-8-sig')); assert inspection['status'] == 'eligible_after_verification'
    cleanup[cleanup.index('Inspect')] = 'Clean'; cleanup += ['-Verified']
    cleaned = json.loads(subprocess.check_output(cleanup, cwd=ROOT, encoding='utf-8-sig')); assert cleaned['status'] == 'cleaned' and not temporary.exists()
    write_json(AUDIT/'cleanup.json', {'inspection': inspection, 'result': cleaned, 'formal_sources_preserved': True})
    audit = {'old104_trials_and_directions_exactly_preserved': True, 'rounds_exposure_prefix_confirmations_and_science_preserved': True,
        'old104_failures_preserved_with_new_corrections': True, 'old104_successful_reports_checked_equal': 262,
        'all25_failures_same_font_reader_boundary': True, 'daily_helper_change_only_output_and_trial_identity': True,
        'budget_delta': delta, 'charged_storage_bytes': size, 'new_network_requests': 0, 'nas_restored_members': len(members),
        'temporary_restore_cleaned': True, 'source_ready_for_development': False, 'candidate_designed': False, 'candidate_returns': None, 'deployment_allowed': False}
    write_json(AUDIT/'nas-restore.json', {'bundles': bundles, 'members': members}); write_json(AUDIT/'validation.json', audit)
    bundle = store.freeze_tree(AUDIT)
    for name, obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert store.resolve(obj['sha256']).read_bytes() == (AUDIT/name).read_bytes()
    assert ledger.status() == before
    reflection = deepcopy(trial['reflection']); reflection['source105_nas_review'] = {'evidence_ref': bundle, **audit}
    ledger.reflect({'trial_id': TRIAL, **reflection, 'learning_refs': [bundle]})
    after = ledger.status(); a = deepcopy(now); b = deepcopy(after['state'])
    for key in ['reflection', 'reflections']: a['trials'][TRIAL][key] = b['trials'][TRIAL][key]
    assert a == b
    handoff = ledger.handoff(compact=True)
    report = {'audit': audit, 'review_ref': bundle, 'source_bundles': bundles, 'handoff': handoff}
    write_json(ROOT/'reports/aer-petroleum-flow-repair-review.json', report)
    text = f'''# 供应流量解析修复及字体边界复盘（105）

完整流量输入尚未准入，未设计A209，候选收益N/A。

{result['observed']}

{result['explanation']}

字体检查已覆盖全部25个失败原件，并逐份复现相同拒绝位置；记录原字节、UTF-16-BE字符、CMap映射和字宽。不能通过忽略复合字体行来准入。六份预览的214格／74等式只说明样本通过，完整扫描揭示了样本未覆盖的字体边界。初次预览对页脚Form的拒绝与后续递归读取修复均保留。

{result['failure_boundary']}

下一步：{result['next_action']}

本项复用596个来源／旧结果成员，0新请求；计划中的617个市场成员没有复制，日度验证未执行。新增1工程计划、1尝试和{resources['storage_ceiling_increment']}字节存储上限，原秒数／请求上限不变；实际扣存储{size}字节。{len(members)}个NAS成员已实际恢复核对，临时恢复副本已清理。旧104项及全部科学边界、预算消耗、失败和已看样本保留。

中心105计划／104尝试、工程87／研究18，无lease／待执行；下一轮209、开发母方向15、完整评价0、未来确认0／2、部署0。替代目标未实现。
'''
    (ROOT/'reports/aer-petroleum-flow-repair-review.md').write_text(text, encoding='utf-8')
    paragraph = ('2026-09-12 后续：105号修复原两处解析问题，264期／9,228格通过；25期复合字体拒绝已逐份定位，完整流量／日度输入未准入，无A209。'
        '105计划／104尝试、工程87／研究18，无lease／待执行，旧失败保留；见[字体边界复盘](reports/aer-petroleum-flow-repair-review.md)。继续须支持已确认的原字体并保持完整范围。\n\n')
    for relative in ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md']:
        path = ROOT/relative; raw = path.read_bytes(); assert '105号修复'.encode('utf-8') not in raw
        addition = paragraph.replace('(reports/', '(../reports/') if relative.startswith('docs/') else paragraph
        pos = raw.find(b'\n')+1; path.write_bytes(raw[:pos]+b'\n'+addition.encode('utf-8')+raw[pos:])
    for relative in ['reports/aer-petroleum-flow-repair-review.json', 'reports/aer-petroleum-flow-repair-review.md']:
        obj = store.stage_object(ROOT/relative); store.register_objects([obj]); assert store.resolve(obj['sha256']).read_bytes() == (ROOT/relative).read_bytes()
    print(json.dumps({'review_ref': bundle, 'nas_restored_members': len(members), 'handoff': handoff}, ensure_ascii=False), flush=True)


def final_checks():
    destination = ROOT/'artifacts/aer-petroleum-flow-repair-final-checks-v1'; assert not destination.exists()
    status = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True)
    assert sorted(line[3:] for line in status.splitlines()) == sorted(PROJECT)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True)
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); handoff = ledger.handoff(compact=True)
    assert handoff['ledger_sha256'] == read_json(ROOT/'reports/aer-petroleum-flow-repair-review.json')['handoff']['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials']
    destination.mkdir(); checks = project_check(destination/'project', PROJECT)
    write_json(destination/'validation.json', {'files': checks, 'git_diff_check': 'passed', 'handoff': handoff,
        'restore_temporary_cleaned': read_json(AUDIT/'validation.json')['temporary_restore_cleaned']})
    store = CentralStore(); bundle = store.freeze_tree(destination)
    for name, obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert store.resolve(obj['sha256']).read_bytes() == (destination/name).read_bytes()
    print(json.dumps({'final_checks_ref': bundle, 'project_files': len(checks)}), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('action', choices=['finding', 'review', 'final-checks'])
    {'finding': finding, 'review': review, 'final-checks': final_checks}[ap.parse_args().action]()
