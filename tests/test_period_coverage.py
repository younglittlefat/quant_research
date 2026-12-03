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


def test_explicit_history_goal_can_keep_an_earlier_frozen_period(tmp_path):
    plan, prior_ref, original = fixture_plan(tmp_path)
    auth = tmp_path/'authorization.md'; auth.write_text('Continue the same frozen all-lane history goal.',encoding='utf8')
    plan.update(lane='bank_fire_cashflow', inherited_period_plan_ref=prior_ref,
                inheritance_authorization_ref=reference(auth), inheritance_reason='Same authorized frozen goal; later lane activation.')
    path=tmp_path/'later-lane.json';write_json(path,plan)
    loaded,refs=load_plan(reference(path),tmp_path,lane='bank_fire_cashflow',started_at='2025-01-03T00:00:00Z')
    assert loaded['sessions']==original['sessions'] and cohorts(loaded)==cohorts(original)
    assert prior_ref in refs and reference(auth) in refs
    plan['cutoff']='2024-12-30';write_json(path,plan)
    with pytest.raises(EvidenceError,match='differs from the original'):
        load_plan(reference(path),tmp_path,lane='bank_fire_cashflow',started_at='2025-01-03T00:00:00Z')


def test_history_period_inheritance_requires_authorization_and_original_bytes(tmp_path):
    plan,prior_ref,_=fixture_plan(tmp_path)
    plan.update(inherited_period_plan_ref=prior_ref,inheritance_reason='Same goal')
    path=tmp_path/'later.json';write_json(path,plan)
    with pytest.raises(EvidenceError,match='explicit authorization'):
        load_plan(reference(path),tmp_path,lane='trend_following',started_at='2025-01-03T00:00:00Z')
    plan['inheritance_authorization_ref']=plan['data_admission_refs'][0]
    write_json(path,plan)
    prior=read_json(prior_ref['path']);prior['exposure_note']='Changed after freezing';write_json(prior_ref['path'],prior)
    with pytest.raises(EvidenceError):
        load_plan(reference(path),tmp_path,lane='trend_following',started_at='2025-01-03T00:00:00Z')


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


def named_campaign_periods(tmp_path):
    from quant_research.continuity.delivery import candidate_identity

    _, ref, plan = fixture_plan(tmp_path)
    body = {'scope': 'research', 'period_coverage_policy': POLICY, 'period_plan_ref': ref,
            'lane': 'trend_following', 'started_at': '2024-12-31T00:00:00Z'}
    definition = {'item_id': 'frozen-candidate', 'lane': body['lane'], 'formula': 'original formula'}
    specs, rows = [], []
    for name, days in cohorts(plan).items():
        spec, row = fake_comparison(days, name)
        frozen = {'experiments': [definition], 'window': spec['window']}
        path = tmp_path/(name+'-campaign.json')
        write_json(path, frozen)
        campaign_id = canonical_hash(frozen)
        comparison_id = 'campaign:'+campaign_id+':'+definition['item_id']
        spec.update(kind='campaign', item_id=definition['item_id'], campaign_id=campaign_id,
                    plan_ref=reference(path), comparison_id=comparison_id,
                    candidate_id=candidate_identity(definition))
        row.update(comparison_id=comparison_id, candidate_id=spec['candidate_id'])
        specs.append(spec)
        rows.append(row)
    return body, specs, rows, plan


def test_research_item_inventory_resolves_original_campaign_definitions(tmp_path):
    body, specs, rows, plan = named_campaign_periods(tmp_path)
    observed, refs = progress(body, specs, rows, tmp_path)
    assert observed['ready'] and observed['completed'] == len(cohorts(plan))
    assert all(spec['plan_ref'] in refs for spec in specs)
    assert observed['plan_sha256'] == plan['plan_sha256']


def test_research_item_inventory_keeps_missing_cohorts(tmp_path):
    body, specs, rows, plan = named_campaign_periods(tmp_path)
    observed, _ = progress(body, specs[:-1], rows[:-1], tmp_path)
    assert not observed['ready'] and len(observed['missing_cohorts']) == 1
    assert observed['planned'] == len(cohorts(plan))


