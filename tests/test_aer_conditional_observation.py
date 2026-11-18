"""Exact authorized zero conditions are descriptive; original participation stays false."""
from contextlib import nullcontext
from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quant_research.adapters.storage import RunStore, write_json
from quant_research.continuity.delivery import candidate_identity
from quant_research.continuity.implementation import (
    prepare_check, inspect_participation, conditional_observation_matches,
    validate_conditional_inventory,
)
from quant_research.core import aer_evaluation
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research_signal_runtime.aer_provider import reference
import quant_research.runner as runner


def case(tmp_path):
    days = pd.bdate_range('2022-01-04', periods=8)
    definition = {'item_id':'AER255-02', 'lane':'adaptive_etf_rotation', 'formula':'unchanged fixture',
                  'sources':['fixture'], 'timing':'close then next session', 'universe':'fixture'}
    window = {'start':str(days[0].date()), 'end':str(days[-1].date())}
    cell = {'item_id':definition['item_id'], 'cohort':'cash_start_2022', 'role':'candidate',
            'window':window, 'instrument':'510300.SH'}
    code = {'quant_research_signals.aer_core':'a'*64}
    base_config = {'snapshot_identity':'fixture-source', **{key:{'sha256':key}
                   for key in ('decisions_ref','batch_result_ref','calendar_ref')}}
    sources = {'etf':'fixture-source','daily_signal_inputs':canonical_hash({
        key:base_config[key] for key in ('decisions_ref','batch_result_ref','calendar_ref')})}
    original_cohort = {'window':window, 'dependencies':[], 'base_config':base_config, 'references':{},
                      'roles':{'candidate':{'definition':definition, 'code_files':code}}}
    original_packet = tmp_path/'original-packet.json'
    write_json(original_packet, {'cohorts':{cell['cohort']:original_cohort}})
    manifest = tmp_path/'original-manifest.json'
    write_json(manifest, {'items':{cell['item_id']:{'providers':{
        cell['cohort']:{'candidate':{'config':{'packet_ref':reference(original_packet)}}}}}}})
    original_plan = tmp_path/'original-plan.json'
    write_json(original_plan, {'run_id':'fixture-run','lane':'adaptive_etf_rotation','manifest_ref':reference(manifest)})
    auth = tmp_path/'authorization.json'
    write_json(auth, {'schema':'aer_conditional_observation_authorization_v1', 'run_id':'fixture-run',
                     'authority':'explicit_user_response', 'cells':[cell],
                     'original_frozen_plan_ref':reference(original_plan)})
    grant = {'instrument':'510300.SH', 'authorization_ref':reference(auth)}
    packet = tmp_path/'packet.json'
    write_json(packet, {'schema':'signal_aer_provider_v1', 'source_refs':[reference(auth)], 'cohorts':{
        cell['cohort']:{**original_cohort,'conditional_observations':{'candidate':grant}}}})
    weights = pd.DataFrame({'511260.SH':.45, '518880.SH':.05, '510300.SH':0., 'OTHER':0.}, index=days)
    weights.iloc[0] = 0.
    receipt = pd.DataFrame({'formation_date':days, 'source_ready':[False]+[True]*7,
        'risk_ready':[False]+[True]*7, 'base_fallback':False,
        'raw_weights':['{}']+['{"511260.SH":0.9,"518880.SH":0.1}']*7,
        'risk_scale':[0.]+[.5]*7})
    details = {'decisions':days[1:], 'receipt':receipt, 'implementation':{
        'version':2, 'signal_start':str(days[1].date()),
        'required_instruments':['511260.SH','518880.SH','510300.SH'],
        'participation':{'511260.SH':'holding','518880.SH':'holding','510300.SH':'new_trade'}},
        '_conditional_observation':{'authorization_ref':reference(auth), 'packet_ref':reference(packet),
            'cell':cell, 'candidate_id':candidate_identity(definition), 'code_files':code,
            'source_identities':sources, 'workspace':str(tmp_path)}}
    adapter = SimpleNamespace(lane='adaptive_etf_rotation', initial_cash=50000., sources=sources)
    constraints = {'assets':list(weights), 'max_gross':1., 'holding_sessions':[1,20]}
    tables = {'daily_equity':pd.DataFrame({'trade_date':days, 'nav_cny':50000., 'nav':1., 'daily_return':0.}),
        'holding_ledger':pd.DataFrame({'trade_date':list(days[2:])*2,
            'ts_code':['511260.SH']*6+['518880.SH']*6, 'shares':100, 'market_value_cny':1000.}),
        'order_ledger':pd.DataFrame({'trade_date':[days[2]]*2, 'signal_date':[days[1]]*2,
            'ts_code':['511260.SH','518880.SH'], 'filled_shares':[100,100]})}
    return adapter, weights, details, days, constraints, tables


