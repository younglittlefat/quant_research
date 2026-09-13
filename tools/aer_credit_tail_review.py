"""Independent NAS/source chronology audit, central publication and Git acceptance."""
from copy import deepcopy
from pathlib import Path
import ast
import json
import re
import subprocess
import sys
import numpy as np
import pandas as pd

from aer_credit_tail_source import ROOT, OUT as SOURCE, PREP, HISTORY, TRIAL, PARENT, CAP, SECONDS, ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

AUDIT = ROOT/'artifacts/aer-credit-tail-review-v1'
POST = ROOT/'artifacts/aer-credit-tail-post-v1'
REPORT = 'reports/aer-credit-tail-review.json'
KEY = 'adaptive_etf_rotation/household-credit-history-v57'
FIELDS = ['household_total', 'corporate_total', 'corporate_short', 'corporate_long', 'corporate_bills', 'nonbank']
PROJECT = ['tools/aer_household_credit_history.py', 'tools/aer_household_source_inventory.py', 'tools/aer_household_history_application.py',
    'tools/aer_credit_tail_source.py', 'tools/aer_credit_tail_inputs.py', 'tools/aer_credit_tail_review.py',
    'docs/adaptive-etf-credit-tail-source.md', 'reports/aer-credit-tail-source.json', 'reports/aer-credit-tail-review.md',
    'docs/agent-handoff.md', 'docs/development-plan.md']
NEXT = ('Source150 actualJune2026loan original andfull565market/1222date preparation admitted only latest sixcommon fields under retained own-publication clocks. '
    'History57 preserves I27mortgage-loan-level source gap/ETFflow proxy, I194-H01TSFfirstrelease gap, I95/I124money/credit formulas, A201fourpower failures, A21213/6activitystop. '
    'Next assess a materially distinct household balance-sheet mechanism with these alreadyverified actual inputs; freeze exact economic hypothesis, carriers/control/formula/fees/sample and gates in a separate same-ledger bounded plan before A213 targets. '
    'Do not equate householdtotal with mortgages/consumption/purpose, retune A201/A212, substitute TSF, or assume longer lookbacks are ready. '
    'If a proposed formula needs additional periods/fields/carrier dependencies, qualify them in a registered source-only plan before the formula. '
    'Old household maturity gaps, YTDrevision contamination,10missingexternaldocuments, unregistered oldoriginals and firstvintage/openingdepth/productionidentity limits persist. '
    'All old budgets/results/exposure and original scientific gates persist, including max2confirmations >=252unoccurred trading days. No qualified replacement.')


