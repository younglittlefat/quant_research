"""Publish exact price-transmission history and retained-input scope without a trial."""
from copy import deepcopy
from pathlib import Path
import ast
import json
import re
import subprocess
import sys

import pandas as pd

from aer_price_transmission_history import ROOT, OUT as HISTORY, PREP, BEFORE, PARENT
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT = ROOT/'artifacts/aer-price-transmission-review-v1'
POST = ROOT/'artifacts/aer-price-transmission-post-v1'
REPORT = 'reports/aer-price-transmission-review.json'
KEY = 'adaptive_etf_rotation/price-transmission-history-v60'
PROJECT = ['tools/aer_price_transmission_history.py', 'tools/aer_price_transmission_review.py',
           'tools/aer_energy_demand_history.py', 'reports/aer-price-transmission-review.md',
           'docs/agent-handoff.md', 'docs/development-plan.md']
NEXT = ('Do not start a PPI source-copy/replay plan merely to substitute industry prices for closed I181 '
        'processing/consumer spreads or margin pass-through, nor retune I158 incremental operating leverage. '
        'I193-R05/H03 directed transmission remains source-blocked by first-visible versions, nonoverlapping '
        'product COGS and identified commodity input edges; revenue shares and generic upstream/downstream '
        'labels cannot fill these gaps. Existing63 PMI originals have nonmanufacturing input/selling prices, '
        'not the required manufacturing price fields; no new price-input qualification here. Next fresh '
        'central recall outside these closed aggregate-price/financial-proxy definitions for a materially '
        'different mechanism; verify all actual fields, clocks and full Base dependencies before any A214 '
        'formula or same-ledger bounded plan. Preserve original PPI search truncation, missing originals, '
        'all failed budgets, A213/earlier results and exposed history. Original risk/cost/execution/activity/'
        'power gates and max2 future confirmations each >=252 unoccurred trading days stay unchanged. '
        'No qualified replacement.')


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def main():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    if '--post-commit' in sys.argv:
        report = read_json(ROOT/REPORT); body = report['central_body']
        assert s.get('history_review', KEY) == (body, report['history_review_revision'])
        assert l.status()['sha256'] == report['ledger_sha256'] and not git('status', '--porcelain')
        assert git('rev-parse', 'HEAD^') == PARENT
        changed = git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines()
        assert set(changed) == set(PROJECT+[REPORT])
        manifest = read_json(s.resolve(body['review_bundle']['sha256']))['files']
        for name in PROJECT: assert file_hash(ROOT/name) == manifest['project/'+name]['sha256']
        obj = s.stage_object(ROOT/REPORT); obj['sources'] = ['quant-research:'+REPORT]; s.register_objects([obj])
        assert read_json(s.resolve(obj['sha256'])) == report
        h = l.handoff(compact=True)
        assert h['next_round'] == 214 and h['lease'] is None and not h['pending_trials'] and not h['deployment_allowed']
        assert not POST.exists(); POST.mkdir()
        proof = {'git_head': git('rev-parse', 'HEAD'), 'git_parent': PARENT, 'changed_files': changed,
                 'report_object': obj, 'handoff': h, 'project_hashes_match': True, 'git_clean': True}
        write_json(POST/'post-commit.json', proof); bundle = s.freeze_tree(POST)
        assert read_json(s.resolve(read_json(s.resolve(bundle['sha256']))['files']['post-commit.json']['sha256'])) == proof
        print(json.dumps({'git_head': proof['git_head'], 'post_ref': bundle, 'ledger_sha256': h['ledger_sha256']}))
        return

    before = read_json(HISTORY/'lane-before.json'); assert before['sha256'] == BEFORE and l.status() == before
    h = l.handoff(compact=True)
    assert h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    assert git('rev-parse', 'HEAD') == PARENT and not git('diff', '--', 'src', 'tests')
    assert not OUT.exists() and not (HISTORY/'artifact_bundle.json').exists(); OUT.mkdir()
    write_json(OUT/'lane-before.json', before)
    verified = {}; references = []

    def verify(path, obj):
        assert file_hash(path) == obj['sha256']
        if 'byte_size' in obj: assert path.stat().st_size == obj['byte_size']
        if obj['sha256'] not in verified:
            assert s.resolve(obj['sha256']).read_bytes() == path.read_bytes()
            verified[obj['sha256']] = path.stat().st_size
        references.append(obj['sha256'])

    def verify_bundle(ref, root):
        m = read_json(s.resolve(ref['sha256']))['files']
        for name, obj in m.items(): verify(root/name, obj)
        return len(m)

    stages = []; all_docs = []
    for folder, prep in [(HISTORY, PREP), (HISTORY/'precise-aliases', HISTORY/'precise-aliases-preparation')]:
        assert read_json(folder/'lane-before.json') == before
        pre = read_json(folder/'preparation-ref.json'); verify_bundle(pre, prep)
        searches = read_json(folder/'search-summary.json')['queries']; exact = read_json(folder/'exact-review.json')
        assert all(len(x['external_scan']['skipped_documents']) == 10 for x in searches)
        for row in exact['documents']:
            if row['raw_verified']: verify(folder/f"exact-{row['index']:03}-original.bin", row)
        all_docs.extend(exact['documents'])
        stages.append({'name': folder.name, 'queries': [{k: r[k] for k in ['query', 'legacy_matches', 'continuous_matches', 'truncated']} for r in searches],
                       'exact_document_references': len(exact['documents']), 'raw_original_references': exact['raw_verified'],
                       'continuous_trial_hits': len(exact['continuous']), 'preparation_ref': pre})
    assert [x['exact_document_references'] for x in stages] == [102, 30]
    assert [x['raw_original_references'] for x in stages] == [5, 2]
    assert sum(r['truncated'] for x in stages for r in x['queries']) == 1
    extension = read_json(HISTORY/'exact-bound-extension.json')
    assert extension['old_max_exact_documents'] == 100 and extension['new_max_exact_documents'] == 128
    assert extension['observed_exact_document_references'] == 102

    formal = read_json(HISTORY/'exact-008-metadata.json')['body']
    cards = pd.read_csv(HISTORY/'exact-007-original.bin')
    assert len(cards) == len(formal['items']) == 20 and cards.item_id.is_unique
    assert cards.machine_gate_label.eq('closed_failed_iter181_frozen_gates').all()
    selected_ids = ['I181-A01', 'I181-A02', 'I181-A03', 'I181-A04', 'I181-C02']
    contracts = {r['item_id']: r for r in formal['items']}
    for item_id in selected_ids:
        row = cards.loc[cards.item_id.eq(item_id)].iloc[0]
        assert row['formula'] == contracts[item_id]['formula'] and row['title'] == contracts[item_id]['title']
    r05 = read_json(HISTORY/'exact-002-metadata.json')['body']['diagnostic_items'][4]
    h03 = read_json(HISTORY/'exact-000-metadata.json')['body']['items'][2]
    assert r05['item_id'] == 'I193-R05' and h03['item_id'] == 'I194-H03'
    assert r05['status'] == 'item_stop_source_first_visible_versions_and_commodity_edges_unidentified'
    assert not r05['return_risk_replay_completed'] and not h03['source_gate_passed'] and not h03['candidate_return_claim_allowed']
    alias = HISTORY/'precise-aliases'
    old158 = read_json(alias/'exact-021-metadata.json')['body']
    rule158 = next(r for r in old158['items'] if r['item_id'] == 'I158-B04')
    card158 = pd.read_csv(alias/'exact-019-original.bin'); row158 = card158.loc[card158.item_id.eq('I158-B04')].iloc[0].to_dict()
    assert row158['machine_gate_label'] == 'closed_failed_frozen_replacement_gates'
    write_json(HISTORY/'exact-economic-application.json', {'I181_selected_contracts': [contracts[k] for k in selected_ids],
        'I181_selected_cards': cards.loc[cards.item_id.isin(selected_ids)].to_dict('records'),
        'I181_all20_closed': True, 'I181_original_capital': formal['declared_aum_cny'], 'I193_R05': r05, 'I194_H03': h03,
        'I158_B04_contract': rule158, 'I158_B04_card': row158,
        'interpretation': 'No PPI bucket or generic input-output spread revival. R05/H03 are source stops, not negative return studies. Old500000CNY/cohort/monthly/first-visible conventions remain their own identity; no ranking against current50000CNY Base.',
        'next_action': NEXT})

    # Inspect actual full bodies to distinguish PPI tokens from mapping/nonoverlapping substrings.
    classified = []
    exact = read_json(HISTORY/'exact-review.json')
    for row in exact['documents']:
        if 'PPI' not in row['occurrences']: continue
        body = read_json(HISTORY/f"exact-{row['index']:03}-metadata.json")['body']
        if body is None and row['raw_verified']: body = (HISTORY/f"exact-{row['index']:03}-original.bin").read_text(encoding='utf-8-sig')
        text = json.dumps(body, ensure_ascii=False)
        token = re.search(r'(?<![A-Za-z])ppi(?![A-Za-z])', text, flags=re.I)
        classified.append({'document_index': row['index'], 'ascii_boundary_ppi_present': token is not None,
                           'boundary_context': text[max(0, token.start()-80):token.end()+140] if token else None})
    write_json(HISTORY/'ppi-substring-classification.json', {'records': classified,
        'limits': 'ASCII-boundary classification describes returned bodies only. Neither restores truncated results nor decides semantic novelty. Original case-insensitive substring matches retained.'})

    inventory = read_json(HISTORY/'existing-input-inventory/inventory.json')
    assert len(inventory['original_pages']) == 63 and inventory['verified_original_bytes'] == 31656846
    assert all(v == 0 for v in inventory['months_with_manufacturing_hits'].values())
    assert inventory['months_with_whole_page_hits']['投入品价格指数'] == inventory['months_with_whole_page_hits']['销售价格指数'] == 63
    for row in inventory['original_pages']: verify(s.resolve(row['ref']['sha256']), row['ref'])
    for row in inventory['panels']:
        p = HISTORY/'existing-input-inventory'/(row['trial_id']+'.parquet'); verify(p, row['ref'])
        frame = pd.read_parquet(p); assert list(frame.columns) == row['columns'] and len(frame) == row['rows']
        assert not any(re.search('price|ppi|价格', str(c), flags=re.I) for c in frame.columns)
        trial = before['state']['trials'][row['trial_id']]
        assert row['ref'] == trial['outcome']['finding']['new_panel_ref']
    application = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'ledger_sha256_before': BEFORE,
        'search_stages': stages, 'total_queries': 14, 'exact_reference_reads': 132,
        'unique_exact_document_references': len({(r['run_id'], r['logical_name'], r['sha256']) for r in all_docs}),
        'unique_exact_hashes': len({r['sha256'] for r in all_docs}),
        'raw_original_reference_reads': 7, 'unique_raw_originals': len({r['sha256'] for r in all_docs if r['raw_verified']}),
        'continuous_trial_hits': 53, 'external_missing_documents_per_query': 10,
        'ppi_returned_document_classification': {'with_boundary_token': sum(r['ascii_boundary_ppi_present'] for r in classified),
                                                 'substring_only': sum(not r['ascii_boundary_ppi_present'] for r in classified)},
        'existing_original_pages': 63, 'existing_panels_rows': [r['rows'] for r in inventory['panels']],
        'finding': 'I181 already closed PPI processing/consumer spreads and margin pass-through under its frozen gates; I158 incremental operating leverage also closed. R05/H03 require first-visible product costs and directed commodity edges, not industry PPI proxies. Current63 PMI originals contain nonmanufacturing prices, while actual admitted panels have no price fields. No independent A214 price-transmission design established.',
        'limits': ['One broad PPI query remains truncated and includes mapping/nonoverlapping substring noise; four precise aliases do not prove global historical coverage.',
                   'Ten external documents remain missing; MySQL inline bodies are not unregistered original bytes.',
                   'Existing PMI source admission does not extend to manufacturing prices, company margin, commodity cost edges, first vintage or deployment.',
                   'I193-R05/H03 source-stopped status and old first-visible/mapping gaps are preserved; no negative strategy result inferred.'],
        'new_plans': 0, 'new_attempts': 0, 'new_provider_requests': 0, 'new_accounts': 0,
        'A214_selected': False, 'source_ready_for_new_design': False, 'candidate_full_return': None,
        'deployment_qualified': False, 'next_action': NEXT,
        'temporary_cleanup': 'No temporary/test directories created. Search, source inventory and frozen old evidence are retained formal artifacts.'}
    write_json(HISTORY/'history-application.json', application)
    history_ref = s.freeze_tree(HISTORY); members = verify_bundle(history_ref, HISTORY); assert l.status() == before
    for name in PROJECT:
        raw = (ROOT/name).read_bytes(); text = raw.decode('utf-8-sig'); assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'): ast.parse(text)
        target = OUT/'project'/name; target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(raw)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    body = {**application, 'category': 'administrative_history_review', 'git_parent': PARENT,
            'history_ref': history_ref, 'history_members': members, 'readback_references': len(references),
            'readback_unique_objects': len(verified), 'readback_bytes': sum(verified.values())}
    write_json(OUT/'review.json', body); review_ref = s.freeze_tree(OUT); verify_bundle(review_ref, OUT); body['review_bundle'] = review_ref
    revision = s.seed('history_review', KEY, body); assert s.get('history_review', KEY) == (body, revision)
    l.decide({'mode': 'broad_search', 'reason': body['finding'], 'next_action': NEXT,
              'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision}, 'evidence_refs': [review_ref, history_ref]})
    after = l.status(); a, b = deepcopy(before['state']), deepcopy(after['state'])
    for key in ['mode', 'next_reason', 'next_action', 'resume_condition', 'notifications']: a.pop(key, None); b.pop(key, None)
    assert a == b, 'Administrative review changed research state'
    final = l.handoff(compact=True); assert final['next_round'] == 214 and final['lease'] is None and not final['pending_trials']
    report = {'schema': 1, 'central_body': body, 'history_review_revision': revision, 'ledger_sha256': after['sha256'],
              'prior_trials_budgets_exposures_confirmations_unchanged': True, 'budget_remaining': final['budget_remaining']}
    write_json(ROOT/REPORT, report); obj = s.stage_object(ROOT/REPORT); obj['sources'] = ['quant-research:'+REPORT]; s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'review_ref': review_ref, 'history_ref': history_ref, 'ledger_sha256': after['sha256'],
                      'history_members': members, 'readback_references': body['readback_references'],
                      'readback_unique_objects': body['readback_unique_objects'], 'budget_remaining': final['budget_remaining']}))


if __name__ == '__main__': main()