def prepared_case(tmp_path):
    a,t,d,days,c,tables = case(tmp_path)
    check = prepare_check(a,t,d,days,c)
    identity = {'implementation_check':check, 'sources':a.sources,
                'targets':runner.frame_identity(t), 'formation_receipt':runner.frame_identity(d['receipt'])}
    spec = {'window':d['_conditional_observation']['cell']['window'], 'item_id':'AER255-02',
            'candidate_id':d['_conditional_observation']['candidate_id'], 'sessions':[str(x.date()) for x in days]}
    return a,t,d,days,c,tables,check,identity,spec


def test_exact_zero_condition_preserves_requirement_and_accepts_only_descriptive_books(tmp_path):
    a,t,d,days,c,tables,check,identity,spec = prepared_case(tmp_path)
    original = deepcopy(d['implementation'])
    observed = inspect_participation(tables, check, 1)
    assert check['status'] == observed['status'] == 'descriptive_condition_not_activated'
    assert check['declaration'] == d['implementation'] == original
    assert observed['required_instruments']['510300.SH']['passed'] is False
    assert observed['original_requirement_passed'] is False
    assert conditional_observation_matches(check, observed)
    validate_conditional_inventory(check, identity, spec, {'run_id':'fixture-run'}, tmp_path)
    marks = pd.DataFrame({'511260.SH':100., '518880.SH':4., '510300.SH':4.}, index=days)
    feasibility = aer_evaluation.required_sleeve_feasibility(t, marks, 50000.,
        original['required_instruments'], check=check)
    assert not feasibility['passed'] and feasibility['descriptive_complete']
    assert not feasibility['required_instruments'][2]['passed']
    # Fees/lot infeasibility on the still-mandatory bond cannot be excused.
    marks['511260.SH'] = 300.
    assert not aer_evaluation.required_sleeve_feasibility(t, marks, 50000.,
        original['required_instruments'], check=check)['descriptive_complete']


def test_declared_zero_observation_cannot_silently_admit_positive_equity(tmp_path):
    a,t,d,days,c,_ = case(tmp_path)
    t.loc[days[1]:,'510300.SH'] = .1
    with pytest.raises(EvidenceError,match='declared conditional observation needs'):
        prepare_check(a,t,d,days,c)


def test_positive_equity_without_conditional_declaration_keeps_ordinary_behavior(tmp_path):
    a,t,d,days,c,_ = case(tmp_path)
    t.loc[days[1]:,'510300.SH'] = .1
    d.pop('_conditional_observation')
    check = prepare_check(a,t,d,days,c)
    assert check['status'] == 'passed'
    assert check['declaration'] == d['implementation']
    assert 'conditional_observation' not in check and 'historical_absence' not in check


@pytest.mark.parametrize('change', ['no_authorization','wrong_cell','wrong_code','wrong_source','wrong_capital',
    'missing_ready','missing_receipt','raw_equity_capped_away','missing_raw_core','core_absent','warmup_target'])