def test_research_canonical_inventory_keeps_its_original_identity(tmp_path):
    body, specs, rows, plan = named_campaign_periods(tmp_path)
    plan['strategy_ids'] = [specs[0]['candidate_id']]
    observed, _ = progress(body, specs, rows, tmp_path, loaded_plan=(plan, []))
    assert observed['ready'] and observed['completed'] == len(cohorts(plan))


@pytest.mark.parametrize('changed,reason', [
    ('formula', 'label names different definitions'),
    ('candidate_identity', 'candidate identity differs'),
    ('campaign_identity', 'campaign differs'),
    ('duplicate_label', 'repeats one economic definition'),
    ('canonical_and_label', 'repeats one economic definition'),
    ('tampered_reference', 'evidence missing or changed'),
])
def test_research_item_inventory_rejects_ambiguous_or_unbound_definitions(tmp_path, changed, reason):
    from quant_research.continuity.delivery import candidate_identity

    body, specs, rows, plan = named_campaign_periods(tmp_path)
    spec = specs[-1]
    frozen = read_json(spec['plan_ref']['path'])
    if changed in ('formula', 'tampered_reference'):
        frozen['experiments'][0]['formula'] = 'different formula'
    if changed == 'duplicate_label':
        frozen['experiments'][0]['item_id'] = 'another-label'
        plan['strategy_ids'].append('another-label')
    if changed == 'canonical_and_label':
        plan['strategy_ids'].append(spec['candidate_id'])
    path = tmp_path/'modified-campaign.json'
    write_json(path, frozen)
    spec.update(plan_ref=reference(path), campaign_id=canonical_hash(frozen),
                item_id=frozen['experiments'][0]['item_id'],
                candidate_id=candidate_identity(frozen['experiments'][0]))
    spec['comparison_id'] = 'campaign:'+spec['campaign_id']+':'+spec['item_id']
    rows[-1].update(comparison_id=spec['comparison_id'], candidate_id=spec['candidate_id'])
    if changed == 'candidate_identity':
        spec['candidate_id'] = 'unbound identity'
    if changed == 'campaign_identity':
        spec['campaign_id'] = 'unbound campaign'
    if changed == 'tampered_reference':
        write_json(path, {'changed_after_freeze': True})
    observed, _ = progress(body, specs, rows, tmp_path, loaded_plan=(plan, []))
    assert not observed['ready'] and reason in str(observed['errors'])


def test_research_item_binding_does_not_admit_historical_names(tmp_path):
    from quant_research.continuity.period_coverage import campaign_inventory_bindings

    body, specs, _, plan = named_campaign_periods(tmp_path)
    body['scope'] = 'historical_supplement'
    assert campaign_inventory_bindings(body, plan, specs, tmp_path) == ({}, [])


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


def test_cross_root_projection_verifies_each_copy_and_uses_its_own_evidence(tmp_path):
    from collections import Counter
    from pathlib import Path
    from shutil import copytree
    from quant_research.adapters.storage import RunStore
    from quant_research.continuity import delivery

    dates = ['2024-01-02', '2024-01-03']
    identity = {'initial_cash': 100000., 'delay': 1}
    aid = canonical_hash(identity)
    table = pd.DataFrame({'trade_date': dates, 'daily_return': [0., .002], 'nav': [1., 1.002]})
    roots = [tmp_path/name for name in ('original', 'intact', 'corrupt', 'after')]
    RunStore(roots[0]).save_account(aid, {'daily_equity': table}, identity, {'status':'passed'})
    for root in roots[1:]:
        copytree(roots[0], root)
    damaged = roots[2]/'accounts'/aid/'daily_equity.parquet'
    damaged.write_bytes(damaged.read_bytes() + b'x')
    spec = {'candidate_role':'candidate', 'initial_cash':100000., 'window':{'start':dates[0],'end':dates[-1]},
            'pairs':{}, 'accounts':{'candidate:normal':{'account_id':aid,'identity':identity}},
            'sessions':dates, 'required_tables':['daily_equity']}
    operation = {'remaining':Counter({aid:5}), 'memo':{}}
    token = delivery._progress_accounts.set(operation)
    try:
        rows = [delivery.inspect_accounts({**spec, 'account_root': str(root)}) for root in roots[:3]]
        missing = delivery.inspect_accounts({**spec, 'account_root': str(roots[1]),
                                             'required_tables':['daily_equity', 'orders']})
        rows.append(delivery.inspect_accounts({**spec, 'account_root': str(roots[3])}))
    finally:
        delivery._progress_accounts.reset(token)
    for i in (0, 1, 3):
        assert rows[i]['complete'] and rows[i]['account_summary'] == rows[0]['account_summary']
        assert all(Path(ref['path']).is_relative_to(roots[i]) for ref in rows[i]['account_refs'])
    assert not rows[2]['complete'] and 'corrupt' in rows[2]['errors'][0]['reason']
    assert not missing['complete'] and 'incomplete' in missing['errors'][0]['reason']
    assert not operation['memo']


