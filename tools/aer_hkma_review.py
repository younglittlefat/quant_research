"""Administrative source65-67 NAS readback and frozen-history review."""
from copy import deepcopy
from decimal import Decimal
from html import unescape
from pathlib import Path
import ast
import json
import re
import shutil

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-hkma-review-v1'
KEY = 'adaptive_etf_rotation/hkma-source-v25'
PROJECT = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
    'docs/adaptive-etf-data-ready-continuation.md', 'docs/adaptive-etf-hkma-source-check.md',
    'docs/adaptive-etf-hkma-history-source.md', 'docs/adaptive-etf-hkma-reconciliation-source.md',
    'reports/aer-hkma-review.md', 'reports/aer-hkma-source-check.json',
    'reports/aer-hkma-history-source.json', 'reports/aer-hkma-reconciliation-source.json',
    'tools/aer_hkma_source_check.py', 'tools/aer_hkma_history_source.py', 'tools/aer_hkma_history_inspect.py',
    'tools/aer_hkma_reconciliation_source.py', 'tools/aer_hkma_reconciliation_inspect.py', 'tools/aer_hkma_review.py']


def source_replay():
    directory = ROOT / 'artifacts/aer-hkma-history-v1'
    receipt = read_json(directory / 'capture-receipt.json'); rebuilt = {}
    for name in ['interbank', 'monetary_base']:
        first = next(s for s in receipt['sources'] if s['kind'] == 'api_first_page_reuse' and s['label'] == name)
        rows = read_json(directory / first['file'])['result']['records']
        pages = [s for s in receipt['sources'] if s['kind'] == 'api_page' and s['label'].startswith(name + '_offset_')]
        assert len(pages) == 12
        for page in pages:
            offset = int(page['label'].split('_')[-1]); assert offset == len(rows)-1
            new = read_json(directory / page['file'])['result']['records']; assert rows[-1] == new[0]
            rows += new[1:]
        assert rows == read_json(directory / f'combined-{name}.json')
        rebuilt[name] = len(rows)
    # Independent raw-tag extraction verifies the six dates without invoking
    # the source inspector's HTMLParser or recomputing any economic return.
    directory = ROOT / 'artifacts/aer-hkma-reconciliation-v1'
    checks = read_json(directory / 'reconciliation.json'); verified = []
    daily_fields = [('Opening Aggregate Balance', 'opening_balance'), ('Closing Aggregate Balance', 'closing_balance'),
        ('Market Activities', 'market_activities'), ('Interest Payment/Issuance', 'interest_payment'),
        ('Discount Window Reversal', 'discount_window_reversal'), ('Discount Window Today', 'discount_window_activities')]
    for check in checks:
        html = (directory / 'raw' / (check['date'] + '.html')).read_text(encoding='utf-8')
        rows = []
        for match in re.finditer(r'<tr\b[^>]*>(.*?)</tr\s*>', html, re.I | re.S):
            cells = re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]\s*>', match[1], re.I | re.S)
            rows.append([re.sub(r'\s+', ' ', unescape(re.sub(r'<[^>]*>', ' ', cell))).strip() for cell in cells])
        values = {}
        def amount(text):
            match = re.fullmatch(r'([+-]?[\d,]+(?:\.\d+)?)\s*mn\s*百萬', text); assert match, text
            return Decimal(match[1].replace(',', ''))
        for label, field in daily_fields:
            found = [r for r in rows if len(r) == 2 and r[0].startswith(label)]; assert len(found) == 1
            values[field] = amount(found[0][1])
        forecasts = [r for r in rows if len(r) == 6 and (re.fullmatch(r'\d\d/\d\d/\d{4}', r[0]) or r[0].startswith('After '))]
        assert len(forecasts) == 4
        for suffix, row in zip(['t1', 't2', 't3', 'u'], forecasts):
            for field, text in zip(['forex_trans', 'other_market_activities', 'reversal_of_discount_window',
                'interest_payment_issuance_efbn', 'forecast_aggregate_bal'], row[1:]): values[field + '_' + suffix] = amount(text)
        assert len(values) == len(check['comparisons']) == 26
        for field, value in values.items(): assert value == Decimal(str(check['comparisons'][field]['page']))
        verified.append({'date': check['date'], 'independent_raw_cell_checks': len(values),
            'api_disagreements': {f: x for f, x in check['comparisons'].items() if not x['equal']},
            'page_identity_residuals_hkd_million': check['page_identity_residuals_hkd_million']})
    assert sum(len(r['api_disagreements']) for r in verified) == 5
    assert verified[0]['page_identity_residuals_hkd_million']['u'] == -19
    result = {'reassembled_rows': rebuilt, 'raw_page_checks': verified, 'candidate_designed': False, 'candidate_returns': None}
    write_json(OUT / 'independent-source-replay.json', result)
    return result


