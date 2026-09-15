"""Read back source83/84 failures and preserve the actual central lane state."""
from copy import deepcopy
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
import argparse
import json
import subprocess
import xml.etree.ElementTree as ET

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fed_balance_review import project_check

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-crop-clock-review-v1'
KEY = 'adaptive_etf_rotation/crop-clock-attribution-v31'
PROJECT = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
    'docs/adaptive-etf-crop-input-validation.md', 'docs/adaptive-etf-crop-correction-input.md',
    'tools/aer_crop_input_fields.py', 'tools/aer_crop_input_validation.py',
    'tools/aer_crop_correction_input.py', 'tools/aer_crop_clock_review.py',
    'reports/aer-crop-input-validation.json', 'reports/aer-crop-correction-input.json',
    'reports/aer-crop-clock-review.md']


class Rows(HTMLParser):
    def __init__(self): super().__init__(); self.rows = []; self.row = None; self.cell = None
    def handle_starttag(self, tag, attrs):
        if tag == 'tr': self.row = []
        elif tag in ('th', 'td') and self.row is not None: self.cell = []
    def handle_data(self, value):
        if self.cell is not None: self.cell.append(value)
    def handle_endtag(self, tag):
        if tag in ('th', 'td') and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split())); self.cell = None
        elif tag == 'tr' and self.row is not None: self.rows.append(self.row); self.row = None