def test_span_flow_sum_keeps_ledger_order_missing_values_and_calendar_gaps():
    from quant_research.continuity.period_coverage import _period_flow_sum
    days = pd.DatetimeIndex(['2024-01-02', '2024-01-04', '2024-01-05'])
    ledger_days = pd.DatetimeIndex(['2024-01-04', '2024-01-03', '2024-01-02',
                                    '2024-01-04', '2024-01-05', '2024-01-04'])
    values = pd.Series([1e16, 7., 1., -1e16, 8., 2.], index=ledger_days)
    missing = values.astype('Float64')
    missing.iloc[-1] = pd.NA
    for series in (values, missing):
        total = _period_flow_sum(series, days)
        for lo, hi in ((0, 3), (1, 3), (0, 2), (1, 2)):
            assert total(lo, hi) == float(series[series.index.isin(days[lo:hi])].sum())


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


@pytest.mark.parametrize('economic_field', [None, 'comparison_id', 'trial_id'])
def test_source_preflight_block_does_not_prevent_first_period_freeze(tmp_path, economic_field):
    from test_continuity import setup_case
    from quant_research.continuity import session
    ledger, mandate, _ = setup_case(tmp_path)
    revise_with_period_policy(ledger, mandate, tmp_path)
    session.prepare_session(ledger, run_id='source-first')
    failed = tmp_path/'source-block.json'
    write_json(failed, {'status': 'blocked', 'reason': 'missing publication timestamp', 'accounts': []})
    session.record_delivery(ledger, item_id='source-preflight', classification='unknown',
                            status='blocked', result_ref=reference(failed))
    before, path, revision = session.load_session(ledger)
    if economic_field:
        before['deliveries'][0][economic_field] = 'existing-economic-work'
        session._save(ledger, before, path, expected=revision)
    _, ref, _ = fixture_plan(tmp_path, pd.Timestamp.now(tz='Asia/Shanghai').isoformat())
    if economic_field:
        with pytest.raises(EvidenceError, match='before economic registration'):
            session.record_period_plan(ledger, plan_ref=ref)
    else:
        session.record_period_plan(ledger, plan_ref=ref)
        after, _, _ = session.load_session(ledger)
        assert after['deliveries'] == before['deliveries']
        assert after['started_at'] == before['started_at']
        assert after['period_plan_ref'] == ref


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


