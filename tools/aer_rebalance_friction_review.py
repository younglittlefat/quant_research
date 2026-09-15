"""Close history59 and verify existing Base costs without a new research trial."""
from copy import deepcopy
from pathlib import Path
import ast
import json
import subprocess
import sys

import pandas as pd

from aer_rebalance_friction_history import ROOT, OUT as HISTORY, PREP, BEFORE, PARENT, ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import canonical_hash

OUT = ROOT/'artifacts/aer-rebalance-friction-review-v1'
POST = ROOT/'artifacts/aer-rebalance-friction-post-v1'
KEY = 'adaptive_etf_rotation/rebalance-friction-history-v59'
REPORT = 'reports/aer-rebalance-friction-review.json'
PROJECT = ['tools/aer_rebalance_friction_history.py', 'tools/aer_rebalance_friction_inventory.py',
           'tools/aer_rebalance_friction_review.py', 'reports/aer-rebalance-friction-review.md',
           'docs/agent-handoff.md', 'docs/development-plan.md']
NEXT = ('Fresh central storage recall and exact original review for a materially different economic mechanism, '
        'then verify all actual required fields, clocks and complete Base dependencies before any A214 formula '
        'or bounded same-ledger registration. Existing minimum-notional, reversal and deferred-accumulation '
        'filters are already part of Base. Do not retune A197 covariance penalty/window, I77 score, cadence, '
        'hold age or execution delay, or claim the entire recorded commission column is avoidable fixed fees. '
        'Preserve A197 zero opportunity and two implementation failures; I77-D01 is only an old synthetic '
        'research seed whose subsequent I78 disposition is not certified here. Preserve source150 conditional '
        'readiness and all A213/earlier failures, exposed history, activity, power, cost, risk and execution gates. '
        'No new candidate or provider request in this review. Any new inputs need complete actual qualification; '
        'max2 future confirmations each require at least252 unoccurred trading days. No qualified replacement.')


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def post(s, l):
    report = read_json(ROOT/REPORT)
    assert s.get('history_review', KEY) == (report['central_body'], report['history_review_revision'])
    assert l.status()['sha256'] == report['ledger_sha256'] and not git('status', '--porcelain')
    assert git('rev-parse', 'HEAD^') == PARENT
    changed = git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines()
    assert set(changed) == set(PROJECT+[REPORT])
    m = read_json(s.resolve(report['central_body']['review_bundle']['sha256']))['files']
    for name in PROJECT:
        assert file_hash(ROOT/name) == m['project/'+name]['sha256']
    obj = s.stage_object(ROOT/REPORT); obj['sources'] = ['quant-research:'+REPORT]; s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    h = l.handoff(compact=True)
    assert h['next_round'] == 214 and h['lease'] is None and not h['pending_trials'] and not h['deployment_allowed']
    assert not POST.exists(); POST.mkdir()
    proof = {'git_head': git('rev-parse', 'HEAD'), 'git_parent': PARENT, 'changed_files': changed,
             'ledger_sha256': report['ledger_sha256'], 'report_object': obj, 'handoff': h,
             'project_hashes_match': True, 'git_clean': True}
    write_json(POST/'post-commit.json', proof)
    bundle = s.freeze_tree(POST)
    assert read_json(s.resolve(read_json(s.resolve(bundle['sha256']))['files']['post-commit.json']['sha256'])) == proof
    print(json.dumps({'post_commit': proof['git_head'], 'proof_ref': bundle, 'ledger_sha256': report['ledger_sha256']}))


