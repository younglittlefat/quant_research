"""Only Parent's twenty original Trend history cells may resolve obligations."""
from copy import deepcopy
from pathlib import Path

import pytest

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import period_coverage, session, delivery
from quant_research.core.experiment import canonical_hash
from test_period_coverage import fixture_plan, fake_comparison
from test_native_period_scope import COUNTS


# Frozen case identities, independent of the reader's allowlist/implementation.
CASE_IDS = [
    ('038ebc8254a484c8b59235f085a47bb2aefdc9d94bee604a37d92b042e8c2c5f', 60),
    ('3a22d1f1381a55e6ce7865906e136319642335f5f7edd0b8f4a203cb644a24cd', 60),
    ('60e92437aa3cd8c776c681ee8f45fbe800fc4f05ba74c6edc907dde9cf0cbfaa', 60),
    ('62a7bfcce15325b260f39b3f59434169194fa313f01e3ab36d8b6a21b9c9f45a', 60),
    ('e49f867e5bbaaeefbe7b044ef4848707bd8d418dff514de617318a1bb2e6f3c0', 60),
    ('17e108c4b8e723878a05ed3e2d8c90e6940e12b70a6c5b09d49443ed13ca5fb3', 61),
    ('2f12cb3a7b58f8e7ba9c09ff33e5d2fb68483b431e94591612108f79ca19ecb4', 61),
    ('960413824316903ee2c9d5c127937c3f9a1f16a71e4b4a2ba6b02a0077d2ba43', 61),
    ('a94b78643980771955116810a59ce19b24c4eff9f8cf02a03f1f3150891d1c72', 61),
    ('b4841bde2bdf39ab7116c934f138f14180b167d33e10b7352df1b6a8992281db', 61),
]
PREFIX = 'native-period-data-exception:'
RECENT54 = '24018fa58e898d6446064e586831ff8a5d356dcb2f492ea700ae04e6f2ee59cf'


