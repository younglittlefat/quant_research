"""Audit source97 archive, limited reconciliation, and unchanged lane history."""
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
OUT = ROOT/'artifacts/aer-petroleum-errata-review-v1'
SOURCE = ROOT/'artifacts/aer-petroleum-errata-v1'
TRIAL = 'AER-PETROLEUM-ERRATA-97'
PROJECT = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
    'docs/adaptive-etf-petroleum-errata.md', 'tools/aer_petroleum_errata.py',
    'tools/aer_petroleum_errata_read.py', 'tools/aer_petroleum_errata_reconcile.py',
    'tools/aer_petroleum_errata_review.py', 'reports/aer-petroleum-errata.json',
    'reports/aer-petroleum-errata-review.json', 'reports/aer-petroleum-errata-review.md']


def main():
    assert not OUT.exists()
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); handoff = ledger.handoff(compact=True)
    published = read_json(ROOT/'reports/aer-petroleum-errata.json')
    finding = read_json(SOURCE/'review.json'); reconciliation = read_json(SOURCE/'reconciliation.json')
    assert before['sha256'] == published['handoff']['ledger_sha256'] and published['result'] == finding
    assert handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing']
    assert handoff['next_round'] == 209 and handoff['new_trials'] == 97 and not handoff['deployment_allowed']
    old = read_json(ROOT/'artifacts/aer-petroleum-errata-preparation-v1/lane-before.json')['state']
    now = before['state']; assert len(old['trials']) == 96 and len(now['trials']) == 97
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
    assert restored == original and actual['plan_allocation'] == {'engineering': 79, 'research': 18}
    trial = now['trials'][TRIAL]
    assert trial['status'] == 'completed' and len(trial['attempts']) == 1
    assert trial['outcome']['finding'] == finding and finding['status'] == 'blocked_qualification'
    assert not finding['candidate_designed'] and not finding['source_ready_for_development']
    assert finding['candidate_returns'] is None and not finding['first_vintage_certified']
    for key in ['trials', 'attempts']: assert now['used'][key]-old['used'][key] == 1
    receipt = read_json(SOURCE/'capture-receipt.json')
    assert receipt['calls'] == 3 and receipt['received_bytes'] == 40620
    assert now['used']['data_calls']-old['used']['data_calls'] == 3
    assert all(r['status'] == 'received' and r['http_status'] == 200 and r['bytes'] == 13540 for r in receipt['sources'])
    assert len({r['sha256'] for r in receipt['sources']}) == 1
    roots = ['aer-petroleum-errata-preparation-v1', 'aer-petroleum-errata-v1']
    size = sum(p.stat().st_size for name in roots for p in (ROOT/'artifacts'/name).rglob('*') if p.is_file())
    assert now['used']['storage_bytes']-old['used']['storage_bytes'] == size
    assert file_hash(ROOT/'tools/aer_petroleum_errata.py') == trial['diagnostic_code_ref']['sha256']
    inspection = read_json(SOURCE/'workbook-inspection.json')
    assert file_hash(ROOT/'tools/aer_petroleum_errata_read.py') == inspection['reader_sha256']
    assert file_hash(ROOT/'tools/aer_petroleum_errata_reconcile.py') == reconciliation['reconciler_sha256']
    assert len(reconciliation['original_six_us_stock_reports']) == 6
    assert len(reconciliation['direct_propane_reconciliations']) == 2
    assert len(reconciliation['remaining_numeric_differences']) == 11
    assert reconciliation['nonempty_cells'] == 175 and reconciliation['correction_rows'] == 18
    assert reconciliation['formula_cells'] == 0 and reconciliation['all_raw_and_cached_cells_equal']
    assert reconciliation['source96_gate_unchanged'] and not reconciliation['release_date_conflict_resolved']
    assert reconciliation['reclassification_not_established']
    bundles = []; members = []
    for name in roots:
        folder = ROOT/'artifacts'/name; sha = file_hash(folder/'artifact_bundle.json')
        manifest = read_json(store.resolve(sha)); assert manifest == read_json(folder/'artifact_bundle.json')
        for rel, obj in manifest['files'].items():
            assert store.resolve(obj['sha256']).read_bytes() == (folder/rel).read_bytes()
            members.append({'bundle': name, 'file': rel, 'sha256': obj['sha256'], 'actual_nas_bytes_equal': True})
        bundles.append({'name': name, 'sha256': sha, 'members': len(manifest['files'])})
        print(json.dumps({'nas_verified_bundle': name, 'members': len(manifest['files'])}), flush=True)
    audit = {'old96_trials_and_directions_exactly_preserved': True,
        'old_science_rounds_exposure_prefix_confirmations_preserved': True,
        'budget_delta': deltas, 'charged_requests': 3, 'charged_storage_bytes': size,
        'nas_verified_members': len(members), 'source_reconciliation': reconciliation,
        'successful_controller_reader_reconciler_hashes_verified': True,
        'source_ready_for_development': False, 'candidate_designed': False,
        'candidate_returns': None, 'deployment_allowed': False}
    OUT.mkdir(); write_json(OUT/'lane-before-review.json', before)
    write_json(OUT/'nas-readback.json', {'bundles': bundles, 'members': members})
    write_json(OUT/'validation.json', audit)
    bundle = store.freeze_tree(OUT)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (OUT/rel).read_bytes()
    reflection = deepcopy(trial['reflection'])
    reflection['source97_nas_review'] = {'evidence_ref': bundle, 'nas_verified_members': len(members),
        'old96_trials_and_science_preserved': True, 'source_ready_for_development': False}
    ledger.reflect({'trial_id': TRIAL, **reflection, 'learning_refs': [bundle]})
    after = ledger.status(); a = deepcopy(before['state']); b = deepcopy(after['state'])
    for key in ['reflection', 'reflections']: a['trials'][TRIAL][key] = b['trials'][TRIAL][key]
    assert a == b
    handoff = ledger.handoff(compact=True)
    report = {'audit': audit, 'review_ref': bundle, 'source_bundles': bundles, 'handoff': handoff}
    write_json(ROOT/'reports/aer-petroleum-errata-review.json', report)
    content = f'''# EIA 原周报勘误复盘（97）

完整输入仍未准入，未设计 A209、没有候选账户或候选收益。{finding['observed']}

{finding['explanation']}

| 原报告发布日期 | 丙烷当期库存 | 勘误后的 2023-12-15 参考值 | 使用该参考值的差额 | 原刊载变化 |
| --- | ---: | ---: | ---: | ---: |
| 2023-12-28 | 84.7 | 88.394 | −3.694 | −3.7 |
| 2024-12-18 | 90.1 | 88.394 | 1.706 | 1.7 |

单位均为百万桶。参考值对应原工作簿 Appendix E!H17，原数在 G17；这里只核对更正与原刊载差额的对应，未替换旧原表。18 行的更正减原数与差额列相符，微小二进制浮点序列化残差保留；175 格原值与读取缓存一致，无公式、重算、导出或源文件改动。

边界：{finding['failure_boundary']}

下一步：{finding['next_action']}

本轮新增一项工程计划、一次尝试、三次请求上限，时间与存储总上限不变；实际请求 3 次、正文 40,620 字节，计入来源和准备证据 {size} 字节。来源与准备共 {len(members)} 个归档成员逐项实际 NAS 回读；原 96 项、旧方向、用量、曝光、经济轮次及两次未来确认完整保留。中心 97 计划／96 尝试、工程 79／研究 18，无 lease／待执行，下一经济轮 209；完整评价 0、未来确认 0／2、部署 0。
'''
    (ROOT/'reports/aer-petroleum-errata-review.md').write_text(content, encoding='utf-8')
    paragraph = ('2026-09-12 后续：97号三份EIA勘误当前字节相同；18条更正直接解释两处丙烷差异，剩余11处数值与2026日期冲突未解，完整输入未准入、无A209。原96失败保留，中心97计划／96尝试、工程79／研究18，无lease／待执行，下一轮209。见[勘误复盘](reports/aer-petroleum-errata-review.md)。\n\n')
    for relative in ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md']:
        path = ROOT/relative; data = path.read_bytes()
        assert '97号三份EIA勘误'.encode('utf-8') not in data
        addition = paragraph.replace('(reports/', '(../reports/') if relative.startswith('docs/') else paragraph
        pos = data.find(b'\n')+1; path.write_bytes(data[:pos]+b'\n'+addition.encode('utf-8')+data[pos:])
    for relative in ['reports/aer-petroleum-errata-review.json', 'reports/aer-petroleum-errata-review.md']:
        obj = store.stage_object(ROOT/relative); store.register_objects([obj])
        assert store.resolve(obj['sha256']).read_bytes() == (ROOT/relative).read_bytes()
    print(json.dumps({'review_ref': bundle, 'nas_verified_members': len(members),
        'ledger_sha256': handoff['ledger_sha256'], 'source_ready_for_development': False}), flush=True)


def final_checks():
    dest = ROOT/'artifacts/aer-petroleum-errata-final-checks-v1'; assert not dest.exists()
    status = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True)
    assert sorted(line[3:] for line in status.splitlines()) == sorted(PROJECT)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True)
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); handoff = ledger.handoff(compact=True)
    assert handoff['ledger_sha256'] == read_json(ROOT/'reports/aer-petroleum-errata-review.json')['handoff']['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials']
    dest.mkdir(); checks = project_check(dest/'project', PROJECT)
    write_json(dest/'validation.json', {'files': checks, 'git_diff_check': 'passed', 'handoff': handoff,
        'new_temporary_fixture_directories': False})
    store = CentralStore(); bundle = store.freeze_tree(dest)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (dest/rel).read_bytes()
    print(json.dumps({'final_checks_ref': bundle, 'project_files': len(checks)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--final-checks', action='store_true')
    args = parser.parse_args(); (final_checks if args.final_checks else main)()
