from copy import deepcopy
import pandas as pd
import pytest

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import reference
from quant_research.continuity.period_coverage import (
    POLICY, load_plan, cohorts, analyze, progress, opening_cash_start)
from quant_research.core.experiment import EvidenceError, canonical_hash


def fixture_plan(tmp_path, as_of='2024-12-31T16:01:00+08:00'):
    stamp=pd.Timestamp(as_of)
    dates = pd.date_range('2020-01-01', stamp.date())
    rows = [{'date':str(d.date()), 'is_open':d.weekday() < 5} for d in dates]
    raw = tmp_path/'calendar-raw.json'
    write_json(raw, {'code':0, 'data':{'fields':['exchange','cal_date','is_open'],
                    'items':[['SSE',r['date'].replace('-',''),int(r['is_open'])] for r in rows]}})
    calendar = tmp_path/'calendar.json'
    write_json(calendar, {'schema':'trading_calendar_v1', 'api_name':'trade_cal',
                         'source_ref':reference(raw), 'rows':rows})
    admission = tmp_path/'admission.json'; write_json(admission, {'engineering_fixture':True})
    cutoff=next(r['date'] for r in reversed(rows) if r['is_open'] and
                (pd.Timestamp(r['date']).date()<stamp.date() or stamp.hour>=16))
    plan = {'schema':'period_coverage_plan_v1','lane':'trend_following',
            'as_of':as_of,'cutoff':cutoff,
            'calendar_ref':reference(calendar),'data_admission_refs':[reference(admission)],
            'strategy_ids':['frozen-candidate'], 'exposure_note':'All historical; no prospective qualification.',
            'regimes':[{'id':'early','start':'2020-01-01','end':'2021-12-31','reason':'fixed fixture interval'},
                       {'id':'late','start':'2022-01-01','end':cutoff,'reason':'fixed fixture interval'}]}
    path = tmp_path/'plan.json'; write_json(path,plan)
    ref = reference(path)
    loaded,_ = load_plan(ref,tmp_path,lane=plan['lane'],started_at='2024-12-31T00:00:00Z')
    return plan, ref, loaded


def test_calendar_is_verified_against_original_bytes(tmp_path):
    plan,_,_ = fixture_plan(tmp_path)
    from quant_research.adapters.storage import read_json
    p = tmp_path/'calendar.json'; data=read_json(p)
    data['rows'][0]['is_open'] = not data['rows'][0]['is_open']
    write_json(p,data);plan['calendar_ref']=reference(p)
    write_json(tmp_path/'changed.json',plan)
    with pytest.raises(EvidenceError,match='differs from original'):
        load_plan(reference(tmp_path/'changed.json'),tmp_path,lane='trend_following',started_at='2024-12-31T00:00:00Z')


@pytest.mark.parametrize('change,match', [({'cutoff':'2024-12-30'},'latest completed'),
                                       ({'as_of':'2024-12-30T16:00:00+08:00'},'stale')])
def test_cutoff_cannot_hide_missing_market_data(tmp_path,change,match):
    plan,_,_=fixture_plan(tmp_path);plan.update(change)
    write_json(tmp_path/'changed.json',plan)
    with pytest.raises(EvidenceError,match=match):
        load_plan(reference(tmp_path/'changed.json'),tmp_path,lane='trend_following',started_at='2024-12-31T00:00:00Z')


def fake_comparison(days, name, *, fresh=True):
    window={'start':days[0],'end':days[-1]}
    identity={'initial_cash':100000.,'cost':1.,'delay':1,'withdrawal':False,'engine':'fixture'}
    spec={'comparison_id':name,'candidate_id':'frozen-candidate','window':window,
          'initial_cash':100000.,'pairs':{'base':['candidate','base']},
          'accounts':{r:{'identity':deepcopy(identity)} for r in ['candidate','base']}}
    row={'comparison_id':name,'candidate_id':'frozen-candidate','comparable':True,'economic_review':True,
         'cohorts':{'base':{**window,'sessions':len(days)}},
         'period_accounts':{r:{'opening_cash_start':fresh,'calendar_sha256':canonical_hash(days)}
                            for r in ['candidate','base']}}
    return spec,row