def test_conditions_that_are_not_a_valid_zero_trigger_remain_blocked(tmp_path, change):
    a,t,d,days,c,_ = case(tmp_path)
    if change == 'no_authorization': d.pop('_conditional_observation')
    elif change == 'wrong_cell': d['_conditional_observation']['cell']['cohort'] = 'unapproved'
    elif change == 'wrong_code': d['_conditional_observation']['code_files'] = {'changed':'b'*64}
    elif change == 'wrong_source': a.sources = {'etf':'changed'}
    elif change == 'wrong_capital': a.initial_cash = 100000.
    elif change == 'missing_ready': d['receipt'].loc[4,'risk_ready'] = False
    elif change == 'missing_receipt': d['receipt'] = d['receipt'].iloc[:-1]
    elif change == 'raw_equity_capped_away':
        d['receipt'].loc[3,'raw_weights'] = '{"511260.SH":0.72,"518880.SH":0.08,"510300.SH":0.2}'
        d['receipt'].loc[3,'risk_scale'] = 0.
        t.iloc[3] = 0.
    elif change == 'missing_raw_core': d['receipt'].loc[3,'raw_weights'] = '{"511260.SH":0.9}'
    elif change == 'core_absent': t['518880.SH'] = 0.
    elif change == 'warmup_target': t.iloc[0,0] = .1
    with pytest.raises((EvidenceError,KeyError)):
        prepare_check(a,t,d,days,c)


@pytest.mark.parametrize('change', ['missing_core','unexpected_equity_order','unexpected_equity_holding'])
def test_saved_books_must_have_real_core_and_no_hidden_equity(tmp_path, change):
    a,t,d,days,c,tables,check,_,_ = prepared_case(tmp_path)
    if change == 'missing_core':
        tables['holding_ledger'] = tables['holding_ledger'].query('ts_code != "518880.SH"')
    elif change == 'unexpected_equity_order':
        tables['order_ledger'] = pd.concat([tables['order_ledger'],pd.DataFrame({
            'trade_date':[days[3]], 'signal_date':[days[2]], 'ts_code':['510300.SH'], 'filled_shares':[0]})])
    else:
        tables['holding_ledger'] = pd.concat([tables['holding_ledger'],pd.DataFrame({
            'trade_date':[days[0]], 'ts_code':['510300.SH'], 'shares':[100], 'market_value_cny':[400.]})])
    observed = inspect_participation(tables,check,1)
    assert observed['status'] == 'failed'
    assert not conditional_observation_matches(check,observed)


@pytest.mark.parametrize('change', ['task','cid','window','source','code','calendar','schedule','raw','approval'])
def test_delivery_revalidates_identity_calendar_raw_evidence_and_approval(tmp_path, change):
    a,t,d,days,c,tables,check,identity,spec = prepared_case(tmp_path)
    body = {'run_id':'fixture-run'}
    if change == 'task': body['run_id'] = 'other-run'
    elif change == 'cid': spec['candidate_id'] = 'other-candidate'
    elif change == 'window': spec['window'] = {'start':'2021-01-04','end':'2021-12-31'}
    elif change == 'source': identity['sources'] = {'etf':'different'}
    elif change == 'code': check['conditional_observation']['code_files'] = {'changed':'b'*64}
    elif change == 'calendar': spec['sessions'] = spec['sessions'][:-1]
    elif change == 'schedule': check['required_target_schedule']['511260.SH'][0][1] = .44
    elif change == 'raw': check['conditional_observation']['condition_rows'][3]['risk_ready'] = False
    else: write_json(tmp_path/'authorization.json', {'authority':'revoked'})
    with pytest.raises(EvidenceError): validate_conditional_inventory(check,identity,spec,body,tmp_path)


def test_source_policy_receipt_is_used_when_execution_receipt_is_projected(tmp_path):
    a,t,d,days,c,tables = case(tmp_path)
    d['source_receipt'] = d['receipt']
    d['receipt'] = pd.DataFrame({'formation_date':days, 'native_execution_annotation':1})
    check = prepare_check(a,t,d,days,c)
    assert check['conditional_observation']['policy_receipt_field'] == 'source_receipt'
    assert check['receipt_sha256'] == runner.frame_identity(d['receipt'])
    assert check['conditional_observation']['policy_receipt_sha256'] == runner.frame_identity(d['source_receipt'])