def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True); report = read_json(ROOT/'reports/aer-credit-tail-source.json')
    assert before['sha256'] == report['handoff']['ledger_sha256'] and h['lease'] is None and not h['pending_trials']
    assert h['next_round'] == 213 and git('rev-parse', 'HEAD') == PARENT
    if AUDIT.exists():
        assert {p.name for p in AUDIT.iterdir()} == {'review-before-float-fix.py', 'budget-inspection-failure.json'}
        failure = read_json(AUDIT/'budget-inspection-failure.json')
        assert file_hash(AUDIT/'review-before-float-fix.py') == failure['code_sha256']
        assert before['sha256'] == failure['ledger_unchanged_sha256']
    else: AUDIT.mkdir()
    references = []; objects = {}; manifests = {}
    def raw(item):
        path = s.resolve(item['sha256'])
        assert file_hash(path) == item['sha256']
        if 'byte_size' in item: assert path.stat().st_size == item['byte_size']
        references.append(item); objects[item['sha256']] = path.stat().st_size
        return path.read_bytes()
    bundles = [(SOURCE, report['evidence_ref']), (PREP, report['preparation_ref']), (HISTORY, report['history_ref']),
        (ROOT/'artifacts/aer-history-v57-preparation', ref(ROOT/'artifacts/aer-history-v57-preparation/artifact_bundle.json')),
        (ROOT/'artifacts/aer-household-broad-history-preparation-v1', ref(ROOT/'artifacts/aer-household-broad-history-preparation-v1/artifact_bundle.json'))]
    for folder, bundle in bundles:
        members = json.loads(raw(bundle))['files']; manifests[folder.name] = members
        for name, item in members.items(): assert (folder/Path(name)).read_bytes() == raw(item)
    sm = manifests[SOURCE.name]; pf = read_json(PREP/'preflight.json')
    assert file_hash(ROOT/'tools/aer_credit_tail_inputs.py') == sm['aer_credit_tail_inputs.py']['sha256']
    for name, obj in pf['code_refs'].items():
        path = ROOT/('docs' if name.endswith('.md') else 'tools')/name; assert file_hash(path) == obj['sha256']
    for name, sha in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name) == sha
    assert file_hash(ROOT/'tools/aer_development_evaluation.py') == pf['evaluator_ref']['sha256']
    copied = read_json(SOURCE/'input-proofs.json')['references']; assert len(copied) == 635
    for row in copied:
        selection = pf['source48_selection'] if row['source'] == 'source48' else pf['market_selection']
        assert selection[row['member']] == row['ref'] and sm[row['destination']]['sha256'] == row['ref']['sha256']
    def frame(name): return pd.read_parquet(s.resolve(sm[name]['sha256']))
    printed = frame('printed_loan_flows.parquet'); monthly = frame('release_based_monthly_changes.parquet')
    oldprinted = frame('inputs/source48/printed_loan_flows.parquet'); oldmonthly = frame('inputs/source48/release_based_monthly_changes.parquet')
    pd.testing.assert_frame_equal(printed.iloc[:-1].reset_index(drop=True), oldprinted, check_exact=True)
    pd.testing.assert_frame_equal(monthly.iloc[:-1].reset_index(drop=True), oldmonthly, check_exact=True)
    assert len(printed) == 64 and len(monthly) == 63 and np.isfinite(monthly[FIELDS].to_numpy()).all()
    html = raw(sm['raw/001/response.body']).decode('utf-8')
    # A full independent regex binds each signed field to its own household/corporate segment.
    pattern = (r'住户贷款减少(3668)亿元，其中，短期贷款减少5881亿元，中长期贷款增加2212亿元；'
        r'企（事）业单位贷款增加(11\.13)万亿元，其中，短期贷款增加(4\.59)万亿元，中长期贷款增加(5\.55)万亿元，'
        r'票据融资增加(8143)亿元；非银行业金融机构贷款减少(4223)亿元')
    hits = re.findall(pattern, re.sub(r'\s+', '', re.sub('<[^>]*>', '', html))); assert len(hits) == 1
    vals = np.array([float(x) for x in hits[0]])*np.array([-1., 10000., 10000., 10000., 1., -1.])
    np.testing.assert_allclose(printed.iloc[-1][FIELDS].to_numpy(float), vals, atol=1e-10, rtol=0)
    np.testing.assert_allclose(monthly.iloc[-1][FIELDS].to_numpy(float), vals-oldprinted.iloc[-1][FIELDS].to_numpy(float), atol=1e-10, rtol=0)
    assert printed.iloc[-1].release_at == pd.Timestamp('2026-07-15 15:00:09')
    assert printed.iloc[-1].available_at == pd.Timestamp('2026-07-15 20:00:00')
    lineage = read_json(SOURCE/'monthly-source-lineage.json'); oldlineage = read_json(SOURCE/'inputs/source48/monthly-source-lineage.json')
    assert lineage[:-1] == oldlineage and len(lineage) == 64
    assert lineage[-1]['monthly_value_source_sha256'] == printed.iloc[-2:].original_sha256.tolist()
    base = frame('prepared-base-targets.parquet').set_index('formation_date')
    original = pd.read_parquet(s.resolve('ac4e613633bf67a9c7c28e893916573c85811e700152d2ba34d5d5401cf65225')).set_index('formation_date')
    pd.testing.assert_frame_equal(base, original, check_exact=True)
    assert base.shape == (1222, 44)
    daily = frame('daily-common-loan-input.parquet'); assert daily.formation_date.tolist() == base.index.strftime('%Y-%m-%d').tolist()
    checks = []; changed = []
    for row in daily.itertuples(index=False):
        cutoff = pd.Timestamp(row.formation_date+' 23:59:00')
        eligible = monthly.loc[monthly.available_at.le(cutoff)]; assert not eligible.empty
        expected = eligible.iloc[-1]; prior = oldmonthly.loc[oldmonthly.available_at.le(cutoff)].iloc[-1]
        assert row.month == expected.month and row.original_sha256 == expected.original_sha256
        for field in FIELDS: assert getattr(row, field) == expected[field]
        for dep in next(r for r in lineage if r['month'] == row.month)['monthly_value_source_sha256']:
            assert printed.loc[printed.original_sha256.eq(dep), 'available_at'].iloc[0] <= cutoff
        if row.month != prior.month: changed.append(row.formation_date)
        checks.append({'formation_date': row.formation_date, 'latest_month': row.month, 'common_fields_equal': 6})
    assert changed == ['2026-07-15', '2026-07-16']
    # Publication edge checked separately from daily reused values.
    for stamp, month in [('2026-07-15 19:59:59', '2026-05'), ('2026-07-15 20:00:00', '2026-06')]:
        assert monthly.loc[monthly.available_at.le(pd.Timestamp(stamp))].iloc[-1]['month'] == month
    application = read_json(HISTORY/'history-application.json')
    assert len(application['queries']) == 15 and all(not q['truncated'] for q in application['queries'])
    assert application['exact_document_references'] == 3 and application['exact_original_documents'] == 0 and application['continuous_trials'] == 43
    old = read_json(PREP/'lane-before.json')['state']; state = before['state']; trial = state['trials'][TRIAL]
    assert trial['status'] == 'completed' and trial['outcome']['finding'] == report['result']
    for k, v in old['trials'].items(): assert state['trials'][k] == v
    for k, v in old['directions'].items(): assert state['directions'][k] == v
    assert len(state['trials']) == len(old['trials'])+1 and state['versions'][:-1] == old['versions']
    assert state['rounds'] == old['rounds'] and state['confirmations'] == old['confirmations']
    assert state['exposures'] == old['exposures']+[{**trial['window'], 'reason': 'planned diagnostic', 'trial_id': TRIAL}]
    expected = deepcopy(l.mandate(old)); expected['budget']['trials'] += 1; expected['budget']['attempts'] += 1
    expected['budget']['data_calls'] += 4; expected['budget']['storage_bytes'] += 256*1024**2
    expected['plan_allocation']['engineering'] += 1; expected['requirements_ref'] = read_json(PREP/'mandate.json')['requirements_ref']
    assert l.mandate(state) == expected
    delta = {k: state['used'][k]-old['used'][k] for k in old['used']}
    assert {k: v for k, v in delta.items() if k != 'seconds'} == {
        'trials': 1, 'attempts': 1, **{k: v for k, v in report['usage'].items() if k != 'seconds'}}
    assert abs(delta['seconds']-report['usage']['seconds']) < 1e-9
    assert 0 < delta['seconds'] <= SECONDS and delta['data_calls'] == 4 and delta['storage_bytes'] <= CAP
    assert delta['storage_bytes'] == sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())
    assert report['result']['candidate_designed'] is False and report['result']['new_accounts'] == 0 and report['result']['candidate_full_return'] is None
    proof = {'NAS_references_verified': len(references), 'unique_NAS_objects': len(objects), 'copied_members': 635,
        'market_members_copied': 565, 'base_target_cells_equal': 53768, 'old_monthly_common_cells_equal': 372,
        'old_all_columns_and_lineage_unchanged': True, 'monthly_common_values': 378, 'actual_daily_value_checks': 7332,
        'changed_tail_dates': changed, 'publication_boundary_checks': 2, 'history_queries': 15, 'exact_document_references': 3,
        'old_original_documents_registered': 0, 'continuous_trials_recalled': 43, 'old_trials_preserved': len(old['trials']),
        'budget_delta': delta, 'budget_remaining': h['budget_remaining'], 'next_round': 213, 'new_accounts': 0,
        'candidate_designed': False, 'candidate_full_return': None, 'history_application': application,
        'read_only_inspection_misses': ['headers.json does not exist; actual archived headers.txt used (4bdcd5).',
            'providers/aer_actual.py does not exist; actual import quant_research.lanes.aer_actual used (f37774).'],
        'inspection_changes_to_budget_source_or_results': 0, 'no_temporary_test_directory_created': True,
        'cumulative_float_inspection_failure_preserved': (AUDIT/'budget-inspection-failure.json').exists(),
        'seconds_subtraction_error': delta['seconds']-report['usage']['seconds'], 'next_action': NEXT}
    write_json(AUDIT/'readback.json', proof); write_json(AUDIT/'daily-readback.json', {'rows': checks})
    write_json(AUDIT/'NAS-objects.json', {'references': references, 'objects': objects}); write_json(AUDIT/'lane-before-audit.json', before)
    assert l.status() == before
    print(json.dumps({k: v for k, v in proof.items() if k not in ['history_application', 'next_action']}, ensure_ascii=False), flush=True)