def main():
    assert Path(central_module.__file__).resolve() == ROOT / 'src/quant_research/adapters/central.py'
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); handoff = ledger.handoff(compact=True)
    assert not OUT.exists() and handoff['lease'] is None and not handoff['pending_trials'] and handoff['new_trials'] == 67
    assert before['sha256'] == read_json(ROOT / 'reports/aer-hkma-reconciliation-source.json')['handoff']['ledger_sha256']
    assert handoff['plan_allocation'] == {'engineering': 53, 'research': 15}
    assert handoff['budget_remaining']['trials'] == 1 and handoff['budget_remaining']['data_calls'] == 36
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute(f'SELECT revision FROM {store.prefix}head WHERE kind=%s AND record_key=%s', ('history_review', KEY))
        assert cursor.fetchone() is None
    OUT.mkdir(); write_json(OUT / 'lane-before.json', before)
    bundles = []
    for name in ['aer-history-v25', 'aer-hkma-preparation-v1', 'aer-hkma-source-v1', 'aer-hkma-history-v1',
        'aer-hkma-reconciliation-preparation-v1', 'aer-hkma-reconciliation-v1']:
        root = ROOT / 'artifacts' / name; path = root / 'artifact_bundle.json'; sha = file_hash(path)
        manifest = read_json(store.resolve(sha)); assert manifest == read_json(path)
        for rel, obj in manifest['files'].items():
            assert file_hash(root / rel) == obj['sha256']
            assert store.resolve(obj['sha256']).stat().st_size == obj['byte_size']
        bundles.append({'path': str(path), 'sha256': sha, 'verified_members': len(manifest['files'])})
    replay = source_replay(); text_checks = []
    for name in PROJECT:
        path = ROOT / name; value = path.read_text(encoding='utf-8')
        assert '\ufffd' not in value and '\x00' not in value
        if path.suffix == '.py': ast.parse(value, filename=name)
        if path.suffix == '.json': json.loads(value)
        destination = OUT / 'project' / name; destination.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(path, destination)
        text_checks.append({'path': name, 'sha256': file_hash(path), 'utf8_healthy': True})
    validation = {'bundles': bundles, 'source_replay': replay, 'project_text_checks': text_checks,
        'temporary_fixture_directories_created': False, 'source_values_changed': False,
        'new_strategy_targets_or_accounts': False, 'prior_completed_evidence_unchanged': True}
    write_json(OUT / 'validation.json', validation); assert ledger.status() == before
    bundle = store.freeze_tree(OUT)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert file_hash(OUT / rel) == obj['sha256'] and store.resolve(obj['sha256']).stat().st_size == obj['byte_size']
    summary = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'category': 'administrative_source_review',
        'finding': 'Source65-67 obtained full-range HKMA API records,then located five API/page field conflicts and one retained-page unexplained residual;noA205design orsourcequalification.',
        'source_bundles': bundles, 'review_bundle': bundle, 'source_ready_for_development': False,
        'original_h17_qualified': False, 'ois_qualified': False, 'api_rows_per_dataset': 1288, 'base_scope_rows_per_dataset': 1242,
        'new_economic_trials': 0, 'candidate_returns': None, 'next_economic_round': 205, 'prior_ledger_sha256': before['sha256'],
        'remaining_plan_capacity': 1, 'remaining_engineering_plan_capacity': 0, 'deployment_allowed': False}
    revision = store.seed('history_review', KEY, summary)
    ledger.decide({'mode': 'broad_search', 'reason': '65—67号港元数据来源已封存：5个API/官网值冲突、1个官网自身残差，完整时点及OIS未准入；A205未设计。',
        'next_action': '继续寻找有具体真实数据依据的独立机制；不重复65—67或删去H17条件冒充准入。剩1研究计划，工程额度满；新工程必要性先按既有持续授权同账本有界修订。保留所有旧失败、曝光和10份历史文档缺口。',
        'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision}, 'evidence_refs': [bundle]})
    after = ledger.status(); a = deepcopy(before['state']); b = deepcopy(after['state'])
    for k in ['mode', 'next_reason', 'next_action', 'resume_condition', 'notifications']: a.pop(k, None); b.pop(k, None)
    assert a == b and store.get('history_review', KEY) == (summary, revision)
    summary.update(history_review_revision=revision, ledger_sha256=after['sha256'],
        prior_trials_budgets_versions_exposures_confirmations_unchanged=True, handoff=ledger.handoff(compact=True))
    path = ROOT / 'reports/aer-hkma-review.json'; write_json(path, summary)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == summary
    print(json.dumps({'review_bundle': bundle, 'verified_bundle_count': len(bundles),
        'verified_source_members': sum(x['verified_members'] for x in bundles), 'independent_page_cell_checks': 156,
        'ledger_sha256': after['sha256'], 'remaining': summary['handoff']['budget_remaining']}, ensure_ascii=False))


if __name__ == '__main__': main()
