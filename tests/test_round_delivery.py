from copy import deepcopy
from pathlib import Path

import pandas as pd
import pytest

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity import session
from quant_research.continuity.delivery import COMPLETION_CONTRACT, ANALYSIS_FIELDS
from quant_research.continuity.execution import (request_for, prepare, definitions, variants,
    account_request, compute, complete_evaluation)
from quant_research.core.experiment import canonical_hash, EvidenceError
from quant_research.lanes.adapters import REGISTRY
from test_continuity import setup_case, trial, reflection


def native_round(tmp_path):
    ledger, _, dates = setup_case(tmp_path, periods=30)
    prices = pd.read_csv(tmp_path/'prices.csv', index_col=0)
    for i in range(6):
        prices['ASSET'+str(i)] = prices.ALPHA*(1+pd.Series(range(len(prices)),index=prices.index)*.0001*i)
    prices.to_csv(tmp_path/'prices.csv')
    session.prepare_session(ledger,run_id='round',round_scope='Five distinct synthetic instruments; test delivery only.')
    return ledger, dates


def run_candidate(ledger, dates, index, *, review=True, instrument=None, partial=False):
    key = 'T'+str(index)
    plan = trial(ledger, dates, key=key, instrument=instrument or 'ASSET'+str(index))
    ledger.plan(plan)
    req = request_for(ledger.status()['state'], key, ledger.workspace)
    root = ledger.workspace/'runs'/key
    inventory = {}
    for role,p in definitions(req).items():
        prepared = prepare(p,req,ledger.workspace)
        for variant,(cost,delay) in variants(req['execution']).items():
            identity = account_request(req,p,prepared,cost,delay)
            inventory[role+':'+variant] = {'identity':identity,'account_id':canonical_hash(identity)}
    session.register_comparison(ledger,trial_id=key,account_root=root,accounts=inventory)
    lease = ledger.claim(key,owner='fixture')
    compute(req,root,ledger.workspace)
    complete_evaluation(ledger,lease['token'],root,usage={'seconds':1,'data_calls':0,'storage_bytes':1000},reflection=reflection(key))
    if partial:
        # A damaged/missing stress account must invalidate completeness, despite the saved result.
        p = root/'accounts'/inventory['candidate:delay']['account_id']/'manifest.json'
        p.rename(p.with_suffix('.preserved'))
    result_ref = session.reference(root/'evaluation.json')
    review_ref = add_review(ledger,key,result_ref) if review else None
    session.record_delivery(ledger,item_id=key,classification='new',status='completed',
        result_ref=result_ref,trial_id=key,economic_review_ref=review_ref)
    return result_ref, review_ref


def add_review(ledger,key,result_ref):
    root = ledger.workspace/'reports/round/candidates'/key
    root.mkdir(parents=True,exist_ok=True)
    report = root/'review.md'
    report.write_text('# Synthetic account review\nNative account fixture; no market evidence or deployment claim.',encoding='utf-8')
    return session.economic_review(ledger,trial_id=key,report_ref=session.reference(report),
        analysis={k:'Fixture-only explanation of '+k+'; inspect frozen evaluation and native accounts.' for k in ANALYSIS_FIELDS},
        evidence_refs=[result_ref], output=root/'review.json')


@pytest.mark.parametrize('lane', sorted(REGISTRY))
def test_every_lane_receives_same_minimum_and_cannot_close_with_screen_only(tmp_path,lane):
    ledger,_,_=setup_case(tmp_path)
    snapshot=ledger.status(); snapshot['state']['lane']=lane
    ledger.status=lambda:snapshot
    task=session.prepare_session(ledger,run_id='minimum',round_scope='One failed direction is not a complete round.')
    assert task['lane']==lane and task['completion_contract']==COMPLETION_CONTRACT
    ref=tmp_path/'screen.json';write_json(ref,{'reason':'data unavailable'})
    session.record_delivery(ledger,item_id='screen',classification='unknown',status='blocked',result_ref=session.reference(ref))
    with pytest.raises(EvidenceError,match='delivery incomplete'):
        session.close_session(ledger,conclusion='screened only',evidence_refs=[session.reference(ref)])
    assert session.task_progress(ledger)['economic_review_rate'] is None