def test_continuous_and_annual_slices_cannot_replace_annual_cash_starts(tmp_path):
    _,ref,plan=fixture_plan(tmp_path)
    body={'period_coverage_policy':POLICY,'period_plan_ref':ref,'lane':'trend_following',
          'started_at':'2024-12-31T00:00:00Z'}
    pairs=[fake_comparison(days,name) for name,days in cohorts(plan).items()]
    specs,rows=map(list,zip(*pairs))
    assert progress(body,specs,rows,tmp_path)[0]['ready']
    assert not progress(body,specs[:1],rows[:1],tmp_path)[0]['ready']
    rows[1]['period_accounts']['candidate']['opening_cash_start']=False
    result,_=progress(body,specs,rows,tmp_path)
    assert not result['ready'] and result['completed']==len(specs)-1


def test_period_roles_must_keep_same_capital_and_complete_calendar(tmp_path):
    _,ref,plan=fixture_plan(tmp_path)
    body={'period_coverage_policy':POLICY,'period_plan_ref':ref,'lane':'trend_following',
          'started_at':'2024-12-31T00:00:00Z'}
    pairs=[fake_comparison(days,name) for name,days in cohorts(plan).items()]
    specs,rows=map(list,zip(*pairs));specs[1]['accounts']['candidate']['identity']['initial_cash']=50000.
    assert not progress(body,specs,rows,tmp_path)[0]['ready']
    specs[1]['accounts']['candidate']['identity']['initial_cash']=100000.
    rows[1]['period_accounts']['candidate']['calendar_sha256']='changed'
    assert not progress(body,specs,rows,tmp_path)[0]['ready']


def test_inherited_year_preserves_cross_year_drawdown_and_first_rolling_window(tmp_path):
    _,_,plan=fixture_plan(tmp_path)
    dates=pd.DatetimeIndex(plan['sessions']);returns=pd.Series(0.,index=dates)
    returns.loc['2020-12-31']=-.4; returns.loc['2021-01-01']=.1
    daily=pd.DataFrame({'trade_date':dates,'daily_return':returns.to_numpy(),
                        'open_nav_cny':100000.,'cash_available_at_open_cny':100000.})
    out=analyze({'daily_equity':daily},{'initial_cash':100000},plan)
    year=out['periods']['year_2021']
    assert year['metrics']['max_drawdown']==0
    assert year['drawdown_from_original_account_peak']==pytest.approx(-.34)
    assert 'rolling_12m_2020-12-31' in out['periods']
    assert not any(k.startswith('rolling_36m_2021') for k in out['periods'])
    assert not out['periods']['year_2024']['partial_calendar_year']


def test_actual_opening_cash_and_positions_are_required():
    tables={'daily_equity':pd.DataFrame({'trade_date':['2024-01-02'],'daily_return':[0.]}),
            'daily_account':pd.DataFrame({'trade_date':['2024-01-02'],'cash_before':[100000.]}),
            'positions':pd.DataFrame({'trade_date':['2024-01-02'],'position_before':[0.]})}
    assert opening_cash_start(tables,{'initial_cash':100000.})
    tables['positions'].loc[0,'position_before']=100
    assert not opening_cash_start(tables,{'initial_cash':100000.})
    tables['positions'].loc[0,'position_before']=0
    tables['daily_account'].loc[0,'cash_before']=90000.
    assert not opening_cash_start(tables,{'initial_cash':100000.})


def test_old_frozen_task_keeps_its_original_contract(tmp_path):
    result,refs=progress({},[],[],tmp_path)
    assert result=={'required':False,'ready':True,'status':'frozen_legacy_task'} and not refs


def test_missing_plan_never_reports_complete(tmp_path):
    result,_=progress({'period_coverage_policy':POLICY},[],[],tmp_path)
    assert result['required'] and not result['ready']


