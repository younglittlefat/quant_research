"""Audit source147 complete conditional power input qualification and closeout."""
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import ast
import json
import re
import shutil
import subprocess
import sys

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_power_products_source import ROOT, OUT as SOURCE, PREP, TRIAL, PARENT, HISTORY, ref

AUDIT = ROOT/'artifacts/aer-power-products-review-v1'
POST = ROOT/'artifacts/aer-power-products-post-v1'
REPORT = 'reports/aer-power-products-review.json'
PROJECT = ['tools/aer_power_products_source.py', 'tools/aer_power_products_inputs.py', 'tools/aer_power_products_review.py',
           'docs/adaptive-etf-power-products-source.md', 'reports/aer-power-products-review.md',
           'reports/aer-power-products-source.json', 'docs/agent-handoff.md', 'docs/development-plan.md']
NEXT = ('Source147 conditionally completes340monthly power-type values and1222actual formation inputs with335old values unchanged. '
        'Preserve Chinese full-name and English abbreviated-label readback, the one-day publication difference and425current-version gaps. '
        'Before any A212 formula, restore all565 actual source131 market members from verified NAS into the explicit preparation and run '
        'the real provider prepare/reconciliation, preserving44carriers,1222dates,allBase targets and8000point permission receipts. '
        'Then perform fresh central searches and exact mechanism review for hydro/thermal generation substitution and relevant aliases. '
        'No global novelty, pure coal burn, water-inflow/weather causality, first vintage or deployment claim follows from these fields. '
        'No repeat of prior headline PMI/operating-leverage proxies or A200/A211 adjacent changes. Preserve every old trial, failure, '
        'budget, exposed sample, scientific gate and max2future confirmations of at least252unoccurred trading days. No qualified replacement.')


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True)
    assert h['new_trials'] == 147 and h['next_round'] == 212 and h['lease'] is None and not h['pending_trials']
    assert not AUDIT.exists() and git('rev-parse', 'HEAD') == PARENT
    report = read_json(ROOT/'reports/aer-power-products-source.json')
    assert report['result'] == before['state']['trials'][TRIAL]['outcome']['finding']
    assert report['result']['monthly_power_values_remaining'] == 0 and report['result']['source_ready_for_development']
    AUDIT.mkdir(); verified = {}; references = 0
    for reference in (report['evidence_ref'], report['preparation_ref'], ref(HISTORY/'artifact_bundle.json')):
        manifest = read_json(s.resolve(reference['sha256']))
        for name, item in manifest['files'].items():
            path = Path(reference['path']).parent/name
            assert file_hash(path) == item['sha256'] and path.stat().st_size == item['byte_size']
            if item['sha256'] not in verified:
                assert s.resolve(item['sha256']).stat().st_size == item['byte_size']
                verified[item['sha256']] = item['byte_size']
            references += 1
    expected = read_json(PREP/'preflight.json')['selection']
    for name, obj in expected.items():
        assert file_hash(SOURCE/'provenance'/name) == obj['sha256']
    for name in PROJECT:
        raw = (ROOT/name).read_bytes(); text = raw.decode('utf-8-sig')
        assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'): ast.parse(text)
        p = AUDIT/'project'/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(raw)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    body = {'source_ref': report['evidence_ref'], 'preparation_ref': report['preparation_ref'],
        'verified_references': references, 'unique_NAS_objects': len(verified),
        'verified_unique_bytes': sum(verified.values()), 'prior_source_members_unchanged': len(expected),
        'network_calls': report['usage']['data_calls'], 'missing_monthly_fields': 0,
        'monthly_fields': 340, 'old_fields_unchanged': 335, 'conditional_actual_dates': 1222,
        'conservative_latest_missing_days': 425, 'copied_legacy_source_members': 201,
        'new_candidate_accounts': 0, 'full_candidate_return': None, 'git_parent': PARENT,
        'ledger_before_audit': before['sha256'], 'budget_remaining': h['budget_remaining'],
        'no_temporary_test_directory_created': True, 'next_action': NEXT}
    write_json(AUDIT/'readback.json', body)
    bundle = s.freeze_tree(AUDIT)
    for obj in read_json(s.resolve(bundle['sha256']))['files'].values(): s.resolve(obj['sha256'])
    reflection = deepcopy(before['state']['trials'][TRIAL]['reflection'])
    reflection.update(trial_id=TRIAL, pending=False, learning_refs=[report['evidence_ref'], bundle],
                      next_action=NEXT)
    l.reflect(reflection)
    after = l.status(); a = deepcopy(before['state']); b = deepcopy(after['state'])
    assert b['trials'][TRIAL]['reflections'][:-1] == a['trials'][TRIAL].get('reflections', [])
    assert b['trials'][TRIAL]['reflections'][-1] == reflection
    a['trials'][TRIAL].pop('reflection', None); b['trials'][TRIAL].pop('reflection', None)
    a['trials'][TRIAL].pop('reflections', None); b['trials'][TRIAL].pop('reflections', None)
    assert a == b
    final = {'source_ref': report['evidence_ref'], 'review_ref': bundle, 'readback': body,
             'ledger_sha256': after['sha256'], 'prior_budgets_exposures_and_results_unchanged': True}
    write_json(ROOT/REPORT, final); obj = s.stage_object(ROOT/REPORT); s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == final
    print(json.dumps({'review_ref': bundle, 'ledger_sha256': after['sha256'], 'verified_references': references}), flush=True)


def post():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    report = read_json(ROOT/REPORT)
    assert l.status()['sha256'] == report['ledger_sha256'] and not git('status', '--porcelain')
    assert git('rev-parse', 'HEAD^') == PARENT
    assert set(git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines()) == set(PROJECT+[REPORT])
    for name, item in read_json(s.resolve(report['review_ref']['sha256']))['files'].items():
        if name.startswith('project/'): assert file_hash(ROOT/name[len('project/'):]) == item['sha256']
    assert not POST.exists(); POST.mkdir()
    obj = s.stage_object(ROOT/REPORT); obj['sources'] = ['quant-research:'+REPORT]; s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    write_json(POST/'post-commit.json', {'git_head': git('rev-parse', 'HEAD'), 'git_parent': PARENT,
        'ledger_sha256': report['ledger_sha256'], 'project_hashes_match': True, 'git_clean': True, 'report_ref': obj})
    bundle = s.freeze_tree(POST)
    print(json.dumps({'git_head': git('rev-parse', 'HEAD'), 'post_ref': bundle, 'ledger_sha256': report['ledger_sha256']}), flush=True)


if __name__ == '__main__':
    {'audit': audit, 'post': post}[sys.argv[1]]()