@pytest.fixture
def approved(tmp_path, monkeypatch):
    monkeypatch.setenv('QR_STORAGE_BACKEND', 'offline')
    plan, _, _ = fixture_plan(tmp_path, '2026-09-30T16:01:00+08:00')
    # Match the original holiday/first formation rather than the helper's
    # weekday-only Jan 1 calendar, without changing any tested account endpoint.
    calendar = read_json(tmp_path/'calendar.json')
    calendar['rows'][0]['is_open'] = False
    raw = read_json(tmp_path/'calendar-raw.json'); raw['data']['items'][0][2] = 0
    write_json(tmp_path/'calendar-raw.json', raw)
    calendar['source_ref'] = session.reference(tmp_path/'calendar-raw.json')
    write_json(tmp_path/'calendar.json', calendar)
    plan['calendar_ref'] = session.reference(tmp_path/'calendar.json')
    lane = 'trend_following'
    ids = [cid for cid, _ in CASE_IDS]+[RECENT54]+[canonical_hash({'other-native':i}) for i in range(32)]
    foreign = canonical_hash({'imported-definition':True})
    write_json(tmp_path/'inventory.json', {'schema':'historical_strategy_inventory_v1', 'lane':lane,
               'strategies':[{'candidate_id':cid} for cid in [*ids, foreign]]})
    plan.update(strategy_ids=[*ids, foreign], historical_inventory_ref=session.reference(tmp_path/'inventory.json'))
    write_json(tmp_path/'plan.json', plan)
    body = {'lane':lane, 'run_id':'same-original-run', 'started_at':'2026-09-30T00:00:00Z',
            'period_coverage_policy':period_coverage.POLICY, 'period_plan_ref':session.reference(tmp_path/'plan.json'),
            'scope':'historical_supplement', 'status':'active', 'deliveries':[], 'comparisons':[], 'campaigns':[],
            'completion_contract':delivery.SUPPLEMENT_COMPLETION_CONTRACT}
    loaded, _ = period_coverage.load_plan(body['period_plan_ref'], tmp_path, lane=lane, started_at=body['started_at'])
    members = [{'lane':name, 'candidate_id':cid, 'kind':'frozen_central_identity'}
               for name, count in COUNTS.items()
               for cid in (ids if name == lane else [canonical_hash({'lane':name,'original':i}) for i in range(count)])]
    write_json(tmp_path/'native480.json', {'schema':'read_only_native_scope_mapping_v1', 'definition_count':480,
               'period_cells':3840, 'checks_mismatched':0, 'entry_snapshot_scope':'Frozen fixture originals', 'members':members})
    manifest_ref = session.reference(tmp_path/'native480.json')
    write_json(tmp_path/'human.md', 'Fixture human scope authorization, no financial research.')
    write_json(tmp_path/'scope-authorization.json', {'schema':'native_period_scope_authorization_v1',
               'native_manifest_ref':manifest_ref, 'definition_count':480, 'lane_counts':COUNTS,
               'reason':'Whole exact native manifest fixture', 'evidence_refs':[session.reference(tmp_path/'human.md')]})
    scope = {'schema':'native_period_scope_v1', **{k:body[k] for k in ('lane','run_id','started_at','period_plan_ref')},
             'authorization_ref':session.reference(tmp_path/'scope-authorization.json'),
             'native_manifest_ref':manifest_ref, 'reason':'Frozen native phase fixture'}
    write_json(tmp_path/'scope.json', scope); body['period_scope_ref'] = session.reference(tmp_path/'scope.json')
    parent_md = tmp_path/'parent-decision.md'; write_json(parent_md, {'fixture':'Parent manual approval, no returns'})
    evidence = [session.reference(parent_md)]
    for symbol in ('159980.SZ','159981.SZ','159985.SZ'):
        for name in ('official/'+symbol+'.html', 'capture/fund_daily-'+symbol+'-0.json', 'capture/fund_adj-'+symbol+'-0.json'):
            path = tmp_path/name; write_json(path, {'engineering_fixture':True, 'code':0, 'symbol':symbol})
            evidence.append(session.reference(path))
    cells, manifests = [], {}
    for cohort in ('continuous','cash_start_2020'):
        days = period_coverage.cohorts(loaded)[cohort]
        providers = {}
        for cid, group in CASE_IDS:
            warning = tmp_path/(cohort+'-v2')/cid/'warnings.json'; write_json(warning, [])
            error = ('correlation window unavailable' if group == 60 else 'full return history unavailable')
            original = {'status':'source_or_definition_gap', 'error_type':'EvidenceError',
                        'error':'continuity: '+error+'; {}', 'traceback':'Original fixture trace: '+error,
                        'seconds':.1, 'warning_ref':session.reference(warning),
                        'uses':[{'candidate_id':cid,'role':'candidate'}]}
            key = canonical_hash({'frozen-provider':cid, 'cohort':cohort}); providers[key] = original
            cells.append({'candidate_id':cid, 'cohort':cohort, 'window':{'start':days[0],'end':days[-1]},
                          'name':'TREND'+str(group)+'-fixture', 'first_formation':'2020-01-02',
                          'required_finite_returns':63, 'missing_fields':'Original seven ETF finite return history',
                          'observed_short_histories':[
                              {'symbol':'159980.SZ','listed_date':'2019-12-24','finite_returns':6},
                              {'symbol':'159981.SZ','listed_date':'2020-01-17','finite_returns':0},
                              {'symbol':'159985.SZ','listed_date':'2019-12-05','finite_returns':19}],
                          'frozen_provider_key':key, 'actual_prepare_attempt':{**original,'tag':cohort+'-v2'},
                          'reason':'Actual prelisting history does not exist, no altered definition'})
        file = tmp_path/(cohort+'-v2')/'manifest.json'; write_json(file, {'providers':providers})
        evidence.append(session.reference(file)); manifests[cohort] = file
    decision = {'schema':'native_period_data_exception_v1', 'status':'passed_exact_unrecoverable_original_input_history',
                'parent':'/root', 'actual_parent_review':True,
                **{k:body[k] for k in ('lane','run_id','started_at','period_plan_ref','period_scope_ref')},
                'authorization_ref':scope['authorization_ref'], 'native_manifest_ref':manifest_ref,
                'decision_ref':session.reference(parent_md), 'reason':'Parent fixture approval of the exact twenty cells',
                'cells':cells, 'evidence_refs':evidence, 'Source_changes':0, 'financial_calls':0,
                'completed_added':0, 'economic_reviews_added':0, 'scientific_promotion':False,
                'central_registration':'Fixture only', 'whole_native_stage_complete':False}
    write_json(tmp_path/'parent-decision.json', decision)
    body['deliveries'] = [{'item_id':PREFIX+c['candidate_id']+':'+c['cohort'], 'classification':'inherited',
                           'status':'blocked', 'result_ref':session.reference(tmp_path/'parent-decision.json')} for c in cells]
    specs, rows = [], []
    blocked = {(c['candidate_id'],c['cohort']) for c in cells}
    for cid in ids:
        for cohort, days in period_coverage.cohorts(loaded).items():
            if (cid,cohort) in blocked: continue
            spec, row = fake_comparison(days, cid+':'+cohort)
            spec['candidate_id'] = row['candidate_id'] = cid
            specs.append(spec); rows.append(row)
    return body, loaded, specs, rows, decision, tmp_path, manifests


