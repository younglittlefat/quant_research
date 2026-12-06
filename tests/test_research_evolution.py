"""Round10 regressions for observed execution failures and cross-round learning."""
from copy import deepcopy
from types import SimpleNamespace

import pandas as pd
import pytest

from quant_research.adapters.storage import RunStore, read_json, file_hash
from quant_research.continuity import execution, session
from quant_research.continuity.implementation import prepare_check, inspect_participation
from quant_research.continuity.delivery import RUST_TREND_AUDIT, inspect_accounts, validate_implementation_inventory
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.runner import account_identity, execute_account
from test_continuity import setup_case
from test_campaign_delivery import NativeCampaignETF, campaign_case, run


LANES = ('adaptive_etf_rotation','trend_following','bank_fire_cashflow',
         'equity_market_neutral','financial_sector_tactical_allocation')


def targets_case(lane='trend_following'):
    days = pd.bdate_range('2024-01-02', periods=8)
    targets = pd.DataFrame({'A':.5, 'B':0.}, index=days)
    details = {'decisions':days, 'receipt':pd.DataFrame({'formation_date':days}),
               'implementation':{'signal_start':str(days[2].date()),'required_instruments':[]}}
    return SimpleNamespace(lane=lane), targets, details, days, {'assets':['A','B'],'max_gross':1.,'holding_sessions':[1,20]}


@pytest.mark.parametrize('lane', LANES)
def test_actual_assets_and_frequency_are_checked_in_all_lanes(lane):
    adapter, targets, details, days, scope = targets_case(lane)
    assert prepare_check(adapter, targets, details, days, scope)['status'] == 'passed'
    with pytest.raises(EvidenceError, match='assets leave'):
        prepare_check(adapter, targets.assign(GOLD=.1), details, days, scope)
    with pytest.raises(EvidenceError, match='cadence'):
        prepare_check(adapter, targets, details, days, {**scope,'holding_sessions':[3,3]})


def test_cash_target_dates_cannot_hide_daily_carry_behind_slow_metadata():
    adapter, wide, details, days, scope = targets_case('bank_fire_cashflow')
    targets = wide.rename_axis('formation_date').stack().rename('target_weight').reset_index().rename(columns={'level_1':'ts_code'})
    details['decisions'] = days[2::3]
    with pytest.raises(EvidenceError, match='target dates'):
        prepare_check(adapter, targets, details, days, {**scope,'holding_sessions':[3,3]})


@pytest.mark.parametrize('invalid', [None, 'wrong_date', 'outside_stock'])
def test_fire_dated_universe_uses_stock_snapshot_not_fire_prices(invalid):
    adapter, targets, details, days, scope = targets_case('bank_fire_cashflow')
    scope['assets'] = ['PIT沪深主板流通市值上70%', 'B']
    members = pd.DataFrame({'formation_date':days, 'ts_code':'A'})
    if invalid == 'wrong_date':
        members = members.iloc[1:]
    elif invalid == 'outside_stock':
        members['ts_code'] = 'OTHER'
    def stock_table(name):
        assert name == 'formation_features'
        return members
    def snapshot(name):
        assert name == 'stocks'
        return SimpleNamespace(table=stock_table)
    adapter.context = SimpleNamespace(snapshot=snapshot)
    adapter.snapshot = SimpleNamespace()  # FIRE price snapshot has no membership table.
    if invalid:
        with pytest.raises(EvidenceError, match='dated stock universe'):
            prepare_check(adapter, targets, details, days, scope)
    else:
        assert prepare_check(adapter, targets, details, days, scope)['status'] == 'passed'


def test_candidate_contract_does_not_apply_to_deployed_base(monkeypatch):
    adapter, targets, details, days, scope = targets_case()
    adapter.initial_cash=50000.; adapter.sources={'fixture':'frozen'}; adapter.preflight=lambda *args:None
    details.pop('implementation')
    monkeypatch.setattr(execution, 'provider_call', lambda *args:{'adapter':adapter,'targets':targets,
                                                              'details':details,'sessions':days})
    request={'lane':adapter.lane,'execution':{'initial_cash':50000.},'constraints':scope,
             'window':{'start':str(days[0].date()),'end':str(days[-1].date())},'implementation_checks':True}
    execution.prepare({},request,'.',role='deployed')
    with pytest.raises(EvidenceError, match='signal_start'):
        execution.prepare({},request,'.',role='candidate')


