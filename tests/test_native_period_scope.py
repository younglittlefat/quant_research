"""Current authorized native subset preserves the original frozen history."""
from copy import deepcopy
from pathlib import Path

import pytest

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import period_coverage, session, delivery
from quant_research.core.experiment import EvidenceError, canonical_hash
from test_period_coverage import fixture_plan, fake_comparison


COUNTS = {'adaptive_etf_rotation':209, 'bank_fire_cashflow':197, 'trend_following':43,
          'equity_market_neutral':15, 'financial_sector_tactical_allocation':16}
ABANDONED = '24018f83c19955ff5f0116df4c655d384b08c827ae1e343cdb8dd4e80715773e'


@pytest.fixture
def scoped(tmp_path, monkeypatch):
    monkeypatch.setenv('QR_STORAGE_BACKEND', 'offline')
    original, _, _ = fixture_plan(tmp_path, '2026-09-30T16:01:00+08:00')
    lane = 'financial_sector_tactical_allocation'
    members = [{'lane':l, 'candidate_id':canonical_hash({'lane':l, 'original':i}),
                'kind':'frozen_central_identity'} for l,n in COUNTS.items() for i in range(n)]
    members[-1].update(candidate_id=ABANDONED, kind='source_rejected_native_definition')
    ids = [m['candidate_id'] for m in members if m['lane'] == lane]
    foreign = canonical_hash({'imported':True})
    inventory = {'schema':'historical_strategy_inventory_v1', 'lane':lane,
                 'strategies':[{'candidate_id':i} for i in [*ids, foreign]]}
    write_json(tmp_path/'inventory.json', inventory)
    original.update(lane=lane, strategy_ids=[*ids, foreign], historical_inventory_ref=session.reference(tmp_path/'inventory.json'))
    write_json(tmp_path/'plan.json', original)
    plan_ref = session.reference(tmp_path/'plan.json')
    plan, _ = period_coverage.load_plan(plan_ref, tmp_path, lane=lane, started_at='2026-09-30T00:00:00Z')
    manifest = {'schema':'read_only_native_scope_mapping_v1', 'definition_count':480, 'period_cells':3840,
                'checks_mismatched':0, 'entry_snapshot_scope':'Original frozen fixture entry', 'members':members}
    write_json(tmp_path/'members.json', manifest)
    manifest_ref = session.reference(tmp_path/'members.json')
    write_json(tmp_path/'human-authorization.md', 'Fixture: complete original native membership, no endpoint change.')
    authorization = {'schema':'native_period_scope_authorization_v1', 'native_manifest_ref':manifest_ref,
                     'definition_count':480, 'lane_counts':COUNTS, 'reason':'Authorized whole original native subset',
                     'evidence_refs':[session.reference(tmp_path/'human-authorization.md')]}
    write_json(tmp_path/'authorization.json', authorization)
    body = {'lane':lane, 'run_id':'same-original-run', 'started_at':'2026-09-30T00:00:00Z',
            'period_plan_ref':plan_ref, 'period_coverage_policy':period_coverage.POLICY,
            'scope':'historical_supplement', 'status':'active', 'comparisons':[], 'campaigns':[], 'deliveries':[],
            'completion_contract':delivery.SUPPLEMENT_COMPLETION_CONTRACT}
    scope = {'schema':'native_period_scope_v1', **{k:body[k] for k in ('lane','run_id','started_at','period_plan_ref')},
             'authorization_ref':session.reference(tmp_path/'authorization.json'), 'native_manifest_ref':manifest_ref,
             'reason':'User current phase; existing results, exposure and full original plan retained'}
    write_json(tmp_path/'scope.json', scope)
    body['period_scope_ref'] = session.reference(tmp_path/'scope.json')
    return body, plan, ids, foreign, tmp_path


def all_native_rows(scoped):
    body, plan, ids, _, _ = scoped
    specs, rows = [], []
    for cid in ids:
        for cohort, days in period_coverage.cohorts(plan).items():
            spec, row = fake_comparison(days, cid+':'+cohort)
            spec['candidate_id'] = row['candidate_id'] = cid
            specs.append(spec); rows.append(row)
    return specs, rows


def test_complete_native_subset_keeps_original_denominator_and_abandoned_eight(scoped):
    body, plan, ids, _, root = scoped
    specs, rows = all_native_rows(scoped)
    result, refs = period_coverage.progress(body, specs, rows, root)
    assert result['ready'] and result['planned'] == result['completed'] == 128
    assert result['full_plan_coverage']['planned'] == 136
    assert not result['full_plan_coverage']['ready']
    assert sum(s['candidate_id'] == ABANDONED for s in specs) == 8
    assert body['period_scope_ref'] in refs
    legacy = {k:v for k,v in body.items() if k != 'period_scope_ref'}
    assert period_coverage.progress(legacy,specs,rows,root)[0] == result['full_plan_coverage']
    rows[-1]['economic_review'] = False
    assert not period_coverage.progress(body,specs,rows,root)[0]['ready']