def test_historical_execution_scope_is_bound_to_definition_and_never_new_research(tmp_path):
    from quant_research.continuity.period_coverage import implementation_constraints,validate_historical_scopes
    from quant_research.continuity.delivery import candidate_identity,validate_implementation_inventory
    design={'item_id':'original','lane':'trend_following','formula':'original formula',
            'sources':['archived_source'],'holding_sessions':20,'hypothesis':'original claim'}
    cid=candidate_identity(design);plan,_,_=fixture_plan(tmp_path)
    inv=tmp_path/'inventory.json'
    write_json(inv,{'schema':'historical_strategy_inventory_v1','lane':'trend_following',
                   'strategies':[{'candidate_id':cid,'experiment':design}]})
    plan.update(strategy_ids=[cid],historical_inventory_ref=reference(inv))
    write_json(tmp_path/'scoped-plan.json',plan)
    body={'scope':'historical_supplement','lane':'trend_following','started_at':'2024-12-31T00:00:00Z',
          'period_plan_ref':reference(tmp_path/'scoped-plan.json'),'completion_contract':{'implementation_checks':True}}
    ordinary={'assets':['CURRENT'],'holding_sessions':[21,21],'max_gross':1.,'tushare_points':8000}
    row={'scope':'historical_supplement','experiment':design,'constraints':{'assets':['OLD'],'holding_sessions':[20,20]},
         'evidence_refs':[reference(inv)],'reason':'Exact original historical portfolio.'}
    mandate={'lane':'trend_following','purpose':'research','constraints':ordinary,'historical_execution_scopes':{cid:row}}
    effective=implementation_constraints(mandate,body,cid,tmp_path,experiment=design)
    assert effective=={**ordinary,**row['constraints']} and mandate['constraints']==ordinary
    assert implementation_constraints(mandate,{**body,'scope':'research'},cid,tmp_path)==ordinary
    assert implementation_constraints(mandate,body,'another-definition',tmp_path)==ordinary
    with pytest.raises(EvidenceError,match='modified experiment'):
        implementation_constraints(mandate,body,cid,tmp_path,experiment={**design,'hypothesis':'new claim'})
    altered=deepcopy(mandate);altered['historical_execution_scopes'][cid]['constraints']['max_gross']=2
    with pytest.raises(EvidenceError,match='only original assets and cadence'):
        validate_historical_scopes(altered,tmp_path)
    altered=deepcopy(mandate);altered['historical_execution_scopes'][cid]['constraints']['holding_sessions']=[19,19]
    with pytest.raises(EvidenceError,match='cadence differs'):
        validate_historical_scopes(altered,tmp_path)
    check={'status':'passed','schema':2,'constraints_sha256':canonical_hash(effective),
           'targets_sha256':'targets','receipt_sha256':'receipt'}
    spec={'candidate_id':cid,'candidate_role':'candidate','candidate_accounts':['candidate'],
          'mandate_sha256':'original-mandate','accounts':{'candidate':{'identity':{
              'implementation_check':check,'targets':'targets','formation_receipt':'receipt'}}}}
    state={'active_version':1,'versions':[{'sha256':'original-mandate','mandate':mandate},
        {'sha256':'later','mandate':{**mandate,'constraints':{**ordinary,'max_gross':.1}}}]}
    validate_implementation_inventory(spec,body,state,tmp_path)
    with pytest.raises(EvidenceError,match='differs from actual'):
        validate_implementation_inventory(spec,{**body,'scope':'research'},state,tmp_path)
    # A contract row alone cannot supply an unregistered historical definition.
    changed=read_json(inv);changed['strategies'][0]['experiment']['hypothesis']='different archived claim'
    write_json(inv,changed);plan['historical_inventory_ref']=reference(inv);write_json(tmp_path/'scoped-plan.json',plan)
    body['period_plan_ref']=reference(tmp_path/'scoped-plan.json')
    mandate['historical_execution_scopes'][cid]['evidence_refs']=[reference(inv)]
    with pytest.raises(EvidenceError,match='entire original frozen experiment'):
        implementation_constraints(mandate,body,cid,tmp_path)