@pytest.mark.parametrize('layout', [
    ('holding_ledger','shares','order_ledger','filled_shares','signal_date'),
    ('positions','position_after','orders','fill_quantity','formation'),
    ('positions','position_after','fills','fill_quantity','formation_date'),
    ('holdings','shares','trade_ledger','fill_quantity','formation_date')])
def test_warmup_does_not_prove_required_leg_but_zero_trigger_is_not_an_error(layout):
    _, _, _, days, _ = targets_case()
    hn, qty, on, fill, signal = layout
    tables={'daily_equity':pd.DataFrame({'trade_date':days}),
        hn:pd.DataFrame({'trade_date':days[:2],'ts_code':'B',qty:100}),
        on:pd.DataFrame({'trade_date':days[:2],signal:days[:2],'ts_code':'B',fill:[100,-100]})}
    check={'declaration':{'signal_start':str(days[2].date()),'required_instruments':['B']}}
    observed=inspect_participation(tables,check,1)
    assert observed['status']=='failed' and observed['required_instruments']['B']['holding_days']==0
    assert observed['required_instruments']['B']['new_signal_buys']==0
    check['declaration']['required_instruments']=[]
    assert inspect_participation(tables,check,1)['status']=='passed'
    assert inspect_participation(tables,check,1)['observation']=='no_new_rule_fills'
    tables[on].loc[1,signal]=days[3]
    assert inspect_participation(tables,check,1)['new_rule_fills']==1  # negative sell is still a fill


def test_failed_required_participation_preserves_real_account_and_review_denominator(tmp_path):
    ledger, mandate, window=setup_case(tmp_path,periods=12)
    frame=pd.read_csv(tmp_path/'prices.csv',index_col=0,parse_dates=True)
    request={'lane':'trend_following','execution':mandate['execution'],'workspace':str(tmp_path),
             'data_refs':[{'path':'prices.csv'}]}
    adapter=NativeCampaignETF(request,frame)
    targets=frame*0.;targets['ALPHA']=.00001  # real engine cannot buy a whole lot
    details={'decisions':frame.index,'receipt':pd.DataFrame({'formation_date':frame.index}),
             'implementation':{'signal_start':str(frame.index[0].date()),'required_instruments':['ALPHA']}}
    details['_implementation_check']=prepare_check(adapter,targets,details,frame.index,
        {'assets':list(frame),'holding_sessions':[1,20],'max_gross':1.})
    identity=account_identity(adapter,targets,details,cost=1.,delay=1,withdrawal=False)
    account_id=canonical_hash(identity);store=RunStore(tmp_path/'account')
    with pytest.raises(EvidenceError,match='account preserved'):
        execute_account(adapter,store,store,account_id,identity,targets,details,cost=1.,delay=1,withdrawal=False)
    path=store.root/'accounts'/account_id/'manifest.json'
    assert read_json(path)['audit']['implementation']['status']=='failed'
    spec={'account_root':str(store.root),'candidate_role':'candidate',
          'accounts':{'candidate:normal':{'identity':identity,'account_id':account_id}},
          'pairs':{},'window':window,'initial_cash':adapter.initial_cash}
    observed=inspect_accounts(spec)
    assert observed['backtested'] and not observed['complete'] and observed['account_refs']
    assert observed['errors'][0]['implementation']['required_instruments']['ALPHA']['new_signal_buys']==0


@pytest.mark.parametrize('case', ['native', 'unbound', 'wrong_manifest', 'wrong_audit',
                                 'wrong_formation', 'false_receipt', 'missing_required_fill'])
