"""Source106 observed findings and independent NAS/ledger acceptance."""
from copy import deepcopy
from pathlib import Path
import argparse
import ast
import json
import subprocess
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fed_balance_review import project_check
from aer_petroleum_font_repair import ROOT, OUT, PREP, DISCOVERY, TRIAL, DIRECTION, CODE, digest

AUDIT = ROOT/'artifacts/aer-petroleum-font-repair-review-v1'
PROJECT = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md', 'docs/adaptive-etf-petroleum-font-repair.md',
    'tools/aer_petroleum_flow_repair_fields.py', 'tools/aer_petroleum_glyphs.py', 'tools/aer_petroleum_font_fields.py',
    'tools/aer_petroleum_font_daily.py', 'tools/aer_petroleum_font_repair.py', 'tools/aer_petroleum_font_review.py',
    'reports/aer-petroleum-font-repair.json', 'reports/aer-petroleum-font-repair-review.json', 'reports/aer-petroleum-font-repair-review.md']


def finding():
    assert not (OUT/'review.json').exists()
    fields = read_json(OUT/'field-review.json'); daily = read_json(OUT/'daily-validation.json'); market = read_json(OUT/'market-input-check.json')
    plan = read_json(OUT/'plan.json')
    for path in CODE: assert file_hash(path) == plan['source_contract']['code_refs'][path.name]['sha256'] == file_hash(OUT/path.name)
    assert fields['parser_sha256'] == file_hash(CODE[1]) and fields['glyph_reader_sha256'] == file_hash(CODE[2])
    assert read_json(OUT/'runtime-verification.json')['actual_frozen_runtime_matches']
    assert fields['all_current_fields_valid'] and fields['parsed_releases'] == 289 and fields['independent_original_cells_checked'] == 10097
    assert fields['identity_checks'] == 3459 and not fields['parse_errors'] and not fields['identity_failures']
    for number, count in [(104, 287), (105, 264)]:
        check = read_json(OUT/f'previous{number}-preservation.json')
        assert check[f'successful{number}_reports'] == count and len(check['preserved_reports']) == count and check['all_old_successful_values_and_checks_equal']
    assert daily['full_daily_and_market_validation_passed'] and daily['daily_field_cells_checked'] == 45214 and daily['boundary_clock_checks'] == 861
    assert market['calendar_sessions'] == 1222 and market['carriers'] == 43 and market['base_target_cells_equal'] == 52546
    assert len(market['permission_receipts']) == 6 and read_json(OUT/'market-reuse.json')['count'] == 617
    assert daily['same_original99_source_selection_all_days'] and not daily['cross_regime_change_feature_qualified']
    review = {'status': 'inconclusive', 'execution_status': 'complete_current_flow_daily_market_validation',
        'source_ready_for_development': True, 'candidate_designed': False, 'candidate_returns': None,
        'first_vintage_certified': False, 'deployment_qualified': False, 'economic_mechanism_and_carrier_mapping_certified': False,
        'new_network_requests': 0, 'parsed_originals': 289, 'current_cells_checked': 10097, 'own_identity_checks': 3459,
        'old104_successful_reports_preserved': 287, 'old105_successful_reports_preserved': 264,
        'daily_rows': 1222, 'daily_current_cells': 45214, 'publication_boundary_checks': 861,
        'observed': '全部289期／10,097个当期流量格、3,459项表内关系通过；104号287期及105号264期成功值和等式记录逐项相同。1,222日／37字段共45,214格与独立原格读取一致，861个时钟边界及全部43载体／52,546个Base目标通过。',
        'explanation': '原25期字体拒绝由固定双字节Identity-H与一个字形对应多Unicode字符的读取支持修复；原失败未覆盖。PDF原字宽、位置和独立pdfplumber单元格一致。原104号补发旧33行及跨列字距修复保留。全部617市场成员按NAS哈希恢复，六份8000积分以内权限回执及首日／零量禁交易语义重新核对；未运行候选账户。',
        'failure_boundary': '只准入保留版本和保守发布日期界限下的当期流量；Products Supplied是平衡推算而非实测消费。新旧转移／丙烷口径、产量精度及引入前四字段缺失保留，跨口径变化特征未认证。原库存13处比较差异、六周后来勘误、2026日期HTML冲突及首发不变性边界保持。载体经济映射、独立机制、开发功效、完整评价、未来确认及部署均未通过。',
        'next_action': '在本完整输入范围上实时storage search重开精确石油流量与载体旧机制，核对原基金合同和真实经济暴露；若形成独立且输入齐备的经济命题，再冻结A209公式、控制及判断规则。不得以产品供应量直接当终端需求、跨口径跳变或三ETF缺失选约代理构造策略。',
        'reopen_condition': 'Source106完整条件输入已完成，无需重跑；任何范围外输入或跨口径用途须有新来源证据，经济研究另行预注册。',
        'memory_application': read_json(DISCOVERY/'discovery.json')['memory_application'],
        'all_old_failure_records_preserved': True}
    write_json(OUT/'review.json', review); print(json.dumps(review, ensure_ascii=False), flush=True)