def revise_with_period_policy(ledger, mandate, tmp_path):
    from quant_research.continuity.session import reference
    auth=tmp_path/'authorization.md';auth.write_text('Engineering fixture authorization.',encoding='utf-8')
    mandate=deepcopy(mandate);mandate['period_coverage_policy']=deepcopy(POLICY)
    ledger.revise({'mandate':mandate,'reason':'fixture coverage', 'authorization_ref':reference(auth)})


def test_session_freezes_plan_before_economic_registration_and_keeps_five_new_candidates(tmp_path):
    from test_continuity import setup_case
    from quant_research.continuity import session
    ledger,mandate,_=setup_case(tmp_path)
    mandate['efficiency_policy']={'require_session':True}
    revise_with_period_policy(ledger,mandate,tmp_path)
    task=session.prepare_session(ledger,run_id='new',round_scope='Frozen coverage fixture')
    assert task['completion_contract']['minimum_candidates']==5
    with pytest.raises(EvidenceError,match='freeze the complete period plan'):
        session.require_session(ledger,ledger.status()['state'],batch=True)
    _,ref,_=fixture_plan(tmp_path,pd.Timestamp.now(tz='Asia/Shanghai').isoformat())
    session.record_period_plan(ledger,plan_ref=ref)
    assert session.load_session(ledger)[0]['period_plan_ref']==ref
    with pytest.raises(EvidenceError,match='representative'):
        session.require_session(ledger,ledger.status()['state'],batch=True)
    changed=deepcopy(read_json(ref['path']))
    changed['exposure_note']='Altered after registration';write_json(tmp_path/'changed.json',changed)
    with pytest.raises(EvidenceError,match='period plan is frozen'):
        session.record_period_plan(ledger,plan_ref=reference(tmp_path/'changed.json'))


def test_historical_supplement_requires_complete_inventory_and_does_not_reserve_new_round(tmp_path):
    from test_continuity import setup_case
    from quant_research.continuity import session
    ledger,mandate,_=setup_case(tmp_path)
    revise_with_period_policy(ledger,mandate,tmp_path)
    task=session.prepare_session(ledger,run_id='supplement',scope='historical_supplement',round_scope='All old strategies')
    assert task['completion_contract']['minimum_candidates']==0 and 'round_key' not in task
    plan,ref,_=fixture_plan(tmp_path,pd.Timestamp.now(tz='Asia/Shanghai').isoformat())
    with pytest.raises(EvidenceError,match='complete frozen inventory'):
        session.record_period_plan(ledger,plan_ref=ref)
    inventory=tmp_path/'inventory.json'
    write_json(inventory,{'schema':'historical_strategy_inventory_v1','lane':'trend_following',
                          'strategies':[{'candidate_id':'frozen-candidate'},{'candidate_id':'missing-definition'}]})
    plan['historical_inventory_ref']=reference(inventory);write_json(tmp_path/'mismatch.json',plan)
    with pytest.raises(EvidenceError,match='denominator differs'):
        session.record_period_plan(ledger,plan_ref=reference(tmp_path/'mismatch.json'))
    plan['strategy_ids'].append('missing-definition');write_json(tmp_path/'complete.json',plan)
    session.record_period_plan(ledger,plan_ref=reference(tmp_path/'complete.json'))
    result=session.task_progress(ledger)
    assert not result['ready'] and result['period_coverage']['planned']>=14
    assert any(g['candidate_id']=='missing-definition' for g in result['period_coverage']['missing_cohorts'])


def test_resuming_old_task_does_not_silently_rebind_new_policy(tmp_path):
    from test_continuity import setup_case
    from quant_research.continuity import session
    ledger,mandate,_=setup_case(tmp_path)
    old=session.prepare_session(ledger,run_id='old')
    revise_with_period_policy(ledger,mandate,tmp_path)
    resumed=session.prepare_session(ledger,resume=True)
    assert 'period_coverage_policy' not in resumed
    assert resumed['started_at']==old['started_at'] and resumed['run_id']==old['run_id']