@pytest.mark.parametrize('field',['definition','code_files','base_config','references'])
def test_reusing_authorized_item_name_cannot_change_original_financial_inputs(tmp_path,field):
    import json
    a,t,d,days,c,_ = case(tmp_path)
    path = tmp_path/'packet.json'; packet = json.loads(path.read_bytes())
    cohort = packet['cohorts']['cash_start_2022']; spec = cohort['roles']['candidate']
    binding = d['_conditional_observation']
    if field == 'definition':
        spec['definition']['formula'] = 'changed policy under the old item name'
        binding['candidate_id'] = candidate_identity(spec['definition'])
    elif field == 'code_files':
        spec['code_files'] = {'quant_research_signals.aer_core':'b'*64}
        binding['code_files'] = spec['code_files']
    elif field == 'base_config':
        cohort['base_config']['snapshot_identity'] = 'different'
        a.sources = {**a.sources,'etf':'different'}
        binding['source_identities'] = a.sources
    else: cohort['references'] = {'returns':{'sha256':'changed'}}
    write_json(path,packet); binding['packet_ref'] = reference(path)
    with pytest.raises(EvidenceError,match='cannot change original'):
        prepare_check(a,t,d,days,c)


def test_execute_saves_and_reaudits_descriptive_and_failed_books(tmp_path):
    a,t,d,days,c,tables,check,_,_ = prepared_case(tmp_path)
    a.is_fire = False
    a.replay = lambda *args,**kwargs:(deepcopy(tables),{'status':'passed'})
    a.audit = lambda *args:{'status':'passed'}
    d['_implementation_check'] = check
    identity = runner.account_identity(a,t,d,cost=1.,delay=1,withdrawal=False,computation_files={'fixture':'x'})
    account_id = canonical_hash(identity)
    cache = RunStore(tmp_path/'accounts-fixture')
    events = SimpleNamespace(timed=lambda *args,**kwargs:nullcontext(), event=lambda *args,**kwargs:None)
    _,ref = runner.execute_account(a,cache,events,account_id,identity,t,d,cost=1.,delay=1,withdrawal=False)
    assert ref['audit']['implementation']['status'] == 'descriptive_condition_not_activated'
    _,reused = runner.execute_account(a,cache,events,account_id,identity,t,d,cost=1.,delay=1,withdrawal=False)
    assert reused['reused']
    # A fresh corrupt book is saved before its mandatory-core failure raises.
    tables['holding_ledger'] = tables['holding_ledger'].query('ts_code != "518880.SH"')
    failed_cache = RunStore(tmp_path/'failed-account-fixture')
    with pytest.raises(EvidenceError,match='account preserved'):
        runner.execute_account(a,failed_cache,events,account_id,identity,t,d,cost=1.,delay=1,withdrawal=False)
    _,manifest = failed_cache.load_account(account_id,identity,required=True)
    assert manifest['audit']['implementation']['status'] == 'failed'


