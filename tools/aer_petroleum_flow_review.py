"""Source104 findings, actual NAS restore and unchanged-ledger acceptance."""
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
from aer_petroleum_flow_source import ROOT, OUT, PREP, HISTORY, TRIAL, DIRECTION, digest

AUDIT = ROOT/'artifacts/aer-petroleum-flow-review-v1'
PROJECT = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
    'docs/adaptive-etf-petroleum-flow-input.md', 'tools/aer_petroleum_flow_source.py', 'tools/aer_petroleum_flow_fields.py',
    'tools/aer_petroleum_flow_daily.py', 'tools/aer_petroleum_flow_review.py', 'reports/aer-petroleum-flow-input.json',
    'reports/aer-petroleum-flow-review.json', 'reports/aer-petroleum-flow-review.md']


def finding():
    assert not (OUT/'review.json').exists()
    fields = read_json(OUT/'field-review.json'); passed = fields['all_current_fields_valid']
    daily = read_json(OUT/'daily-validation.json') if (OUT/'daily-validation.json').exists() else None
    ready = bool(passed and daily and daily['full_daily_and_market_validation_passed'])
    observed = (f"已逐期检查 289 份既有原 PDF，{fields['parsed_releases']} 期解析完成，"
        f"两种解码比对 {fields['independent_original_cells_checked']} 个当期流量值，"
        f"{fields['identity_checks']} 项当期平衡检查；解析失败 {len(fields['parse_errors'])}，等式失败 {len(fields['identity_failures'])}。")
    if ready:
        observed += (f"1,222 日／{daily['daily_field_cells_checked']} 格及来源选择通过；33 个公共行名每日有来源，"
            f"新增 4 字段在旧口径 {daily['explicit_preintroduction_missing_days']} 日明确缺席，共 {daily['explicit_preintroduction_missing_cells']} 格。"
            "43 个市场载体、原 52,546 个 Base 目标、权限和首日／零量语义核验通过。")
    explanation = ('原件下半页的供应流量是此前19库存字段之外的输入，未经重新下载；当期列仅按各报告保留版本解释。'
        '原脚注记载2023-11-15起转移项目和丙烷供应口径变化，原油产量的取整精度也变化；'
        'Products Supplied是平衡推算，不能当直接终端消费。旧13库存比较差异、六周后来丙烷勘误和单一HTML日期冲突仍保留。'
        '三份样本的旧版当前列位置初次选窄，已在完整计划前按实际原页修正，原失败和代码另存。')
    boundary = ('仅有版本标记的当期估计量条件输入；不认证跨口径变化、前期／四周／累计平均字段、首发不可变性、'
        '炼厂产能或自主政府投放，也不证明任何经济机制、ETF映射、容量或部署资格。')
    if ready:
        next_action = ('先精确重开与实际产品活动、通胀或供给有关的旧经济合同，说明可用字段、版本边界及现有ETF历史敞口能否共同识别不同机制；'
            '只有这些成立才另行冻结A209。不得把产品供应量当消费实测或无预期数据的意外，不以新数据重跑旧R07／H10／R13／A197。')
    else:
        diagnosis = read_json(OUT/'failed-field-inspection/diagnosis.json')
        assert diagnosis['both_original_pages_visually_checked'] and len(diagnosis['failures']) == 2
        explanation += ('实际失败已定位：2023-11-03统计周虽于11-15补发，仍采用旧33行版；按发布日期强制新版的断言错误。'
            '2026-02-27原页SPR库存变化当期值为0，pypdf把多列拼为0000089，文本解析误读89，独立位置解码读0并阻止准入。'
            '这两项是解析／版式边界错误，不能作为缺源或负收益结论。完整市场复制和日度检查未执行。')
        boundary = '两期解析失败使完整流量输入未准入，原契约及失败保留。'+boundary
        next_action = ('先在同账本登记有界工程修复：以原页实际行和脚注识别补发统计周的版式；独立第二解码保留PDF文字位置，不能把拼接列当数值。'
            '用两份已取得原件证明修复后，再对全部289期和原1222日／43载体重新验收；无需新下载，不设计A209或放宽等式容差。')
    review = {'status': 'inconclusive' if ready else 'blocked_qualification', 'execution_status': 'source_inspection_complete',
        'source_ready_for_development': ready, 'candidate_designed': False, 'candidate_returns': None,
        'first_vintage_certified': False, 'deployment_qualified': False, 'new_network_requests': 0,
        'observed': observed, 'explanation': explanation,
        'memory_application': read_json(HISTORY/'history-application.json')['memory_application'],
        'failure_boundary': boundary, 'next_action': next_action,
        'reopen_condition': 'Specific new source evidence or an independently justified economic hypothesis within all preserved scientific and data gates.',
        'field_summary': {k: fields[k] for k in ['parsed_releases', 'independent_original_cells_checked', 'identity_checks', 'schemas']},
        'daily_summary': daily, 'all_old_failures_and_scientific_gates_preserved': True}
    write_json(OUT/'review.json', review); print(json.dumps(review, ensure_ascii=False), flush=True)