def test_historical_admission_retains_closed_definition_and_rejects_retuning(tmp_path):
    from quant_research.continuity.period_coverage import supplement_admission
    from quant_research.continuity.delivery import candidate_identity
    design={'item_id':'original','lane':'trend_following','formula':'original formula',
            'sources':['original_source'],'holding_sessions':20,'hypothesis':'unchanged original claim'}
    cid=candidate_identity(design)
    plan,_,_=fixture_plan(tmp_path);plan['strategy_ids']=[cid]
    inv=tmp_path/'inventory.json'
    write_json(inv,{'schema':'historical_strategy_inventory_v1','lane':'trend_following',
                   'strategies':[{'candidate_id':cid,'experiment':design,'decision':'close_exact_design'}]})
    plan['historical_inventory_ref']=reference(inv);write_json(tmp_path/'supplement.json',plan)
    body={'scope':'historical_supplement','lane':'trend_following','started_at':'2024-12-31T00:00:00Z',
          'period_plan_ref':reference(tmp_path/'supplement.json')}
    admitted=supplement_admission([design],body,tmp_path)
    assert admitted['definitions']=={'original':cid} and not admitted['deployment_allowed']
    # Native Experiment.to_dict preserves tuples; JSON archives encode lists.
    # The entire serialized definition, including source order, remains exact.
    assert supplement_admission([{**design,'sources':tuple(design['sources'])}],body,tmp_path)==admitted
    assert read_json(inv)['strategies'][0]['decision']=='close_exact_design'
    with pytest.raises(EvidenceError,match='absent from complete frozen inventory'):
        supplement_admission([{**design,'formula':'new tuned formula'}],body,tmp_path)
    with pytest.raises(EvidenceError,match='entire original frozen experiment'):
        supplement_admission([{**design,'hypothesis':'recast after observing returns'}],body,tmp_path)
    with pytest.raises(EvidenceError,match='frozen historical supplement task'):
        supplement_admission([design],{**body,'scope':'research'},tmp_path)


def test_native_supplement_uses_original_definition_and_keeps_missing_years_incomplete(tmp_path,monkeypatch):
    from test_campaign_delivery import campaign_case,review_all
    from quant_research.continuity import session
    from quant_research.continuity.delivery import candidate_identity,SUPPLEMENT_COMPLETION_CONTRACT
    from quant_research.continuity.period_coverage import supplement_admission
    import quant_research.runner as runner
    ledger,adapter,root=campaign_case(tmp_path,monkeypatch,count=1)
    design=adapter.specs[0].to_dict();cid=candidate_identity(design)
    plan,_,_=fixture_plan(tmp_path,pd.Timestamp.now(tz='Asia/Shanghai').isoformat())
    inventory=tmp_path/'inventory.json'
    write_json(inventory,{'schema':'historical_strategy_inventory_v1','lane':'trend_following',
                          'strategies':[{'candidate_id':cid,'experiment':design}]})
    plan['strategy_ids']=[cid];plan['historical_inventory_ref']=reference(inventory)
    write_json(tmp_path/'supplement.json',plan)
    # Explicit fixture context; production prepare_session is tested separately above.
    body,path,rev=session.load_session(ledger)
    body.update(scope='historical_supplement',period_coverage_policy=POLICY,
                completion_contract=SUPPLEMENT_COMPLETION_CONTRACT,period_plan_ref=reference(tmp_path/'supplement.json'))
    session._save(ledger,body,path,expected=rev)
    admission=supplement_admission([design],body,tmp_path)
    monkeypatch.setattr(runner,'admit_research',lambda *a,**k:pytest.fail('must not reopen a closed hypothesis'))
    results=runner.run_campaign(adapter,root,_ledger=ledger,comparison_protocol='descriptive_comparison_v1',
                                _historical_admission=admission)
    assert len(results)==1 and not results[0]['deployment_allowed']
    result=review_all(ledger)
    assert (result['N'],result['M'],result['R'])==(1,1,1)
    assert result['research_ready'] and not result['period_coverage_ready'] and not result['ready']
    assert len(result['period_coverage']['missing_cohorts'])==8