@pytest.mark.parametrize('scoped,legacy', [(False,False), (True,False), (True,True)])
def test_native_supplement_uses_original_definition_and_keeps_missing_years_incomplete(tmp_path,monkeypatch,scoped,legacy):
    from test_campaign_delivery import campaign_case,review_all
    from quant_research.continuity import session
    from quant_research.continuity.delivery import candidate_identity,SUPPLEMENT_COMPLETION_CONTRACT
    from quant_research.continuity.period_coverage import supplement_admission
    import quant_research.runner as runner
    ledger,adapter,root=campaign_case(tmp_path,monkeypatch,count=1)
    design=adapter.specs[0].to_dict();cid=candidate_identity(design)
    plan,_,_=fixture_plan(tmp_path,pd.Timestamp.now(tz='Asia/Shanghai').isoformat())
    inventory=tmp_path/'inventory.json'
    original_definition=tmp_path/'old-native-definition.json';write_json(original_definition,design)
    entry=({'candidate_id':'legacy:native-fixture','kind':'legacy_provenance_instance','run_id':'old-run',
            'original_id':design['item_id'],'definition_refs':[{'source_ref':reference(original_definition)}]}
           if legacy else {'candidate_id':cid,'experiment':design})
    write_json(inventory,{'schema':'historical_strategy_inventory_v1','lane':'trend_following','strategies':[entry]})
    plan['strategy_ids']=[entry['candidate_id']];plan['historical_inventory_ref']=reference(inventory)
    write_json(tmp_path/'supplement.json',plan)
    if scoped:
        mandate=deepcopy(ledger.mandate(ledger.status()['state']))
        mandate['constraints'].update(assets=['NEW_ONLY'],holding_sessions=[21,21])
        mandate['historical_execution_scopes']={cid:{'scope':'historical_supplement','experiment':design,
            'constraints':{'assets':['A0'],'holding_sessions':[20,20]},
            'evidence_refs':[reference(inventory)],'reason':'Exact original fixture assets and cadence.'}}
        ledger.revise({'mandate':mandate,'reason':'Fixture historical scope binding.',
                       'authorization_ref':reference(inventory)})
        session.prepare_session(ledger,resume=True)
        import quant_research.continuity.campaign_delivery as binding
        original_binding=binding.contract_binding
        monkeypatch.setattr(binding,'contract_binding',lambda *a,**kw:{**original_binding(*a,**kw),'implementation_checks':True})
        original_targets=adapter.targets
        def targets(*args):
            frame,details=original_targets(*args)
            details['implementation']={'signal_start':str(frame.index[0].date()),'required_instruments':[]}
            return frame,details
        adapter.targets=targets
    # Explicit fixture context; production prepare_session is tested separately above.
    body,path,rev=session.load_session(ledger)
    body.update(scope='historical_supplement',period_coverage_policy=POLICY,
                completion_contract=SUPPLEMENT_COMPLETION_CONTRACT,period_plan_ref=reference(tmp_path/'supplement.json'))
    session._save(ledger,body,path,expected=rev)
    if legacy:
        binding_path=tmp_path/'native-binding.json'
        write_json(binding_path,{'schema':'historical_definition_bindings_v1','lane':'trend_following',
            'period_plan_ref':body['period_plan_ref'],'bindings':[{'inventory_candidate_id':entry['candidate_id'],
                'inventory_entry_sha256':canonical_hash(entry),'original_run_id':entry['run_id'],
                'original_item_id':entry['original_id'],'experiment':design,
                'recovery_evidence_refs':[reference(original_definition)],'reason':'Exact native engineering fixture.'}]})
        session.record_definition_bindings(ledger,binding_ref=reference(binding_path))
        body=session.load_session(ledger)[0]
    admission=supplement_admission([design],body,tmp_path)
    monkeypatch.setattr(runner,'admit_research',lambda *a,**k:pytest.fail('must not reopen a closed hypothesis'))
    results=runner.run_campaign(adapter,root,_ledger=ledger,comparison_protocol='descriptive_comparison_v1',
                                _historical_admission=admission)
    assert len(results)==1 and not results[0]['deployment_allowed']
    if scoped:
        task,_,_=session.load_session(ledger)
        spec=task['comparisons'][0]
        check=spec['accounts'][spec['candidate_accounts'][0]]['identity']['implementation_check']
        from quant_research.continuity.period_coverage import implementation_constraints
        assert check['constraints_sha256']==canonical_hash(implementation_constraints(mandate,body,cid,tmp_path))
    result=review_all(ledger)
    assert (result['N'],result['M'],result['R'])==(1,1,1)
    assert result['research_ready'] and not result['period_coverage_ready'] and not result['ready']
    assert len(result['period_coverage']['missing_cohorts'])==8
    assert {r['candidate_id'] for r in result['period_coverage']['missing_cohorts']}=={entry['candidate_id']}