@pytest.mark.parametrize('field,value', [('lane','trend_following'), ('run_id','another-run'),
    ('started_at','2026-10-01T00:00:00Z'), ('period_plan_ref',{'path':'different','sha256':'0'*64}),
    ('strategy_ids',[]), ('cohorts',['continuous']), ('initial_cash',1), ('cutoff','2026-08-31')])
def test_scope_cannot_override_task_plan_funding_or_select_members(scoped, field, value):
    body, plan, _, _, root = scoped
    scope = read_json(root/'scope.json'); scope[field] = value
    write_json(root/'bad-scope.json',scope)
    proposed = {**body, 'period_scope_ref':session.reference(root/'bad-scope.json')}
    with pytest.raises(EvidenceError):period_coverage.load_scope(proposed,plan,root)


@pytest.mark.parametrize('change', ['drop','duplicate','foreign','omit-abandoned','new-manifest-ref'])
def test_manifest_cannot_be_reduced_or_substituted_under_original_authorization(scoped,change):
    body, plan, _, _, root = scoped
    manifest=read_json(root/'members.json')
    if change in ('drop','omit-abandoned'):manifest['members'].pop()
    if change == 'duplicate':manifest['members'][-1]=manifest['members'][0]
    if change == 'foreign':manifest['members'][-1]['kind']='imported_native_definition'
    write_json(root/'different-members.json',manifest)
    scope=read_json(root/'scope.json');scope['native_manifest_ref']=session.reference(root/'different-members.json')
    write_json(root/'different-scope.json',scope)
    with pytest.raises(EvidenceError,match='exact manifest authorization'):
        period_coverage.load_scope({**body,'period_scope_ref':session.reference(root/'different-scope.json')},plan,root)


def test_native_original_accounts_still_need_cash_calendar_and_roles(scoped):
    body, _, _, _, root = scoped
    specs, rows=all_native_rows(scoped)
    rows[-1]['period_accounts']['candidate']['opening_cash_start']=False
    result,_=period_coverage.progress(body,specs,rows,root)
    assert not result['ready'] and result['errors']
    rows[-1]['period_accounts']['candidate']['opening_cash_start']=True
    specs[-1]['accounts']['candidate']['identity']['initial_cash']=50000
    assert not period_coverage.progress(body,specs,rows,root)[0]['ready']


def test_scope_admits_full_cid_not_name_and_rejects_foreign_attempt(scoped):
    body, plan, ids, foreign, root=scoped
    period_coverage.scope_admission([ids[0],ABANDONED],body,root,loaded_plan=plan)
    with pytest.raises(EvidenceError,match='outside the current native'):
        period_coverage.scope_admission([foreign],body,root,loaded_plan=plan)


def test_registration_after_results_is_separate_frozen_CAS_and_archival(scoped,monkeypatch):
    body, _, _, _, root=scoped
    scope_ref=body.pop('period_scope_ref');body['deliveries']=[{'result_ref':{'sha256':'old'}}]
    old=deepcopy(body);saves=[];archived=[]
    state={'trials':{},'lease':None,'pending':None}
    class Store:
        def archive_evidence(self,refs,workspace):archived.extend(refs)
        def resolve_many(self,sha):assert scope_ref['sha256'] in list(sha)
    class Ledger:
        workspace=root;store=Store()
        def status(self):return {'state':state}
    monkeypatch.setattr(session,'load_session',lambda *a,**k:(deepcopy(body),root/'session.json','current-CAS-revision'))
    monkeypatch.setattr(session,'_save',lambda ledger,b,path,expected:saves.append((b,expected)))
    result=session.record_period_scope(Ledger(),scope_ref=scope_ref)
    assert result['strategy_count']==16 and saves[0][1]=='current-CAS-revision' and scope_ref in archived
    assert {k:v for k,v in saves[0][0].items() if k != 'period_scope_ref'}==old
    body.update(saves[0][0]);session.record_period_scope(Ledger(),scope_ref=scope_ref)
    assert len(saves)==1
    with pytest.raises(EvidenceError,match='scope is frozen'):
        session.record_period_scope(Ledger(),scope_ref={'path':'other','sha256':'0'*64})
    with pytest.raises(EvidenceError,match='period plan is frozen'):
        session.record_period_plan(Ledger(),plan_ref={'path':'other','sha256':'0'*64})
    body.pop('period_scope_ref');state['lease']={'trial_id':'owned'}
    with pytest.raises(EvidenceError,match='resolve lane execution'):
        session.record_period_scope(Ledger(),scope_ref=scope_ref)
    state['lease']=None
    monkeypatch.setattr(Store,'archive_evidence',lambda *a:(_ for _ in ()).throw(OSError('archive unavailable')))
    with pytest.raises(OSError,match='archive unavailable'):session.record_period_scope(Ledger(),scope_ref=scope_ref)
    assert len(saves)==1 and 'period_scope_ref' not in body