def test_rust_account_implementation_readback_keeps_receipt_and_participation_checks(tmp_path, case):
    adapter, targets, details, days, scope = targets_case()
    targets['B'] = .3
    details['implementation'] = {'version': 2, 'signal_start': str(days[0].date()),
                                 'required_instruments': ['B'], 'participation': {'B': 'new_trade'}}
    check = prepare_check(adapter, targets, details, days, scope)
    dates = [str(day.date()) for day in days]
    tables = {'daily_equity': pd.DataFrame({'trade_date': dates, 'daily_return': 0., 'nav': 100.}),
              'targets': targets.reset_index(),
              'positions': pd.DataFrame({'trade_date': dates, 'ts_code': 'B', 'position_after': 100}),
              'fills': pd.DataFrame({'trade_date': [dates[1]], 'formation_date': [dates[0]],
                                     'ts_code': 'B', 'fill_quantity': 0 if case == 'missing_required_fill' else 100})}
    expected = inspect_participation(tables, check, 1)
    audit = {'status': 'passed', 'schema': RUST_TREND_AUDIT}
    if case == 'false_receipt':
        audit['implementation'] = {**expected, 'first_execution': dates[2]}
    identity = {'delay': 1, 'initial_cash': 100., 'implementation_check': check,
                'targets': 'f' * 64 if case == 'wrong_formation' else check['targets_sha256'],
                'formation_receipt': check['receipt_sha256']}
    aid = canonical_hash(identity)
    RunStore(tmp_path).save_account(aid, tables, identity, audit)
    digest = file_hash(tmp_path/'accounts'/aid/'manifest.json')
    role = 'candidate:normal'
    spec = {'account_root': str(tmp_path), 'candidate_role': 'candidate', 'pairs': {},
            'window': {'start': dates[0], 'end': dates[-1]}, 'initial_cash': 100.,
            'accounts': {role: {'account_id': aid, 'identity': identity}}}
    account = {'account_id': aid, 'manifest_sha256': digest, 'audit': audit}
    if case == 'wrong_manifest':
        account['manifest_sha256'] = 'f' * 64
    if case == 'wrong_audit':
        account['audit'] = {**audit, 'scope': 'unverified'}
    observed = inspect_accounts(spec, rust_accounts=None if case == 'unbound' else {role: account})
    assert observed['complete'] is (case == 'native')
    if case == 'native':
        assert observed['implementation_readback'] == {
            role: {'account_id': aid, 'manifest_sha256': digest, 'implementation': expected}}
        assert expected['required_instruments']['B']['new_signal_buys'] == 1
        assert file_hash(tmp_path/'accounts'/aid/'manifest.json') == digest
    else:
        assert observed['errors'] and 'implementation_readback' not in observed


def test_legacy_inventory_remains_readable_new_research_cannot_skip_check():
    spec={'candidate_role':'candidate','accounts':{'candidate:normal':{'identity':{}}}}
    state={'active_version':0,'versions':[{'mandate':{'purpose':'research','constraints':{}}}]}
    validate_implementation_inventory(spec,{'completion_contract':{'version':1}},state)
    with pytest.raises(EvidenceError,match='lacks actual implementation'):
        validate_implementation_inventory(spec,{'completion_contract':{'implementation_checks':True}},state)


def test_inventory_keeps_frozen_economic_contract_after_revision():
    _, targets, details, days, constraints = targets_case()
    check = prepare_check(SimpleNamespace(lane='trend_following'),targets,details,days,constraints)
    identity = {'implementation_check':check,'targets':check['targets_sha256'],
                'formation_receipt':check['receipt_sha256']}
    spec = {'mandate_sha256':'old','candidate_role':'candidate','accounts':{'candidate:normal':{'identity':identity}}}
    state = {'active_version':1,'versions':[
        {'sha256':'old','mandate':{'purpose':'research','constraints':constraints}},
        {'sha256':'new','mandate':{'purpose':'research','constraints':{**constraints,'max_gross':.1}}}]}
    validate_implementation_inventory(spec,{'completion_contract':{'implementation_checks':True}},state)


@pytest.mark.parametrize('valid', [False, True])
def test_native_campaign_checks_before_accounts_and_retains_qualification_failure(tmp_path,monkeypatch,valid):
    import quant_research.continuity.campaign_delivery as binding
    ledger, adapter, root = campaign_case(tmp_path,monkeypatch,periods=40)
    mandate = deepcopy(ledger.mandate(ledger.status()['state']))
    mandate['constraints']['assets'] = ['A0','BASE','RISK'] if valid else ['BASE','RISK']
    ledger.revise({'mandate':mandate,'reason':'Fixture scope','authorization_ref':session.reference(tmp_path/'prices.csv')})
    session.prepare_session(ledger,resume=True)
    original = binding.contract_binding
    monkeypatch.setattr(binding,'contract_binding',lambda *a,**kw:{**original(*a,**kw),'implementation_checks':True})
    original_targets = adapter.targets
    def targets(*args):
        frame, details = original_targets(*args)
        details['implementation'] = {'signal_start':str(frame.index[0].date()),'required_instruments':[]}
        return frame, details
    adapter.targets = targets
    if not valid:
        with pytest.raises(EvidenceError,match='assets leave'):
            run(ledger,adapter,root)
        assert not list(root.rglob('manifest.json'))
    else:
        result = run(ledger,adapter,root)[0]
        assert result['accounts']['candidate']['audit']['implementation']['status']=='passed'
        assert not result['qualification']['target_interventions_passed']
        assert session.task_progress(ledger)['N']==1