def binding_case(tmp_path, design=None, native_design=None):
    from test_continuity import setup_case
    from quant_research.continuity import session
    from quant_research.continuity.delivery import candidate_identity
    ledger, mandate, _ = setup_case(tmp_path)
    revise_with_period_policy(ledger, mandate, tmp_path)
    task = session.prepare_session(ledger, run_id='legacy-bindings', scope='historical_supplement')
    design = design or {'item_id':'legacy-original','lane':'trend_following','formula':'frozen target policy abc',
        'sources':['original_source'],'holding_sessions':20,'hypothesis':'original claim'}
    original = tmp_path/'original-definition.json'; write_json(original, {'item_id':design['item_id'],'formula':design['formula']})
    proof = tmp_path/'recovery-proof.json'; write_json(proof, {'exact_original_targets_verified':True,'engineering_fixture':True})
    entry = {'candidate_id':'legacy:original','kind':'legacy_provenance_instance', 'run_id':'original-run',
        'original_id':design['item_id'],'definition_refs':[{'source_ref':reference(original)}],
        'supplement_status':'pending_source_and_execution_admission'}
    plan, _, _ = fixture_plan(tmp_path,pd.Timestamp.now(tz='Asia/Shanghai').isoformat())
    inventory = tmp_path/'binding-inventory.json'
    entries=[entry, {'candidate_id':'still-missing'}]
    if native_design:entries.append({'candidate_id':candidate_identity(native_design),'experiment':native_design})
    write_json(inventory, {'schema':'historical_strategy_inventory_v1','lane':'trend_following','strategies':entries})
    plan.update(strategy_ids=[r['candidate_id'] for r in entries],historical_inventory_ref=reference(inventory))
    path = tmp_path/'binding-plan.json'; write_json(path,plan); plan_ref=reference(path)
    session.record_period_plan(ledger,plan_ref=plan_ref)
    row = {'inventory_candidate_id':entry['candidate_id'],'inventory_entry_sha256':canonical_hash(entry),
        'original_run_id':entry['run_id'],'original_item_id':entry['original_id'],'experiment':design,
        'recovery_evidence_refs':[reference(proof)],'reason':'Exact original target-policy fixture recovery.'}
    binding = {'schema':'historical_definition_bindings_v1','lane':'trend_following',
        'period_plan_ref':plan_ref,'bindings':[row]}
    file = tmp_path/'bindings.json'; write_json(file,binding)
    return ledger, task, design, entry, binding, reference(file)


def test_legacy_binding_maps_accounts_without_erasing_inventory_or_clock(tmp_path):
    from quant_research.continuity import session
    from quant_research.continuity.delivery import candidate_identity
    from quant_research.continuity.period_coverage import supplement_admission
    ledger, task, design, entry, binding, binding_ref = binding_case(tmp_path)
    before, _, _ = session.load_session(ledger)
    result = session.record_definition_bindings(ledger,binding_ref=binding_ref)
    assert session.record_definition_bindings(ledger,binding_ref=binding_ref)==result
    body, _, _ = session.load_session(ledger)
    assert body['period_plan_ref']==before['period_plan_ref'] and body['started_at']==task['started_at']
    assert body['comparisons']==before['comparisons'] and len(body['historical_definition_bindings'])==1
    admission=supplement_admission([design],body,tmp_path)
    assert admission['definitions'][design['item_id']]==candidate_identity(design)
    assert admission['definition_bindings'][design['item_id']]['inventory_candidate_id']==entry['candidate_id']
    assert not admission['deployment_allowed']
    with pytest.raises(EvidenceError,match='entire original frozen experiment'):
        supplement_admission([{**design,'hypothesis':'recast claim'}],body,tmp_path)
    with pytest.raises(EvidenceError,match='absent from complete frozen inventory'):
        supplement_admission([{**design,'formula':'tuned formula'}],body,tmp_path)
    plan,_=load_plan(body['period_plan_ref'],tmp_path,lane=body['lane'],started_at=body['started_at'])
    pairs=[fake_comparison(days,name) for name,days in cohorts(plan).items()]
    specs,rows=map(list,zip(*pairs))
    for spec in specs:spec['candidate_id']=candidate_identity(design)
    result,_=progress(body,specs,rows,tmp_path)
    assert not result['ready'] and result['completed']==len(cohorts(plan))
    assert result['planned']==2*len(cohorts(plan))
    assert {g['candidate_id'] for g in result['missing_cohorts']}=={'still-missing'}
    rows[1]['period_accounts']['candidate']['opening_cash_start']=False
    assert progress(body,specs,rows,tmp_path)[0]['completed']==len(cohorts(plan))-1