def test_five_native_comparisons_all_reviews_then_sixth_missing_review(tmp_path):
    ledger,dates=native_round(tmp_path)
    refs=[]
    for i in range(5):
        refs.append(run_candidate(ledger,dates,i)[0])
        state=session.task_progress(ledger)
        assert state['N']==state['M']==state['R']==i+1
        assert state['ready'] is (i==4)
    last,_=run_candidate(ledger,dates,5,review=False)
    state=session.task_progress(ledger)
    assert (state['N'],state['M'],state['R'])==(6,6,5) and not state['ready']
    with pytest.raises(EvidenceError,match='delivery incomplete'):
        session.close_session(ledger,conclusion='complete',evidence_refs=refs)
    review=add_review(ledger,'T5',last)
    session.record_delivery(ledger,item_id='T5-review',classification='new',status='completed',
        result_ref=last,trial_id='T5',economic_review_ref=review)
    result=session.close_session(ledger,conclusion='complete',evidence_refs=refs)
    assert result['task_status']=='completed'
    assert session.close_session(ledger,conclusion='complete',evidence_refs=refs)['already_published']
    frozen=read_json(result['result_ref']['path'])
    assert frozen['delivery_progress']['N']==6 and frozen['delivery_progress']['economic_review_rate']==1
    assert any(r['path'].endswith('daily_equity.parquet') for r in frozen['evidence_refs'])


def test_identical_provider_and_partial_fifth_do_not_fill_quota(tmp_path):
    ledger,dates=native_round(tmp_path)
    run_candidate(ledger,dates,0)
    shorter={**dates,'start':str((pd.Timestamp(dates['start'])+pd.offsets.BDay()).date())}
    run_candidate(ledger,shorter,1,instrument='ASSET0')
    state=session.task_progress(ledger)
    assert (state['N'],state['M'],state['R'])==(1,1,1)
    run_candidate(ledger,dates,2,partial=True)
    state=session.task_progress(ledger)
    assert (state['N'],state['M'],state['R'])==(1,2,2)
    assert state['candidates'][-1]['missing_roles']==['candidate:delay']
    second_cohort={**dates,'start':str((pd.Timestamp(dates['start'])+pd.offsets.BDay(2)).date())}
    run_candidate(ledger,second_cohort,3,instrument='ASSET0',partial=True)
    state=session.task_progress(ledger)
    assert (state['N'],state['M'],state['R'])==(0,2,2)  # All required cohorts, not any successful cohort.


def test_review_wrong_identity_fake_numbers_and_omitted_scenarios_rejected(tmp_path):
    ledger,dates=native_round(tmp_path)
    result,ref=run_candidate(ledger,dates,0)
    body,_,_=session.load_session(ledger);spec=body['comparisons'][0]
    bad=deepcopy(spec['accounts']);bad.pop('candidate:delay')
    with pytest.raises(EvidenceError,match='required roles or scenarios'):
        session.register_comparison(ledger,trial_id='T0',account_root=spec['account_root'],accounts=bad)
    wrong=read_json(ref['path']);wrong['comparisons']['research_champion:normal']['annual_return_gap']=99
    fake=tmp_path/'fake.json';write_json(fake,wrong)
    with pytest.raises(EvidenceError,match='actual accounts'):
        session.record_delivery(ledger,item_id='fake',classification='new',status='completed',
            result_ref=result,trial_id='T0',economic_review_ref=session.reference(fake))
    wrong['comparison_sha256']='0'*64;write_json(fake,wrong)
    with pytest.raises(EvidenceError,match='another comparison'):
        session.record_delivery(ledger,item_id='fake',classification='new',status='completed',
            result_ref=result,trial_id='T0',economic_review_ref=session.reference(fake))


def test_campaign_cannot_disappear_from_completion_check(tmp_path):
    ledger,dates=native_round(tmp_path)
    plan=tmp_path/'campaign.json'
    write_json(plan,{'lane':'trend_following','experiments':[{'item_id':'not-reported'}]})
    session.register_campaign(ledger,plan_ref=session.reference(plan))
    progress=session.task_progress(ledger)
    assert progress['unbound_results'][0]['campaign_item']=='not-reported'
    assert not progress['ready']


@pytest.mark.parametrize('lane,layout', [
    ('adaptive_etf_rotation','holding_ledger'), ('trend_following','holding_ledger'),
    ('bank_fire_cashflow','positions'), ('equity_market_neutral','positions'),
    ('financial_sector_tactical_allocation','holdings')])