def test_registration_rejects_body_pending_even_without_state_pending(scoped,monkeypatch):
    body, _, _, _, root=scoped
    body['pending']={'item':'body-owned-inflight-publication'}
    class Ledger:
        workspace=root
        def status(self):return {'state':{'trials':{},'lease':None,'pending':None}}
    monkeypatch.setattr(session,'load_session',lambda *a,**k:(deepcopy(body),root/'session.json','current-CAS-revision'))
    monkeypatch.setattr(session,'_save',lambda *a,**k:pytest.fail('body pending must fail before CAS'))
    with pytest.raises(EvidenceError,match='resolve lane execution'):
        session.record_period_scope(Ledger(),scope_ref=body['period_scope_ref'])


def test_all_comparisons_audited_old_errors_visible_but_current_gate_scoped(scoped,monkeypatch):
    body, plan, _, foreign, root=scoped
    specs, rows=all_native_rows(scoped)
    old_spec,old_row=fake_comparison(plan['sessions'],'deferred-old')
    old_spec['candidate_id']=old_row['candidate_id']=foreign
    specs.append(old_spec);rows.append(old_row)
    observed_by_id={};inspected=[]
    for spec,row in zip(specs,rows):
        spec.update(kind='campaign',name=spec['candidate_id'],formula_key=spec['candidate_id'],
                    provider_id=spec['candidate_id'],plan_ref={'id':spec['comparison_id']},workload_ref={},account_root=str(root))
        observed_by_id[spec['comparison_id']]={'backtested':True,'missing_roles':[], 'errors':[],
            'cohorts':row['cohorts'],'comparisons':{},'period_analysis':{
                role:{'opening_cash_start':True,'periods':{'continuous':{'calendar_sha256':p['calendar_sha256']}}}
                for role,p in row['period_accounts'].items()}}
    body['comparisons']=specs
    body['deliveries']=[{'comparison_id':s['comparison_id'],'economic_review_ref':{'id':s['comparison_id']}}
                        for s in specs if s is not old_spec]
    from quant_research.continuity import campaign_delivery, reference_delivery
    monkeypatch.setattr(campaign_delivery,'comparison_spec',lambda state,ref,*a:next(s for s in specs if s['comparison_id']==ref['id']))
    def inspect(spec,*a,**k):
        inspected.append(spec['comparison_id'])
        value=deepcopy(observed_by_id[spec['comparison_id']])
        if spec is old_spec:value['errors']=[{'reason':'old unresolved account issue'}]
        return value,spec is not old_spec,[]
    monkeypatch.setattr(delivery,'inspect_comparison',inspect)
    monkeypatch.setattr(delivery,'verify_review',lambda *a:[])
    monkeypatch.setattr(reference_delivery,'progress',lambda *a,**k:({'ready':True},[]))
    result=delivery.progress(body,{'trials':{}},root)
    assert len(inspected)==129 and result['ready'] and result['M']==result['R']==16
    assert not result['full_task_history']['research_ready']
    assert result['candidates'][-1]['errors'][0]['reason']=='old unresolved account issue'
    assert result['full_task_history']['candidate_errors']
    def failing_old(spec,*a,**k):
        if spec is old_spec:raise EvidenceError('evidence','old frozen archive mismatch')
        return inspect(spec,*a,**k)
    monkeypatch.setattr(delivery,'inspect_comparison',failing_old)
    result=delivery.progress(body,{'trials':{}},root)
    assert result['ready'] and not result['full_task_history']['research_ready']
    assert result['candidates'][-1]['errors'][0]['status']=='deferred_scope_history_inspection_failed'
    legacy={k:v for k,v in body.items() if k != 'period_scope_ref'}
    with pytest.raises(EvidenceError,match='old frozen archive mismatch'):
        delivery.progress(legacy,{'trials':{}},root)
    monkeypatch.setattr(reference_delivery,'progress',lambda *a,**k:({'ready':False},[]))
    assert not delivery.progress(body,{'trials':{}},root)['ready']