def evaluate(case):
    body, _, specs, rows, _, root, _ = case
    return period_coverage.progress(body, specs, rows, root)


def replace_decision(case, change):
    body, _, _, _, document, root, _ = case
    changed = deepcopy(document); change(changed)
    path = root/'changed-parent-decision.json'; write_json(path, changed)
    for row in body['deliveries']: row['result_ref'] = session.reference(path)


def test_exact_approved_twenty_resolve_obligation_without_counting_success(approved):
    body, _, _, _, _, _, _ = approved
    old = deepcopy(body)
    result, refs = evaluate(approved)
    assert result['ready'] and result['planned'] == 344 and result['completed'] == 324
    assert len(result['missing_cohorts']) == len(result['accepted_data_exceptions']) == 20
    assert result['unresolved_missing_cohorts'] == []
    assert not result['full_plan_coverage']['ready']
    assert result['full_plan_coverage']['planned'] == 352 and result['full_plan_coverage']['completed'] == 324
    assert len(result['full_plan_coverage']['missing_cohorts']) == 28
    assert body == old and body['deliveries'][0]['result_ref'] in refs


def test_recent54_eight_and_ordinary_failed_delivery_are_still_unresolved(approved):
    body, _, specs, rows, _, root, _ = approved
    specs[:] = [s for s in specs if s['candidate_id'] != RECENT54]
    rows[:] = [r for r in rows if r['candidate_id'] != RECENT54]
    write_json(root/'ordinary-failure.json', {'error':'not yet handled'})
    body['deliveries'].append({'item_id':'ordinary-unprocessed-failure', 'classification':'inherited',
                              'status':'blocked','result_ref':session.reference(root/'ordinary-failure.json')})
    result, _ = evaluate(approved)
    assert not result['ready'] and result['completed'] == 316
    assert len(result['missing_cohorts']) == 28 and len(result['accepted_data_exceptions']) == 20
    assert len(result['unresolved_missing_cohorts']) == 8
    assert {r['candidate_id'] for r in result['unresolved_missing_cohorts']} == {RECENT54}


@pytest.mark.parametrize('field,value', [('parent','another-agent'), ('actual_parent_review',False),
    ('status','source_or_definition_gap'), ('lane','adaptive_etf_rotation'), ('run_id','another-run'),
    ('started_at','2026-09-30T00:00:01Z'), ('period_plan_ref',{'path':'wrong','sha256':'0'*64}),
    ('period_scope_ref',{'path':'wrong','sha256':'0'*64}), ('authorization_ref',{'path':'wrong','sha256':'0'*64}),
    ('native_manifest_ref',{'path':'wrong','sha256':'0'*64}), ('completed_added',20), ('scientific_promotion',True)])
def test_no_approval_or_wrong_exact_task_authorization_rejects(approved, field, value):
    replace_decision(approved, lambda d:d.update({field:value}))
    result, _ = evaluate(approved)
    assert not result['ready'] and result['errors'] and not result['accepted_data_exceptions']
    assert result['completed'] == 324 and len(result['missing_cohorts']) == 20


@pytest.mark.parametrize('change', ['cid','cohort','window','formation','63','short-history','failure','provider','partial','duplicate'])
def test_changed_cell_or_original_attempt_cannot_be_excepted(approved, change):
    def mutate(d):
        cell = d['cells'][0]
        if change == 'cid':cell['candidate_id'] = RECENT54
        if change == 'cohort':cell['cohort'] = 'cash_start_2021'
        if change == 'window':cell['window']['start'] = '2020-01-03'
        if change == 'formation':cell['first_formation'] = '2020-04-24'
        if change == '63':cell['required_finite_returns'] = 62
        if change == 'short-history':cell['observed_short_histories'][0]['finite_returns'] = 63
        if change == 'failure':cell['actual_prepare_attempt']['error'] = 'not yet processed'
        if change == 'provider':cell['frozen_provider_key'] = 'another-provider'
        if change == 'partial':d['cells'].pop()
        if change == 'duplicate':d['cells'][-1] = deepcopy(cell)
    replace_decision(approved, mutate)
    result, _ = evaluate(approved)
    assert not result['ready'] and result['errors'] and not result['accepted_data_exceptions']
    assert result['completed'] == 324 and len(result['missing_cohorts']) == 20


