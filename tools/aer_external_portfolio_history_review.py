"""Publish H64 exact history and field-scope evidence without a research attempt."""
from copy import deepcopy
from pathlib import Path
import argparse, ast, json, re, subprocess
import numpy as np
import pandas as pd
from aer_external_portfolio_history import ROOT, OUT as HISTORY, PREP, BEFORE, PARENT
from aer_external_portfolio_history_application import NEXT
from aer_safe_monthly_verify import Visible
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT = ROOT/'artifacts/aer-external-portfolio-review-v1'
POST = ROOT/'artifacts/aer-external-portfolio-post-v1'
KEY = 'adaptive_etf_rotation/external-portfolio-and-funding-history-v64'
REPORT = 'reports/aer-external-portfolio-review.json'
PROJECT = ['tools/aer_external_portfolio_history.py', 'tools/aer_external_portfolio_history_supplement.py',
    'tools/aer_external_portfolio_history_application.py', 'tools/aer_external_portfolio_history_review.py',
    'reports/aer-external-portfolio-review.md', 'docs/agent-handoff.md', 'docs/development-plan.md']


def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(HISTORY/'lane-before.json'); assert before['sha256'] == BEFORE and l.status() == before and git('rev-parse', 'HEAD') == PARENT
    assert not OUT.exists(); verified = {}; references = []
    def check(path, obj):
        assert file_hash(path) == obj['sha256']
        if 'byte_size' in obj: assert path.stat().st_size == obj['byte_size']
        if obj['sha256'] not in verified:
            assert s.resolve(obj['sha256']).read_bytes() == path.read_bytes(); verified[obj['sha256']] = path.stat().st_size
        references.append(obj['sha256'])
    def bundle(obj, folder):
        files = read_json(s.resolve(obj['sha256']))['files']
        for name, member in files.items(): check(folder/name, member)
        return files
    history_ref = {'path': str(HISTORY/'artifact_bundle.json'), 'sha256': file_hash(HISTORY/'artifact_bundle.json')}
    members = bundle(history_ref, HISTORY)
    for name in ['preparation-ref.json', 'supplement-preparation-ref.json', 'funding-preparation-ref.json']:
        obj = read_json(HISTORY/name); bundle(obj, Path(obj['path']).parent)
    assert file_hash(ROOT/'tools/aer_external_portfolio_history.py') == read_json(PREP/'plan.json')['driver_ref']['sha256']
    assert file_hash(ROOT/'tools/aer_external_portfolio_history_supplement.py') == read_json(ROOT/'artifacts/aer-history-v64-supplement-preparation/plan.json')['driver_ref']['sha256']
    assert file_hash(ROOT/'tools/aer_external_portfolio_history_application.py') == file_hash(HISTORY/'application-code.py')
    assert file_hash(HISTORY/'recall-code.py') == read_json(HISTORY/'recall-plan.json')['driver_ref']['sha256']
    app = read_json(HISTORY/'history-application.json'); assert app['ledger_sha256_before'] == BEFORE and app['next_action'] == NEXT
    assert app['mechanism_ready_for_frozen_design'] and not app['A214_selected'] and not app['candidate_designed']
    assert app['new_plans'] == app['new_attempts'] == app['new_provider_requests'] == app['new_accounts'] == 0
    searches = [read_json(HISTORY/f'{i:02}-search.json') for i in range(20)]; trial_ids = set()
    for data in searches:
        r = data['result']; assert r['continuous']['ledger_sha256'] == BEFORE and not r['legacy']['results_truncated']
        assert len(r['legacy']['external_scan']['skipped_documents']) == 10
        for hit in r['continuous']['matches']:
            assert before['state']['trials'][hit['trial_id']]['plan_hash'] == hit['plan_hash']; trial_ids.add(hit['trial_id'])
    assert len(trial_ids) == app['continuous_trials'] == 27
    groups = [(HISTORY, read_json(HISTORY/'exact-review.json')['documents'], 'exact-{i:03}'),
        (HISTORY/'funding-exact', read_json(HISTORY/'funding-exact/exact-review.json')['documents'], 'exact-{i:03}'),
        (HISTORY/'northbound-exact', read_json(HISTORY/'northbound-exact-review.json')['documents'], '{i:02}'),
        (HISTORY/'I194-recall', read_json(HISTORY/'I194-exact-review.json')['documents'], '{i:02}')]
    identities = set(); originals = set(); reads = 0
    for folder, docs, pattern in groups:
        for d in docs:
            prefix = pattern.format(i=d['index']); metadata = read_json(folder/f'{prefix}-metadata.json')
            with s.connection() as conn, conn.cursor() as cur:
                cur.execute('SELECT content_json,content_text,object_uri,sha256 FROM research_artifact_document WHERE run_id=%s AND logical_name=%s', (d['run_id'], d['logical_name']))
                row = cur.fetchone(); conn.rollback()
            assert row and row[3] == d['sha256'] == metadata['sha256'] and row[2] == metadata['object_uri']
            assert (json.loads(row[0]) if row[0] else row[1]) == metadata['body']
            identity = (d['run_id'], d['logical_name'], d['sha256']); identities.add(identity); reads += 1
            if d['raw_verified']: check(folder/f'{prefix}-original.bin', d); originals.add(identity)
            else: assert d['raw_gap'] and metadata['body'] is not None
    assert reads == 37 and len(identities) == 35 and len(originals) == 2 and app['missing_original_metadata_identities'] == 33
    provenance = read_json(HISTORY/'source-recall-proofs.json'); manifests = {k: read_json(s.resolve(obj['sha256']))['files'] for k, obj in provenance['source_refs'].items()}
    assert len(provenance['references']) == app['source_recall_members'] == 30
    for p in provenance['references']:
        assert manifests[p['source']][p['member']] == p['ref']; check(HISTORY/p['destination'], p['ref'])
    old = read_json(HISTORY/'old-economic-definitions.json'); recovered = read_json(HISTORY/'h04-bound-evidence.json')['records']
    bindings = read_json(HISTORY/'I194-recall/00-metadata.json')['body']
    for row in recovered:
        assert bindings[row['name']] == row['ref'] and row['raw_verified'] and row['initial_NAS_gap']
        check(HISTORY/row['destination'], row['ref'])
    h04 = read_json(HISTORY/'I194-recall/h04_contract.json'); hr = read_json(HISTORY/'I194-recall/h04_result.json')
    assert h04 == old['H04']['contract'] and hr == old['H04']['result']
    assert h04['capital_cny'] == 50000 and h04['cost_bps_per_side'] == [5, 20] and h04['minimum_events'] == 12
    assert [x['estimated_power'] for x in hr['items']] == [.00291, .00289] and not hr['joint_admitted'] and not hr['validation_returns_computed']
    first = read_json(HISTORY/'northbound-exact/04-metadata.json')['body']; windows = read_json(HISTORY/'northbound-exact/09-metadata.json')['body']
    assert old['northbound']['policy'] == first['macro_feature_policy'] and old['northbound']['historical_best'] == first['best_full_common_tradeoff']
    for typ, expected in [('calendar_year', (8, 5)), ('rolling_3y', (3, 3))]:
        rows = [r for r in windows if r['window_type'] == typ]
        assert (len(rows), sum(r['annualized_return_delta'] > 0 and r['max_drawdown_delta'] > 0 for r in rows)) == expected
    for i, count in [(14, 9), (21, 12)]:
        body = read_json(HISTORY/f'northbound-exact/{i:02}-metadata.json')['body']; comparisons = body['full_common_comparisons_vs_reference']
        assert len(comparisons) == count and not any(x['max_drawdown_delta'] >= 0 and x['annualized_return_delta'] > 0 and x['sharpe_delta'] > 0 for x in comparisons)
        assert not body['conclusion']['daily_signal_change_allowed'] and not body['conclusion']['live_trading_allowed']
    for name in ['A203', 'A206', 'A213']:
        r = read_json(HISTORY/f'source-recall/{name}/result.json'); e = read_json(HISTORY/f'source-recall/{name}/experiment.json')
        assert e == old['continuous_experiments'][name]['experiment'] and r['candidate_full_return'] is None and len(r['gates']) == 4
        assert all(not g['passed'] and not g['checks']['development_power'] for g in r['gates'].values())
        assert old['continuous_experiments'][name]['powers'] == [g['evidence']['power_planning']['power_for_1pp'] for g in r['gates'].values()]
    semantic = read_json(HISTORY/'source-semantic-review.json'); qualification = read_json(HISTORY/'source-recall/source158/input-qualification.json')
    assert semantic['source158_qualification_unchanged'] == qualification and qualification['source_ready_for_development'] and not qualification['strict_historical_PIT_qualified']
    parser = Visible(); parser.feed((HISTORY/'source-recall/source156/raw/008/decoded.html').read_text(encoding='utf-8')); text = re.sub(r'\s+', '', ''.join(parser.parts))
    assert semantic['IIP_definition_span'] == text[text.index('4.2货币和存款：'):text.index('4.3贷款：')]
    parser = Visible(); parser.feed((HISTORY/'source-recall/source156/raw/007/decoded.html').read_text(encoding='utf-8')); text = re.sub(r'\s+', '', ''.join(parser.parts))
    assert semantic['BOP_parent_span'] in text and semantic['BOP_asset_liability_spans'] in text
    fields = ['iip_r18', 'iip_r45']; q = pd.read_parquet(HISTORY/'source-recall/source158/original-quarter-input.parquet')
    daily = pd.read_parquet(HISTORY/'source-recall/source158/daily-page-publication-input.parquet'); captured = pd.read_parquet(HISTORY/'source-recall/source158/daily-captured-version-input.parquet')
    assert len(q) == 21 and len(daily) == len(captured) == 1222 and q[fields].gt(0).all().all()
    assert daily.usable.all() and not captured.usable.any() and captured[fields].isna().all().all()
    tables = read_json(HISTORY/'source-recall/source158/inputs/source157/original-tables.json')
    for _, row in q.iterrows():
        table = next(t for t in tables if t['kind'] == 'iip' and t['quarter'] == row.quarter)
        for f, rn in zip(fields, [18, 45]): assert row[f] == float(table['rows'][rn-1]['values']['USD']['value'])
    for _, row in daily.iterrows():
        eligible = q.loc[q.bop_available_at.le(row.cutoff) & q.iip_available_at.le(row.cutoff)].sort_values('quarter'); source = eligible.iloc[-1]
        assert row.quarter == source.quarter and row.iip_original_sha256 == source.iip_original_sha256
        np.testing.assert_array_equal(row[fields].to_numpy(dtype=float), source[fields].to_numpy(dtype=float))
    assert read_json(HISTORY/'manual-inspection-failure.json')['field'] == 'same_risk_pass'
    for name in PROJECT:
        text = (ROOT/name).read_bytes().decode('utf-8-sig'); assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'): ast.parse(text)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    OUT.mkdir()
    for name in PROJECT:
        p = OUT/'project'/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes((ROOT/name).read_bytes())
    body = {**app, 'category': 'administrative_history_review', 'git_parent': PARENT, 'history_ref': history_ref,
        'history_members': len(members), 'readback_references': len(references), 'readback_unique_objects': len(verified), 'readback_bytes': sum(verified.values())}
    write_json(OUT/'review.json', body); review_ref = s.freeze_tree(OUT); bundle(review_ref, OUT); body['review_bundle'] = review_ref
    assert l.status() == before
    revision = s.seed('history_review', KEY, body); assert s.get('history_review', KEY) == (body, revision)
    l.decide({'mode': 'broad_search', 'reason': body['finding'], 'next_action': NEXT,
        'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision}, 'evidence_refs': [review_ref, history_ref]})
    after = l.status(); a, b = deepcopy(before['state']), deepcopy(after['state'])
    for key in ['mode', 'next_reason', 'next_action', 'resume_condition', 'notifications']: a.pop(key, None); b.pop(key, None)
    assert a == b
    h = l.handoff(compact=True); assert h['next_round'] == 214 and h['lease'] is None and not h['pending_trials'] and h['new_trials'] == 158
    report = {'schema': 1, 'central_body': body, 'history_review_revision': revision, 'ledger_sha256': after['sha256'],
        'prior_trials_budgets_exposures_confirmations_unchanged': True, 'budget_remaining': h['budget_remaining']}
    write_json(ROOT/REPORT, report); obj = s.stage_object(ROOT/REPORT); obj['sources'] = ['quant-research:'+REPORT]; s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'history_ref': history_ref, 'review_ref': review_ref, 'ledger_sha256': after['sha256'],
        'readback_references': body['readback_references'], 'readback_unique_objects': body['readback_unique_objects'], 'readback_bytes': body['readback_bytes'], 'budget_remaining': h['budget_remaining']}), flush=True)