def test_native_summary_denominators_cash_costs_and_missing_classification(lane, layout):
    from quant_research.continuity.account_summary import summarize_account, compare_summaries
    days = pd.bdate_range('2024-01-02',periods=6)
    daily = pd.DataFrame({'trade_date':days,'nav_cny':100.,'cash_cny':[100,50,100,100,100,70],
                          'daily_return':0.,'commission_cny':1.,'withdrawal_cny':0.,'total_wealth_cny':100.})
    holdings = pd.DataFrame({'trade_date':[days[1],days[5]],'ts_code':'A','market_value':[50.,30.],
                             'weight':[.5,.3],'shares':100,'position_after':100})
    if layout=='positions': holdings['pnl_contribution_cny']=[-2.,-1.]
    tables={'daily_equity':daily,layout:holdings}
    identity={'initial_cash':100.,'delay':1,'fire':lane=='bank_fire_cashflow'}
    result=summarize_account(tables,identity,signal_start=days[3])
    full, new=result['periods']['full_cohort'],result['periods']['new_rule']
    assert full['sessions']==6 and new['sessions']==2
    assert full['mean_asset_weights']['A']==pytest.approx(.8/6)
    assert new['mean_asset_weights']['A']==pytest.approx(.3/2)
    assert full['mean_cash_weight']==pytest.approx(5.2/6)
    assert new['mean_cash_weight']==pytest.approx(.85)
    assert full['mean_asset_class_weights']=={'unknown':pytest.approx(.8/6)}
    assert full['native_flow_totals']['commission_cny']==6
    assert compare_summaries(result,result)['new_rule']['mean_cash_weight_gap']==0
    if layout=='positions':
        assert full['asset_pnl_cny']=={'A':-3.}
        assert full['largest_absolute_contribution_share']==1.
    else: assert full['asset_pnl_cny'] is None
    legacy=summarize_account(tables,identity)
    assert 'new_rule' not in legacy['periods'] and 'missing' in legacy['new_rule_status']


def test_fire_paid_distributions_are_not_ex_entitlements_or_withdrawals():
    from quant_research.continuity.account_summary import summarize_account
    days=pd.bdate_range('2024-01-02',periods=3)
    tables={'daily_equity':pd.DataFrame({'trade_date':days,'nav_cny':100.,'cash_cny':100.,
            'daily_return':0.,'withdrawal_cny':[0.,0.,4.],'total_wealth_cny':[100.,100.,104.]}),
        'corporate_actions':pd.DataFrame({'trade_date':days,'phase':['ex_entitlement','pay_close','weekend_pay_open'],'cash':[10.,10.,3.]})}
    summary=summarize_account(tables,{'initial_cash':100.,'fire':True})['periods']['full_cohort']
    assert summary['native_separate_flows']['paid_distribution_cny']==13.
    assert summary['native_flow_totals']['withdrawal_cny']==4.
    assert summary['native_end_balances']['total_wealth_cny']==104.


def test_summary_tampering_is_rejected_while_frozen_legacy_review_remains_readable(tmp_path):
    from quant_research.continuity.delivery import inspect_accounts, verify_review
    ledger, dates=native_round(tmp_path)
    _, ref=run_candidate(ledger,dates,0)
    body,_,_=session.load_session(ledger); spec=body['comparisons'][0]
    observed=inspect_accounts(spec); original=read_json(ref['path'])
    altered=deepcopy(original)
    altered['account_summary']['roles']['candidate:normal']['periods']['full_cohort']['sessions']=999
    fake=tmp_path/'summary-altered.json';write_json(fake,altered)
    with pytest.raises(EvidenceError,match='summary differs'):
        verify_review(session.reference(fake),spec,observed,tmp_path)
    sealed=deepcopy(original)
    sealed['summary_version']=1
    sealed['account_summary']=inspect_accounts(spec,summary_version=1)['account_summary']
    v1=tmp_path/'sealed-v1-review.json';write_json(v1,sealed)
    assert verify_review(session.reference(v1),spec,observed,tmp_path)
    sealed['account_summary']['roles']['candidate:normal']['periods']['full_cohort']['sessions']=999
    bad_v1=tmp_path/'altered-v1-review.json';write_json(bad_v1,sealed)
    with pytest.raises(EvidenceError,match='summary differs'):
        verify_review(session.reference(bad_v1),spec,observed,tmp_path)
    original.pop('summary_version');original.pop('account_summary')
    legacy=tmp_path/'legacy-review.json';write_json(legacy,original)
    assert verify_review(session.reference(legacy),spec,observed,tmp_path)