def publish():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(AUDIT/'lane-before-audit.json'); assert l.status() == before
    proof = read_json(AUDIT/'readback.json'); source_report = read_json(ROOT/'reports/aer-credit-tail-source.json')
    for name in PROJECT:
        data = (ROOT/name).read_bytes(); content = data.decode('utf-8-sig'); assert '\ufffd' not in content and '\x00' not in content
        if name.endswith('.py'): ast.parse(content)
        p = AUDIT/'project'/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    bundle = s.freeze_tree(AUDIT)
    for name, item in read_json(s.resolve(bundle['sha256']))['files'].items():
        assert file_hash(AUDIT/Path(name)) == item['sha256'] and s.resolve(item['sha256']).stat().st_size == item['byte_size']
    central_body = {'category': 'administrative_history_review', 'history_application_before_source150': proof['history_application'],
        'history_ref': source_report['history_ref'], 'source150_ref': source_report['evidence_ref'], 'review_ref': bundle,
        'actual_input_update': source_report['result'], 'next_action': NEXT}
    revision = s.seed('history_review', KEY, central_body); assert s.get('history_review', KEY) == (central_body, revision)
    explanation = 'ActualJune2026loan original resolves twoBase taildates with sixcommon fields; allold values/lineage andfull565market actualinputs verified. Source-only progress, no A213design or candidate return. History57 exact oldmechanisms andfailures remain binding.'
    reflection = deepcopy(before['state']['trials'][TRIAL]['reflection'])
    reflection.update(trial_id=TRIAL, pending=False, observed=explanation, explanation=explanation, next_action=NEXT,
        learning_refs=[bundle, source_report['history_ref']], independent_readback=ref(AUDIT/'readback.json'))
    l.reflect(reflection)
    reflected = l.status(); a = deepcopy(before['state']); b = deepcopy(reflected['state'])
    assert b['trials'][TRIAL]['reflections'][:-1] == a['trials'][TRIAL].get('reflections', [])
    assert b['trials'][TRIAL]['reflections'][-1] == reflection and b['next_action'] == NEXT and b['next_reason'] == explanation
    for x in (a, b):
        x['trials'][TRIAL].pop('reflection', None); x['trials'][TRIAL].pop('reflections', None); x.pop('next_action', None); x.pop('next_reason', None)
    assert a == b
    l.decide({'mode': 'broad_search', 'reason': explanation, 'next_action': NEXT,
        'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision}, 'evidence_refs': [bundle, source_report['history_ref']]})
    after = l.status(); a = deepcopy(reflected['state']); b = deepcopy(after['state'])
    for x in (a, b):
        for k in ('mode', 'next_reason', 'next_action', 'resume_condition', 'notifications'): x.pop(k, None)
    assert a == b
    report = {'source_ref': source_report['evidence_ref'], 'review_ref': bundle, 'history_ref': source_report['history_ref'],
        'history_review_key': KEY, 'history_review_revision': revision, 'central_body': central_body,
        'ledger_sha256': after['sha256'], 'readback': proof, 'handoff': l.handoff(compact=True)}
    p = ROOT/REPORT; write_json(p, report); obj = s.stage_object(p); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'review_ref': bundle, 'ledger_sha256': after['sha256']}), flush=True)


def post():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); report = read_json(ROOT/REPORT)
    assert l.status()['sha256'] == report['ledger_sha256'] and not git('status', '--porcelain') and git('rev-parse', 'HEAD^') == PARENT
    assert set(git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines()) == set(PROJECT+[REPORT])
    assert s.get('history_review', KEY) == (report['central_body'], report['history_review_revision'])
    manifest = read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name) == manifest['project/'+name]['sha256']
    assert not POST.exists(); POST.mkdir()
    obj = s.stage_object(ROOT/REPORT); obj['sources'] = ['quant-research:'+REPORT]; s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    write_json(POST/'validation.json', {'git_head': git('rev-parse', 'HEAD'), 'parent': PARENT,
        'ledger_sha256': report['ledger_sha256'], 'git_clean': True, 'project_hashes_match': True, 'report_ref': obj})
    bundle = s.freeze_tree(POST)
    print(json.dumps({'post_ref': bundle, 'git_head': git('rev-parse', 'HEAD'), 'ledger_sha256': report['ledger_sha256']}), flush=True)


if __name__ == '__main__': {'audit': audit, 'publish': publish, 'post': post}[sys.argv[1]]()