def post():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); report = read_json(ROOT/REPORT); body = report['central_body']
    assert s.get('history_review', KEY) == (body, report['history_review_revision'])
    assert l.status()['sha256'] == report['ledger_sha256'] and not git('status', '--porcelain') and git('rev-parse', 'HEAD^') == PARENT
    changed = git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines(); assert set(changed) == set(PROJECT+[REPORT])
    m = read_json(s.resolve(body['review_bundle']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name) == m['project/'+name]['sha256']
    obj = s.stage_object(ROOT/REPORT); obj['sources'] = ['quant-research:'+REPORT]; s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    h = l.handoff(compact=True); assert h['next_round'] == 214 and h['lease'] is None and not h['pending_trials'] and not h['deployment_allowed']
    assert not POST.exists(); POST.mkdir()
    proof = {'git_head': git('rev-parse', 'HEAD'), 'git_parent': PARENT, 'changed_files': changed,
        'ledger_sha256': report['ledger_sha256'], 'report_object': obj, 'handoff': h, 'project_hashes_match': True, 'git_clean': True}
    write_json(POST/'post-commit.json', proof); bundle = s.freeze_tree(POST)
    assert read_json(s.resolve(read_json(s.resolve(bundle['sha256']))['files']['post-commit.json']['sha256'])) == proof
    print(json.dumps({'git_head': proof['git_head'], 'post_ref': bundle, 'ledger_sha256': report['ledger_sha256']}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['audit', 'post'])
    {'audit': audit, 'post': post}[parser.parse_args().action]()