def test_review_compares_explicit_execution_sources_and_keeps_legacy_sources_exact(tmp_path):
    from quant_research.continuity.delivery import inspect_accounts

    ledger, dates = native_round(tmp_path)
    run_candidate(ledger, dates, 0, review=False)
    body, _, _ = session.load_session(ledger)
    original = body['comparisons'][0]
    pair_name = next(name for name in original['pairs'] if name.endswith(':normal'))
    candidate_role, base_role = original['pairs'][pair_name]
    spec = deepcopy(original)
    spec['accounts'] = {role: original['accounts'][role] for role in (candidate_role, base_role)}
    spec['pairs'] = {pair_name: [candidate_role, base_role]}
    spec['candidate_accounts'] = [candidate_role]
    baseline = inspect_accounts(spec)
    assert baseline['complete']

    original_store = RunStore(original['account_root'])
    books = {role: original_store.load_account(row['account_id'], row['identity'], required=True)
             for role, row in spec['accounts'].items()}
    shared = {'quotes': next(iter(original['accounts'][candidate_role]['identity']['sources'].values()))}
    candidate_sources = {**shared, 'signal_input': 'a'*64}
    base_sources = {**shared, 'source85_route': 'b'*64}
    changed_quotes = {'quotes': 'c'*64}
    missing = object()
    cases = [
        ('legacy_equal', shared, shared, missing, missing, True),
        ('legacy_different', candidate_sources, base_sources, missing, missing, False),
        ('role_provenance', candidate_sources, base_sources, shared, shared, True),
        ('left_missing', candidate_sources, base_sources, missing, shared, False),
        ('right_missing', candidate_sources, base_sources, shared, missing, False),
        ('left_empty', candidate_sources, base_sources, {}, shared, False),
        ('right_empty', candidate_sources, base_sources, shared, {}, False),
        ('both_empty', candidate_sources, base_sources, {}, {}, False),
        ('quote_changed', candidate_sources, {**base_sources, **changed_quotes}, shared, changed_quotes, False),
        ('non_dictionary', candidate_sources, base_sources, list(shared), list(shared), False),
        ('null_declaration', candidate_sources, base_sources, None, shared, False),
        ('unbacked_sources', candidate_sources, base_sources, changed_quotes, changed_quotes, False),
    ]
    for label, left_sources, right_sources, left_execution, right_execution, expected in cases:
        store = RunStore(tmp_path/'source-comparisons'/label)
        accounts = {}
        for role, sources, execution in ((candidate_role, left_sources, left_execution),
                                          (base_role, right_sources, right_execution)):
            identity = deepcopy(original['accounts'][role]['identity'])
            identity.pop('execution_sources', None)
            identity['sources'] = sources
            if execution is not missing:
                identity['execution_sources'] = execution
            account_id = canonical_hash(identity)
            tables, manifest = books[role]
            store.save_account(account_id, tables, identity, manifest['audit'])
            accounts[role] = {'account_id': account_id, 'identity': identity}
        observed = inspect_accounts({**spec, 'account_root': str(store.root), 'accounts': accounts})
        assert observed['backtested'], label
        assert observed['complete'] is expected, label
        if expected:
            assert observed['comparisons'] == baseline['comparisons'], label
        else:
            assert observed['comparisons'] == {}, label
            assert observed['errors'] == [{'role': pair_name,
                'reason': 'candidate and comparison conditions differ'}], label