@pytest.mark.parametrize('change,match', [
    ('wrong_entry','original provenance entry'),('wrong_item','original lane or item'),
    ('wrong_lane','another lane or frozen plan'),('wrong_plan','another lane or frozen plan'),
    ('no_evidence','original and recovery evidence'),('duplicate','collides or rebinds')])
def test_legacy_binding_rejects_invalid_associations(tmp_path,change,match):
    from quant_research.continuity import session
    ledger,_,_,_,binding,_=binding_case(tmp_path)
    if change=='wrong_entry':binding['bindings'][0]['inventory_entry_sha256']='incorrect'
    elif change=='wrong_item':binding['bindings'][0]['experiment']['item_id']='different'
    elif change=='wrong_lane':binding['lane']='bank_fire_cashflow'
    elif change=='wrong_plan':binding['period_plan_ref']={**binding['period_plan_ref'],'sha256':'incorrect'}
    elif change=='no_evidence':binding['bindings'][0]['recovery_evidence_refs']=[]
    elif change=='duplicate':binding['bindings'].append(deepcopy(binding['bindings'][0]))
    path=tmp_path/'invalid-bindings.json';write_json(path,binding)
    before=session.load_session(ledger)[0]
    with pytest.raises(EvidenceError,match=match):session.record_definition_bindings(ledger,binding_ref=reference(path))
    assert session.load_session(ledger)[0]==before


@pytest.mark.parametrize('registered_as', ['canonical_comparison','legacy_comparison','campaign'])
def test_legacy_binding_cannot_retrofit_registered_economic_work(tmp_path,registered_as):
    from quant_research.continuity import session
    from quant_research.continuity.delivery import candidate_identity
    ledger,_,design,entry,_,binding_ref=binding_case(tmp_path)
    body,path,revision=session.load_session(ledger)
    if registered_as=='campaign':
        campaign=tmp_path/'registered-campaign.json';write_json(campaign,{'experiments':[design]})
        body['campaigns'].append({'plan_ref':reference(campaign)})
    else:body['comparisons'].append({'candidate_id':entry['candidate_id'] if registered_as=='legacy_comparison' else candidate_identity(design)})
    session._save(ledger,body,path,expected=revision)
    with pytest.raises(EvidenceError,match='before economic registration'):
        session.record_definition_bindings(ledger,binding_ref=binding_ref)
    assert not session.load_session(ledger)[0].get('historical_definition_bindings')


def test_legacy_binding_allows_unrelated_work_but_rejects_rebinding(tmp_path):
    from quant_research.continuity import session
    from quant_research.continuity.delivery import candidate_identity
    from quant_research.continuity.period_coverage import supplement_admission
    ledger,_,design,_,binding,binding_ref=binding_case(tmp_path)
    # Unrelated existing comparisons do not prevent another missing definition
    # from being recovered, and they are retained byte-for-byte in the task.
    body,path,rev=session.load_session(ledger);body['comparisons'].append({'candidate_id':'unrelated-existing'})
    session._save(ledger,body,path,expected=rev)
    session.record_definition_bindings(ledger,binding_ref=binding_ref)
    saved=session.load_session(ledger)[0]
    altered=deepcopy(binding);altered['bindings'][0]['experiment']['formula']='another recovered version'
    file=tmp_path/'changed-binding.json';write_json(file,altered)
    with pytest.raises(EvidenceError,match='collides or rebinds'):
        session.record_definition_bindings(ledger,binding_ref=reference(file))
    assert session.load_session(ledger)[0]==saved
    ordinary={**saved,'scope':'research'}
    with pytest.raises(EvidenceError,match='frozen historical supplement'):
        supplement_admission([design],ordinary,tmp_path)


def test_legacy_binding_evidence_is_verified_on_admission_and_completion(tmp_path):
    from quant_research.continuity import session
    from quant_research.continuity.period_coverage import supplement_admission
    ledger,_,design,_,binding,binding_ref=binding_case(tmp_path)
    session.record_definition_bindings(ledger,binding_ref=binding_ref)
    proof=binding['bindings'][0]['recovery_evidence_refs'][0]
    write_json(proof['path'],{'changed':True})
    body=session.load_session(ledger)[0]
    with pytest.raises(EvidenceError):supplement_admission([design],body,tmp_path)
    result,_=progress(body,[],[],tmp_path)
    assert not result['ready'] and result['errors']