def review():
    assert not AUDIT.exists()
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); now = before['state']; handoff = ledger.handoff(compact=True)
    published = read_json(ROOT/'reports/aer-petroleum-font-repair.json'); result = read_json(OUT/'review.json')
    assert before['sha256'] == published['handoff']['ledger_sha256'] and published['result'] == result
    assert handoff['new_trials'] == 106 and handoff['next_round'] == 209 and handoff['lease'] is None and not handoff['pending_trials']
    assert handoff['plan_allocation'] == {'engineering': 88, 'research': 18} and not handoff['deployment_allowed']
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
    for path in CODE: assert file_hash(path) == trial['source_contract']['code_refs'][path.name]['sha256'] == file_hash(OUT/path.name)
    assert file_hash(ROOT/'tools/aer_petroleum_flow_daily.py') == file_hash(ROOT/'artifacts/aer-petroleum-flow-repair-input-v1/aer_petroleum_flow_daily.py')
    def parse_ast(path):
        node = next(n for n in ast.parse(path.read_text(encoding='utf-8')).body if isinstance(n, ast.FunctionDef) and n.name == 'parse')
        return ast.dump(node, include_attributes=False)
    assert parse_ast(CODE[1]) == parse_ast(OUT/'source105/aer_petroleum_flow_repair_fields.py')
    AUDIT.mkdir()
    command = ['powershell', '-NoProfile', '-File', str(ROOT/'tools/Manage-ResearchTemporary.ps1'), '-Action', 'Create', '-Workspace', str(ROOT), '-Owner', 'source106-nas-restore']
    created = json.loads(subprocess.check_output(command, cwd=ROOT, encoding='utf-8-sig')); temporary = Path(created['root'])
    assert temporary.resolve().is_relative_to(ROOT/'artifacts'); write_json(AUDIT/'temporary-created.json', created)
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
    assert read_json(restored/'field-review.json')['parsed_releases'] == 289 and read_json(restored/'daily-validation.json')['full_daily_and_market_validation_passed']
    assert not read_json(restored/'source105/field-review.json')['all_current_fields_valid'] and len(read_json(restored/'source105/field-review.json')['parse_errors']) == 25
    assert not read_json(restored/'source104/field-review.json')['all_current_fields_valid'] and read_json(restored/'source99/field-review.json')['old13_failures_exactly_preserved']
    cleanup = command[:]; cleanup[cleanup.index('Create')] = 'Inspect'; cleanup += ['-Root', str(temporary), '-ProtectedPath', str(OUT)]
    inspection = json.loads(subprocess.check_output(cleanup, cwd=ROOT, encoding='utf-8-sig')); assert inspection['status'] == 'eligible_after_verification'
    cleanup[cleanup.index('Inspect')] = 'Clean'; cleanup += ['-Verified']
    cleaned = json.loads(subprocess.check_output(cleanup, cwd=ROOT, encoding='utf-8-sig')); assert cleaned['status'] == 'cleaned' and not temporary.exists()
    write_json(AUDIT/'cleanup.json', {'inspection': inspection, 'result': cleaned, 'formal_sources_preserved': True})
    audit = {'old105_trials_and_directions_exactly_preserved': True, 'rounds_exposure_prefix_confirmations_and_science_preserved': True,
        'old104_and105_failure_records_preserved': True, 'old104_successful_reports_equal': 287, 'old105_successful_reports_equal': 264,
        'field_parse_body_ast_unchanged_from105': True, 'daily_validator_bytes_unchanged_from105': True,
        'budget_delta': delta, 'charged_storage_bytes': size, 'new_network_requests': 0, 'nas_restored_members': len(members),
        'temporary_restore_cleaned': True, 'source_ready_for_development': True, 'candidate_designed': False, 'candidate_returns': None, 'deployment_allowed': False}
    write_json(AUDIT/'nas-restore.json', {'bundles': bundles, 'members': members}); write_json(AUDIT/'validation.json', audit)
    bundle = store.freeze_tree(AUDIT)
    for name, obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert store.resolve(obj['sha256']).read_bytes() == (AUDIT/name).read_bytes()
    assert ledger.status() == before
    reflection = deepcopy(trial['reflection']); reflection['source106_nas_review'] = {'evidence_ref': bundle, **audit}
    ledger.reflect({'trial_id': TRIAL, **reflection, 'learning_refs': [bundle]})
    after = ledger.status(); a = deepcopy(now); b = deepcopy(after['state'])
    for key in ['reflection', 'reflections']: a['trials'][TRIAL][key] = b['trials'][TRIAL][key]
    assert a == b
    handoff = ledger.handoff(compact=True)
    report = {'audit': audit, 'review_ref': bundle, 'source_bundles': bundles, 'handoff': handoff}
    write_json(ROOT/'reports/aer-petroleum-font-repair-review.json', report)
    text = f'''# 供应流量复合字体修复与完整输入复盘（106）

完整当期流量及日度／真实市场输入通过条件历史开发准入。尚无A209、候选收益或部署认证。

{result['observed']}

{result['explanation']}

31份预览覆盖全部25个字体失败原件；预览后才登记完整范围。字体探针的q/Q状态遗漏、旧模块遮蔽和本次运行环境启动错误均保留；正确状态下原Type0文字Tw均为0。正式PDF运行使用独立捆绑Python3.12，中心及实际市场仍用工程Python3.10，未混用原生库或修改共享安装。字段parse函数AST不变，仅其字形读取器和原结果比较／输出调用范围扩展；原日度验证器逐字节不变。

{result['failure_boundary']}

下一步：{result['next_action']}

本项复用604个来源／旧结果和617个市场成员，0新请求；新增1工程计划、1尝试及{resources['storage_ceiling_increment']}字节存储上限，原秒数／请求上限不变。实际扣存储{size}字节；{len(members)}个NAS成员实际恢复核对，临时恢复副本已按归属清理。旧105项、全部失败、消耗、曝光和未来确认保留。

中心106计划／105尝试、工程88／研究18，无lease／待执行；下一轮209、开发母方向15、完整评价0、未来确认0／2、部署0。替代目标仍未实现。
'''
    (ROOT/'reports/aer-petroleum-font-repair-review.md').write_text(text, encoding='utf-8')
    paragraph = ('2026-09-12 后续：106号完成289期／10,097格流量与1,222日／43载体条件输入，104／105全部成功值及旧失败保留；尚无A209、首发或部署认证。'
        '106计划／105尝试、工程88／研究18，无lease／待执行；见[完整流量输入复盘](reports/aer-petroleum-font-repair-review.md)。后续先精确历史与真实载体经济映射。\n\n')
    for relative in ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md']:
        path = ROOT/relative; raw = path.read_bytes(); assert '106号完成'.encode('utf-8') not in raw
        addition = paragraph.replace('(reports/', '(../reports/') if relative.startswith('docs/') else paragraph
        pos = raw.find(b'\n')+1; path.write_bytes(raw[:pos]+b'\n'+addition.encode('utf-8')+raw[pos:])
    for relative in ['reports/aer-petroleum-font-repair-review.json', 'reports/aer-petroleum-font-repair-review.md']:
        obj = store.stage_object(ROOT/relative); store.register_objects([obj]); assert store.resolve(obj['sha256']).read_bytes() == (ROOT/relative).read_bytes()
    print(json.dumps({'review_ref': bundle, 'nas_restored_members': len(members), 'handoff': handoff}, ensure_ascii=False), flush=True)


def final_checks():
    destination = ROOT/'artifacts/aer-petroleum-font-repair-final-checks-v1'; assert not destination.exists()
    status = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True)
    assert sorted(line[3:] for line in status.splitlines()) == sorted(PROJECT)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True)
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); handoff = ledger.handoff(compact=True)
    assert handoff['ledger_sha256'] == read_json(ROOT/'reports/aer-petroleum-font-repair-review.json')['handoff']['ledger_sha256']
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