def test_trend_native_summary_reconciles_real_book_layout():
    from quant_research.continuity.account_summary import summarize_account
    days=pd.bdate_range('2024-01-02',periods=3)
    tables={
        'daily_equity':pd.DataFrame({'trade_date':days,'equity':[100.,99.,102.],'daily_return':[0.,-.01,3/99]}),
        'daily_account':pd.DataFrame({'trade_date':days,'reported_nav':[100.,99.,102.],
            'cash_after':[100.,48.,48.],'market_value':[0.,51.,54.],'receivables':0.,
            'cost':[0.,1.,0.],'settlement_cashflow':0.}),
        'positions':pd.DataFrame({'trade_date':days[1:],'ts_code':'A','market_value':[51.,54.],'position_after':5.}),
        'fills':pd.DataFrame({'trade_date':[days[1]],'ts_code':['A'],'fill_notional':[51.],
            'cost':[1.],'slippage_cost':[1.],'fill_quantity':[5.]}),
        'corporate_actions':pd.DataFrame(columns=['trade_date','ts_code','kind','receivable_delta','cash_paid']),
        'execution_contract':pd.DataFrame({'initial_cash':[100.]})}
    identity={'initial_cash':100.,'delay':1}
    summary=summarize_account(tables,identity,signal_start=days[1])
    full,new=summary['periods']['full_cohort'],summary['periods']['new_rule']
    assert summary['version']==2 and full['sessions']==3 and new['sessions']==1
    assert full['mean_invested_weight']==pytest.approx((51/99+54/102)/3)
    assert full['mean_cash_weight']==pytest.approx((1+48/99+48/102)/3)
    assert full['asset_pnl_cny']=={'A':2.} and new['asset_pnl_cny']=={'A':3.}
    assert full['native_order_totals']=={'cost':1.,'slippage_cost':1.}
    assert full['native_account_end_balances']['reported_nav']==102.
    assert 'embedded' in full['fee_semantics']
    # A sealed v1 receipt remains reproducible, without presenting it as the corrected summary.
    old=summarize_account(tables,identity,version=1)['periods']['full_cohort']
    assert old['mean_invested_weight']==0. and old['asset_pnl_cny'] is None


def test_missing_nav_is_unavailable_instead_of_zero_exposure():
    from quant_research.continuity.account_summary import summarize_account
    days=pd.bdate_range('2024-01-02',periods=2)
    tables={'daily_equity':pd.DataFrame({'trade_date':days,'daily_return':0.}),
        'positions':pd.DataFrame({'trade_date':[days[1]],'ts_code':['A'],'market_value':[60.]})}
    full=summarize_account(tables,{'initial_cash':100.})['periods']['full_cohort']
    assert full['mean_invested_weight'] is None and full['mean_asset_weights'] is None
    assert 'holding valuation/weights' in full['missing']


def test_sealed_review_source_versions_use_verified_archive_without_weakening_live_refs(tmp_path,monkeypatch):
    from quant_research.continuity.delivery import inspect_accounts, verify_review, _review_source_refs
    from quant_research.continuity.contracts import verify_ref
    import quant_research.adapters.central as central
    ledger,dates=native_round(tmp_path)
    _,ref=run_candidate(ledger,dates,0)
    body,_,_=session.load_session(ledger);spec=body['comparisons'][0]
    observed=inspect_accounts(spec)
    source=tmp_path/'review_source.py';source.write_text('VALUE=1\n',encoding='utf-8')
    source_ref=session.reference(source)
    archived=tmp_path/'immutable-source';archived.write_bytes(source.read_bytes())
    review=read_json(ref['path']);review['evidence_refs'].append(source_ref)
    sealed=tmp_path/'sealed-source-review.json';write_json(sealed,review)
    source.write_text('VALUE=2\n',encoding='utf-8')
    with pytest.raises(EvidenceError,match='offline historical source'):
        verify_review(session.reference(sealed),spec,observed,tmp_path)
    monkeypatch.delenv('QR_STORAGE_BACKEND')
    class Archive:
        def resolve(self,digest):
            assert digest==source_ref['sha256']
            return archived
    monkeypatch.setattr(central,'CentralStore',Archive)
    checked=verify_review(session.reference(sealed),spec,observed,tmp_path)
    assert session.reference(archived) in checked and source_ref not in checked
    assert read_json(sealed)['evidence_refs'][-1]==source_ref
    with pytest.raises(EvidenceError,match='local evidence missing or changed'):
        verify_ref(source_ref,tmp_path)  # Live/provider checks remain strict.
    account=tmp_path/'account.parquet';account.write_bytes(b'original')
    account_ref=session.reference(account);account.write_bytes(b'changed')
    assert _review_source_refs([account_ref],tmp_path)==[account_ref]
    with pytest.raises(EvidenceError,match='local evidence missing or changed'):
        verify_ref(account_ref,tmp_path)
    archived.write_bytes(b'corrupt')
    with pytest.raises(EvidenceError,match='historical source archive differs'):
        verify_review(session.reference(sealed),spec,observed,tmp_path)