def test_native_frozen_admission_does_not_change_when_an_unrelated_legacy_binding_is_added(tmp_path):
    from quant_research.continuity import session
    from quant_research.continuity.period_coverage import supplement_admission
    native={'item_id':'native-original','lane':'trend_following','formula':'native formula',
            'sources':['native_source'],'holding_sessions':20,'hypothesis':'native claim'}
    ledger,_,_,_,_,binding_ref=binding_case(tmp_path,native_design=native)
    before=supplement_admission([native],session.load_session(ledger)[0],tmp_path)
    session.record_definition_bindings(ledger,binding_ref=binding_ref)
    assert supplement_admission([native],session.load_session(ledger)[0],tmp_path)==before


def test_shared_binding_sources_are_read_once_per_call_and_changed_paths_still_fail(tmp_path,monkeypatch):
    from quant_research.continuity import session,period_coverage
    ledger,_,design,_,binding,_=binding_case(tmp_path)
    proof=binding['bindings'][0]['recovery_evidence_refs'][0]
    binding['bindings'][0]['recovery_evidence_refs']=[proof]*5
    file=tmp_path/'shared-bindings.json';write_json(file,binding)
    session.record_definition_bindings(ledger,binding_ref=reference(file))
    body=session.load_session(ledger)[0];calls=[];original=period_coverage.verify_ref
    def observed(ref,workspace):
        calls.append((ref['path'],ref['sha256']))
        return original(ref,workspace)
    monkeypatch.setattr(period_coverage,'verify_ref',observed)
    for _ in range(2):period_coverage.supplement_admission([design],body,tmp_path)
    assert calls.count((proof['path'],proof['sha256']))==2
    altered=tmp_path/'different-path.json';write_json(altered,{'changed':True})
    binding['bindings'][0]['recovery_evidence_refs'].append({'path':str(altered),'sha256':proof['sha256']})
    write_json(file,binding);body['historical_definition_bindings'][0]['binding_ref']=reference(file)
    with pytest.raises(EvidenceError):period_coverage.supplement_admission([design],body,tmp_path)


def test_fixed_research_horizon_binds_current_task_owner_and_prior_lane(tmp_path):
    from quant_research.continuity.period_coverage import validate_fixed_research_horizon
    from quant_research.adapters.storage import write_json
    from quant_research.continuity.session import reference
    cutoff = '2026-12-02'
    task = {'run_id': 'research-current', 'scope': 'research', 'lane': 'trend_following'}
    prior = tmp_path/'original.json'
    write_json(prior, {'lane': 'trend_following'})
    source = reference(prior)
    owner = tmp_path/'owner.json'
    write_json(owner, {'task_id': task['run_id'], 'cutoff': cutoff, 'fixed_period_plan_ref': source})
    auth = reference(owner)
    plan = {'cutoff': cutoff, 'inherited_period_plan_ref': source, 'inheritance_authorization_ref': auth}
    pin = {'task_id': task['run_id'], 'lane': task['lane'], 'cutoff': cutoff,
           'prior_period_plan_ref': source, 'authorization_ref': auth}
    validate_fixed_research_horizon(plan, task, {'fixed_research_horizon': pin}, tmp_path)
    for changed in [{}, {**pin, 'task_id': 'different'}, {**pin, 'cutoff': '2026-12-03'}]:
        with pytest.raises(Exception, match='authorized fixed horizon'):
            validate_fixed_research_horizon(plan, task, {'fixed_research_horizon': changed}, tmp_path)
    write_json(prior, {'lane': 'other'})
    different_source = reference(prior)
    with pytest.raises(Exception, match='source or owner scope'):
        validate_fixed_research_horizon({**plan, 'inherited_period_plan_ref': different_source}, task,
                                       {'fixed_research_horizon': {**pin, 'prior_period_plan_ref': different_source}}, tmp_path)