def review():
    assert not AUDIT.exists()
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); handoff = ledger.handoff(compact=True); now = before['state']
    published = read_json(ROOT/'reports/aer-petroleum-flow-input.json'); result = read_json(OUT/'review.json')
    assert before['sha256'] == published['handoff']['ledger_sha256'] and result == published['result']
    assert handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing']
    assert handoff['new_trials'] == 104 and handoff['next_round'] == 209 and not handoff['deployment_allowed']
    assert handoff['plan_allocation'] == {'engineering': 86, 'research': 18}
    original = read_json(PREP/'lane-before-protection.json'); protected = original['protected_fields_sha256']
    assert digest({k: v for k, v in now['trials'].items() if k != TRIAL}) == protected['trials']
    for key in ['rounds', 'confirmations']: assert digest(now[key]) == protected[key]
    assert digest(now['exposures'][:-1]) == protected['exposures'] and now['exposures'][-1]['trial_id'] == TRIAL
    assert digest(now['versions'][:-1]) == original['old_versions_sha256']
    actual = deepcopy(ledger.mandate(now)); old = original['mandate']
    resource = read_json(PREP/'resource-evidence.json')
    delta = {'trials': 1, 'attempts': 1, 'data_calls': 0, 'seconds': 0, 'storage_bytes': resource['storage_ceiling_increment']}
    for key, value in delta.items(): assert actual['budget'][key]-old['budget'][key] == value
    for key in ['budget', 'plan_allocation', 'requirements_ref']: actual[key] = old[key]
    assert actual == old
    trial = now['trials'][TRIAL]
    assert trial['status'] == 'completed' and len(trial['attempts']) == 1 and trial['outcome']['finding'] == result
    for key in ['trials', 'attempts']: assert now['used'][key]-original['used'][key] == 1
    assert now['used']['data_calls'] == original['used']['data_calls']
    size = sum(p.stat().st_size for directory in [OUT, PREP, HISTORY] for p in directory.rglob('*') if p.is_file())
    assert now['used']['storage_bytes']-original['used']['storage_bytes'] == size
    for name, key in [('aer_petroleum_flow_fields.py', 'field_parser_ref'), ('aer_petroleum_flow_daily.py', 'daily_validator_ref')]:
        assert file_hash(ROOT/'tools'/name) == trial['source_contract'][key]['sha256'] == file_hash(OUT/name)
    assert file_hash(ROOT/'tools/aer_petroleum_flow_source.py') == trial['diagnostic_code_ref']['sha256']
    AUDIT.mkdir()
    command = ['powershell', '-NoProfile', '-File', str(ROOT/'tools/Manage-ResearchTemporary.ps1'),
        '-Action', 'Create', '-Workspace', str(ROOT), '-Owner', 'source104-nas-restore']
    created = json.loads(subprocess.check_output(command, cwd=ROOT, encoding='utf-8-sig'))
    temporary = Path(created['root']); assert temporary.resolve().is_relative_to(ROOT/'artifacts')
    write_json(AUDIT/'temporary-created.json', created)
    members = []; bundles = []
    for directory in [HISTORY, PREP, OUT]:
        sha = file_hash(directory/'artifact_bundle.json'); manifest = read_json(store.resolve(sha))
        assert manifest == read_json(directory/'artifact_bundle.json')
        restored = temporary/directory.name
        receipt = store.restore_tree(sha, restored)
        assert receipt['files'] == len(manifest['files'])
        for name, obj in manifest['files'].items():
            assert (restored/name).read_bytes() == (directory/name).read_bytes()
            assert file_hash(restored/name) == obj['sha256']
            members.append({'bundle': directory.name, 'file': name, 'sha256': obj['sha256'], 'restored_actual_bytes_equal': True})
        bundles.append({'name': directory.name, 'sha256': sha, 'restored_members': len(manifest['files'])})
        print(json.dumps({'restored_bundle': directory.name, 'members': len(manifest['files'])}), flush=True)
    restored = temporary/OUT.name
    fields = read_json(restored/'field-review.json')
    assert fields == read_json(OUT/'field-review.json')
    if result['source_ready_for_development']:
        daily = pd.read_parquet(restored/'daily-current-flows.parquet')
        assert len(daily) == 1222 and daily.source_available.all()
        pd.testing.assert_frame_equal(daily, pd.read_parquet(OUT/'daily-current-flows.parquet'))
        assert read_json(restored/'market-input-check.json')['base_target_cells_equal'] == 52546
        assert read_json(restored/'daily-validation.json')['full_daily_and_market_validation_passed']
    oldfields = read_json(restored/'source99/field-review.json')
    assert oldfields['old13_failures_exactly_preserved'] and oldfields['known_later_errata_weeks'] == 6
    assert len(read_json(restored/'source99/retained-comparison-failures.json')) == 13
    # Restore paths are verification scratch only and never become source refs.
    cleanup_command = command[:]
    cleanup_command[cleanup_command.index('Create')] = 'Inspect'; cleanup_command += ['-Root', str(temporary), '-ProtectedPath', str(OUT)]
    inspection = json.loads(subprocess.check_output(cleanup_command, cwd=ROOT, encoding='utf-8-sig'))
    assert inspection['status'] == 'eligible_after_verification'
    cleanup_command[cleanup_command.index('Inspect')] = 'Clean'; cleanup_command += ['-Verified']
    cleaned = json.loads(subprocess.check_output(cleanup_command, cwd=ROOT, encoding='utf-8-sig'))
    assert cleaned['status'] == 'cleaned' and not temporary.exists()
    write_json(AUDIT/'cleanup.json', {'inspection': inspection, 'result': cleaned, 'formal_source_directories_preserved': True})
    audit = {'old103_trials_exactly_preserved': True, 'rounds_exposure_prefix_confirmations_and_science_preserved': True,
        'original_13_stock_failures_and_6_later_errata_preserved': True, 'budget_delta': delta,
        'charged_storage_bytes': size, 'new_network_requests': 0, 'nas_restored_members': len(members),
        'temporary_restore_cleaned': True, 'source_ready_for_development': result['source_ready_for_development'],
        'candidate_designed': False, 'candidate_returns': None, 'first_vintage_certified': False, 'deployment_allowed': False}
    write_json(AUDIT/'nas-restore.json', {'bundles': bundles, 'members': members})
    write_json(AUDIT/'validation.json', audit)
    bundle = store.freeze_tree(AUDIT)
    for name, obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (AUDIT/name).read_bytes()
    assert ledger.status() == before
    reflection = deepcopy(trial['reflection']); reflection['source104_nas_review'] = {'evidence_ref': bundle, **audit}
    ledger.reflect({'trial_id': TRIAL, **reflection, 'learning_refs': [bundle]})
    after = ledger.status(); a = deepcopy(now); b = deepcopy(after['state'])
    for key in ['reflection', 'reflections']: a['trials'][TRIAL][key] = b['trials'][TRIAL][key]
    assert a == b
    handoff = ledger.handoff(compact=True)
    report = {'audit': audit, 'review_ref': bundle, 'source_bundles': bundles, 'handoff': handoff}
    write_json(ROOT/'reports/aer-petroleum-flow-review.json', report)
    text = f'''# EIA 当期供应流量及版本边界复盘（104）

条件输入准入：{result['source_ready_for_development']}；未设计 A209，候选收益 N/A。

{result['observed']}

{result['explanation']}

历史复核完成14项实时中心检索和既有精确合同重开；每次仍有10份合格范围内的旧原件缺口。ETF premium命中9个旧run，未据此主张全历史新颖性。H02、H10、H11、R13、I194-R02、A197的原定义／缺口／失败和R07实际选约缺口保留。数据准备没有占用新经济方向。

{result['failure_boundary']}

下一步：{result['next_action']}

复用589个原来源成员；计划中的617个市场成员{'已复制验收' if result['source_ready_for_development'] else '因字段门失败尚未复制'}。新增网络请求0；本项合计扣存储{size}字节。新增1工程计划、1尝试，原秒数／请求上限不变，存储上限按320MiB计划容量增加{resource['storage_ceiling_increment']}字节。{len(members)}个NAS成员实际恢复核对，临时恢复副本已按归属和路径检查清理；原件、失败及正式证据保留。

中心104计划／103尝试、工程86／研究18，无lease／待执行；下一轮209、开发母方向15、完整评价0、未来确认0／2、部署0。全部原科学标准不变，替代目标尚未实现。
'''
    (ROOT/'reports/aer-petroleum-flow-review.md').write_text(text, encoding='utf-8')
    qualifier = '带版本标记的当期流量条件输入通过' if result['source_ready_for_development'] else '当期流量完整输入未准入'
    paragraph = (f'2026-09-12 后续：104号EIA{qualifier}，原库存失败与来源口径变化保留，无A209。'
        '104计划／103尝试、工程86／研究18，无lease／待执行；见[流量输入复盘](reports/aer-petroleum-flow-review.md)。新经济设计仍须精确历史和载体映射，不把产品供应量当消费实测。\n\n')
    for relative in ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md']:
        path = ROOT/relative; raw = path.read_bytes(); assert '104号EIA'.encode('utf-8') not in raw
        addition = paragraph.replace('(reports/', '(../reports/') if relative.startswith('docs/') else paragraph
        pos = raw.find(b'\n')+1; path.write_bytes(raw[:pos]+b'\n'+addition.encode('utf-8')+raw[pos:])
    for relative in ['reports/aer-petroleum-flow-review.json', 'reports/aer-petroleum-flow-review.md']:
        obj = store.stage_object(ROOT/relative); store.register_objects([obj]); assert store.resolve(obj['sha256']).read_bytes() == (ROOT/relative).read_bytes()
    print(json.dumps({'review_ref': bundle, 'nas_restored_members': len(members), 'handoff': handoff}, ensure_ascii=False), flush=True)


def final_checks():
    destination = ROOT/'artifacts/aer-petroleum-flow-final-checks-v1'; assert not destination.exists()
    status = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True)
    assert sorted(line[3:] for line in status.splitlines()) == sorted(PROJECT)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True)
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); handoff = ledger.handoff(compact=True)
    assert handoff['ledger_sha256'] == read_json(ROOT/'reports/aer-petroleum-flow-review.json')['handoff']['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials']
    destination.mkdir(); checks = project_check(destination/'project', PROJECT)
    write_json(destination/'validation.json', {'files': checks, 'git_diff_check': 'passed', 'handoff': handoff,
        'restore_temporary_cleaned': read_json(AUDIT/'validation.json')['temporary_restore_cleaned']})
    store = CentralStore(); bundle = store.freeze_tree(destination)
    for name, obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (destination/name).read_bytes()
    print(json.dumps({'final_checks_ref': bundle, 'project_files': len(checks)}), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('action', choices=['finding', 'review', 'final-checks'])
    {'finding': finding, 'review': review, 'final-checks': final_checks}[ap.parse_args().action]()