def main():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); handoff = ledger.handoff(compact=True)
    assert before['sha256'] == read_json(ROOT/'reports/aer-crop-correction-input.json')['handoff']['ledger_sha256']
    assert not OUT.exists() and handoff['lease'] is None and not handoff['pending_trials']
    assert not handoff['work_counts']['reflection_missing']
    assert handoff['new_trials'] == 84 and handoff['next_round'] == 207
    assert handoff['plan_allocation'] == {'engineering': 68, 'research': 16}
    assert handoff['budget_remaining']['trials'] == handoff['budget_remaining']['attempts'] == 0
    assert handoff['budget_remaining']['data_calls'] == 89
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute(f'SELECT revision FROM {store.prefix}head WHERE kind=%s AND record_key=%s', ('history_review', KEY))
        assert cursor.fetchone() is None
    OUT.mkdir(); write_json(OUT/'lane-before.json', before)
    names = ['aer-crop-input-discovery-v1', 'aer-crop-input-preparation-v1', 'aer-crop-input-validation-v1',
        'aer-crop-correction-preparation-v1', 'aer-crop-correction-input-v1']
    bundles = []; manifests = {}
    for name in names:
        directory = ROOT/'artifacts'/name; sha = file_hash(directory/'artifact_bundle.json')
        manifest = read_json(store.resolve(sha)); assert manifest == read_json(directory/'artifact_bundle.json')
        for rel, obj in manifest['files'].items():
            actual = store.resolve(obj['sha256'])
            assert actual.read_bytes() == (directory/rel).read_bytes()
            assert file_hash(actual) == obj['sha256'] and actual.stat().st_size == obj['byte_size']
        manifests[name] = manifest
        bundles.append({'bundle': name, 'sha256': sha, 'members_verified': len(manifest['files'])})
        print(json.dumps({'verified_bundle': name, 'members': len(manifest['files'])}), flush=True)
    initial = read_json(ROOT/'artifacts/aer-crop-input-preparation-v1/lane-before.json')['state']
    current = before['state']; assert len(initial['trials']) == 82
    for key, value in initial['trials'].items(): assert current['trials'][key] == value
    for key in ['rounds', 'confirmations']: assert current[key] == initial[key]
    assert current['exposures'][:len(initial['exposures'])] == initial['exposures']
    assert current['versions'][:-2] == initial['versions']
    for key in ['trials', 'attempts']: assert current['used'][key]-initial['used'][key] == 2
    assert current['used']['data_calls']-initial['used']['data_calls'] == 7
    old = ledger.mandate(initial); new = deepcopy(ledger.mandate(current))
    for key in ['trials', 'attempts']: assert new['budget'][key]-old['budget'][key] == 2
    for key in ['data_calls', 'seconds', 'storage_bytes']: assert new['budget'][key] == old['budget'][key]
    for key in ['budget', 'plan_allocation', 'requirements_ref']: new[key] = old[key]
    assert new == old
    observations = []; raw = []
    for directory_name, report_name, trial, code in [
        ('aer-crop-input-validation-v1', 'aer-crop-input-validation.json', 'AER-CROP-INPUT-VALIDATION-83', 'aer_crop_input_validation.py'),
        ('aer-crop-correction-input-v1', 'aer-crop-correction-input.json', 'AER-CROP-CORRECTION-INPUT-84', 'aer_crop_correction_input.py')]:
        directory = ROOT/'artifacts'/directory_name; manifest = manifests[directory_name]
        review = read_json(store.resolve(manifest['files']['review.json']['sha256']))
        projection = read_json(ROOT/'reports'/report_name)
        assert review == projection['result']
        assert not review['source_ready_for_development'] and not review['candidate_designed'] and review['candidate_returns'] is None
        assert review['source_execution_status'] == 'blocked_before_daily_validation'
        assert file_hash(ROOT/'tools'/code) == file_hash(directory/code) == current['trials'][trial]['diagnostic_code_ref']['sha256']
        assert file_hash(ROOT/'tools/aer_crop_input_fields.py') == file_hash(directory/'aer_crop_input_fields.py')
        for rel in ['daily-source-selection.parquet', 'daily-original-fields.parquet', 'daily-eligible-fields.parquet', 'daily-field-status.parquet', 'nas-reuse-mapping.json']:
            assert rel not in manifest['files'] and not (directory/rel).exists()
        receipt = read_json(store.resolve(manifest['files']['capture-receipt.json']['sha256']))
        assert receipt['calls'] == (6 if len(observations) == 0 else 1)
        for source in receipt['sources']:
            assert source['http_status'] == 200 and source['status'] == 'received'
            assert manifest['files'][source['file']]['sha256'] == source['sha256']
        correction_file = 'clock/01.bin' if not observations else 'clock/00.bin'
        raw.append(store.resolve(manifest['files'][correction_file]['sha256']).read_bytes())
        observations.append(review['observed'])
    assert raw[0] == raw[1] and len(raw[0]) == 91996
    parsed = Rows(); parsed.feed(raw[0].decode('utf-8'))
    assert parsed.rows[0] == ['Report Name', 'Release Date', 'Correction Description', 'Notification Date']
    assert len(parsed.rows) == 126 and all(len(row) == 2 for row in parsed.rows[1:])
    in_span = sum('2021-01-01' <= datetime.strptime(row[-1], '%b %d, %Y').date().isoformat() <= '2026-07-16' for row in parsed.rows[1:])
    assert in_span == 37
    m83 = manifests['aer-crop-input-validation-v1']
    original_inspection = read_json(store.resolve(m83['files']['clock-inspection.json']['sha256']))
    assert original_inspection['correction_data_rows'] == parsed.rows[1:]
    counts = []
    for rel in ['clock/04.bin', 'clock/05.bin']:
        tree = ET.fromstring(store.resolve(m83['files'][rel]['sha256']).read_bytes())
        items = tree.findall('.//item')
        counts.append({'items': len(items), 'crop_items': sum('crop progress' in (r.findtext('title') or '').lower() for r in items)})
    assert counts == [{'items': 1, 'crop_items': 0}, {'items': 150, 'crop_items': 7}]
    checks = project_check(OUT/'project', PROJECT)
    validation = {'bundles': bundles, 'old82_trials_exactly_preserved': True,
        'old_exposure_prefix_rounds_confirmations_and_scientific_rules_preserved': True,
        'budget_delta': {'engineering_plans': 2, 'attempts': 2, 'all_other_ceilings': 0},
        'actual_new_requests': 7, 'mirror_bytes_equal': True, 'missing_identity_rows': 125,
        'notification_rows_in_research_span': in_span, 'rss_counts': counts,
        'source83': observations[0], 'source84': observations[1], 'daily_or_candidate_execution': False,
        'project_files': checks, 'new_temporary_fixture_directories': False}
    write_json(OUT/'validation.json', validation); assert ledger.status() == before
    bundle = store.freeze_tree(OUT)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (OUT/rel).read_bytes()
    result = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'category': 'administrative_source_review',
        'review_bundle': bundle, 'source_bundles': bundles, 'source83': observations[0], 'source84': observations[1],
        'source_ready_for_development': False, 'candidate_designed': False, 'candidate_returns': None,
        'new_economic_trials': 0, 'next_economic_round': 207, 'deployment_allowed': False,
        'prior_ledger_sha256': before['sha256'], 'source_review_preserves_prior_failures_and_scientific_gates': True}
    revision = store.seed('history_review', KEY, result)
    ledger.decide({'mode': 'broad_search',
        'reason': '83／84号确认两官方入口逐字节相同，125条更正缺报告名称和发布日期；归属关口失败，未执行完整日度或新市场核对，无A207。原失败和消耗保留。',
        'next_action': '作物来源待带报告身份与受影响日期的具体新证据；不要重复83／84、猜镜像或用RSS子集放行。下一独立方向先中心精确历史检索和8000积分内完整真实数据，再同账本有界登记，科学条件不变。',
        'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision}, 'evidence_refs': [bundle]})
    after = ledger.status(); a = deepcopy(before['state']); b = deepcopy(after['state'])
    for key in ['mode', 'next_reason', 'next_action', 'resume_condition', 'notifications']: a.pop(key, None); b.pop(key, None)
    assert a == b and store.get('history_review', KEY) == (result, revision)
    result.update(history_review_revision=revision, ledger_sha256=after['sha256'], handoff=ledger.handoff(compact=True),
        review_preserved_trials_budgets_versions_exposures_confirmations=True)
    path = ROOT/'reports/aer-crop-clock-review.json'; write_json(path, result)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == result
    print(json.dumps({'review_bundle': bundle, 'source_members_verified': sum(x['members_verified'] for x in bundles),
        'ledger_sha256': after['sha256'], 'budget_remaining': result['handoff']['budget_remaining']}, ensure_ascii=False))


def final_checks():
    destination = ROOT/'artifacts/aer-crop-clock-final-checks-v1'; assert not destination.exists()
    names = PROJECT+['reports/aer-crop-clock-review.json']
    status = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True)
    assert sorted(line[3:] for line in status.splitlines()) == sorted(names)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True)
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); handoff = ledger.handoff(compact=True)
    assert handoff['ledger_sha256'] == read_json(ROOT/'reports/aer-crop-clock-review.json')['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing']
    destination.mkdir(); checks = project_check(destination/'project', names)
    write_json(destination/'validation.json', {'files': checks, 'git_diff_check': 'passed', 'handoff': handoff,
        'new_temporary_fixture_directories': False})
    store = CentralStore(); bundle = store.freeze_tree(destination)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (destination/rel).read_bytes()
    print(json.dumps({'final_checks_bundle': bundle, 'project_files': len(checks)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--final-checks', action='store_true'); args = parser.parse_args()
    (final_checks if args.final_checks else main)()