def test_history_retains_trial_and_campaign_reviews_without_reclassifying_them(tmp_path):
    ledger,_,_=setup_case(tmp_path)
    state=ledger.status()['state']
    previous={'lane':state['lane'],'status':'completed','run_id':'previous','round_number':8,
        'comparisons':[{'comparison_id':'native','kind':'campaign','item_id':'C1'},
                       {'comparison_id':'trial','trial_id':'T1'}],
        'deliveries':[{'comparison_id':'native','status':'completed','economic_review_ref':{'path':'native-review','sha256':'n'}},
                      {'trial_id':'T1','status':'blocked','result_ref':{'path':'failure','sha256':'f'}},
                      {'item_id':'reference-matrix','result_ref':{'path':'huge-reference','sha256':'r'}}]}
    before=deepcopy(previous)
    history=session.history_view(state,previous)['previous_completed_task']
    assert previous==before and len(history['deliveries'])==2
    assert history['deliveries'][0]['economic_review_ref']['path']=='native-review'
    assert history['deliveries'][1]['status']=='blocked'


def test_new_workspace_uses_central_predecessor_even_without_reference_matrix(tmp_path,monkeypatch):
    ledger,_,_=setup_case(tmp_path)
    previous={'lane':'trend_following','status':'completed','run_id':'old-central',
              'comparisons':[],'deliveries':[]}
    class Store:
        def latest_completed_session(self,lane): assert lane=='trend_following'; return previous,'oldrev'
    ledger.store=Store()
    original_save=session._save
    def save_local(ledger,body,path,expected=None):
        store=ledger.store;del ledger.store
        try:return original_save(ledger,body,path,expected=expected)
        finally:ledger.store=store
    monkeypatch.setattr(session,'_save',save_local)
    body=session.prepare_session(ledger,run_id='new-central')
    assert body['previous_completed_run_id']=='old-central'
    assert read_json(body['history_ref']['path'])['previous_completed_task']['run_id']=='old-central'


@pytest.mark.parametrize('layout', [
    ('holding_ledger','shares','order_ledger','filled_shares','signal_date'),
    ('positions','position_after','orders','fill_quantity','formation'),
    ('positions','position_after','fills','fill_quantity','formation_date'),
    ('holdings','shares','trade_ledger','fill_quantity','formation_date')])
def test_declared_holding_accepts_fixed_inventory_but_not_new_trade_or_exited_residual(layout):
    adapter, targets, details, days, scope = targets_case()
    targets['B'] = .3
    details['implementation'] = {'version':2, 'signal_start':str(days[2].date()),
        'required_instruments':['B'], 'participation':{'B':'holding'}}
    check = prepare_check(adapter, targets, details, days, scope)
    hn, qty, on, fill, signal = layout
    tables = {'daily_equity':pd.DataFrame({'trade_date':days}),
        hn:pd.DataFrame({'trade_date':days,'ts_code':'B',qty:100}),
        on:pd.DataFrame({'trade_date':[days[1]],signal:[days[0]],'ts_code':'B',fill:100})}
    held = inspect_participation(tables, check, 2)
    assert held['status']=='passed' and held['required_instruments']['B']['holding_days']==4
    details['implementation']['participation']['B']='new_trade'
    check = prepare_check(adapter, targets, details, days, scope)
    assert inspect_participation(tables,check,2)['status']=='failed'
    tables[on] = pd.DataFrame({'trade_date':[days[4]],signal:[days[2]],'ts_code':'B',fill:100})
    assert inspect_participation(tables,check,2)['status']=='passed'
    details['implementation']['participation']['B']='holding'
    targets.loc[days[3]:,'B']=0.
    check = prepare_check(adapter,targets,details,days,scope)
    tables[hn]=tables[hn][tables[hn].trade_date>=days[5]]
    assert inspect_participation(tables,check,2)['status']=='failed'
    legacy = {'declaration':{'signal_start':str(days[2].date()),'required_instruments':['B']}}
    # Historical definition is deliberately unchanged, even where it accepted a residual.
    assert inspect_participation(tables,legacy,2)['status']=='passed'


def test_mixed_participation_modes_are_explicit_before_accounts():
    adapter, targets, details, days, scope=targets_case()
    details['implementation']={'version':2,'signal_start':str(days[2].date()),
        'required_instruments':['A'],'participation':{}}
    with pytest.raises(EvidenceError,match='participation modes'):
        prepare_check(adapter,targets,details,days,scope)
    details['implementation']['version']=99
    with pytest.raises(EvidenceError,match='unknown implementation'):
        prepare_check(adapter,targets,details,days,scope)