def test_descriptive_evaluator_keeps_all_original_contrasts_and_no_upgrade(tmp_path, monkeypatch):
    a,t,d,days,c,tables,check,identity,spec = prepared_case(tmp_path)
    d['_implementation_check'] = check
    marks = pd.DataFrame({'511260.SH':100., '518880.SH':4., '510300.SH':4.},index=days)
    a.quotes = {'close':marks}
    attack = t.copy(); attack.loc[days[1]:,'510300.SH'] = .1
    control_details = {k:v for k,v in d.items() if not k.startswith('_')}
    control_details['implementation'] = deepcopy(d['implementation'])
    control_details['implementation']['participation']['510300.SH'] = 'holding'
    control_details['_implementation_check'] = prepare_check(a,attack,control_details,days,c)
    control_tables = deepcopy(tables)
    control_tables['holding_ledger'] = pd.concat([control_tables['holding_ledger'],pd.DataFrame({
        'trade_date':days[2:], 'ts_code':'510300.SH', 'shares':100, 'market_value_cny':400.})])
    prepared = {'candidate':{'targets':t,'details':d,'adapter':a},
                'deployed':{'targets':t*0.,'details':{},'adapter':a},
                'control:constant_attack':{'targets':attack,'details':control_details,'adapter':a}}
    variants = {'normal':(1.,1),'cost':(4.,1),'delay':(1.,2)}
    accounts = {role+':'+variant:deepcopy(control_tables if role.startswith('control:') else tables)
                for role in prepared for variant in variants}
    calls = []
    monkeypatch.setattr(aer_evaluation,'target_activity',lambda *args,**kwargs:
                        {'target_interventions_passed':True,'interventions':12})
    monkeypatch.setattr(aer_evaluation,'effectiveness',lambda *args,**kwargs:
                        calls.append('original contrast') or {'passed':True})
    monkeypatch.setattr(aer_evaluation,'financial_review',lambda *args,**kwargs:{'fixture':'no financial calculation'})
    import quant_research.core.evaluation as public_evaluation
    monkeypatch.setattr(public_evaluation,'metrics',lambda *args,**kwargs:{'fixture':True})
    monkeypatch.setattr(public_evaluation,'paired_metrics',lambda *args,**kwargs:{'fixture':True})
    result = aer_evaluation.aer_descriptive_v1(accounts,prepared=prepared,variants=variants,
        control='control:constant_attack', comparison_protocol='descriptive_comparison_v1',
        mandate={'execution':{'initial_cash':50000.},'criteria':{
            'minimum_interventions':12,'minimum_weight_gap':.01,'activity_definition':'event_blocks_v2'}})
    assert len(calls) == 4 and len(result['comparisons']) == 6
    assert all(gate['passed'] for gate in result['gates'].values())
    assert result['descriptive_comparison_complete'] and not result['full_candidate_replay_allowed']
    assert not result['deployment_qualified'] and result['original_required_participation_passed'] is False
    assert result['judgment'] == 'descriptive_condition_not_activated'
    assert all(not result['required_sleeve_participation']['candidate:'+v]['passed'] for v in variants)
    from quant_research.continuity.campaign_delivery import final_result
    roles = ['candidate:'+v for v in variants]
    spec.update(campaign_id='fixture-campaign', comparison_id='fixture-comparison', candidate_role=roles[0],
                candidate_accounts=roles, accounts={r:{'identity':identity} for r in roles})
    result.update(status='completed', plan_id=spec['campaign_id'], item_id=spec['item_id'],
        delivery_comparison_id=spec['comparison_id'], deployment_allowed=False, accounts={},base_accounts={},
        qualification={'original_required_participation_passed':False,
                       'conditional_observations':result['conditional_observations']})
    final_result(spec,tmp_path,result=result)
    for key in ['deployment_allowed','deployment_qualified','full_candidate_replay_allowed',
                'original_required_participation_passed']:
        changed = deepcopy(result); changed[key] = True
        with pytest.raises(EvidenceError,match='cannot erase'): final_result(spec,tmp_path,result=changed)


def test_public_delivery_reads_saved_books_and_rejects_changed_participation(tmp_path,monkeypatch):
    from quant_research.continuity.delivery import inspect_accounts, validate_implementation_inventory
    import quant_research.continuity.period_coverage as coverage
    import quant_research.continuity.account_summary as summaries
    a,t,d,days,c,tables,check,identity,spec = prepared_case(tmp_path)
    identity.update(delay=1)
    account_id = canonical_hash(identity)
    cache = RunStore(tmp_path/'delivery-fixture')
    observation = inspect_participation(tables,check,1)
    cache.save_account(account_id,tables,identity,{'status':'passed','implementation':observation})
    spec.update(account_root=str(cache.root), candidate_role='candidate:normal',
        candidate_accounts=['candidate:normal'], accounts={'candidate:normal':{'account_id':account_id,'identity':identity}},
        initial_cash=50000.,pairs={},required_tables=list(tables))
    body = {'run_id':'fixture-run','completion_contract':{'implementation_checks':True}}
    state = {'versions':[{'mandate':{'purpose':'research'}}],'active_version':0}
    monkeypatch.setattr(coverage,'implementation_constraints',lambda *args:c)
    monkeypatch.setattr(summaries,'summarize_account',lambda *args,**kwargs:{'fixture':'no new financial calculation'})
    validate_implementation_inventory(spec,body,state,tmp_path)
    observed = inspect_accounts(spec,workspace=tmp_path)
    assert observed['complete'] and not observed['errors']
    # A forged saved audit does not override the new read of the actual books.
    path = cache.root/'accounts'/account_id/'manifest.json'
    import json
    manifest = json.loads(path.read_bytes())
    manifest['audit']['implementation']['status'] = 'passed'
    write_json(path,manifest)
    observed = inspect_accounts(spec,workspace=tmp_path)
    assert not observed['complete'] and any('receipt differs' in e['reason'] for e in observed['errors'])