@pytest.mark.parametrize('fault', ['evidence-SHA','decision-SHA','missing-official','partial-delivery','completed-delivery','review-binding'])
def test_bad_evidence_or_nonblocked_delivery_does_not_resolve_any_cells(approved, fault):
    body, _, _, _, _, _, _ = approved
    if fault == 'evidence-SHA':
        replace_decision(approved, lambda d:d['evidence_refs'][1].update(sha256='0'*64))
    elif fault == 'missing-official':
        replace_decision(approved, lambda d:d['evidence_refs'].pop(1))
    elif fault == 'decision-SHA':
        for row in body['deliveries']:row['result_ref']['sha256'] = '0'*64
    elif fault == 'partial-delivery':body['deliveries'].pop()
    elif fault == 'completed-delivery':body['deliveries'][0]['status'] = 'completed'
    else:body['deliveries'][0]['economic_review_ref'] = {'path':'fake-review','sha256':'0'*64}
    result, _ = evaluate(approved)
    assert not result['ready'] and result['errors'] and not result['accepted_data_exceptions']
    assert result['completed'] == 324 and len(result['missing_cohorts']) == 20


@pytest.mark.parametrize('reviewed', [True,False])
def test_approved_exception_cannot_overlap_an_actual_success(approved, reviewed):
    _, plan, specs, rows, _, _, _ = approved
    cid = CASE_IDS[0][0]
    spec, row = fake_comparison(period_coverage.cohorts(plan)['continuous'], 'actual-overlap')
    spec['candidate_id'] = row['candidate_id'] = cid; row['economic_review'] = reviewed
    specs.append(spec); rows.append(row)
    result, _ = evaluate(approved)
    assert not result['ready'] and result['errors'] and not result['accepted_data_exceptions']
    assert result['completed'] == (325 if reviewed else 324)


def test_real_account_error_keeps_current_gate_false_despite_valid_twenty(approved):
    _, _, _, rows, _, _, _ = approved
    rows[0]['period_accounts']['candidate']['opening_cash_start'] = False
    result, _ = evaluate(approved)
    assert not result['ready'] and result['errors']
    assert len(result['accepted_data_exceptions']) == 20
    assert len(result['unresolved_missing_cohorts']) == 1


def test_no_scope_retains_original_full_history_byte_semantics(approved):
    body, _, specs, rows, _, root, _ = approved
    full = evaluate(approved)[0]['full_plan_coverage']
    legacy = {k:v for k,v in body.items() if k != 'period_scope_ref'}
    assert period_coverage.progress(legacy,specs,rows,root)[0] == full
    body['deliveries'] = []
    result, _ = evaluate(approved)
    assert not result['ready'] and not result['accepted_data_exceptions']
    assert len(result['unresolved_missing_cohorts']) == 20


def test_existing_delivery_candidate_and_review_counts_do_not_increase(approved, monkeypatch):
    body, _, specs, rows, _, root, _ = approved
    observed = {}; by_id = {}
    for spec, row in zip(specs, rows):
        spec.update(kind='campaign', name=spec['candidate_id'], formula_key=spec['candidate_id'],
                    provider_id=spec['candidate_id'], plan_ref={'id':spec['comparison_id']},
                    workload_ref={}, account_root=str(root))
        by_id[spec['comparison_id']] = spec
        observed[spec['comparison_id']] = {'backtested':True, 'missing_roles':[], 'errors':[],
            'cohorts':row['cohorts'], 'comparisons':{}, 'period_analysis':{
                role:{'opening_cash_start':True, 'periods':{'continuous':{'calendar_sha256':p['calendar_sha256']}}}
                for role,p in row['period_accounts'].items()}}
    approvals = body['deliveries']
    # Isolate the existing account/review seam with the same fake comparison
    # helper used by scope tests. The new exception reader itself is never stubbed.
    body['comparisons'] = specs
    body['deliveries'] = [{'comparison_id':s['comparison_id'], 'economic_review_ref':{'id':s['comparison_id']}}
                          for s in specs]
    from quant_research.continuity import campaign_delivery, reference_delivery
    monkeypatch.setattr(campaign_delivery, 'comparison_spec', lambda state,ref,*args:by_id[ref['id']])
    monkeypatch.setattr(delivery, 'inspect_comparison', lambda spec,*args,**kwargs:(
        deepcopy(observed[spec['comparison_id']]), True, []))
    monkeypatch.setattr(delivery, 'verify_review', lambda *args:[])
    monkeypatch.setattr(reference_delivery, 'progress', lambda *args,**kwargs:({'ready':True}, []))
    before = delivery.progress(body, {'trials':{}}, root)
    body['deliveries'].extend(approvals)
    after = delivery.progress(body, {'trials':{}}, root)
    assert after['ready'] and not before['ready']
    for field in ('N','M','R','economic_review_rate','research_ready','candidates','full_task_history'):
        assert after[field] == before[field]
    assert after['N'] == after['M'] == after['R'] == 43
    assert after['period_coverage']['completed'] == before['period_coverage']['completed'] == 324