def main():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    if '--post-commit' in sys.argv:
        return post(s, l)
    before = read_json(HISTORY/'lane-before.json')
    assert before['sha256'] == BEFORE and l.status() == before and git('rev-parse', 'HEAD') == PARENT
    h = l.handoff(compact=True)
    assert h['next_round'] == 214 and h['lease'] is None and not h['pending_trials']
    assert not git('diff', '--', 'src', 'tests')
    assert not OUT.exists() and not (HISTORY/'artifact_bundle.json').exists()
    OUT.mkdir(); write_json(OUT/'lane-before.json', before)
    verified = {}; reference_count = 0

    def verify(path, obj):
        nonlocal reference_count
        assert file_hash(path) == obj['sha256']
        if 'byte_size' in obj:
            assert path.stat().st_size == obj['byte_size']
        if obj['sha256'] not in verified:
            assert s.resolve(obj['sha256']).read_bytes() == path.read_bytes()
            verified[obj['sha256']] = path.stat().st_size
        reference_count += 1

    def bundle_verify(bundle, root):
        m = read_json(s.resolve(bundle['sha256']))['files']
        for name, obj in m.items():
            verify(root/Path(name), obj)
        return len(m)

    prep = read_json(HISTORY/'preparation-ref.json'); prep_members = bundle_verify(prep, PREP)
    searches = read_json(HISTORY/'search-summary.json')['queries']
    exact = read_json(HISTORY/'exact-review.json')
    assert len(searches) == 8 and not any(x['truncated'] for x in searches)
    assert all(len(x['external_scan']['skipped_documents']) == 10 for x in searches)
    assert len(exact['documents']) == 33 and exact['raw_verified'] == 7 and len(exact['continuous']) == 50
    for row in exact['documents']:
        if row['raw_verified']:
            verify(HISTORY/f"exact-{row['index']:03}-original.bin", row)
    linked = read_json(HISTORY/'iter77-linked/readback.json')['records']
    assert len(linked) == 4 and sum(x['raw_verified'] for x in linked) == 2
    for row in linked:
        if row['raw_verified']:
            verify(HISTORY/f"iter77-linked/{row['index']:02}-original.bin", {'sha256': row['original_sha256']})
    cards = pd.read_csv(HISTORY/'exact-021-original.bin')
    methods = pd.read_csv(HISTORY/'iter77-linked/02-original.bin')
    assert len(cards) == len(methods) == 20 and cards.item_id.is_unique and methods.item_id.is_unique
    joined = cards.merge(methods, on='item_id', suffixes=('_card', '_method'), validate='one_to_one')
    assert joined.title_card.eq(joined.title_method).all() and methods.cost_bps_per_side.eq(5).all()
    statuses = cards.candidate_status.value_counts().to_dict()
    assert statuses == {'split_unstable_closed': 12, 'diagnostic_only': 4, 'seed_for_iter78': 1,
                        'active_loss_concentration_closed': 1, 'negative_control': 1, 'component_dominated_closed': 1}
    write_json(HISTORY/'iter77-exact-application.json', {'cards': cards.to_dict('records'),
        'formal_methods': methods.to_dict('records'), 'matched_item_titles': 20, 'status_counts': statuses,
        'formula_boundary': 'The observed formal/probe inventories do not list strategy_contracts.json. Method results and cards certify titles/statuses, not exact numerical implementation thresholds. Do not invent them.',
        'seed_boundary': 'D01 remains its original synthetic diagnostic seed_for_iter78; subsequent I78 disposition not reviewed or promoted here.',
        'cohort_boundary': 'Old metrics retain original reference, sample, costs and implementation; no cross-cohort ranking against current Base.'})
    rules = []
    for index in [3, 9, 15, 22, 25, 27, 29, 31]:
        meta = read_json(HISTORY/f'exact-{index:03}-metadata.json')
        for rule in meta['body']['contracts']:
            content = json.dumps(rule).lower()
            if 'no-trade' in content or 'no trade' in content:
                rules.append({'document_index': index, 'run_id': meta['run_id'], 'original_sha256': meta['sha256'], 'contract': rule})
    assert len(rules) == 9
    write_json(HISTORY/'exact-no-trade-contracts.json', {'records': rules,
        'classification': 'I114-E05/I115-E05 are governance without target change; I105-E03 is execution-risk state; I52-A04/D03 and I47-50 rows are actual residual/score no-trade definitions. I145 source gates are source diagnostics.',
        'continuous_scope': '50 trial hits include provenance/context matches. Empty local helper occurrences do not establish 50 no-trade strategy definitions.'})

    trials = {f'AER-TRACKING-COST-{n}': before['state']['trials'][f'AER-TRACKING-COST-{n}'] for n in [28, 29, 30]}
    assert len({canonical_hash(t['experiment']) for t in trials.values()}) == 1
    assert [t['status'] for t in trials.values()] == ['blocked', 'blocked', 'completed']
    t30 = trials['AER-TRACKING-COST-30']; manifest = read_json(s.resolve(t30['outcome']['evidence_refs'][0]['sha256']))['files']
    old = HISTORY/'A197-original'; old.mkdir()
    for name in ['result.json', 'development-review.json']:
        obj = manifest[name]; (old/name).write_bytes(s.resolve(obj['sha256']).read_bytes()); verify(old/name, obj)
    result = read_json(old/'result.json')
    assert result == t30['outcome']['finding'] and result['status'] == 'insufficient_effective_sample'
    assert result['accounts_reused_without_replay'] == 6 and result['candidate_full_return'] is None
    assert len(result['gates']) == 4 and all(not x['passed'] and x['evidence']['interventions'] == 0 for x in result['gates'].values())
    write_json(old/'contracts-outcomes-reflections.json', {'trials': trials, 'source_bundle': t30['outcome']['evidence_refs'][0],
        'application': 'Retain zero opportunity of the exact covariance rule; 28/29 are implementation failures, not economic negatives. No penalty/window retuning; no rejection of all friction mechanisms.'})

    inv = read_json(HISTORY/'actual-cost-inventory/inventory.json')
    sm = read_json(s.resolve(inv['source151_ref']['sha256']))['files']
    for entry in inv['account_refs']:
        assert entry['ref'] == sm[entry['member']]; verify(HISTORY/entry['destination'], entry['ref'])
    accounts = read_json(HISTORY/'actual-cost-inventory/accounts.json')
    rechecks = []
    for row in inv['accounts']:
        a = accounts['deployed:'+row['variant']]; identity = a['identity']
        assert canonical_hash(identity) == a['account_id'] == row['account_id']
        assert identity['delay'] == 1 and identity['initial_cash'] == 50000
        for name, obj in inv['code_refs'].items():
            path = HISTORY/'actual-cost-inventory/current-code'/name
            assert file_hash(path) == file_hash(ROOT/name) == obj['sha256']
            assert identity['computation_files'][name.removeprefix('src/quant_research/')] == obj['sha256']
        folder = HISTORY/'actual-cost-inventory/run/accounts'/a['account_id']
        orders = pd.read_parquet(folder/'order_ledger.parquet'); daily = pd.read_parquet(folder/'daily_equity.parquet')
        totals = {'proportional_brokerage_cny': 0., 'minimum_fee_premium_cny': 0., 'contractual_slippage_cny': 0.}
        count = 0; error = 0.
        for o in orders.itertuples():
            if o.filled_shares == 0:
                assert o.commission_cny == 0; continue
            count += 1; notional = abs(o.filled_shares)*o.execution_price
            broker = max(5., .0003*notional); slip = (o.cost_bps-3)/10000*notional
            totals['proportional_brokerage_cny'] += .0003*notional
            totals['minimum_fee_premium_cny'] += broker-.0003*notional
            totals['contractual_slippage_cny'] += slip
            error = max(error, abs(broker+slip-o.commission_cny))
        assert count == row['filled_orders'] == 157 and len(daily) == row['formation_sessions'] == 609
        assert error < 1e-7 and all(abs(v-row[k]) < 1e-7 for k, v in totals.items())
        assert abs(sum(totals.values())-daily.commission_cny.sum()) < 1e-7
        rechecks.append({'variant': row['variant'], 'filled_orders': count, 'maximum_fee_error': error,
                         'cost_components': totals, 'daily_fee_total_equal': True})
    write_json(OUT/'cost-independent-readback.json', {'records': rechecks,
        'identity_code_hashes_equal': True, 'source151_members_equal': True,
        'interpretation': 'Recorded commission includes brokerage plus contractual adverse slippage. Minimum-fee premium alone is small; descriptive cost/capital annualization is neither compounded return bound nor savings forecast.'})

    application = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'ledger_sha256_before': BEFORE,
        'queries': [{k: x[k] for k in ['query', 'legacy_matches', 'continuous_matches', 'truncated']} for x in searches],
        'exact_documents': 33, 'unique_exact_hashes': len({x['sha256'] for x in exact['documents']}),
        'exact_raw_originals': 7, 'continuous_trial_hits': 50, 'linked_documents': 4, 'linked_raw_originals': 2,
        'A197_original_results': 2, 'external_missing_documents_per_query': 10,
        'iter77_status_counts': statuses, 'actual_Base_costs': inv['accounts'],
        'actual_existing_execution_policy': inv['actual_existing_execution_policy'],
        'finding': 'Base already filters small and adjacent reversal orders. Normal minimum-fee premium is57.86718CNY of2287.77358CNY recorded cost; the column includes proportional brokerage and slippage. A197 exact covariance rule had zero intervention/saving; I77 twelve execution variants closed. No independent A214 cost-buffer proposition established.',
        'limits': ['Bounded lexical recall with ten missing external documents is not global novelty proof.',
                   'MySQL inline bodies do not certify unregistered original bytes; I77 threshold formulas and subsequent I78 status remain unresolved.',
                   'Governance/source provenance matches are not executable no-trade mechanisms.',
                   'A197 original 43-carrier and current source151 44-carrier identities remain separate; no historic account rerun or changed old definition.',
                   'Cost decomposition does not establish counterfactual trade savings, unchanged risk or higher returns.'],
        'preparation_ref': prep, 'preparation_members': prep_members,
        'new_plans': 0, 'new_attempts': 0, 'new_accounts': 0, 'new_provider_requests': 0,
        'A214_selected': False, 'candidate_full_return': None, 'deployment_qualified': False,
        'temporary_cleanup': 'No temporary/test directories created; formal source/history evidence retained.', 'next_action': NEXT}
    write_json(HISTORY/'history-application.json', application)
    history_ref = s.freeze_tree(HISTORY); members = bundle_verify(history_ref, HISTORY)
    assert l.status() == before
    for name in PROJECT:
        raw = (ROOT/name).read_bytes(); text = raw.decode('utf-8-sig')
        assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'): ast.parse(text)
        target = OUT/'project'/name; target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(raw)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    body = {**application, 'category': 'administrative_history_review', 'git_parent': PARENT,
            'history_ref': history_ref, 'history_members': members, 'readback_references': reference_count,
            'readback_unique_objects': len(verified), 'readback_bytes': sum(verified.values())}
    write_json(OUT/'review.json', body); review_ref = s.freeze_tree(OUT); bundle_verify(review_ref, OUT)
    body['review_bundle'] = review_ref
    revision = s.seed('history_review', KEY, body); assert s.get('history_review', KEY) == (body, revision)
    l.decide({'mode': 'broad_search', 'reason': body['finding'], 'next_action': NEXT,
              'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision},
              'evidence_refs': [review_ref, history_ref]})
    after = l.status(); a, b = deepcopy(before['state']), deepcopy(after['state'])
    for key in ['mode', 'next_reason', 'next_action', 'resume_condition', 'notifications']:
        a.pop(key, None); b.pop(key, None)
    assert a == b, 'Administrative history review changed research state'
    final = l.handoff(compact=True)
    assert final['next_round'] == 214 and final['lease'] is None and not final['pending_trials']
    report = {'schema': 1, 'history_review_revision': revision, 'ledger_sha256': after['sha256'],
              'central_body': body, 'prior_trials_budgets_exposures_confirmations_unchanged': True,
              'next_round': final['next_round'], 'pending_trials': final['pending_trials'],
              'budget_remaining': final['budget_remaining']}
    write_json(ROOT/REPORT, report); obj = s.stage_object(ROOT/REPORT)
    obj['sources'] = ['quant-research:'+REPORT]; s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'review_ref': review_ref, 'history_ref': history_ref, 'ledger_sha256': after['sha256'],
                      'history_members': members, 'readback_references': body['readback_references'],
                      'readback_unique_objects': body['readback_unique_objects'], 'budget_remaining': final['budget_remaining']}))


if __name__ == '__main__': main()
